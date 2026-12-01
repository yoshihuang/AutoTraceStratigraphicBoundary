# -*- coding: utf-8 -*-
"""Checks of the stratigraphic boundary points before tracing.

Each point is a contact between an upper (younger) and a lower (older) unit, with the bedding attitude and the
contact type (C conformable, U overlap unconformity, I inset unconformity). The checks look for data that the
tracing cannot use or that would bend the structure contours the wrong way, and suggest a correction where one
can be inferred. Nothing is changed here: the user reviews the issues and applies the accepted suggestions.

Checks (code, severity):
  A1 E  upper or lower unit missing
  A2 E  unit code not in the stratigraphic table (suggestion: the closest code giving a known contact)
  A3 E  upper and lower unit are the same
  A4 E  upper unit older than the lower one (stratigraphic table, or the majority of the points)  -> swap
  A5 W  conformable contact between units that are not adjacent (units missing between them)
  B1 W  conformable contact (C) between two series (an unconformity between them)                -> U
  B2 W  unconformity (U) inside one series                                                       -> C
  B3 W  upper unit is a valley fill / terrace (kind fill) but the contact is not I               -> I
  B4 E  contact type not C / U / I
  C1 E  dip or dip direction missing or out of range (conformable contacts need the attitude)
  D1 W  attitude differs from the points of the same contact nearby (same fault block and fold limb) -> their median
  D2 W  younger contacts nearby lie below the bedding plane of the point and older ones above it
        (dip direction probably reversed)                                                         -> dip direction + 180
  D4 W  attitude differs from the bedding attitudes measured nearby (optional bedding layer)  -> their median
  D3 W  the bedding planes of the neighbouring points of the same contact miss the point's height
        (three-point problem): position, attitude or units probably wrong
  E1 W  unconformity / inset point far above or below the surface of its neighbours of the same contact
  F1 I  points closer than the duplicate distance: identical (duplicate) or with different data
  G1 W  unit of the stratigraphic table not used by any point (code typo in the table?)
"""
import math

import numpy as np

SEV_ERROR, SEV_WARNING, SEV_INFO = "error", "warning", "info"
SEVERITY = {"A1": SEV_ERROR, "A2": SEV_ERROR, "A3": SEV_ERROR, "A4": SEV_ERROR, "A5": SEV_WARNING,
            "B1": SEV_WARNING, "B2": SEV_WARNING, "B3": SEV_WARNING, "B4": SEV_ERROR, "C1": SEV_ERROR,
            "D1": SEV_WARNING, "D2": SEV_WARNING, "D3": SEV_WARNING, "D4": SEV_WARNING, "E1": SEV_WARNING, "F1": SEV_INFO,
            "G1": SEV_WARNING}


class Pt(object):
    __slots__ = ("fid", "x", "y", "z", "dip", "dd", "over", "u", "d", "contact", "raw_contact")

    def __init__(self, fid, x, y, dip, dd, u, d, contact=None, over=False, raw_contact=None):
        self.fid, self.x, self.y = fid, float(x), float(y)
        self.z = None
        self.dip = None if dip is None else float(dip)
        self.dd = None if dd is None else float(dd)
        self.u = (str(u).strip() or None) if u is not None else None
        self.d = (str(d).strip() or None) if d is not None else None
        self.contact = contact  # "C" / "U" / "I" / None (not given)
        self.raw_contact = raw_contact
        self.over = bool(over)


class Issue(object):
    def __init__(self, pt, code, args, sug=None, x=None, y=None):
        self.fid = None if pt is None else pt.fid
        self.pt = pt
        self.code = code
        self.severity = SEVERITY[code]
        self.args = args  # values for the message template of the code
        self.sug = sug or {}  # u, d, dip, dd, contact
        self.x = pt.x if pt is not None else x
        self.y = pt.y if pt is not None else y


def levenshtein(a, b):
    a, b = a.lower(), b.lower()
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def _segments_cross(ax, ay, bx, by, lines):
    """True when the segment (ax, ay)-(bx, by) crosses any of the polylines [(n, 2) arrays]."""
    for L in lines:
        if len(L) < 2:
            continue
        p, q = L[:-1], L[1:]
        d1 = (bx - ax) * (p[:, 1] - ay) - (by - ay) * (p[:, 0] - ax)
        d2 = (bx - ax) * (q[:, 1] - ay) - (by - ay) * (q[:, 0] - ax)
        e1 = (q[:, 0] - p[:, 0]) * (ay - p[:, 1]) - (q[:, 1] - p[:, 1]) * (ax - p[:, 0])
        e2 = (q[:, 0] - p[:, 0]) * (by - p[:, 1]) - (q[:, 1] - p[:, 1]) * (bx - p[:, 0])
        if np.any((d1 * d2 < 0) & (e1 * e2 < 0)):
            return True
    return False


def _plane_z(q, x, y):
    """Height at (x, y) of the bedding plane through point q."""
    s = (x - q.x) * math.sin(math.radians(q.dd)) + (y - q.y) * math.cos(math.radians(q.dd))
    return q.z - math.tan(math.radians(q.dip)) * s


def _circ_mean(deg):
    a = np.radians(np.asarray(deg, dtype=float))
    return math.degrees(math.atan2(np.sin(a).mean(), np.cos(a).mean())) % 360.0


def _normal(dip, dd):
    de, th = math.radians(dip), math.radians(dd)
    return np.array([math.sin(de) * math.sin(th), math.sin(de) * math.cos(th), math.cos(de)])


def _adiff(a, b):
    return abs((a - b + 180.0) % 360.0 - 180.0)


def derive_order(points):
    """Stratigraphic rank of each unit from the points (upper above lower), majority per pair; None if circular."""
    votes = {}
    for p in points:
        if p.u and p.d and p.u != p.d:
            votes[(p.u, p.d)] = votes.get((p.u, p.d), 0) + 1
    edges = set()
    for (u, d), n in votes.items():
        if n > votes.get((d, u), 0) or (n == votes.get((d, u), 0) and u < d):
            edges.add((u, d))
    units = {x for e in edges for x in e}
    rank = {u: 0 for u in units}
    for _ in range(len(units) + 1):  # longest path from the bottom (Bellman-Ford style)
        changed = False
        for u, d in edges:
            if rank[u] < rank[d] + 1:
                rank[u] = rank[d] + 1
                changed = True
        if not changed:
            return {u: r + 1 for u, r in rank.items()}
    return None


def check_points(points, table=None, dem=None, faults=(), folds=(), radius=None, dup_dist=10.0,
                 tol_misfit=80.0, bedding=()):
    """points: [Pt]; table: {code: (order, series, kind)} or None (order from the points themselves);
    dem: callable (x, y) -> z or None; faults / folds: [(n, 2) arrays]; bedding: [(x, y, dip, dip direction)]
    measured bedding attitudes (optional; a 5th value = series of the bed, then only beds of the point's series
    are compared). Returns [Issue].

    Points of one contact are compared with their nearest 6 neighbours of that contact within 2 x radius (field data
    are often sparse); only within one fault block and, for attitudes, one fold limb."""
    issues = []
    faults = [np.asarray(f, dtype=float) for f in faults if len(f) >= 2]
    folds = [np.asarray(f, dtype=float) for f in folds if len(f) >= 2]
    for p in points:
        z = dem(p.x, p.y) if dem is not None else None
        p.z = None if z is None or not np.isfinite(z) else float(z)
    if points and radius is None:
        xs = [p.x for p in points]
        ys = [p.y for p in points]
        radius = min(2000.0, max(300.0, 0.08 * max(max(xs) - min(xs), max(ys) - min(ys))))
    has_table = bool(table)
    order = {c: t[0] for c, t in table.items()} if has_table else (derive_order(points) or {})
    series = {c: (t[1] or 1) for c, t in table.items()} if has_table else {}
    kind = {c: (t[2] or "sed") for c, t in table.items()} if has_table else {}
    codes = list(order)

    # pair frequencies (to rank code suggestions and find the majority direction)
    pair_n = {}
    for p in points:
        if p.u and p.d:
            pair_n[(p.u, p.d)] = pair_n.get((p.u, p.d), 0) + 1

    def suggest_code(bad, other, bad_is_upper):
        best = []
        for c in codes:
            dist = levenshtein(bad, c)
            if dist > max(1, min(2, len(bad) // 2 + 1)):
                continue
            pair = (c, other) if bad_is_upper else (other, c)
            if c == other or pair[0] not in order or pair[1] not in order or order[pair[0]] <= order[pair[1]]:
                continue
            best.append((dist, -pair_n.get(pair, 0), c))
        best.sort()
        return [c for _, _, c in best]

    valid = []
    for p in points:
        if not p.u or not p.d:
            issues.append(Issue(p, "A1", {}))
            continue
        bad = False
        for code, other, upper in ((p.u, p.d, True), (p.d, p.u, False)):
            if order and code not in order:
                bad = True
                sug = suggest_code(code, other, upper)
                s = {}
                if sug:
                    s = {"u": sug[0]} if upper else {"d": sug[0]}
                issues.append(Issue(p, "A2", {"code": code, "cands": ", ".join(sug[:3])}, s))
        if bad:
            continue
        if p.u == p.d:
            issues.append(Issue(p, "A3", {"u": p.u}))
            continue
        if p.raw_contact not in (None, "") and p.contact is None:
            issues.append(Issue(p, "B4", {"c": p.raw_contact}, {"contact": "C"}))
        if order and order.get(p.u, 0) < order.get(p.d, 0):
            issues.append(Issue(p, "A4", {"u": p.u, "d": p.d}, {"u": p.d, "d": p.u}))
            continue
        if not order and pair_n.get((p.d, p.u), 0) > pair_n.get((p.u, p.d), 0):
            issues.append(Issue(p, "A4", {"u": p.u, "d": p.d}, {"u": p.d, "d": p.u}))
            continue
        valid.append(p)

    for p in valid:
        c = p.contact or "C"
        su, sd = series.get(p.u), series.get(p.d)
        if has_table:
            if kind.get(p.u) == "fill" and c != "I":
                issues.append(Issue(p, "B3", {"u": p.u, "c": c}, {"contact": "I"}))
            elif c == "C" and su is not None and sd is not None and su != sd:
                issues.append(Issue(p, "B1", {"u": p.u, "su": su, "d": p.d, "sd": sd}, {"contact": "U"}))
            elif c == "U" and su is not None and su == sd and kind.get(p.u) != "fill":
                issues.append(Issue(p, "B2", {"u": p.u, "d": p.d, "s": su}, {"contact": "C"}))
            if c == "C" and su == sd and kind.get(p.u, "sed") == "sed":
                between = sorted((k for k, o in order.items() if order[p.d] < o < order[p.u]
                                  and series.get(k) == su and kind.get(k, "sed") == "sed"), key=order.get)
                if between:
                    issues.append(Issue(p, "A5", {"u": p.u, "d": p.d, "miss": ", ".join(between)}))
        if c == "C":
            if (p.dip is None or p.dd is None or not (0.0 <= p.dip <= 90.0) or not (0.0 <= p.dd <= 360.0)):
                issues.append(Issue(p, "C1", {"dip": p.dip, "dd": p.dd}))

    # neighbourhood checks (same fault block; attitudes only on the same fold limb)
    att = [p for p in valid if (p.contact or "C") == "C" and p.z is not None and p.dip is not None
           and p.dd is not None and 0 <= p.dip <= 90 and 0 <= p.dd <= 360]
    flagged_d1 = set()

    def same_side(p, q, also_folds=True):
        if _segments_cross(p.x, p.y, q.x, q.y, faults):
            return False
        return not (also_folds and _segments_cross(p.x, p.y, q.x, q.y, folds))

    def near(p, pool):
        return [q for q in pool if q is not p and math.hypot(q.x - p.x, q.y - p.y) <= radius]

    def nearest(p, pool, k=6):
        """Up to k nearest points of pool on p's side of faults and fold axes: within radius, or within twice the
        radius when fewer than 2 are that close (sparse data)."""
        c = sorted(((math.hypot(q.x - p.x, q.y - p.y), i) for i, q in enumerate(pool) if q is not p), key=lambda t: t[0])
        out = []
        for dist, i in c:
            if dist > 2.0 * radius or len(out) >= k or (dist > radius and len(out) >= 2):
                break
            if same_side(p, pool[i]):
                out.append(pool[i])
        return out

    beds = [Pt(None, b[0], b[1], b[2], b[3], None, None) for b in bedding
            if b[2] is not None and b[3] is not None and 0 <= b[2] <= 90]
    bed_series = [b[4] if len(b) > 4 else None for b in bedding
                  if b[2] is not None and b[3] is not None and 0 <= b[2] <= 90]

    def outlier(p, nb):
        """(flag, median dip direction, median dip): p's attitude is an outlier among its neighbours when it deviates
        from their distance-weighted mean normal much more than they deviate from it (folds and curved beds vary
        smoothly), or when it dips the opposite way to consistent neighbours (reversed dip direction)."""
        w = np.array([1.0 / max(math.hypot(q.x - p.x, q.y - p.y), 1.0) ** 2 for q in nb])
        N = np.array([_normal(q.dip, q.dd) for q in nb])
        m = (N * w[:, None]).sum(axis=0)
        m /= (np.linalg.norm(m) or 1.0)
        ang = lambda v: math.degrees(math.acos(max(-1.0, min(1.0, float(v @ m)))))  # noqa: E731
        theta = ang(_normal(p.dip, p.dd))
        spread = float(np.median([ang(v) for v in N]))
        mdd = _circ_mean([q.dd for q in nb])
        mdip = float(np.median([q.dip for q in nb]))
        reversed_ = (spread <= 12.0 and _adiff(p.dd, mdd) > 135.0 and min(p.dip, mdip) >= 8.0
                     and all(_adiff(q.dd, mdd) <= 45.0 for q in nb))
        return (theta > max(30.0, 3.0 * spread) or reversed_), mdd, mdip

    for p in att:
        nb = [q for q in nearest(p, [q for q in att if q.u == p.u and q.d == p.d])]
        if len(nb) >= 2:
            bad, mdd, mdip = outlier(p, nb)
            if bad:
                issues.append(Issue(p, "D1", {"att": "%03.0f/%.0f" % (p.dd, p.dip), "n": len(nb),
                                              "med": "%03.0f/%.0f" % (mdd, mdip)},
                                    {"dip": round(mdip, 1), "dd": round(mdd, 1)}))
                flagged_d1.add(p.fid)
            # three-point problem: the neighbours' planes predict this point's height (not for steep beds, whose
            # planes predict heights badly)
            if len(nb) >= 3 and p.fid not in flagged_d1 and max([p.dip] + [q.dip for q in nb]) <= 45.0:
                res = [p.z - _plane_z(q, p.x, p.y) for q in nb]
                dist = float(np.median([math.hypot(q.x - p.x, q.y - p.y) for q in nb]))
                m = float(np.median(res))
                if abs(m) > max(tol_misfit, 0.25 * dist):
                    issues.append(Issue(p, "D3", {"m": "%+.0f" % m, "dist": "%.0f" % dist}))
        # measured bedding nearby (of the same series when known)
        if beds and p.fid not in flagged_d1:
            sp = series.get(p.d)
            pool = [b for b, s_ in zip(beds, bed_series) if s_ is None or sp is None or s_ == sp]
            nbb = nearest(p, pool, k=5)
            if len(nbb) >= 2:
                bad, mdd, mdip = outlier(p, nbb)
                if bad:
                    issues.append(Issue(p, "D4", {"att": "%03.0f/%.0f" % (p.dd, p.dip), "n": len(nbb),
                                                  "med": "%03.0f/%.0f" % (mdd, mdip)},
                                        {"dip": round(mdip, 1), "dd": round(mdd, 1)}))
                    flagged_d1.add(p.fid)
        # younger / older side: contacts of the same series above / below the bedding plane of p
        if not order:
            continue
        others = [q for q in near(p, valid) if (q.u, q.d) != (p.u, p.d) and q.z is not None
                  and q.u in order and q.d in order and same_side(p, q)
                  and (not series or series.get(q.u) == series.get(p.u) == series.get(q.d) == series.get(p.d))]

        def violations(dd):
            bad = n = 0
            for q in others:
                s = (q.x - p.x) * math.sin(math.radians(dd)) + (q.y - p.y) * math.cos(math.radians(dd))
                above = q.z - (p.z - math.tan(math.radians(p.dip)) * s)
                tol = max(10.0, 0.05 * math.hypot(q.x - p.x, q.y - p.y))
                if order[q.d] >= order[p.u]:  # a younger contact: must be above the bed
                    n += 1
                    bad += above < -tol
                elif order[q.u] <= order[p.d]:  # an older contact: below
                    n += 1
                    bad += above > tol
            return bad, n

        if p.dip >= 5.0 and p.fid not in flagged_d1:
            bad, n = violations(p.dd)
            if n >= 3 and bad >= 2 and bad >= 0.6 * n:
                bad_r, _ = violations((p.dd + 180.0) % 360.0)
                sug = {"dd": round((p.dd + 180.0) % 360.0, 1)} if bad_r <= 0.2 * n else {}
                issues.append(Issue(p, "D2", {"bad": bad, "n": n}, sug))

    # unconformity / inset points: height against the surface of their neighbours of the same contact
    unc = [p for p in valid if (p.contact or "C") in ("U", "I") and p.z is not None]
    for p in unc:
        nb = [q for q in near(p, unc) if q.u == p.u and q.contact == p.contact and same_side(p, q, False)]
        if len(nb) < 3:
            continue
        A = np.array([[q.x - p.x, q.y - p.y, 1.0] for q in nb])
        zq = np.array([q.z for q in nb])
        try:
            coef = np.linalg.lstsq(A, zq, rcond=None)[0]
        except np.linalg.LinAlgError:
            continue
        resid = zq - A @ coef
        spread = float(np.median(np.abs(resid))) if len(resid) else 0.0
        m = p.z - coef[2]
        if abs(m) > max(60.0, 4.0 * spread):
            issues.append(Issue(p, "E1", {"m": "%+.0f" % m, "n": len(nb)}))

    # near / duplicate points
    for i, p in enumerate(points):
        for q in points[i + 1:]:
            if math.hypot(q.x - p.x, q.y - p.y) < dup_dist:
                same = (p.u, p.d, p.dip, p.dd, p.contact) == (q.u, q.d, q.dip, q.dd, q.contact)
                issues.append(Issue(q, "F1", {"other": p.fid, "same": same}))

    # table units no point uses
    if has_table:
        used = {p.u for p in points} | {p.d for p in points}
        for c in sorted(set(table) - used, key=lambda k: order.get(k, 0)):
            issues.append(Issue(None, "G1", {"code": c, "near": ", ".join(
                k for k in codes if k in used and levenshtein(k, c) <= 1)}))
    return issues
