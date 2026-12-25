# SPDX-License-Identifier: GPL-3.0-or-later
"""Placement on the avatar: guides from the body, and Place (select pieces, then click a spot on a guide).

spec['guides'] = {name: {o, R, r, h0, h1}} (mm, world frame of the body object).
spec['placement'][piece] = {'guide', 'theta' (deg), 'h' (mm), 'anchor' [x, y] layout mm, 'tilt' (deg, optional)}:
the piece's anchor point (its bounding-box center) sits at (theta, h) on the guide; the piece is laid round the guide
with its +x counter-clockwise (the viewer's right, seen from outside) and its +y along the guide's axis, then tilted
'tilt' degrees about the line round the guide through the anchor (90: its top laid flat out, 180: upside down).
A band (laid as a ring of its own length) may have 'ring' (optional): its ring as a share of that length's, set by
hand (none: Auto, pushed out until clear of the body where it is seen).
The numbers make the start: a tool or an AI can write them directly. Place then puts the start shape in
the scene as objects (placed_view.py) to move, rotate or edit freely; Dress starts a moved piece from its object.
"""
from . import messages as MSG
from . import prepare_build as PB
from . import units as U
import json
import time
from .i18n import CTX, rpt, tx

import bpy
import gpu
from bpy.props import BoolProperty, FloatVectorProperty
import numpy as np
from bpy_extras.view3d_utils import location_3d_to_region_2d, region_2d_to_origin_3d, region_2d_to_vector_3d
from mathutils import Matrix, Vector
from gpu_extras.batch import batch_for_shader

from . import overlay
from . import pattern_view as PV
from . import result_reference as RR
from . import placed_view as PLV
from . import store
from . import toolbar as TB
from . import click_log as CL
from .core import body_axes as BA
from .core import guide_kind as GK
from .core import spec as S
from . import selection as SEL

MM = 0.001
GAP = 10.0        # mm between pieces placed together
CENTER_PX = 12    # a guide's snap lines (the torso and neck's center front / back among them) this close on screen hold the click
_CENTER_NAMES = {('torso', 90.0): 'center front', ('neck', 90.0): 'center front',
                 ('torso', -90.0): 'center back', ('neck', -90.0): 'center back'}


def snap_line(region, rv3d, name, g, th, h, at, inside=False):
    """(theta, label) of the guide's snap line (overlay.SNAP_THETAS, at the turn nearest th) nearest `at` on screen
    (the point held, region px) within CENTER_PX at height h, or None. Only the lines on the side the pieces go --
    the near side, Inside the far one (Fable 2026-12-11 A-5: seen from the front in an orthographic view, the center
    front and back lie on the same pixels)."""
    if at is None:
        return None
    from .core import guide_shape as GS
    spans = [(0.0, 360.0)]
    if rv3d is not None:
        Mi = rv3d.view_matrix.inverted()
        eye = np.array(Mi.translation) * 1000.0 if rv3d.is_perspective else np.array(Mi.col[2].xyz)
        spans = GS.angle_spans(GS.visible_range(g, eye, rv3d.is_perspective), inside)
    best = None
    for th_c in overlay.SNAP_THETAS:
        if not GS.in_spans(th_c, spans):
            continue
        th_n = th_c + 360.0 * round((th - th_c) / 360.0)        # the turn nearest where it is
        xy = location_3d_to_region_2d(region, rv3d, Vector(BA.point(g, th_n, h) * MM))
        if xy is None:
            continue
        d = (xy - at).length
        if d <= CENTER_PX and (best is None or d < best[0]):
            best = (d, th_n, _CENTER_NAMES.get((name, th_c)) or tx("{0:.0f} deg line", th_c % 360.0))
    return None if best is None else best[1:]


def selected_pieces(context):
    """Piece names of the selected objects: flat pattern pieces and placed objects (a pair's object = both)."""
    return SEL.pieces(context)


def lead_only(spec, names, selected_first=False):
    """One piece of each pair (its partner follows as the mirror image): moving both opens and closes them."""
    out = list(names)
    for a, b in S.placement_pairs(spec):
        if a in out and b in out:
            out.remove((a if out.index(b) < out.index(a) else b) if selected_first else b)
    return out


def with_twins(spec, pls):
    """The placements pls {piece: placement} and the pairs that follow them, for a preview."""
    sp = dict(spec, placement=dict(spec.get('placement', {}), **pls))
    full, _ = S.mirror_twins(sp, sources=set(pls))
    out = dict(pls)
    for a, b in S.placement_pairs(spec):
        for x, y in ((a, b), (b, a)):
            if x in pls and y not in pls and y in full:
                out[y] = full[y]
    return out


def with_pairs(spec, names):
    out = set(names)
    for a, b in S.placement_pairs(spec):
        if a in out or b in out:
            out |= {a, b}
    return out


def body_arrays(context, ob):
    """World-space vertices (mm) and triangles of the evaluated body object; none (empty arrays) with no body
    (a bag laid flat, user 2026-11-10)."""
    if ob is None:
        return np.zeros((0, 3)), np.zeros((0, 3), np.int64)
    dg = context.evaluated_depsgraph_get()
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        me.calc_loop_triangles()
        n = len(me.vertices)
        co = np.empty(n * 3, np.float64)
        me.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        M = np.array(ob.matrix_world)
        co = (np.c_[co, np.ones(n)] @ M.T)[:, :3] * 1000.0
        tri = np.empty(len(me.loop_triangles) * 3, np.int64)
        me.loop_triangles.foreach_get('vertices', tri)
        return co, tri.reshape(-1, 3)
    finally:
        ev.to_mesh_clear()


def norm_tilt(deg):
    """A Tilt in (-180, 180] (upside down reads 180)."""
    d = float(deg) % 360.0
    return d - 360.0 if d > 180.0 + 1e-9 else d


def with_tilt(p, deg):
    """Placement p tilted deg (AC9 Piece's Tilt); none stored for 0 (a 'spin' or 'flip' of the first builds dropped)."""
    p = {k: v for k, v in p.items() if k not in ('tilt', 'flip', 'spin')}
    d = round(norm_tilt(deg), 3)
    if d:
        p['tilt'] = d
    return p


def piece_anchor(outline):
    B = outline.B
    return 0.5 * (B.min(0) + B.max(0))


def sync(context, *, preparation=None):
    """The placed objects' moves written to the spec (placed_view.sync_pose) at an operator's start: the spec."""
    spec, _ = store.get(context)
    sp = PLV.sync_pose(context, spec)
    if sp is not None:
        store.put(context, sp)
        PB.replan_source(preparation)
        return sp
    return spec


@PB.prepared_consumer
def _remake_one(context, spec, name, *, preparation=None):
    """remake for one piece of a pair, its pair's object left as it is."""
    PLV.leave_edit(context)
    ob = PLV.objects(spec).get(name)
    if ob is None:
        return []
    edited = PLV.has_edits(ob)
    PLV.remove([name], spec)
    from . import dress as D
    try:
        res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
    except ValueError as exc:
        PB.cancel(preparation)
        return [tx("placed object not made again ({0}): place the piece again", exc)]
    PLV.build(context, spec, res['pat'], res['tris'], res['X'], res['pairs'])
    return [tx("edits in Edit Mode of {0} dropped", name)] if edited else []


def _has_result_shapes(spec, g):
    """Preserve physical result ownership without promoting its editing basis."""
    from . import dress as D, display_state as DS
    return D.has_result(g) or any(row['source'] == 'result' for row in DS.snapshot(spec, g).values())


@PB.prepared_consumer
def give_shape(context, spec, names, *, preparation=None):
    """Pieces placed after the garment was simulated (not in its result): their placed objects made when missing and
    sewn on from them by the next Phase Sim, as pieces Reset are (user 2026-10-25 b-2, DECISIONS
    cloth-sim-fold-face-mountain-valley-2026-10-25: the shape seen is the start; a pocket placed after the jacket
    was dressed had none, Fold, Move by Hand and Settle could not reach it). (spec as stored after, names given)."""
    from . import dress as D, display_state as DS
    from . import place_seam as PS
    g = D.garment(spec)
    if not _has_result_shapes(spec, g):
        return spec, []
    on_g = set(D.garment_pieces(g)) | DS.result_names(g)
    st = {pc['name']: S.piece_state(pc) for pc in spec['pieces']}
    new = sorted(n for n in with_pairs(spec, names) if n not in on_g and n in spec.get('placement', {})
                 and st.get(n) in ('active', 'freeze'))
    if not new:
        return spec, []
    have = set(PLV.objects(spec))
    if set(new) - have:
        try:
            res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
        except ValueError:
            PB.cancel(preparation)
            return spec, []
        PLV.build(context, spec, res['pat'], res['tris'], res['X'], res['pairs'], only=set(new) - have)
    spec = store.get(context)[0]
    PS.mark_on_next_run(spec, new, preparation=preparation)
    return store.get(context)[0], new


def shape_kinds(spec, names):
    """{piece: what its placed object holds that placing it again does not make (b-1: said in one line)}: moved to
    its seams, laid on its edge, edited vertex by vertex. A fold is not among them: it is made again (refold_all)."""
    obs = PLV.objects(spec)
    out = {}
    for n in with_pairs(spec, names):
        ob = obs.get(n)
        if ob is None or ob.get(PLV.PROP) != n:
            continue
        k = ([tx("moved to its seams")] if ob.get(PLV.SEAM_PROP) else []) + \
            ([tx("laid on its edge")] if ob.get(PLV.LAID_PROP) else [])
        if k:
            out[n] = k
    return out


def _folded_only(ob):
    """The placed object holds folds and nothing else of the user's (no hand move, edit, seam or edge shape)."""
    return bool(ob.get(PLV.FOLD_PROP)) and not (PLV.from_sim(ob) or ob.get(PLV.SEAM_PROP) or ob.get(PLV.LAID_PROP)
                                                or PLV.has_edits(ob) or PLV.moved_since_made(ob))


@PB.prepared_consumer
def refold_all(context, names, prepared=None, *, preparation=None):
    """The folds in the spec of these pieces (and their pairs) made again on their placed objects just made again
    (user 2026-10-25 b-1: Place keeps a fold; the spec keeps its angle and side). Report lines for the lines that
    could not be folded."""
    from . import place_fold as PF
    from . import dress as D
    from .core import fold_resolve as FR
    spec = store.get(context)[0]
    fold_spec = PF._effective(context, spec)
    obs = PLV.objects(spec)
    out = []
    for n in with_pairs(spec, names):
        ob = obs.get(n)
        if ob is None or ob.get(PLV.PROP) != n:
            continue
        for f in [f for f in FR.ordered_folds(fold_spec) if f.get('piece') == n and f.get('line') and f.get('deg')]:
            with preparation.attempt() as child:
                if prepared is not None and not spec.get('fold_rows'):
                    r = PF.refold(context, n, f['line'], float(f['deg']), prepared=prepared, preparation=preparation)
                else:
                    r = PF.refold(context, n, f['line'], float(f['deg']), preparation=preparation)
                if r is not None and r[0]:child.accept()
            if r is not None and not r[0]:
                out.append(tx("{0} {1} not folded again: {2}", n, f['line'], r[1]))
    return out


def _reset_on_garment(context, spec, names, *, preparation=None):
    """Pieces placed while the garment is dressed and not Reset yet (picked on the garment): Reset now and shown as
    placed objects where they were placed (user 2026-10-20 b-1: placing a piece of the dressed garment resets it, one
    step instead of two; Ctrl+Z takes it back). Report lines."""
    from . import dress as D, display_state as DS
    g = D.garment(spec)
    if not _has_result_shapes(spec, g):
        return []
    obs = PLV.objects(spec)
    on_g = set(D.garment_pieces(g)) | DS.result_names(g)
    pick = with_pairs(spec, names)
    # a piece the garment does not have (placed after it) has nothing to Reset: shown as its adjusted shape at once,
    # the next Phase Sim sewing it on from there (user 2026-10-25 b-2)
    spec, new = give_shape(context, spec, pick, preparation=preparation)
    obs = PLV.objects(spec)
    out = [tx("{0}: adjusted shape, the next Simulate run sews it on from there", ', '.join(new))] if new else []
    todo = sorted(n for n in pick if n not in obs and n in on_g)
    if not todo:
        return out
    try:
        done = D.reset_to_placed(context, g, spec, todo, context.scene.ac9_cloth_sim.mesh_size, preparation=preparation)
    except ValueError as exc:
        PB.cancel(preparation)
        return out + [tx("not reset ({0})", exc)]
    return out + ([tx("reset {0} (the next Simulate run sews it on from here)", ', '.join(done))] if done else [])


def replace_prepared(context, spec, res, reset=(), only=None):
    """Replace derived adjusted shapes; restore their current state if construction fails."""
    backup = PLV.PreparedResetBackup(context, spec)
    try:
        if reset:
            PLV.remove(reset, spec)
        result = PLV.build(context, spec, res['pat'], res['tris'], res['X'], res['pairs'], only=only)
        from . import dress as D
        D.sync_hidden(D.garment(spec), spec)
        return result
    except Exception:
        backup.rollback()
        raise
    finally:
        backup.close()


@PB.prepared_consumer
def remake(context, spec, names, prepared_out=None, *, preparation=None):
    """The placed objects of these pieces (and their pairs) made again from the placement in `spec` (already stored),
    each moved by its pose: what Place, Adjust and Mirror Placement do to a piece shown as an object, so a hand move is
    kept (user 2026-10-14 b-2). Pieces without an object stay without. Report lines (edits in Edit Mode, which only
    the object held, are dropped and said so)."""
    PLV.leave_edit(context)
    obs = PLV.objects(spec)
    hit = {n for n in with_pairs(spec, names) if n in obs}
    if not hit:
        return []
    rep_ = []
    edited = sorted({obs[n][PLV.PROP] for n in hit if PLV.has_edits(obs[n])})
    from . import dress as D
    try:
        res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
    except ValueError as exc:
        PB.cancel(preparation)
        return [tx("placed objects not made again ({0}): place the pieces again", exc)]
    if prepared_out is not None:
        prepared_out.append(res)
    g = D.garment(spec)
    # on a dressed garment only the pieces Reset are shown as objects: the others stay on the garment
    replace_prepared(context, spec, res, reset=hit, only=hit if _has_result_shapes(spec, g) else None)
    if edited:
        rep_.append(tx("edits in Edit Mode dropped (moves kept): {0}", ', '.join(edited)))
    return rep_


def body_fingerprint(context):
    """A short key of the body as a placement sees it (the evaluated mesh, world mm, to 0.01 mm): stamped on the
    placed objects made on it (placed_view.BODY_PROP)."""
    import hashlib
    ob = context.scene.ac9_cloth_sim.body
    if ob is None:
        return "none"
    co, tri = body_arrays(context, ob)
    h = hashlib.sha1(np.round(co, 2).astype(np.float64).tobytes())
    h.update(np.ascontiguousarray(tri).tobytes())
    return f"{len(co)}:{h.hexdigest()[:12]}"


def stale_unmoved(context, spec, fp=None):
    """The pieces whose placed object was placed by the rule (not moved by hand, no fold, seam, lay or result) on
    another body than the one now: made again so that what is seen is where they start (user 2026-11-13, DECISIONS
    cloth-sim-start-from-screen-2026-11-13). A mirrored half follows its object. An object made before the body was
    recorded (an older file) has the body now recorded, not made again: nothing says its body changed."""
    obs = PLV.objects(spec)
    own = [n for n, ob in obs.items() if ob.get(PLV.PROP) == n]
    if not own:
        return []
    fp = fp or body_fingerprint(context)
    for n in own:
        if obs[n].get(PLV.BODY_PROP) is None:
            obs[n][PLV.BODY_PROP] = fp
    return sorted(n for n in own if obs[n].get(PLV.BODY_PROP) != fp and not PLV.is_moved(obs[n]))


def refresh_unmoved(context, spec, names=None):
    """The placed objects of the pieces not moved by hand made again from the placement (names: those; None: every
    one stale_unmoved finds), the selection, the active one and the hidden ones kept. Returns (pieces made again,
    report lines of the placement: a band widened, an overlap, a pair put to its mirror image)."""
    names = stale_unmoved(context, spec) if names is None else sorted(names)
    if not names:
        return [], []
    from . import dress as D
    obs0 = PLV.objects(spec)
    hidden = {n for n, ob in obs0.items() if ob.hide_get()}
    picked = {n for n, ob in obs0.items() if ob.select_get()}
    vl = context.view_layer
    act = vl.objects.active if vl is not None else None
    act_n = next((n for n, ob in obs0.items() if ob == act), None)
    notes = []
    try:
        with PB.operation(context) as preparation:
            r = show_start(context, spec, (), preparation=preparation)
            if r is None:                               # a dressed garment: those alone
                r = remake(context, spec, names, preparation=preparation)
            notes = list(r or [])
    except ValueError as exc:
        return [], [str(exc)]
    obs = PLV.objects(spec)
    for n, ob in obs.items():
        if n in hidden:
            ob.hide_set(True)
    # the new objects marked as the picked pieces are (their pattern objects kept the pick)
    SEL.refresh(context, active=act_n if act_n in obs else None, view='world')
    overlay.invalidate()
    return names, notes


@PB.prepared_consumer
def show_start(context, spec, names=(), *, preparation=None):
    """The placed objects made again as the sims start from them (user 2026-10-25, DECISIONS
    cloth-sim-place-shows-start-shape-2026-10-25: Place's arc and the start differed -- a band's ring, the push out of
    the body, the layers -- and a waistband was first seen as a ring after Move by Hand): every placed piece not moved
    by hand, and `names` (just placed, with their pairs) even when moved, folded or edited (as remake: a piece moved by
    hand and placed again stayed where it was, design review 2026-10-25). Not on a dressed garment (None: remake those
    placed then). Report lines: edits dropped, a piece that starts in the body (red), a piece that starts through another
    it overlaps (red)."""
    from . import dress as D
    from . import place_settle as PT
    g = D.garment(spec)
    if _has_result_shapes(spec, g):
        return None
    PLV.leave_edit(context)
    out = []
    obs = PLV.objects(spec)
    redo = {n for n in with_pairs(spec, names) if n in obs}
    edited = sorted({obs[n][PLV.PROP] for n in redo if PLV.has_edits(obs[n])})
    try:
        res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
    except ValueError as exc:
        PB.cancel(preparation)
        return [tx("placed objects not made ({0}): place the pieces again", exc)]
    from . import place_check as PCK
    PCK.forget(spec, sorted(redo))         # placed again: what Diagnose found on them is gone
    notes = replace_prepared(context, spec, res, reset=redo)[2]
    if edited:
        out.append(tx("edits in Edit Mode dropped (moves kept): {0}", ', '.join(edited)))
    if notes:
        out.append(tx("moved to mirror their pair (placed apart before; Unlink Pair to move them apart): {0}", ', '.join(notes)))
    return out + _start_notes(context, spec, res)


def _start_notes(context, spec, res, selected=None):
    """Placement warnings shared by a rebuilt shape and a committed drag candidate."""
    if selected is not None:
        res = dict(res, **{key: {n: value for n, value in res.get(key, {}).items() if n in selected}
                          for key in ('in_body', 'closures', 'overlaps', 'split', 'over_center')})
    out = []
    obs = PLV.objects(spec)
    from . import diagnose as DG
    # Quality is inspected only by the explicit Diagnose button (user 2026-11-24).
    # Keep closure-setting failures and all shape-generation decisions below.
    for name, ob in obs.items():
        if selected is None or name in selected:
            DG.clear(ob, 'placement')
    # a band's closure (user 2026-11-03, DECISIONS cloth-sim-closure-over-2026-11-02): with nothing saying which end
    # is on top it is laid as before, its ends apart, and they cross when sewn
    for name, (top, _by, sid) in sorted(res.get('closures', {}).items()):
        if top is None:
            out.append(tx("{0}: which end of its closure goes on top is not set (AC9 Piece's Ends: Left on Top or "
                          "Right on Top): its ends may cross when sewn", name))
    # left / right guides that overlap (user 2026-12-16, DECISIONS cloth-sim-mirror-guide-split-2026-12-16): one line
    # each, cut at the center (dress._own_side) or, guides not a mirrored pair near vertical, left as laid
    if res.get('split'):
        out.append(tx("The left and right guides overlap, so the pieces were cut at the center ({0} pieces)",
                      len(res['split'])))
    if res.get('over_center'):
        out.append(tx("Left and right pieces overlap. Adjust the guides' radius or position: {0}",
                      ', '.join(sorted(res['over_center']))))
    # nothing moves a piece off another it overlaps (user 2026-10-25, DECISIONS cloth-sim-no-auto-placement-2026-10-25):
    # it starts through it or hidden under it, said and red; Move Outside moves the one selected off
    return out


class AC9_OT_SimDetectGuides(bpy.types.Operator):
    """Make the six guides found on the Body again (torso, neck, arms, legs), hand edits of them dropped; the guides you
    added stay as they are. The avatar must stand upright, facing -Y"""
    bl_idname = "ac9_cloth_sim.detect_guides"
    bl_label = "Rebuild Auto Guides"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        ob = context.scene.ac9_cloth_sim.body
        if ob is None:
            cls.poll_message_set(tx("Choose the body first (Body)"))
            return False
        if ob.type != 'MESH':
            cls.poll_message_set(tx("The body is not a mesh"))
            return False
        if store.get(context)[0] is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        return True

    def execute(self, context):
        try:
            level, msg = detect(context, context.scene.ac9_cloth_sim.body)
        except MSG.MessageError as exc:
            self.report({'ERROR'}, exc.message)
            return {'CANCELLED'}
        except Exception as exc:
            self.report({'ERROR'}, MSG.message("Could not find the body's levels (upright, facing -Y?): {0}", exc))
            return {'CANCELLED'}
        self.report({level}, msg)
        return {'FINISHED'}


# The body keeps the guides last found or edited on it (user 2026-11-28 b-2): a garment started on it takes a copy
# instead of finding them again, so a body whose guides were corrected by hand does not need the same correction for
# every garment. The garment still reads only its own spec['guides'] (nothing that places or simulates reads the
# body's); the body's are a default for the next garment. Garments already there are never changed from here.
BODY_GUIDES = 'ac9_guides'      # on the body object, JSON {'guides', 'body', 'key'}; a file without it is left as is


def body_info(ob, m, center=None):
    """The spec['body'] entry for guides found on body `ob` with the levels `m` (body_axes.guides). `center`: world mm
    (x, y) of the body's center plane, kept apart from the torso guide so the pairs keep mirroring about the body once
    the torso guide is removed or moved (user 2026-12-11)."""
    out = {'object': ob.name, 'z_crotch': m['z_crotch'], 'z_armpit': m['z_armpit'],
           'z_neck': m['z_neck'], 'torso_half_width_armpit': m['torso_half_width_armpit']}
    if center is not None:
        out['center'] = [round(float(center[0]), 3), round(float(center[1]), 3)]
    return out


def body_center(co):
    """World mm (x, y) of a body with no torso guide (not a person standing): the middle of its box."""
    if not len(co):
        return [0.0, 0.0]
    return [round(float(0.5 * (co[:, i].min() + co[:, i].max())), 3) for i in (0, 1)]


def body_key(co):
    """What the body's guides were made on: the vertex count, the mean, the low and high corners of the evaluated body
    in world mm. A body moved, scaled, posed or reshaped since gives another key, and its kept guides are not copied
    (they are world mm, made on the old shape)."""
    if not len(co):
        return [0]
    return [int(len(co))] + [round(float(x), 1) for x in (*co.mean(axis=0), *co.min(axis=0), *co.max(axis=0))]


def _same_key(a, b, tol=0.5):
    return (isinstance(a, list) and isinstance(b, list) and len(a) == len(b) and a[:1] == b[:1]
            and all(abs(float(x) - float(y)) <= tol for x, y in zip(a[1:], b[1:])))


def remember(ob, guides, info, co):
    """Keep `guides` (spec form) as body `ob`'s default, with the key of its shape `co`. False when the body cannot be
    written (linked from another file): the garment has them all the same."""
    try:
        ob[BODY_GUIDES] = json.dumps({'guides': guides, 'body': dict(info, object=ob.name), 'key': body_key(co)})
        return True
    except (AttributeError, TypeError, RuntimeError):
        return False


def keep_on_body(guides):
    """What a body keeps of a garment's guides as its default: the six found on it and those made along its bones (a
    guide added at the 3D cursor is the garment's own, not the body's)."""
    return {k: g for k, g in (guides or {}).items() if GK.attached(k, g)}


def remember_body_default(context, spec):
    """The garment's guides kept on the body set, when they are that body's (not guides of another body carried over):
    after a guide is added along its bones, removed, or corrected by hand (Edit Guides' Done)."""
    body = context.scene.ac9_cloth_sim.body
    if spec is None or body is None or body.type != 'MESH' or not GK.auto(spec.get('guides')):
        return False
    if (spec.get('body') or {}).get('no_auto'):
        return False            # some of the six removed on this garment: the body keeps its own
    if (spec.get('body') or {}).get('object') != body.name:
        return False
    return remember(body, keep_on_body(spec['guides']), spec.get('body') or {}, body_arrays(context, body)[0])


def kept(ob, co):
    """The guides body `ob` keeps, as {'guides', 'body'}, when made on its present shape `co`; None otherwise."""
    raw = ob.get(BODY_GUIDES) if ob is not None else None
    if not raw:
        return None
    try:
        d = json.loads(raw)
    except (TypeError, ValueError):
        return None
    if not d.get('guides') or not _same_key(d.get('key'), body_key(co)):
        return None
    return {'guides': d['guides'], 'body': dict(d.get('body') or {}, object=ob.name)}


def detect(context, ob, reuse=False):
    """The six guides found on body `ob` written to the garment, its placed objects made again on them. Returns (report
    level, message); raises when the body's levels are not found. Rebuild Auto Guides and the automatic first
    detection (auto_guides) are this one function. `reuse`: take the body's kept guides when made on its present shape
    (the automatic one); Rebuild always finds them again and makes them the body's default. The guides a person added
    stay as they are (measured once, user 2026-12-11); a garment whose six were removed has them back."""
    co, tri = body_arrays(context, ob)
    got = kept(ob, co) if reuse else None
    spec = S.loads(S.dumps(sync(context)))
    # only the six found on the body are found again: the guides a person added stay as they are, the garment's own
    # over the body's default of the same name
    mine = GK.custom(spec.get('guides'))
    body_added = GK.custom(got['guides']) if got is not None else {}
    notes = []
    if got is not None and GK.auto(got['guides']):
        auto_g, spec['body'] = GK.auto(got['guides']), got['body']
        added = {**body_added, **mine}
    else:
        added = {**body_added, **mine}
        try:
            found, m = BA.guides(BA.Body(co, tri))
            auto_g = BA.to_json(found)
            spec['body'] = body_info(ob, m, center=auto_g['torso']['o'][:2])
        except Exception:
            # not a person standing (a dog, a body of another shape, user 2026-12-10): the guides added on it stay
            if not any(GK.attached(k, g) for k, g in added.items()):
                raise MSG.MessageError("No standing person found on the body (upright, facing -Y?): add guides on it "
                                       "with Add from 2 Points")
            auto_g = {}
            spec['body'] = {'object': ob.name, 'center': body_center(co)}
            notes.append(MSG.message("No standing person found on the body: the added guides were kept"))
        got = None
    gd = list(auto_g)
    spec['guides'] = {**auto_g, **added}
    if got is None:
        remember(ob, keep_on_body(spec['guides']), spec['body'], co)
    store.put(context, spec)
    # the placed objects were made on the old guides: made again on the new ones at once, moved by their moves
    # (the spec keeps them). Before, they were only removed and a button made them again: a placed piece without
    # its object could not be clicked in 3D (user 2026-11-20: the button went, this is what it still did)
    PLV.leave_edit(context)
    objs = PLV.objects(spec)
    old = sorted({o.name for o in objs.values()})
    had = sorted(objs)
    PLV.remove(list(objs), spec)
    PLV.forget(spec)                # shapes a Dress kept were made on the old guides too
    if had:
        notes += remake_missing(context, spec, had)
    overlay.invalidate()
    if not gd:
        head = MSG.message("{0} added guides kept", len(added))
    else:
        head = ((MSG.message("{0} guides kept on the body: ", len(gd)) if got is not None
                 else MSG.message("{0} guides: ", len(gd))) + ", ".join(gd)
                + (MSG.message("; {0} added guides kept", len(added)) if added else ""))
    return ('WARNING' if notes else 'INFO',
            head
            + (MSG.message("; {0} placed objects made again on the new guides, with their moves", len(old)) if old else "")
            + MSG.join("", (MSG.message("; ") + x for x in notes)))


def guide_state(context, spec):
    """What the Body panel says of the garment's guides: 'none' (no body or no garment), 'missing' (a body, no guides),
    'other' (found on another body than the one set), 'ok'."""
    ob = context.scene.ac9_cloth_sim.body
    if spec is None or ob is None:
        return 'none'
    gs = spec.get('guides')
    # the six found on the body; of the guides a person added, those on the body count when there are no six (a dog);
    # with the six removed on purpose (no_auto, user 2026-12-11) any guide left counts
    no_auto = (spec.get('body') or {}).get('no_auto')
    if not GK.auto(gs) and not (no_auto and gs) and not any(GK.attached(k, g) for k, g in GK.custom(gs).items()):
        return 'missing'
    found_on = (spec.get('body') or {}).get('object')
    return 'other' if found_on and found_on != ob.name else 'ok'


def auto_guides(context):
    """Find the guides without a press once a garment and a body are both there (user 2026-11-28: either can come
    first). Only a garment with no placed piece: placed pieces sit on the guides they were placed on, so a garment
    with some keeps its guides and the Body panel offers Detect (user 2026-11-28 b-3). A body changed for another
    finds them again on it under the same rule. Returns the message, or '' when nothing was done. Never raises: a body
    whose levels are not found leaves the Body panel's line and button."""
    try:
        spec = store.get(context)[0]
        ob = context.scene.ac9_cloth_sim.body
        # placed round one of the body's six or laid flat: kept; a bag's pieces round a guide of its own do not stop it
        if spec is None or ob is None or ob.type != 'MESH' or any(
                GK.is_auto(p.get('guide')) or S.is_flat(p) for p in (spec.get('placement') or {}).values()):
            return ''
        if guide_state(context, spec) not in ('missing', 'other'):
            return ''
        if (spec.get('body') or {}).get('no_auto') and (spec.get('body') or {}).get('object') == ob.name:
            return ''           # the six removed on purpose on this body: only Rebuild Auto Guides brings them back
        return detect(context, ob, reuse=True)[1]
    except Exception as exc:
        print("AC9 Cloth Sim: guides not found automatically:", exc)    # i18n-skip: console only
        return ''


def garment_started(context):
    """A garment just made or read in (New Garment, the imports, From Mesh): the scene's units to the preferred one
    when still the default, and the guides when a body is set. One call for every way a garment starts."""
    U.set_preferred_if_default(context)
    msg = auto_guides(context)
    if msg:
        MSG.set_status(context.scene.ac9_cloth_sim, msg)


def remake_missing(context, spec, names):
    """The placed objects of the pieces `names` made when they have none (the guides found again removed them): on a
    garment not simulated every placed piece's object, as the sims start from them; on a dressed garment only these
    (the pieces put back to placed, hidden on it). Report lines (empty when made)."""
    from . import dress as D
    sp = store.get(context)[0]
    g = D.garment(sp)
    lines = []
    try:
        with PB.operation(context) as preparation:
            if not D.has_result(g):
                # its errors only: the count it made is said by the caller
                show_placed(context, placed_only=True, preparation=preparation,
                            report=lambda level, m: lines.append(m) if 'ERROR' in level else None)
                return [tx("placed objects not made ({0}): place the pieces again", m) for m in lines]
            res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True,
                            preparation=preparation)
            PLV.build(context, sp, res['pat'], res['tris'], res['X'], res['pairs'], only=set(names))
            D.sync_hidden(g, sp)
    except ValueError as exc:
        return [tx("placed objects not made ({0}): place the pieces again", exc)]
    return []


def split_worn(spec, names):
    """(the names Place may place, sorted names on the dressed garment now) -- a piece being worn is placed again only
    after Back to Adjusted Shape (user 2026-11-17)."""
    from . import control_basis as CB
    states = CB.contexts(bpy.context, spec)
    worn = {n for n in names if states.get(n, {}).get('basis') in (CB.RESULT, CB.UNKNOWN)}
    return [n for n in names if n not in worn], sorted(worn)


def _surface_name(name):
    """What a flat piece lies on, for the header and the report: the ground in the user's language, an object's or a
    guide's name as it is (a name that is also a word of the dictionary was translated; Fable 2026-12-11 A-10)."""
    return tx(GROUND) if name == GROUND else name


class AC9_OT_SimPlace(bpy.types.Operator):
    """Place the selected pieces: press on a guide round the avatar, drag to slide them round and along it, release to keep. Several pieces go side by side"""
    bl_idname = "ac9_cloth_sim.place"
    bl_label = "Place"
    bl_options = {'REGISTER', 'UNDO'}

    # started by the Place tool's drag (toolbar.AC9_OT_SimPlacePress): the press already moved past the drag
    # threshold, so its release places; a release where it was pressed is not a click here
    dragged: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})
    # started on the press itself (user 2026-11-30, plan B): the outline shows at once; a release within the drag
    # threshold of the press places nothing and keeps the selection, a release beyond it places
    from_press: BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        # the 3D view's own region only: started from the sidebar its clicks were read in the sidebar's region and
        # never met a guide (the Placement panel's Place button switches to the Place tool, user 2026-10-15)
        spec = store.get(context)[0]
        # no guide needed: off the guides the pieces are laid flat (user 2026-11-10)
        return (context.area is not None and context.area.type == 'VIEW_3D' and context.region is not None
                and context.region.type == 'WINDOW' and spec is not None and bool(selected_pieces(context)))

    def _hit(self, context, mx, my, snap=True):
        """(guide, theta, h, t, center line name or None): the nearest guide wall under the cursor; on the torso or
        neck the center front / back holds it when near on screen. The guides' named points no longer take it (user
        2026-10-15: spread along the limbs by fixed fractions, not from the body). Off the guides (user 2026-11-10):
        (FLAT, frame, where, t, None) -- laid flat on the face under the cursor, else on the ground (flat_hit), where
        the pieces' center holds on X = the pair's mirror plane and Y = 0 (_snap_ground). Which of the two a drag is is
        fixed when it is pressed (self.kind), so a press on a guide never jumps to a face. Ctrl held (self.ctrl): no
        snapping (user 2026-11-11, as Edit Pieces' drag)."""
        region, rv3d = context.region, context.region_data
        o = np.array(region_2d_to_origin_3d(region, rv3d, (mx, my))) * 1000.0
        d = np.array(region_2d_to_vector_3d(region, rv3d, (mx, my)))
        snap = snap and not self.ctrl
        if self.kind == 'flat':
            face_guide = getattr(self, '_drag_face_guide', None)
            if face_guide is not None:
                # begun on a guide's face: held to that guide's faces, never off onto the floor (user 2026-12-11:
                # a drag begun on a guide stays on it), the faces of the box changed as it goes round
                h = flat_hit(context, mx, my, only_guide=face_guide)
                return self._snap_ground(region, rv3d, h) if snap else h
            # pieces already laid flat keep the ground they may lie on (laid there before the avatar came)
            h = flat_hit(context, mx, my, ground=True if getattr(self, 'move_flat', False) else None)
            return self._snap_ground(region, rv3d, h) if snap else h
        guides = TB.placement_guides(context, getattr(self, 'spec', {'guides': self.guides}))
        guide = self.rel_guide or getattr(self, '_drag_guide', None)
        if guide is not None and guide not in guides:
            return None
        if guide is not None:             # the guide chosen for this gesture, including a fresh placement
            g = guides[guide]
            h = self._turn_hit(region, rv3d, guide, g, mx, my) if (
                getattr(self, 'pressed', False) and self.kind == 'guide') else None
            if h is None:
                h = BA.ray_hit({guide: g}, o, d, far=getattr(self, "inside", False))
            if h is None:
                # off the cylinder (a piece standing out from it, or the cursor beside it): the spot on it nearest
                # the ray, so a placed piece slides wherever it is held (user 2026-11-17)
                n = BA.ray_nearest(g, o, d)
                if n is None:
                    return None
                h = (guide, *n)
            if self.rel_guide is not None:
                return (self._slide_center(region, rv3d, h) if snap else None) or (*h, None)
        else:
            h = BA.ray_hit(guides, o, d, far=getattr(self, "inside", False)) if guides else None
            if h is not None and self.kind is None:
                from .core import guide_shape as GS
                fh = GS.ray_face(guides, o, d, bool(getattr(self, "inside", False)))
                if fh is not None and fh[3] < h[3]:
                    h = None        # a guide's face in front of the wall (a box before the torso): laid flat on it
        if h is None:
            if self.kind is not None:
                return None
            h = flat_hit(context, mx, my)
            return self._snap_ground(region, rv3d, h) if snap else h
        if snap and h[0] in guides:
            # the guide's four lines (theta 90 / -90 / 0 / 180 in its frame: on the torso and neck the center front and
            # back) hold the click when near on screen (every guide, user 2026-12-10; the torso and neck's center
            # lines only before)
            g = guides[h[0]]
            hx = location_3d_to_region_2d(region, rv3d, Vector(BA.point(g, h[1], h[2]) * MM))
            line = snap_line(region, rv3d, h[0], g, h[1], h[2], hx, inside=bool(getattr(self, 'inside', False)))
            if line is not None:
                return (h[0], line[0], h[2], h[3], line[1])
        return (*h, None)

    def _turn_hit(self, region, rv3d, name, g, mx, my):
        """Held on a cylinder: (name, theta, h, t) from how far the mouse moved since the press -- along the guide's
        axis on screen its height, across it the turn round -- not from where the ray meets the wall (user 2026-12-11:
        near a thin arm's edges the angle under the cursor jumped, the pieces went where they were not wanted). None
        where the screen cannot tell the two apart (looking down the axis): the ray as before."""
        t = getattr(self, '_turn', None)
        if t is None or t.get('guide') != name:
            t = self._turn = dict(turn_frame(region, rv3d, name, g, self.press_xy, bool(getattr(self, 'inside', False)))
                                  or {}, guide=name)
        if 'inv' not in t:
            return None
        dh, dth = t['inv'] @ np.array([mx - t['xy'][0], my - t['xy'][1]], float)
        lo, hi = sorted((float(g['h0']), float(g['h1'])))
        return (name, t['th'] + float(dth), min(max(t['h'] + float(dh), lo), hi), t['t'])

    def _slide_center(self, region, rv3d, h):
        """Sliding placed pieces on the torso or neck: the pressed piece held on the center front / back when it comes
        near it on screen, as a press on the guide is (user 2026-11-04). The hit returned moves it exactly there."""
        guides = getattr(self, 'guides', None) or {}
        if not self.rel or self.press is None or h[0] not in guides:
            return None
        lead = self.drag_piece if self.drag_piece in self.rel else next(iter(self.rel))
        p = self.rel[lead]
        th = float(p['theta']) + h[1] - self.press[1]
        hh = float(p['h']) + h[2] - self.press[2]
        g = guides[h[0]]
        at = location_3d_to_region_2d(region, rv3d, Vector(BA.point(g, th, hh) * MM))
        line = snap_line(region, rv3d, h[0], g, th, hh, at, inside=bool(getattr(self, 'inside', False)))
        if line is None:
            return None
        return (h[0], self.press[1] + line[0] - float(p['theta']), h[2], h[3], line[1])

    def _ground_ref(self, frame):
        """World mm of the point that holds on the center lines for this ground frame: the pressed piece's anchor
        moved with it (moving), else the row's center (placing: flat_row centers the row on the frame's origin)."""
        if self.rel is None:
            return np.asarray(frame['o'], float)
        lead = self.drag_piece if self.drag_piece in self.rel else next(iter(self.rel))
        return np.asarray(move_flat(self.rel[lead], self.press[1], frame)['flat']['o'], float)

    def _snap_ground(self, region, rv3d, h):
        """A hit on the ground with the pieces' center held on X = the pair's mirror plane (center_x: the torso guide's
        x, 0 with no body) and on Y = 0 when near on screen (CENTER_PX), as the center front holds a press on the torso
        (user 2026-11-11). A left / right pair is held on Y only: on X its two sides would lie on each other. Only the
        ground (faces of meshes: not yet). The hit's label says which ('X = 0', 'Y = 0', 'X = 0, Y = 0')."""
        if h is not None and h[0] == S.FLAT and len(h) > 5 and h[5] is not None:
            return self._snap_face(region, rv3d, h)
        if h is None or h[0] != S.FLAT or h[2] != GROUND:
            return h
        frame = h[1]
        ref = self._ground_ref(frame)
        at = location_3d_to_region_2d(region, rv3d, Vector(ref * MM))
        if at is None:
            return h
        names = list(self.rel) if self.rel is not None else list(self.anchors)
        # a pair is not held on its own mirror plane (its two sides would lie on each other): x for left / right, y
        # for front / back
        held = {S.axis_of(S.pair_plane(self.spec, a)) for a, b in S.placement_pairs(self.spec)
                if a in names or b in names}
        shift = np.zeros(3)
        labels = []
        for k, (axis, value, label) in enumerate(((0, S.center_x(self.spec), 'X = 0'), (1, 0.0, 'Y = 0'))):
            if axis in held:
                continue
            q = ref.copy()
            q[axis] = value
            xy = location_3d_to_region_2d(region, rv3d, Vector(q * MM))
            if xy is not None and (xy - at).length <= CENTER_PX:
                shift[axis] = value - ref[axis]
                labels.append(label)
        if not labels:
            return h
        f = dict(frame, o=[round(float(v), 3) for v in np.asarray(frame['o'], float) + shift])
        self.snap_at = ref + shift
        return (h[0], f, h[2], h[3], ', '.join(labels))

    def _fill(self, context):
        """World m triangles of what the pieces go on now: the guide face hit, or the guide's wall on the side they go
        (the near side, Inside the far one), from this view's eye."""
        from .core import guide_shape as GS
        h = self.hit
        if h is None:
            return []
        if h[0] == S.FLAT:
            return [tuple(p * MM) for p in GS.face_tris(h[5])] if len(h) > 5 and h[5] is not None else []
        g = (self.guides or {}).get(h[0])
        if g is None or GS.is_box(g):
            return []
        ev = overlay.view_eye(context)
        if ev is None:
            return []
        rng = GS.visible_range(g, np.asarray(ev[0], float) * (1000.0 if ev[1] else 1.0), ev[1])
        return [tuple(p * MM) for p in GS.wall_tris(g, GS.angle_spans(rng, bool(getattr(self, 'inside', False))))]

    def _fix_kind(self):
        """The drag's kind fixed by what it began on: round a guide, or flat -- on a guide's face (then held to that
        guide's faces), on a surface or on the ground."""
        flat = self.hit[0] == S.FLAT
        self.kind = 'flat' if flat else 'guide'
        self._drag_guide = None if flat else self.hit[0]
        on_face = flat and len(self.hit) > 5 and self.hit[5] is not None
        self._drag_face_guide = self.hit[2] if on_face else None
        self._turn = None                # measured again from this press (_turn_hit)

    def _snap_face(self, region, rv3d, h):
        """A hit on a guide's face (a box's, a cylinder's end) with the pieces' center held on the face's two center
        lines when near on screen (CENTER_PX), as on the ground (user 2026-12-11: a box snaps to its faces' centers).
        The face is guide_shape.faces' (kind, center, normal, u, half u, v, half v, ...), world mm."""
        frame, face = h[1], h[5]
        ref = self._ground_ref(frame)
        at = location_3d_to_region_2d(region, rv3d, Vector(ref * MM))
        if at is None:
            return h
        c = np.asarray(face[1], float)
        shift = np.zeros(3)
        n = 0
        lines = []
        # held across u: on the center line that runs along v (drawn), and the other way round
        for axis, along in ((face[3], (face[5], face[6])), (face[5], (face[3], face[4]))):
            axis = np.asarray(axis, float)
            q = ref - axis * float(np.dot(ref - c, axis))          # onto the center line across this axis
            xy = location_3d_to_region_2d(region, rv3d, Vector(q * MM))
            if xy is not None and (xy - at).length <= CENTER_PX:
                shift += q - ref
                n += 1
                lines.append(along)
        if not n:
            return h
        f = dict(frame, o=[round(float(v), 3) for v in np.asarray(frame['o'], float) + shift])
        self.snap_at = ref + shift
        self.snap_lines = lines           # only the center lines it is held on (user 2026-12-11: not always a cross)
        label = tx("center of the face") if n == 2 else tx("center line of the face")
        return (h[0], f, h[2], h[3], label, face)

    def _placements(self, hit):
        """Per selected piece: its own (theta, h). Several pieces are put side by side round the guide in their
        left-to-right layout order, GAP apart, the row centered on the click, each piece's center at the click height.
        (Keeping the layout distances failed: a BOM's 2D layout is not arranged like the body, and pieces a meter
        apart in the layout went round an arm guide twice.)"""
        if hit[0] == S.FLAT:
            if self.rel is not None:
                return {pc: move_flat(p, self.press[1], hit[1]) for pc, p in self.rel.items()}
            old = self.spec.get('placement', {})
            return flat_row(hit[1], self.anchors, {pc: self.outlines[pc].B for pc in self.anchors}, old)
        name, th0, h0 = hit[0], hit[1], hit[2]
        if self.rel is not None:
            # placed pieces pressed on: moved by how far the cursor went round and along the guide since the press,
            # not put under it (user 2026-11-01, DECISIONS cloth-sim-collar-flip-2026-11-01)
            dth, dh = th0 - self.press[1], h0 - self.press[2]
            return {pc: dict({k: v for k, v in p.items() if k != 'pose'},
                             theta=round(float(p['theta']) + dth, 3), h=round(float(p['h']) + dh, 3))
                    for pc, p in self.rel.items()}
        order = sorted(self.anchors, key=lambda pc: self.anchors[pc][0])
        widths = [float(np.ptp(self.outlines[pc].B[:, 0])) for pc in order]
        total = sum(widths) + GAP * (len(order) - 1)
        # round the radius they are wrapped at (wider than the guide when the pieces round an arm or leg do not fit
        # round it, overlay.wrap_radii), so the row is drawn and dressed side by side
        rad = overlay.wrap_radii(self.spec, self.outlines, {pc: {'guide': name} for pc in order})
        r = max(rad.get(pc, self.guides[name]['r']) for pc in order)
        x = -0.5 * total
        out = {}
        for pc, w in zip(order, widths):
            cx = x + 0.5 * w
            # placed again: a tilted piece stays tilted (its Tilt is the piece's, not the press's), and a Ring Size set
            # by hand stays (Auto is measured again where it is released)
            old = self.spec.get('placement', {}).get(pc, {})
            # inside, the row goes round the other way (seen from inside it reads left to right)
            th = th0 + np.degrees(cx / r) * (-1.0 if self.inside else 1.0)
            out[pc] = with_tilt({'guide': name, 'theta': round(th, 3), 'h': round(h0, 3),
                                 'anchor': np.round(self.anchors[pc], 3).tolist(),
                                 **({'ring': old['ring']} if old.get('ring') else {}),
                                 **({'inside': True} if self.inside else {})},
                                old.get('tilt', 0.0))
            x += w + GAP
        return out

    def _draw(self, context, width=3.0, alpha=1.0):
        """The fill, the snap mark and the pieces' outlines (place_preview draws the hover's with this too, thinner)."""
        try:
            sh = gpu.shader.from_builtin('POLYLINE_UNIFORM_COLOR')
            gpu.state.blend_set('ALPHA')
            gpu.state.depth_test_set('NONE')
            sh.bind()
            sh.uniform_float('viewportSize', (context.region.width, context.region.height))
            if self.hit is not None:
                sh.uniform_float('lineWidth', 3.0)
                sh.uniform_float('color', (1.0, 0.85, 0.2, 0.9))
                fill = self._fill(context)
                if fill:
                    # what the pieces go on, lightly filled (user 2026-12-11: in place of the guide's lines in yellow)
                    sp = gpu.shader.from_builtin('UNIFORM_COLOR')
                    sp.bind()
                    from . import pre_click
                    sp.uniform_float('color', pre_click.FACE_FILL)
                    batch_for_shader(sp, 'TRIS', {'pos': fill}).draw(sp)
                    sh.bind()
                sh.uniform_float('lineWidth', 3.0)
                sh.uniform_float('color', (0.3, 1.0, 0.5, 1.0))
                if self.hit[4] and self.hit[0] == S.FLAT and len(self.hit) > 5 and self.hit[5] is not None:
                    # held on a guide face's center lines: those lines and a white dot where they cross
                    fc = self.hit[5]
                    c = self.snap_at * MM
                    L = []
                    for ax, hl in (getattr(self, 'snap_lines', None) or ((fc[3], fc[4]), (fc[5], fc[6]))):
                        a = np.asarray(ax, float) * hl * MM
                        L += [tuple(c - a), tuple(c + a)]
                    sh.uniform_float('lineWidth', 1.5)
                    sh.uniform_float('color', (1.0, 1.0, 1.0, 0.6))
                    batch_for_shader(sh, 'LINES', {'pos': L}).draw(sh)
                    sp = gpu.shader.from_builtin('UNIFORM_COLOR')
                    sp.bind()
                    sp.uniform_float('color', (1.0, 1.0, 1.0, 1.0))
                    gpu.state.point_size_set(16.0)
                    batch_for_shader(sp, 'POINTS', {'pos': [tuple(c)]}).draw(sp)
                    gpu.state.point_size_set(1.0)
                    sh.bind()
                    sh.uniform_float('lineWidth', 3.0)
                    sh.uniform_float('color', (0.3, 1.0, 0.5, 1.0))
                elif self.hit[4] and self.hit[0] == S.FLAT:
                    # held on the ground's center lines: the lines along the ground and a white dot at the center
                    c = self.snap_at * MM
                    L = []
                    if 'X' in self.hit[4]:
                        L += [(c[0], c[1] - 1.0, 0.0), (c[0], c[1] + 1.0, 0.0)]
                    if 'Y' in self.hit[4]:
                        L += [(c[0] - 1.0, c[1], 0.0), (c[0] + 1.0, c[1], 0.0)]
                    sh.uniform_float('lineWidth', 1.5)
                    sh.uniform_float('color', (1.0, 1.0, 1.0, 0.6))
                    batch_for_shader(sh, 'LINES', {'pos': L}).draw(sh)
                    sp = gpu.shader.from_builtin('UNIFORM_COLOR')
                    sp.bind()
                    sp.uniform_float('color', (1.0, 1.0, 1.0, 1.0))
                    gpu.state.point_size_set(16.0)
                    batch_for_shader(sp, 'POINTS', {'pos': [tuple(c)]}).draw(sp)
                    gpu.state.point_size_set(1.0)
                    sh.bind()
                    sh.uniform_float('lineWidth', 3.0)
                    sh.uniform_float('color', (0.3, 1.0, 0.5, 1.0))
                elif self.hit[4]:
                    sp = gpu.shader.from_builtin('UNIFORM_COLOR')
                    sp.bind()
                    sp.uniform_float('color', (1.0, 1.0, 1.0, 1.0))
                    gpu.state.point_size_set(16.0)
                    w = BA.point(self.guides[self.hit[0]], self.hit[1], self.hit[2]) * MM
                    batch_for_shader(sp, 'POINTS', {'pos': [tuple(w)]}).draw(sp)
                    gpu.state.point_size_set(1.0)
                    sh.bind()
                sh.uniform_float('lineWidth', width)
                sh.uniform_float('color', (0.3, 1.0, 0.5, alpha))
                for pts in (getattr(self, '_candidate', None) or {}).get('lines', {}).values():
                    batch_for_shader(sh, 'LINES', {'pos': pts}).draw(sh)
            gpu.state.blend_set('NONE')
        except Exception:
            pass

    def invoke(self, context, event):
        if TB._first['on'] and TB._first['event'] is not None:
            # started from Python (the Place tool's drag): the window's event is where the mouse is now, the press
            # it began with is where the pieces are taken from
            event = TB._first['event']
        if TB.in_pattern_view(context):
            # the pattern view's grid is no floor: pieces are placed in the 3D view only (user 2026-12-01)
            self.report({'WARNING'}, MSG.message(TB.PATTERN_VIEW_NOTE))
            return {'CANCELLED'}
        sync(context)
        self.spec, self.outlines = store.get(context)
        self._source_owner = store.edit_owner(context)
        self._candidate_key, self._candidate = None, {}
        self._candidate_cache = {}
        self.guides = self.spec.get('guides') or {}
        self.kind = None                  # 'guide' / 'flat' once pressed (a drag stays the kind it was pressed as)
        # Inside (the tool's setting, user 2026-12-11): on the inside of a guide, face in -- a lining
        self.inside = bool(context.scene.ac9_cloth_sim.place_inside)
        self.move_flat = False            # moving pieces already laid flat: the ground stays (ground_allowed)
        self._drag_guide = None          # a new gesture may choose a new guide; the held gesture may not
        self._drag_face_guide = None     # the same for a guide's faces
        self.ctrl = event.ctrl            # held: no snapping to the center lines
        self.snap_at = None               # world mm of the center held on the ground's center lines (drawn)
        selected = selected_pieces(context)
        self._selection = tuple(selected)
        self._selection_lead = SEL.lead(context)
        # Only editable placement participants may provide a slide reference; a selected result is a destination.
        selected, worn = split_worn(self.spec, selected)
        TB._skipped_worn[:] = worn
        if not selected:
            return {'CANCELLED'}
        tg = press_target(context, self.spec, selected, event.mouse_region_x, event.mouse_region_y)
        self.drag_piece, self.touched, selected, sel = tg['piece'], tg['touched'], tg['selected'], tg['sel']
        self.press_xy = (event.mouse_region_x, event.mouse_region_y)
        self._gesture = dict(xy=self.press_xy, t=time.perf_counter(), moves=0, far=0.0,
                             tablet=bool(getattr(event, 'is_tablet', False)))
        if tg['on_selected']:
            PLV.clear_control_hints()
        self.anchors = {pc: piece_anchor(self.outlines[pc]) for pc in sel}
        # while it moves only the outline is drawn: the search of the body for every vertex is left to the release
        # (it was most of each mouse move, and grew with a finer mesh and a denser avatar)
        self._in_body = False
        from . import place_candidate as PC
        participants = with_pairs(self.spec, sel)
        self._operation = dict(spec=self.spec, selected=participants, owner=self._source_owner,
                               bindings=PC._bindings(context, self.spec, participants))
        # pressed on a placed piece: the selected pieces placed on its guide move from where they are (user
        # 2026-11-01); pressed elsewhere, the pieces go under the cursor as before
        pl = self.spec.get('placement', {})
        self.rel, self.rel_guide, self.press = None, None, None
        g0 = pl.get(self.drag_piece, {}).get('guide') if self.drag_piece else None
        if self.drag_piece and S.is_flat(pl.get(self.drag_piece)):
            # a flat piece pressed on: the selected flat pieces move with the cursor over what is behind them
            self.kind = 'flat'
            self.move_flat = True
            # where it was pressed, not held on a center line: the move is measured from it
            self.press = self._hit(context, event.mouse_region_x, event.mouse_region_y, snap=False)
            if self.press is not None:
                self.rel = {pc: pl[pc] for pc in sel if S.is_flat(pl.get(pc))}
                if len(self.press) > 5 and self.press[5] is not None:
                    self._drag_face_guide = self.press[2]      # on a guide's face: moved over that guide's faces
            else:
                self.kind, self.move_flat = None, False
        elif g0 in self.guides:
            self.rel_guide = g0
            self.inside = S.inside(pl.get(self.drag_piece))      # slid on the side of the wall it is on
            self.press = self._hit(context, event.mouse_region_x, event.mouse_region_y, snap=False)
            if self.press is not None:
                self.rel = {pc: pl[pc] for pc in sel if pc in pl and pl[pc]['guide'] == g0}
            else:
                self.rel_guide = None
        if self.drag_piece and self.rel is None and self.dragged:
            # No valid placement reference (its guide gone, as with the body hidden): cancel without switching to an
            # unrelated free-move gesture, said in one line
            self.report({'WARNING'}, MSG.message("Place: this placed piece cannot be moved here (is the body hidden?)"))
            return {'CANCELLED'}
        self._follow = self._base = self._base_lines = None
        if self.rel:
            # placed pieces moved from where they are: their objects go with the mouse and nothing is made until the
            # release. What a new placing drops (a pose, a fold: is_moved) would hide where they land, so those are
            # outlined too, from the one shape made at the press
            from . import held_move as HM
            follow = HM.Follow(self.spec, list(self.rel))
            if follow.objects:
                self._follow = follow
                self._outlined = any(PLV.is_moved(row[0]) for row in follow.objects)
        self.hit = self._hit(context, event.mouse_region_x, event.mouse_region_y)
        self.pressed = False
        self.mouse = (event.mouse_region_x, event.mouse_region_y)
        from . import pre_click
        pre_click.clear(context)          # the hover's preview: this drag's own drawing takes over
        self._handle = bpy.types.SpaceView3D.draw_handler_add(self._draw, (context,), 'WINDOW', 'POST_VIEW')
        try:
            self._status(context)
        except Exception as exc:
            self._finish(context)
            self.report({'ERROR'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        self.live = False             # the press fed by start_modal is the press, not one after a move
        r = TB.start_modal(self, context, event)        # the Place tool's press is the first one
        self.live = True
        return r

    def _follow_move(self, context):
        """The held pieces at the hit, moved as they are (held_move.Follow)."""
        if self.hit is None:
            return
        new = self._placements(self.hit)
        if self._outlined and self._base is None:
            self._update_candidate(context)
            self._base, self._base_lines = new, dict(self._candidate.get('lines', {}))
        if self._base_lines:
            from . import held_move as HM
            from .core import spec as S_
            twin = {k: v for a, b in S_.placement_pairs(self.spec) for k, v in ((a, b), (b, a))}
            out = {}
            for n, L in self._base_lines.items():
                lead = n if n in new else twin.get(n)
                T = HM.rigid(self.guides, self._base[lead], new[lead]) if lead in new else None
                if T is None:
                    continue
                if lead != n:
                    T = HM.reflection(self.spec, n) @ T @ HM.reflection(self.spec, n)
                out[n] = (L @ T[:3, :3].T + T[:3, 3] * MM).astype(np.float32)
            self._candidate = dict(self._candidate, lines=out)
        clicking = (not self.dragged or getattr(self, 'from_press', False)) and still_click(
            context, self.press_xy, self.mouse)
        if self.pressed and not clicking:
            self._follow.begin()
            self._follow.move(new)

    def _status(self, context):
        if getattr(self, '_follow', None) is not None:
            self._follow_move(context)
        else:
            self._update_candidate(context)
        n = len(self.rel) if self.rel is not None else len(self.anchors)
        if self.hit is None:
            txt = (tx("Place {0} piece(s): move over a guide, a surface or the ground", n) if ground_allowed(context)
                   else tx("Place {0} piece(s): move over a guide or a surface", n))
        elif self.hit[0] == S.FLAT:
            on = _surface_name(self.hit[2])
            txt = (tx("Move {0} flat piece(s) on {1}   ", n, on) if self.rel is not None
                   else tx("Lay {0} piece(s) flat on {1}   ", n, on))
            if self.hit[4]:
                txt += tx("({0})   ", self.hit[4])
        elif self.rel is not None:
            txt = tx("Move {0} placed piece(s) on {1} ({2:+.0f} deg, {3})   ", n, self.hit[0],
                     self.hit[1] - self.press[1], U.fmt(context, self.hit[2] - self.press[2], signed=True))
            if self.hit[4]:
                txt += tx("({0})   ", self.hit[4])
        else:
            where = self.hit[4] if self.hit[4] else tx("{0:.0f} deg, {1}", self.hit[1], U.fmt(context, self.hit[2]))
            txt = tx("Place {0} piece(s) on {1} ({2})   ", n, self.hit[0], where)
        # only what the drag needs (user 2026-12-11: the Tool tab's hint pushed "Ctrl: no snapping" out of sight)
        context.area.header_text_set(txt + tx("   Ctrl: no snapping") + tx("   Esc / right click: cancel"))

    def _update_candidate(self, context):
        if hasattr(self, '_selection') and tuple(SEL.pieces(context)) != self._selection:
            raise MSG.error(ValueError, 'The placement source changed; place the piece again')
        if self.hit is None:
            self._candidate_key = None
            self._candidate = {}
            return
        from . import place_candidate as PC, control_basis as CB
        if getattr(self, '_operation', None) is not None:
            PC._require_bindings(context, self._operation)
        new = self._placements(self.hit)
        key = json.dumps(new, sort_keys=True)
        # The same pointer hit can follow a body/obstacle update in another editor.
        # build's operation-local cache validates those evaluated inputs before reusing them.
        self._source_owner.require(context)
        spec = dict(self.spec, placement=dict(self.spec.get('placement', {}), **new))
        states = CB.contexts(context, spec)
        selected = {n for n in with_pairs(spec, new)
                    if states.get(n, {}).get('basis') not in (CB.RESULT, CB.UNKNOWN)}
        if any(not S.is_flat(p) for p in new.values()):
            # Re-wrapping replaces free transforms for every editable participant, including the implicit twin.
            spec['placement'] = {n: {k: v for k, v in p.items() if k != 'pose'} if n in selected else p
                                 for n, p in spec['placement'].items()}
        full, _ = S.mirror_twins(spec, sources=set(new))
        # Only the operation's editable participants acquire a new placement basis.
        spec['placement'].update({n: p for n, p in full.items() if n in selected})
        self._candidate = PC.build(context, spec, selected, cache=getattr(self, '_candidate_cache', None),
                                   in_body=getattr(self, '_in_body', True))
        self._candidate_key = key

    def cancel(self, context):
        self._finish(context)             # ended by Blender (the window closed, a file opened)

    def _finish(self, context):
        from . import held_move
        held_move.let_go(self, context)
        bpy.types.SpaceView3D.draw_handler_remove(self._handle, 'WINDOW')
        context.area.header_text_set(None)
        context.area.tag_redraw()

    def _log_extra(self):
        g = getattr(self, '_gesture', None)
        if not g:
            return None
        return dict(held_s=round(time.perf_counter() - g['t'], 3), moves=g['moves'], max_px=round(g['far'], 1),
                    from_press=getattr(self, 'from_press', False), pressed=getattr(self, 'pressed', None), tablet=g['tablet'])

    @CL.logged_end
    def modal(self, context, event):
        try:
            return self._modal(context, event)
        except Exception as exc:
            self._finish(context)
            self.report({'ERROR'}, MSG.exception_message(exc))
            return {'CANCELLED'}

    def _modal(self, context, event):
        context.area.tag_redraw()
        if event.type in {'MIDDLEMOUSE', 'WHEELUPMOUSE', 'WHEELDOWNMOUSE', 'TRACKPADPAN', 'TRACKPADZOOM'}:
            return {'PASS_THROUGH'}
        self.ctrl = event.ctrl
        if event.type in {'LEFT_CTRL', 'RIGHT_CTRL'}:   # Ctrl pressed / let go without moving: the hold comes and goes
            self.ctrl = event.value == 'PRESS'
            h = self._hit(context, *self.mouse)
            if h is not None or not self.pressed:
                self.hit = h
            self._status(context)
            return {'RUNNING_MODAL'}
        if event.type == 'MOUSEMOVE':
            self.mouse = (event.mouse_region_x, event.mouse_region_y)
            g = getattr(self, '_gesture', None)
            if g is not None:
                g['moves'] += 1
                g['far'] = max(g['far'], ((self.mouse[0] - g['xy'][0]) ** 2 + (self.mouse[1] - g['xy'][1]) ** 2) ** 0.5)
            h = self._hit(context, *self.mouse)
            if h is not None or not self.pressed:          # dragged off the guide: they stay where they were
                self.hit = h
            if self.dragged and getattr(self, 'live', False) and not self.pressed and self.hit is not None:
                # a drag begun over nothing to place on (the pattern's plane) reached a guide or a surface: from here
                self.pressed = True
                self.press_xy = self.mouse
                self._fix_kind()
            self._status(context)
            return {'RUNNING_MODAL'}
        if event.type in {'ESC', 'RIGHTMOUSE'} and event.value == 'PRESS':
            self._finish(context)
            return {'CANCELLED'}
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and not self.pressed:
            # let go with nothing pressed on (the drag never met a guide or a surface): nothing placed, and it ends
            # (it used to wait on, unseen, for a press -- Fable review 2026-11-17), said in one line
            self._finish(context)
            self.report({'WARNING'}, MSG.message("Place: nothing to place on here (look at a guide, a surface or the ground)")
                        if ground_allowed(context) else
                        MSG.message("Place: nothing to place on here (start on a guide or a surface; the floor takes pieces "
                            "only while no avatar is shown)"))
            return TB._branch_done('released_off_guide', {'CANCELLED'})
        if event.type == 'LEFTMOUSE' and event.value == 'RELEASE' and self.pressed:
            released = self._hit(context, event.mouse_region_x, event.mouse_region_y)
            if released is not None:
                self.hit = released         # its shape is made below, once
        if event.type != 'LEFTMOUSE' or self.hit is None:
            return {'RUNNING_MODAL'}
        # press: the pieces go there; held, they follow the cursor round and along the guide (this took the separate
        # Adjust's place, user 2026-10-15); release keeps them. A second press keeps them too (a release lost to
        # another window)
        if event.value == 'PRESS' and not self.pressed:
            self.pressed = True
            self.press_xy = (event.mouse_region_x, event.mouse_region_y)
            self._fix_kind()
            self._status(context)
            return {'RUNNING_MODAL'}
        if self.pressed and event.value in {'RELEASE', 'PRESS'}:
            if self.rel is not None and (not self.dragged or getattr(self, 'from_press', False)) and still_click(
                    context, self.press_xy, (event.mouse_region_x, event.mouse_region_y)):
                # pressed on a placed piece and let go without moving -- a click, or a hold (a drag that did not
                # move): nothing changes, it is selected (user 2026-11-11: a click to see the point on the pattern
                # moved it -- placed again, snapped to a center line, its hand moves and folds dropped)
                self._finish(context)
                ob = bpy.data.objects.get(self.touched[0]) if self.touched else None
                if ob is not None:
                    TB.select_object(context, ob, face_index=self.touched[1])
                return {'FINISHED'}
            from . import held_move
            held_move.let_go(self, context)
            new = self._placements(self.hit)
            # what placing again does not make: said in one line (b-1); a fold is made again below
            lost = shape_kinds(store.get(context)[0], list(new))
            from . import place_candidate as PC
            self._source_owner.require(context)
            self._in_body = True       # what starts in the body: asked once, for the shape that is kept
            self._update_candidate(context)
            spec = self._candidate['spec']
            r = PC.commit(context, self._candidate)
            from . import dress as DR
            DR.standby_wake(context)      # a run usually follows a Place: the solver starts now, not during the drag
            r += [MSG.message("{0}: {1} dropped (placed again)", n, MSG.join(', ', k)) for n, k in sorted(lost.items())]
            overlay.invalidate()
            # placed: the pieces are let go and deselected (user 2026-12-12: still orange, they looked held and the
            # next click seemed to fail); a click on one takes it up again
            SEL.deselect_all(context)
            self._finish(context)
            where = _surface_name(self.hit[2]) if self.hit[0] == S.FLAT else self.hit[0]
            self.report({'WARNING'} if r else {'INFO'},
                        MSG.message("Placed {0} piece(s) on {1}", len(new), where) + MSG.join('', (MSG.message("; ") + x for x in r)))
            return TB._branch_done('placed', {'FINISHED'})
        return {'RUNNING_MODAL'}


def still_click(context, a, b, event=None):
    """Whether a press at a and its release at b are a click, not a drag: within Blender's drag threshold (the
    tablet's for a pen)."""
    px = TB.drag_px(context, event)
    return a is not None and (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 <= px * px


GROUND = "the ground"   # where a press found nothing to lay on (translated only where shown)
LIFT_FLAT = 2.0      # mm a piece laid flat stays off the face it is laid on (never pushed further: user 2026-11-10)
def placeable_surface(context, ob):
    """Whether pieces may be laid on `ob`: the Body, a Collision object or an AC9 dressed garment (user 2026-11-30).
    Any other object -- an avatar not set as the Body, a reference object -- is passed through, as empty space."""
    if ob is None:
        return False
    if ob == context.scene.ac9_cloth_sim.body:
        return True
    return TB.COLLIDER_PROP in ob or ob.name.startswith(TB.GARMENT_PREFIX)


def _surfaces(context):
    from . import view_visibility as VV
    for ob in context.view_layer.objects:
        if ob.type == 'MESH' and placeable_surface(context, ob) and ob.visible_get() and VV.object_allowed(context, ob):
            yield ob


def ground_allowed(context):
    """True when a press on nothing may lay the pieces on the ground (Z = 0): only while no placement guide is there,
    the same condition as the guides Place uses (toolbar.placement_guides: a Body set, shown in this view). With an
    avatar shown, a drag meant for a cylinder that started on the floor stuck the pieces to it (user 2026-11-30);
    hiding or removing the avatar brings the ground back, for bags and other pieces laid off the body."""
    # only the body's guides stop it: a bag's guide added at the 3D cursor leaves the ground to place on beside it
    return not any(GK.attached(k, g) for k, g in TB.placement_guides(context, store.get(context)[0]).items())


def flat_hit(context, mx, my, ground=None, only_guide=None):
    """(FLAT, frame, where, t, None) for a press off the guides (user 2026-11-10): the nearest face under the cursor
    of the surfaces pieces may be laid on (placeable_surface), the pieces laid flat on it, their face along its normal;
    nothing there: the ground (Z = 0), face up, when ground (None: ground_allowed) -- else None. None on the visible
    pattern faces or when the view looks away from the ground. Each surface is cast on by itself (a handful of
    objects), so nothing in front -- hair, a reference object, placed pieces -- has to be stepped through (user
    2026-11-30: unregistered objects are passed through)."""
    region, rv3d = context.region, context.region_data
    if region is None or rv3d is None:
        return None
    o = Vector(region_2d_to_origin_3d(region, rv3d, (mx, my)))
    d = Vector(region_2d_to_vector_3d(region, rv3d, (mx, my))).normalized()
    t_plane = _pattern_plane_t(context, o, d)
    graph = context.evaluated_depsgraph_get()
    best = None
    for ob in (() if only_guide is not None else _surfaces(context)):
        ev = ob.evaluated_get(graph)
        M = ev.matrix_world
        Mi = M.inverted_safe()
        lo, ld = Mi @ o, (Mi.to_3x3() @ d)
        if ld.length < 1e-12:
            continue
        ok, loc, nrm, _idx = ev.ray_cast(lo, ld.normalized())
        if not ok:
            continue
        w = M @ loc
        t = (w - o).dot(d)
        if t <= 0 or (best is not None and t >= best[0]):
            continue
        wn = (Mi.transposed().to_3x3() @ nrm).normalized()
        best = (t, w, wn, ob.name)
    # the guides' flat faces: a box's walls, bottom and lid, the bottom of a guide at the 3D cursor (user 2026-12-11),
    # the nearer of them and the surfaces
    from .core import guide_shape as GS
    spec = store.get(context)[0]
    gd = TB.placement_guides(context, spec) if spec else {}
    if only_guide is not None:
        gd = {only_guide: gd[only_guide]} if only_guide in gd else {}
    if gd:
        fh = GS.ray_face(gd, np.array(o) * 1000.0, np.array(d), bool(context.scene.ac9_cloth_sim.place_inside))
        if fh is not None and (best is None or fh[3] * 0.001 < best[0]):
            best = (fh[3] * 0.001, Vector((fh[1] * 0.001).tolist()), Vector(fh[2].tolist()), fh[0], fh[4], fh[5])
    if best is not None:
        t, w, wn, name = best[:4]
        if t_plane is not None and t_plane <= t + PLANE_TOL:
            return None
        up = best[4] if len(best) > 4 else None         # a guide's face: the piece's up follows the guide
        face = best[5] if len(best) > 5 else None       # and the face, for its center lines (_snap_ground)
        return (S.FLAT, BA.flat_frame(np.array(w) * 1000.0, np.array(wn), LIFT_FLAT, up=up), name, t, None, face)
    if only_guide is not None:
        return None
    if not (ground_allowed(context) if ground is None else ground):
        return None
    if abs(d.z) < 1e-6:
        return None
    t = -o.z / d.z
    if t <= 0 or (t_plane is not None and t_plane <= t + PLANE_TOL):
        return None
    p = o + d * t
    return (S.FLAT, BA.flat_frame(np.array(p) * 1000.0, [0.0, 0.0, 1.0], LIFT_FLAT), GROUND, t, None)


def press_target(context, spec, selected, x, y, under=None):
    """What a Place press at region (x, y) takes, for the press and the hover's preview alike (place_preview): {'piece':
    the selected placed piece pressed on, whose selection then moves from where it is -- None when the selection is
    on several guides (re-placed together, never narrowed to the touched guide) or nothing selected is under it,
    'touched': (object name, face) pressed on a selected piece, 'selected': the selection with that piece first,
    'sel': lead_only of it (pairs once), 'on_selected': pressed on a selected placed piece, 'kind': TB.under's}. Pieces
    on the dressed garment are not placed again by a drag (user 2026-11-17: Back to Adjusted Shape first): selected
    comes without them (split_worn)."""
    kind, touched, face = under if under is not None else TB.under(context, x, y)
    hit_piece = PLV.placed_face_piece(context, touched, face) if kind == 'PLACED' and SEL.owns(context, touched) else None
    piece = hit_piece if hit_piece in selected else None
    out = {'kind': kind, 'touched': (touched.name, face) if piece is not None else None, 'on_selected': piece is not None}
    if piece is not None:
        # An already-selected shared object skipped select_object on this press. Its touched face, not its stored
        # source, owns this drag.
        selected = [piece] + [n for n in selected if n != piece]
    sel = lead_only(spec, selected, selected_first=True)
    pl = spec.get('placement', {})
    g0 = pl.get(piece, {}).get('guide') if piece else None
    if piece and any(pl.get(pc, {}).get('guide') != g0 for pc in sel):
        piece = None
    return dict(out, piece=piece, selected=selected, sel=sel)


def moves_from_where_it_is(spec, piece):
    """True when a press on this selected placed piece (press_target) slides the selection from where it is: laid
    flat, or round a guide still there. False: the selection goes under the cursor (the hover shows it)."""
    p = (spec.get('placement') or {}).get(piece) if piece else None
    return bool(p) and (S.is_flat(p) or p.get('guide') in (spec.get('guides') or {}))


TURN_MIN_SIN = 0.25    # the axis and the turn this far from parallel on screen, else the ray (looking down an arm)


def turn_frame(region, rv3d, name, g, xy, inside=False):
    """How the mouse moves a piece held on cylinder g from the press at xy: {'xy', 'th', 'h', 't', 'inv'} -- inv
    turns a mouse move (px) into (dh mm, dtheta deg), from the guide's axis and its turn on screen at the wall facing
    the eye (the far wall inside), so a thin or slanted guide (an arm in an A stance) turns at the same rate all
    round. None: no wall under the press, or the axis seen end on (TURN_MIN_SIN)."""
    o = np.array(region_2d_to_origin_3d(region, rv3d, xy)) * 1000.0
    d = np.array(region_2d_to_vector_3d(region, rv3d, xy))
    h = BA.ray_hit({name: g}, o, d, far=inside)
    if h is None:
        n = BA.ray_nearest(g, o, d)
        if n is None:
            return None
        h = (name, *n)
    _, th0, h0, t0 = h[:4]
    ld = np.asarray(g['R'], float) @ (d / np.linalg.norm(d))
    face = np.degrees(np.arctan2(ld[1], ld[0]) if inside else np.arctan2(-ld[1], -ld[0]))

    def px(th, hh):
        v = location_3d_to_region_2d(region, rv3d, Vector(BA.point(g, th, hh) * MM))
        return None if v is None else np.array((v.x, v.y), float)
    a, b, c, e = px(face, h0), px(face, h0 + 10.0), px(face - 2.0, h0), px(face + 2.0, h0)
    if a is None or b is None or c is None or e is None:
        return None
    u, w = (b - a) / 10.0, (e - c) / 4.0            # px per mm along the axis, px per degree round
    M = np.array([[u[0], w[0]], [u[1], w[1]]])
    det = float(np.linalg.det(M))
    if abs(det) < TURN_MIN_SIN * float(np.linalg.norm(u) * np.linalg.norm(w)) or abs(det) < 1e-12:
        return None
    return {'xy': tuple(map(float, xy)), 'th': float(th0), 'h': float(h0), 't': float(t0), 'inv': np.linalg.inv(M)}


PLANE_TOL = 1e-5     # m: the pattern's plane this near the face / ground hit counts as on it (they are often both Z = 0)


def _pattern_plane_t(context, o, d):
    """Nearest visible pattern face, independently of coplanar support-mesh hit order.

    Keep flat_hit's tolerance: a pattern and floor can share Z=0 and the scene
    ray cast may return either. Empty layout space is never a pattern face.
    """
    from . import view_visibility as VV
    graph = context.evaluated_depsgraph_get()
    best = None
    for ob in PV.piece_objects().values():
        if not VV.object_allowed(context, ob):
            continue
        ev = ob.evaluated_get(graph)
        matrix = ev.matrix_world
        inverse = matrix.inverted_safe()
        direction = inverse.to_3x3() @ d
        scale = direction.length
        if scale < 1e-12:
            continue
        ok, loc, _normal, _index = ev.ray_cast(inverse @ o, direction / scale)
        if ok:
            hit = matrix @ loc
            if (hit - o).dot(d) <= 0:
                continue
            distance = (hit - o).length
            best = distance if best is None else min(best, distance)
    return best


def flat_row(frame, anchors, outlines_B, old=None):
    """Pieces laid flat side by side in one frame: in their layout's left-to-right order along ex, GAP apart, the row
    centered on the frame's origin (as round a guide). {piece: placement}; a placement's 'layer' and 'unlinked'
    kept."""
    order = sorted(anchors, key=lambda pc: anchors[pc][0])
    widths = [float(np.ptp(np.asarray(outlines_B[pc])[:, 0])) for pc in order]
    total = sum(widths) + GAP * (len(order) - 1)
    o = np.asarray(frame['o'], float)
    ex = np.asarray(frame['R'][0], float)
    x = -0.5 * total
    out = {}
    for pc, w in zip(order, widths):
        cx = x + 0.5 * w
        keep = {k: v for k, v in (old or {}).get(pc, {}).items() if k in ('layer', 'unlinked')}
        out[pc] = {'guide': S.FLAT, 'flat': {'o': [round(float(v), 3) for v in o + cx * ex], 'R': frame['R']},
                   'anchor': np.round(anchors[pc], 3).tolist(), **keep}
        x += w + GAP
    return out


def move_flat(p, press, now):
    """A flat piece dragged from the frame pressed to the frame under the cursor now: turned as the face under the
    cursor turned (none from ground to ground) and moved with it. Its pose and other keys kept."""
    Ap, An = np.asarray(press['R'], float), np.asarray(now['R'], float)
    Rot = An.T @ Ap
    Pp, Pn = np.asarray(press['o'], float), np.asarray(now['o'], float)
    o = Pn + Rot @ (np.asarray(p['flat']['o'], float) - Pp)
    R = [Rot @ np.asarray(r, float) for r in p['flat']['R']]
    return dict(p, flat={'o': [round(float(v), 3) for v in o], 'R': [[round(float(v), 6) + 0.0 for v in r] for r in R]})


def reselect_placed(context, spec, names, lead=None):
    """After a Place: the placed objects of the pieces just placed selected (they were made again and nothing held
    them), so the next press on one slides it at once (user 2026-11-04 b-3; before, every press only selected).
    The pattern pieces stay selected too (the 2D view shows the same pieces)."""
    keep = [ob for ob in SEL.objects(context) if ob.get(PV.PIECE_PROP) in names]
    SEL.select_placed(context, spec, list(names), side=lead, keep=keep)


FLAT_PROBE = 20.0      # mm: the anchor and two points this far along x and y read the piece's plane under it


def shape_points(context, spec, outlines, name, Q):
    """World mm of layout points Q (mm) of a piece as it is seen now: on the dressed garment (its result, barycentric
    on the flat coordinates), else on its placed object, else as its placement lays it. None when it is nowhere."""
    from . import dress as D
    Q = np.asarray(Q, float)
    g = D.garment(spec)
    if D.has_result(g) and name in D.garment_pieces(g) and name not in set(D.hidden_pieces(g, spec)):
        rng = D._piece_ranges(g) or {}
        if name in rng:
            try:
                import os as _os
                z = np.load(_os.path.join(D.job_of(g), RR.INDEX))
                lo, hi = rng[name]
                gco = D.garment_co(context, g).astype(np.float64)
                Mw = np.array(g.matrix_world)
                X = gco[lo:hi] @ Mw[:3, :3].T + Mw[:3, 3]
                T = overlay._garment_tris(g, lo, hi)
                if len(T):
                    return D._bary_map(Q, z['flat'][lo:hi].astype(np.float64), T, X) * 1000.0
            except Exception:
                pass
    sh, _sig = PLV.shown(context, spec, outlines)
    if name in sh:
        P = PLV.to_world(sh[name], Q)
        if P is not None:
            return np.asarray(P, float) * 1000.0
    pl = spec.get('placement', {}).get(name)
    P = overlay.laid_mm(spec, pl, Q, overlay.wrap_radii(spec, outlines).get(name), overlay.outline_B(outlines, name))
    return None if P is None else np.asarray(P, float)


def flat_where(context, spec, outlines, name):
    """The flat frame of a piece where it is now (Back to Flat, user 2026-11-10): the plane its shape has under its
    anchor -- the anchor stays where it is, the pattern's x along where its x runs now, the face the same side out.
    None when the piece is nowhere in 3D."""
    a = np.asarray(spec['placement'][name]['anchor'], float)
    d = FLAT_PROBE
    # both sides of the anchor: the plane tangent at it (one side only tilted it, 3.8 deg on a 150 mm guide)
    P = shape_points(context, spec, outlines, name, [a, a - [d, 0.0], a + [d, 0.0], a - [0.0, d], a + [0.0, d]])
    if P is None or len(P) < 5:
        return None
    ex = P[2] - P[1]
    n = np.cross(ex, P[4] - P[3])
    if np.linalg.norm(ex) < 1e-6 or np.linalg.norm(n) < 1e-9:
        return None
    ex /= np.linalg.norm(ex)
    n /= np.linalg.norm(n)
    ey = np.cross(n, ex)
    return {'o': [round(float(v), 3) for v in P[0]], 'R': [[round(float(v), 6) + 0.0 for v in r] for r in (ex, ey, n)]}


class AC9_OT_SimUnplace(bpy.types.Operator):
    """Remove selected pieces from 3D so they can be placed again. Nothing selected: every placed piece, after a question. Linked pairs return together. Keep the 2D patterns, internal lines, fold settings, seams and fabrics; discard their 3D placement and hand edits. Ctrl+Z restores the change"""
    bl_idname = "ac9_cloth_sim.unplace"
    bl_label = S.UNPLACE_NAME
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        if store.get(context)[0] is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        return True

    @staticmethod
    def _names(context, spec):
        """The selected pieces; nothing selected, every piece in 3D (a placement or a placed object), as Back to
        Adjusted Shape and Back to Flat do (user 2026-12-08)."""
        sel = set(selected_pieces(context))
        # AC9's own objects only: a body or a light selected alongside does not make it take every piece
        if not sel and SEL.facts(context):
            raise MSG.error(ValueError, "The selected objects do not identify any pieces; nothing was changed")
        return sel if sel else S.placed_after_twins(spec) | set(PLV.objects(spec))

    @staticmethod
    def _with_pairs(spec, names):
        """names and every linked pair partner of them (an Off twin too): the pieces that actually return."""
        names = set(names)
        if spec.get('symmetry') != 'off':
            pairs = [(a, b) for a, b in S.pair_relations(spec, any_state=True)
                     if not S.pair_unlinked(spec, a, b)]
            for _ in range(len(pairs) + 1):
                before = set(names)
                for a, b in pairs:
                    if names & {a, b}:
                        names.update((a, b))
                if names == before:
                    break
        return names

    @staticmethod
    def _returning(spec, names):
        """Of names, the pieces that have something in 3D to give back: a placement (their own or their twin's
        followed) or a placed object. An Off twin never placed comes along but is not counted."""
        return set(names) & (S.placed_after_twins(spec) | set(spec.get('placement', {})) | set(PLV.objects(spec)))

    def invoke(self, context, event):
        spec = store.get(context)[0]
        try:
            # the question counts what returns, linked twins with them (an Off twin went uncounted, 2026-12-08)
            n = len(self._returning(spec, self._with_pairs(spec, self._names(context, spec))))
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        if not SEL.facts(context) and n:
            return context.window_manager.invoke_confirm(
                self, event, title=tx("Return all placed pieces to unplaced?"),
                message=tx("Remove all {0} placed pieces from 3D? Their placement and hand edits are dropped; Ctrl+Z "
                           "restores the change", n),
                confirm_text=tx(S.UNPLACE_NAME))
        return self.execute(context)

    def execute(self, context):
        from . import dress as D, display_state as DS, control_basis as CB
        from . import piece_move as PM, garment_mark as GM, place_check as PCK
        current, outlines = store.get(context)
        try:
            selected = self._names(context, current)
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        if not selected:
            self.report({'WARNING'}, MSG.message("No pieces are placed in 3D"))
            return {'CANCELLED'}
        names = self._with_pairs(current, selected)
        g = D.garment(current)
        # The mask needs authoritative membership. Refuse before any partial removal.
        from . import mesh_correspondence as MC
        if g is not None and len(g.data.polygons) and MC.membership(g) is None:
            self.report({'ERROR'}, MSG.message("Result piece mapping is invalid; nothing was changed"))
            return {'CANCELLED'}
        PLV.leave_edit(context)
        backup = PLV.PreparedResetBackup(context, current)
        try:
            spec = S.loads(S.dumps(current))
            for pc in spec['pieces']:
                if pc['name'] in names and spec.get('placement', {}).get(pc['name'], {}).get('unlinked'):
                    pc['placement_unlinked'] = True
            # Pair independence belongs to the patterns even when neither has a 3D placement.
            for a, b in S.twins(spec, any_state=True):
                if S.pair_unlinked(spec, a, b) and names & {a, b}:
                    for pc in spec['pieces']:
                        if pc['name'] in (a, b):
                            pc['placement_unlinked'] = True
            obs = PLV.objects(current)
            for ob in set(obs.values()):
                held = {n for n, other in obs.items() if other == ob}
                if held & names and held - names:
                    a, b = ob.get(PLV.PROP), ob.get(PLV.TWIN_PROP)
                    if not a or not b:
                        raise MSG.error(ValueError, "Result piece mapping is invalid; nothing was changed")
                    PLV.split_pair(context, current, outlines, a, b, keep_shape=True)
                    context.view_layer.update()
            PLV.remove(names, current)
            for n in names:
                spec.get('placement', {}).pop(n, None)
            store.put(context, spec)
            if g is not None:
                D.set_shown_as_placed(g, spec, set(D.reset_pieces(g)) | names)
                CB.clear_pose(g, names)
            DS.apply(context, spec)
        except Exception as exc:
            backup.rollback()
            self.report({'ERROR'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        finally:
            backup.close()
        PM.clear(context)
        GM.clear(context)
        PCK.forget(current, sorted(names))
        overlay.invalidate()
        self.report({'INFO'}, MSG.message("{0} piece(s) returned to unplaced", len(names)))
        return {'FINISHED'}


class AC9_OT_SimClearPlacement(bpy.types.Operator):
    """Lay the selected pieces flat where they are: each keeps its place and turn in 3D, unrolled from its guide (or the garment) into the plane under its center. Nothing selected: every placed piece, after a question. Their hand moves and edits made on the adjusted shape are dropped; Ctrl+Z restores the change"""
    bl_idname = "ac9_cloth_sim.clear_placement"
    bl_label = "Back to Flat"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        if not spec.get('placement'):
            cls.poll_message_set(tx("No placed shape yet (Place it)"))
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        return True

    def _names(self, context, spec):
        sel = set(selected_pieces(context))
        # AC9's own objects only: a body or a light selected alongside does not make it refuse or skip the question
        if not sel and SEL.facts(context):
            raise MSG.error(ValueError, "The selected objects do not identify any pieces; nothing was changed")
        return with_pairs(spec, sel) if sel else set(spec.get('placement', {}))

    def invoke(self, context, event):
        spec = store.get(context)[0]
        try:
            n = len(self._names(context, spec) & set(spec.get('placement', {})))
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        if not SEL.facts(context) and n:
            return context.window_manager.invoke_confirm(
                self, event, title=tx("All placed pieces flat where they are?"),
                message=tx("Lay all {0} placed pieces flat where they are? Hand moves are dropped; Ctrl+Z restores the change", n),
                confirm_text=tx("Back to Flat"))
        return self.execute(context)

    @PB.prepared_consumer
    def execute(self, context, *, preparation=None):
        # The pieces keep their 3D place (user 2026-11-10: not taken out of 3D any more -- Off does that): each one's
        # placement becomes a flat frame where it is now (flat_where), and the pieces are made again as Place makes
        # them (a dressed piece is Reset onto it)
        try:
            current = store.get(context)[0]
            names = self._names(context, current) & set(current.get('placement', {}))
        except ValueError as exc:
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        if not names:
            self.report({'WARNING'}, MSG.message("Select a placed pattern piece or adjusted shape first"))
            return {'CANCELLED'}
        PLV.leave_edit(context)
        from . import place_check as PCK
        PCK.forget(current, sorted(with_pairs(current, names)))
        spec = S.loads(S.dumps(sync(context)))
        outlines = store.get(context)[1]
        leads = lead_only(spec, sorted(names))
        new, skipped = {}, []
        for n in leads:
            fr = flat_where(context, spec, outlines, n)
            if fr is None:
                skipped.append(n)
                continue
            old = spec['placement'][n]
            keep = {k: v for k, v in old.items() if k in ('layer', 'unlinked')}
            new[n] = {'guide': S.FLAT, 'flat': fr, 'anchor': list(old['anchor']), **keep}
        if not new:
            self.report({'WARNING'}, MSG.message("Nothing to lay flat: the selected pieces are not in 3D"))
            return {'CANCELLED'}
        moved = sorted(n for n in new if spec['placement'][n].get('pose'))
        lost = shape_kinds(store.get(context)[0], list(new))
        spec['placement'].update(new)
        spec['placement'], _ = S.mirror_twins(spec, sources=set(new))
        store.put(context, spec)
        PLV.remove(with_pairs(spec, set(new)), spec)
        prepared = []
        r = rebuild_placement(context, spec, new, prepared_out=prepared, preparation=preparation)
        r += [MSG.message("{0}: {1} dropped (placed again)", n, MSG.join(', ', k)) for n, k in sorted(lost.items())]
        if skipped:
            r.append(MSG.message("not in 3D, left as they were: {0}", MSG.join(', ', skipped)))
        overlay.invalidate()
        reselect_placed(context, spec, new)
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("{0} piece(s) laid flat where they are", len(with_pairs(spec, set(new))))
                    + (MSG.message("; hand moves of {0} dropped", MSG.join(', ', moved)) if moved else "")
                    + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


def _dress_running():
    from . import dress as D
    return D.AC9_OT_SimDress.running()


@PB.prepared_consumer
def show_placed(context, *, placed_only=True, report=None, preparation=None):
    """Construct and reveal adjusted shapes inside the caller's operation, without starting a nested RNA operator."""
    report = report or (lambda kinds, message: None)
    from . import dress as D
    sync(context, preparation=preparation)
    try:
        res = D.prepare(context, D.placed_h(context), shapes_only=True,
                         placed_only=placed_only, preparation=preparation)
    except ValueError as exc:
        PB.cancel(preparation)
        report({'ERROR'}, MSG.exception_message(exc))
        return {'CANCELLED'}
    spec, _ = store.get(context)
    made, kept, notes = PLV.build(context, spec, res['pat'], res['tris'], res['X'], res['pairs'])
    # a Dress hid them (b-3): this shows them again, their collection too if the Outliner hid it
    opened = PLV.reveal(context, spec, set(PLV.objects(spec).values()))
    report({'WARNING'} if notes else {'INFO'}, MSG.message("{0} placed object(s) made", len(made))
                + (MSG.message(", {0} moved by hand kept", len(kept)) if kept else "")
                + (MSG.message("; moved to mirror their pair (placed apart before; Unlink Pair to move them apart): {0}", MSG.join(', ', notes))
                   if notes else "")
                + (MSG.message("; shown again: {0} (hidden in the Outliner)", MSG.join(', ', opened)) if opened else ""))
    return {'FINISHED'}


class AC9_OT_SimShowPlaced(bpy.types.Operator):
    """Make the placed pieces' start shapes in the scene as objects when they have none (no button: Place and the guides found again make them; for scripts). Pieces already moved by hand are kept"""
    bl_idname = "ac9_cloth_sim.show_placed"
    bl_label = "Make Placed Shapes"
    bl_options = {'REGISTER', 'UNDO'}
    # Part to Seam / Band on Edge: the placed pieces' objects while others are not placed yet (dress.prepare)
    placed_only: bpy.props.BoolProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        return spec is not None and bool(spec.get('placement'))

    @PB.prepared_consumer
    def execute(self, context, *, preparation=None):
        return show_placed(context, placed_only=self.placed_only, report=self.report, preparation=preparation)


def restore_selection(context, selected, active):
    """The selection put back exactly as it was (a cancelled operation that made placed objects)."""
    SEL.deselect_all(context)
    for name in selected:
        ob = context.scene.objects.get(name)
        if ob is not None:
            ob.select_set(True)
    context.view_layer.objects.active = context.scene.objects.get(active) if active else None


class AC9_OT_SimResetPlaced(bpy.types.Operator):
    """Rebuild the selected pieces (nothing selected: all) as their placed shapes from the current placement settings, on a guide or laid flat. Discard hand moves and vertex edits. Pieces on the dressed garment first leave the dressed result"""
    bl_idname = "ac9_cloth_sim.reset_placed"
    bl_label = "Back to Placed Shape"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        if not spec.get('placement'):
            cls.poll_message_set(tx("No placed shape yet (Place it)"))
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        return True

    def _names(self, context, spec):
        """The selected pieces that are on and placed, with their pairs; all placed pieces when none is selected."""
        on = {pc['name'] for pc in spec['pieces'] if pc.get('enabled', True)} & set(spec.get('placement', {}))
        sel = with_pairs(spec, selected_pieces(context)) & on
        return sel or on, bool(sel)

    def invoke(self, context, event):
        spec = store.get(context)[0]
        names, picked = self._names(context, spec)
        if not picked:
            return context.window_manager.invoke_confirm(
                self, event, title="All pieces back to their placed shapes?",
                message=tx("{0} piece(s) lose their hand moves (and a dressed result is taken off; Ctrl+Z brings it "
                           "back). Select pieces first to put back only those", len(names)), confirm_text="Back to Placed Shape")
        return self.execute(context)

    @PB.prepared_consumer(discard_archive_conflicts=True)
    def execute(self, context, *, preparation=None):
        from . import dress as D
        spec, _ = store.get(context)
        names, picked = self._names(context, spec)
        if not names:
            return {'CANCELLED'}
        # on the dressed garment: back to placed first, the step between (user 2026-10-22: the three "Back to")
        g = D.garment(spec)
        if D.has_result(g) and (not picked or any(n not in PLV.objects(spec) for n in names)):
            if D.reset_result(context, to_guide=True, report=self.report, preparation=preparation) != {'FINISHED'}:
                return {'CANCELLED'}
            spec, _ = store.get(context)
        PLV.leave_edit(context)
        names = with_pairs(spec, names)
        from . import place_check as PCK
        PCK.forget(spec, sorted(names))
        PLV.remove(names, spec)
        # the hand moves go too: only Back to Placed Shape drops them (user 2026-10-14 b-3)
        sp = S.loads(S.dumps(spec))
        for n in names:
            sp.get('placement', {}).get(n, {}).pop('pose', None)
        store.put(context, sp)
        PB.replan_source(preparation)
        if not picked:
            result = show_placed(context, placed_only=True, report=self.report, preparation=preparation)
            if result == {'FINISHED'}:
                from . import control_basis as CB
                CB.clear_pose(D.garment(sp), names)
            return result
        # Rebuild only the selected pieces and existing pairs, even without a
        # dressed garment. Other pieces may retain conflicting legacy archives.
        try:
            res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
        except ValueError as exc:
            PB.cancel(preparation)
            self.report({'ERROR'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        PLV.build(context, sp, res['pat'], res['tris'], res['X'], res['pairs'], only=set(names))
        from . import control_basis as CB
        CB.clear_pose(D.garment(sp), names)
        D.sync_hidden(D.garment(sp), sp)
        self.report({'INFO'}, MSG.message("back to the placed shape: {0}", MSG.join(', ', sorted(names))))
        return {'FINISHED'}


def _align_pair_placement(context, old, spec, source, other, *, preparation=None):
    """Keep the reference and local geometry; refuse an unsafe remap before replacing a mesh."""
    pl = spec.get('placement', {})
    if source not in pl:
        return
    ob = PLV.objects(spec).get(other)
    if ob is not None and not PLV.from_sim(ob):
        before = {k:v for k,v in old.get('placement', {}).get(other, {}).items() if k not in ('pose','unlinked')}
        after = {k:v for k,v in pl[other].items() if k not in ('pose','unlinked')}
        if before == after:
            ob.matrix_world = PLV.matrix_for_pose(ob, pl[other].get('pose'))
            context.view_layer.update()
        else:
            if PLV.has_edits(ob):
                raise ValueError(rpt('Relinking this placement would replace local shape edits; keep the edited piece as the reference'))
            from . import dress as D
            res = D.prepare(context, D.placed_h(context),
                            shapes_only=True, placed_only=True, preparation=preparation)
            PLV.remove([other], spec)
            PLV.build(context, spec, res['pat'], res['tris'], res['X'], [], only={other}, link=False)
    PLV.link_pairs(context, spec, prefer=source)


class AC9_OT_SimUnlinkPair(bpy.types.Operator):
    """Toggle 3D placement together; relinking mirrors the selected piece's placement and hand movement onto its partner. Pattern linking is separate"""
    bl_idname = "ac9_cloth_sim.unlink_pair"
    bl_label = "Unlink Pair"
    bl_options = {'REGISTER', 'UNDO'}
    source: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None or spec.get('symmetry') == 'off':
            return False
        sel = set(selected_pieces(context))
        return any(a in sel or b in sel for a, b in S.pair_relations(spec))

    @PB.prepared_consumer
    def execute(self, context, *, preparation=None):
        sync(context, preparation=preparation)
        spec, outlines = store.get(context)
        PLV.leave_edit(context)
        spec2 = S.loads(S.dumps(spec))
        pl = spec2.setdefault('placement', {})
        sel = {self.source} if self.source else set(selected_pieces(context))
        done = []
        backup = PLV.PreparedResetBackup(context, spec)
        try:
            for a, b in S.pair_relations(spec):
                if not {a, b}.intersection(sel):
                    continue
                source = self.source or SEL.lead(context)
                if source not in (a, b):
                    source = a if a in sel else b
                other = b if source == a else a
                link = S.pair_unlinked(spec, a, b)
                PLV.detach_result_pairs(context, spec, {a, b})
                for pc in spec2['pieces']:
                    if pc['name'] in (a, b):
                        if link:
                            pc.pop('placement_unlinked', None)
                        else:
                            pc['placement_unlinked'] = True
                for x in (a, b):
                    if x in pl:
                        if link:
                            pl[x].pop('unlinked', None)
                        else:
                            pl[x]['unlinked'] = True
                if link and source in pl:
                    spec2['placement'], _ = S.mirror_twins(spec2, sources={source})
                    pl = spec2['placement']
                    store.put(context, spec2)
                    PB.replan_source(preparation)
                    _align_pair_placement(context, spec, spec2, source, other, preparation=preparation)
                done.append(MSG.message('{0} / {1}: placement linked' if link else '{0} / {1}: placement unlinked', a, b))
            store.put(context, spec2)
            overlay.invalidate()
        except Exception as exc:
            backup.rollback()
            store.put(context, spec)
            PB.cancel(preparation)
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        finally:
            backup.close()
        self.report({'INFO'}, MSG.join('; ', done))
        return {'FINISHED'}


class AC9_OT_SimUnpair(bpy.types.Operator):
    """Forget the pair and both links, keeping the current patterns and 3D shapes"""
    bl_idname = 'ac9_cloth_sim.unpair'
    bl_label = 'Unpair'
    bl_options = {'REGISTER', 'UNDO'}
    source: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})
    other: bpy.props.StringProperty(options={'HIDDEN', 'SKIP_SAVE'})

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        return spec is not None and any(set(p).intersection(selected_pieces(context)) for p in S.pair_relations(spec))

    def execute(self, context):
        from .core import draft as D
        spec = sync(context)
        source = self.source or SEL.lead(context)
        pair = next((p for p in S.pair_relations(spec) if source in p), None)
        if pair is None or (self.other and self.other not in pair):
            return {'CANCELLED'}
        candidate = S.loads(S.dumps(spec))
        D.unlink_pattern_pair(candidate, *pair, forget=True)
        backup = PLV.PreparedResetBackup(context, spec)
        try:
            PLV.detach_result_pairs(context, spec, set(pair))
            store.put(context, candidate)
            overlay.invalidate()
        except Exception as exc:
            backup.rollback()
            store.put(context, spec)
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        finally:
            backup.close()
        return {'FINISHED'}


# a pair's mirror plane, one table for Mirror Copy, Pair and the Pair box (user 2026-11-11; a Pair too 2026-11-17)
PLANE_ITEMS = [('x', "Left / Right", "Mirror left to right (across X: the garment's center laid flat, the body's on the body)"),
               ('y', "Front / Back", "Mirror front to back (across Y: the garment's center laid flat, the body's on the body)")]
PLANE_DONE = {'x': "left to right", 'y': "front to back"}


def _layout_note(spec, a, b, layout):
    """One line when b is drawn as a's mirror image across the other pattern axis than the plane's: it is placed
    turned to match (user 2026-11-17: said, not done silently), else None."""
    if layout == S.pair_plane(spec, a):
        return None
    return tx("{0} is drawn as {1}'s mirror image the other way up: placed to match", b, a)


class AC9_OT_SimPair(bpy.types.Operator):
    """Pair two selected pieces with independent patterns and linked 3D placement, including hand movement. Again on a pair: unpair"""
    bl_idname = "ac9_cloth_sim.pair"
    bl_label = "Pair"
    bl_options = {'REGISTER', 'UNDO'}

    plane: bpy.props.EnumProperty(name="Mirror Plane", items=PLANE_ITEMS, default='x')

    @classmethod
    def poll(cls, context):
        if store.get(context)[0] is None:
            cls.poll_message_set(tx("No pattern yet: Import BOM, or draw a piece"))
            return False
        if len(selected_pieces(context)) != 2:
            cls.poll_message_set(tx("Select two pieces"))
            return False
        return True

    @PB.prepared_consumer
    def execute(self, context, *, preparation=None):
        sync(context, preparation=preparation)
        spec, outlines = store.get(context)
        a, b = selected_pieces(context)
        lead = SEL.lead(context)
        if lead == b:
            a, b = b, a                       # the active piece leads, the other is placed as its mirror image
        if any({a, b} == set(t) for t in S.pair_relations(spec, any_state=True)):
            return bpy.ops.ac9_cloth_sim.unpair('EXEC_DEFAULT', source=a, other=b)
        if any({a, b}.intersection(t) for t in S.pair_relations(spec, any_state=True)):
            self.report({'WARNING'}, MSG.message('A piece belongs to another pattern family'))
            return {'CANCELLED'}
        spec2 = S.loads(S.dumps(spec))
        prs = [p for p in spec2.get('pairs', []) if set(p) != {a, b}]
        wa, wb = np.ptp(outlines[a].B, axis=0), np.ptp(outlines[b].B, axis=0)
        if np.abs(wa - wb).max() > 0.1 * max(wa.max(), wb.max()):
            self.report({'WARNING'}, MSG.message("{0} and {1} differ in size by more than 10 %: paired anyway", a, b))
        prs.append([a, b])
        spec2['pairs'] = prs
        for pc in spec2['pieces']:
            if pc['name'] in (a,b):
                pc.pop('pair_detached', None)
                pc['pattern_unlinked'] = True
                pc.pop('placement_unlinked', None)
                spec2.get('placement', {}).get(pc['name'], {}).pop('unlinked', None)
        from .core import draft as DR
        layout, _, _ = DR.set_pair_layout(spec2, a, b, self.plane)
        note = _layout_note(spec2, a, b, layout)
        if a in spec2.get('placement', {}):
            set_pair_middle(spec2, a, b)
            spec2['placement'], _ = S.mirror_twins(spec2, sources={a})
        backup = PLV.PreparedResetBackup(context, spec)
        try:
            PLV.detach_result_pairs(context, spec, {a,b})
            store.put(context, spec2)
            PB.replan_source(preparation)
            _align_pair_placement(context, spec, spec2, a, b, preparation=preparation)
        except Exception as exc:
            backup.rollback()
            store.put(context, spec)
            PB.cancel(preparation)
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        finally:
            backup.close()
        r = [note] if note else []
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("{0} / {1}: paired ({2} placed as {3}'s mirror image)", a, b, b, a) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


def active_placed(context):
    """The active object when it is a placed piece's object (placed_view), else None."""
    ob = context.active_object
    return ob if ob is not None and ob.get(PLV.PROP) and store.get(context)[0] is not None else None


def mirror_partner(spec, name):
    """The piece `name` is placed as a mirror image of, but does not follow on its own: its Pair partner, or its twin
    set apart by Unlink (user 2026-10-14 b-5). None for a linked twin (it follows by itself) or a single piece."""
    for a, b in S.pair_relations(spec):
        if name in (a, b) and S.pair_unlinked(spec, a, b):
            return b if name == a else a
    return None


class AC9_OT_SimSetPose(bpy.types.Operator):
    """Type how far the active placed piece is moved (mm) and turned (degrees, about its own middle) from where its placement put it. A mirrored pair's other half follows"""
    bl_idname = "ac9_cloth_sim.set_pose"
    bl_label = "Move Placed Piece"
    bl_options = {'REGISTER', 'UNDO'}

    loc: FloatVectorProperty(name="Move", size=3, precision=1, step=U.LEN_STEP, subtype='TRANSLATION', unit='LENGTH')   # m
    rot: FloatVectorProperty(name="Turn (deg)", size=3, precision=1, step=50)

    @classmethod
    def poll(cls, context):
        return active_placed(context) is not None

    def invoke(self, context, event):
        p = PLV.pose_of(active_placed(context))
        self.loc = [v / 1000.0 for v in p['loc']] if p else (0.0, 0.0, 0.0)     # the pose's mm, the field's m
        self.rot = p['rot'] if p else (0.0, 0.0, 0.0)
        return context.window_manager.invoke_props_dialog(self, title=tx("Move {0}", active_placed(context)[PLV.PROP]))

    def execute(self, context):
        ob = active_placed(context)
        PLV.leave_edit(context)
        PLV.set_matrix(ob, PLV.matrix_for_pose(ob, {'loc': [v * 1000.0 for v in self.loc], 'rot': list(self.rot)}))
        sync(context)
        return {'FINISHED'}


def _piece_middle(spec, name):
    """World mm of the middle of the placed piece `name` (its object's box when it has its own, else its flat
    placement's), or None when it is not laid flat."""
    pl = spec.get('placement', {})
    if not S.is_flat(pl.get(name)):
        return None
    ob = PLV.objects(spec).get(name)
    if ob is not None and ob.get(PLV.PROP) == name and not ob.get(PLV.TWIN_PROP):
        W = PLV._world_co(ob)
        return 0.5 * (W.min(0) + W.max(0)) * 1000.0
    pc = next(p for p in spec['pieces'] if p['name'] == name)
    return np.asarray(S.flat_center(pl[name], S.Outline(pc)), float)


def set_pair_middle(spec, a, b, plane=None):
    """A pair laid flat mirrors about the garment's center (user 2026-11-17: one center per garment, an empty a person
    moves; it stays where it is). The first such pair makes it: at the middle of the two sides when both are laid
    flat, else at the laid one's middle with the body's center across a left / right plane (a Mirror Copy beside the
    body lands where it did) and the piece's own middle along a front / back one (the copy on it, moved apart by
    hand). The pair's own plane position (an older file's) is dropped: it follows the center. Pairs on a guide keep
    the body's. Returns the center (mm, 3 values) or None."""
    plane = plane or S.pair_plane(spec, a)
    pl = spec.get('placement', {})
    if not S.is_flat(pl.get(a)) or (b in pl and not S.is_flat(pl.get(b))):
        return None
    c = S.garment_center(spec)
    if c is None:
        mids = [m for m in (_piece_middle(spec, a), _piece_middle(spec, b) if b in pl else None) if m is not None]
        c = 0.5 * (mids[0] + mids[-1])
        if len(mids) == 1 and plane == 'x':
            c[0] = S.center_x(spec)
        S.set_garment_center(spec, c)
    S.set_mirror_at(spec, (a, b), None)
    return S.garment_center(spec)


class AC9_OT_SimMirrorPose(bpy.types.Operator):
    """Place the active piece's Pair partner (or its twin set apart by Unlink) as its mirror image once: where the active one is and how it is moved and turned, mirrored. It does not follow afterwards. Front / back pieces laid flat: also sets their mirror plane to the middle of the two"""
    bl_idname = "ac9_cloth_sim.mirror_pose"
    bl_label = "Mirror Placement"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        ob = active_placed(context)
        return ob is not None and mirror_partner(store.get(context)[0], ob[PLV.PROP]) is not None

    @PB.prepared_consumer
    def execute(self, context, *, preparation=None):
        a = active_placed(context)[PLV.PROP]
        spec = sync(context, preparation=preparation)
        _, outlines = store.get(context)
        b = mirror_partner(spec, a)
        pl = spec.get('placement', {})
        if a not in pl:
            self.report({'WARNING'}, MSG.message("{0} is not placed", a))
            return {'CANCELLED'}
        sp = S.loads(S.dumps(spec))
        if b in sp['placement']:
            set_pair_middle(sp, a, b)
        keep = {k: sp['placement'][b][k] for k in ('unlinked',) if k in sp['placement'].get(b, {})}
        sp['placement'][b] = dict(S.mirrored_placement(pl[a], outlines[a], outlines[b], pose='mirror',
                                                       cx=S.mirror_center(sp, outlines[a].plane, a),
                                                       guides=sp.get('guides')), **keep)
        store.put(context, sp)
        PB.replan_source(preparation)
        PLV.leave_edit(context)
        obs = PLV.objects(sp)
        r = []
        if b in obs or a in obs:
            if b in obs:
                r = _remake_one(context, sp, b, preparation=preparation)
            else:
                from . import dress as D
                try:
                    res = D.prepare(context, D.placed_h(context), shapes_only=True, placed_only=True, preparation=preparation)
                    PLV.build(context, sp, res['pat'], res['tris'], res['X'], res['pairs'])
                except ValueError as exc:
                    r = [MSG.message("placed object not made again ({0}): place the piece again", exc)]
        overlay.invalidate()
        self.report({'WARNING'} if r else {'INFO'}, MSG.message("{0} placed as {1}'s mirror image", b, a) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


def side_pairs(spec, names):
    """The pairs (twins linked or set apart, Pair) touching `names`, both sides On and placed."""
    pl = spec.get('placement', {})
    out, seen = [], set()
    for a, b in S.pair_relations(spec):
        if frozenset((a, b)) in seen or not ({a, b} & set(names)):
            continue
        seen.add(frozenset((a, b)))
        if a in pl and b in pl:
            out.append((a, b))
    return out


class AC9_OT_SimSwapSides(bpy.types.Operator):
    """Swap the selected pair's sides: each piece goes where its partner was (a hand move and folds stay with the place; a shape moved to its seams, laid on its edge or edited in Edit Mode is made again)"""
    bl_idname = "ac9_cloth_sim.swap_sides"
    bl_label = "Swap Sides"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        sel = selected_pieces(context)
        if not side_pairs(spec, sel):
            cls.poll_message_set(tx("Select a placed pair (both sides On)"))
            return False
        return True

    def execute(self, context):
        spec = sync(context)
        PLV.leave_edit(context)
        pairs = side_pairs(spec, selected_pieces(context))
        names = [n for p in pairs for n in p]
        lost = shape_kinds(spec, names)
        sp = S.loads(S.dumps(spec))
        for a, b in pairs:
            sp['placement'] = S.swap_sides(sp, a, b)
        store.put(context, sp)
        # made again as Place makes a piece placed again (the start shape; on a dressed garment Reset, user 2026-10-26
        # b-1 as Place's), its folds made again from the spec
        r = rebuild_placement(context, sp, names)
        r += [MSG.message("{0}: {1} dropped (placed again)", n, MSG.join(', ', k)) for n, k in sorted(lost.items())]
        overlay.invalidate()
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("Swapped sides: {0}", MSG.join(', ', (f"{a} / {b}" for a, b in pairs))) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


class AC9_OT_SimPairPlane(bpy.types.Operator):
    """Mirror the selected piece's pair left to right or front to back in 3D. A Mirror Copy's mirrored piece is turned upside down in the pattern for front to back; a Pair's pattern stays as drawn and its other piece is placed the right way up"""
    bl_idname = "ac9_cloth_sim.pair_plane"
    bl_label = "Mirror Plane"
    bl_options = {'REGISTER', 'UNDO'}

    plane: bpy.props.EnumProperty(name="Mirror Plane", items=PLANE_ITEMS, default='x')

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        sel = set(selected_pieces(context))
        if not any(a in sel or b in sel for a, b in S.pair_relations(spec)):
            cls.poll_message_set(tx("Select a piece of a pair"))
            return False
        return True

    def execute(self, context):
        # a pair's plane (user 2026-11-11, DECISIONS cloth-sim-place-beyond-garments-2026-11-10): the pattern's
        # mirrored piece turned half round, the placement mirrored again in the new plane
        from . import draft_tool as DT
        from .core import draft as DR
        spec = sync(context)
        PLV.leave_edit(context)
        sel = selected_pieces(context)
        name = next((n for n in sel if any(n in t for t in S.twins(spec))), None)
        if name is None:
            return self._pair(context, spec, sel)
        sp = S.loads(S.dumps(spec))
        turned, rigid = DR.set_pair_plane(sp, name, self.plane)
        if turned is None:
            if off_center(spec, name):          # the plane is set but the pair laid flat has no center yet
                return bpy.ops.ac9_cloth_sim.center_align()
            self.report({'WARNING'}, MSG.message("{0}: mirrored that way already", name))
            return {'CANCELLED'}
        src = DR.twin_of(sp, turned)
        pl = sp.get('placement', {})
        placed = [n for n in (src, turned) if n in pl]
        if src in pl and turned in pl:
            set_pair_middle(sp, src, turned, self.plane)
            keep = {k: pl[turned][k] for k in ('unlinked',) if k in pl[turned]}
            linked = frozenset((src, turned)) in {frozenset(p) for p in S.linked_twins(sp)}
            pl[turned] = dict(S.mirrored_placement(pl[src], S.Outline(DR.piece(sp, src)), S.Outline(DR.piece(sp, turned)),
                                                   pose='mirror' if linked else pl[turned].get('pose'),
                                                   cx=S.mirror_center(sp, self.plane, src), guides=sp.get('guides')),
                                            **keep)
        # the garment carried over the turn only when the pair is in its result (a pair Reset or placed after it is
        # made again from its placement below)
        from . import dress as D_
        g_ = D_.garment(sp)
        in_g = g_ is not None and D_.has_result(g_) and {src, turned} <= (set(D_.garment_pieces(g_))
                                                                           - set(D_.reset_pieces(g_) or ()))
        note = DT.commit(context, sp, [turned], old_spec=spec if in_g else None, rigid={turned: rigid})
        sp = store.get(context)[0]
        r = rebuild_placement(context, sp, placed) if placed and PLV.objects(sp) else []
        overlay.invalidate()
        msg = MSG.message("{0} / {1}: mirrored {2}", src, turned, MSG.message(PLANE_DONE[self.plane]))
        self.report({'WARNING'} if r or note else {'INFO'}, msg + MSG.join("", (MSG.message("; ") + x for x in r + ([note] if note else []))))
        return {'FINISHED'}

    def _pair(self, context, spec, sel):
        """A Pair's plane (user 2026-11-17): set on both, the pattern left as drawn; the partner placed again as the
        active one's mirror image across the new plane, the right way up however it is drawn."""
        from .core import draft as DR
        a, b = next(p for p in S.pair_relations(spec) if set(p) & set(sel))
        lead = SEL.lead(context)
        if lead == b or (lead not in (a, b) and b in sel and a not in sel):
            a, b = b, a
        sp = S.loads(S.dumps(spec))
        layout, _, changed = DR.set_pair_layout(sp, a, b, self.plane)
        if not changed:
            if off_center(spec, a):          # the plane is set but the pair laid flat has no center yet
                return bpy.ops.ac9_cloth_sim.center_align()
            self.report({'WARNING'}, MSG.message("{0}: mirrored that way already", a))
            return {'CANCELLED'}
        note = _layout_note(sp, a, b, layout)
        pl = sp.get('placement', {})
        placed = [n for n in (a, b) if n in pl]
        if a not in pl and b in pl:
            a, b = b, a
        if a in pl:
            set_pair_middle(sp, a, b, self.plane)
            # placed again as a's mirror image, its hand move too (as Mirror Placement): a hand move it had was made
            # for the old plane (a back panel turned over by hand to get it behind)
            pl[b] = S.mirrored_placement(pl[a], S.Outline(DR.piece(sp, a)), S.Outline(DR.piece(sp, b)),
                                         pose='mirror', cx=S.mirror_center(sp, self.plane, a), guides=sp.get('guides'))
        store.put(context, sp)
        # only the partner is made again: the active side stays as it is (its hand edits kept)
        placed = [n for n in placed if n == b] if a in pl else placed
        r = rebuild_placement(context, sp, placed) if placed and PLV.objects(sp) else []
        overlay.invalidate()
        msg = MSG.message("{0} / {1}: mirrored {2}", a, b, MSG.message(PLANE_DONE[self.plane]))
        lines = ([note] if note else []) + r
        self.report({'WARNING'} if r else {'INFO'}, msg + MSG.join('', (MSG.message("; ") + x for x in lines)))
        return {'FINISHED'}


def pair_of(spec, name):
    """(a, b) the pair `name` is in (a Mirror Copy's or a Pair's; a: its first, the one placed from), or None."""
    for a, b in S.pair_relations(spec):
        if name in (a, b):
            return a, b
    return None


class AC9_OT_SimCenterSelect(bpy.types.Operator):
    """Add the garment's mirror center to the selection: G moves it (the other side of each pair laid flat goes the opposite way), or, with the pieces, the whole garment"""
    bl_idname = "ac9_cloth_sim.center_select"
    bl_label = "Select Center"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None or S.garment_center(spec) is None:
            cls.poll_message_set(tx("No mirror center yet (made with the first pair laid flat)"))
            return False
        return True

    def execute(self, context):
        spec = sync(context)
        ob = PLV.garment_center_empty(context, spec)
        if ob is None:
            return {'CANCELLED'}
        _select_center(ob)
        return {'FINISHED'}


def _select_center(ob):
    """The garment's center empty (not a piece) added to the selection; the piece stays active, so the Tool tab keeps
    showing it."""
    ob.hide_set(False)
    ob.select_set(True)


def off_center(spec, name):
    """name's pair is laid flat but does not mirror about the garment's center: its own plane (an older file), or no
    center yet (paired before it was laid flat, or the plane never set)."""
    pr = pair_of(spec, name)
    if pr is None:
        return False
    pl = spec.get('placement', {})
    lead = next((n for n in pr if n in pl), None)
    return lead is not None and S._pair_flat(spec, lead) and not S.uses_center(spec, lead)


class AC9_OT_SimCenterAlign(bpy.types.Operator):
    """Mirror the selected piece's pair laid flat about the garment's center instead of the body's center or its own plane (a pair from an older file). Makes the center when there is none yet, at the middle of the two sides: the other side moves to the mirror image about the center"""
    bl_idname = "ac9_cloth_sim.center_align"
    bl_label = "Align to Center"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        if not any(off_center(spec, n) for n in selected_pieces(context)):
            cls.poll_message_set(tx("Select a pair laid flat that does not mirror about the garment's center"))
            return False
        return True

    def execute(self, context):
        spec = sync(context)
        PLV.leave_edit(context)
        sp = S.loads(S.dumps(spec))
        done, r = [], []
        for n in selected_pieces(context):
            pr = pair_of(sp, n)
            if pr is None or not off_center(sp, n) or pr in done:
                continue
            a, b = pr
            if a not in sp.get('placement', {}):
                a, b = b, a
            set_pair_middle(sp, a, b)
            S.set_mirror_at(sp, pr, None)
            done.append(pr)
        if not done:
            return {'CANCELLED'}
        heads = {a for a, _b in done}
        sp['placement'], _ = S.mirror_twins(sp, sources=heads)
        store.put(context, sp)
        names = [b for _a, b in done if b in sp['placement']]
        r = rebuild_placement(context, sp, names) if names and PLV.objects(sp) else []
        PLV.garment_center_empty(context, sp)
        overlay.invalidate()
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("Mirrored about the center: {0}", MSG.join(', ', (f"{a} / {b}" for a, b in done)))
                    + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


@PB.prepared_consumer
def rebuild_placement(context, spec, names, prepared_out=None, *, preparation=None):
    """Rebuild, reset and refold a committed placement within one derived-shape operation."""
    notes = show_start(context, spec, names, preparation=preparation)
    if notes is None:
        notes = remake(context, spec, names, prepared_out=prepared_out, preparation=preparation)
    notes += _reset_on_garment(context, spec, names, preparation=preparation)
    notes += refold_all(context, list(names), prepared=prepared_out[0] if prepared_out else None,
                        preparation=preparation)
    return notes


def _remade(context, spec, sp, lead):
    """sp stored and the pieces `lead` (with their pairs) made again as Place makes them: report lines."""
    lost = shape_kinds(spec, lead)
    edit_owner = store.edit_owner(context)
    layer = context.view_layer.as_pointer()
    active = context.view_layer.objects.active
    active_uid = int(active.session_uid) if active is not None else None
    active_piece = next((n for n, ob in PLV.objects(spec).items() if ob == active), None)
    try:
        with PB.operation(context) as preparation:
            try:
                store.write(context, sp, owner=edit_owner)
            except Exception:
                if edit_owner.matches(context, content=False):
                    body = S.dumps(sp)
                    if store.text(context).as_string() == body:
                        preparation.owned_bodies.add(body)
                raise
            PB.replan_source(preparation)
            store.refresh(context, sp)
            r = rebuild_placement(context, sp, lead, preparation=preparation)
            if not preparation.canceled:
                r += [tx("{0}: {1} dropped (placed again)", n, ', '.join(k)) for n, k in sorted(lost.items())]
            overlay.invalidate()
        if preparation.canceled:
            raise ValueError(str(preparation.failure) if preparation.failure is not None else '; '.join(r))
    except Exception:
        if context.view_layer.as_pointer() == layer and edit_owner.matches(context, content=True):
            context.view_layer.update()
            if context.view_layer.as_pointer() == layer and edit_owner.matches(context, content=True):
                restored = next((ob for ob in context.view_layer.objects if int(ob.session_uid) == active_uid), None)
                if restored is None and active_piece is not None:
                    restored = PLV.objects(store.get(context)[0]).get(active_piece)
                if active_uid is None or (restored is not None and context.view_layer.objects.get(restored.name) == restored):
                    SEL.restore_flags(context, dict(selected=SEL.objects(context), active=restored))
        raise
    return r


def _placed_lead(context, names):
    spec = sync(context)
    pl = spec.get('placement', {})
    return spec, lead_only(spec, [n for n in names if n in pl])


def set_tilt(context, names, deg=None, turn=0.0):
    """The placed pieces `names` tilted to `deg` about the line round their guide through their anchor, or by `turn`
    from their own (Tilt and Flip Up/Down, user 2026-11-01, DECISIONS cloth-sim-collar-flip-2026-11-01): a collar's
    outer edge, low in the pattern, goes next to the neck at 180. Their pairs follow. Nothing else changes (user
    2026-11-01: folds and the rest by hand). (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    for n in lead:
        sp['placement'][n] = with_tilt(sp['placement'][n], deg if deg is not None
                                       else float(sp['placement'][n].get('tilt', 0.0)) + turn)
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


def flip_flat(flat, gd=None):
    """A flat frame turned over where it lies (about its +y): the piece's face the other way, seen mirrored. Lying on
    a face of one of the guides gd (a box's wall): onto the other side of that face too, as a wrapped piece goes to
    the inside of its cylinder (user 2026-12-11: Flip Over did nothing useful on a box) -- the ground, the body and
    other surfaces have no other side to go to."""
    R = np.asarray(flat['R'], float)
    out = dict(flat, R=[[round(float(v), 6) + 0.0 for v in r] for r in (-R[0], R[1], -R[2])])
    if gd:
        from .core import guide_shape as GS
        o, n = np.asarray(flat['o'], float), R[2] / np.linalg.norm(R[2])
        fh = GS.ray_face(gd, o, -n, False) or GS.ray_face(gd, o, -n, True)
        if fh is not None and fh[3] <= FLIP_REACH:
            out['o'] = [round(float(v), 3) + 0.0 for v in o - 2.0 * fh[3] * n]
    return out


FLIP_REACH = 3.0 * LIFT_FLAT    # mm: a flat piece this near a guide's face lies on it (Flip Over takes it through)


def set_flip(context, names):
    """The placed pieces `names` turned over where they are (Flip Over, user 2026-12-11: a lining made from a copy
    of the outside, turned over and moved in): a flat piece about its own up line, a wrapped one onto the inside of its
    guide (its face in) or back out. Their pairs follow. (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    for n in lead:
        p = sp['placement'][n]
        if S.is_flat(p):
            sp['placement'][n] = dict(p, flat=flip_flat(p['flat'], TB.placement_guides(context, sp)))
        elif S.inside(p):
            sp['placement'][n] = {k: v for k, v in p.items() if k != 'inside'}
        else:
            sp['placement'][n] = dict(p, inside=True)
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


def set_turn(context, names, deg=None, turn=0.0):
    """The pieces `names` laid flat turned to `deg` about their face's normal at their anchor, or by `turn` from their
    own (AC9 Piece's Turn and +90, user 2026-11-11: a flat piece had nowhere to say "turned 90"). Where they lie and
    their face kept; their pairs follow as mirror images. (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    lead = [n for n in lead if S.is_flat(spec['placement'][n])]
    if not lead:
        return None, tx("Lay the piece flat first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    for n in lead:
        p = sp['placement'][n]
        to = deg if deg is not None else BA.flat_turn(p['flat']) + turn
        to = (float(to) + 180.0) % 360.0 - 180.0
        sp['placement'][n] = dict(p, flat=BA.turn_flat(p['flat'], to))
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


def set_ring(context, names, k=None):
    """The placed pieces `names` laid at a ring k times their own length's (AC9 Piece's Ring Size, user 2026-11-02,
    DECISIONS cloth-sim-ring-size-2026-11-02), or None: Auto, pushed out until clear of the body where it is now (its
    hand move in) -- measured again here. Their pairs follow. (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    lead = [n for n in lead if not S.is_flat(sp['placement'][n])]
    if not lead:
        return None, tx("Place the piece on a guide first")
    for n in lead:
        p = {k_: v for k_, v in sp['placement'][n].items() if k_ != 'ring'}
        if k is not None:
            p['ring'] = round(float(k), 3)
        sp['placement'][n] = p
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


_KEEP = object()


def set_ends(context, names, ends=_KEEP, overlap=_KEEP):
    """The placed pieces `names` given Ends ('open' | 'closed' | 'left' | 'right', closure.ENDS) and / or an overlap
    (mm; None: Auto, from the seam or button joining the ends, else 0) -- AC9 Piece's Ends and Overlap (user
    2026-11-22). Open drops the Ring Size; their pairs follow (left / right turned over for a pair drawn mirrored).
    (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    lead = [n for n in lead if not S.is_flat(sp['placement'][n])]
    if not lead:
        return None, tx("Place the piece on a guide first")
    for n in lead:
        p = dict(sp['placement'][n])
        if ends is not _KEEP:
            p['ends'] = ends
            if ends == 'open':
                p.pop('ring', None)
            else:                                 # Wrap is for open pieces (a closed one's radius is its length's)
                p.pop('wrap', None)
                p.pop('wrap_b', None)
        if overlap is not _KEEP:
            if overlap is None:
                p.pop('overlap', None)
            else:
                p['overlap'] = round(max(0.0, float(overlap)), 2)
        sp['placement'][n] = p
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


def set_wrap(context, names, top=_KEEP, bottom=_KEEP):
    """The open placed pieces `names` given Wrap `top` and / or Wrap, Bottom `bottom` (shares: 1.0 round their guide's
    cylinder, 0.0 flat where placed; bottom None: the same as the top) -- AC9 Piece's Wrap (user 2026-11-30: a long
    skirt's hem went round its other panels; less wrap below lays it flatter, a cone, never stretched). 100 % and
    the same below drops both keys (as the files before). Their pairs follow. (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    lead = [n for n in lead if not S.is_flat(sp['placement'][n])
            and sp['placement'][n].get('ends', 'open') == 'open']
    if not lead:
        return None, tx("Wrap is for open pieces on a guide")
    for n in lead:
        p = dict(sp['placement'][n])
        if top is not _KEEP:
            p['wrap'] = round(min(1.0, max(0.0, float(top))), 4)
        if bottom is not _KEEP:
            if bottom is None:
                p.pop('wrap_b', None)
            else:
                p['wrap_b'] = round(min(1.0, max(0.0, float(bottom))), 4)
        if float(p.get('wrap', 1.0)) == 1.0:
            p.pop('wrap', None)
            if 'wrap_b' in p and float(p['wrap_b']) == 1.0:
                p.pop('wrap_b', None)
        sp['placement'][n] = p
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


def fit_wrap(context, names):
    """Wrap, Bottom of the open placed pieces `names` from their pattern (body_axes.fit_bottom: a fan-shaped piece
    rolled into a cone with its top edge level), their Wrap kept -- AC9 Piece's Fit to Pattern (user 2026-11-30: the
    values that suited a long skirt's two panels, 62 % and 71 %, were hard to find by hand). Pressed only, nothing
    follows by itself. (pieces, report lines), or (None, why)."""
    from .core import body_axes as BA
    spec, outlines = store.get(context)
    if spec is None:
        return None, tx("Place the piece first")
    pl = spec.get('placement', {})
    todo = [n for n in names if n in pl and n in outlines and not S.is_flat(pl[n])
            and pl[n].get('ends', 'open') == 'open']
    if not todo:
        return None, tx("Wrap is for open pieces on a guide")
    done, lines = [], []
    for n in todo:
        p = pl[n]
        B = np.asarray(S.spun(p, outlines[n].B), float) - np.asarray(p['anchor'], float)
        wt = BA.wrap_of(p)[0]
        wb = round(BA.fit_bottom(B, wt), 2)
        r = set_wrap(context, [n], bottom=wb)
        if r[0] is None:
            lines.append(r[1])
            continue
        done += r[0]
        lines += list(r[1] or [])
        lines.append(tx("{0}: Wrap, Bottom {1}%", n, f"{wb * 100:.0f}"))
    return (done or None), lines


def move_placed(context, names, theta=None, h=None, *, absolute=False):
    """The placed pieces `names` moved to the active one's angle round its guide `theta` (deg) or height `h` (mm), the
    others by as much (AC9 Piece's Around / Height, user 2026-11-01: the angle changed without the height, which a
    drag could not do). Their pairs follow. (pieces, report lines), or (None, why)."""
    spec, lead = _placed_lead(context, names)
    if not lead:
        return None, tx("Place the piece first")
    PLV.leave_edit(context)
    sp = S.loads(S.dumps(spec))
    pl = sp['placement']
    a = pl[lead[0]]
    dth = 0.0 if theta is None else float(theta) - float(a['theta'])
    dh = 0.0 if h is None else float(h) - float(a['h'])
    for n in lead:
        to_theta = float(theta) if absolute and theta is not None else float(pl[n]['theta']) + dth
        to_h = float(h) if absolute and h is not None else float(pl[n]['h']) + dh
        pl[n] = dict(pl[n], theta=round(to_theta, 3), h=round(to_h, 3))
    sp['placement'], _ = S.mirror_twins(sp, sources=set(lead))
    return lead, _remade(context, spec, sp, lead)


class AC9_OT_SimFlipUpDown(bpy.types.Operator):
    """Tilt the selected placed pieces 180 degrees more about the line round their guide: upside down, a collar's outer edge next to the neck (again: back). Their pairs follow"""
    bl_idname = "ac9_cloth_sim.flip_up_down"
    bl_label = "Flip Up/Down"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        if not any(n in spec.get('placement', {}) for n in selected_pieces(context)):
            cls.poll_message_set(tx("Place the piece first"))
            return False
        return True

    def execute(self, context):
        done, r = set_tilt(context, selected_pieces(context), turn=180.0)
        if done is None:
            self.report({'WARNING'}, r)
            return {'CANCELLED'}
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("Flipped up/down: {0}", MSG.join(', ', done)) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


class AC9_OT_SimFlipOver(bpy.types.Operator):
    """Turn the selected placed pieces over where they are: one laid flat shows its back (on a guide's face it goes to
    the other side of the face), one round a guide goes onto the inside of it, its face in (a lining), or back out.
    Their pairs follow"""
    bl_idname = "ac9_cloth_sim.flip_over"
    bl_label = "Flip Over"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        if not any(n in spec.get('placement', {}) for n in selected_pieces(context)):
            cls.poll_message_set(tx("Place the piece first"))
            return False
        return True

    def execute(self, context):
        done, r = set_flip(context, selected_pieces(context))
        if done is None:
            self.report({'WARNING'}, r)
            return {'CANCELLED'}
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("Flipped over: {0}", MSG.join(', ', done)) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


class AC9_OT_SimFitWrap(bpy.types.Operator):
    """Set Wrap, Bottom of the selected open placed pieces from their pattern: a fan-shaped piece (a flared skirt's panel) rolled into a cone with its top edge level. Their pairs follow"""
    bl_idname = "ac9_cloth_sim.fit_wrap"
    bl_label = "Fit to Pattern"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        if not any(n in spec.get('placement', {}) for n in selected_pieces(context)):
            cls.poll_message_set(tx("Place the piece first"))
            return False
        return True

    def execute(self, context):
        done, r = fit_wrap(context, selected_pieces(context))
        if done is None:
            self.report({'WARNING'}, r if isinstance(r, str) else MSG.join('; ', r))
            return {'CANCELLED'}
        self.report({'INFO'}, MSG.join('; ', r))
        return {'FINISHED'}


class AC9_OT_SimTurnFlat90(bpy.types.Operator):
    """Turn the selected pieces laid flat 90 degrees more on the face they lie on (counter-clockwise seen from that side). Their pairs follow"""
    bl_idname = "ac9_cloth_sim.turn_flat_90"
    bl_label = "Turn 90"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        pl = spec.get('placement', {})
        if not any(S.is_flat(pl.get(n)) for n in selected_pieces(context)):
            cls.poll_message_set(tx("Lay the piece flat first"))
            return False
        return True

    def execute(self, context):
        done, r = set_turn(context, selected_pieces(context), turn=90.0)
        if done is None:
            self.report({'WARNING'}, r)
            return {'CANCELLED'}
        self.report({'WARNING'} if r else {'INFO'},
                    MSG.message("Turned 90 degrees: {0}", MSG.join(', ', done)) + MSG.join('', (MSG.message("; ") + x for x in r)))
        return {'FINISHED'}


class AC9_OT_SimMoveOutside(bpy.types.Operator):
    """Move the selected pieces 8 mm outward, keeping their shape. A pair moves with its mirror. Press again to move them farther. Pieces that land in the body or through other cloth are moved anyway, and said"""
    bl_idname = "ac9_cloth_sim.move_outside"
    bl_label = "Move Outside"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        spec = store.get(context)[0]
        if spec is None:
            return False
        # why it is gray, on the Tool tab's button (it shows grayed there, user 2026-12-15)
        if context.scene.ac9_cloth_sim.body is None:
            cls.poll_message_set(tx("Set the body first (Body panel)"))
            return False
        if _dress_running():
            cls.poll_message_set(tx("Not while a simulation runs"))
            return False
        if not selected_pieces(context):
            cls.poll_message_set(tx("Select a piece first"))
            return False
        return True

    def execute(self, context):
        from . import outside as OUT, say
        names = selected_pieces(context)
        try:
            rows = OUT.move_selected(context, names)
        except ValueError as exc:
            overlay.invalidate()
            self.report({'WARNING'}, MSG.exception_message(exc))
            return {'CANCELLED'}
        overlay.invalidate()
        notes = [r['note'] for r in rows.values() if r.get('note')]
        moved = [MSG.message("{0} {1} out", n, U.fmt(context, r['distance'])) for n, r in rows.items()]
        self.report({'INFO'}, MSG.message("Moved outside: {0}", MSG.join('; ', moved)))
        for line in notes:                  # a warning too, and kept in the views until the next press
            say.caution(self, line)
        return {'FINISHED'}


CLASSES = (AC9_OT_SimDetectGuides, AC9_OT_SimPlace, AC9_OT_SimClearPlacement, AC9_OT_SimUnplace, AC9_OT_SimShowPlaced,
           AC9_OT_SimResetPlaced, AC9_OT_SimUnlinkPair, AC9_OT_SimUnpair, AC9_OT_SimPair, AC9_OT_SimSetPose,
           AC9_OT_SimMirrorPose, AC9_OT_SimSwapSides, AC9_OT_SimFlipUpDown, AC9_OT_SimFlipOver, AC9_OT_SimFitWrap, AC9_OT_SimTurnFlat90, AC9_OT_SimMoveOutside,
           AC9_OT_SimPairPlane, AC9_OT_SimCenterSelect, AC9_OT_SimCenterAlign)


def register():
    for c in CLASSES:
        bpy.utils.register_class(c)


def unregister():
    for c in reversed(CLASSES):
        bpy.utils.unregister_class(c)
