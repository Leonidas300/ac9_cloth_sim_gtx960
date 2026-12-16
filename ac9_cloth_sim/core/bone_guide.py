# SPDX-License-Identifier: GPL-3.0-or-later
"""A placement guide along bones a person chose (no bpy, numpy only; guide_add.py reads the bones).

The bones of one connected run (an upper arm and its forearm, a tail's eight bones) give one cylinder: a piece is
wrapped round one guide, so a sleeve laid in one piece needs the whole arm in one. Its axis is the straight line that
best fits the centers of the body's sections across the bones, not the line from the first bone's root to the last
one's tip: an arm bent 30 degrees at the elbow lay 46-72 mm off that line and needed a cylinder 1.8-1.9 times its
own thickness; off the fitted line about half as far (two avatars, 2026-12-09). A run bent more than BEND_WARN is
said: a single bone chosen gives a guide for that bone alone.

The radius is measured as the guides found on the body are (core/body_axes): sections of the body mesh, here across
the bones. Each section keeps the loop round the bone's own line (the seed), not round the fitted axis, which a bent
limb can leave. A section near the root also cuts the torso (an A-pose upper arm), so sections far wider than the
others are dropped before the largest is taken.

Two points clicked on the body (user 2026-12-10) give the same guide: points_run finds the line through the body's
middle between them, and its two ends stand for the bones' root and tip.

Frame as body_axes.guides: ez from the tip towards the root (an arm guide's ez points up the arm, to the shoulder),
o the root's foot on the axis, h1 = 0 there and h0 = -length at the tip.
"""
import numpy as np

MARGIN = 15.0          # mm, as body_axes.guides
BEND_WARN = 20.0       # degrees between two bones of a run: said
SECTIONS = np.linspace(0.05, 0.95, 19)
WIDE = 1.5             # a section wider than this times the median is another body part's (the torso at the root)
GAP_DEG = 120.0        # a loop surrounds its seed when no angle round it is left empty wider than this


def _unit(v):
    v = np.asarray(v, float)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def ring_frame(ez):
    """body_axes._ring_frame (rows ex, ey, ez), here so this module stays on its own."""
    ez = _unit(ez)
    ref = np.array([0.0, -1.0, 0.0]) if abs(ez[2]) > 0.9 else np.array([0.0, 0.0, 1.0])
    ey = _unit(ref - (ref @ ez) * ez)
    return np.stack([np.cross(ey, ez), ey, ez])


def plane_loops(body, o, n):
    """The body's section by the plane through o with normal n: closed loops, each an (k, 3) array of points (mm).
    body: body_axes.Body. Not kept in its cache of horizontal sections (keyed by height alone)."""
    B, Eu = body.B, body.Eu
    s = (B - np.asarray(o, float)) @ _unit(n)
    sa, sb = s[Eu[:, 0]], s[Eu[:, 1]]
    cut = (sa * sb) < 0
    if not cut.any():
        return []
    ids = -np.ones(len(Eu), np.int64)
    ids[cut] = np.arange(cut.sum())
    t = sa[cut] / (sa[cut] - sb[cut])
    P = B[Eu[cut, 0]] + t[:, None] * (B[Eu[cut, 1]] - B[Eu[cut, 0]])
    tc = ids[body.e_of_t]
    tc = tc[(tc >= 0).sum(1) == 2]
    pr = np.sort(tc, axis=1)[:, 1:]
    parent = np.arange(len(P))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    for a, b in pr:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    lab = np.array([find(i) for i in range(len(P))])
    return [P[lab == l] for l in np.unique(lab) if (lab == l).sum() >= 5]


def _surrounds(P, seed, n):
    """True when the loop's points go all round seed in the plane with normal n."""
    F = ring_frame(n)
    q = (P - seed) @ F[:2].T
    a = np.sort(np.degrees(np.arctan2(q[:, 1], q[:, 0])))
    gaps = np.diff(np.r_[a, a[0] + 360.0])
    return float(gaps.max()) < GAP_DEG


def _along(pts, f):
    """The point at fraction f of the polyline pts' length, and the direction of its segment there."""
    seg = np.diff(pts, axis=0)
    ln = np.linalg.norm(seg, axis=1)
    s = f * float(ln.sum())
    k = int(np.searchsorted(np.cumsum(ln), s, side='left'))
    k = min(k, len(seg) - 1)
    s0 = float(ln[:k].sum())
    return pts[k] + (s - s0) / max(float(ln[k]), 1e-9) * seg[k], _unit(seg[k])


def bend_deg(pts):
    """The largest angle (degrees) between two consecutive bones."""
    d = [_unit(v) for v in np.diff(np.asarray(pts, float), axis=0) if np.linalg.norm(v) > 1e-6]
    return max([float(np.degrees(np.arccos(np.clip(a @ b, -1.0, 1.0)))) for a, b in zip(d, d[1:])] or [0.0])


def sections(body, pts):
    """[(seed, loop points)] across the run pts ((m, 3) mm: the first bone's root, the joints, the last tip): at
    SECTIONS of its length, cut across the bone there, the loop that surrounds the bone's line nearest to it."""
    out = []
    for f in SECTIONS:
        seed, d = _along(pts, f)
        best = None
        for P in plane_loops(body, seed, d):
            if not _surrounds(P, seed, d):
                continue
            m = float(np.median(np.linalg.norm(P - seed, axis=1)))
            if best is None or m < best[0]:
                best = (m, P)
        if best is not None:
            out.append((seed, best[1]))
    return out


def fit(pts, secs):
    """(origin, unit direction from root to tip) of the line through the sections' centers; the bones' own line when
    fewer than two sections were found."""
    pts = np.asarray(pts, float)
    u0 = _unit(pts[-1] - pts[0])
    if len(secs) < 2:
        return pts[0], u0
    C = np.array([P.mean(0) for _s, P in secs])
    cm = C.mean(0)
    u = np.linalg.svd(C - cm)[2][0]
    return cm, (u if u @ u0 > 0 else -u)


def guide(body, pts, margin=MARGIN, frame_like=None):
    """The guide dict (spec form, mm) along the run pts, and what was found: {'sections', 'of', 'bend_deg'}.
    Raises ValueError when no section of the body surrounds the bones (bones outside the body mesh).
    frame_like: a frame (rows ex, ey, ez) whose ex / ey this guide's are turned to match about its own axis (the left /
    right partner's mirrored frame): a pair of guides measured each from its own bones then has the same theta mean
    the same side of the limb, and a pair placed by mirror (180 - theta) lands where it should."""
    pts = np.asarray(pts, float)
    found = sections(body, pts)
    if not found:
        raise ValueError("no section of the body goes round these bones")
    # a section that also took in the torso (an upper arm's root) is far wider round its seed than the others: left
    # out before the line is fitted, or it tilts the axis towards the torso (an upper arm alone measured 100 mm,
    # its own thickness about 55, 2026-12-09)
    size = np.array([float(np.percentile(np.linalg.norm(P - s, axis=1), 90)) for s, P in found])
    secs = [sp for sp, ok in zip(found, size <= WIDE * float(np.median(size))) if ok]
    c, u = fit(pts, secs)
    ez = -u                                                 # from the tip towards the root
    rad = []
    for _seed, P in secs:
        v = P - c
        rad.append(float(np.percentile(np.linalg.norm(v - np.outer(v @ ez, ez), axis=1), 90)))
    rad = np.array(rad)
    keep = rad <= WIDE * float(np.median(rad))
    r = float(rad[keep].max()) + margin
    o = c + float((pts[0] - c) @ ez) * ez                   # the root's foot on the axis
    length = float((pts[0] - pts[-1]) @ ez)
    if frame_like is not None:
        ey = np.asarray(frame_like, float)[1]
        ey = ey - (ey @ ez) * ez
        R = np.stack([np.cross(_unit(ey), ez), _unit(ey), ez]) if np.linalg.norm(ey) > 1e-6 else ring_frame(ez)
    else:
        R = ring_frame(ez)
    g = {'o': np.round(o, 3).tolist(), 'R': np.round(R, 6).tolist(), 'r': round(r, 3),
         'h0': round(-max(length, 1.0), 3), 'h1': 0.0, 'points': []}
    return g, {'sections': int(len(found)), 'of': int(len(SECTIONS)), 'dropped': int(len(found) - keep.sum()),
               'bend_deg': round(bend_deg(pts), 1)}


def points_run(body, a, b, rounds=2):
    """The two ends ((2, 3) mm) of the line through the body's middle between skin points a and b: the body cut across
    the way from a to b at SECTIONS of it, the sections far wider than the others dropped (a shoulder clicked: its
    section takes in the torso), the line fitted through the others' centers, a and b put down on it. Again along that
    line (the first cuts follow the skin between the clicks, the second the limb). Not the centers of the sections at
    a and b themselves: on the bundled avatar the one at the shoulder was the torso's, and the guide lay 24 degrees
    off the arm (2026-12-10). Raises ValueError when fewer than two sections are found."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    p0, p1 = a, b
    for _ in range(rounds):
        d = p1 - p0
        if np.linalg.norm(d) < 1e-6:
            raise ValueError("the two points are at one place")
        C, size = [], []
        for f in SECTIONS:
            s = p0 + f * d
            best = None
            for P in plane_loops(body, s, d):
                k = 0 if _surrounds(P, s, d) else 1            # a loop round the seed before one beside it
                m = float(np.min(np.linalg.norm(P - s, axis=1)))
                if best is None or (k, m) < best[0]:
                    best = ((k, m), P)
            if best is not None:
                c = best[1].mean(0)
                C.append(c)
                size.append(float(np.percentile(np.linalg.norm(best[1] - c, axis=1), 90)))
        if len(C) < 2:
            raise ValueError("no section of the body between the points")
        C, size = np.array(C), np.array(size)
        keep = size <= WIDE * float(np.median(size))
        C = C[keep] if keep.sum() >= 2 else C
        cm = C.mean(0)
        u = np.linalg.svd(C - cm)[2][0]
        u = u if u @ d > 0 else -u
        p0, p1 = cm + float((a - cm) @ u) * u, cm + float((b - cm) @ u) * u
    return np.array([p0, p1])


def points_guide(body, a, b, frame_like=None):
    """guide() between skin points a and b: through their sections' centers, not along the skin."""
    return guide(body, points_run(body, a, b), frame_like=frame_like)


def mirrored_frame(R):
    """A frame's mirror image in the x plane (rows ex, ey, ez), as guide_edit.mirror: ex flipped, ey / ez mirrored."""
    S_ = np.diag([-1.0, 1.0, 1.0])
    R = np.asarray(R, float)
    return np.stack([-(S_ @ R[0]), S_ @ R[1], S_ @ R[2]])


def cursor_guide(at_mm, r=80.0, length=300.0):
    """A guide added at the 3D cursor: upright, its bottom on it (user 2026-12-11: centered on the world origin it
    was half under the floor)."""
    return {'o': [round(float(v), 3) for v in at_mm], 'R': np.round(ring_frame([0, 0, 1]), 6).tolist(),
            'r': float(r), 'h0': 0.0, 'h1': float(length), 'points': []}
