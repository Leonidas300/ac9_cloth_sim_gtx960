# SPDX-License-Identifier: GPL-3.0-or-later
"""Placement guides from the avatar's body mesh (no bpy, numpy only).

A guide is a finite cylinder a piece is laid round: torso, neck, the two upper arms, the two legs.
Everything is found from exact horizontal sections of the body (plane x triangle edges, split into
closed loops) and is relative to the body (torso length = neck base - crotch), so A-pose and T-pose
avatars of any size go through the same code. Body coordinates are mm, z up, the avatar facing -y.

Guide frame: origin o, axis ez (for the torso / neck / legs: world up; for an arm: up the arm, towards
the shoulder), ey (the top of the arm; world -y = the front for the vertical ones), ex = ey x ez.
A point is given by (theta, h): h along ez from o, theta counter-clockwise about ez from ex. A flat
piece is laid with its +y along ez and its +x counter-clockwise (the viewer's right, seen from outside).
"""
import numpy as np

try:
    from ..solver import mesh_weld as MW
except ImportError:         # loaded on its own, by file (tests, tools): this module stays numpy-only
    import importlib.util as _ilu
    import os as _os
    _sp = _ilu.spec_from_file_location('ac9_mesh_weld', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                                                      '..', 'solver', 'mesh_weld.py'))
    MW = _ilu.module_from_spec(_sp)
    _sp.loader.exec_module(MW)
try:
    from . import guide_kind as GK
except ImportError:         # loaded on its own, by file
    import importlib.util as _ilu
    import os as _os
    _sp = _ilu.spec_from_file_location('ac9_guide_kind', _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                                                       'guide_kind.py'))
    GK = _ilu.module_from_spec(_sp)
    _sp.loader.exec_module(GK)


class Body:
    def __init__(self, co_mm, tri):
        self.B = np.asarray(co_mm, float)
        self.T = np.asarray(tri, np.int64)
        # the sections follow the triangles' shared edges: count the vertices at one place as one, or a body split
        # along its UV seams cuts into open pieces, not loops (solver/mesh_weld.py). T itself stays as given
        # (a tape's anchor is a triangle and its weights)
        self.rep = rep = MW.weld_index(self.B)
        self.W = W = rep[self.T] if len(self.T) else self.T     # T by place: for what asks which triangles meet
        self.keep = keep = np.unique(rep)                    # one vertex per place (the lowest index there)
        self.welded = int(len(rep) - len(keep))
        # the points once each, for what weighs them (an arm's mean and line): a split copy would count twice
        self.Bu = self.B[keep] if self.welded else self.B
        E = np.sort(np.r_[W[:, [0, 1]], W[:, [1, 2]], W[:, [2, 0]]], axis=1)
        # an edge as one number, in the order of its rows: sorting the rows was half of a first placement on a dense body
        n = max(len(self.B), 1)
        keys, e_inv = np.unique(E[:, 0] * n + E[:, 1], return_inverse=True)
        self.Eu = np.stack([keys // n, keys % n], 1)
        self.e_of_t = e_inv.reshape(3, -1).T
        self.z0, self.z1 = float(self.B[:, 2].min()), float(self.B[:, 2].max())
        self._loops = {}            # z -> the loops (dress keeps one Body while the body stays: asked again per press)

    def loops(self, z):
        """Closed section loops at height z, each an (n, 2) point array (unordered)."""
        z = float(z)
        if z not in self._loops:
            if len(self._loops) > 500:      # ~3.6 KB each, one prepare asks ~60
                self._loops.clear()
            self._loops[z] = self._loops_at(z)
        return [P.copy() for P in self._loops[z]]

    def _loops_at(self, z):
        B, Eu = self.B, self.Eu
        za, zb = B[Eu[:, 0], 2] - z, B[Eu[:, 1], 2] - z
        cut = (za * zb) < 0
        if not cut.any():
            return []
        ids = -np.ones(len(Eu), np.int64)
        ids[cut] = np.arange(cut.sum())
        t = za[cut] / (za[cut] - zb[cut])
        P = B[Eu[cut, 0]] + t[:, None] * (B[Eu[cut, 1]] - B[Eu[cut, 0]])
        tc = ids[self.e_of_t]
        tc = tc[(tc >= 0).sum(1) == 2]
        pr = np.sort(tc, axis=1)[:, 1:]                     # the two cut edges of each cut triangle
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
        out = []
        for l in np.unique(lab):
            m = lab == l
            if m.sum() >= 5:
                out.append(P[m][:, :2])
        return out

    def torso(self, z):
        c = [P for P in self.loops(z) if P[:, 0].min() < 0 < P[:, 0].max()]
        return max(c, key=lambda P: np.ptp(P[:, 0])) if c else None


def _ring_frame(ez):
    ez = np.asarray(ez, float) / np.linalg.norm(ez)
    ref = np.array([0.0, -1.0, 0.0]) if abs(ez[2]) > 0.9 else np.array([0.0, 0.0, 1.0])
    ey = ref - (ref @ ez) * ez
    ey /= np.linalg.norm(ey)
    ex = np.cross(ey, ez)
    return np.stack([ex, ey, ez])


def measure(body):
    """Levels (mm) and upper-arm axes, as in the experiment's measure_body.py."""
    B, z0, z1 = body.Bu, body.z0, body.z1
    zs = np.arange(z0 + 50, z1, 5.0)
    z_crotch = float(max(z for z in zs if z < z0 + 0.6 * (z1 - z0) and body.torso(z) is None))
    rows = []
    for z in np.arange(z_crotch + 5, z1 - 2, 5.0):
        P = body.torso(z)
        if P is None:
            continue
        c = 0.5 * (P.min(0) + P.max(0))
        rows.append((float(z), float(np.ptp(P[:, 0])), float(np.ptp(P[:, 1])), float(c[0]), float(c[1]),
                     float(np.percentile(np.linalg.norm(P - c, axis=1), 95))))
    R = np.array(rows)
    wid = R[:, 1]
    i_hipmax = int(np.argmax(np.where(R[:, 0] < z_crotch + 0.3 * (z1 - z_crotch), wid, 0)))
    jump = [i for i in range(i_hipmax + 3, len(R)) if wid[i] > 1.25 * wid[i - 1] and wid[i] - wid[i - 1] > 15]
    z_armpit = float(R[jump[0] - 1, 0])
    w_arm = float(R[R[:, 0] <= z_armpit][-1, 1])
    neck_r = R[(R[:, 0] > z_armpit) & (R[:, 1] < 0.4 * w_arm)]
    z_neck = float(neck_r[0, 0])
    TL = z_neck - z_crotch
    half_arm = 0.5 * w_arm

    def arm_axis(sgn):
        zr, hw = R[:, 0], 0.5 * R[:, 1]
        hwz = np.where(B[:, 2] > z_armpit, half_arm, np.interp(B[:, 2], zr, hw))
        A_ = B[(sgn * B[:, 0] > hwz + 0.04 * TL) & (B[:, 2] > z_armpit - 0.6 * TL)]
        m_ = A_.mean(0)
        u = np.linalg.svd(A_ - m_, full_matrices=False)[2][0]
        if u[0] * sgn < 0:
            u = -u
        t = (A_ - m_) @ u
        U = A_[t < t.min() + 0.45 * np.ptp(t)]
        # the guide's axis is the whole arm's line (shoulder to hand, the first principal direction of all its
        # points), the line Dress already wrapped the sleeves round. It was the upper arm's own axis (the first 45 %
        # of the arm's points from the shoulder), but the shoulder's mass there (160-190 mm tall next to the armpit,
        # where the vertices are dense) stood that axis up: on the bundled avatar 17 deg from vertical for an arm at
        # 26, and the cylinder drawn along it ran off the forearm towards the body, the arm's cross-section centers
        # up to 70 mm from its axis at the wrist end (24 mm round the whole arm's line, 2026-11-15). Round the upper
        # arm's axis the forearm of an avatar with its arms out at a flatter angle lay 74 mm off too (2026-10-09):
        # that is why the whole arm's line was kept beside it ('full'), now the same line
        ez = u if u[0] * sgn < 0 else -u                    # up the arm, towards the shoulder
        Rm = _ring_frame(ez)
        # the origin stays by the upper arm, where it was (a placement's h is measured from it)
        o = m_ + float((U.mean(0) - m_) @ ez) * ez
        r = np.linalg.norm(((U - o) @ Rm.T)[:, :2], axis=1)
        hh = (A_ - o) @ Rm[2]
        return {'o': o, 'R': Rm, 'r_p90': float(np.percentile(r, 90)), 'h0': float(hh.min()), 'h1': float(hh.max()),
                'len_arm': float(np.ptp(t)), 'angle_from_vertical_deg': float(np.degrees(np.arccos(abs(ez[2])))),
                'o_full': o, 'ez_full': ez}
    return {'z_min': z0, 'z_top': z1, 'z_crotch': z_crotch, 'z_armpit': z_armpit, 'z_neck': z_neck,
            'torso_len': TL, 'torso_half_width_armpit': half_arm, 'rows': R,
            'arm_L': arm_axis(+1), 'arm_R': arm_axis(-1)}


def guides(body, margin=15.0):
    """The six placement guides: {name: {'o', 'R' (rows ex, ey, ez), 'r', 'h0', 'h1'}} in mm."""
    m = measure(body)
    R, TL = m['rows'], m['torso_len']
    zc, za, zn = m['z_crotch'], m['z_armpit'], m['z_neck']
    out = {}
    tor = R[(R[:, 0] > zc) & (R[:, 0] < za)]
    c = np.median(tor[:, 3:5], axis=0)
    out['torso'] = {'o': np.array([c[0], c[1], zc]), 'R': _ring_frame([0, 0, 1]),
                    'r': float(tor[:, 5].max() + margin), 'h0': -0.25 * TL, 'h1': zn - zc}
    nk = R[(R[:, 0] > zn) & (R[:, 0] < zn + 0.15 * TL)]
    if len(nk):
        cn = np.median(nk[:, 3:5], axis=0)
        out['neck'] = {'o': np.array([cn[0], cn[1], zn]), 'R': _ring_frame([0, 0, 1]),
                       'r': float(nk[:, 5].max() + margin), 'h0': -0.05 * TL, 'h1': 0.2 * TL}
    for side, key in (('arm_L', 'arm_L'), ('arm_R', 'arm_R')):
        a = m[key]
        out[side] = {'o': a['o'], 'R': a['R'], 'r': a['r_p90'] + margin,
                     'h0': a['h1'] - a['len_arm'], 'h1': a['h1'],
                     'full': {'o': a['o_full'], 'R': _ring_frame(a['ez_full'])}}
    for side, sgn in (('leg_L', 1), ('leg_R', -1)):
        cs, rs = [], []
        for z in np.arange(m['z_min'] + 0.1 * TL, zc - 0.02 * TL, 0.05 * TL):
            L = [P for P in body.loops(z) if sgn * P[:, 0].mean() > 0]
            if not L:
                continue
            P = max(L, key=len)
            cc = 0.5 * (P.min(0) + P.max(0))
            cs.append(cc)
            rs.append(np.percentile(np.linalg.norm(P - cc, axis=1), 95))
        if cs:
            cc = np.median(np.array(cs), axis=0)
            out[side] = {'o': np.array([cc[0], cc[1], m['z_min']]), 'R': _ring_frame([0, 0, 1]),
                         'r': float(max(rs) + margin), 'h0': 0.0, 'h1': zc - m['z_min']}
    for k, g in out.items():
        g['points'] = _snap_points(k, g, m)
    return out, m


_DIRS = {'front': (0, -1, 0), 'back': (0, 1, 0), 'left': (1, 0, 0), 'right': (-1, 0, 0),
         'top': (0, 0, 1), 'under': (0, 0, -1)}


def _theta_of(g, d):
    Rm = np.asarray(g['R'], float)
    d = np.asarray(d, float)
    return float(np.degrees(np.arctan2(d @ Rm[1], d @ Rm[0])))


def torso_levels(m):
    """Heights (mm, world z) of the bust, the waist and the hip, found from the torso's sections. The placement
    points and the body measurements (core/measure.py) both use these, so the two never disagree."""
    R, TL, zc = m['rows'], m['torso_len'], m['z_crotch']
    area = R[:, 1] * R[:, 2]
    wr = (R[:, 0] > zc + 0.15 * TL) & (R[:, 0] < m['z_armpit'] - 0.1 * TL)
    z_waist = float(R[wr][np.argmin(area[wr]), 0]) if wr.any() else zc + 0.4 * TL
    hr = (R[:, 0] > zc + 0.05 * TL) & (R[:, 0] < z_waist)
    # hip: the deepest level (the seat). The width only narrows from the crotch up (the thighs' tops are
    # in the section), measured on three avatars; the depth peaks at 0.15-0.21 of the torso length
    z_hip = float(R[hr][np.argmax(R[hr][:, 2]), 0]) if hr.any() else zc + 0.15 * TL
    br = (R[:, 0] > z_waist + 0.05 * TL) & (R[:, 0] <= m['z_armpit'] - 0.05 * TL)   # not the shoulders
    z_bust = float(R[br][np.argmax(area[br]), 0]) if br.any() else m['z_armpit'] - 0.1 * TL
    return {'chest': z_bust, 'waist': z_waist, 'hip': z_hip}


def _snap_points(name, g, m):
    """Named spots a piece snaps to (arrangement points): [{'name', 'theta', 'h'}].
    Levels come from the body (torso: bust / waist / hip found from the sections; limbs: fractions of the guide)."""
    TL, zc = m['torso_len'], m['z_crotch']
    pts = []

    def add(label, dirs, h):
        for dn in dirs:
            pts.append({'name': f"{label} {dn}", 'theta': round(_theta_of(g, _DIRS[dn]), 3), 'h': round(float(h), 3)})
    kind = GK.kind(name, g)
    if kind == 'torso':
        for label, z in torso_levels(m).items():
            add(label, ('front', 'back', 'left', 'right'), z - zc)
    elif kind == 'neck':
        add('neck', ('front', 'back'), 0.05 * TL)
    elif kind == 'arm':
        L = g['h1'] - g['h0']
        for label, h in (('upper arm', g['h1'] - 0.2 * L), ('elbow', g['h1'] - 0.5 * L), ('wrist', g['h0'] + 0.08 * L)):
            add(label, ('top', 'front', 'back', 'under'), h)
    elif kind == 'leg':
        H = g['h1']
        outer, inner = ('left', 'right') if GK.side(name, g) == 'L' else ('right', 'left')
        for label, h in (('thigh', 0.8 * H), ('knee', 0.55 * H), ('ankle', 0.08 * H)):
            for dn, lab2 in (('front', 'front'), ('back', 'back'), (outer, 'outer'), (inner, 'inner')):
                pts.append({'name': f"{label} {lab2}", 'theta': round(_theta_of(g, _DIRS[dn]), 3), 'h': round(float(h), 3)})
    return pts


def to_json(gd):
    return {k: {'o': np.round(v['o'], 3).tolist(), 'R': np.round(v['R'], 6).tolist(), 'r': round(v['r'], 3),
                'h0': round(float(v['h0']), 3), 'h1': round(float(v['h1']), 3), 'points': v.get('points', []),
                **({'full': {'o': np.round(v['full']['o'], 3).tolist(), 'R': np.round(v['full']['R'], 6).tolist()}}
                   if 'full' in v else {})}
            for k, v in gd.items()}


def point(g, theta_deg, h, r=None):
    """World (mm) point on guide g at (theta, h), radius r (default the guide's)."""
    Rm = np.asarray(g['R'], float)
    th = np.radians(theta_deg)
    rr = g['r'] if r is None else r
    return np.asarray(g['o'], float) + rr * (np.cos(th) * Rm[0] + np.sin(th) * Rm[1]) + h * Rm[2]


def tilted(Q, r, tilt_deg):
    """(radius, height) per layout point Q (relative to the anchor) of a piece tilted tilt_deg about the line round
    the guide through its anchor (Tilt, user 2026-11-01: a collar's outer edge, low in the pattern, laid next to the
    neck; 90 lays it flat out, 180 turns it upside down). Its rows keep their length round, so the part tilted out
    is stretched round (the user's choice, 2026-11-01). 0: (r, the height) as before."""
    if not tilt_deg:
        return r, Q[:, 1]
    a = np.radians(float(tilt_deg))
    return r + np.sin(a) * Q[:, 1], np.cos(a) * Q[:, 1]


WRAP_MAX_SLOPE = 0.9     # a cone's radius grows at most this much per mm down the piece (its half-angle ~64 deg)


def wrap_of(pl):
    """(top, bottom) Wrap of a placed piece as shares (1.0: round its guide's cylinder, 0.0: flat where placed);
    bottom None: the same as the top. (1.0, None) for a piece that never had it set (the files before)."""
    pl = pl or {}
    wt = float(pl.get('wrap', 1.0))
    wb = pl.get('wrap_b')
    return wt, (None if wb is None else float(wb))


def is_wrapped_plain(pl):
    """A piece wrapped round its guide's cylinder as before Wrap (top 100 %, bottom the same)."""
    wt, wb = wrap_of(pl)
    return wt == 1.0 and (wb is None or wb == 1.0)


def rows_of(Q_rel):
    """(lowest, highest) layout y of a piece relative to its anchor: the rows its Wrap and Wrap, Bottom are at."""
    y = np.asarray(Q_rel, float)[:, 1]
    return float(y.min()), float(y.max())


def wrap_radii_at(r, wt, wb, rows):
    """(radius at the top row, radius at the bottom row, cone slope s, clamped?) of a piece wrapped Wrap wt / bottom
    wb (shares) whose anchor sits on radius r: a share w bends it round a cylinder of radius r / w (0: flat). The two
    radii are kept within WRAP_MAX_SLOPE per mm of its height of each other (a cone cannot open wider), the bottom
    (or the top) taken in when they are not. s > 0: wider below."""
    lo, hi = rows
    L = max(hi - lo, 1e-6)
    inf = float('inf')
    Rt = r / wt if wt > 1e-6 else inf
    Rb = r / (wt if wb is None else wb) if (wt if wb is None else wb) > 1e-6 else inf
    clamped = False
    if Rt == inf and Rb == inf:
        return inf, inf, 0.0, False
    if Rb - Rt > WRAP_MAX_SLOPE * L:
        Rb, clamped = Rt + WRAP_MAX_SLOPE * L, True
    elif Rt - Rb > WRAP_MAX_SLOPE * L:
        Rt, clamped = Rb + WRAP_MAX_SLOPE * L, True
    return Rt, Rb, (Rb - Rt) / L, clamped


FIT_BAND = 0.12          # fit_bottom reads the top edge from the outline points this share of the height below the top


def fit_bottom(B_rel, wt=1.0):
    """Wrap, Bottom that rolls a fan-shaped piece (its top and bottom arcs round one point, a flared skirt's panel)
    up into a cone with its top edge level: the cone's apex then sits on the arcs' center. From the pattern only
    (outline B_rel relative to the anchor, layout mm), never the body: the top edge's points are fitted with a circle
    centered on the anchor's vertical line, y_c above; the bottom is wt * (y_c - top) / (y_c - bottom). A piece with
    a straight top (no arcs) or one narrower below: wt (the same, a cylinder). User 2026-11-30 (Fit to Pattern)."""
    B = np.asarray(B_rel, float)
    lo, hi = rows_of(B)
    L = hi - lo
    if L <= 1e-6:
        return wt
    T = B[B[:, 1] >= hi - FIT_BAND * L]
    if len(T) < 3 or np.ptp(T[:, 0]) < 1e-6:
        return wt

    def spread(yc):
        d = np.hypot(T[:, 0], yc - T[:, 1])
        return float(d.std())
    # the arcs' center: above the top, from just over it to 50 heights up (straighter than that is a cylinder)
    ys = hi + L * np.geomspace(0.05, 50.0, 400)
    k = int(np.argmin([spread(y) for y in ys]))
    if k >= len(ys) - 2:
        return wt                                             # best the farthest: the top is straight
    a, b = ys[max(k - 1, 0)], ys[k + 1]
    for _ in range(60):                                       # golden section between the neighbors of the best
        m1, m2 = a + (b - a) * 0.382, a + (b - a) * 0.618
        if spread(m1) < spread(m2):
            b = m2
        else:
            a = m1
    yc = 0.5 * (a + b)
    return float(min(1.0, max(0.0, wt * (yc - hi) / (yc - lo))))


def wrap_open(g, Q, theta_deg, h, r, wt, wb=None, rows=None, tilt=0.0):
    """Layout points Q (relative to the anchor, mm) of an open piece laid round guide g with Wrap wt / Wrap, Bottom wb
    (user 2026-11-30: a long skirt's front and back went round each other at the hem; less wrap below lays the hem
    flatter). The piece is bent about an axis parallel to the guide's: round a cylinder of radius r / wt (the anchor
    on the guide at (theta, h, radius r)), or, the top and bottom different, round one cone whose top row's center
    is on the guide at theta, the anchor at height h (its rows from
    rows = (lowest, highest) y, default Q's own). Every length is kept (a cylinder and a cone unroll onto the plane),
    so the pattern is never stretched; its rows dip at their ends on a cone (they lie on circles round its apex).
    Tilted: round the top's cylinder only. Returns world points (mm)."""
    Q = np.asarray(Q, float)
    Rm = np.asarray(g['R'], float)
    th0 = np.radians(theta_deg)
    er = np.cos(th0) * Rm[0] + np.sin(th0) * Rm[1]
    et = -np.sin(th0) * Rm[0] + np.cos(th0) * Rm[1]
    ez = Rm[2]
    A = np.asarray(g['o'], float) + r * er + h * ez          # where the anchor lands
    if tilt:
        wb = None
    Rt, Rb, s, _ = wrap_radii_at(r, wt, wb, rows if rows is not None else rows_of(Q))
    x, y = Q[:, 0], Q[:, 1]
    if Rt == float('inf'):
        # flat where placed: on the plane touching the guide at the anchor
        rad, up = tilted(Q, 0.0, tilt) if tilt else (0.0, y)
        return A[None] + x[:, None] * et + (np.broadcast_to(rad, x.shape))[:, None] * er + up[:, None] * ez
    lo, hi = rows if rows is not None else rows_of(Q)
    Ra = Rt + hi * s                                          # the radius at the anchor's row
    # on a cone the top row's center stays on the guide, the anchor at its height further out: with the anchor on
    # the guide the cone's axis went behind the guide's and took the waist's ends into the body (a long skirt at
    # Wrap, Bottom 40 %: 571 vertices in the body, 2026-11-30); at Wrap 100 % the top now lies on the guide's cylinder
    A = A + (Ra - Rt) * er
    if abs(s) < 1e-9 or tilt:
        # a cylinder of radius Ra whose axis is Ra in from the anchor
        R = Rt if tilt else Ra
        ax = A - R * er
        rad, up = tilted(Q, R, tilt)
        rad = np.broadcast_to(rad, x.shape)
        ang = x / R
        return ax[None] + rad[:, None] * (np.cos(ang)[:, None] * er + np.sin(ang)[:, None] * et) + up[:, None] * ez
    # a cone: the pattern is a sector round its apex P0 = (0, Ra / s) on the layout; a point rho from it and phi
    # round it lands rho * |s| from the cone's axis, phi / |s| round it, rho * cos(half-angle) along it
    sg = 1.0 if s > 0 else -1.0
    sa = abs(s)
    ca = np.sqrt(max(0.0, 1.0 - sa * sa))
    dy = Ra / sa - sg * y
    rho = np.hypot(x, dy)
    psi = np.arctan2(x, dy) / sa
    rho0 = Ra / sa
    apex = A - Ra * er + sg * rho0 * ca * ez
    return (apex[None] - (sg * rho * ca)[:, None] * ez
            + (rho * sa)[:, None] * (np.cos(psi)[:, None] * er + np.sin(psi)[:, None] * et))


def wrap(g, P_layout, anchor_layout, theta_deg, h, r=None, tilt=0.0, wrap=None, rows=None):
    """A flat piece laid round guide g at radius r (default the guide's): layout +x -> counter-clockwise about ez,
    +y -> along ez. anchor_layout (layout mm) lands at (theta, h); the piece tilted tilt degrees about it (tilted).
    wrap = (top, bottom) shares other than (1, same) bend it less (wrap_open, rows relative to the anchor)."""
    rr = g['r'] if r is None else r
    P = np.asarray(P_layout, float) - np.asarray(anchor_layout, float)
    if wrap is not None and not (wrap[0] == 1.0 and (wrap[1] is None or wrap[1] == 1.0)):
        return wrap_open(g, P, theta_deg, h, rr, wrap[0], wrap[1], rows, tilt)
    th = np.radians(theta_deg) + P[:, 0] / rr
    Rm = np.asarray(g['R'], float)
    rad, up = tilted(P, rr, tilt)
    rad = np.broadcast_to(rad, th.shape)
    return (np.asarray(g['o'], float)[None] + rad[:, None] * (np.cos(th)[:, None] * Rm[0] + np.sin(th)[:, None] * Rm[1])
            + (h + up)[:, None] * Rm[2])


def _unit(v):
    v = np.asarray(v, float)
    n = np.linalg.norm(v)
    return v / n if n > 0 else v


def flat_frame(point_mm, normal, lift=2.0, up=None):
    """The frame of a piece laid flat at point_mm (mm) on a face with this normal (user 2026-11-10): its face along
    the normal, its +y the world up (Z) laid on the face -- Y when the face is level -- and its +x = ey x n, so that
    ex x ey = n as round a guide (wrap: +x counter-clockwise, +y along the axis, the face out). Lifted lift mm off
    the face. {'o': [x, y, z] mm, 'R': [ex, ey, n]}; on the ground (n = +Z): ex = +X, ey = +Y."""
    n = _unit(normal)
    if up is not None and np.linalg.norm(np.cross(np.asarray(up, float), n)) > 1e-3:
        up = np.asarray(up, float)          # a face of a guide: its own up (core/guide_shape.faces, user 2026-12-11)
    else:
        up = np.array([0.0, 0.0, 1.0])
        if np.linalg.norm(np.cross(up, n)) < 1e-3:
            up = np.array([0.0, 1.0, 0.0])
    ey = _unit(up - up.dot(n) * n)
    ex = np.cross(ey, n)
    o = np.asarray(point_mm, float) + float(lift) * n
    return {'o': [round(float(v), 3) for v in o],
            'R': [[round(float(v), 6) + 0.0 for v in r] for r in (ex, ey, n)]}


def flat_turn(flat):
    """A flat frame's turn (deg, -180..180) about its face's normal from the frame flat_frame makes on that face:
    0 = the pattern's +y up the face (on the ground: +Y), 90 = turned counter-clockwise seen from the face's side."""
    R = np.asarray(flat['R'], float)
    n = _unit(R[2])
    d = np.asarray(flat_frame([0.0, 0.0, 0.0], n, 0.0)['R'][1], float)
    return float(np.degrees(np.arctan2(np.cross(d, R[1]).dot(n), d.dot(R[1]))))


def turn_flat(flat, deg):
    """The flat frame turned to `deg` (flat_turn) about its normal at o: where it lies and its face kept."""
    R = np.asarray(flat['R'], float)
    n = _unit(R[2])
    d = np.asarray(flat_frame([0.0, 0.0, 0.0], n, 0.0)['R'][1], float)
    a = np.radians(float(deg))
    ey = np.cos(a) * d + np.sin(a) * np.cross(n, d)
    ex = np.cross(ey, n)
    return {'o': [round(float(v), 3) for v in flat['o']],
            'R': [[round(float(v), 6) + 0.0 for v in r] for r in (ex, ey, n)]}


def lay_flat(flat, P_layout, anchor_layout):
    """A piece laid flat in its frame (flat_frame): the anchor (layout mm) at o, the layout's +x along ex and +y
    along ey. World mm. Rigid: every edge keeps its length."""
    Q = np.asarray(P_layout, float) - np.asarray(anchor_layout, float)
    R = np.asarray(flat['R'], float)
    return np.asarray(flat['o'], float)[None] + Q[:, :1] * R[0] + Q[:, 1:2] * R[1]


def frame_at(V, T, X, anchor):
    """The flat frame under a piece's anchor in its present shape (Back to Flat, user 2026-11-10): from the layout
    points V (n x 2 mm), triangles T and the shape X (n x 3 mm), the triangle holding the anchor (else the one whose
    center is nearest it) maps the layout to the world, F = [x1 - x0, x2 - x0] [p1 - p0, p2 - p0]^-1 (3 x 2); the
    frame is that triangle's plane at the anchor: o = x0 + F (anchor - p0), ex along F's first column, n = its two
    columns' cross, ey = n x ex. No lift. {'o', 'R'}."""
    V, X, T = np.asarray(V, float), np.asarray(X, float), np.asarray(T, np.int64)
    a = np.asarray(anchor, float)
    P0, P1, P2 = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    e1, e2, q = P1 - P0, P2 - P0, a[None] - P0
    det = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    ok = np.abs(det) > 1e-12
    u = np.where(ok, (q[:, 0] * e2[:, 1] - q[:, 1] * e2[:, 0]) / np.where(ok, det, 1.0), -1.0)
    v = np.where(ok, (e1[:, 0] * q[:, 1] - e1[:, 1] * q[:, 0]) / np.where(ok, det, 1.0), -1.0)
    inside = ok & (u >= -1e-9) & (v >= -1e-9) & (u + v <= 1 + 1e-9)
    if inside.any():
        k = int(np.nonzero(inside)[0][0])
    else:
        c = (P0 + P1 + P2) / 3.0
        k = int(np.argmin(np.where(ok, np.linalg.norm(c - a[None], axis=1), np.inf)))
    i0, i1, i2 = T[k]
    A = np.stack([V[i1] - V[i0], V[i2] - V[i0]], axis=1)          # 2 x 2
    B = np.stack([X[i1] - X[i0], X[i2] - X[i0]], axis=1)          # 3 x 2
    F = B @ np.linalg.inv(A)
    o = X[i0] + F @ (a - V[i0])
    ex = _unit(F[:, 0])
    n = _unit(np.cross(F[:, 0], F[:, 1]))
    ey = np.cross(n, ex)
    return {'o': [round(float(v_), 3) for v_ in o],
            'R': [[round(float(v_), 6) + 0.0 for v_ in r] for r in (ex, ey, n)]}


MAX_TURN = 0.95     # a piece never goes more than this far round (it would overlap itself; dress.py's too)
WRAP_GAP = 10.0     # mm left between the pieces round one arm guide when they are laid side by side
def wrap_radii(guides, pieces, panels=()):
    """The radius each placed piece is wrapped at: the guide's, or larger when the panels round one arm are wider
    than it goes round -- all of them side by side once round, WRAP_GAP apart, whichever order they were placed in
    -- and never more than MAX_TURN round for one piece (user 2026-10-15: a sleeve wider than the arm guide was
    drawn round it and over itself, and the pattern could no longer be read from the 3D). One cylinder per guide,
    so the pieces are still only bent, never stretched (2026-10-08). pieces {name: (guide, width, height)} mm ->
    {name: r}. Only the panels round an arm: bands (a cuff) and narrow pieces (a placket) lie on them; the torso
    and neck have their own ring and band rules (dress.py); on the legs pockets and facings lie on the panels and
    counted as side by side they made the two legs start apart (a trouser leg 108.7 / 116.5 mm, 2026-10-15).
    panels: the pieces that go side by side -- those given a sleeve role (core/roles.ARM_PANEL_ROLES); which pieces
    they are is no longer told from their width and height (user 2026-11-02, DECISIONS
    cloth-sim-no-auto-judgment-default-rules-2026-11-02)."""
    total = {}
    for n, (gname, w, hgt) in pieces.items():
        if gname in guides and GK.kind(gname, guides[gname]) in ('arm', 'custom') and n in panels:
            total[gname] = total.get(gname, 0.0) + w + WRAP_GAP
    out = {}
    for n, (gname, w, hgt) in pieces.items():
        if gname not in guides:
            continue
        r = float(guides[gname]['r'])
        if gname in total and n in panels:
            r = max(r, total[gname] / (2 * np.pi))
        out[n] = max(r, w / (2 * np.pi * MAX_TURN))
    return out


def ray_hit(gd, o, d, far=False):
    """Nearest hit of a ray (mm) with the guides' cylinder walls: (name, theta_deg, h, t) or None. far: where the ray
    leaves each cylinder, the inside of its far wall (3D Placement's Inside, user 2026-12-11)."""
    from . import guide_shape as GS
    best = None
    d = np.asarray(d, float) / np.linalg.norm(d)
    for name, g in gd.items():
        if g.get('shape') == 'box':
            continue                    # a box is not wrapped round: its faces are floors (core/guide_shape)
        Rm = np.asarray(g['R'], float)
        lo = Rm @ (np.asarray(o, float) - np.asarray(g['o'], float))
        ld = Rm @ d
        a = ld[0] ** 2 + ld[1] ** 2
        if a < 1e-12:
            continue
        b = 2 * (lo[0] * ld[0] + lo[1] * ld[1])
        c = lo[0] ** 2 + lo[1] ** 2 - g['r'] ** 2
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        ts = sorted(((-b - np.sqrt(disc)) / (2 * a), (-b + np.sqrt(disc)) / (2 * a)), reverse=far)
        if GS.has_floor(name, g):
            # closed (a guide at the 3D cursor): the wall only where the ray meets it first (far: leaves by it) --
            # a ray in through the top or the bottom lays on that end (guide_shape.ray_face), not on the far wall
            ts = ts[:1]
        for t in ts:
            if t <= 0:
                continue
            p = lo + t * ld
            if g['h0'] <= p[2] <= g['h1']:
                if best is None or t < best[3]:
                    best = (name, float(np.degrees(np.arctan2(p[1], p[0]))), float(p[2]), float(t))
                break
    return best


def ray_nearest(g, o, d):
    """Where a ray (mm) passes nearest guide g's axis, as a point on its wall: (theta_deg, h, t) with h held within
    the guide's length, or None (the ray along the axis). A ray that misses the wall (beside the cylinder, past its
    ends) still names a spot on it, and where the ray grazes the wall it is the same spot ray_hit gives, so a drag
    that leaves the cylinder slides on without a jump (user 2026-11-17: a placed piece slides wherever it is held)."""
    d = np.asarray(d, float) / np.linalg.norm(d)
    Rm = np.asarray(g['R'], float)
    lo = Rm @ (np.asarray(o, float) - np.asarray(g['o'], float))
    ld = Rm @ d
    a = ld[0] ** 2 + ld[1] ** 2
    if a < 1e-12:
        return None
    t = max(-(lo[0] * ld[0] + lo[1] * ld[1]) / a, 0.0)
    p = lo + t * ld
    if p[0] * p[0] + p[1] * p[1] < 1e-12:
        return None
    return (float(np.degrees(np.arctan2(p[1], p[0]))), float(min(max(p[2], g['h0']), g['h1'])), float(t))
