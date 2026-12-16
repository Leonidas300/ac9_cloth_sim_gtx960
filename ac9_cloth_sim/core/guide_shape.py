"""A guide's shape: a cylinder (pieces wrap round its wall) or a box (user 2026-12-11).

A box is not wrapped round: each of its faces is a small floor a piece is laid flat on. A box is closed: four walls, a
top and a bottom. Its frame is the guide's: half width r along ex, half depth ry (default r) along ey, from h0 (the
bottom) to h1 (the top) along ez. A guide added at the 3D cursor has a top and a bottom too (a bag's base); the body's
guides have none.

One rule for every face (user 2026-12-11, in place of the bottom always facing up and a lid to turn on): 3D
Placement outside lays a piece on the face the ray meets from outside, its face out; Inside passes through the faces
in front and lays it on the far face from inside, its face in. A piece's up follows the box when it is turned: on a
wall the box's up (ez), on the top and the bottom the box's back (-ey; an upright guide at the cursor has ey to the
front, -Y, so its back is +Y, as on the ground).

Pure numpy (world mm), no Blender."""
import numpy as np

from . import guide_kind as GK

BOX = 'box'
CYLINDER = 'cylinder'


def shape(g):
    return BOX if (g or {}).get('shape') == BOX else CYLINDER


def is_box(g):
    return shape(g) == BOX


def has_floor(name, g):
    """A face at h0 to lay a piece on: a box, a guide added at the 3D cursor."""
    return is_box(g) or GK.source(name, g) == 'cursor'


def half(g):
    """(half width along ex, half depth along ey) of a box; (r, r) of a cylinder."""
    r = float(g['r'])
    return r, float(g.get('ry', r)) if is_box(g) else r


def faces(name, g):
    """The flat faces of guide g: [(kind, center, outward normal, u axis, half u, v axis, half v, round, up)] in world
    mm. kind: 'wall', 'bottom', 'top'. round: a disk of radius half u (a cylinder's end), else a rectangle. up: the
    piece's +y on that face (the box's ez on a wall, -ey on the top and the bottom)."""
    R = np.asarray(g['R'], float)
    o = np.asarray(g['o'], float)
    ex, ey, ez = R
    h0, h1 = float(g['h0']), float(g['h1'])
    hm, hh = 0.5 * (h0 + h1), 0.5 * (h1 - h0)
    out = []
    if is_box(g):
        a, b = half(g)
        for n, d, u, hu in ((ex, a, ey, b), (-ex, a, ey, b), (ey, b, ex, a), (-ey, b, ex, a)):
            out.append(('wall', o + d * n + hm * ez, n, u, hu, ez, hh, False, ez))
        out.append(('bottom', o + h0 * ez, -ez, ex, a, ey, b, False, -ey))
        out.append(('top', o + h1 * ez, ez, ex, a, ey, b, False, -ey))
    elif has_floor(name, g):
        r = float(g['r'])
        out.append(('bottom', o + h0 * ez, -ez, ex, r, ey, r, True, -ey))
        out.append(('top', o + h1 * ez, ez, ex, r, ey, r, True, -ey))
    return out


def ray_face(gd, o, d, inside=False):
    """The face of the guides gd a ray (mm) lays a piece on: (name, point, normal the piece's face turns to, t, up,
    face -- faces()' item) or None. Outside: the nearest face the ray meets from outside, its normal out. Inside: the nearest face it meets
    from inside (through the faces in front), its normal in. up: the piece's +y on that face."""
    o = np.asarray(o, float)
    d = np.asarray(d, float) / np.linalg.norm(d)
    best = None
    for name, g in gd.items():
        for face in faces(name, g):
            _kind, c, n, u, hu, v, hv, rnd, up = face
            dn = float(d @ n)
            if abs(dn) < 1e-9 or (dn > 0) != bool(inside):
                continue                    # outside: faces looking at the ray; inside: those looking away
            t = float((c - o) @ n) / dn
            if t <= 0 or (best is not None and t >= best[3]):
                continue
            p = o + t * d
            q = p - c
            x, y = float(q @ u), float(q @ v)
            if (x * x + y * y > hu * hu) if rnd else (abs(x) > hu or abs(y) > hv):
                continue
            best = (name, p, (-n if inside else n), t, up, face)
    return best


def guide_hit(gd, o, d, inside=False):
    """What a ray (mm) meets first of the guides gd: ('WALL', body_axes.ray_hit's tuple) -- wrapped round a cylinder
    -- or ('FACE', ray_face's tuple) -- laid flat on a face -- or None. The nearer of the two (a box in front of the
    torso is the box, Fable 2026-12-11 A-2); inside: the wall the ray leaves by, the face met from inside."""
    from . import body_axes as BA
    w = BA.ray_hit(gd, o, d, far=inside)
    f = ray_face(gd, o, d, inside)
    if w is None and f is None:
        return None
    if f is None or (w is not None and w[3] <= f[3]):
        return ('WALL', w)
    return ('FACE', f)


def visible_range(g, eye, persp):
    """The angles of a cylinder's wall seen from outside, from eye (world mm; an orthographic view: its backward
    axis): (phi, w) in degrees -- the wall from phi - w to phi + w faces the eye -- or 'ALL' (seen along the axis in an
    orthographic view: no wall faces either way, the rings are the outline) or 'IN' (the eye inside the cylinder: no
    wall faces it from outside). A wall point's facing depends only on its angle, not its height (Fable 2026-12-11
    B-3): radial(theta) . (eye - axis point) - r has no height in it. The angle is body_axes.point's (cos ex + sin ey)."""
    R = np.asarray(g['R'], float)
    ex, ey = R[0], R[1]
    v = np.asarray(eye, float) - (np.asarray(g['o'], float) if persp else 0.0)
    x, y = float(np.dot(v, ex)), float(np.dot(v, ey))
    rho = float(np.hypot(x, y))
    phi = float(np.degrees(np.arctan2(y, x)))
    if not persp:
        return 'ALL' if rho < 1e-6 * max(1.0, float(np.linalg.norm(v))) else (phi, 90.0)
    r = float(g['r'])
    if rho <= r:
        return 'IN'
    return (phi, float(np.degrees(np.arccos(r / rho))))


def angle_spans(rng, inside=False):
    """The wall's angles drawn (degrees, [(a, b)] with a < b): outside the range seen (visible_range), Inside the rest
    (the far side seen from within)."""
    if rng == 'ALL':
        return [(0.0, 360.0)]
    if rng == 'IN':
        return [(0.0, 360.0)] if inside else []
    phi, w = rng
    return [(phi + w, phi + 360.0 - w)] if inside else [(phi - w, phi + w)]


def in_spans(theta, spans):
    return any((theta - a) % 360.0 <= (b - a) for a, b in spans)


def wall_tris(g, spans, step=7.5):
    """A cylinder's wall over the angles spans (angle_spans), h0 to h1, as triangles (world mm)."""
    from . import body_axes as BA
    out = []
    for a, b in spans:
        k = max(1, int(np.ceil((b - a) / step)))
        th = np.linspace(a, b, k + 1)
        lo = [BA.point(g, t, g['h0']) for t in th]
        hi = [BA.point(g, t, g['h1']) for t in th]
        for i in range(k):
            out += [lo[i], lo[i + 1], hi[i + 1], lo[i], hi[i + 1], hi[i]]
    return out


def face_tris(face, sides=32):
    """A face of faces() as triangles (world mm, three points each): the rectangle, or the disk in sides."""
    _kind, c, _n, u, hu, v, hv, rnd, _up = face
    if rnd:
        a = np.linspace(0.0, 2.0 * np.pi, sides + 1)
        ring = [c + hu * (np.cos(t) * u + np.sin(t) * v) for t in a]
        return [p for i in range(sides) for p in (c, ring[i], ring[i + 1])]
    q = [c + sx * hu * u + sy * hv * v for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    return [q[0], q[1], q[2], q[0], q[2], q[3]]


def outline(g):
    """World mm line segments of a box's edges (pairs of points), or of a cylinder's bottom's cross."""
    R = np.asarray(g['R'], float)
    o = np.asarray(g['o'], float)
    ex, ey, ez = R
    if not is_box(g):
        r = float(g['r'])
        c = o + float(g['h0']) * ez
        return [c - r * ex, c + r * ex, c - r * ey, c + r * ey]
    a, b = half(g)
    corners = lambda h: [o + h * ez + sx * a * ex + sy * b * ey for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
    lo, hi = corners(float(g['h0'])), corners(float(g['h1']))
    segs = []
    for ring in (hi,):
        for i in range(4):
            segs += [ring[i], ring[(i + 1) % 4]]
    for i in range(4):
        segs += [lo[i], hi[i]]
    return segs


def floor_lines(name, g):
    """World mm segments of the floor (its edge and a cross), drawn in their own color: which way is up."""
    if not has_floor(name, g):
        return []
    R = np.asarray(g['R'], float)
    o = np.asarray(g['o'], float)
    ex, ey, ez = R
    c = o + float(g['h0']) * ez
    if is_box(g):
        a, b = half(g)
        P = [c + sx * a * ex + sy * b * ey for sx, sy in ((1, 1), (-1, 1), (-1, -1), (1, -1))]
        segs = []
        for i in range(4):
            segs += [P[i], P[(i + 1) % 4]]
        return segs + [P[0], P[2], P[1], P[3]]
    r = float(g['r']) * np.sqrt(0.5)
    return outline(g) + [c - r * (ex + ey), c + r * (ex + ey), c - r * (ex - ey), c + r * (ex - ey)]
