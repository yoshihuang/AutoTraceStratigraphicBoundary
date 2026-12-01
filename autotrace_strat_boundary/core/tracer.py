# -*- coding: utf-8 -*-
"""Stratigraphic boundary tracing by the structure-contour principle.

A boundary observed at an outcrop point P0 (x0, y0, z0) with dip d and dip
direction a is a plane

    z_s(x, y) = z0 - tan(d) * [ (x - x0) sin(a) + (y - y0) cos(a) ]

The boundary crops out wherever the plane meets the ground, i.e. on the
zero line of

    F(x, y) = DEM(x, y) - z_s(x, y)

F > 0 : the ground is above the boundary (upper / younger unit at surface)
F < 0 : the ground is below the boundary (lower / older unit at surface)

Several outcrop points of the *same* boundary (same upper & lower unit code)
in the *same* fault block are combined with an inverse-distance weighted
blend of their planes (Shepard blending of linear nodal functions). The
blended surface passes exactly through every point and keeps each point's
own attitude there, so a single zero line runs through all points and joins
them end to end, and it may bend around fold hinges.

The zero line is extracted with GDAL's contour generator, clipped to the
fault block (so it stops on the fault) and split at any fault that does not
fully cut a block.

Contact types (1.5):

* C  conformable bedding contact (default);
* U  overlap (disconformable / angular) unconformity: the younger unit lies
     *above* the surface, like a bedding contact, but the older unit below it
     may change along the line;
* I  inset (cut-and-fill / buttress) unconformity: river terraces, valley
     fill. The younger unit fills a valley cut into older rocks, so it lies
     *below* the reference surface (the top of the fill), on the lower ground.

U and I points of the same upper unit form one surface whatever the unit
below. Unconformity points without a usable attitude (dip empty or 0) can
get a dip fitted to the elevations of the neighbouring points of the same
surface. Lines are drawn in the order I, U, C (younger first within a type);
a line drawn later is cut where it meets an earlier unconformity and the part
on the side of the younger unit is removed.
"""
import math

import numpy as np
from osgeo import gdal, ogr

from qgis.core import QgsGeometry, QgsPointXY, QgsRectangle, QgsSpatialIndex, QgsFeature

from ..compat import GEOM_LINE
from .geom_utils import line_parts, polygon_parts, polygonize_lines, polyline_xy, buffered_rect

# NOTE: gdal.UseExceptions() is deliberately not called: it is process-wide
# and would change GDAL behaviour for QGIS and every other plugin.

NODATA = -1.0e30

METHOD_BLEND = 0
METHOD_INDIVIDUAL = 1

CONTACT_C = "C"  # conformable
CONTACT_U = "U"  # overlap unconformity
CONTACT_I = "I"  # inset (cut-and-fill) unconformity
CONTACT_RANK = {CONTACT_I: 0, CONTACT_U: 1, CONTACT_C: 2}
MAX_FITTED_DIP = 45.0


def parse_contact(value):
    """Contact type code from a free attribute value (C / U / I, 0 / 1 / 2, words in en / zh / ja)."""
    if value is None:
        return CONTACT_C
    t = str(value).strip().lower()
    if not t or t in ("null", "none"):
        return CONTACT_C
    if t[0] in ("i", "2") or any(k in t for k in ("inset", "嵌", "切填", "埋積", "cut")):
        return CONTACT_I
    if t[0] in ("u", "1") or any(k in t for k in ("unconf", "不整合", "覆", "overlap")):
        return CONTACT_U
    return CONTACT_C


def unit_order(pairs, late=()):
    """{unit: rank}, larger = younger, from (upper, lower) pairs (topological sort, cycles tolerated).

    Units in *late* (younger units of inset unconformities) are taken as young as the pairs allow.
    """
    late = set(late)
    above = {}
    units = set()
    for up, lo in pairs:
        if up and lo and up != lo:
            above.setdefault(lo, set()).add(up)
            units.update((up, lo))
    indeg = dict((u, 0) for u in units)
    for ups in above.values():
        for u in ups:
            indeg[u] += 1
    order, n = {}, 0
    ready = [u for u, d in indeg.items() if d == 0]
    while ready:
        # units with no age constraint between them: valley fills (late) last, then by name
        ready.sort(key=lambda u: (u in late, u))
        u = ready.pop(0)
        order[u] = n
        n += 1
        for v in sorted(above.get(u, ())):
            indeg[v] -= 1
            if indeg[v] == 0:
                ready.append(v)
    for u in sorted(units):
        if u not in order:
            order[u] = n
            n += 1
    return order


class OutcropPoint(object):
    __slots__ = ("fid", "x", "y", "z", "dip", "dip_dir", "upper", "lower", "overturned", "block", "contact", "fit",
                 "derived")

    def __init__(self, fid, x, y, dip, dip_dir, upper, lower, overturned=False, z=None, contact=CONTACT_C,
                 fit=False):
        self.fid = fid
        self.x = float(x)
        self.y = float(y)
        self.dip = float(dip)
        self.dip_dir = float(dip_dir) % 360.0
        self.upper = upper
        self.lower = lower
        self.overturned = bool(overturned)
        self.z = z
        self.block = -1
        self.contact = contact if contact in CONTACT_RANK else CONTACT_C
        self.fit = bool(fit)  # attitude to be fitted from the neighbouring points
        self.derived = None  # 'thickness' / 'throw' for points of a boundary derived from another one

    def shifted(self, dz, upper, lower, block, how):
        """Copy of the point moved vertically by dz (a point of a parallel surface), for a derived boundary."""
        q = OutcropPoint(self.fid, self.x, self.y, self.dip, self.dip_dir, upper, lower, self.overturned,
                         z=self.z + dz, contact=self.contact)
        q.block = block
        q.derived = how
        return q

    def gradient(self):
        """(dz/dx, dz/dy) of the bedding plane."""
        t = math.tan(math.radians(min(max(self.dip, 0.0), 89.9)))
        a = math.radians(self.dip_dir)
        return -t * math.sin(a), -t * math.cos(a)


class TraceResult(object):
    def __init__(self, geom, upper, lower, block, points, upper_side, method, contact=CONTACT_C, surface=None):
        self.geom = geom
        self.contact = contact
        self.surface = list(surface if surface is not None else points)  # points defining the surface
        self.upper = upper
        self.lower = lower
        self.block = block
        self.points = points
        self.upper_side = upper_side
        self.method = method
        self.joined = False


class DemGrid(object):
    """Window reader / bilinear sampler for a single raster band."""

    def __init__(self, path, band=1):
        self.ds = gdal.Open(path)
        if self.ds is None:
            raise IOError("Cannot open DEM: %s" % path)
        self.band = self.ds.GetRasterBand(band)
        self.gt = self.ds.GetGeoTransform()
        if abs(self.gt[2]) > 1e-12 or abs(self.gt[4]) > 1e-12:
            raise ValueError("Rotated rasters are not supported")
        self.nx = self.ds.RasterXSize
        self.ny = self.ds.RasterYSize
        self.nodata = self.band.GetNoDataValue()
        self.dx = abs(self.gt[1])
        self.dy = abs(self.gt[5])
        self.cell = max(self.dx, self.dy)

    @property
    def extent(self):
        x0, y0 = self.gt[0], self.gt[3]
        x1 = x0 + self.gt[1] * self.nx
        y1 = y0 + self.gt[5] * self.ny
        return QgsRectangle(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))

    def _col_row(self, x, y):
        return (x - self.gt[0]) / self.gt[1], (y - self.gt[3]) / self.gt[5]

    def read_window(self, rect):
        """Return (array[float64 with NaN], window geotransform) covering *rect*."""
        c0, r0 = self._col_row(rect.xMinimum(), rect.yMaximum())
        c1, r1 = self._col_row(rect.xMaximum(), rect.yMinimum())
        cmin, cmax = sorted((c0, c1))
        rmin, rmax = sorted((r0, r1))
        xoff = max(0, int(math.floor(cmin)) - 1)
        yoff = max(0, int(math.floor(rmin)) - 1)
        xend = min(self.nx, int(math.ceil(cmax)) + 1)
        yend = min(self.ny, int(math.ceil(rmax)) + 1)
        if xend - xoff < 2 or yend - yoff < 2:
            return None, None
        arr = self.band.ReadAsArray(xoff, yoff, xend - xoff, yend - yoff).astype(np.float64)
        if self.nodata is not None:
            arr[arr == self.nodata] = np.nan
        gt = (
            self.gt[0] + xoff * self.gt[1],
            self.gt[1],
            0.0,
            self.gt[3] + yoff * self.gt[5],
            0.0,
            self.gt[5],
        )
        return arr, gt

    def sample(self, x, y):
        """Bilinear elevation at (x, y); None outside / on nodata."""
        rect = QgsRectangle(x - 2 * self.dx, y - 2 * self.dy, x + 2 * self.dx, y + 2 * self.dy)
        arr, gt = self.read_window(rect)
        if arr is None:
            return None
        v = bilinear(arr, gt, x, y)
        return None if v is None or not np.isfinite(v) else float(v)


def bilinear(arr, gt, x, y):
    """Bilinear interpolation on cell centres; None outside."""
    fc = (x - gt[0]) / gt[1] - 0.5
    fr = (y - gt[3]) / gt[5] - 0.5
    ny, nx = arr.shape
    if fc < 0 or fr < 0 or fc > nx - 1 or fr > ny - 1:
        return None
    c0 = min(int(math.floor(fc)), nx - 2)
    r0 = min(int(math.floor(fr)), ny - 2)
    tc, tr = fc - c0, fr - r0
    v = (
        arr[r0, c0] * (1 - tc) * (1 - tr)
        + arr[r0, c0 + 1] * tc * (1 - tr)
        + arr[r0 + 1, c0] * (1 - tc) * tr
        + arr[r0 + 1, c0 + 1] * tc * tr
    )
    return float(v)


def blended_surface(X, Y, pts, power=2.0):
    """Inverse-distance weighted blend of the bedding planes of *pts*.

    X, Y may be numpy arrays or scalars. A single point gives its plane.
    """
    X = np.asarray(X, dtype=np.float64)
    Y = np.asarray(Y, dtype=np.float64)
    if len(pts) == 1:
        p = pts[0]
        gx, gy = p.gradient()
        return p.z + gx * (X - p.x) + gy * (Y - p.y)
    num = np.zeros(np.broadcast(X, Y).shape)
    den = np.zeros_like(num)
    for p in pts:
        gx, gy = p.gradient()
        plane = p.z + gx * (X - p.x) + gy * (Y - p.y)
        d2 = (X - p.x) ** 2 + (Y - p.y) ** 2
        w = 1.0 / np.power(d2 + 1e-6, power / 2.0)
        num += w * plane
        den += w
    return num / den


def _memory_vector_datasource():
    """In-memory OGR datasource: 'Memory' driver before GDAL 3.11, vector-capable 'MEM' after."""
    for name in ("MEM", "Memory"):
        drv = ogr.GetDriverByName(name)
        if drv is None or drv.GetMetadataItem("DCAP_VECTOR") != "YES":
            continue
        ds = drv.CreateDataSource("zero")  # returns None on failure (exceptions are not enabled)
        if ds is not None:
            return ds
    raise RuntimeError("No in-memory OGR driver available")


def zero_contours(field, gt):
    """Lines where *field* == 0 (field: 2-D array, NaN = nodata)."""
    ny, nx = field.shape
    arr = np.where(np.isfinite(field), field, NODATA)
    mem = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Float64)
    mem.SetGeoTransform(gt)
    band = mem.GetRasterBand(1)
    band.SetNoDataValue(NODATA)
    band.WriteArray(arr)
    vds = _memory_vector_datasource()
    lyr = vds.CreateLayer("c", geom_type=ogr.wkbLineString)
    lyr.CreateField(ogr.FieldDefn("ID", ogr.OFTInteger))
    lyr.CreateField(ogr.FieldDefn("F", ogr.OFTReal))
    err = gdal.ContourGenerateEx(
        band, lyr, options=["FIXED_LEVELS=0", "ID_FIELD=0", "ELEV_FIELD=1", "NODATA=%g" % NODATA]
    )
    if err not in (0, None):
        raise RuntimeError("GDAL contour generation failed (%s)" % err)
    out = []
    for feat in lyr:
        og = feat.GetGeometryRef()
        if og is None or og.GetPointCount() < 2:
            continue
        g = QgsGeometry()
        g.fromWkb(bytes(og.ExportToIsoWkb()))
        out.append(g)
    return out


def fault_blocks(extent, fault_geoms, snap_tol):
    """Split *extent* into fault blocks. Faults that do not cut through are dangles."""
    blocks = polygonize_lines(fault_geoms, extent, snap_tol)
    if not blocks:
        blocks = [QgsGeometry.fromRect(extent)]
    return blocks


def extend_covered_faults(fault_geoms, covers, extent, snap_tol, near):
    """Faults continue beneath a younger cover: a fault end that is free (not on another fault or the map edge) and
    lies within *near* of an overlap unconformity line (*covers*) is extended straight on, beneath the cover, until it leaves
    the cover (the next cover line), meets another fault or reaches the map edge. Without this a fault that disappears under an unconformity does not split the older
    units into fault blocks, and their contacts are interpolated across it. Returns (geoms, number extended)."""
    if not fault_geoms or not covers:
        return list(fault_geoms), 0
    cover = QgsGeometry.unaryUnion(covers)
    rect = QgsGeometry.fromRect(extent)
    edge = rect.convertToType(GEOM_LINE, True)
    D = 2.0 * math.hypot(extent.width(), extent.height())
    out, n = [], 0
    parts = [pt for g in fault_geoms for pt in line_parts(g)]
    for i, g in enumerate(parts):
        others = [o for j, o in enumerate(parts) if j != i]
        other = QgsGeometry.unaryUnion(others) if others else None
        v = polyline_xy(g)
        if len(v) < 2:
            out.append(g)
            continue
        pts = list(v)
        for at_start in (True, False):
            end = pts[0] if at_start else pts[-1]
            prev = pts[min(2, len(pts) - 1)] if at_start else pts[max(-3, -len(pts))]
            pe = QgsGeometry.fromPointXY(QgsPointXY(*end))
            if edge.distance(pe) <= snap_tol or (other is not None and other.distance(pe) <= snap_tol):
                continue
            if cover.distance(pe) > near:
                continue
            dx, dy = end[0] - prev[0], end[1] - prev[1]
            L = math.hypot(dx, dy)
            if L <= 0:
                continue
            far = (end[0] + dx / L * D, end[1] + dy / L * D)
            ray = QgsGeometry.fromPolylineXY([QgsPointXY(*end), QgsPointXY(*far)]).intersection(rect)
            if ray.isEmpty():
                continue
            if other is not None:
                hit = ray.intersection(other)
                if not hit.isEmpty():
                    cut = min((QgsGeometry.fromPointXY(QgsPointXY(q.x(), q.y())) for q in hit.vertices()),
                              key=lambda q: q.distance(pe))
                    c = cut.asPoint()
                    ray = QgsGeometry.fromPolylineXY([QgsPointXY(*end), QgsPointXY(c.x(), c.y())])
            rv = polyline_xy(ray)
            if len(rv) < 2:
                continue
            new_end = rv[-1] if math.hypot(rv[-1][0] - end[0], rv[-1][1] - end[1]) >                 math.hypot(rv[0][0] - end[0], rv[0][1] - end[1]) else rv[0]
            # only beneath the cover: stop where the ray leaves it (the next cover boundary beyond the start), as
            # the fault would be seen on the map if it went on through the exposed older units
            seg = QgsGeometry.fromPolylineXY([QgsPointXY(*end), QgsPointXY(*new_end)])
            cross = seg.intersection(cover)
            if not cross.isEmpty():
                ds_ = sorted(math.hypot(q.x() - end[0], q.y() - end[1]) for q in cross.vertices())
                ds_ = [d for d in ds_ if d > near]
                if ds_:
                    t = ds_[0] / max(seg.length(), 1e-9)
                    new_end = (end[0] + (new_end[0] - end[0]) * t, end[1] + (new_end[1] - end[1]) * t)
            if at_start:
                pts.insert(0, tuple(new_end))
            else:
                pts.append(tuple(new_end))
            n += 1
        out.append(QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in pts]))
    return out, n


def _normal(p):
    d, a = math.radians(min(max(p.dip, 0.0), 90.0)), math.radians(p.dip_dir)
    return math.sin(d) * math.sin(a), math.sin(d) * math.cos(a), math.cos(d)


def true_thickness_samples(top_pts, base_pts, power=4.0, k=3):
    """True (stratigraphic) thicknesses of a unit from its top and base (Bennison ch. 1, Lisle 2.17): the distance
    from each point of one surface to the bedding planes of the nearest points of the other surface, measured
    perpendicular to the bedding (= VT x cos dip for a uniform dip, = HT x sin dip; stable for steep and vertical
    beds where the vertical thickness is unbounded). Inverse-distance mean over the k nearest planes."""
    out = []
    if not top_pts or not base_pts:
        return out
    for src, other, sign in ((top_pts, base_pts, 1.0), (base_pts, top_pts, -1.0)):
        for p in src:
            if p.derived:
                continue
            near = sorted(other, key=lambda q: (q.x - p.x) ** 2 + (q.y - p.y) ** 2)[:k]
            num = den = 0.0
            for q in near:
                nx, ny, nz = _normal(q)
                d = sign * ((p.x - q.x) * nx + (p.y - q.y) * ny + (p.z - q.z) * nz)  # > 0: top above base
                w = 1.0 / max((q.x - p.x) ** 2 + (q.y - p.y) ** 2, 1.0)
                num += w * d
                den += w
            if den > 0:
                out.append(num / den)
    return out


def unit_thicknesses_from_lines(lines, attitudes, dem, faults=(), power=4.0, k=4, radius=None):
    """True thickness of each unit from the outcrops of its top and base on the map and the attitudes (the book
    method: structure contours of the top and base from their outcrops and dips, VT = height difference,
    TT = VT cos dip). lines: [(geometry, upper, lower)] of bedding contacts; attitudes: [(x, y, dip, dip_dir)].
    Points are sampled along the outcrops (height from the DEM) and take the attitude of the nearest measured
    points; top and base are compared only within the same fault block. Returns {unit: (thickness m, samples)}."""
    if not lines or not attitudes:
        return {}
    A = np.array([a[:2] for a in attitudes], dtype=np.float64)
    G = np.array([(math.sin(math.radians(a[2])) * math.sin(math.radians(a[3])),
                   math.sin(math.radians(a[2])) * math.cos(math.radians(a[3])),
                   math.cos(math.radians(a[2]))) for a in attitudes])
    ext = dem.extent
    radius = radius or 0.25 * max(ext.width(), ext.height())
    step = max(5.0 * dem.cell, 1.0)
    by_pair = {}
    for geom, up, lo in lines:
        for part in line_parts(geom):
            L = part.length()
            n = int(min(60, max(2, L / step)))
            for i in range(n):
                q = part.interpolate(L * (i + 0.5) / n).asPoint()
                z = dem.sample(q.x(), q.y())
                if z is None:
                    continue
                d = np.hypot(A[:, 0] - q.x(), A[:, 1] - q.y())
                idx = np.argsort(d)[:k]
                idx = idx[d[idx] <= radius]
                if len(idx) == 0:
                    continue
                w = 1.0 / np.maximum(d[idx], 1.0) ** 2
                nv = (G[idx] * w[:, None]).sum(axis=0)
                nn = np.linalg.norm(nv)
                if nn < 1e-6:
                    continue
                nv /= nn
                dip = math.degrees(math.acos(min(1.0, abs(nv[2]))))
                ddir = math.degrees(math.atan2(nv[0], nv[1])) % 360.0
                by_pair.setdefault((up, lo), []).append(OutcropPoint(None, q.x(), q.y(), dip, ddir, up, lo, z=z))
    blocks = fault_blocks(ext, [f for f in faults if f is not None and not f.isEmpty()], dem.cell * 0.5)
    idx = QgsSpatialIndex()
    for i, b in enumerate(blocks):
        f = QgsFeature(i)
        f.setGeometry(b)
        idx.addFeature(f)

    def block_of(p):
        g = QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))
        for i in idx.intersects(g.boundingBox()):
            if blocks[i].contains(g):
                return i
        return -1

    for pts in by_pair.values():
        for p in pts:
            p.block = block_of(p)
    out = {}
    units = {u for pair in by_pair for u in pair}
    for u in units:
        samples = []
        for (y, u2), tops in by_pair.items():
            if u2 != u:
                continue
            for (u3, x), bases in by_pair.items():
                if u3 != u:
                    continue
                for b in {p.block for p in tops}:
                    t_b = [p for p in tops if p.block == b]
                    b_b = [p for p in bases if p.block == b]
                    samples.extend(true_thickness_samples(t_b, b_b, power))
        t = robust_thickness(samples)
        if t:
            out[u] = (t, len(samples))
    return out


def robust_thickness(samples):
    """Median of the positive thickness samples (None when there are none)."""
    v = [t for t in samples if t > 0 and np.isfinite(t)]
    return float(np.median(v)) if v else None


def younger_below(pts):
    """True when the younger unit of the surface defined by *pts* lies below it (inset XOR overturned)."""
    n = max(1, len(pts))
    inset = sum(1 for p in pts if p.contact == CONTACT_I) * 2 > n
    over = sum(1 for p in pts if p.overturned) * 2 > n
    return inset != over


def fit_attitudes(points, neighbours=6, log=None):
    """Fit dip / dip direction of the unconformity points flagged ``fit``.

    For every such point a plane through the point is fitted (weighted least
    squares, minimum norm) to the elevations of its nearest points on the same
    surface (same upper unit, contact type and fault block). Points lying along
    a line (a valley) give the slope along that line and none across it.
    Without neighbours the surface stays horizontal. Returns the number fitted.
    """
    groups = {}
    for p in points:
        if p.contact in (CONTACT_U, CONTACT_I) and p.z is not None:
            groups.setdefault((p.upper, p.contact, p.block), []).append(p)
    n = 0
    for grp in groups.values():
        for p in grp:
            if not p.fit:
                continue
            others = sorted((q for q in grp if q is not p),
                            key=lambda q: (q.x - p.x) ** 2 + (q.y - p.y) ** 2)[:neighbours]
            rows, rhs = [], []
            for q in others:
                dx, dy = q.x - p.x, q.y - p.y
                d = math.hypot(dx, dy)
                if d < 1e-6:
                    continue
                w = 1.0 / d
                rows.append((dx * w, dy * w))
                rhs.append((q.z - p.z) * w)
            p.dip, p.dip_dir = 0.0, 0.0
            if rows:
                sol = np.linalg.lstsq(np.array(rows), np.array(rhs), rcond=0.02)[0]
                gx, gy = float(sol[0]), float(sol[1])
                g = math.hypot(gx, gy)
                if g > 1e-9:
                    p.dip = min(math.degrees(math.atan(g)), MAX_FITTED_DIP)
                    p.dip_dir = math.degrees(math.atan2(-gx, -gy)) % 360.0
            n += 1
            if log is not None:
                log("Point %s (%s/%s, %s): fitted dip %.2f, dip direction %.0f (%d neighbours)"
                    % (p.fid, p.upper, p.lower, p.contact, p.dip, p.dip_dir, len(rows)))
    return n


def split_at_distances(geom, dists, tol):
    """Split a single polyline at the given distances along it."""
    vs = polyline_xy(geom)
    total = geom.length()
    cuts = sorted(d for d in dists if tol < d < total - tol)
    if not cuts or len(vs) < 2:
        return [geom]
    keep = [cuts[0]]
    for d in cuts[1:]:
        if d - keep[-1] > tol:
            keep.append(d)
    pieces, cur, acc, k = [], [QgsPointXY(vs[0])], 0.0, 0
    for a, b in zip(vs[:-1], vs[1:]):
        seg = math.hypot(b.x() - a.x(), b.y() - a.y())
        while k < len(keep) and keep[k] <= acc + seg:
            t = (keep[k] - acc) / seg if seg > 0 else 0.0
            c = QgsPointXY(a.x() + t * (b.x() - a.x()), a.y() + t * (b.y() - a.y()))
            cur.append(c)
            pieces.append(QgsGeometry.fromPolylineXY(cur))
            cur = [c]
            k += 1
        cur.append(QgsPointXY(b))
        acc += seg
    pieces.append(QgsGeometry.fromPolylineXY(cur))
    return [p for p in pieces if p.length() > 0]


def _upper_side(line, pts, power, arr, gt, offset):
    """'L' / 'R' : side of the line on which the upper unit crops out."""
    vs = polyline_xy(line)
    if len(vs) < 2:
        return ""
    step = max(1, (len(vs) - 1) // 40)
    votes = 0
    for i in range(0, len(vs) - 1, step):
        a, b = vs[i], vs[i + 1]
        dx, dy = b.x() - a.x(), b.y() - a.y()
        n = math.hypot(dx, dy)
        if n == 0:
            continue
        mx, my = (a.x() + b.x()) / 2.0, (a.y() + b.y()) / 2.0
        nx_, ny_ = -dy / n, dx / n  # left normal
        lx, ly = mx + nx_ * offset, my + ny_ * offset
        rx, ry = mx - nx_ * offset, my - ny_ * offset
        zl, zr = bilinear(arr, gt, lx, ly), bilinear(arr, gt, rx, ry)
        if zl is None or zr is None or not (np.isfinite(zl) and np.isfinite(zr)):
            continue
        fl = zl - float(blended_surface(lx, ly, pts, power))
        fr = zr - float(blended_surface(rx, ry, pts, power))
        if fl > fr:
            votes += 1
        elif fl < fr:
            votes -= 1
    if votes == 0:
        return ""
    left_upper = votes > 0
    # overturned beds: the stratigraphically upper unit lies *below* the surface
    if sum(1 for p in pts if p.overturned) * 2 > len(pts):
        left_upper = not left_upper
    # inset unconformity: the younger fill lies below the surface (on the lower ground)
    if younger_below(pts):
        left_upper = not left_upper
    return "L" if left_upper else "R"


class BoundaryTracer(object):
    """Trace predicted boundary lines from outcrop points and a DEM."""

    def __init__(
        self,
        dem,
        faults=None,
        method=METHOD_BLEND,
        power=4.0,
        max_distance=0.0,
        connect_gap=0.0,
        keep_all_branches=False,
        min_length=0.0,
        snap_tol=None,
        feedback=None,
        fit_unconformities=True,
        derive=False,
        thickness=None,
        subcrop=True,
        fold_axes=None,
    ):
        self.dem = dem
        self.faults = [g for g in (faults or []) if g is not None and not g.isEmpty()]
        self.method = method
        self.power = power
        self.connect_gap = connect_gap
        self.max_distance = max_distance
        self.keep_all = keep_all_branches
        self.min_length = min_length
        self.snap_tol = dem.cell * 0.5 if snap_tol is None else snap_tol
        self.feedback = feedback
        self.fit_unconformities = fit_unconformities
        self.derive = derive
        self.thickness = dict(thickness or {})  # unit -> true thickness (m) given by the user (thick_m)
        self.subcrop = subcrop
        self.thickness_est = {}  # unit -> (true thickness from the structure contours, number of samples)
        # fold axial traces divide the map into limbs: each limb has its own structure contours, which meet at the
        # axial surface (Bennison p. 50, Lisle 3.18); points are blended only with points of the same limb
        self.fold_axes = [g for g in (fold_axes or []) if g is not None and not g.isEmpty()]
        self.limbs = []
        self.subcrops = []  # (line, upper, lower, cover unit): sub-unconformity outcrops
        self.messages = []

    # -- helpers ---------------------------------------------------------------------
    def _log(self, msg):
        self.messages.append(msg)
        if self.feedback is not None:
            self.feedback.pushInfo(msg)

    def _cancelled(self):
        return self.feedback is not None and self.feedback.isCanceled()

    def assign_blocks(self, points, blocks):
        idx = QgsSpatialIndex()
        for i, b in enumerate(blocks):
            f = QgsFeature(i)
            f.setGeometry(b)
            idx.addFeature(f)
        for p in points:
            g = QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))
            p.block = -1
            for i in idx.intersects(g.boundingBox()):
                if blocks[i].contains(g):
                    p.block = i
                    break
            if p.block < 0:
                cand = idx.nearestNeighbor(QgsPointXY(p.x, p.y), 1)
                p.block = cand[0] if cand else 0

    def groups(self, points):
        """{(upper, lower, block, contact[, fid]): points}.

        Unconformity points (U / I) of the same upper unit form one surface whatever
        the unit below them, so their key has an empty lower unit.
        """
        groups = {}
        for p in points:
            lower = "" if p.contact in (CONTACT_U, CONTACT_I) else p.lower
            key = (p.upper, lower, p.block, p.contact)
            if self.method == METHOD_INDIVIDUAL:
                key = key + (p.fid,)
            groups.setdefault(key, []).append(p)
        return groups

    def _field_at(self, x, y, pts):
        z = self.dem.sample(x, y)
        if z is None:
            return None
        return z - float(blended_surface(x, y, self._limb_points(x, y, pts), self.power))

    def _limb_of(self, x, y):
        g = QgsGeometry.fromPointXY(QgsPointXY(x, y))
        for i, lg in enumerate(self.limbs):
            if lg.contains(g):
                return i
        return -1

    def _limb_points(self, x, y, pts):
        """The points of *pts* on the same fold limb as (x, y) (all points when that limb has none)."""
        if len(self.limbs) < 2:
            return pts
        li = self._limb_of(x, y)
        sub = [p for p in pts if self._limb_of(p.x, p.y) == li]
        return sub or pts

    def _surface(self, X, Y, pts, gt):
        """Height of the surface defined by *pts* on the grid X, Y: blended planes of the points. With fold axial
        traces each limb is built from its own points (structure contours per limb, Bennison p. 50); points of the
        other limbs fade in only close to the axial trace (weight exp(-distance / 4 cells)), so the two limbs meet
        continuously at the hinge instead of leaving a step along the trace."""
        if len(self.limbs) < 2:
            return blended_surface(X, Y, pts, self.power)
        from .model_inputs import rasterize_mask
        lab = np.full(X.shape, -1, dtype=np.int32)
        for i, lg in enumerate(self.limbs):
            lab[rasterize_mask([lg], gt, X.shape)] = i
        plimb = [self._limb_of(p.x, p.y) for p in pts]
        if len(set(plimb)) < 2:
            return blended_surface(X, Y, pts, self.power)
        dist = self._axis_distance(gt, X.shape)
        fade = np.exp(-dist / (4.0 * self.dem.cell))
        num = np.zeros(X.shape)
        den = np.zeros(X.shape)
        for p, lp in zip(pts, plimb):
            gx, gy = p.gradient()
            plane = p.z + gx * (X - p.x) + gy * (Y - p.y)
            w = 1.0 / np.power((X - p.x) ** 2 + (Y - p.y) ** 2 + 1e-6, self.power / 2.0)
            if lp >= 0:
                w = w * np.where((lab == lp) | (lab < 0), 1.0, fade)
            num += w * plane
            den += w
        return num / den

    def _axis_distance(self, gt, shape):
        """Distance (m) of every cell of the grid to the nearest fold axial trace."""
        ny, nx = shape
        mem = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Byte)
        mem.SetGeoTransform(gt)
        vds = _memory_vector_datasource()
        lyr = vds.CreateLayer("axes", geom_type=ogr.wkbLineString)
        for g in self.fold_axes:
            for part in line_parts(g):
                f = ogr.Feature(lyr.GetLayerDefn())
                f.SetGeometry(ogr.CreateGeometryFromWkb(bytes(part.asWkb())))
                lyr.CreateFeature(f)
        gdal.RasterizeLayer(mem, [1], lyr, burn_values=[1], options=["ALL_TOUCHED=TRUE"])
        prox = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Float32)
        prox.SetGeoTransform(gt)
        gdal.ComputeProximity(mem.GetRasterBand(1), prox.GetRasterBand(1), ["VALUES=1", "DISTUNITS=GEO"])
        return prox.GetRasterBand(1).ReadAsArray().astype(np.float64)

    # -- main --------------------------------------------------------------------------
    def run(self, points):
        extent = self.dem.extent
        blocks = fault_blocks(extent, self.faults, self.snap_tol)
        self._log("Fault blocks: %d" % len(blocks))
        if self.fold_axes:
            limbs = polygonize_lines(self.fold_axes + self.faults, extent, self.snap_tol)
            self.limbs = limbs if len(limbs) > 1 else []
            self._log("Fold limbs (between fold axial traces): %d" % len(self.limbs))

        valid = []
        for p in points:
            if p.z is None:
                p.z = self.dem.sample(p.x, p.y)
            if p.z is None:
                self._log("Point %s skipped: outside DEM / nodata" % p.fid)
                continue
            valid.append(p)
        self.assign_blocks(valid, blocks)
        if self.fit_unconformities:
            n_fit = fit_attitudes(valid, log=self._log)
            if n_fit:
                self._log("Unconformity points with a fitted attitude: %d" % n_fit)
        else:
            for p in valid:
                if p.fit:
                    p.dip, p.dip_dir = 0.0, 0.0

        order = unit_order([(p.upper, p.lower) for p in valid], {p.upper for p in valid if p.contact == CONTACT_I})
        fault_union = QgsGeometry.unaryUnion(self.faults) if self.faults else None
        tol = 1.5 * self.dem.cell
        groups = self.groups(valid)
        # inset unconformities first, then overlap unconformities, then bedding contacts;
        # within a type the younger surface first
        keys = sorted(groups, key=lambda k: (CONTACT_RANK.get(k[3], 2), -order.get(k[0], -1), [str(v) for v in k]))
        barriers = []  # earlier unconformity lines that cut the later ones
        results = []
        reblocked = False
        derived = not self.derive
        self._real_lines = []  # bedding contacts traced from measured points (derived lines may not cross them)
        self._faults_c = None
        gi = -1
        while gi + 1 < len(keys):  # keys of the bedding contacts may be regrouped below
            gi += 1
            key = keys[gi]
            if self._cancelled():
                break
            if self.feedback is not None:
                self.feedback.setProgress(100.0 * gi / max(1, len(keys)))
            if not reblocked and key[3] == CONTACT_C and barriers and self.faults:
                # bedding contacts lie below the unconformities: faults that disappear under them continue there
                reblocked = True
                ext, n_ext = extend_covered_faults(self.faults, [b["geom"] for b in barriers
                                                                 if b["contact"] == CONTACT_U], extent,
                                                   self.snap_tol, max(5.0 * self.dem.cell, 3.0 * self.snap_tol))
                if n_ext:
                    blocks_c = fault_blocks(extent, ext, self.snap_tol)
                    self._log("Faults extended beneath unconformities: %d end(s); fault blocks below them: %d"
                              % (n_ext, len(blocks_c)))
                    if len(blocks_c) > len(blocks):
                        rest = [p for k in keys[gi:] for p in groups[k]]
                        self.assign_blocks(rest, blocks_c)
                        g2 = self.groups(rest)
                        keys = keys[:gi] + sorted(g2, key=lambda k: (CONTACT_RANK.get(k[3], 2), -order.get(k[0], -1),
                                                                     [str(v) for v in k]))
                        groups.update(g2)
                        blocks = blocks_c
                        fault_union = QgsGeometry.unaryUnion(ext)
                        self._faults_c = ext
                        for b in barriers:
                            b["block"] = None  # matched by geometry from now on
                        key = keys[gi]
            if not derived and key[3] == CONTACT_C:
                # boundaries missing in a fault block are derived from a neighbouring boundary and the unit
                # thickness, or from the same boundary in the next block and the fault throw (structure contours
                # renumbered: Bennison ch. 5, Simpson p. 63-72)
                derived = True
                self._real_c_points = [p for k in keys[gi:] if k[3] == CONTACT_C for p in groups[k]]
                extra = self._derive(groups, keys[gi:], blocks, order)
                for k, pts in extra.items():
                    groups[k] = pts
                keys = keys[:gi] + keys[gi:] + sorted(extra, key=lambda k: (-order.get(k[0], -1), [str(v) for v in k]))
            out, parts, kept = self._trace_group(groups[key], key, blocks[key[2]], fault_union, tol, barriers,
                                                 order)  # noqa: F841 (parts / kept kept for callers and tests)
            results.extend(out)
            if key[3] == CONTACT_C:
                self._real_lines.extend(r.geom for r in out if r.method in ("blend", "individual"))
            if key[3] in (CONTACT_U, CONTACT_I):
                # only the unconformity lines that are drawn (pass their points, or all with keep_all) cut later
                # lines: a part of the surface far from any point is not evidence that the younger unit is there
                for r in out:
                    barriers.append(dict(geom=r.geom, surface=groups[key], contact=key[3], upper=key[0],
                                         block=key[2], used=False))
        if self.subcrop:
            self._subcrops(groups, [k for k in keys if k[3] == CONTACT_C], barriers, blocks, order)
        return self._split_unconformities(results, tol)

    # -- derived boundaries (thickness, fault throw) -------------------------------------------------------------
    def _derive(self, groups, keys, blocks, order):
        ckeys = [k for k in keys if k[3] == CONTACT_C and len(k) == 4]
        have = {(k[0], k[1], k[2]): groups[k] for k in ckeys}
        real = set(have)
        pairs = sorted({(k[0], k[1]) for k in ckeys})
        # true thickness of each unit from blocks where both its top and base are known
        samples = {}
        for (u, lo, b) in real:
            for (y, u2, b2) in real:
                if u2 == u and b2 == b:
                    samples.setdefault(u, []).extend(true_thickness_samples(have[(y, u, b)], have[(u, lo, b)],
                                                                            self.power))
        for u, v in samples.items():
            t = robust_thickness(v)
            if t:
                self.thickness_est[u] = (t, len(v))
        thick = {u: t for u, (t, n) in self.thickness_est.items()}
        thick.update({u: t for u, t in self.thickness.items() if t})
        if self.thickness_est:
            self._log("True thickness from the structure contours of top and base (TT = VT cos dip): %s" % ", ".join(
                "%s %.0f m" % (u, t) for u, (t, n) in sorted(self.thickness_est.items())))
        extra = {}

        def put(key, pts, how, note):
            have[key] = pts
            extra[key + (CONTACT_C,)] = pts
            self._log("Derived %s/%s in block %d from the %s (%s)" % (key[0], key[1], key[2], how, note))

        # adjacent fault blocks (sharing a stretch of fault) and points along the shared fault
        adj = {}
        for a in range(len(blocks)):
            for b in range(a + 1, len(blocks)):
                shared = blocks[a].intersection(blocks[b])
                if shared.isEmpty() or shared.length() < 3.0 * self.dem.cell:
                    continue
                L = shared.length()
                pts = [shared.interpolate(L * (i + 0.5) / 12.0).asPoint() for i in range(12)]
                adj[(a, b)] = adj[(b, a)] = [(p.x(), p.y()) for p in pts]

        def throw(a, b):
            """Vertical separation a -> b (height in a minus height in b) from boundaries known in both blocks."""
            d = []
            for (y, u) in pairs:
                if (y, u, a) in real and (y, u, b) in real:
                    for x, yy in adj[(a, b)]:
                        d.append(float(blended_surface(x, yy, have[(y, u, a)], self.power))
                                 - float(blended_surface(x, yy, have[(y, u, b)], self.power)))
            return float(np.median(d)) if d else None

        throws = {}
        for _ in range(4):
            n0 = len(have)
            for (y, u) in pairs:  # top of u
                t = thick.get(u)
                if not t:
                    continue
                for (u2, x) in pairs:
                    if u2 != u:
                        continue
                    for b in range(len(blocks)):
                        top, base = (y, u, b), (u, x, b)
                        if top in have and base not in have:
                            src = [p for p in have[top] if not p.overturned]
                            if src:
                                put(base, [p.shifted(-t / max(math.cos(math.radians(p.dip)), 0.17), u, x, b,
                                                     "thickness") for p in src], "thickness", "%s %.0f m" % (u, t))
                        elif base in have and top not in have:
                            src = [p for p in have[base] if not p.overturned]
                            if src:
                                put(top, [p.shifted(t / max(math.cos(math.radians(p.dip)), 0.17), y, u, b,
                                                    "thickness") for p in src], "thickness", "%s %.0f m" % (u, t))
            for (a, b) in adj:
                for (y, u) in pairs:
                    if (y, u, a) in have and (y, u, b) not in have:
                        if (a, b) not in throws:
                            throws[(a, b)] = throw(a, b)
                        d = throws[(a, b)]
                        if d is None:
                            continue
                        put((y, u, b), [p.shifted(-d, y, u, b, "throw") for p in have[(y, u, a)]], "throw",
                            "vertical separation %.0f m from block %d" % (d, a))
            if len(have) == n0:
                break
        return extra

    def _subcrops(self, groups, ckeys, barriers, blocks, order):
        """Sub-unconformity outcrops (subcrop map, Bennison ch. 3, Lisle ch. 5): where an older boundary meets the
        surface of an overlap unconformity, i.e. where their structure contours have the same height, beneath the
        cover (the unconformity below the ground)."""
        surfaces = {}
        for b in barriers:
            if b["contact"] == CONTACT_U:
                surfaces.setdefault(b["upper"], b["surface"])
        for cover, upts in surfaces.items():
            for k in ckeys:
                if order.get(cover, -1) <= order.get(k[0], -1) or k not in groups:
                    continue
                block = blocks[k[2]] if k[2] < len(blocks) else None
                if block is None:
                    continue
                arr, gt = self.dem.read_window(buffered_rect(block.boundingBox(), 2 * self.dem.cell))
                if arr is None:
                    continue
                ny, nx = arr.shape
                X, Y = np.meshgrid(gt[0] + (np.arange(nx) + 0.5) * gt[1], gt[3] + (np.arange(ny) + 0.5) * gt[5])
                zu = blended_surface(X, Y, upts, self.power)
                field = blended_surface(X, Y, groups[k], self.power) - zu
                field[~(arr - zu > 0)] = np.nan  # only where the unconformity is buried (the cover is above it)
                raw = zero_contours(field, gt)
                if not raw:
                    continue
                lines = QgsGeometry.unaryUnion(raw).mergeLines().intersection(block)
                for part in line_parts(lines):
                    if part.length() > 2.0 * self.dem.cell:
                        self.subcrops.append((part, k[0], k[1], cover))
        if self.subcrops:
            self._log("Subcrop lines (sub-unconformity outcrops): %d" % len(self.subcrops))

    def _trace_group(self, pts, key, block, fault_union, tol, barriers=(), order=None):
        upper, lower, block_id, contact = key[0], key[1], key[2], key[3]
        label = "%s/%s" % (upper, lower or "*")
        win = block.boundingBox()
        if self.max_distance > 0:
            pr = QgsRectangle(pts[0].x, pts[0].y, pts[0].x, pts[0].y)
            for p in pts[1:]:
                pr.combineExtentWith(p.x, p.y)
            pr = buffered_rect(pr, self.max_distance)
            win = win.intersect(pr)
        win = buffered_rect(win, 2 * self.dem.cell)
        arr, gt = self.dem.read_window(win)
        if arr is None:
            return [], [], set()
        ny, nx = arr.shape
        xs = gt[0] + (np.arange(nx) + 0.5) * gt[1]
        ys = gt[3] + (np.arange(ny) + 0.5) * gt[5]
        X, Y = np.meshgrid(xs, ys)
        field = arr - self._surface(X, Y, pts, gt)

        raw = zero_contours(field, gt)
        if not raw:
            self._log("No outcrop line found for %s (block %d)" % (label, block_id))
            return [], [], set()
        lines = QgsGeometry.unaryUnion(raw).mergeLines()
        lines = lines.intersection(block)
        if fault_union is not None:
            lines = lines.difference(fault_union)
        if self.max_distance > 0:
            reach = QgsGeometry.unaryUnion(
                [QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y)).buffer(self.max_distance, 24) for p in pts]
            )
            lines = lines.intersection(reach)

        parts = line_parts(lines)
        # re-merge pieces split only by noding (not by faults)
        if len(parts) > 1:
            merged = QgsGeometry.unaryUnion(parts).mergeLines()
            if fault_union is not None:
                merged = merged.difference(fault_union)
            parts = line_parts(merged)

        active = [b for b in barriers
                  if (b["block"] == block_id if b["block"] is not None else b["geom"].intersects(block))
                  and b["upper"] != upper
                  and order.get(b["upper"], 1 << 30) > order.get(upper, -1)]
        if active:
            parts = self._truncate(parts, active, tol)

        out, kept = [], set()
        how = pts[0].derived if all(p.derived for p in pts) else None  # a boundary derived from another one
        pgeoms = [(p, QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))) for p in pts if not p.derived]
        real = near = None
        if how:
            if getattr(self, "_real_lines", None):
                real = QgsGeometry.unaryUnion(self._real_lines)
            # a derived line is drawn only close to measured bedding contacts of its block (structure contours
            # are extended only as far as the data justify: Bennison p. 10, Lisle 2.15)
            ext = self.dem.extent
            r = 0.1 * max(ext.width(), ext.height())
            near_pts = [QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y)) for p in getattr(self, "_real_c_points", [])
                        if block.contains(QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y)))]
            near = QgsGeometry.unaryUnion([g.buffer(r, 12) for g in near_pts]) if near_pts else QgsGeometry()
        for k, part in enumerate(parts):
            if part.length() <= max(self.min_length, 0.0):
                continue
            if how and (near is None or near.isEmpty() or not near.contains(part)):
                continue
            if real is not None and part.crosses(real):
                # contacts of a conformable sequence never cross: a derived line crossing a contact traced from
                # measured points contradicts them and is not drawn
                continue
            hit = [p for p, g in pgeoms if part.distance(g) <= tol]
            if not hit and not self.keep_all and not how:
                continue
            kept.add(k)
            side = _upper_side(part, pts, self.power, arr, gt, self.dem.cell)
            out.append(
                TraceResult(
                    part,
                    upper,
                    lower,
                    block_id,
                    hit,
                    side,
                    how or ("individual" if self.method == METHOD_INDIVIDUAL else "blend"),
                    contact,
                    pts,
                )
            )
        if not any(r.points for r in out) and not how:
            self._log("Traced line for %s (block %d) does not pass its points" % (label, block_id))
        if self.connect_gap > 0 and len(out) > 1:
            stops = [b["geom"] for b in active]
            out = self._join_pieces(out, block, fault_union, tol, stops)
            for r in out:
                if not r.upper_side:
                    r.upper_side = _upper_side(r.geom, pts, self.power, arr, gt, self.dem.cell)
        return out, parts, kept

    def _truncate(self, parts, active, tol):
        """Cut *parts* by earlier unconformity lines; drop the pieces on the younger side."""
        cut = QgsGeometry.unaryUnion([b["geom"] for b in active])
        cutter = cut.buffer(max(self.dem.cell * 0.02, 1e-3), 2)
        step = 3.0 * self.dem.cell
        out = []
        for part in parts:
            if not part.intersects(cutter) and part.distance(cut) > tol:
                out.append(part)
                continue
            for piece in line_parts(part.difference(cutter)):
                vs = polyline_xy(piece)
                if len(vs) < 2:
                    continue
                L = piece.length()
                drop = False
                for end, at in ((vs[0], min(step, L / 3.0)), (vs[-1], max(L - step, 2.0 * L / 3.0))):
                    eg = QgsGeometry.fromPointXY(QgsPointXY(end))
                    near = [b for b in active if b["geom"].distance(eg) <= tol]
                    if not near:
                        continue
                    sp = piece.interpolate(at).asPoint()
                    for b in near:
                        b["used"] = True
                        f = self._field_at(sp.x(), sp.y(), b["surface"])
                        if f is None:
                            continue
                        if (f < 0) if younger_below(b["surface"]) else (f > 0):
                            drop = True
                if not drop:
                    out.append(piece)
        # pieces split by the cutter but not by noding are merged back
        if len(out) > 1:
            out = line_parts(QgsGeometry.unaryUnion(out).mergeLines())
        return out

    def _split_unconformities(self, results, tol):
        """Split unconformity lines where other lines end on them and give each piece its lower unit."""
        ends = []
        for r in results:
            for part in line_parts(r.geom):
                vs = polyline_xy(part)
                if len(vs) >= 2 and vs[0] != vs[-1]:
                    ends.extend([(QgsPointXY(vs[0]), r), (QgsPointXY(vs[-1]), r)])
        fault_pts = []
        for fg in (self._faults_c or self.faults or []):
            for part in line_parts(fg):
                vs = polyline_xy(part)
                if len(vs) >= 2:
                    fault_pts.extend([QgsGeometry.fromPointXY(QgsPointXY(*vs[0])),
                                      QgsGeometry.fromPointXY(QgsPointXY(*vs[-1]))])
            for r in results:
                if r.contact in (CONTACT_U, CONTACT_I):
                    x = r.geom.intersection(fg)
                    if not x.isEmpty():
                        fault_pts.extend(QgsGeometry.fromPointXY(QgsPointXY(v.x(), v.y())) for v in x.vertices())
        out = []
        for r in results:
            if r.contact not in (CONTACT_U, CONTACT_I):
                out.append(r)
                continue
            pieces = []
            for part in line_parts(r.geom):
                dists = [part.lineLocatePoint(QgsGeometry.fromPointXY(pt)) for pt, o in ends
                         if o is not r and part.distance(QgsGeometry.fromPointXY(pt)) <= tol]
                # the unit below an unconformity changes across a fault too (the fault may end beneath it)
                for fg in fault_pts:
                    if part.distance(fg) <= tol:
                        dists.append(part.lineLocatePoint(fg))
                pieces.extend(split_at_distances(part, dists, tol))
            by_lower = {}
            for piece in pieces:
                lo, hit = self._lower_of(piece, r, results, tol)
                by_lower.setdefault(lo, ([], []))
                by_lower[lo][0].append(piece)
                by_lower[lo][1].extend(p for p in hit if p not in by_lower[lo][1])
            for lo in sorted(by_lower, key=str):
                geoms, hit = by_lower[lo]
                g = QgsGeometry.unaryUnion(geoms).mergeLines() if len(geoms) > 1 else geoms[0]
                for part in line_parts(g):
                    nr = TraceResult(part, r.upper, lo, r.block,
                                     [p for p in hit if part.distance(QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))) <= tol],
                                     r.upper_side, r.method, r.contact, r.surface)
                    nr.joined = r.joined
                    out.append(nr)
        return out

    def _lower_of(self, piece, r, results, tol):
        """(lower unit, points on the piece) of an unconformity piece."""
        hit = [p for p in r.surface if piece.distance(QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))) <= tol]
        if hit:
            votes = {}
            for p in hit:
                votes[p.lower] = votes.get(p.lower, 0) + 1
            return max(sorted(votes), key=lambda k: votes[k]), hit
        # the unit below = the side of a bedding line that ends on this piece
        vs = polyline_xy(piece)
        L = piece.length()
        step = min(3.0 * self.dem.cell, L / 3.0)
        for end, at in ((vs[0], step), (vs[-1], L - step)):
            eg = QgsGeometry.fromPointXY(QgsPointXY(end))
            for o in results:
                if o is r or o.contact != CONTACT_C or not o.upper or not o.lower:
                    continue
                if o.geom.distance(eg) > tol:
                    continue
                sp = piece.interpolate(at).asPoint()
                f = self._field_at(sp.x(), sp.y(), o.surface)
                if f is None:
                    continue
                above = (f > 0) != younger_below(o.surface)
                return (o.upper if above else o.lower), []
        # otherwise the nearest point of the surface
        mid = piece.interpolate(L / 2.0)
        best = min(r.surface, key=lambda p: mid.distance(QgsGeometry.fromPointXY(QgsPointXY(p.x, p.y))))
        return best.lower, []

    def _join_pieces(self, pieces, block, fault_union, tol, stops=()):
        """Join pieces of the same boundary end to end across gaps <= connect_gap.

        Ends lying on a fault, on the block edge or on an earlier unconformity are final and never joined.
        """
        barrier = [block.convertToType(GEOM_LINE, True)]
        if fault_union is not None:
            barrier.append(fault_union)
        barrier.extend(stops)
        barrier = QgsGeometry.unaryUnion([b for b in barrier if b is not None and not b.isEmpty()])

        def free_ends(geom):
            vs = polyline_xy(geom)
            if len(vs) < 2 or vs[0] == vs[-1]:
                return []
            ends = []
            for idx, v in ((0, vs[0]), (1, vs[-1])):
                if barrier.isEmpty() or QgsGeometry.fromPointXY(v).distance(barrier) > tol:
                    ends.append((idx, QgsPointXY(v)))
            return ends

        while True:
            best = None
            for i in range(len(pieces)):
                for j in range(i + 1, len(pieces)):
                    for ei, pi in free_ends(pieces[i].geom):
                        for ej, pj in free_ends(pieces[j].geom):
                            d = math.hypot(pi.x() - pj.x(), pi.y() - pj.y())
                            if d <= self.connect_gap and (best is None or d < best[0]):
                                best = (d, i, ei, j, ej)
            if best is None:
                return pieces
            _, i, ei, j, ej = best
            a = list(polyline_xy(pieces[i].geom))
            b = list(polyline_xy(pieces[j].geom))
            if ei == 0:
                a.reverse()
            if ej == 1:
                b.reverse()
            joined = QgsGeometry.fromPolylineXY(a + b)
            pi_, pj_ = pieces[i], pieces[j]
            merged = TraceResult(
                joined,
                pi_.upper,
                pi_.lower,
                pi_.block,
                pi_.points + [p for p in pj_.points if p not in pi_.points],
                "",  # recomputed by the caller
                pi_.method,
                pi_.contact,
                pi_.surface,
            )
            merged.joined = True
            pieces = [p for k, p in enumerate(pieces) if k not in (i, j)] + [merged]
