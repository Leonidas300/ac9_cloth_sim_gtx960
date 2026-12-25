# SPDX-License-Identifier: GPL-3.0-or-later
"""A piece held by the mouse in 3D: it follows as a rigid object and nothing is made again until it is let go.

Two drags: 3D Placement's (placement.AC9_OT_SimPlace, which moves the placed objects by Follow and makes their real
shape once, at the release) and Blender's own move / rotate (the gizmo's arrows, G, R), which moves the object itself.
While either is on (held), what is drawn on the 3D cloth from its vertices (seams, rims, tints, hatching) is left out
and placed_view.shown keeps its last answer: they were read and made again at every step of the mouse, in every 3D
view, and the drag waited for them. The first redraw after the release makes them."""
import bpy
import numpy as np

_follow = [None]        # the Follow of the 3D Placement drag that is on


def held(context=None):
    """Is a placed piece (or the dressed garment's Whole Pieces handle) being moved with the mouse?"""
    if _follow[0] is not None:
        return True
    context = context or bpy.context
    wm = getattr(context, 'window_manager', None)
    for win in wm.windows if wm else ():
        if any(_transform(op) for op in getattr(win, 'modal_operators', ())):
            return any(_ours(ob) for ob in win.view_layer.objects.selected)
    return False


def _transform(op):
    name = getattr(op, 'bl_idname', '')
    return name.startswith(('TRANSFORM_OT_', 'transform.'))


def _ours(ob):
    from . import placed_view as PLV, piece_move as PM
    return PLV.PROP in ob or PM.NAMES_PROP in ob


def rigid(guides, before, now):
    """The 4x4 move (mm) taking a piece placed as `before` to `now`: round and along the same guide, or from one flat
    frame to the other. None when they are not on the same kind of place (nothing rigid between them)."""
    from .core import spec as S
    T = np.eye(4)
    if S.is_flat(before) and S.is_flat(now):
        A, B = np.asarray(before['flat']['R'], float), np.asarray(now['flat']['R'], float)
        T[:3, :3] = B.T @ A
        T[:3, 3] = np.asarray(now['flat']['o'], float) - T[:3, :3] @ np.asarray(before['flat']['o'], float)
        return T
    g = (guides or {}).get(before.get('guide'))
    if g is None or S.is_flat(before) or now.get('guide') != before.get('guide'):
        return None
    R = np.asarray(g['R'], float)
    a = np.radians(float(now['theta']) - float(before['theta']))
    turn = np.array([[np.cos(a), -np.sin(a), 0.], [np.sin(a), np.cos(a), 0.], [0., 0., 1.]])
    o = np.asarray(g['o'], float)
    T[:3, :3] = R.T @ turn @ R                      # R's rows are the guide's axes (body_axes.point)
    T[:3, 3] = o - T[:3, :3] @ o + (float(now['h']) - float(before['h'])) * R[2]
    return T


def reflection(spec, name):
    """The 4x4 (mm) mirror between the two halves of name's pair."""
    from .core import spec as S
    plane = S.pair_plane(spec, name)
    M, k = np.eye(4), S.axis_of(plane)
    M[k, k], M[k, 3] = -1., 2. * S.mirror_center(spec, plane, name)
    return M


class Follow:
    """The placed objects of the pieces of a 3D Placement drag, moved with it. end() puts them back exactly where
    they were (the channels as stored, not the matrix taken apart again): the release then makes the real shape from
    the state it started in, and Esc leaves nothing changed."""

    def __init__(self, spec, names):
        from . import placed_view as PLV
        from .core import spec as S
        self.guides, self.before = spec.get('guides') or {}, {}
        self.objects = []                           # (object, the dragged piece it follows, mirror (4x4) or None, ...)
        obs = PLV.objects(spec)
        twin = {}
        for a, b in S.placement_pairs(spec):
            twin[a], twin[b] = b, a
        placement = spec.get('placement', {})
        seen = set()
        for n in names:
            self.before[n] = placement[n]
            for m in (n, twin.get(n)):
                ob = obs.get(m) if m else None
                if ob is None or ob.session_uid in seen:
                    continue
                seen.add(ob.session_uid)
                own, mirror = ob.get(PLV.PROP), None
                if own != n:
                    mirror = reflection(spec, own)
                self.objects.append((ob, n, mirror, np.array(ob.matrix_world, float), _channels(ob)))

    def begin(self):
        _follow[0] = self

    def move(self, placements):
        """The objects at the drag's placements now. No shape is made."""
        from mathutils import Matrix
        for ob, n, mirror, M, _ch in self.objects:
            if n not in placements:
                continue
            T = rigid(self.guides, self.before[n], placements[n])
            if T is None:
                continue
            if mirror is not None:
                T = mirror @ T @ mirror
            T[:3, 3] *= .001
            ob.matrix_world = Matrix((T @ M).tolist())

    def end(self, context):
        if _follow[0] is self:
            _follow[0] = None
        for ob, _n, _m, _M, ch in self.objects:
            for k, v in ch.items():
                setattr(ob, k, v)
        self.objects = []
        context.view_layer.update()


def let_go(op, context):
    """The pieces the operator holds back where they were: what is made or cancelled starts from there."""
    follow = getattr(op, '_follow', None)
    if follow is not None:
        op._follow = None
        follow.end(context)


def _channels(ob):
    return {k: tuple(getattr(ob, k)) for k in ('location', 'rotation_euler', 'rotation_quaternion',
                                               'rotation_axis_angle', 'scale')}


def drop():
    """No drag outlives a file load or the add-on."""
    _follow[0] = None
