# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Guides: the placement guides (core/body_axes.py, spec['guides']) as objects to move, turn and scale by hand,
for a body Detect Guides read a little off (a scan, an unusual pose) (user 2026-10-14).

Edit Guides makes one wire cylinder object per guide (collection GUIDE_COLL): its location is the guide's origin o,
its rotation the guide's frame R (rows ex, ey, ez), its scale x / y the radius and z the length (h0, h1 scaled about
o). G / R / S move them like any object. With Mirror on (the default), moving one of a left / right pair (the arms,
the legs) moves the other as its mirror image about the body's center plane (the torso guide's axis x, as the placed
pairs use, placed_view.center_x); the torso and the neck are left free.

What is moved is written to the spec a moment after the move stops (WRITE_S), so Place and the overlay read it.
Done removes the cylinders; the placed objects, made on the old guides, are made again on the new ones (their hand
moves kept), as after Detect Guides.
"""
from . import messages as MSG
from . import prepare_build as PB
import json
from .i18n import CTX, tx

import bpy
import numpy as np
from mathutils import Matrix

from . import overlay
from . import placed_view as PLV
from . import store
from .core import guide_kind as GK
from .core import guide_shape as GS
from .core import spec as S

GUIDE_COLL = "AC9_ClothSim_Guides"
PROP = "ac9_guide"             # the guide's name on its object
MM = 0.001
SEG = 32
WRITE_S = 0.4                  # s after the last move before the spec is written
_state = {'mat': {}, 'dirty': False, 'busy': False, 'owner': None, 'kept': [], 'g_start': None}


def objects():
    """{guide name: object}."""
    coll = bpy.data.collections.get(GUIDE_COLL)
    return {ob[PROP]: ob for ob in coll.objects if PROP in ob} if coll is not None else {}


def editing():
    """Edit Guides is on: its cylinders are there, or every one was deleted in the 3D view (the collection still
    holds the names made, and Done removes their guides)."""
    if objects():
        return True
    coll = bpy.data.collections.get(GUIDE_COLL)
    return coll is not None and 'ac9_guide_made' in coll


def pivot(name, g):
    """Where along its axis (mm from o) a guide's cylinder is held, its gizmo drawn and its length scaled from: the
    root of a left / right guide (its h1 end: the shoulder, the hip, the first of two points clicked), the bottom of a
    new guide (New Guide), the middle of the others (the torso, the neck, one on the center; user 2026-12-11). Only the cylinder's
    origin moves: the guide's own o is kept (placed pieces are measured from it)."""
    if GK.side(name, g) in ('L', 'R'):
        return float(g['h1'])
    if GK.source(name, g) == 'cursor':
        return float(g['h0'])           # a new guide stands on its bottom: held and lengthened from there
    return 0.5 * (float(g['h0']) + float(g['h1']))


PICK_PX = 12.0              # how near a cylinder's drawn line a click picks it


def pick(context, mx, my):
    """The guide whose cylinder's lines pass nearest the mouse in this 3D view, within PICK_PX, or None. The
    cylinders are points only (no edges, no faces: the overlay draws their lines), so a ray never hits them: the tools' clicks ask this first while editing (Fable
    2026-12-10 r1 §1: none of the add-on's tools could pick one)."""
    from bpy_extras.view3d_utils import location_3d_to_region_2d
    region, rv3d = context.region, context.region_data
    if region is None or rv3d is None:
        return None
    m = np.array([mx, my], float)
    best, near = None, PICK_PX
    from . import view_visibility as VV
    for name, ob in objects().items():
        if not VV.object_decoration_allowed(context, ob) or ob.hide_get():
            continue
        M = ob.matrix_world
        P = [location_3d_to_region_2d(region, rv3d, M @ v.co) for v in ob.data.vertices]
        try:
            E = [e for e in _edges(json.loads(ob['ac9_g0'])) if max(e) < len(P)]
        except (KeyError, ValueError):
            continue
        for i, j in E:
            a, b = P[i], P[j]
            if a is None or b is None:
                continue
            a, b = np.array(a), np.array(b)
            d = b - a
            t = 0.0 if float(d @ d) < 1e-9 else min(1.0, max(0.0, float((m - a) @ d) / float(d @ d)))
            dist = float(np.linalg.norm(a + t * d - m))
            if dist < near:
                best, near = name, dist
    return best


def select(context, name, extend=False):
    """Pick guide `name`'s cylinder (the gizmo and G / R / S move it; the overlay draws it orange)."""
    ob = objects().get(name)
    if ob is None:
        return False
    from . import toolbar as TB
    TB.select_object(context, ob, extend=extend)
    overlay.invalidate()
    return True


def picked():
    """The names of the guides whose cylinders are selected."""
    return sorted(n for n, ob in objects().items() if ob.select_get())


def _mesh(name, g, hp=0.0):
    """A unit-radius cylinder's points from h0 to h1 (m), in the guide's frame from its pivot hp: the object's scale
    is (r, r, 1). No edges: Blender drew them on the far side too, seen through the body (the overlay draws the lines
    on the side seen; pick measures _edges)."""
    me = bpy.data.meshes.new(name)
    me.from_pydata(_verts(g, hp), [], [])
    return me


def _edges(g):
    if GS.is_box(g):
        return [(i, (i + 1) % 4) for i in range(4)] + [(4 + i, 4 + (i + 1) % 4) for i in range(4)] + \
            [(i, 4 + i) for i in range(4)]
    E = [(i, (i + 1) % SEG) for i in range(SEG)] + [(SEG + i, SEG + (i + 1) % SEG) for i in range(SEG)]
    return E + [(i, SEG + i) for i in range(0, SEG, SEG // 4)]


def _verts(g, hp=0.0):
    """Unit cross-section points at both ends (the object's scale x / y is the half width / depth)."""
    zs = ((g['h0'] - hp) * MM, (g['h1'] - hp) * MM)
    if GS.is_box(g):
        return [(sx, sy, z) for z in zs for sx, sy in ((1.0, 1.0), (-1.0, 1.0), (-1.0, -1.0), (1.0, -1.0))]
    a = np.linspace(0, 2 * np.pi, SEG, endpoint=False)
    return [(float(np.cos(t)), float(np.sin(t)), z) for z in zs for t in a]


def _matrix(g, sz=1.0, hp=0.0):
    """The cylinder object's matrix: its origin at hp along the axis (pivot)."""
    R = np.asarray(g['R'], float)              # rows ex, ey, ez = the object's axes (columns)
    at = np.asarray(g['o'], float) + R[2] * hp
    M = Matrix.Identity(4)
    for i in range(3):
        for j in range(3):
            M[i][j] = R[j][i]
        M[i][3] = float(at[i]) * MM
    a, b = GS.half(g)
    return M @ Matrix.Diagonal((a * MM, b * MM, sz, 1.0))


MIN_SCALE = 1e-6       # m: an axis of a cylinder shorter than this is scaled to nothing (_read)


def _read(ob, g0):
    """The guide as the object now holds it, from the guide it was made from (g0: its h0, h1, points)."""
    M = np.array(ob.matrix_world)
    A = M[:3, :3]
    sx, sy, sz = (float(np.linalg.norm(A[:, k])) for k in range(3))
    if min(sx, sy, sz) < MIN_SCALE or not np.all(np.isfinite(M)):
        # scaled to nothing (S 0, or one axis 0): the guide as it was, never a NaN written into the pattern (Fable
        # 2026-12-11 A-3)
        return dict(g0)
    ex, ey = A[:, 0] / sx, A[:, 1] / sy
    ez = np.cross(ex, ey)
    ez /= np.linalg.norm(ez)
    ey = np.cross(ez, ex)
    if np.dot(ez, A[:, 2]) < 0:                # a negative scale: keep the frame right-handed, the axis as drawn
        ez, ex = -ez, -ex
    k = sz / max(float(ob.get('ac9_sz', 1.0)), 1e-9)   # the length's scale since the object was made
    hp = float(ob.get('ac9_hp', 0.0))         # the origin's place along the axis (pivot): o is hp behind it
    g = dict(g0)
    if hp == 0.0:
        g['o'] = [round(float(v) / MM, 3) for v in M[:3, 3]]
    else:
        g['o'] = [round(float(v) / MM - hp * float(e), 3) for v, e in zip(M[:3, 3], ez)]
    g['R'] = [[round(float(v), 6) for v in row] for row in (ex, ey, ez)]
    if GS.is_box(g0):
        g['r'], g['ry'] = round(sx / MM, 3), round(sy / MM, 3)
    else:
        g['r'] = round(0.5 * (sx + sy) / MM, 3)
    g['h0'], g['h1'] = round(hp + (g0['h0'] - hp) * k, 3), round(hp + (g0['h1'] - hp) * k, 3)
    g['points'] = [dict(p, h=round(hp + (p['h'] - hp) * k, 3)) for p in g0.get('points', [])]
    if 'full' in g0:
        # the arm's full axis moves with it, rigidly (core/measure.py, dress.py read it)
        R0, R1 = np.asarray(g0['R'], float), np.asarray(g['R'], float)
        Q = R1.T @ R0                          # world rotation old -> new
        o0, o1 = np.asarray(g0['o'], float), np.asarray(g['o'], float)
        g['full'] = {'o': [round(float(v), 3) for v in Q @ (np.asarray(g0['full']['o'], float) - o0) + o1],
                     'R': [[round(float(v), 6) for v in row] for row in (np.asarray(g0['full']['R'], float) @ Q.T)]}
    return g


def mirror(g, cx):
    """g's mirror image about the plane x = cx (mm): the frame S R S (ex flipped, ey / ez mirrored), so a point at
    theta on g is at 180 - theta on the mirror image (a 'front' point stays front)."""
    S_ = np.diag([-1.0, 1.0, 1.0])

    def pt(o):
        o = np.asarray(o, float).copy()
        o[0] = 2 * cx - o[0]
        return [round(float(v), 3) for v in o]

    def fr(R):
        R = np.asarray(R, float)
        return [[round(float(v), 6) for v in row] for row in (-(S_ @ R[0]), S_ @ R[1], S_ @ R[2])]
    m = dict(g, o=pt(g['o']), R=fr(g['R']))
    m['points'] = [dict(p, theta=round(((180.0 - p['theta'] + 180.0) % 360.0) - 180.0, 3)) for p in g.get('points', [])]
    if 'full' in g:
        m['full'] = {'o': pt(g['full']['o']), 'R': fr(g['full']['R'])}
    return m


def live():
    """{name: guide} as the objects hold them now (the overlay draws these while editing: the spec is written a
    moment after a move)."""
    return {n: _read(ob, json.loads(ob['ac9_g0'])) for n, ob in objects().items()}


def start(context, spec):
    """Make the guide objects (Edit Guides)."""
    _state['owner'] = store.edit_owner(context)
    coll = bpy.data.collections.get(GUIDE_COLL)
    if coll is None:
        coll = bpy.data.collections.new(GUIDE_COLL)
        context.scene.collection.children.link(coll)
        from . import view_setup
        view_setup.refresh(context)
    coll['ac9_guide_scene'] = context.scene
    coll['ac9_guide_text'] = store.text(context)
    _lock_others(context, coll)
    return _make(coll, spec)


LOCK = 'ac9_guide_lock'      # on an object made unselectable while editing guides (_lock_others)


def _lock_others(context, coll):
    """The scene's other objects made unselectable while editing (user 2026-12-11: a click on the body picked it and
    the gizmo moved the body, not a guide). Each one marked (LOCK, a saved file keeps it): Done gives back the marked
    ones, and a file or undo step with the mark but no edit gives them back too (unlock_stray: the collection deleted,
    an object renamed, Fable 2026-12-11 A-4)."""
    for ob in context.scene.objects:
        if not ob.hide_select and ob.name not in coll.objects and PROP not in ob:
            ob.hide_select = True
            ob[LOCK] = 1


def _unlock_others(coll=None):   # noqa: ARG001 -- coll kept for the callers
    for ob in bpy.data.objects:
        if LOCK in ob:
            ob.hide_select = False
            del ob[LOCK]


def unlock_stray():
    """The objects locked for an edit that is no longer on given back (a flag only: no datablock changes, safe in a
    handler)."""
    if not editing():
        _unlock_others()


def _make(coll, spec):
    made = []
    for name, g in spec.get('guides', {}).items():
        hp = pivot(name, g)
        ob = bpy.data.objects.new("Guide_" + name, _mesh("Guide_" + name, g, hp))
        ob[PROP] = name
        ob['ac9_sz'] = 1.0
        ob['ac9_hp'] = hp
        ob['ac9_g0'] = json.dumps(g)
        ob.display_type = 'WIRE'
        ob.show_in_front = True
        ob.matrix_world = _matrix(g, hp=hp)
        coll.objects.link(ob)
        made.append(name)
    # the names made, kept on the collection (a saved file keeps them): a cylinder gone from here was deleted in the
    # 3D view (X), and its guide goes too at the next write by an operator
    coll['ac9_guide_made'] = json.dumps(sorted(made))
    _state['mat'] = {n: tuple(map(tuple, ob.matrix_world)) for n, ob in objects().items()}
    return made


def _deleted(obs):
    """The guides whose cylinders were made and are gone now (deleted in the 3D view)."""
    coll = bpy.data.collections.get(GUIDE_COLL)
    if coll is None:
        return []
    try:
        made = json.loads(coll.get('ac9_guide_made', '[]'))
    except ValueError:
        return []
    return [n for n in made if n not in obs]


def _write(context, deleted=False):
    """The cylinders written to the spec. deleted (an operator, not the timer): the guides of cylinders deleted in the
    3D view removed too, with their partners as Remove Guide does; those pieces are placed round stay, and why goes to
    _state['kept']. The pattern changed by another operation since the edit began (a piece placed meanwhile) is no
    reason to refuse: the guides are written on the pattern as it is now (user 2026-12-11: Done could not be left)."""
    owner = _state['owner']
    if owner is None:
        _guide_history()
        owner = _state['owner']
    if owner is None:
        raise store.EditChanged("Start Edit Guides again before saving")
    owner.require(context, content=False)       # another scene or document: still refused
    owner = _state['owner'] = store.edit_owner(context)
    spec, _ = store.get(context)
    obs = objects()
    gone = _deleted(obs) if deleted else []
    if spec is None or not (obs or gone):
        return False
    sp = S.loads(S.dumps(spec))
    for name, ob in obs.items():
        sp.setdefault('guides', {})[name] = _read(ob, json.loads(ob['ac9_g0']))
    if gone:
        from . import guide_add as GA
        kept = []
        for name in gone:
            if name in sp.get('guides', {}):
                _keys, why = GA.remove(sp, name)
                if why:
                    kept.append(why)
        _state['kept'] = kept
    if json.dumps(sp.get('guides'), sort_keys=True) == json.dumps(spec.get('guides'), sort_keys=True) \
            and json.dumps(sp.get('body'), sort_keys=True) == json.dumps(spec.get('body'), sort_keys=True):
        return False
    _state['owner'], note = store.commit(context, sp, owner=owner)
    if note:
        MSG.set_status(context.scene.ac9_cloth_sim, note)
    overlay.invalidate()
    return True


def _remember_on_body(context):
    """The garment's guides kept on the body set, when they were found on that body (not guides of another body
    carried over). Once, at Done: the drags write the spec from a timer, which does not read the body."""
    from . import placement as PL
    return PL.remember_body_default(context, store.get(context)[0])


def finish(context):
    """Done: the spec written, the cylinders removed, the placed objects made again on the new guides. The guides
    corrected here become the body's default too, for the next garment started on it (user 2026-11-28 b-2: other
    garments already there keep theirs)."""
    _state['kept'] = []
    _write(context, deleted=True)
    _remember_on_body(context)
    coll = bpy.data.collections.get(GUIDE_COLL)
    # every object of the edit, copies made with Blender's Shift+D too (Fable 2026-12-11 A-6: one left kept the edit on)
    names = {ob.name for ob in objects().values()} | ({ob.name for ob in coll.objects} if coll is not None else set())
    for n in sorted(names):
        ob = bpy.data.objects.get(n)
        if ob is None:
            continue
        me = ob.data
        bpy.data.objects.remove(ob)
        if me is not None and getattr(me, 'users', 1) == 0:
            bpy.data.meshes.remove(me)
    _unlock_others(coll)
    if coll is not None:
        for k in ('ac9_guide_made', 'ac9_guide_tool'):
            if k in coll:
                del coll[k]
        if not coll.objects:
            bpy.data.collections.remove(coll)
    _state['mat'] = {}
    spec, _ = store.get(context)
    obs = PLV.objects(spec)
    # which placed pieces were hidden (after a Dress, user b-3): made again, they stay hidden
    hidden = sorted(n for n, o in obs.items() if o.hide_get())
    _state['owner'] = None
    return sorted(obs), hidden


@bpy.app.handlers.persistent         # kept when a file is opened (a plain handler is dropped then, 2026-10-14)
def _mirror_moved(scene):
    """The depsgraph handler: a moved guide of a pair moves its partner as its mirror image."""
    owner = _state['owner']
    if _state['busy'] or owner is None or scene.session_uid != owner.scene:
        return
    obs = objects()
    if not obs:
        return
    props = scene.ac9_cloth_sim
    moved = [n for n, ob in obs.items() if _state['mat'].get(n) != tuple(map(tuple, ob.matrix_world))]
    if not moved:
        return
    _state['busy'] = True
    try:
        if props.guide_mirror:
            done = set()
            g0s = {k: json.loads(ob['ac9_g0']) for k, ob in obs.items()}
            for n in moved:
                p = GK.partner(g0s, n)
                if p is None or p not in obs or n in done:
                    continue
                # the body's center kept with the guides (not the torso cylinder: it may be gone or moved)
                cx = PLV.center_x(store.get(bpy.context)[0] or {})
                g = _read(obs[n], json.loads(obs[n]['ac9_g0']))
                # the partner takes the mirror image's shape only: what it is (its side, its partner, the bones it
                # is measured from) stays its own (a mirror of the whole dict made the right guide say it was the left)
                m = {**{k: v for k, v in g0s[p].items() if k not in GK.SHAPE_KEYS}, **GK.shape_of(mirror(g, cx))}
                pob = obs[p]
                # the partner becomes the mirror image: its cylinder made again at the mirror's length
                hp = pivot(p, m)
                pob['ac9_sz'] = 1.0
                pob['ac9_hp'] = hp
                pob['ac9_g0'] = json.dumps(m)
                if len(pob.data.vertices) == len(_verts(m, hp)):
                    pob.data.vertices.foreach_set('co', np.asarray(_verts(m, hp), np.float32).ravel())
                    pob.data.update()
                pob.matrix_world = _matrix(m, hp=hp)
                done |= {n, p}
        _state['mat'] = {n: tuple(map(tuple, ob.matrix_world)) for n, ob in obs.items()}
    finally:
        _state['busy'] = False
    _state['dirty'] = True
    if not bpy.app.timers.is_registered(_flush):
        bpy.app.timers.register(_flush, first_interval=WRITE_S)


def _flush():
    if not _state['dirty']:
        return None
    _state['dirty'] = False
    try:
        _write(bpy.context)
        for w in bpy.context.window_manager.windows:
            for a in w.screen.areas:
                if a.type == 'VIEW_3D':
                    a.tag_redraw()
    except store.EditChanged as exc:
        MSG.set_status(bpy.context.scene.ac9_cloth_sim, str(exc))
    return None


@bpy.app.handlers.persistent
def _guide_history(*_args):
    """Drop old delayed work; restore a saved edit session only for its recorded document."""
    if bpy.app.timers.is_registered(_flush):
        bpy.app.timers.unregister(_flush)
    _state.update(dirty=False, busy=False, owner=None, mat={})
    unlock_stray()
    coll = bpy.data.collections.get(GUIDE_COLL)
    if (coll is not None and coll.get('ac9_guide_scene') == bpy.context.scene
            and coll.get('ac9_guide_text') == store.text(bpy.context)
            and store.text(bpy.context) is not None):
        _state['owner'] = store.edit_owner(bpy.context)
        _state['mat'] = {n: tuple(map(tuple, ob.matrix_world)) for n, ob in objects().items()}


def _restore_session():
    if _state['owner'] is None:
        _guide_history()
    return None


class AC9_OT_SimEditGuides(bpy.types.Operator):
    """Edit the placement guides by hand: click a cylinder to pick it (orange), move and turn it with the gizmo, set
    its thickness and length in the Tool tab. With Mirror on, a left / right pair follows as its mirror image (light
    orange). Done puts the adjusted shapes back on the new guides"""
    bl_idname = "ac9_cloth_sim.edit_guides"
    bl_label = "Edit Guides"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if editing():
            return True             # Done always (Fable 2026-12-11 A-8: the locks must be given back)
        spec = store.get(context)[0]
        if spec is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        return True                 # no guides yet is fine: guides are added in the edit (user 2026-12-11)

    def execute(self, context):
        spec, _ = store.get(context)
        if editing():
            back = _tool_before(context)
            try:
                had, hidden = finish(context)
            except store.EditChanged as exc:
                self.report({'WARNING'}, MSG.exception_message(exc))
                return {'CANCELLED'}
            from . import dress as D
            sp = store.get(context)[0]
            rebuilt = False
            had = only_changed(sp, had)
            if had:
                # dressed with pieces put back by a Reset: those alone again, not every piece's over the garment
                # (Fable docs/reviews/REVIEW_fable_move_by_hand_unified_2026-10-22.md §1-e)
                try:
                    with PB.operation(context) as preparation:
                        res = D.prepare(context, context.scene.ac9_cloth_sim.mesh_size, shapes_only=True, placed_only=True, preparation=preparation)
                        g = D.garment(sp)
                        from . import placement
                        placement.replace_prepared(context, sp, res, reset=had,
                                                   only=set(had) if D.has_result(g) else None)
                        for n, ob in PLV.objects(sp).items():
                            if n in hidden:
                                ob.hide_set(True)
                        rebuilt = True
                except ValueError as exc:
                    self.report({'WARNING'}, MSG.exception_message(exc))
            _use_tool(context, back)
            for why in _state['kept']:
                self.report({'WARNING'}, why)
            self.report({'INFO'}, MSG.message("Guides written") + (MSG.message("; adjusted shapes made again on them") if rebuilt else ""))
            return {'FINISHED'}
        if context.mode != 'OBJECT':
            bpy.ops.object.mode_set(mode='OBJECT')
        from . import toolbar as TB
        was = TB.active_tool(context)
        _state['g_start'] = json.dumps(spec.get('guides') or {})     # Done makes again only what is on a changed one
        made = start(context, spec)
        if was != TB.WHOLE_PIECES_ID and _use_tool(context, TB.WHOLE_PIECES_ID):
            # Whole Pieces while editing: its gizmo moves the picked guide (user 2026-12-11: with 3D Placement on,
            # no gizmo showed); the tool before is set again at Done
            bpy.data.collections[GUIDE_COLL]['ac9_guide_tool'] = was or ''
        from . import selection as SEL
        SEL.deselect_all(context)
        self.report({'INFO'}, MSG.message("{0} guides: click one to pick it, move it with the gizmo, then Done", len(made)))
        return {'FINISHED'}


def only_changed(spec, names):
    """Of the placed pieces `names`, those round a guide changed since Edit Guides began (Fable 2026-12-11 A-9: every
    placed piece was made again at each Done). All of them when the start is not known (a file opened mid-edit)."""
    g0 = _state.get('g_start')
    if g0 is None:
        return names
    _state['g_start'] = None
    before, now = json.loads(g0), json.loads(json.dumps(spec.get('guides') or {}))
    changed = {k for k in set(before) | set(now) if before.get(k) != now.get(k)}
    pl, _ = S.mirror_twins(spec)
    return [n for n in names if (pl.get(n) or {}).get('guide') in changed]


def _tool_before(context):
    """The tool to set again at Done: the one before Edit Guides, when Whole Pieces (set by the edit) is still on."""
    from . import toolbar as TB
    coll = bpy.data.collections.get(GUIDE_COLL)
    was = coll.get('ac9_guide_tool', '') if coll is not None else ''
    return was if was and TB.active_tool(context) == TB.WHOLE_PIECES_ID else ''


def _use_tool(context, idname):
    """The 3D views' tool set to idname (an AC9 tool only while the pattern tools are shown). True when set."""
    from . import toolbar as TB
    if not idname or (idname in TB.ALL_TOOL_IDS and not context.scene.ac9_cloth_sim.pattern_tools):
        return False
    area = context.area if context.area is not None and context.area.type == 'VIEW_3D' else next(
        (a for a in context.screen.areas if a.type == 'VIEW_3D'), None) if context.screen else None
    if area is None:
        return False
    region = next((r for r in area.regions if r.type == 'WINDOW'), None)
    try:
        with context.temp_override(area=area, region=region):
            bpy.ops.wm.tool_set_by_id(name=idname, space_type='VIEW_3D')
    except Exception:                               # noqa: BLE001 -- a tool not registered: the edit goes on
        return False
    return True


# ---------------------------------------------------------------- the picked guide in the Tool tab (user 2026-12-11)

def _change(context, fn, pick=None):
    """The cylinders written to the spec, fn(spec copy) -> why not ('' when done) applied, the cylinders made again
    from the result, `pick` (a guide name) picked. Returns why not."""
    _state['kept'] = []
    try:
        _write(context, deleted=True)
        owner = _state['owner']
        spec = store.get(context)[0]
        sp = S.loads(S.dumps(spec))
        why = fn(sp)
        if why:
            return why
        _state['owner'], note = store.commit(context, sp, owner=owner)
    except store.EditChanged as exc:        # another scene or document: said, not an error window (Fable A-8)
        return MSG.exception_message(exc)
    if note:
        MSG.set_status(context.scene.ac9_cloth_sim, note)
    coll = bpy.data.collections.get(GUIDE_COLL)
    for ob in list(objects().values()):
        me = ob.data
        bpy.data.objects.remove(ob)
        if me is not None and me.users == 0:
            bpy.data.meshes.remove(me)
    _make(coll, store.get(context)[0])
    _state['mat'] = {n: tuple(map(tuple, ob.matrix_world)) for n, ob in objects().items()}
    if pick is not None:
        select(context, pick)
    overlay.invalidate()
    return ''


def base_name(name, g=None):
    """A pair's shared name: Sleeve for Sleeve_L / Sleeve_R; the name itself for the rest."""
    if GK.side(name, g) in ('L', 'R') and name[-2:] in ('_L', '_R'):
        return name[:-2]
    return name


def rename(spec, name, new):
    """Guide `name` (and its partner, as new_L / new_R) renamed in spec (in place); the pieces placed round them and
    the partners' names follow. Returns why not, or ''."""
    gs = spec.get('guides') or {}
    new = (new or '').strip()
    if name not in gs or GK.is_auto(name):
        return MSG.message("The six found on the Body keep their names")
    p = GK.partner(gs, name)
    if p is None:
        moves = {name: new}
    else:
        sides = {k: GK.side(k, gs[k]) for k in (name, p)}
        moves = {k: f"{new}_{sides[k]}" for k in (name, p)}
    rest = set(gs) - set(moves)
    for k, n in moves.items():
        why = GK.valid_name(n, rest)
        if why and n != k:
            return MSG.message("{0} cannot be a guide's name ({1})", n, why)
    for k, n in moves.items():
        gs[n] = gs.pop(k)
    for n in moves.values():
        if gs[n].get('mirror') in moves:
            gs[n]['mirror'] = moves[gs[n]['mirror']]
    for pl in (spec.get('placement') or {}).values():
        if pl.get('guide') in moves:
            pl['guide'] = moves[pl['guide']]
    return ''


def make_pair(spec, name):
    """Guide `name`'s mirror image about the body's center added as its partner; the two named base_L / base_R by
    the side each is on. Returns (the new name, why not)."""
    gs = spec.get('guides') or {}
    g = gs.get(name)
    if g is None or GK.is_auto(name) or GK.partner(gs, name) is not None:
        return None, MSG.message("{0} already has a partner", name)
    cx = PLV.center_x(spec)
    if abs(float(g['o'][0]) - cx) < 1.0 and abs(float(np.asarray(g['R'])[2][0])) < 1e-3:
        return None, MSG.message("{0} lies on the center: its mirror image is itself", name)
    side = 'L' if float(g['o'][0]) > cx else 'R'
    other = 'R' if side == 'L' else 'L'
    base = name
    rest = {k: v for k, v in gs.items() if k != name}
    k1 = GK.unique_name(f"{base}_{side}", rest)
    k2 = GK.unique_name(f"{base}_{other}", dict(rest, **{k1: None}))
    m = {**{k: v for k, v in g.items() if k not in GK.SHAPE_KEYS}, **GK.shape_of(mirror(g, cx))}
    del gs[name]
    gs[k1] = dict(g, side=side, mirror=k2)
    gs[k2] = dict(m, side=other, mirror=k1)
    for pl in (spec.get('placement') or {}).values():
        if pl.get('guide') == name:
            pl['guide'] = k1
    return k1, ''


def _get_name(self):
    n = picked()
    if len(n) != 1:
        return ''
    g = json.loads(objects()[n[0]]['ac9_g0'])
    return base_name(n[0], g)


def _set_name(self, value):
    """A field's set (no operator, so no datablock is freed: the cylinders are renamed where they are)."""
    n = picked()
    if len(n) != 1 or value == _get_name(self):
        return
    context = bpy.context
    _write(context)
    spec = store.get(context)[0]
    sp = S.loads(S.dumps(spec))
    before = set(sp['guides'])
    why = rename(sp, n[0], value)
    if why:
        MSG.set_status(context.scene.ac9_cloth_sim, why)
        return
    gone, new = sorted(before - set(sp['guides'])), sorted(set(sp['guides']) - before)
    _state['owner'], note = store.commit(context, sp, owner=_state['owner'])
    obs = objects()
    side = lambda k, g: GK.side(k, g)
    for old in gone:
        ob = obs[old]
        g0 = json.loads(ob['ac9_g0'])
        to = next(k for k in new if side(k, sp['guides'][k]) == side(old, g0))
        g0['mirror'] = sp['guides'][to].get('mirror', g0.get('mirror'))
        if 'mirror' in g0 and g0['mirror'] is None:
            del g0['mirror']
        ob[PROP] = to
        ob.name = "Guide_" + to
        ob['ac9_g0'] = json.dumps(g0)
    _state['mat'] = {k: tuple(map(tuple, ob.matrix_world)) for k, ob in objects().items()}
    overlay.invalidate()
    if note:
        MSG.set_status(context.scene.ac9_cloth_sim, note)


def _picked_ob():
    n = picked()
    return objects()[n[0]] if len(n) == 1 else None


def _get_radius(self):
    ob = _picked_ob()
    return 0.0 if ob is None else 0.5 * (abs(ob.scale.x) + abs(ob.scale.y))


def _set_radius(self, value):
    ob = _picked_ob()
    if ob is not None and value > 0:
        ob.scale.x = ob.scale.y = value


def _get_width(self):
    ob = _picked_ob()
    return 0.0 if ob is None else 2.0 * abs(ob.scale.x)


def _set_width(self, value):
    ob = _picked_ob()
    if ob is not None and value > 0:
        ob.scale.x = 0.5 * value


def _get_depth(self):
    ob = _picked_ob()
    return 0.0 if ob is None else 2.0 * abs(ob.scale.y)


def _set_depth(self, value):
    ob = _picked_ob()
    if ob is not None and value > 0:
        ob.scale.y = 0.5 * value


def _get_length(self):
    ob = _picked_ob()
    if ob is None:
        return 0.0
    g0 = json.loads(ob['ac9_g0'])
    return (g0['h1'] - g0['h0']) * MM * abs(ob.scale.z) / max(float(ob.get('ac9_sz', 1.0)), 1e-9)


def _set_length(self, value):
    """The length from the cylinder's origin: a pair's root (the shoulder) stays, the middle of the others."""
    ob = _picked_ob()
    if ob is None or value <= 0:
        return
    g0 = json.loads(ob['ac9_g0'])
    ob.scale.z = float(ob.get('ac9_sz', 1.0)) * value / max((g0['h1'] - g0['h0']) * MM, 1e-9)


# translation_context: not class annotations, so i18n.own_context() does not reach them -- Blender's own words won
# (Depth would read as the depth buffer's word; Fable 2026-12-11 A-10)
PROPS = {
    'ac9_guide_name': bpy.props.StringProperty(
        name="Name", translation_context=CTX, get=_get_name, set=_set_name,
        description="The guide's name (a left / right pair: the name both share, _L and _R added)"),
    'ac9_guide_radius': bpy.props.FloatProperty(
        name="Radius", translation_context=CTX, get=_get_radius, set=_set_radius, subtype='DISTANCE', unit='LENGTH', min=0.001, soft_max=0.5,
        description="How thick the guide is: its radius"),
    'ac9_guide_width': bpy.props.FloatProperty(
        name="Width", translation_context=CTX, get=_get_width, set=_set_width, subtype='DISTANCE', unit='LENGTH', min=0.002, soft_max=1.0,
        description="The box's width (along its own x)"),
    'ac9_guide_depth': bpy.props.FloatProperty(
        name="Depth", translation_context=CTX, get=_get_depth, set=_set_depth, subtype='DISTANCE', unit='LENGTH', min=0.002, soft_max=1.0,
        description="The box's depth (along its own y)"),
    'ac9_guide_length': bpy.props.FloatProperty(
        name="Length", translation_context=CTX, get=_get_length, set=_set_length, subtype='DISTANCE', unit='LENGTH', min=0.005, soft_max=2.0,
        description="How long the guide is, from its root (a pair) or its middle (the others)"),
}


def draw_tool_tab(layout, context):
    """The picked guide: its name, radius and length, Remove and Make a Pair."""
    n = picked()
    if not n:
        return
    if len(n) > 1:
        layout.label(text=tx("{0} guides picked", len(n)), icon='INFO')
        return
    name = n[0]
    sc = context.scene
    col = layout.column()
    col.use_property_split = True
    col.use_property_decorate = False
    if GK.is_auto(name):
        col.label(text=tx("{0} (found on the Body)", name), icon='MESH_CYLINDER')
    else:
        col.prop(sc, "ac9_guide_name")
    g = live()[name]
    if not GK.is_auto(name):
        # a cylinder (pieces wrap round it) or a box (each face a floor to lay a piece on), user 2026-12-11
        row = col.row(align=True)
        row.label(text_ctxt=CTX, text="Shape")
        op = row.operator("ac9_cloth_sim.guide_set_shape", text="Cylinder", text_ctxt=CTX, icon='MESH_CYLINDER',
                          depress=not GS.is_box(g))
        op.shape = GS.CYLINDER
        op = row.operator("ac9_cloth_sim.guide_set_shape", text="Box", text_ctxt=CTX, icon='MESH_CUBE',
                          depress=GS.is_box(g))
        op.shape = GS.BOX
    if GS.is_box(g):
        col.prop(sc, "ac9_guide_width")
        col.prop(sc, "ac9_guide_depth")
        col.prop(sc, "ac9_guide_length", text="Height")
    else:
        col.prop(sc, "ac9_guide_radius")
        col.prop(sc, "ac9_guide_length")
    row = layout.row(align=True)
    row.operator("ac9_cloth_sim.guide_duplicate", icon='DUPLICATE')
    if not GK.is_auto(name) and GK.partner(live(), name) is None:
        row.operator("ac9_cloth_sim.guide_make_pair", icon='MOD_MIRROR')
    row.operator("ac9_cloth_sim.guide_remove_picked", icon='X')


class AC9_OT_SimGuideRemovePicked(bpy.types.Operator):
    """Remove the picked guide and its left / right partner (the six found on the Body too: Rebuild Auto Guides
    makes those again). Not while pieces are placed round them"""
    bl_idname = "ac9_cloth_sim.guide_remove_picked"
    bl_label = "Remove Guide"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return editing() and len(picked()) == 1

    def execute(self, context):
        from . import guide_add as GA
        name = picked()[0]
        out = {}

        def fn(sp):
            keys, why = GA.remove(sp, name)
            out['keys'] = keys
            return why
        why = _change(context, fn)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        self.report({'INFO'}, MSG.message("Guide {0} removed", ", ".join(out['keys'])))
        return {'FINISHED'}


class AC9_OT_SimGuideMakePair(bpy.types.Operator):
    """Add the picked guide's mirror image on the other side of the body as its partner (named _L / _R); the two then
    move together with L/R together on"""
    bl_idname = "ac9_cloth_sim.guide_make_pair"
    bl_label = "Make a Pair"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if not editing() or len(picked()) != 1:
            return False
        n = picked()[0]
        return not GK.is_auto(n) and GK.partner(live(), n) is None

    def execute(self, context):
        name = picked()[0]
        out = {}

        def fn(sp):
            out['key'], why = make_pair(sp, name)
            return why
        why = _change(context, fn)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        select(context, out['key'])
        self.report({'INFO'}, MSG.message("Pair made: {0}", out['key']))
        return {'FINISHED'}


def set_shape(spec, name, shp):
    """Guide `name` (and its partner) made a cylinder or a box, in place. Not while pieces are wrapped round them (a box
    is not wrapped round). Returns why not, or ''."""
    from . import guide_add as GA
    gs = spec.get('guides') or {}
    if name not in gs or GK.is_auto(name):
        return MSG.message("The six found on the Body stay cylinders")
    keys = [name] + [p for p in [GK.partner(gs, name)] if p is not None]
    if shp == GS.BOX:
        pl = spec.get('placement') or {}
        on = sorted(n for k in keys for n in GA.placed_on(spec, k) if not S.is_flat(pl.get(n)))
        if on:
            return MSG.message("Pieces are wrapped round {0}: {1}. A box is not wrapped round: place them elsewhere first",
                               " / ".join(keys), ", ".join(on[:4]))
    for k in keys:
        g = dict(gs[k])
        if shp == GS.BOX:
            g['shape'] = GS.BOX
            g.setdefault('ry', g['r'])
        else:
            for x in ('shape', 'ry', 'lid'):        # lid: files from before boxes were closed
                g.pop(x, None)
        gs[k] = g
    return ''


class AC9_OT_SimGuideSetShape(bpy.types.Operator):
    """Make the picked guide (and its partner) a cylinder, which pieces wrap round, or a box, each of whose faces is a
    floor a piece is laid flat on (its face out; with Inside, in)"""
    bl_idname = "ac9_cloth_sim.guide_set_shape"
    bl_label = "Guide Shape"
    bl_options = {'REGISTER', 'UNDO'}
    shape: bpy.props.EnumProperty(items=((GS.CYLINDER, "Cylinder", ""), (GS.BOX, "Box", "")), options={'HIDDEN'})

    @classmethod
    def poll(cls, context):
        return editing() and len(picked()) == 1 and not GK.is_auto(picked()[0])

    def execute(self, context):
        name = picked()[0]
        why = _change(context, lambda sp: set_shape(sp, name, self.shape), pick=name)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        return {'FINISHED'}


DUPLICATE_GAP = 20.0        # mm between a guide and its copy, in front of it (-Y, where the avatar faces)


def duplicate(spec, name):
    """A copy of guide `name` (and of its partner, as a new pair) added beside it, in front (-Y) by its own width and
    DUPLICATE_GAP. A copy of one of the six is a guide of the person's, on the body like the original. Returns (the
    copy of `name`, why not)."""
    gs = spec.get('guides') or {}
    g = gs.get(name)
    if g is None:
        return None, MSG.message("No guide {0}", name)
    p = GK.partner(gs, name)
    keys = [name] + ([p] if p else [])
    width = 2.0 * max(max(GS.half(gs[k])) for k in keys)
    shift = np.array([0.0, -(width + DUPLICATE_GAP), 0.0])
    if p is None:
        new = {name: GK.unique_name(base_name(name, g), gs)}
    else:
        b = base_name(name, g)
        k = 1
        while any(f"{b}.{k:03d}_{GK.side(x, gs[x])}" in gs for x in keys):
            k += 1
        new = {x: f"{b}.{k:03d}_{GK.side(x, gs[x])}" for x in keys}
    for x in keys:
        c = json.loads(json.dumps(gs[x]))
        c['o'] = [round(float(v), 3) for v in np.asarray(c['o'], float) + shift]
        c['kind'] = GK.kind(x, gs[x])
        c['side'] = GK.side(x, gs[x])
        if GK.source(x, gs[x]) == 'detect':
            c['source'] = 'points'          # on the body, as the six (attached); not made again by Rebuild
        if p is not None:
            c['mirror'] = new[p if x == name else name]
        else:
            c.pop('mirror', None)
        gs[new[x]] = c
    return new[name], ''


class AC9_OT_SimGuideDuplicate(bpy.types.Operator):
    """Add a copy of the picked guide (a left / right pair: of both) in front of it, to move into place"""
    bl_idname = "ac9_cloth_sim.guide_duplicate"
    bl_label = "Duplicate Guide"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        return editing() and len(picked()) == 1

    def execute(self, context):
        name = picked()[0]
        out = {}

        def fn(sp):
            out['key'], why = duplicate(sp, name)
            return why
        why = _change(context, fn)
        if why:
            self.report({'WARNING'}, why)
            return {'CANCELLED'}
        select(context, out['key'])
        self.report({'INFO'}, MSG.message("Guide {0} duplicated: {1}", name, out['key']))
        return {'FINISHED'}


CLASSES = (AC9_OT_SimEditGuides, AC9_OT_SimGuideRemovePicked, AC9_OT_SimGuideMakePair, AC9_OT_SimGuideSetShape,
           AC9_OT_SimGuideDuplicate)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)
    for k, v in PROPS.items():
        setattr(bpy.types.Scene, k, v)
    if _mirror_moved not in bpy.app.handlers.depsgraph_update_post:
        bpy.app.handlers.depsgraph_update_post.append(_mirror_moved)
    for name in ('undo_post', 'redo_post', 'load_post'):
        handlers = getattr(bpy.app.handlers, name)
        if _guide_history not in handlers:
            handlers.append(_guide_history)
    if not bpy.app.timers.is_registered(_restore_session):
        bpy.app.timers.register(_restore_session, first_interval=0.0)


def unregister():
    if bpy.app.timers.is_registered(_restore_session):
        bpy.app.timers.unregister(_restore_session)
    for name in ('undo_post', 'redo_post', 'load_post'):
        handlers = getattr(bpy.app.handlers, name)
        for handler in list(handlers):
            if getattr(handler, '__name__', '') == '_guide_history' and getattr(handler, '__module__', '') == __name__:
                handlers.remove(handler)
    for h in list(bpy.app.handlers.depsgraph_update_post):
        if getattr(h, '__name__', '') == '_mirror_moved' and getattr(h, '__module__', '') == __name__:
            bpy.app.handlers.depsgraph_update_post.remove(h)
    if bpy.app.timers.is_registered(_flush):
        bpy.app.timers.unregister(_flush)
    _state.update(dirty=False, busy=False, owner=None, mat={})
    for k in PROPS:
        if hasattr(bpy.types.Scene, k):
            delattr(bpy.types.Scene, k)
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
