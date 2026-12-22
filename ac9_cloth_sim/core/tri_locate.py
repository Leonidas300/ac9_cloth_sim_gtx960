# SPDX-License-Identifier: GPL-3.0-or-later
"""The triangle of a flat mesh each flat point lies in, with the point's weights there, and a mesh's rim."""
import hashlib

import numpy as np

INSIDE = 1e-6        # a point this far inside one triangle (as a weight) is in no other one of the same flat mesh
_last = {'key': None, 'got': None}


def rim_edges(T):
    """The edges (n, 2), the smaller vertex first, in rows' order, that only one of the triangles T has. Each edge is
    sorted as one number: numpy's sort of rows was most of an outline's cost on a fine mesh."""
    T = np.asarray(T, np.int64).reshape(-1, 3)
    if not len(T):
        return np.zeros((0, 2), np.int64)
    e = np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), axis=1)
    n = int(e.max()) + 1
    keys, count = np.unique(e[:, 0] * n + e[:, 1], return_counts=True)
    keys = keys[count == 1]
    return np.stack([keys // n, keys % n], 1)


def _weights(Q, A, B, C):
    """(u, v, w) of points Q in triangles (A, B, C), the last axis x, y."""
    v0, v1, v2 = B - A, C - A, Q - A
    d00 = (v0 * v0).sum(-1); d01 = (v0 * v1).sum(-1); d11 = (v1 * v1).sum(-1)
    d20 = (v2 * v0).sum(-1); d21 = (v2 * v1).sum(-1)
    den = d00 * d11 - d01 * d01
    with np.errstate(divide='ignore', invalid='ignore'):
        v = (d11 * d20 - d01 * d21) / den
        w = (d00 * d21 - d01 * d20) / den
    return 1 - v - w, v, w


def _worst(u, v, w):
    return np.nan_to_num(np.minimum(np.minimum(u, v), w), nan=-np.inf)


def _inside(Q, A, B, C):
    """The triangle each point is well inside of, -1 where none: the triangles are put in the cells of a grid they
    touch, and a point is tried against the ones of its cell."""
    n = len(A)
    out = np.full(len(Q), -1, np.int64)
    lo = np.minimum(np.minimum(A, B), C)
    hi = np.maximum(np.maximum(A, B), C)
    if not n or not len(Q) or not (np.isfinite(lo).all() and np.isfinite(hi).all() and np.isfinite(Q).all()):
        return out
    o, span = lo.min(0), np.maximum(hi.max(0) - lo.min(0), 1e-9)
    h = max(float(np.sqrt(span[0] * span[1] / n)) * 1.5, float(span.max()) / 2000.0)
    nx, ny = (int(s // h) + 1 for s in span)
    c0, c1 = np.floor((lo - o) / h).astype(np.int64), np.floor((hi - o) / h).astype(np.int64)
    wx, wy = c1[:, 0] - c0[:, 0] + 1, c1[:, 1] - c0[:, 1] + 1
    m = wx * wy
    if int(m.sum()) > 64 * n + 4096:             # long thin triangles over many cells: left to the other search
        return out
    tri = np.repeat(np.arange(n), m)
    k = np.arange(len(tri)) - np.repeat(np.cumsum(m) - m, m)
    cell = (c0[tri, 1] + k // wx[tri]) * nx + c0[tri, 0] + k % wx[tri]
    by = np.argsort(cell, kind='stable')
    tri = tri[by]
    count = np.bincount(cell, minlength=nx * ny)
    start = np.cumsum(count) - count
    q = np.floor((Q - o) / h).astype(np.int64)
    on = np.nonzero((q[:, 0] >= 0) & (q[:, 1] >= 0) & (q[:, 0] < nx) & (q[:, 1] < ny))[0]
    qc = q[on, 1] * nx + q[on, 0]
    m = count[qc]
    p = np.repeat(on, m)
    t = tri[np.repeat(start[qc], m) + np.arange(len(p)) - np.repeat(np.cumsum(m) - m, m)]
    hit = _worst(*_weights(Q[p], A[t], B[t], C[t])) > INSIDE
    out[p[hit]] = t[hit]
    return out


def locate(Q, V, T, k=16):
    """(triangle, weights (n, 3), the smallest weight) of flat points Q in the flat mesh (V, T): the triangle a point
    is in; outside or on an edge, the least outside of the k with the nearest centers. The weights are not clamped.

    Most points of a carried shape are inside a triangle, and those are found all at once; a tree search per point
    was most of an Update 3D on a fine mesh. The last answer is kept: one shape's positions, its made positions and
    each fold's are carried through the same points one after the other."""
    Q, V, T = np.asarray(Q, np.float64), np.asarray(V, np.float64), np.asarray(T, np.int64)
    digest = hashlib.sha1(repr((Q.shape, V.shape, T.shape, k)).encode('ascii'))
    for a in (Q, V, T):
        digest.update(np.ascontiguousarray(a).tobytes())
    key = digest.digest()
    if _last['key'] == key:
        return tuple(a.copy() for a in _last['got'])
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    tri = _inside(Q, A, B, C)
    rest = np.nonzero(tri < 0)[0]
    if len(rest):
        from mathutils.kdtree import KDTree
        cen = (A + B + C) / 3.0
        n = min(k, len(T))
        tree = KDTree(len(T))
        for i, (x, y) in enumerate(cen.tolist()):
            tree.insert((x, y, 0.0), i)
        tree.balance()
        cand = np.array([[i for _co, i, _d in tree.find_n((x, y, 0.0), n)] for x, y in Q[rest].tolist()], np.int64)
        worst = _worst(*_weights(Q[rest][:, None, :], A[cand], B[cand], C[cand]))
        tri[rest] = cand[np.arange(len(rest)), np.argmax(worst, 1)]
    u, v, w = _weights(Q, A[tri], B[tri], C[tri])
    got = (tri, np.stack([u, v, w], 1), _worst(u, v, w))
    _last.update(key=key, got=got)
    return tuple(a.copy() for a in got)
