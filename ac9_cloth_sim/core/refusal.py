# SPDX-License-Identifier: GPL-3.0-or-later
"""A refused edit that still has a shape to show (no bpy).

An edit dialog (Extend, Numeric Input, Parallel Line, Dart, Slash and Spread, Match Length) previews its result on the
pattern. When the result may not be kept (the outline crosses itself, a line leaves the piece), the preview dropped
the shape and kept only the reason, so it was not clear what went wrong (user 2026-12-08: an extension refused by a
5 mm edge next to it, its new start running over the top edge). Refused carries the shape it would have made and
the points where it goes wrong; the pattern editor draws them in red under the reason. It is a ValueError, so every
place that catches a refusal still does."""
import numpy as np


class Refused(ValueError):
    """outlines: {piece: ring (n, 2) mm, layout}; lines: [(m, 2) mm] (internal lines of the shape); points: (k, 2) mm,
    where it goes wrong (marked)."""

    def __init__(self, message, outlines=None, lines=(), points=()):
        super().__init__(message)
        self.outlines = {str(k): np.asarray(v, float) for k, v in (outlines or {}).items()}
        self.lines = [np.asarray(P, float) for P in lines if len(P) >= 2]
        self.points = np.asarray(list(points), float).reshape(-1, 2)


def _cross(x, y):
    return x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]


def segment_hits(P, Q, closed_p=True, closed_q=None, same=None):
    """[(point, i, j)]: where segment i of polyline P meets segment j of Q (crossings, touches and the ends of an
    overlap). same (default: P is Q): skip a segment against itself and its neighbors."""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    same = (P is Q) if same is None else same
    closed_q = closed_p if closed_q is None else closed_q
    A, B = (P, np.roll(P, -1, 0)) if closed_p else (P[:-1], P[1:])
    C, D = (Q, np.roll(Q, -1, 0)) if closed_q else (Q[:-1], Q[1:])
    n, m = len(A), len(C)
    out = []
    for i in range(n):
        a, b = A[i], B[i]
        js = np.arange(m)
        if same:
            near = {i, (i + 1) % m, (i - 1) % m} if closed_p else {i, i + 1, i - 1}
            js = js[[j not in near and j > i for j in js]]
        if not len(js):
            continue
        c, d = C[js], D[js]
        ab, cd, ca = b - a, d - c, c - a
        den = _cross(ab, cd)
        par = np.abs(den) < 1e-12
        t = _cross(ca, cd) / np.where(par, 1, den)
        u = _cross(ca, ab) / np.where(par, 1, den)
        hit = ~par & (t >= -1e-9) & (t <= 1 + 1e-9) & (u >= -1e-9) & (u <= 1 + 1e-9)
        for k in np.flatnonzero(hit):
            out.append((a + t[k] * ab, i, int(js[k])))
        col = par & (np.abs(_cross(ca, ab)) < 1e-9)
        L = float(ab @ ab)
        for k in np.flatnonzero(col):
            if L < 1e-18:
                continue
            s0, s1 = sorted((float((c[k] - a) @ ab) / L, float((d[k] - a) @ ab) / L))
            lo, hi = max(0.0, s0), min(1.0, s1)
            if lo <= hi + 1e-9:
                out.append((a + 0.5 * (lo + hi) * ab, i, int(js[k])))
    return out


def crossings(B):
    """Points where closed ring B crosses or touches itself (segments not next to each other)."""
    return [p for p, _, _ in segment_hits(B, B)]


def problem_points(spec, names):
    """Where pieces `names` go wrong (draft.problems): the outline's crossings, a too short edge's middle."""
    from . import draft as D, spec as S
    pts = []
    for nm in names:
        try:
            pc = D.piece(spec, nm)
        except (KeyError, StopIteration, ValueError):
            continue
        pts += crossings(S.Outline(pc).B)
        for e in pc['edges']:
            if S.polyline_len(e['pts']) < D.MIN_EDGE:
                pts.append(np.asarray(e['pts'], float).mean(0))
    return pts


def shape_of(spec, names):
    """(outlines, internal lines) of pieces `names` of spec, to draw."""
    from . import draft as D, spec as S
    outlines, lines = {}, []
    for nm in names:
        try:
            pc = D.piece(spec, nm)
        except (KeyError, StopIteration, ValueError):
            continue
        outlines[nm] = S.Outline(pc).B
        lines += [np.asarray(it['pts'], float) for it in pc.get('internals', [])
                  if it.get('kind') != 'baseline' and len(it['pts']) >= 2]
    return outlines, lines


def line_points(spec, name, lid):
    """Where internal line lid of piece name crosses the outline (not at its own ends) or itself."""
    from . import draft as D, spec as S
    pc = D.piece(spec, name)
    it = D.internal(pc, lid)
    P = np.asarray(it['pts'], float)
    closed = bool(it.get('closed'))
    if closed and len(P) > 1 and np.linalg.norm(P[0] - P[-1]) < 1e-6:
        P = P[:-1]
    hits = [p for p, _, _ in segment_hits(P, S.Outline(pc).B, closed_p=closed, closed_q=True, same=False)]
    if not closed:
        hits = [p for p in hits if min(np.linalg.norm(p - P[0]), np.linalg.norm(p - P[-1])) > 0.5]
    return hits + [p for p, _, _ in segment_hits(P, P, closed_p=closed)]


def refuse_problems(spec, names, prefix="", lines=None):
    """Raise Refused (the shape of pieces `names`, where it goes wrong) when draft.problems finds anything, or
    draft.internal_problems for the internal lines lines ({piece: [line id]}), checked after."""
    from . import draft as D
    bad = list(D.problems(spec, list(names)))
    for nm, ids in (lines or {}).items():
        bad += D.internal_problems(spec, nm, list(ids))
    if bad:
        outlines, drawn = shape_of(spec, set(names) | set(lines or {}))
        pts = problem_points(spec, names)
        for nm, ids in (lines or {}).items():
            for lid in ids:
                try:
                    pts += line_points(spec, nm, lid)
                except (KeyError, StopIteration, ValueError):
                    pass
        raise Refused(prefix + bad[0], outlines, drawn, pts)
