# -*- coding: utf-8 -*-
"""Implicit 3D geological model (potential-field method), numpy only.

Same approach as the geomap-workbench web app (yoshihuang.github.io/geomap-workbench):

* Units are grouped into *series* (conformable packages); a younger series lies
  above an unconformity (its *base*).
* For every series a scalar potential field f(x, y, z) is interpolated with a
  cubic radial basis function (kernel r^3) from
    - interface points: contacts between stratigraphically adjacent units,
      sampled on the geological map and given the DEM elevation; every contact
      of the series is an iso-value of f whose level is solved as an unknown;
    - gradient constraints: bedding attitudes (unit normal vectors, pointing to
      the younger side; overturned beds are flipped);
    - one drift term per fault (indicator of the hanging-wall side), which lets
      the field jump across the fault plane.
* A point belongs to the youngest series whose field is above that series'
  base level, and to the unit whose level interval contains the field value.
* Igneous (kind = "ign") map polygons are extruded vertically.
* Valley fills (kind = "fill", younger unit of an inset unconformity: river
  terraces, alluvium) occupy their map polygons from the ground down to a
  base surface: ground - depth, where depth grows from 0 at the polygon edge
  (45 degree walls) to the unit thickness (default 20 m) inside.
"""
import math

import numpy as np

NUG = 1e-7
AIR = -1
NONE = -2


class Unit(object):
    def __init__(self, code, name=None, order=0, series=1, thick=None, kind="sed", color=None):
        self.code = code
        self.name = name or code
        self.order = order
        self.series = series
        self.thick = thick
        k = str(kind or "").strip().lower()
        if k.startswith("ign"):
            self.kind = "ign"
        elif k.startswith(("fill", "inset")) or "嵌" in k:
            self.kind = "fill"
        else:
            self.kind = "sed"
        self.color = color or "#bbbbbb"


# ----------------------------------------------------------------------------- topography
class Topography(object):
    """Bilinear sampler on a DEM array (row 0 = north). NaN holes are filled."""

    def __init__(self, arr, gt):
        a = np.array(arr, dtype=np.float64)
        self.arr = fill_nan(a)
        self.gt = gt
        self.min = float(np.nanmin(self.arr))
        self.max = float(np.nanmax(self.arr))

    def __call__(self, x, y):
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        ny, nx = self.arr.shape
        fc = np.clip((x - self.gt[0]) / self.gt[1] - 0.5, 0, nx - 1.000001)
        fr = np.clip((y - self.gt[3]) / self.gt[5] - 0.5, 0, ny - 1.000001)
        c0 = np.minimum(fc.astype(int), nx - 2) if nx > 1 else np.zeros_like(fc, dtype=int)
        r0 = np.minimum(fr.astype(int), ny - 2) if ny > 1 else np.zeros_like(fr, dtype=int)
        tc, tr = fc - c0, fr - r0
        a = self.arr
        c1 = np.minimum(c0 + 1, nx - 1)
        r1 = np.minimum(r0 + 1, ny - 1)
        return (a[r0, c0] * (1 - tc) * (1 - tr) + a[r0, c1] * tc * (1 - tr)
                + a[r1, c0] * (1 - tc) * tr + a[r1, c1] * tc * tr)


def fill_nan(a, max_iter=500):
    """Fill NaN cells by iterative averaging of valid neighbours."""
    a = a.copy()
    if not np.isnan(a).any():
        return a
    if np.isnan(a).all():
        return np.zeros_like(a)
    for _ in range(max_iter):
        m = np.isnan(a)
        if not m.any():
            break
        p = np.pad(a, 1, mode="edge")
        stack = np.stack([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
        valid = ~np.isnan(stack)
        cnt = valid.sum(axis=0)
        s = np.where(valid, stack, 0).sum(axis=0)
        upd = m & (cnt > 0)
        a[upd] = s[upd] / cnt[upd]
    a[np.isnan(a)] = np.nanmean(a)
    return a


# ----------------------------------------------------------------------------- faults
def az_vec(az):
    r = math.radians(az)
    return math.sin(r), math.cos(r)


class Fault(object):
    """Fault surface = its map trace projected down-dip (planar dip, curved trace).

    The surface exists only along its trace: beyond the trace ends there is no fault (sections and planes stop
    there) and the offset of the layers (drift) fades out over a tip zone of 30 % of the trace length.
    """

    def __init__(self, name, trace, dip, dipdir, topo):
        self.name = name
        self.dipdir_known = dipdir is not None
        self.label = name
        # +1: the hanging wall is the downthrown side (younger units beside the fault on the map, a normal
        # fault), -1: the hanging wall is upthrown (a reverse fault), 0: unknown. The offset solved for the fault
        # must have this sign (Bennison ch. 5: the younger beds are on the downthrow side).
        self.sense = 0
        # series whose units the fault cuts on the map; None = all. A fault that only displaces the older series
        # (pre-unconformity) does not offset the younger one.
        self.series_cut = None
        self.trace = [(float(x), float(y)) for x, y in trace]
        self.dip = float(dip)
        self.topo = topo
        a = np.array(self.trace[:-1])
        b = np.array(self.trace[1:])
        d = b - a
        L = np.hypot(d[:, 0], d[:, 1])
        L[L == 0] = 1.0
        self.a, self.L = a, L
        self.u = d / L[:, None]
        self.r = np.stack([self.u[:, 1], -self.u[:, 0]], axis=1)  # right normal
        sx, sy = (self.r * L[:, None]).sum(axis=0)
        D = az_vec(dipdir if dipdir is not None else 0.0)
        if dipdir is None:  # unknown: dip to the right of the trace direction
            self.side = 1.0
        else:
            self.side = 1.0 if sx * D[0] + sy * D[1] >= 0 else -1.0
        self.cd = math.cos(math.radians(self.dip))
        self.sd = math.sin(math.radians(self.dip))
        ex, ey = sx * self.side, sy * self.side
        n = math.hypot(ex, ey) or 1.0
        self.dip_vec = (ex / n, ey / n)  # effective horizontal dip direction
        self.length = float(L.sum())
        self.taper = max(0.3 * self.length, 50.0)

    def value(self, X, Y, Z):
        """> 0 on the hanging-wall side, 0 on the fault surface."""
        return self._eval(X, Y, Z)[0]

    def overshoot(self, X, Y, Z):
        """Distance (m) beyond the ends of the trace along strike; 0 alongside the trace."""
        return self._eval(X, Y, Z)[1]

    def hanging(self, X, Y, Z):
        """Drift weight: 1 on the hanging wall alongside the trace, fading to 0 over the tip zone, else 0."""
        v, ov = self._eval(X, Y, Z)
        return np.where(v > 0, np.clip(1.0 - ov / self.taper, 0.0, 1.0), 0.0)

    def _eval(self, X, Y, Z):
        X = np.asarray(X, dtype=np.float64).ravel()
        Y = np.asarray(Y, dtype=np.float64).ravel()
        Z = np.asarray(Z, dtype=np.float64).ravel()
        nseg = len(self.L)
        best = np.full(X.shape, np.inf)
        dval = np.zeros(X.shape)
        nx_ = np.zeros(X.shape)
        ny_ = np.zeros(X.shape)
        ov = np.zeros(X.shape)
        for i in range(nseg):
            px, py = X - self.a[i, 0], Y - self.a[i, 1]
            t = px * self.u[i, 0] + py * self.u[i, 1]
            tc = t
            if i > 0:
                tc = np.maximum(tc, 0)
            if i < nseg - 1:
                tc = np.minimum(tc, self.L[i])
            ex, ey = px - tc * self.u[i, 0], py - tc * self.u[i, 1]
            dist = np.hypot(ex, ey)
            sel = dist < best
            best[sel] = dist[sel]
            dval[sel] = ((px * self.r[i, 0] + py * self.r[i, 1]) * self.side)[sel]
            tt = np.clip(t, 0, self.L[i])
            nx_[sel] = (self.a[i, 0] + tt * self.u[i, 0])[sel]
            ny_[sel] = (self.a[i, 1] + tt * self.u[i, 1])[sel]
            o = np.zeros(X.shape)
            if i == 0:
                o = np.maximum(o, -t)
            if i == nseg - 1:
                o = np.maximum(o, t - self.L[i])
            ov[sel] = o[sel]
        zt = self.topo(nx_, ny_)
        return dval * self.sd - (zt - Z) * self.cd, ov


# ----------------------------------------------------------------------------- RBF field
class RbfField(object):
    def __init__(self, ox, oy, oz, L, cv, alpha, cg, beta, c):
        self.ox, self.oy, self.oz, self.L = ox, oy, oz, L
        self.cv, self.alpha, self.cg, self.beta, self.c = cv, alpha, cg, beta, c

    def __call__(self, X, Y, Z, chunk=4000):
        X = (np.asarray(X, dtype=np.float64).ravel() - self.ox) / self.L
        Y = (np.asarray(Y, dtype=np.float64).ravel() - self.oy) / self.L
        Z = (np.asarray(Z, dtype=np.float64).ravel() - self.oz) / self.L
        out = np.empty(X.shape)
        for s in range(0, len(X), chunk):
            x, y, z = X[s:s + chunk], Y[s:s + chunk], Z[s:s + chunk]
            f = self.c[0] + self.c[1] * x + self.c[2] * y + self.c[3] * z
            if len(self.alpha):
                dx = x[:, None] - self.cv[None, :, 0]
                dy = y[:, None] - self.cv[None, :, 1]
                dz = z[:, None] - self.cv[None, :, 2]
                r = np.sqrt(dx * dx + dy * dy + dz * dz)
                f = f + (r * r * r) @ self.alpha
            if len(self.beta):
                dx = x[:, None] - self.cg[None, :, 0]
                dy = y[:, None] - self.cg[None, :, 1]
                dz = z[:, None] - self.cg[None, :, 2]
                r = np.sqrt(dx * dx + dy * dy + dz * dz)
                f = f - 3.0 * (r * (dx * self.beta[None, :, 0] + dy * self.beta[None, :, 1]
                                    + dz * self.beta[None, :, 2])).sum(axis=1)
            out[s:s + chunk] = f
        return out * self.L


def solve_field(pts, grads, faults, n_iface, ref, fixed_levels, center, L):
    """Port of geomap-workbench solveField (cubic RBF co-kriging with fault drifts).

    pts: (n, 4) x, y, z, interface index;  grads: (m, 6) x, y, z, nx, ny, nz
    Returns (RbfField, levels, fault_drifts{name: d}).
    """
    ox, oy, oz = center
    P = np.zeros((0, 4)) if len(pts) == 0 else np.array(pts, dtype=np.float64)
    G = np.zeros((0, 6)) if len(grads) == 0 else np.array(grads, dtype=np.float64)
    Pn = np.column_stack([(P[:, 0] - ox) / L, (P[:, 1] - oy) / L, (P[:, 2] - oz) / L]) if len(P) else np.zeros((0, 3))
    Gn = np.column_stack([(G[:, 0] - ox) / L, (G[:, 1] - oy) / L, (G[:, 2] - oz) / L]) if len(G) else np.zeros((0, 3))
    kk = P[:, 3].astype(int) if len(P) else np.zeros(0, dtype=int)

    ifaces = []
    if fixed_levels is None:
        ifaces = [k for k in range(n_iface) if k != ref and np.any(kk == k)]
    used_faults, fl = [], []
    # a fault drift is kept only if it is independent of the other drift terms at the contact points: when the
    # hanging-wall points of a fault are exactly the points of one interface (or of other faults), its offset and
    # the interface level cannot be told apart, the system is singular and the levels blow up
    base_cols = [np.ones(len(P))] + [Pn[:, a] for a in range(3)] + [np.where(kk == k, -1.0, 0.0) for k in ifaces]
    rank = np.linalg.matrix_rank(np.column_stack(base_cols)) if len(P) else 0
    for f in faults:
        ind = f.hanging(P[:, 0], P[:, 1], P[:, 2]) if len(P) else np.zeros(0)
        s = ind.sum()
        if 0 < s < len(P):
            r2 = np.linalg.matrix_rank(np.column_stack(base_cols + fl + [ind]))
            if r2 <= rank:
                continue
            rank = r2
            used_faults.append(f)
            fl.append(ind)
    nv, ng = len(Pn), len(Gn)
    npoly = 4 + len(used_faults) + len(ifaces)
    N = nv + 3 * ng + npoly
    A = np.zeros((N, N))
    b = np.zeros(N)
    c = nv + 3 * ng
    if nv:
        d = Pn[:, None, :] - Pn[None, :, :]
        r = np.sqrt((d * d).sum(axis=2))
        A[:nv, :nv] = r ** 3 + np.eye(nv) * NUG
    if nv and ng:
        d = Pn[:, None, :] - Gn[None, :, :]
        r = np.sqrt((d * d).sum(axis=2))
        blk = (-3.0 * r[:, :, None] * d).reshape(nv, 3 * ng)
        A[:nv, nv:nv + 3 * ng] = blk
        A[nv:nv + 3 * ng, :nv] = blk.T
    if ng:
        d = Gn[None, :, :] - Gn[:, None, :]  # [g, h] = G_h - G_g
        r = np.sqrt((d * d).sum(axis=2))
        with np.errstate(divide="ignore", invalid="ignore"):
            outer = np.where(r[:, :, None, None] > 1e-12,
                             d[:, :, :, None] * d[:, :, None, :] / r[:, :, None, None], 0.0)
        eye = np.eye(3)[None, None, :, :] * r[:, :, None, None]
        blk = -3.0 * (eye + outer)  # [g, h, a, c]
        A[nv:nv + 3 * ng, nv:nv + 3 * ng] = blk.transpose(0, 2, 1, 3).reshape(3 * ng, 3 * ng)
        A[nv:nv + 3 * ng, nv:nv + 3 * ng] += np.eye(3 * ng) * 1e-9
        for a in range(3):
            rows = nv + 3 * np.arange(ng) + a
            A[rows, c + 1 + a] = 1.0
            A[c + 1 + a, rows] = 1.0
            b[rows] = G[:, 3 + a]
    if nv:
        A[:nv, c] = A[c, :nv] = 1.0
        for a in range(3):
            A[:nv, c + 1 + a] = A[c + 1 + a, :nv] = Pn[:, a]
        for k, ind in enumerate(fl):
            A[:nv, c + 4 + k] = A[c + 4 + k, :nv] = ind
        for q, k in enumerate(ifaces):
            col = np.where(kk == k, -1.0, 0.0)
            A[:nv, c + 4 + len(fl) + q] = A[c + 4 + len(fl) + q, :nv] = col
        if fixed_levels is not None:
            b[:nv] = np.array([fixed_levels[k] for k in kk]) / L
    try:
        x = np.linalg.solve(A, b)
    except np.linalg.LinAlgError:
        x = np.linalg.lstsq(A, b, rcond=None)[0]
    levels = list(fixed_levels) if fixed_levels is not None else [None] * n_iface
    if fixed_levels is None:
        levels[ref] = 0.0
    for q, k in enumerate(ifaces):
        levels[k] = float(x[c + 4 + len(fl) + q] * L)
    field = RbfField(ox, oy, oz, L, Pn, x[:nv], Gn, x[nv:nv + 3 * ng].reshape(ng, 3), x[c:c + 4])
    drifts = {f.name: float(x[c + 4 + k] * L) for k, f in enumerate(used_faults)}
    return field, levels, drifts


# ----------------------------------------------------------------------------- series model
class Series(object):
    def __init__(self, sid, units, is_base):
        self.sid = sid
        self.units = units  # old -> young (indices into model.units)
        self.is_base = is_base
        self.levels = []
        self.field = None
        self.grid = None
        self.drifts = []  # (Fault, d)


class GeoModel(object):
    def __init__(self, units, topo, extent, zbase, faults=None, intrusions=None, log=None, fills=None, covers=None):
        """units: list[Unit]; extent: (x0, y0, x1, y1); intrusions: {unit index: [rings]};
        fills: {unit index: mask (True inside the map polygons) on the topography grid, or (mask, geotransform)}"""
        self.units = units
        self.topo = topo
        self.extent = extent
        self.zbase = float(zbase)
        self.faults = faults or []
        self.intrusions = intrusions or {}
        # map conditioning of unconformities: {series id: signed distance (m) to where the series may exist}
        self.covers = {}
        for sid, (mask, gt) in (covers or {}).items():
            self.covers[sid] = fill_depth(mask, gt, 12.0 * max(abs(gt[1]), abs(gt[5])))
        # valley fills, youngest first: (unit index, depth sampler)
        self.fills = []
        for ui, mask in sorted((fills or {}).items(), key=lambda kv: -units[kv[0]].order):
            mask, gt = mask if isinstance(mask, tuple) else (mask, topo.gt)
            self.fills.append((ui, fill_depth(mask, gt, units[ui].thick or DEFAULT_FILL_DEPTH)))
        self.log = log or (lambda m: None)
        self.warnings = []
        sids = sorted({u.series for u in units if u.kind == "sed"})
        self.series = []
        for i, sid in enumerate(sids):
            idx = sorted([k for k, u in enumerate(units) if u.series == sid and u.kind == "sed"],
                         key=lambda k: (units[k].order, units[k].code))
            self.series.append(Series(sid, idx, i == 0))

    def _warn(self, msg):
        self.warnings.append(msg)
        self.log(msg)

    # -- interface keys -------------------------------------------------------------
    def iface_keys(self, S):
        keys = []
        if not S.is_base:
            keys.append((S.sid, "base"))
        for a, b in zip(S.units[:-1], S.units[1:]):
            keys.append((S.sid, a, b))
        return keys

    def contact_key(self, ua, ub, allow_gap=False):
        """Interface key of a contact between units ua and ub (indices), or None."""
        A, B = self.units[ua], self.units[ub]
        if A.kind != "sed" or B.kind != "sed" or ua == ub:
            return None
        if A.series != B.series:
            return (max(A.series, B.series), "base")
        S = self._series_of(A.series)
        ia, ib = S.units.index(ua), S.units.index(ub)
        if ia > ib:
            ia, ib = ib, ia
        if ib - ia == 1:
            return (S.sid, S.units[ia], S.units[ib])
        if not allow_gap:
            return None
        # units between them are missing here (pinched out or eroded): the contact is taken as the base of the
        # younger unit, i.e. the interface just below it
        return (S.sid, S.units[ib - 1], S.units[ib])

    def _series_of(self, sid):
        for S in self.series:
            if S.sid == sid:
                return S
        return None

    # -- build -----------------------------------------------------------------------------
    def build(self, contacts, gradients, use_thickness=False, max_points=450, grid_n=60, unit_samples=None):
        """contacts: list of (x, y, z, ua, ub); gradients: list of (x, y, z, nx, ny, nz, unit index or None);
        unit_samples: {unit index: (n, 3) array of ground points inside the unit's map polygons}, used to estimate
        the thickness of units without thick_m."""
        self.unit_samples = unit_samples or {}
        self.est_thick = {}
        x0, y0, x1, y1 = self.extent
        W, H = x1 - x0, y1 - y0
        L = max(W, H)
        zc = (self.topo.min + self.topo.max) / 2.0
        center = ((x0 + x1) / 2.0, (y0 + y1) / 2.0, zc)
        by_key = {}
        skipped = 0
        # contacts between non-adjacent units of a series: a large population means the units between them are
        # missing there (pinch-out, erosion) and the contact is used; a few points are fault juxtapositions
        gap = {}
        for x, y, z, ua, ub in contacts:
            if self.contact_key(ua, ub) is None and self.contact_key(ua, ub, True) is not None:
                pair = (min(ua, ub), max(ua, ub))
                gap[pair] = gap.get(pair, 0) + 1
        min_gap = max(10, 0.02 * len(contacts))
        gap_ok = {p for p, n in gap.items() if n >= min_gap}
        for x, y, z, ua, ub in contacts:
            k = self.contact_key(ua, ub, (min(ua, ub), max(ua, ub)) in gap_ok)
            if k is None:
                # contacts of valley fills / intrusions are expected and not reported
                if ua != ub and self.units[ua].kind == "sed" and self.units[ub].kind == "sed":
                    skipped += 1
                continue
            by_key.setdefault(k, []).append((x, y, z))
        if skipped:
            self._warn("Contacts ignored: %d" % skipped)

        for S in self.series:
            keys = self.iface_keys(S)
            pts = []
            for k, key in enumerate(keys):
                for x, y, z in by_key.get(key, []):
                    pts.append((x, y, z, k))
            if len(pts) > max_points:
                step = len(pts) / float(max_points)
                pts = [pts[int(i * step)] for i in range(max_points)]
            grads = [g[:6] for g in gradients
                     if g[6] is not None and self.units[g[6]].series == S.sid and self.units[g[6]].kind == "sed"]
            if not grads:
                for k in range(len(keys)):
                    q = np.array([p[:3] for p in pts if p[3] == k])
                    grads.extend(local_plane_gradients(q, L))
                if grads:
                    self._warn("Series %s: no attitude data, %d local planes fitted to the contacts" % (S.sid, len(grads)))
            if not pts and not grads:
                self._warn("Series %s: no contacts and no attitudes, skipped" % S.sid)
                continue
            if not grads:
                raise ValueError("Series %s needs at least one attitude or three contact points" % S.sid)
            ref = next((k for k in range(len(keys)) if any(p[3] == k for p in pts)), 0)

            s_faults = [f for f in self.faults
                        if S.is_base or f.series_cut is None or S.sid in f.series_cut]
            dropped = set()

            def solve(fixed):
                # faults whose solved offset is opposite to the sense seen on the map (the downthrow side holds the
                # younger units) are left out and the field solved again
                while True:
                    use = [f for f in s_faults if f.name not in dropped]
                    try:
                        res = solve_field(pts, grads, use, len(keys), ref, fixed, center, L)
                    except Exception:
                        self._warn("Series %s: solved without faults" % S.sid)
                        return solve_field(pts, grads, [], len(keys), ref, fixed, center, L)
                    bad = [f for f in use if f.sense and res[2].get(f.name, 0.0) * f.sense < -1.0]
                    if not bad:
                        return res
                    for f in bad:
                        dropped.add(f.name)
                    self.log("Series %s: offset opposite to the map (younger units on the downthrow side) for %s; "
                             "not used" % (S.sid, ", ".join(f.name for f in bad)))

            field, levels, drifts = solve(None)
            counts = {}
            for p in pts:
                counts[p[3]] = counts.get(p[3], 0) + 1
            self._estimate_thickness(S, field)
            floor = -1e12
            lower = [self.units[keys[k][1]] for k in range(1, len(keys))]
            if use_thickness and len(keys) > 1:
                # the interfaces are placed by the unit thicknesses (thick_m; estimated from the outcrops where it is
                # missing) and the field, fault offsets and folds are fitted to the contacts with these fixed levels;
                # the units at the ground are then made to agree with the map
                fixed = [0.0]
                for k in range(1, len(keys)):
                    fixed.append(fixed[-1] + (self.units[keys[k][1]].thick or self.est_thick.get(keys[k][1]) or 50.0))
                oldest = self.units[S.units[0]]
                if S.is_base and oldest.thick:
                    # nothing is drawn below the base of the oldest unit (its thickness is known)
                    floor = fixed[0] - oldest.thick
                ext = list(fixed)  # fixed levels + the values of the map points added below
                field, levels, drifts = solve(ext)
                field, drifts = self._honour_map(S, pts, fixed, ext, floor, solve, field, drifts)
                if self._unit_gradients(grads, field, L):
                    field, levels, drifts = solve(ext)
                    field, drifts = self._honour_map(S, pts, fixed, ext, floor, solve, field, drifts, rounds=2)
                levels = list(fixed)
                self.log("Series %s: interface levels from the unit thicknesses (%s)" % (
                    S.sid, "thick_m" if all(u.thick for u in lower) else
                    ("thick_m and estimates" if any(u.thick for u in lower) else "estimated, no thick_m")))
            else:
                self._fill_levels(S, keys, levels, counts)
            S.levels = ([floor] + levels) if S.is_base else levels
            S.field = field
            S.drifts = [(f, drifts[f.name]) for f in self.faults if abs(drifts.get(f.name, 0.0)) > 1e-6]
            if S.drifts:
                # + hanging wall down (normal separation), - hanging wall up (reverse separation): Lisle 4.4
                self.log("Series %s: fault offsets (stratigraphic m, hanging wall; + normal / - reverse "
                         "separation): %s" % (S.sid, ", ".join("%s %+.0f" % (f.name, d) for f, d in S.drifts)))
            self.log("Series %s: %d contact points, %d attitudes, levels %s" % (
                S.sid, len(pts), len(grads), ", ".join("%.1f" % v for v in levels)))
            self._cache_grid(S, grid_n)

    def _unit_gradients(self, grads, field, L, n=14, min_dist=None, real=None, k=8):
        """With levels fixed by the thicknesses, the field must grow by one metre per metre across the beds so the
        units keep their thickness; attitudes (unit normals) enforce this only near the data. Unit gradients are
        added on a coarse grid at depth, away from the attitudes, in the direction interpolated from the k nearest
        attitudes (inverse distance squared, like the structure-contour tracing), so the thicknesses hold across the
        whole model and areas without data take the dips of the nearest data rather than an arbitrary bend."""
        x0, y0, x1, y1 = self.extent
        min_dist = min_dist or max(L / (3.0 * n), 400.0)
        real = grads if real is None else real
        if len(real) < 1:
            return 0
        G = np.array([g[:6] for g in real], dtype=np.float64)
        xs = np.linspace(x0, x1, n + 2)[1:-1]
        ys = np.linspace(y0, y1, n + 2)[1:-1]
        X, Y = np.meshgrid(xs, ys)
        X, Y = X.ravel(), Y.ravel()
        D = np.hypot(X[:, None] - G[None, :, 0], Y[:, None] - G[None, :, 1])
        keep = D.min(axis=1) > min_dist
        X, Y, D = X[keep], Y[keep], D[keep]
        if len(X) == 0:
            return 0
        kk = min(k, G.shape[0])
        idx = np.argsort(D, axis=1)[:, :kk]
        w = 1.0 / np.maximum(np.take_along_axis(D, idx, axis=1), 1.0) ** 2
        N = (G[idx][:, :, 3:6] * w[:, :, None]).sum(axis=1) / w.sum(axis=1)[:, None]
        m = np.linalg.norm(N, axis=1)
        ok = m > 0.3  # opposite dips cancel out (e.g. across a hinge): no constraint there
        X, Y, N, m = X[ok], Y[ok], N[ok], m[ok]
        N = N / m[:, None]
        ground = self.topo(X, Y)
        added = 0
        for frac in (0.15, 0.45, 0.8):
            Z = ground - frac * (ground - self.zbase)
            for i in range(len(X)):
                grads.append((X[i], Y[i], Z[i], N[i, 0], N[i, 1], N[i, 2]))
                added += 1
        return added

    def _honour_map(self, S, pts, fixed, ext, floor, solve, field, drifts, rounds=3, per_unit=40, max_total=400):
        """Make the units at the ground agree with the map (fixed levels only): where the model puts another unit
        at a ground point of a unit's map polygons, a point with a field value just inside that unit's interval is
        added and the field solved again (a few rounds, only where the model disagrees). Without this, areas with
        no attitudes are extrapolated from distant dips and older or younger units crop out where the map shows
        none."""
        if not self.unit_samples:
            return field, drifts
        o = 0 if S.is_base else 1
        n_lv = len(fixed)
        bounds = {}
        for i, ui in enumerate(S.units):
            lo = fixed[i - 1 + o] if i - 1 + o >= 0 else (floor if floor > -1e11 else -np.inf)
            hi = fixed[i + o] if i + o < n_lv else np.inf
            if not np.isfinite(hi) and self.units[ui].thick:  # youngest unit: its thickness bounds it at the ground
                hi = lo + self.units[ui].thick
            if not np.isfinite(lo) and self.units[ui].thick and np.isfinite(hi):
                lo = hi - self.units[ui].thick
            bounds[ui] = (lo, hi)
        faults = {f.name: f for f in self.faults}
        added = 0
        for _ in range(rounds):
            new = []
            n_all = n_bad = 0
            for ui, (lo, hi) in bounds.items():
                q = self.unit_samples.get(ui)
                if q is None or len(q) == 0:
                    continue
                q = np.asarray(q, dtype=np.float64)
                f = np.asarray(field(q[:, 0], q[:, 1], q[:, 2]), dtype=np.float64)
                for name, d in drifts.items():
                    if name in faults:
                        f = f + d * faults[name].hanging(q[:, 0], q[:, 1], q[:, 2])
                span = (hi - lo) if np.isfinite(hi - lo) else 2.0 * (self.units[ui].thick or 60.0)
                # small misfits next to the mapped contacts come from the sampling grid and are left alone
                tol = min(max(0.15 * span, 10.0), 100.0)
                bad = np.where(np.isfinite(f) & ((f < lo - tol) | (f > hi + tol)))[0]
                n_all += len(f)
                n_bad += len(bad)
                if len(bad) == 0:
                    continue
                if len(bad) > per_unit:
                    bad = bad[np.linspace(0, len(bad) - 1, per_unit).astype(int)]
                m = min(0.25 * span, 30.0)
                for j in bad:
                    t = lo + m if f[j] < lo else hi - m
                    new.append((q[j, 0], q[j, 1], q[j, 2], t))
            if not new or added >= max_total or n_bad < 0.02 * n_all:
                break  # the model already agrees with the map (a few misfits are left alone)
            new = new[:max_total - added]
            for x, y, z, t in new:
                pts.append((x, y, z, len(ext)))
                ext.append(t)
            added += len(new)
            field, _, drifts = solve(ext)
        if added:
            self.log("Series %s: %d map points added where the model disagreed with the map" % (S.sid, added))
        return field, drifts

    def _estimate_thickness(self, S, field):
        """Minimum thickness of each unit of S without thick_m, from its outcrop: the potential field grows by
        about one metre per metre across the bedding (attitudes are unit vectors), so the spread of the field over
        the ground points of a unit's map polygons is the stratigraphic thickness exposed (map width x sin(dip),
        corrected for the relief). The 10-90 % range is used to ignore outliers."""
        est = []
        for ui in S.units:
            u = self.units[ui]
            q = self.unit_samples.get(ui)
            if u.thick or q is None or len(q) < 5:
                continue
            q = np.asarray(q, dtype=np.float64)
            f = np.asarray(field(q[:, 0], q[:, 1], q[:, 2]), dtype=np.float64)
            f = f[np.isfinite(f)]
            if len(f) < 5:
                continue
            t = float(np.percentile(f, 90) - np.percentile(f, 10))
            if t >= 5.0:
                self.est_thick[ui] = t
                est.append("%s %.0f m" % (u.code, t))
        if est:
            self.log("Series %s: thickness estimated from the outcrop width and attitudes (no thick_m): %s"
                     % (S.sid, ", ".join(est)))

    def _fill_levels(self, S, keys, L, counts=None):
        def thick(k):
            below = keys[k][1]
            u = self.units[below] if below != "base" else None
            if u is None:
                return 50.0
            return u.thick or self.est_thick.get(below) or 50.0

        for k in range(len(L)):
            if L[k] is not None:
                continue
            j = k - 1
            while j >= 0 and L[j] is None:
                j -= 1
            if j >= 0:
                acc = L[j]
                for q in range(j + 1, k + 1):
                    acc += thick(q)
                L[k] = acc
            else:
                j2 = k + 1
                while j2 < len(L) and L[j2] is None:
                    j2 += 1
                acc = L[j2] if j2 < len(L) else 0.0
                for q in range(j2, k, -1):
                    acc -= thick(min(q, len(L) - 1))
                L[k] = acc
        bad = [k for k in range(1, len(L)) if L[k] <= L[k - 1]]
        if not bad:
            return
        if not counts:
            for k in bad:
                self._warn("Series %s: interface %d is not above the one below it (check contacts / attitudes)"
                           % (S.sid, k))
            return
        # Levels out of stratigraphic order make the unit of a point depend on which interval its field value
        # falls in, so older units would appear among younger ones. Keep the interface with the most contact points
        # and move the others away from it by the unit thicknesses, in stratigraphic order.
        a = max(range(len(L)), key=lambda k: (counts.get(k, 0), -k))
        for k in range(a + 1, len(L)):
            if L[k] <= L[k - 1]:
                L[k] = L[k - 1] + thick(k)
        for k in range(a - 1, -1, -1):
            if L[k] >= L[k + 1]:
                L[k] = L[k + 1] - thick(k + 1)

        def name(k):
            lo, hi = keys[k][1], keys[k][2] if len(keys[k]) > 2 else None
            lo = self.units[lo].code if lo != "base" else "base"
            return "%s/%s" % (lo, self.units[hi].code) if hi is not None else lo

        self._warn("Series %s: interface levels were not in stratigraphic order (contacts and attitudes disagree, "
                   "e.g. across faults or with missing units); adjusted around the best-constrained interface %s "
                   "(%d contact points). Check the strat_order, series and thick_m of the units."
                   % (S.sid, name(a), counts.get(a, 0)))

    def _cache_grid(self, S, n):
        x0, y0, x1, y1 = self.extent
        W, H = x1 - x0, y1 - y0
        sp = max(W, H) / float(n)
        nx, ny = int(round(W / sp)) + 1, int(round(H / sp)) + 1
        zlo, zhi = self.zbase - sp, self.topo.max + sp
        nz = int(max(12, min(48, round((zhi - zlo) / sp) + 1)))
        xs = np.linspace(x0, x1, nx)
        ys = np.linspace(y0, y1, ny)
        zs = np.linspace(zlo, zhi, nz)
        Z, Y, X = np.meshgrid(zs, ys, xs, indexing="ij")
        vals = S.field(X.ravel(), Y.ravel(), Z.ravel()).reshape(nz, ny, nx)
        S.grid = (vals, x0, y0, zlo, (x1 - x0) / (nx - 1), (y1 - y0) / (ny - 1), (zhi - zlo) / (nz - 1))

    # -- evaluation ------------------------------------------------------------------------
    def field_value(self, S, X, Y, Z):
        vals, gx, gy, gz, dx, dy, dz = S.grid
        nz, ny, nx = vals.shape
        X = np.asarray(X, dtype=np.float64).ravel()
        Y = np.asarray(Y, dtype=np.float64).ravel()
        Z = np.asarray(Z, dtype=np.float64).ravel()
        fx = np.clip((X - gx) / dx, 0, nx - 1.000001)
        fy = np.clip((Y - gy) / dy, 0, ny - 1.000001)
        fz = np.clip((Z - gz) / dz, 0, nz - 1.000001)
        i, j, k = fx.astype(int), fy.astype(int), fz.astype(int)
        u, v, w = fx - i, fy - j, fz - k
        f = 0.0
        for di in (0, 1):
            for dj in (0, 1):
                for dk in (0, 1):
                    wt = (u if di else 1 - u) * (v if dj else 1 - v) * (w if dk else 1 - w)
                    f = f + wt * vals[k + dk, j + dj, i + di]
        outside = (Z < gz) | (Z > gz + dz * (nz - 1))
        if outside.any():
            f = np.array(f)
            f[outside] = S.field(X[outside], Y[outside], Z[outside])
        for flt, d in S.drifts:
            f = f + d * flt.hanging(X, Y, Z)
        return f

    def unit_index(self, X, Y, Z, clip_topo=True):
        """Unit index at points; AIR above the ground, NONE where undetermined."""
        X = np.asarray(X, dtype=np.float64).ravel()
        Y = np.asarray(Y, dtype=np.float64).ravel()
        Z = np.asarray(Z, dtype=np.float64).ravel()
        out = np.full(X.shape, NONE, dtype=np.int32)
        todo = np.ones(X.shape, dtype=bool)
        for ui, rings in self.intrusions.items():
            m = todo & points_in_rings(X, Y, rings)
            out[m] = ui
            todo &= ~m
        if self.fills and todo.any():
            ground = self.topo(X, Y)
            for ui, depth in self.fills:
                m = todo & (Z > ground - depth(X, Y))
                out[m] = ui
                todo &= ~m
        for S in reversed(self.series):
            if S.field is None or not todo.any():
                continue
            idx = np.where(todo)[0]
            f = self.field_value(S, X[idx], Y[idx], Z[idx])
            lv = np.array(S.levels)
            inside = f >= lv[0]  # base series: below the base of its oldest unit (if known) nothing is drawn
            if S.sid in self.covers:
                inside &= self.covers[S.sid](X[idx], Y[idx]) > 0
            pos = np.clip(np.searchsorted(lv, f, side="right") - 1, 0, len(S.units) - 1)
            sel = idx[inside]
            out[sel] = np.array(S.units)[pos[inside]]
            todo[sel] = False
        if clip_topo:
            out[Z > self.topo(X, Y)] = AIR
        return out

    def unit_inside(self, ui, X, Y, Z):
        """Signed 'inside' function of unit ui (> 0 inside, ~metres), for isosurfaces."""
        X = np.asarray(X, dtype=np.float64).ravel()
        Y = np.asarray(Y, dtype=np.float64).ravel()
        Z = np.asarray(Z, dtype=np.float64).ravel()
        u = self.units[ui]
        big = 1e6
        if u.kind == "ign":
            g = np.where(points_in_rings(X, Y, self.intrusions.get(ui, [])), big, -big)
        elif u.kind == "fill":
            ground = self.topo(X, Y)
            mine = [d for uj, d in self.fills if uj == ui]
            if not mine:
                return np.full(X.shape, -big)
            g = Z - (ground - mine[0](X, Y))
            for uj, depth in self.fills:  # younger fills (listed first) cut this one
                if uj == ui:
                    break
                g = np.minimum(g, (ground - depth(X, Y)) - Z)
            for uj, rings in self.intrusions.items():
                g = np.where(points_in_rings(X, Y, rings), -big, g)
            return g
        else:
            S = self._series_of(u.series)
            if S is None or S.field is None:
                return np.full(X.shape, -big)
            f = self.field_value(S, X, Y, Z)
            k = S.units.index(ui)
            lo = S.levels[k]
            hi = S.levels[k + 1] if k + 1 < len(S.levels) else big
            g = np.minimum(f - lo, hi - f)
            if S.sid in self.covers:
                g = np.minimum(g, self.covers[S.sid](X, Y))
            for T in self.series:  # younger series cut this one (where they exist)
                if T.sid > S.sid and T.field is not None:
                    cut = T.levels[0] - self.field_value(T, X, Y, Z)
                    if T.sid in self.covers:
                        cut = np.maximum(cut, -self.covers[T.sid](X, Y))
                    g = np.minimum(g, cut)
            if self.fills:
                ground = self.topo(X, Y)
                for uj, depth in self.fills:
                    g = np.minimum(g, (ground - depth(X, Y)) - Z)
            for uj, rings in self.intrusions.items():
                g = np.where(points_in_rings(X, Y, rings), -big, g)
        return g


DEFAULT_FILL_DEPTH = 20.0


def local_plane_gradients(q, size, n_anchor=40, k=15):
    """Gradient constraints from contact points alone: planes fitted to the k nearest contacts of up to n_anchor
    anchors, so a surface without attitude data (e.g. an unconformity with dip 0 points) may bend across the map.
    Each normal points up (younger side). Falls back to one plane for few or nearly collinear points."""
    q = np.asarray(q, dtype=np.float64)
    if len(q) < 3:
        return []
    out = []
    if len(q) <= k:
        anchors = [np.arange(len(q))]
    else:
        idx = np.linspace(0, len(q) - 1, min(n_anchor, len(q))).astype(int)
        anchors = []
        for i in idx:
            d = np.hypot(q[:, 0] - q[i, 0], q[:, 1] - q[i, 1])
            anchors.append(np.argsort(d)[:k])
    for nb in anchors:
        p = q[nb]
        c = p.mean(axis=0)
        M = np.column_stack([p[:, 0] - c[0], p[:, 1] - c[1]])
        sv = np.linalg.svd(M, compute_uv=False)
        if len(sv) < 2 or sv[1] < 1e-3 * max(sv[0], 1e-9) or sv[1] < 0.002 * size:
            continue  # collinear: the slope across the line is unknown
        a, b = np.linalg.lstsq(M, p[:, 2] - c[2], rcond=None)[0]
        n = np.array([-a, -b, 1.0])
        n /= np.linalg.norm(n)
        out.append((c[0], c[1], c[2], n[0], n[1], n[2]))
    if not out:
        M = np.column_stack([q[:, 0], q[:, 1], np.ones(len(q))])
        a, b, _ = np.linalg.lstsq(M, q[:, 2], rcond=None)[0]
        n = np.array([-a, -b, 1.0])
        n /= np.linalg.norm(n)
        out.append((q[:, 0].mean(), q[:, 1].mean(), q[:, 2].mean(), n[0], n[1], n[2]))
    return out


def _shift_or(m):
    """4-neighbour dilation of a boolean grid."""
    p = np.pad(m, 1, mode="edge")
    return m | p[:-2, 1:-1] | p[2:, 1:-1] | p[1:-1, :-2] | p[1:-1, 2:]


def fill_depth(mask, gt, depth):
    """Depth sampler of a valley fill: 0 on the polygon edge, growing 1:1 inwards up to *depth*,
    negative (above the ground) outside, from a boolean mask on the grid *gt*."""
    mask = np.asarray(mask, dtype=bool)
    cell = max(abs(gt[1]), abs(gt[5]))
    steps = int(math.ceil(depth / cell)) + 1
    d_in = np.zeros(mask.shape)
    cur = mask.copy()
    for k in range(steps):  # erosion: distance to the edge inside the polygon
        if not cur.any():
            break
        d_in[cur] = (k + 0.5) * cell
        cur = cur & ~_shift_or(~cur)
    d_out = np.full(mask.shape, (steps + 0.5) * cell)
    cur = mask.copy()
    for k in range(steps):  # dilation: distance to the polygon outside it
        nxt = _shift_or(cur)
        d_out[nxt & ~cur] = (k + 0.5) * cell
        cur = nxt
    arr = np.where(mask, np.minimum(d_in, depth), -d_out)
    return Topography(arr, gt)


def points_in_rings(X, Y, rings, chunk=20000):
    """Even-odd point-in-polygon for a list of rings [(n, 2) arrays]."""
    inside = np.zeros(len(X), dtype=bool)
    for ring in rings:
        r = np.asarray(ring, dtype=np.float64)
        if len(r) < 3:
            continue
        xa, ya = r[:, 0], r[:, 1]
        xb, yb = np.roll(xa, -1), np.roll(ya, -1)
        for s in range(0, len(X), chunk):
            x = X[s:s + chunk, None]
            y = Y[s:s + chunk, None]
            cond = (ya[None, :] > y) != (yb[None, :] > y)
            with np.errstate(divide="ignore", invalid="ignore"):
                xc = xa[None, :] + (y - ya[None, :]) * (xb - xa)[None, :] / (yb - ya)[None, :]
            cross = cond & (x < xc)
            inside[s:s + chunk] ^= (cross.sum(axis=1) % 2 == 1)
    return inside
