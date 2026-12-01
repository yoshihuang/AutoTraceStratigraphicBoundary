# -*- coding: utf-8 -*-
"""Geometry from a GeoModel: unit solids, horizons, fault planes, terrain, sections."""
import math
import re

import numpy as np

from .mesh import Grid, grid_surface, isosurface
from .model3d import AIR, NONE


def nice_interval(rng, target=8):
    r = rng / float(target)
    for s in (1, 2, 5, 10, 20, 25, 50, 100, 200, 250, 500, 1000, 2000, 5000):
        if s >= r:
            return s
    return 10000


def model_grid(model, cell):
    """Cell-centred grid with one node row outside the model box on every side.

    The box faces then lie half-way between two node rows, so the contacts on the
    faces are interpolated smoothly (no stair steps) and the solids close on the box.
    """
    x0, y0, x1, y1 = model.extent
    nx = max(2, int(round((x1 - x0) / cell)))
    ny = max(2, int(round((y1 - y0) / cell)))
    dx, dy = (x1 - x0) / nx, (y1 - y0) / ny
    ztop = model.topo.max + cell
    dz = max(cell * 0.5, (ztop - model.zbase) / 60.0)
    nz = int(math.ceil((ztop - model.zbase) / dz))
    return Grid(x0 - dx / 2.0, y0 - dy / 2.0, model.zbase - dz / 2.0, dx, dy, dz, nx + 2, ny + 2, nz + 2)


def unit_solids(model, cell, progress=None):
    """{unit index: (verts, faces)} closed meshes clipped by topography and the model box."""
    grid = model_grid(model, cell)
    X, Y, Z = grid.nodes()
    x0, y0, x1, y1 = model.extent
    box = np.minimum.reduce([X - x0, x1 - X, Y - y0, y1 - Y, Z - model.zbase])
    ground = model.topo(X.ravel(), Y.ravel()).reshape(X.shape) - Z
    clip = np.minimum(box, ground)
    out = {}
    for n, ui in enumerate(range(len(model.units))):
        if progress:
            progress(n / float(len(model.units)))
        g = model.unit_inside(ui, X.ravel(), Y.ravel(), Z.ravel()).reshape(X.shape)
        g = np.minimum(g, clip)
        if not (g > 0).any():
            continue
        verts, faces = isosurface(grid, g, 0.0)
        if len(faces):
            out[ui] = (verts, faces)
    return out


def horizons(model, cell):
    """[(series id, unit below, unit above, level, verts, faces)] below the ground surface."""
    grid = model_grid(model, cell)
    X, Y, Z = grid.nodes()
    x0, y0, x1, y1 = model.extent
    inside = (X >= x0) & (X <= x1) & (Y >= y0) & (Y <= y1) & (Z >= model.zbase)
    ground = model.topo(X.ravel(), Y.ravel()).reshape(X.shape)
    inside &= Z <= ground
    for ui, depth in model.fills:  # no horizons inside valley fills
        inside &= Z <= ground - depth(X.ravel(), Y.ravel()).reshape(X.shape)
    res = []
    for S in model.series:
        if S.field is None:
            continue
        f = model.field_value(S, X.ravel(), Y.ravel(), Z.ravel()).reshape(X.shape)
        valid = inside.copy()
        covers = getattr(model, "covers", {})
        if S.sid in covers:
            valid &= covers[S.sid](X.ravel(), Y.ravel()).reshape(X.shape) > 0
        for T in model.series:
            if T.sid > S.sid and T.field is not None:
                absent = model.field_value(T, X.ravel(), Y.ravel(), Z.ravel()).reshape(X.shape) < T.levels[0]
                if T.sid in covers:
                    absent |= covers[T.sid](X.ravel(), Y.ravel()).reshape(X.shape) <= 0
                valid &= absent
        start = 1 if S.is_base else 0
        for k in range(start, len(S.levels)):
            below = S.units[k - 1] if k > 0 else None
            above = S.units[k] if k < len(S.units) else None
            if S.is_base:
                below, above = S.units[k - 1], S.units[k]
            v = np.where(valid, f - S.levels[k], np.nan)
            verts, faces = isosurface(grid, v, 0.0)
            if len(faces):
                res.append((S.sid, below, above, S.levels[k], verts, faces))
    return res


def fault_planes(model, step):
    """[(Fault, verts, faces)]: each trace projected down-dip to the model base."""
    out = []
    for flt in model.faults:
        tr = np.array(flt.trace)
        pts = [tr[0]]
        for a, b in zip(tr[:-1], tr[1:]):
            n = max(1, int(math.ceil(np.hypot(*(b - a)) / step)))
            for i in range(1, n + 1):
                pts.append(a + (b - a) * i / n)
        pts = np.array(pts)
        zt = model.topo(pts[:, 0], pts[:, 1])
        horiz = (zt - model.zbase) / max(math.tan(math.radians(flt.dip)), 1e-3)
        bot = pts + np.outer(horiz, flt.dip_vec)
        n = len(pts)
        verts = np.vstack([np.column_stack([pts, zt]), np.column_stack([bot, np.full(n, model.zbase)])])
        i = np.arange(n - 1)
        faces = np.concatenate([np.column_stack([i, i + 1, n + i + 1]), np.column_stack([i, n + i + 1, n + i])])
        out.append((flt, verts, faces))
    return out


def terrain(model, n=160):
    """Ground surface mesh and the unit at each face."""
    x0, y0, x1, y1 = model.extent
    s = max(x1 - x0, y1 - y0) / float(n)
    xs = np.linspace(x0, x1, int(round((x1 - x0) / s)) + 1)
    ys = np.linspace(y0, y1, int(round((y1 - y0) / s)) + 1)
    X, Y = np.meshgrid(xs, ys)
    Z = model.topo(X.ravel(), Y.ravel()).reshape(X.shape)
    verts, faces = grid_surface(xs, ys, Z)
    cen = verts[faces].mean(axis=1)
    units = model.unit_index(cen[:, 0], cen[:, 1], cen[:, 2] - 0.5, clip_topo=False)
    return verts, faces, units


# ----------------------------------------------------------------------------- sections
def end_labels(name):
    """'A-A'' / 'A–A'' / 'A A'' -> ('A', "A'"); 'A' -> ('A', "A'")."""
    n = str(name).strip()
    m = re.match(r"^(.+?)\s*[-–—~ ]\s*(.+)$", n)
    if m and m.group(2).rstrip("'’′") == m.group(1).rstrip("'’′"):
        return m.group(1), m.group(2)
    return n, n + "'"


class Section(object):
    def __init__(self, name, pts):
        self.name = name
        self.start, self.end = end_labels(name)
        self.title = "%s–%s" % (self.start, self.end)
        self.pts = np.array(pts, dtype=np.float64)
        seg = np.hypot(*(self.pts[1:] - self.pts[:-1]).T)
        self.cum = np.concatenate([[0.0], np.cumsum(seg)])
        self.length = float(self.cum[-1])

    def at(self, s):
        s = np.clip(np.asarray(s, dtype=np.float64), 0, self.length)
        x = np.interp(s, self.cum, self.pts[:, 0])
        y = np.interp(s, self.cum, self.pts[:, 1])
        return x, y


def _dist_points_to_polyline(P, line):
    """Minimum distance from points P (n, 2) to a polyline (m, 2)."""
    best = np.full(len(P), np.inf)
    for a, b in zip(line[:-1], line[1:]):
        d = b - a
        L2 = float(d @ d)
        t = np.zeros(len(P)) if L2 == 0 else np.clip(((P - a) @ d) / L2, 0.0, 1.0)
        q = a + t[:, None] * d
        best = np.minimum(best, np.hypot(P[:, 0] - q[:, 0], P[:, 1] - q[:, 1]))
    return best


def crosses_section(flt, sec, tol):
    """True when the map trace of the fault meets the section line (within tol)."""
    tr = np.array(flt.trace, dtype=np.float64)
    pts = [tr[0]]
    for a, b in zip(tr[:-1], tr[1:]):
        n = max(1, int(math.ceil(np.hypot(*(b - a)) / max(tol, 1.0))))
        pts.extend(a + (b - a) * i / n for i in range(1, n + 1))
    return bool(_dist_points_to_polyline(np.array(pts), sec.pts).min() <= tol)


def section_raster(model, sec, ncols=600, nrows=None):
    """Unit index raster of a section: rows from ztop (row 0) down to the model base."""
    ds = sec.length / ncols
    s = (np.arange(ncols) + 0.5) * ds
    x, y = sec.at(s)
    ground = model.topo(x, y)
    zt = float(ground.max())
    step = nice_interval(zt - model.zbase)
    ztop = math.ceil((zt + 0.05 * (zt - model.zbase)) / step) * step
    if nrows is None:
        # rows fine enough for thin near-surface units (valley fills, terrace covers): about 1/40 of the relief
        relief = max(float(ground.max() - ground.min()), 1.0)
        target = min(ds, max(2.0, relief / 40.0))
        nrows = int(max(80, min(1500, round((ztop - model.zbase) / target))))
    dz = (ztop - model.zbase) / nrows
    zc = ztop - (np.arange(nrows) + 0.5) * dz
    S, Zc = np.meshgrid(s, zc)
    G = np.interp(S, s, ground)
    Xg, Yg = sec.at(S.ravel())
    # cells cut by the ground take the unit just below the ground (the polygons are clipped to the profile later)
    Ze = np.minimum(Zc, G - 0.25 * dz)
    U = model.unit_index(Xg, Yg, Ze.ravel(), clip_topo=False).reshape(nrows, ncols)
    U[Zc - 0.5 * dz > G] = AIR
    # finer ground profile
    sp = np.linspace(0, sec.length, max(2, ncols * 2 + 1))
    xp, yp = sec.at(sp)
    profile = np.column_stack([sp, model.topo(xp, yp)])
    fvals = {id(flt): flt.value(Xg, Yg, Zc.ravel()).reshape(nrows, ncols) for flt in model.faults}
    if getattr(model, "known_pairs", None) is not None:
        _blank_unknown_packages(model, U, Xg, Yg, Zc.ravel())
    # fault traces: zero crossings of each fault function in every column
    traces = []
    for flt in model.faults:
        # a fault with no dip direction is drawn only where its map trace crosses the section line: the side it
        # dips to is a guess, so its intersection with the section at depth would be too
        if not getattr(flt, "dipdir_known", True) and not crosses_section(flt, sec, 2.0 * ds):
            continue
        fv = fvals[id(flt)].copy()
        # beyond the ends of its trace the offset of a fault fades out over its tip zone: the fault is drawn there
        # as long as it still offsets the layers visibly (>= 5 m), so every offset in the section has its fault line
        ov = flt.overshoot(Xg, Yg, Zc.ravel()).reshape(nrows, ncols)
        d_max = max([abs(d) for S in model.series for f2, d in getattr(S, "drifts", []) if f2 is flt] or [0.0])
        weight = np.clip(1.0 - ov / getattr(flt, "taper", 1.0), 0.0, 1.0)
        fv[(ov > 0) & (d_max * weight < 5.0)] = np.nan
        # a fault is drawn only through the units it displaces (a fault is younger than the youngest beds it cuts
        # and older than those it does not: Bennison ch. 5): bedded units of the series it offsets (> 3 m, as in
        # geomap-workbench) and any unit, valley fills and terraces included, that the map shows it cutting; it
        # ends at an unconformity whose cover it does not displace and at the base of fills it does not cross
        cut = {S.sid for S in model.series for f2, d in getattr(S, "drifts", []) if f2 is flt and abs(d) > 3.0}
        on_map = getattr(flt, "units_cut", None) or set()
        if cut or on_map:
            ok = np.array([(u.kind == "sed" and u.series in cut) or i in on_map for i, u in enumerate(model.units)]
                          + [True], dtype=bool)
            uu = np.where(U >= 0, U, len(model.units))
            fv[(U >= 0) & ~ok[uu]] = np.nan
        pts = []
        for c in range(ncols):
            col = fv[:, c]
            ok = np.isfinite(col[:-1]) & np.isfinite(col[1:])
            ch = np.where(ok & (np.sign(col[:-1]) != np.sign(col[1:])))[0]
            if len(ch) == 0:
                pts.append(None)
                continue
            r = ch[0]
            t = col[r] / (col[r] - col[r + 1])
            z = zc[r] - t * dz
            pts.append((s[c], z) if z <= ground[c] + 1e-6 else None)
        run = []
        for p in pts + [None]:
            if p is None:
                if len(run) >= 2:
                    traces.append((flt, run, (_terminations(U, ds, dz, zc, run),
                                              _visible_offset(model, sec, run, 2.0 * ds))))
                run = []
            else:
                run.append(p)
    traces = _tidy_fault_traces(traces, s, ground, dz)
    return dict(U=U, ds=ds, dz=dz, ztop=ztop, zbase=model.zbase, profile=profile, faults=traces, s=s)


def unknown_interfaces(model):
    """Interfaces between adjacent units of a series whose contact no data shows (model.known_pairs):
    [(series id, lower unit, upper unit)]."""
    known = getattr(model, "known_pairs", None)
    if known is None:
        return []
    return [(S.sid, a, b) for S in model.series for a, b in zip(S.units[:-1], S.units[1:])
            if frozenset((a, b)) not in known]


def _block_signature(model, faults, X, Y, Z):
    """Fault block of points: for each fault that offsets the layers, +1 / -1 on its hanging / foot wall where the
    fault exists (alongside its trace and in its tip zone), 0 elsewhere (that fault does not separate blocks there).
    The sides follow the dip of the faults, so block boundaries at depth are the fault surfaces."""
    sig = np.zeros((len(faults), len(X)), dtype=np.int8)
    for i, f in enumerate(faults):
        v, ov = f._eval(X, Y, Z)
        live = ov < getattr(f, "taper", 1.0)
        sig[i] = np.where(live, np.where(v > 0, 1, -1), 0)
    return sig


def _blank_unknown_packages(model, U, X, Y, Z):
    """Units below a contact that no data shows (an unknown interface of a series) are drawn in a section only where
    they are connected to their own outcrop on this section line: from the ground cells where the map shows one of
    these units, through cells of these units, without crossing a fault that offsets the layers. Elsewhere (beneath
    the younger units, beneath valley fills, across faults) they are left undrawn, and so is the unknown contact.
    The undrawn area is bounded by bedding and fault surfaces, never by vertical cuts."""
    unknown = unknown_interfaces(model)
    map_unit = getattr(model, "map_unit", None)
    if not unknown:
        return
    nrows, ncols = U.shape
    faults = [f for f in model.faults
              if any(f2 is f and abs(d) > 3.0 for S in model.series for f2, d in getattr(S, "drifts", []))]
    sig = _block_signature(model, faults, X, Y, Z).reshape(len(faults), nrows, ncols) if faults else None
    # cells where a fault separates a cell from its lower or right neighbour (both sides where the fault exists)
    cut = np.zeros(U.shape, dtype=bool)
    if sig is not None:
        for s in sig:
            dv = (s[:-1] != s[1:]) & (s[:-1] != 0) & (s[1:] != 0)
            dh = (s[:, :-1] != s[:, 1:]) & (s[:, :-1] != 0) & (s[:, 1:] != 0)
            cut[:-1] |= dv
            cut[1:] |= dv
            cut[:, :-1] |= dh
            cut[:, 1:] |= dh
    # the unit on the map at the ground of each column
    xs, ys = X.reshape(nrows, ncols)[0], Y.reshape(nrows, ncols)[0]
    top_row = np.argmax(U >= 0, axis=0)
    has = (U >= 0).any(axis=0)
    on_map = np.array([map_unit(float(x), float(y)) if map_unit else None for x, y in zip(xs, ys)], dtype=object)
    for S in model.series:
        for k in sorted(S.units.index(a) for sid, a, b in unknown if sid == S.sid):
            below = S.units[:k + 1]  # units older than the unknown contact
            pkg = np.isin(U, below)
            if not pkg.any():
                continue
            seeds = np.zeros(U.shape, dtype=bool)
            for c in np.where(has)[0]:
                r = top_row[c]
                if on_map[c] in below and pkg[r, c]:
                    seeds[r, c] = True
            keep = _connected(pkg & ~cut, seeds & ~cut)
            # give back the cells on the fault cuts that touch a kept region
            grow = np.zeros(U.shape, dtype=bool)
            grow[1:] |= keep[:-1]
            grow[:-1] |= keep[1:]
            grow[:, 1:] |= keep[:, :-1]
            grow[:, :-1] |= keep[:, 1:]
            keep |= grow & pkg & cut
            U[pkg & ~keep] = NONE


def _connected(mask, seeds):
    """Cells of *mask* 4-connected to *seeds*."""
    if not seeds.any():
        return np.zeros(mask.shape, dtype=bool)
    try:
        from scipy import ndimage
        lab, n = ndimage.label(mask)
        ids = np.unique(lab[seeds & mask])
        ids = ids[ids > 0]
        return np.isin(lab, ids)
    except ImportError:  # numpy only: grow the seeds step by step
        keep = seeds & mask
        while True:
            g = keep.copy()
            g[1:] |= keep[:-1]
            g[:-1] |= keep[1:]
            g[:, 1:] |= keep[:, :-1]
            g[:, :-1] |= keep[:, 1:]
            g &= mask
            if (g == keep).all():
                return keep
            keep = g


def _blank_unknown_contacts(model, U, fvals, near=0):
    """Leave the section undrawn below a contact that no data shows (no boundary points, map contact or borehole
    gives the upper / lower units): going down each column from the ground, the first change to an older unit of the
    same series that crosses an unknown interface (and is not a fault juxtaposition) ends the drawn part of the
    column. Changes at faults, at unconformities (a younger series above) and at valley fills / intrusions are kept."""
    bad = {(a, b) for _sid, a, b in unknown_interfaces(model)}
    if not bad:
        return
    units = model.units
    pos = {}
    for S in model.series:
        for i, u in enumerate(S.units):
            pos[u] = (S, i)
    nrows, ncols = U.shape
    # rows where a fault surface passes (sign change of a fault function), widened by `near` rows
    fault_row = np.zeros(U.shape, dtype=bool)
    for fv in fvals.values():
        s = np.sign(fv)
        ch = np.zeros(U.shape, dtype=bool)
        ch[1:] = (s[1:] != s[:-1]) & np.isfinite(fv[1:]) & np.isfinite(fv[:-1])
        for k in range(-near, near + 1):
            fault_row |= np.roll(ch, k, axis=0)

    def unknown_step(cur, nxt):
        if cur not in pos or nxt not in pos:
            return False  # valley fills, intrusions
        (Sa, ia), (Sb, ib) = pos[cur], pos[nxt]
        if Sa is not Sb or ib >= ia:
            return False  # an unconformity, or younger beds below (overturned / faulted)
        return any((Sa.units[k], Sa.units[k + 1]) in bad for k in range(ib, ia))

    for c in range(ncols):
        cur = None
        for r in range(nrows):
            u = U[r, c]
            if u < 0:
                continue
            if cur is None or u == cur:
                cur = u
                continue
            if not fault_row[r, c] and unknown_step(cur, u):
                below = U[r:, c]
                below[below >= 0] = NONE
                break
            cur = u


def _terminations(U, ds, dz, zc, run, hm=6.0, k=3, smooth=7):
    """Number of contacts that end at a fault line in a section raster (the visible offsets): the units are read on
    each side of the line, hm cells away; a contact crossing the line unbroken changes the unit at the same place on
    both sides, an offset contact at different places. A fault running along a contact (same units on each side all
    along) has no terminations even if its offset is large. A majority filter removes flicker next to contacts."""
    a = np.asarray(run, dtype=np.float64)
    if len(a) < 3:
        return 0
    t = np.gradient(a, axis=0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    n = np.column_stack([-t[:, 1], t[:, 0]])
    h = hm * max(ds, dz)
    nrows, ncols = U.shape

    def units(side):
        ps = a[:, 0] + side * h * n[:, 0]
        pz = a[:, 1] + side * h * n[:, 1]
        c = np.clip(np.round(ps / ds - 0.5).astype(int), 0, ncols - 1)
        r = np.clip(np.round((zc[0] - pz) / dz).astype(int), 0, nrows - 1)
        u = U[r, c].copy()
        if smooth > 1:  # majority filter against flicker next to a contact
            v = u.copy()
            for i in range(len(u)):
                w = u[max(0, i - smooth // 2): i + smooth // 2 + 1]
                vals, cnt = np.unique(w, return_counts=True)
                v[i] = vals[np.argmax(cnt)]
            u = v
        return u

    def changes(u):
        return [(i, {int(u[i - 1]), int(u[i])}) for i in range(1, len(u)) if u[i] != u[i - 1] and u[i] >= 0 and u[i - 1] >= 0]

    cl, cr = changes(units(1.0)), changes(units(-1.0))
    n_t = 0
    for a_, b_ in ((cl, cr), (cr, cl)):
        for i, pr in a_:
            if not any(abs(i - j) <= k and pr == q for j, q in b_):
                n_t += 1
    return n_t


def _visible_offset(model, sec, run, h):
    """Offset of the layers seen across a fault line in a section (m): the jump of the summed offsets of all faults
    between points just on each side of the line (strands of a fault add up or cancel where they overlap), times
    the sine of the angle between the line and the bedding. A fault running along the bedding shows no offset in
    the section even when its offset is large, a fault cutting across the beds shows its full offset."""
    a = np.asarray(run, dtype=np.float64)
    if len(a) < 2:
        return 0.0
    t = np.gradient(a, axis=0) if len(a) > 2 else np.repeat(a[1:] - a[:1], len(a), axis=0)
    t /= np.maximum(np.hypot(t[:, 0], t[:, 1]), 1e-9)[:, None]
    xl, yl = sec.at(np.clip(a[:, 0] - h, 0, sec.length))
    xr, yr = sec.at(np.clip(a[:, 0] + h, 0, sec.length))
    x0, y0 = sec.at(a[:, 0])
    xs1, ys1 = sec.at(np.clip(a[:, 0] + h, 0, sec.length))
    best = 0.0
    for S in model.series:
        drifts = getattr(S, "drifts", [])
        if not drifts or S.field is None:
            continue
        dl = sum(d * f.hanging(xl, yl, a[:, 1]) for f, d in drifts)
        dr = sum(d * f.hanging(xr, yr, a[:, 1]) for f, d in drifts)
        jump = np.abs(dr - dl)
        # bedding in the section plane: the gradient of the (unfaulted) field along the section and upwards
        f0 = S.field(x0, y0, a[:, 1])
        gs = (S.field(xs1, ys1, a[:, 1]) - f0) / h
        gz = (S.field(x0, y0, a[:, 1] + h) - f0) / h
        gn = np.maximum(np.hypot(gs, gz), 1e-9)
        sin_cut = np.abs(t[:, 0] * gs + t[:, 1] * gz) / gn
        best = max(best, float(np.mean(jump * sin_cut)))
    return best


def _tidy_fault_traces(traces, s, ground, dz):
    """One fault line per fault name: a fault digitized in several strands (e.g. pieces offset by other faults) can
    meet a section more than once. The strand across which the layers are seen offset most in the section is the one
    drawn (the others offset them little or not at all); of its pieces, those reaching the ground are kept, else the
    longest one.
    traces: [(fault, run, (contacts ending at the line, visible offset m))]; returns [(fault, run)]."""
    def reaches_ground(run):
        return any(z >= float(np.interp(x, s, ground)) - 2.0 * dz for x, z in (run[0], run[-1]))

    def length(run):
        a = np.asarray(run)
        return float(np.hypot(np.diff(a[:, 0]), np.diff(a[:, 1])).sum())

    by_label = {}
    for flt, run, off in traces:
        by_label.setdefault(getattr(flt, "label", flt.name), {}).setdefault(id(flt), []).append((flt, run, off))
    out = []
    for strands in by_label.values():
        # the strand at which most contacts end (visible offsets), then the largest offset seen
        best = max(strands.values(), key=lambda its: (sum(o[0] for _, r, o in its),
                                                      sum(o[1] * length(r) for _, r, o in its)))
        top = [(f, r) for f, r, _ in best if reaches_ground(r)]
        out.extend(top if top else [max(((f, r) for f, r, _ in best), key=lambda it: length(it[1]))])
    return out


def auto_section(model, mean_dipdir=None, name="A"):
    """A straight section through the model centre, perpendicular to the mean strike."""
    x0, y0, x1, y1 = model.extent
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    az = mean_dipdir if mean_dipdir is not None else 90.0
    dx, dy = math.sin(math.radians(az)), math.cos(math.radians(az))
    ts = []
    for v, d, lo, hi in ((cx, dx, x0, x1), (cy, dy, y0, y1)):
        if abs(d) > 1e-9:
            ts.extend([(lo - v) / d, (hi - v) / d])
    tpos = min(t for t in ts if t > 0)
    tneg = max(t for t in ts if t < 0)
    a = (cx + dx * tneg * 0.98, cy + dy * tneg * 0.98)
    b = (cx + dx * tpos * 0.98, cy + dy * tpos * 0.98)
    return Section(name, [a, b])
