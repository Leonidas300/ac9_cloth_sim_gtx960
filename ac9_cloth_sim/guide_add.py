# SPDX-License-Identifier: GPL-3.0-or-later
"""Add and remove placement guides (user 2026-12-08): a cylinder at the 3D cursor, between two points clicked on the
body (user 2026-12-10), or along bones a person chose.

The six guides found on the body stay as they are; these are added beside them (core/guide_kind.py says what each one
is). Bones are never picked up by themselves: an avatar made for social VR carries twist bones and several bones
over one joint for other jobs, so only the bones a person selected are used.

- At the 3D cursor: an upright cylinder, moved and scaled with Edit Guides. It stands on its own (not the body's): a
  bag with no body is placed round it, with the body hidden or its field empty.
- From bones: the bones selected on the body's armature, one cylinder per connected run (core/bone_guide.py: the
  axis fitted to the body's sections across them, the radius from those sections). One side is chosen; the other
  is found by the bones' names (Blender's left / right naming), else by place (the mirror image of each bone's head
  and tip in the armature, its parent the mirror of the parent), and measured from its own bones. When no other
  side is found, or the bones are on the center, one guide is made and it is said.
- From two points (the way shown, user 2026-12-10: the bones are hidden in the work screen, and a person can say
  where a limb starts and ends more surely than which of its bones to take): the body's sections at the two points
  give the line through its middle, the guide is measured along it as one along bones is. The other side is the
  mirror image of the points about the body's center plane. Two points near that plane make one guide on it.
- A guide is measured once, when it is made: a pose does not move it (user 2026-12-11: a straight cylinder fits a
  limb held straight only, and making it again is two clicks; keeping hand edits through a new pose would not be
  clear). Rebuild Auto Guides makes the six again and leaves the added ones as they are.
- Remove: any guide, the six too, with its left / right partner (user 2026-12-11), when no piece is placed round
  them. A garment whose six were removed keeps them off (spec['body']['no_auto']) until Rebuild Auto Guides.
"""
import bpy
import numpy as np

from . import messages as MSG
from . import overlay
from . import store
from .i18n import tx
from .core import bone_guide as BG
from .core import body_axes as BA
from .core import guide_kind as GK
from .core import spec as S

DEFAULT_NAME = "Guide"
SIDE_TOL = 0.1             # of a bone's length: how near the mirror image of a bone another must lie to be its partner
CENTER_MM = 30.0           # two points whose middle is this near the center plane (or SIDE_TOL of their distance) make
                           # one guide on the plane: a neck is short, 10 % of it was 10 mm (Fable 2026-12-10 r1 §5)


def armature_of(body):
    """(armature object, '') the body is deformed by -- its Armature modifier's, else its parent when an armature --
    or (None, why)."""
    if body is None:
        return None, MSG.message("Set the Body first")
    mods = [m.object for m in body.modifiers if m.type == 'ARMATURE' and m.object is not None]
    if len(mods) > 1:
        return None, MSG.message("The body has more than one Armature modifier")
    if mods:
        return mods[0], ''
    if body.parent is not None and body.parent.type == 'ARMATURE':
        return body.parent, ''
    return None, MSG.message("The body has no armature")


def selected_bones(context, arm):
    """Names of the bones selected on arm (Pose Mode or Edit Mode), in the armature's order."""
    if arm is None:
        return []
    if context.mode == 'EDIT_ARMATURE' and context.edit_object == arm:
        return [b.name for b in arm.data.edit_bones if b.select]
    return [pb.name for pb in arm.pose.bones if getattr(pb, 'select', False)]


def runs(arm, names):
    """The selected bones as connected runs, root first: a bone joins its parent's run when the parent is selected and
    has no other selected child."""
    sel = set(names)
    bones = arm.data.bones
    kids = {n: [c.name for c in bones[n].children if c.name in sel] for n in sel}
    out = []
    for n in names:
        p = bones[n].parent
        if p is not None and p.name in sel and len(kids[p.name]) == 1:
            continue                                   # in its parent's run
        run = [n]
        while len(kids[run[-1]]) == 1:
            run.append(kids[run[-1]][0])
        out.append(run)
    return out


def run_points(arm, run):
    """World mm: the first bone's root, each joint, the last tip. The tip is the head of the last bone's unselected
    child that has children of its own (the hand after a forearm): a bone read from some files points its tail
    nowhere in particular. A leaf (a support or twist bone) is not taken; with none, the bone's own tail."""
    Mw = np.array(arm.matrix_world)
    P = [Mw[:3, :3] @ np.array(arm.pose.bones[n].head) + Mw[:3, 3] for n in run]
    last = arm.pose.bones[run[-1]]
    nxt = [c for c in last.children if c.name not in run and c.children]
    tip = nxt[0].head if nxt else last.tail
    P.append(Mw[:3, :3] @ np.array(tip) + Mw[:3, 3])
    return np.array(P) * 1000.0


def _mirror_local(v):
    return np.array([-v[0], v[1], v[2]])


def mirror_bone(arm, name):
    """(the bone on the other side, '') or (None, why): by name, else by place."""
    bones = arm.data.bones
    f = bpy.utils.flip_name(name)
    if f != name and f in bones:
        return f, ''
    b = bones[name]
    h, t = np.array(b.head_local), np.array(b.tail_local)
    tol = SIDE_TOL * max(float(b.length), 1e-6)
    if abs(h[0]) < tol and abs(t[0]) < tol:
        return None, 'center'
    mh, mt = _mirror_local(h), _mirror_local(t)
    cand = [c for c in bones if c.name != name and np.linalg.norm(np.array(c.head_local) - mh) < tol
            and np.linalg.norm(np.array(c.tail_local) - mt) < tol]
    if len(cand) > 1 and b.parent is not None:
        mp = mirror_bone(arm, b.parent.name)[0]
        cand = [c for c in cand if c.parent is not None and c.parent.name == mp]
    if len(cand) == 1:
        return cand[0].name, ''
    return None, 'none' if not cand else 'many'


def mirror_run(arm, run):
    """The run on the other side, or (None, why)."""
    out = []
    for n in run:
        m, why = mirror_bone(arm, n)
        if m is None:
            return None, why
        out.append(m)
    return out, ''


def _side(spec, pts):
    """'L' / 'R' / '' of a run: the avatar's left is +x of the body's center plane."""
    from . import placed_view as PLV
    cx = PLV.center_x(spec)
    mid = 0.5 * (pts[0] + pts[-1])
    return '' if abs(mid[0] - cx) < SIDE_TOL * float(np.linalg.norm(pts[-1] - pts[0])) else (
        'L' if mid[0] > cx else 'R')


def _side_points(spec, a, b):
    """_side of two clicked points, the center taken more widely (CENTER_MM)."""
    from . import placed_view as PLV
    if abs(0.5 * (a[0] + b[0]) - PLV.center_x(spec)) < CENTER_MM:
        return ''
    return _side(spec, np.array([a, b]))


def on_center(g, cx):
    """Guide g put on the plane x = cx: its axis in the plane (no x), its origin on it."""
    R = np.asarray(g['R'], float)
    ez = np.array([0.0, R[2][1], R[2][2]])
    if np.linalg.norm(ez) < 1e-6:
        return g
    ez /= np.linalg.norm(ez)
    ex = R[0] - (R[0] @ ez) * ez
    ex = ex / np.linalg.norm(ex) if np.linalg.norm(ex) > 1e-6 else np.array([1.0, 0.0, 0.0])
    ey = np.cross(ez, ex)
    o = np.asarray(g['o'], float).copy()
    o[0] = cx
    return dict(g, o=[float(v) for v in o], R=[[float(v) for v in r] for r in (ex, ey, ez)])


def _body(context, body):
    from . import placement as PL
    co, tri = PL.body_arrays(context, body)
    return BA.Body(co, tri)


def measure(context, body, arm, run, frame_like=None, B=None):
    """(guide, info) along run, attributes not yet set. Raises ValueError (no section round the bones)."""
    g, info = BG.guide(B if B is not None else _body(context, body), run_points(arm, run), frame_like=frame_like)
    return g, info


def _bones_attr(arm, run):
    return {'armature': arm.name, 'names': list(run)}


def add_from_bones(context, spec, base):
    """New guides in spec (changed in place) along the selected bones. Returns (keys added, notes)."""
    body = context.scene.ac9_cloth_sim.body
    arm, why = armature_of(body)
    if arm is None:
        raise MSG.MessageError(why)
    names = selected_bones(context, arm)
    if not names:
        raise MSG.MessageError("Select the bones of one side in Pose Mode first")
    B = _body(context, body)
    gs = spec.setdefault('guides', {})
    added, notes = [], []
    taken = set()
    for run in runs(arm, names):
        if run[0] in taken:
            continue
        pts = run_points(arm, run)
        side = _side(spec, pts)
        try:
            g, info = measure(context, body, arm, run, B=B)
        except ValueError:
            notes.append(MSG.message("{0}: no part of the Body goes round these bones (a separate mesh?)", run[0]))
            continue
        if info['bend_deg'] > BG.BEND_WARN:
            notes.append(MSG.message("{0}: bent {1} degrees; one straight guide lies off it. Choose one bone at a time for short "
                            "pieces, or straighten the pose before placing a long one", run[0], round(info['bend_deg'])))
        if info['sections'] * 2 < info['of']:
            notes.append(MSG.message("{0}: the Body goes round only part of these bones", run[0]))
        other, lost = mirror_run(arm, run) if side else (None, 'center')
        key = GK.unique_name(base if other is None else f"{base}_{side}", gs)
        gs[key] = dict(g, kind='custom', side=side, source='bones', bones=_bones_attr(arm, run))
        added.append(key)
        taken.update(run)
        if other is None:
            if lost != 'center':
                notes.append(MSG.message("{0}: the other side was not found; one guide made", run[0]))
            continue
        try:
            g2, _ = measure(context, body, arm, other, frame_like=BG.mirrored_frame(g['R']), B=B)
        except ValueError:
            notes.append(MSG.message("{0}: no part of the Body goes round these bones (a separate mesh?)", other[0]))
            continue
        side2 = 'R' if side == 'L' else 'L'
        k2 = GK.unique_name(f"{base}_{side2}", gs)
        gs[k2] = dict(g2, kind='custom', side=side2, source='bones', bones=_bones_attr(arm, other), mirror=key)
        gs[key]['mirror'] = k2
        added.append(k2)
        taken.update(other)
    return added, notes


def add_at_cursor(context, spec, name):
    gs = spec.setdefault('guides', {})
    key = GK.unique_name(name, gs)
    at = np.array(context.scene.cursor.location) * 1000.0
    gs[key] = dict(BG.cursor_guide(at), kind='custom', side='', source='cursor')
    return key


def placed_on(spec, key):
    """Pieces placed round guide key, the mirrored halves of pairs included."""
    pl, _ = S.mirror_twins(spec)
    return sorted(n for n, p in pl.items() if p.get('guide') == key)


def remove(spec, key):
    """Remove guide key and its left / right partner from spec (in place), the six too. Returns (keys removed, '') or
    ([], why not)."""
    gs = spec.get('guides') or {}
    if key not in gs:
        return [], MSG.message("No guide {0}", key)
    keys = [key] + [p for p in [GK.partner(gs, key)] if p is not None]
    on = sorted({n for k in keys for n in placed_on(spec, k)})
    if on:
        return [], MSG.message("Pieces are placed round {0}: {1}. Unplace them or place them round another guide first",
                               " / ".join(keys), ", ".join(on[:4]) + (" ..." if len(on) > 4 else ""))
    for k in keys:
        del gs[k]
    if any(GK.is_auto(k) for k in keys):
        # the six are made again only by Rebuild Auto Guides: not by a new garment, a body set again or a pose
        spec['body'] = dict(spec.get('body') or {}, no_auto=True)
    return keys, ''


# ---------------------------------------------------------------- two points on the body (user 2026-12-10)

MIRROR_TOL = 20.0       # mm: the mirror image of a clicked point must lie this near the skin for the other side


def anchor(B, p):
    """(anchor, skin point) of a point clicked on the body (body_axes.Body B): its triangle's three vertices and
    weights, and the vertex count. The vertices are the evaluated body's, so the point rides a pose or a shape key."""
    from .core import measure as ME
    r = ME.surface_anchor(B, p)
    if r is None:
        return None, None
    ti, w, q = r
    return {'v': [int(i) for i in B.T[ti]], 'w': [round(float(x), 6) for x in w], 'n': int(len(B.B))}, q


def mirror_point(spec, p):
    from . import placed_view as PLV
    q = np.array(p, float)
    q[0] = 2.0 * PLV.center_x(spec) - q[0]
    return q


def add_from_points(context, spec, base, a, b):
    """New guides in spec (changed in place) through the body's sections at the skin points a and b (world mm), and
    their mirror image on the other side. Returns (keys added, notes). Raises MessageError."""
    body = context.scene.ac9_cloth_sim.body
    if body is None or body.type != 'MESH':
        raise MSG.MessageError("Set the Body first")
    B = _body(context, body)
    an_a, a = anchor(B, np.asarray(a, float))
    an_b, b = anchor(B, np.asarray(b, float))
    if an_a is None or an_b is None:
        raise MSG.MessageError("Click two points on the Body")
    try:
        g, info = BG.points_guide(B, a, b)
    except ValueError:
        raise MSG.MessageError("No part of the Body goes round between these points")
    notes = []
    if info['sections'] * 2 < info['of']:
        notes.append(MSG.message("The Body goes round only part of the way between the points"))
    gs = spec.setdefault('guides', {})
    side = _side_points(spec, a, b)
    other = None
    if not side:
        from . import placed_view as PLV
        g = on_center(g, PLV.center_x(spec))
    if side:
        ma, mb = mirror_point(spec, a), mirror_point(spec, b)
        an_ma, qa = anchor(B, ma)
        an_mb, qb = anchor(B, mb)
        if (an_ma is None or an_mb is None or np.linalg.norm(qa - ma) > MIRROR_TOL
                or np.linalg.norm(qb - mb) > MIRROR_TOL):
            notes.append(MSG.message("The other side of the Body is not there; one guide made"))
        else:
            try:
                g2, _ = BG.points_guide(B, qa, qb, frame_like=BG.mirrored_frame(g['R']))
                other = g2
            except ValueError:
                notes.append(MSG.message("The other side of the Body is not there; one guide made"))
    if not GK.auto(gs):
        # no six on the garment (a dog, user 2026-12-10): these are found on this body (the Body panel's state)
        spec['body'] = dict(spec.get('body') or {}, object=body.name)
    key = GK.unique_name(base if other is None else f"{base}_{side}", gs)
    gs[key] = dict(g, kind='custom', side=side if other is not None else '', source='points')
    added = [key]
    if other is not None:
        side2 = 'R' if side == 'L' else 'L'
        k2 = GK.unique_name(f"{base}_{side2}", gs)
        gs[k2] = dict(other, kind='custom', side=side2, source='points', mirror=key)
        gs[key]['mirror'] = k2
        added.append(k2)
    return added, notes


def _commit(context, spec, remember_bones=False):
    """The guides added to spec saved. While Edit Guides is on (the add buttons are shown only then, user
    2026-12-11) the new guides join the edit: written with the cylinders as they are now, made as cylinders, the first
    picked to adjust. Returns why not ('' when saved)."""
    from . import placement as PL
    from . import guide_edit as GE
    if GE.editing():
        old = set((store.get(context)[0] or {}).get('guides') or {})
        new = [k for k in (spec.get('guides') or {}) if k not in old]

        def fn(sp):
            for k in new:
                sp.setdefault('guides', {})[k] = spec['guides'][k]
            return ''
        why = GE._change(context, fn, pick=new[0] if new else None)
        if remember_bones and not why:
            PL.remember_body_default(context, store.get(context)[0])
        return why
    store.put(context, spec)
    if remember_bones:
        PL.remember_body_default(context, spec)
    overlay.invalidate()
    return ''


class AC9_OT_SimAddGuideCursor(bpy.types.Operator):
    """Make a new guide: an upright cylinder standing on the 3D cursor, to move and scale with Edit Guides. It does
    not belong to the Body, so pieces can be placed round it with no body (a bag)"""
    bl_idname = "ac9_cloth_sim.add_guide_cursor"
    bl_label = "New Guide"
    bl_options = {'REGISTER', 'UNDO'}

    name: bpy.props.StringProperty(name="Name", default=DEFAULT_NAME)

    @classmethod
    def poll(cls, context):
        if store.get(context)[0] is None:
            return False
        return True

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        spec = S.loads(S.dumps(store.get(context)[0]))
        if GK.valid_name(self.name) == 'reserved':
            self.report({'WARNING'}, MSG.message("{0} is a name the add-on uses; another was given", self.name))
        key = add_at_cursor(context, spec, self.name)
        why = _commit(context, spec)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        self.report({'INFO'}, MSG.message("Guide {0} added at the 3D cursor: Edit Guides to move it", key))
        return {'FINISHED'}


def _window_region(context, event):
    """(area, region, region_3d, (x, y)) of the 3D view under the mouse, in any 3D view of the window, or None.
    The button is in the sidebar of the pattern view and the body is clicked in the 3D view beside it: looking only in
    the area the operator was started from took no click at all (user 2026-12-10)."""
    win = context.window
    if win is None:
        return None
    for area in win.screen.areas:
        if area.type != 'VIEW_3D':
            continue
        for region in area.regions:
            if region.type != 'WINDOW':
                continue
            x, y = event.mouse_x - region.x, event.mouse_y - region.y
            if 0 <= x < region.width and 0 <= y < region.height:
                return area, region, area.spaces.active.region_3d, (x, y)
    return None


def ray_body(context, ob, event):
    """World mm of the point of the body under the mouse, or None (also in the pattern view, which shows no body)."""
    from bpy_extras.view3d_utils import region_2d_to_origin_3d, region_2d_to_vector_3d
    from . import view_visibility as VV, silhouette as SI
    w = _window_region(context, event)
    if w is None or ob is None:
        return None
    area, region, rv3d, xy = w
    with context.temp_override(area=area, region=region):
        c = bpy.context
        if SI.pattern_view(c) or not VV.object_allowed(c, ob):
            return None
        depsgraph = c.evaluated_depsgraph_get()
    o = region_2d_to_origin_3d(region, rv3d, xy)
    d = region_2d_to_vector_3d(region, rv3d, xy)
    Mi = ob.matrix_world.inverted()
    ok, loc, _n, _i = ob.ray_cast(Mi @ o, (Mi.to_3x3() @ d).normalized(), depsgraph=depsgraph)
    return np.array(ob.matrix_world @ loc) * 1000.0 if ok else None


def _views(context):
    win = context.window
    return [x for x in win.screen.areas if x.type == 'VIEW_3D'] if win is not None else []


class AC9_OT_SimAddGuidePoints(bpy.types.Operator):
    """Add a guide between two points clicked on the Body (a shoulder and a wrist): it goes through the Body's middle
    there, as thick as the Body round it, and on the other side too. It follows the Body when it is posed: Detect
    measures it again"""
    bl_idname = "ac9_cloth_sim.add_guide_points"
    bl_label = "Add from 2 Points"
    bl_options = {'REGISTER', 'UNDO', 'BLOCKING'}

    @classmethod
    def poll(cls, context):
        if store.get(context)[0] is None:
            return False
        ob = context.scene.ac9_cloth_sim.body
        if ob is None or ob.type != 'MESH':
            cls.poll_message_set(tx("Set the Body first"))
            return False
        return context.area is not None and context.area.type == 'VIEW_3D'

    def invoke(self, context, event):
        self.ob = context.scene.ac9_cloth_sim.body
        self.pts = []
        self.hover = None
        from . import placed_view as PLV
        self.spec = store.get(context)[0]
        self.cx = PLV.center_x(self.spec)
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (), 'WINDOW', 'POST_VIEW')
        self._header(context)
        context.window_manager.modal_handler_add(self)
        return {'RUNNING_MODAL'}

    def _header(self, context):
        # the next click it waits for: at the 3D view's upper left (core/message_policy 'next step'); the pattern view,
        # where the button is, says to click in the 3D view (user 2026-12-10: no click was taken there)
        from . import say, silhouette as SI
        say.next_step(context, self, [
            "Add from 2 Points: click on the Body where the guide starts (a shoulder)   Esc / right-click: cancel"
            if not self.pts else
            "Add from 2 Points: now click where it ends (a wrist)   Backspace: back   Esc / right-click: cancel"],
            where=lambda c: not SI.pattern_view(c),
            elsewhere="Add from 2 Points: click on the Body in the 3D view")

    def _draw(self):
        import gpu
        from gpu_extras.batch import batch_for_shader
        P = [p * 0.001 for p in self.pts] + ([self.hover * 0.001] if self.hover is not None else [])
        from . import silhouette as SI
        if not P or SI.pattern_view(bpy.context):
            return                  # the points are on the body: not in the pattern view (user 2026-12-11)
        gpu.state.depth_test_set('NONE')
        gpu.state.blend_set('ALPHA')
        sh = gpu.shader.from_builtin('UNIFORM_COLOR')
        sh.bind()
        if len(P) == 2:
            # what the guide will be (user 2026-12-11): one on the center (_side_points) -- the line put on the
            # center plane, blue -- or a pair, the other side's line faint
            cx = self.cx * 0.001
            gpu.state.line_width_set(2.0)
            if _side_points(self.spec, np.asarray(P[0]) * 1000.0, np.asarray(P[1]) * 1000.0) == '':
                sh.uniform_float('color', (0.3, 0.75, 1.0, 0.95))
                C = [(cx, float(p[1]), float(p[2])) for p in P]
                batch_for_shader(sh, 'LINES', {'pos': C}).draw(sh)
            else:
                sh.uniform_float('color', (1.0, 0.85, 0.2, 0.9))
                batch_for_shader(sh, 'LINES', {'pos': [tuple(P[0]), tuple(P[1])]}).draw(sh)
                sh.uniform_float('color', (1.0, 0.85, 0.2, 0.35))
                M = [(2.0 * cx - float(p[0]), float(p[1]), float(p[2])) for p in P]
                batch_for_shader(sh, 'LINES', {'pos': M}).draw(sh)
            gpu.state.line_width_set(1.0)
        gpu.state.point_size_set(10.0)
        sh.uniform_float('color', (1.0, 1.0, 1.0, 1.0))
        batch_for_shader(sh, 'POINTS', {'pos': [tuple(p) for p in P]}).draw(sh)
        gpu.state.point_size_set(1.0)

    def cancel(self, context):
        # a file opened or the window closed while waiting: modal is not called, only this (Fable 2026-12-11 A-7)
        self._finish(context)

    def _finish(self, context):
        if self._handle is not None:
            bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
            self._handle = None
        from . import say
        say.clear(self)
        for area in _views(context):
            area.tag_redraw()

    def modal(self, context, event):
        for area in _views(context):
            area.tag_redraw()
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._finish(context)
            return {'CANCELLED'}
        if event.type in {'BACK_SPACE', 'BACKSPACE'} and event.value == 'PRESS' and self.pts:
            self.pts.pop()
            self._header(context)
            return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE':
            self.hover = ray_body(context, self.ob, event)
            return {'RUNNING_MODAL'}
        if event.type == 'LEFTMOUSE' and event.value == 'PRESS':
            if _window_region(context, event) is None:
                return {'PASS_THROUGH'}             # a click on the sidebar or the header
            p = ray_body(context, self.ob, event)
            if p is None:
                return {'RUNNING_MODAL'}
            if self.pts and np.linalg.norm(p - self.pts[0]) < 1.0:
                return {'RUNNING_MODAL'}
            self.pts.append(p)
            self._header(context)
            if len(self.pts) == 2:
                self._finish(context)
                return self.add(context, *self.pts)
        return {'RUNNING_MODAL'}

    def add(self, context, a, b):
        spec = S.loads(S.dumps(store.get(context)[0]))
        try:
            keys, notes = add_from_points(context, spec, DEFAULT_NAME, a, b)
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        why = _commit(context, spec, remember_bones=True)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        self.report({'WARNING'} if notes else {'INFO'},
                    MSG.message("Guides added: {0}", ", ".join(keys)) + MSG.join("", (MSG.message("; ") + n for n in notes)))
        return {'FINISHED'}


class AC9_OT_SimAddGuideBones(bpy.types.Operator):
    """Add a guide along the bones selected on the Body's armature (one side: the other side is found by name or
    place). Each connected run of bones gives one cylinder, as thick as the Body round it"""
    bl_idname = "ac9_cloth_sim.add_guide_bones"
    bl_label = "Add from Bones"
    bl_options = {'REGISTER', 'UNDO'}

    name: bpy.props.StringProperty(name="Name", default=DEFAULT_NAME)

    @classmethod
    def poll(cls, context):
        if store.get(context)[0] is None:
            return False
        arm, why = armature_of(context.scene.ac9_cloth_sim.body)
        if arm is None:
            cls.poll_message_set(MSG.render(why))
            return False
        if not selected_bones(context, arm):
            cls.poll_message_set(tx("Select the bones of one side in Pose Mode first"))
            return False
        return True

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def execute(self, context):
        spec = S.loads(S.dumps(store.get(context)[0]))
        try:
            added, notes = add_from_bones(context, spec, self.name)
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        if not added:
            self.report({'WARNING'}, MSG.join("", notes) or MSG.message("No guide made"))
            return {'CANCELLED'}
        why = _commit(context, spec, remember_bones=True)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        self.report({'WARNING'} if notes else {'INFO'},
                    MSG.message("Guides added: {0}", ", ".join(added)) + MSG.join("", (MSG.message("; ") + n for n in notes)))
        return {'FINISHED'}


def _guide_items(self, context):
    spec = store.get(context)[0]
    keys = sorted(((spec or {}).get('guides') or {}))
    return [(k, k, "") for k in keys] or [('', "(none)", "")]


class AC9_OT_SimRemoveGuide(bpy.types.Operator):
    """Remove a guide and its left / right partner, the six found on the Body too (Rebuild Auto Guides makes those
    again). Not while pieces are placed round them"""
    bl_idname = "ac9_cloth_sim.remove_guide"
    bl_label = "Remove Guide"
    bl_options = {'REGISTER', 'UNDO'}

    guide: bpy.props.EnumProperty(name="Guide", items=_guide_items)
    every: bpy.props.BoolProperty(name="All Guides", description="Remove every guide (those pieces are placed round "
                                  "stay)", default=False)

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None or not spec.get('guides'):
            return False
        return True

    def invoke(self, context, event):
        return context.window_manager.invoke_props_dialog(self)

    def draw(self, context):
        col = self.layout.column()
        row = col.row()
        row.enabled = not self.every
        row.prop(self, "guide")
        col.prop(self, "every")

    def execute(self, context):
        from . import guide_edit as GE
        out = {'keys': []}
        whys = []

        def fn(sp):
            for k in (sorted(sp.get('guides') or {}) if self.every else [self.guide]):
                if k not in (sp.get('guides') or {}):
                    continue                            # gone with its partner
                keys, why = remove(sp, k)
                out['keys'] += keys
                if why:
                    whys.append(why)
            if out['keys']:
                return ''
            return whys[0] if whys else MSG.message("No guide {0}", self.guide)
        if GE.editing():
            why = GE._change(context, fn)
        else:
            sp = S.loads(S.dumps(store.get(context)[0]))
            why = fn(sp)
            if not why:
                why = _commit(context, sp, remember_bones=True)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        for w in whys:
            self.report({'WARNING'}, w)
        self.report({'INFO'}, MSG.message("Guide {0} removed", ", ".join(out['keys'])))
        return {'FINISHED'}


CLASSES = (AC9_OT_SimAddGuideCursor, AC9_OT_SimAddGuidePoints, AC9_OT_SimAddGuideBones, AC9_OT_SimRemoveGuide)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
