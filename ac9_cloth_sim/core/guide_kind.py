# SPDX-License-Identifier: GPL-3.0-or-later
"""What a placement guide is (no bpy, numpy only): its kind, its side and its left / right partner.

The six guides found on the body (core/body_axes.guides) are known by their reserved keys and carry no attributes,
so a spec holding only them is saved exactly as before. A guide a person adds (guide_add.py: at the 3D cursor, or along
bones they chose) carries its attributes in its own dict:

    'kind':   'custom'                       (the six: 'torso', 'neck', 'arm', 'leg' from their key)
    'side':   'L' | 'R' | ''                 (the avatar's own left / right; '' on the center)
    'mirror': key of its partner guide       (absent: none)
    'source': 'cursor' | 'bones'             (the six: 'detect')
    'bones':  {'armature': name, 'names': [bone, ...]}   (source 'bones': measured again from them on Detect)

Nothing else tells a guide's kind or side from its name: a person may call a guide "arm2" or "Wing_L", and a check
like name.startswith('arm') would take it for an arm (tests/test_guide_kind.py counts such checks outside this file).
"""

AUTO = ('torso', 'neck', 'arm_L', 'arm_R', 'leg_L', 'leg_R')
_AUTO_KIND = {'torso': 'torso', 'neck': 'neck', 'arm_L': 'arm', 'arm_R': 'arm', 'leg_L': 'leg', 'leg_R': 'leg'}
_AUTO_SIDE = {'arm_L': 'L', 'arm_R': 'R', 'leg_L': 'L', 'leg_R': 'R'}
_AUTO_MIRROR = {'arm_L': 'arm_R', 'arm_R': 'arm_L', 'leg_L': 'leg_R', 'leg_R': 'leg_L'}
# not a guide's key: the six, 'flat' (a placement's guide for a piece laid flat, core/spec.is_flat) and 'PLACED' (the
# seam path's choice "where the piece is placed", operators.py)
RESERVED = frozenset(AUTO) | {'flat', 'PLACED', ''}
SHAPE_KEYS = ('o', 'R', 'r', 'h0', 'h1', 'points', 'full', 'shape', 'ry', 'lid')   # what a guide's shape is; the rest says what it is
ATTR_KEYS = ('kind', 'side', 'mirror', 'source', 'bones', 'anchors')


def is_auto(name):
    return name in _AUTO_KIND


def kind(name, g=None):
    """'torso' | 'neck' | 'arm' | 'leg' | 'custom'."""
    if name in _AUTO_KIND:
        return _AUTO_KIND[name]
    return (g or {}).get('kind') or 'custom'


def side(name, g=None):
    """'L' | 'R' | '' (the avatar's own left / right)."""
    if name in _AUTO_SIDE:
        return _AUTO_SIDE[name]
    s = (g or {}).get('side') or ''
    return s if s in ('L', 'R') else ''


def source(name, g=None):
    if name in _AUTO_KIND:
        return 'detect'
    return (g or {}).get('source') or 'cursor'


def partner(guides, name):
    """The key of name's left / right partner among guides, or None (none, or it is gone)."""
    if name in _AUTO_MIRROR:
        p = _AUTO_MIRROR[name]
    else:
        p = ((guides or {}).get(name) or {}).get('mirror')
    return p if p and p in (guides or {}) and p != name else None


def partner_name(name, guides=None):
    """partner() for a guide key alone, as before guides had attributes: the six's partners; a person's guide's from
    guides when given. A name with no partner maps to itself (what a mirror keeps)."""
    if name in _AUTO_MIRROR:
        return _AUTO_MIRROR[name]
    return partner(guides, name) or name


def attached(name, g=None):
    """True when the guide belongs to the body (shown, placed round and simulated only with a body, user 2026-11-30):
    the six and those made along its bones. A guide added at the 3D cursor stands on its own (a bag with no body)."""
    return source(name, g) != 'cursor'


def custom(guides):
    """{key: guide} of the guides a person added."""
    return {k: g for k, g in (guides or {}).items() if not is_auto(k)}


def auto(guides):
    return {k: g for k, g in (guides or {}).items() if is_auto(k)}


def vertical(name, g=None):
    """The torso and the neck: upright axes, their center lines front and back."""
    return kind(name, g) in ('torso', 'neck')


def shape_of(g):
    return {k: g[k] for k in SHAPE_KEYS if k in g}


def attrs_of(g):
    return {k: g[k] for k in ATTR_KEYS if k in (g or {})}


def valid_name(name, guides=()):
    """'' when name may be a new guide's key, else why not."""
    name = (name or '').strip()
    if not name:
        return "empty"
    if name in RESERVED:
        return "reserved"
    if name in (guides or ()):
        return "taken"
    return ''


def unique_name(name, guides=()):
    """name, or name.001, name.002 ... not yet a key in guides nor reserved."""
    name = (name or '').strip() or 'Guide'
    if name not in RESERVED and name not in (guides or ()):
        return name
    k = 1
    while f"{name}.{k:03d}" in (guides or ()):
        k += 1
    return f"{name}.{k:03d}"


def on_arm(spec, name):
    """True when pieces round guide `name` are sleeves to the stages (core/recipe.groups): an arm guide, or a person's
    guide whose axis' middle lies in an arm -- within 1.35 x an arm guide's radius of its axis, beyond 1.4 x the
    torso's half width at the armpit on that side, and below the armpit. A guide made along the arm's bones is
    grouped as the arm guide is, one for a tail or a bag as the torso is. Only the grouping: the arms are always in
    the collision body (user 2026-12-15)."""
    gs = spec.get('guides') or {}
    k = kind(name, gs.get(name))
    if k == 'arm':
        return True
    if k != 'custom' or name not in gs:
        return False
    import numpy as np
    g = gs[name]
    ez = np.asarray(g['R'], float)[2]
    mid = np.asarray(g['o'], float) + 0.5 * (float(g['h0']) + float(g['h1'])) * ez
    body = spec.get('body', {})
    half = float(body.get('torso_half_width_armpit', 120.0))
    zmax = float(body.get('z_armpit', 1e9))
    for k_ in ('arm_L', 'arm_R'):
        a = gs.get(k_)
        if a is None:
            continue
        o = np.asarray(a['o'], float)
        d = np.asarray(a['R'], float)[2]
        d = d / np.linalg.norm(d)
        v = mid - o
        r = float(np.linalg.norm(v - (v @ d) * d))
        if r < 1.35 * float(a['r']) and abs(mid[0]) > 1.4 * half and np.sign(mid[0]) == np.sign(o[0]) and mid[2] < zmax:
            return True
    return False


SPLIT_TILT_DEG = 30.0     # split_plane: each axis within this of vertical (an auto leg guide is vertical, 0 deg)
SPLIT_MIRROR_TOL = 0.15   # split_plane: the partner's mirror image within this share of the radius (place and radius)


def split_plane(guides, name, cx=0.0):
    """(cx, side) when the pieces round guide `name` keep to their side of the center plane x = cx, else None
    (user 2026-12-16, DECISIONS cloth-sim-mirror-guide-split-2026-12-16): the guide has a left / right partner (the
    auto legs and arms, or a person's guide with its Mirror set -- never one that only looks alike), both axes stand
    within SPLIT_TILT_DEG of vertical, and the partner is the guide's mirror image about the plane within
    SPLIT_MIRROR_TOL of the radius. side: +1 the guide is on +x of the plane, -1 on -x. Whether the two overlap is
    not asked here: the caller cuts only the vertices laid across the plane, so where nothing crosses nothing moves
    (the radius a piece is wrapped at is not the guide's r: 92-109 mm on a 77.5 mm leg guide, 2026-12-16)."""
    import numpy as np
    gs = guides or {}
    g, p = gs.get(name), gs.get(partner(gs, name) or '')
    if not g or not p or 'r' not in g or 'r' not in p:
        return None

    def axis(x):
        ez = np.asarray(x.get('R', np.eye(3)), float)[2]
        ez = ez / max(np.linalg.norm(ez), 1e-12)
        mid = np.asarray(x['o'], float) + 0.5 * (float(x.get('h0', 0.0)) + float(x.get('h1', 0.0))) * ez
        return mid, ez if ez[2] >= 0 else -ez
    (ma, ea), (mb, eb) = axis(g), axis(p)
    for ez in (ea, eb):
        if np.degrees(np.arccos(min(1.0, ez[2]))) > SPLIT_TILT_DEG:
            return None
    # the same answer from either guide of the pair (Fable 2026-12-16): the tolerance on the smaller radius, the side
    # and the mirror judged on the axis' middle and its direction (a tilted guide's o may sit across from its middle)
    ra, rb = float(g['r']), float(p['r'])
    tol = SPLIT_MIRROR_TOL * min(ra, rb)
    side = float(np.sign(ma[0] - cx))
    if side == 0 or np.sign(mb[0] - cx) != -side:
        return None
    flip = np.array([-1.0, 1.0, 1.0])
    mirror_mid = np.array([2.0 * cx - mb[0], mb[1], mb[2]])
    if (np.linalg.norm(ma - mirror_mid) > tol or abs(ra - rb) > tol
            or np.linalg.norm(ea - eb * flip) > np.sin(np.radians(SPLIT_TILT_DEG))):
        return None
    return float(cx), side


SIDE_GAP = 3.0            # own_side: mm a cut piece keeps on its side of the center plane (as 2026-09-28 to 12-15)


def mostly_on_side(X, plane):
    """True when the piece's vertices lie on average on the guide's side of the plane (own_side cuts only such a
    piece; one lying mostly across, a gusset meant to span the center, is left as laid and not said)."""
    import numpy as np
    cx, side = plane
    return len(X) > 0 and side * (float(np.asarray(X, float)[:, 0].mean()) - cx) > 0


def own_side(X, plane, gap=SIDE_GAP):
    """X (n x 3, mm) with the vertices laid across the plane from split_plane (or within gap of it) put back onto it,
    gap in; the rest unmoved. A piece lying mostly on the other side (a gusset meant to span it) is left as laid.
    Returns (X, how many moved)."""
    import numpy as np
    if plane is None or X is None or not len(X):
        return X, 0
    cx, side = plane
    X = np.asarray(X, float)
    if not mostly_on_side(X, plane):
        return X, 0
    m = side * (X[:, 0] - cx) < gap
    if not m.any():
        return X, 0
    X = X.copy()
    X[m, 0] = cx + side * gap
    return X, int(m.sum())
