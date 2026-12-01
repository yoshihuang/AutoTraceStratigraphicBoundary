# -*- coding: utf-8 -*-
"""Turn QGIS layers into model inputs (contacts, attitudes, faults, DEM)."""
import math

import numpy as np
from osgeo import gdal, ogr

from qgis.core import QgsFeature, QgsGeometry, QgsPointXY, QgsSpatialIndex

from .geom_utils import line_parts, polygon_parts, polyline_xy
from .model3d import Topography


def read_topography(dem_path, band, extent, crs_wkt=None, max_cells=600):
    """DEM resampled to <= max_cells per side over *extent* (x0, y0, x1, y1), in crs_wkt."""
    x0, y0, x1, y1 = extent
    res = max(x1 - x0, y1 - y0) / float(max_cells)
    opts = dict(format="MEM", outputBounds=(x0, y0, x1, y1), xRes=res, yRes=res,
                resampleAlg="bilinear", dstNodata=-1e30)
    if crs_wkt:
        opts["dstSRS"] = crs_wkt
    src = gdal.Open(dem_path)
    if src is None:
        raise IOError("Cannot open DEM: %s" % dem_path)
    nd = src.GetRasterBand(band).GetNoDataValue()
    if nd is not None:
        opts["srcNodata"] = nd
    ds = gdal.Warp("", src, **opts)
    if ds is None:
        raise IOError("Cannot resample DEM: %s" % dem_path)
    arr = ds.GetRasterBand(band).ReadAsArray().astype(np.float64)
    arr[arr <= -1e29] = np.nan
    if nd is not None:
        arr[arr == nd] = np.nan
    return Topography(arr, ds.GetGeoTransform())


def rasterize_mask(geoms, gt, shape):
    """Boolean grid (shape, GDAL geotransform gt) that is True inside the polygons *geoms*."""
    ny, nx = shape
    ds = gdal.GetDriverByName("MEM").Create("", nx, ny, 1, gdal.GDT_Byte)
    ds.SetGeoTransform(gt)
    from .tracer import _memory_vector_datasource

    vds = _memory_vector_datasource()
    lyr = vds.CreateLayer("mask", geom_type=ogr.wkbMultiPolygon)
    for g in geoms:
        og = ogr.CreateGeometryFromWkb(bytes(g.asWkb()))
        if og is None:
            continue
        f = ogr.Feature(lyr.GetLayerDefn())
        f.SetGeometry(og)
        lyr.CreateFeature(f)
    gdal.RasterizeLayer(ds, [1], lyr, burn_values=[1])
    return ds.GetRasterBand(1).ReadAsArray() > 0


def sample_line(geom, step):
    """Points every *step* along all parts of a line geometry."""
    out = []
    for part in line_parts(geom):
        L = part.length()
        n = max(1, int(math.ceil(L / step)))
        for i in range(n + 1):
            p = part.interpolate(L * i / n).asPoint()
            out.append((p.x(), p.y()))
    return out


def contacts_from_geology(polys, faults, topo, step, fault_tol):
    """Interface points from shared edges of geology polygons.

    polys: list of (QgsGeometry, unit index). Edges along faults are dropped.
    Returns list of (x, y, z, ua, ub).
    """
    idx = QgsSpatialIndex()
    for i, (g, _) in enumerate(polys):
        f = QgsFeature(i)
        f.setGeometry(g)
        idx.addFeature(f)
    fault_zone = None
    if faults:
        fault_zone = QgsGeometry.unaryUnion(faults).buffer(fault_tol, 4)
    out = []
    seen = set()
    for i, (gi, ui) in enumerate(polys):
        for j in idx.intersects(gi.boundingBox()):
            if j <= i or (i, j) in seen:
                continue
            gj, uj = polys[j]
            if ui == uj:
                continue
            seen.add((i, j))
            shared = gi.intersection(gj)
            lines = [p for p in line_parts(shared)]
            if not lines:
                continue
            shared = QgsGeometry.unaryUnion(lines)
            if fault_zone is not None:
                shared = shared.difference(fault_zone)
            for x, y in sample_line(shared, step):
                out.append((x, y, float(topo(x, y)), ui, uj))
    return out


def known_contact_pairs(polys, faults, fault_tol, min_len=1.0):
    """Unit pairs whose contact is seen on the map: polygons of the two units share a boundary that does not run
    along a fault. polys: [(QgsGeometry, unit index)]. Returns {frozenset((ua, ub))}."""
    idx = QgsSpatialIndex()
    for i, (g, _) in enumerate(polys):
        f = QgsFeature(i)
        f.setGeometry(g)
        idx.addFeature(f)
    zone = QgsGeometry.unaryUnion(faults).buffer(fault_tol, 4) if faults else None
    out = set()
    for i, (gi, ui) in enumerate(polys):
        for j in idx.intersects(gi.boundingBox()):
            if j <= i:
                continue
            gj, uj = polys[j]
            if ui == uj or frozenset((ui, uj)) in out:
                continue
            lines = line_parts(gi.intersection(gj))
            if not lines:
                continue
            shared = QgsGeometry.unaryUnion(lines)
            if zone is not None:
                shared = shared.difference(zone)
            if shared is not None and not shared.isEmpty() and shared.length() >= min_len:
                out.add(frozenset((ui, uj)))
    return out


def attitude_normal(dip, dipdir, overturned=False):
    de, th = math.radians(float(dip)), math.radians(float(dipdir))
    n = (math.sin(de) * math.sin(th), math.sin(de) * math.cos(th), math.cos(de))
    return tuple(-v for v in n) if overturned else n


def unit_at(polys, index, x, y):
    g = QgsGeometry.fromPointXY(QgsPointXY(x, y))
    for i in index.intersects(g.boundingBox()):
        if polys[i][0].contains(g):
            return polys[i][1]
    return None


def polygon_index(polys):
    idx = QgsSpatialIndex()
    for i, (g, _) in enumerate(polys):
        f = QgsFeature(i)
        f.setGeometry(g)
        idx.addFeature(f)
    return idx


def rings_of(geom):
    rings = []
    for part in polygon_parts(geom):
        for ring in part.asPolygon():
            rings.append(np.array([(p.x(), p.y()) for p in ring]))
    return rings


def trace_xy(geom):
    pts = []
    for part in line_parts(geom):
        pts.append([(p.x(), p.y()) for p in polyline_xy(part)])
    return pts


def hinge_normal(trend, plunge):
    """Upward bedding normal at a fold hinge: the bed contains the fold axis (trend / plunge)."""
    t, p = math.radians(float(trend)), math.radians(float(plunge))
    axis = np.array([math.cos(p) * math.sin(t), math.cos(p) * math.cos(t), -math.sin(p)])
    across = np.array([math.cos(t), -math.sin(t), 0.0])
    n = np.cross(axis, across)
    n /= np.linalg.norm(n)
    return tuple(-n if n[2] < 0 else n)


FAULT_NORMAL, FAULT_REVERSE = "normal", "reverse"


def fault_kind(*texts):
    """'reverse' (reverse / thrust, 逆斷層 / 逆衝 / 逆移), 'normal' (正斷層 / 正移) or None, from any text of the
    fault record (type, name, note, code)."""
    t = " ".join(str(x) for x in texts if x is not None).lower()
    if any(k in t for k in ("逆斷層", "逆断层", "逆衝", "逆冲", "逆移", "衝上", "reverse", "thrust")):
        return FAULT_REVERSE
    if any(k in t for k in ("正斷層", "正断层", "正移", "normal")):
        return FAULT_NORMAL
    return None


def trace_right_normal(trace):
    """Length-weighted right-hand normal (unit vector) of a polyline trace."""
    a = np.asarray(trace, dtype=np.float64)
    d = np.diff(a, axis=0)
    sx, sy = float(d[:, 1].sum()), float(-d[:, 0].sum())
    n = math.hypot(sx, sy) or 1.0
    return sx / n, sy / n


def younger_side(trace, polys, pidx, units, dist):
    """+1 when the units right of the trace (in its digitized direction) are the younger ones, -1 when those on the
    left are, 0 when the map does not tell. Units are compared on both sides of every segment, *dist* away, only
    between bedded units of the same series (a cover or a valley fill beside a fault says nothing of its throw)."""
    vote = total = 0.0
    for (x0, y0), (x1, y1) in zip(trace[:-1], trace[1:]):
        L = math.hypot(x1 - x0, y1 - y0)
        if L <= 0:
            continue
        nx, ny = (y1 - y0) / L, -(x1 - x0) / L
        for t in (0.25, 0.5, 0.75):
            mx, my = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
            r = unit_at(polys, pidx, mx + nx * dist, my + ny * dist)
            l_ = unit_at(polys, pidx, mx - nx * dist, my - ny * dist)
            if r is None or l_ is None or r == l_:
                continue
            ur, ul = units[r], units[l_]
            if ur.kind != "sed" or ul.kind != "sed" or ur.series != ul.series or ur.order == ul.order:
                continue
            w = L / 3.0
            vote += w if ur.order > ul.order else -w
            total += w
    if total <= 0 or abs(vote) < 0.2 * total:
        return 0
    return 1 if vote > 0 else -1


FOLD_ANTICLINE, FOLD_SYNCLINE = 1, -1


def fold_sense(*texts):
    """+1 anticline / antiform, -1 syncline / synform, 0 unknown, from any text of the fold record
    (type, name, note, code)."""
    t = " ".join(str(x) for x in texts if x is not None).lower()
    if any(k in t for k in ("向斜", "syncline", "synform", "向形")):
        return FOLD_SYNCLINE
    if any(k in t for k in ("背斜", "anticline", "antiform", "背形")):
        return FOLD_ANTICLINE
    return 0


def _limb_dip(real, x, y, side_vec, dipdir, radius):
    """Median dip of the real attitudes within radius of (x, y), on the given side of the axis and dipping
    roughly towards dipdir; None if there are none."""
    dips = []
    for g in real:
        dx, dy = g[0] - x, g[1] - y
        if dx * dx + dy * dy > radius * radius:
            continue
        nx, ny, nz = g[3], g[4], g[5]
        dip = math.degrees(math.acos(max(-1.0, min(1.0, abs(nz)))))
        if dip < 1.0:
            continue
        dd = math.degrees(math.atan2(nx, ny)) % 360
        diff = abs((dd - dipdir + 180.0) % 360.0 - 180.0)
        if diff <= 60.0:
            dips.append(dip)
    if not dips:
        return None
    return float(np.median(dips))


def fold_constraints(traces, trend, plunge, topo, step, polys, pidx, max_pts=40, sense=0, real=(), offset=None,
                     limb_dip=None):
    """Attitude constraints sampled along a fold axial trace.

    traces: list of [(x, y), ...]; trend None = local direction of the trace.
    At the hinge the bedding contains the fold axis. With a known sense (anticline +1 / syncline -1) the limbs
    are constrained too, at *offset* on each side: beds dip away from an anticline and towards a syncline, with
    the median dip of the attitudes measured on that limb (*real*, within 2.5 km and dipping that way); a limb
    without attitudes is not constrained (unless *limb_dip* is given).
    Returns (x, y, z, nx, ny, nz, unit index) tuples like attitude points.
    """
    out = []
    offset = offset or max(300.0, step * 0.5)
    for pts in traces:
        g = QgsGeometry.fromPolylineXY([QgsPointXY(x, y) for x, y in pts])
        L = g.length()
        if L <= 0:
            continue
        n = int(min(max_pts, max(2, math.ceil(L / step))))
        for i in range(n + 1):
            d = L * i / n
            p = g.interpolate(d).asPoint()
            a = g.interpolate(max(0.0, d - step * 0.5)).asPoint()
            b = g.interpolate(min(L, d + step * 0.5)).asPoint()
            local = math.degrees(math.atan2(b.x() - a.x(), b.y() - a.y())) % 360
            tr_ = local if trend is None else trend
            nx, ny, nz = hinge_normal(tr_, plunge or 0.0)
            ui = unit_at(polys, pidx, p.x(), p.y())
            out.append((p.x(), p.y(), float(topo(p.x(), p.y())), nx, ny, nz, ui))
            if not sense:
                continue
            for side in (90.0, -90.0):
                az = (local + side) % 360  # from the axis towards this limb
                sx, sy = math.sin(math.radians(az)), math.cos(math.radians(az))
                qx, qy = p.x() + sx * offset, p.y() + sy * offset
                dipdir = az if sense > 0 else (az + 180.0) % 360
                dip = _limb_dip(real, qx, qy, (sx, sy), dipdir, 2500.0)
                if dip is None:
                    if not limb_dip:
                        continue  # no attitude on this limb: the limb is not constrained
                    dip = limb_dip
                lx, ly, lz = attitude_normal(min(max(dip, 3.0), 75.0), dipdir)
                out.append((qx, qy, float(topo(qx, qy)), lx, ly, lz, unit_at(polys, pidx, qx, qy)))
    return out
