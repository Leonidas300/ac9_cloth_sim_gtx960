# SPDX-License-Identifier: GPL-3.0-or-later
"""A piece born from a 2D pattern operation (a closed internal shape copied as a piece, a duplicated piece, a mirror
copy) shows where it was born, on its original's 3D shape now (user 2026-12-08: "2D で生まれた図形は、生まれた所の 3D
の形に出る"). No bpy: the map from the new piece's layout to its original's, the shape on the original, the lift.

The record kept in the placement (spec['placement'][piece]['born']): {'from': original, 'map': [[a, b, tx],
[c, d, ty]] (the new piece's layout point p -> the original's A @ p + t when it was born: a shift, or a mirror across
one layout axis), 'at': {'c': [x, y, spin], 'p': [x, y, spin]} (the two pieces' placement anchors and spins then),
'lift': mm off the original's face, 'side': +1 / -1, 'mirror': plane or absent}. Moving or turning either piece in
the layout later moves its anchor and spin (core/draft.transform_piece and the like), so the map now is the one then
with those moves taken out (current_map): moving the copy aside in the layout does not slide it over its original, and
turning it there does not turn it on the body. Once shown it is a piece of its own: it does not follow its original
(user 2026-12-10, the 2026-12-08 answer b-2 taken back)."""
import numpy as np

KEY = 'born'
MIN_LIFT_MM = 1.0       # dress.ONE_LAYER_GAP_MM reads it: two layers this far apart at least (0.5 mm crossed 117 times)
OUTSIDE_MM = 2.0        # a born piece carried more than this off its original's layout is not written on it


def shift_map(child_center, parent_center):
    """The map of a copy moved as a whole (no turn): child point -> parent point."""
    t = np.asarray(parent_center, float) - np.asarray(child_center, float)
    return [[1.0, 0.0, float(t[0])], [0.0, 1.0, float(t[1])]]


def mirror_map(child_center, parent_center, axis):
    """The map of a mirror copy drawn mirrored across layout axis `axis` (0: x, 1: y): child point -> parent point."""
    A = np.eye(2)
    A[axis, axis] = -1.0
    t = np.asarray(parent_center, float) - A @ np.asarray(child_center, float)
    return [[float(A[0, 0]), float(A[0, 1]), float(t[0])], [float(A[1, 0]), float(A[1, 1]), float(t[1])]]


def apply(m, P):
    """Child layout points P (n, 2) as the original's layout points."""
    M = np.asarray(m, float)
    return np.asarray(P, float).reshape(-1, 2) @ M[:, :2].T + M[:, 2]


def inverse(m):
    M = np.asarray(m, float)
    A = np.linalg.inv(M[:, :2])
    t = -A @ M[:, 2]
    return [[float(A[0, 0]), float(A[0, 1]), float(t[0])], [float(A[1, 0]), float(A[1, 1]), float(t[1])]]


def valid(rec):
    """A readable record: from a name, a 2 x 3 map whose 2 x 2 part is a shift or one axis mirrored (as born), a
    finite lift."""
    try:
        M = np.asarray(rec['map'], float)
        A = M[:, :2]
        return (isinstance(rec['from'], str) and M.shape == (2, 3) and np.isfinite(M).all()
                and np.allclose(np.abs(A), np.eye(2), atol=1e-9) and np.isfinite(float(rec.get('lift', 0.0))))
    except (KeyError, TypeError, ValueError):
        return False


def frame(pl):
    """[anchor x, anchor y, spin] of a placement record (None without an anchor)."""
    if not pl or 'anchor' not in pl:
        return None
    a = pl['anchor']
    return [round(float(a[0]), 4), round(float(a[1]), 4), round(float(pl.get('spin', 0.0) or 0.0), 6)]


def _turn(deg):
    a = np.radians(float(deg))
    return np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])


def current_map(rec, child_pl, parent_pl):
    """The record's map for the layout now: the child's layout moves since it was born (its anchor and spin then ->
    now) undone, the born map, then the original's layout moves since applied. child_pl / parent_pl: the two
    placement records now (mirror_twins). None when either has no anchor; the map as born for a record without 'at'."""
    M = np.asarray(rec['map'], float)
    at = rec.get('at')
    if not at:
        return rec['map']
    fc, fp = frame(child_pl), frame(parent_pl)
    if fc is None or fp is None:
        return None
    c0, p0 = np.asarray(at['c'], float), np.asarray(at['p'], float)
    A1 = _turn(c0[2] - fc[2])                          # undo the child's turn since
    t1 = c0[:2] - A1 @ np.asarray(fc[:2])
    A3 = _turn(fp[2] - p0[2])                          # the original's turn since
    t3 = np.asarray(fp[:2]) - A3 @ p0[:2]
    A = A3 @ M[:, :2] @ A1
    t = A3 @ (M[:, :2] @ t1 + M[:, 2]) + t3
    return [[float(A[0, 0]), float(A[0, 1]), float(t[0])], [float(A[1, 0]), float(A[1, 1]), float(t[1])]]


def outside_mm(Q, V, T):
    """How far (mm) the farthest of the points Q (n, 2) lies outside the triangles (V, T) of a layout (0: all in)."""
    Q, V, T = np.asarray(Q, float).reshape(-1, 2), np.asarray(V, float), np.asarray(T, int)
    if not len(T) or not len(Q):
        return float('inf') if len(Q) else 0.0
    # a layout mesh is flat and does not overlap itself: its triangles cover what its border edges (an edge of one
    # triangle only) enclose. Inside by counting crossings of the border, the distance from outside is to the border.
    # (Every point against every triangle took a minute on a big piece, 2026-12-10.)
    E, n = np.unique(np.sort(np.vstack([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1), axis=0,
                     return_counts=True)
    E = E[n == 1]
    P0, P1 = V[E[:, 0]], V[E[:, 1]]
    e = P1 - P0
    ee = np.maximum((e * e).sum(1), 1e-12)
    up = P1[:, 1] - P0[:, 1]
    step = max(1, int(4e6 // max(len(E), 1)))
    worst = 0.0
    for k in range(0, len(Q), step):
        q = Q[k:k + step, None, :]
        u = np.clip(((q - P0) * e).sum(-1) / ee, 0.0, 1.0)
        d = np.linalg.norm(P0 + u[..., None] * e - q, axis=-1).min(1)
        y = q[..., 1]
        spans = (P0[:, 1] > y) != (P1[:, 1] > y)
        with np.errstate(divide='ignore', invalid='ignore'):
            x = P0[:, 0] + (y - P0[:, 1]) * e[:, 0] / np.where(up == 0, 1.0, up)
        inside = ((spans & (q[..., 0] < x)).sum(1) % 2 == 1) | (d <= 1e-6)
        if (~inside).any():
            worst = max(worst, float(d[~inside].max()))
    return worst


def lift_mm(thickness_parent, thickness_child):
    """How far off the original's face a copy starts: the mean of the two fabrics' thicknesses (mm), at least
    MIN_LIFT_MM (bigger than the cloth contact distance, well under a wrinkle)."""
    a, b = (float(x or 0.0) for x in (thickness_parent, thickness_child))
    return max(0.5 * (a + b), MIN_LIFT_MM)


def vertex_normals(X, T):
    """Area-weighted vertex normals of a triangle mesh (n, 3), unit length (0 for a vertex with no face)."""
    X, T = np.asarray(X, float), np.asarray(T, int)
    N = np.zeros_like(X)
    if len(T):
        fn = np.cross(X[T[:, 1]] - X[T[:, 0]], X[T[:, 2]] - X[T[:, 0]])
        for k in range(3):
            np.add.at(N, T[:, k], fn)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)


def wraps(N):
    """Does a piece with vertex normals N (n, 3) wrap around something, no one direction most of it faces? The limits
    of outside.front_direction, which refuses such a piece: their mean under 0.25 long, or under 90 % of them within
    84 degrees of it."""
    N = np.asarray(N, float).reshape(-1, 3)
    N = N[np.linalg.norm(N, axis=1) > 0.5]
    if not len(N):
        return False
    v = N.mean(0)
    length = float(np.linalg.norm(v))
    return length < 0.25 or float(np.mean(N @ (v / length) > 0.1)) < 0.9


def shape_on(rec, F, Vp, Tp, Xp, mapper, side=None, mirror=None):
    """The child's shape (n, 3, world mm) on its original's: its layout points F carried by the record's map onto the
    original (layout Vp, triangles Tp, shape Xp) by mapper(Q, V, T, X) (dress._bary_map_extend), then lifted along
    the original's smoothed normal by rec['lift'] mm, on the side side(Y, N) -> +1 / -1 says (away from the body; None:
    +1). mirror: (plane, center) for a mirror copy -- the points mirrored in that plane, not lifted. rec['map'] is the map
    now (current_map). Returns (Y, sign), Y None when the points fall off the original's layout."""
    Q = apply(rec['map'], F)
    if outside_mm(Q, Vp, Tp) > OUTSIDE_MM:
        return None, 0                    # no longer over its original (cut, or another piece of that name)
    Y = np.asarray(mapper(Q, np.asarray(Vp, float), np.asarray(Tp), np.asarray(Xp, float)), float)
    if mirror is not None:
        from .spec import mirror_points
        return mirror_points(Y, mirror[0], mirror[1]), 0
    lift = float(rec.get('lift', 0.0))
    if lift <= 0.0:
        return Y, 0
    N = np.asarray(mapper(Q, np.asarray(Vp, float), np.asarray(Tp), vertex_normals(Xp, Tp)), float)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
    s = 1 if side is None else (1 if side(Y, N) >= 0 else -1)
    return Y + s * lift * N, s


def record_of(spec, name):
    """The born record of piece `name` when it reads, else None."""
    rec = (spec.get('placement', {}).get(name) or {}).get(KEY)
    return rec if rec and valid(rec) else None
