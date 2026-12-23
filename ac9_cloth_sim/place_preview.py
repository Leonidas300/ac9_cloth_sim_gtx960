# SPDX-License-Identifier: GPL-3.0-or-later
"""3D Placement, before a press: where a hold here would put the picked pieces -- the face or the side of the guide
they go on, the snap mark and the pieces' outlines, thinner than once pressed (user 2026-12-11: with pieces picked,
a press to grab them made them jump to the cursor; nothing showed where they would go).

The same hit, row and outline as the drag: placement.AC9_OT_SimPlace's own methods run on a plain holder (Probe),
and the press's own tests (toolbar.hold_places, placement.press_target) say whether a hold here places at all and
whether it slides placed pieces from where they are (then nothing is shown: they do not jump). Nothing is written,
reported or put in the header: the hover only draws (Fable docs/reviews/REVIEW_fable_hover_place_preview_2026-12-11.md).

The outline is the costly part (place_candidate.build): made again only when where the pieces go changed, at once
when the last one was quick, else once the mouse stops for WAIT_S. Each preview carries a stamp (the pattern, the
selection, Inside, the work mode, a run, the area and the view); drawn only while it still matches."""
import json
import time

import bpy

_p = {'probe': None, 'stamp': None, 'key': None, 'ms': None, 'warm': False, 'cache': {}, 'cache_for': None,
      'pending': None, 'recent': [], 'fast': False}
FAST_MS = 30.0          # outlines made in this long or less (the median of the last 3) are made again while the mouse moves
SLOW_MS = 45.0          # ... until that median is over this: one slow build (a collection, another program) does not
                        # switch to waiting, which dropped the outline on every move (it showed and went, 2026-12-15)
WAIT_S = 0.12           # else once the mouse has stopped this long
THIN, FAINT = 1.5, 0.6  # the hover's outline: width (px) and alpha, against 3 px and 1 once pressed
_COPIED = ('_hit', '_turn_hit', '_slide_center', '_ground_ref', '_snap_ground', '_snap_face', '_fill', '_placements',
           '_fix_kind', '_update_candidate', '_draw')


class Probe:
    """The drag's state before a press (AC9_OT_SimPlace.invoke's, nothing bound, nothing written)."""


def _methods():
    if not hasattr(Probe, '_hit'):
        from .placement import AC9_OT_SimPlace
        for n in _COPIED:
            setattr(Probe, n, AC9_OT_SimPlace.__dict__[n])


def _running():
    from . import placement as PL
    try:
        return bool(PL._dress_running())
    except Exception:                       # noqa: BLE001 -- no run state: not running
        return False


def stamp(context):
    """What a preview was made for; one that no longer matches is not drawn (undo, another selection, Inside
    switched, the view turned with the mouse still, a run started)."""
    from . import selection as SEL, store, work_mode as WM
    rv3d = context.region_data
    view = tuple(round(v, 5) for row in rv3d.view_matrix for v in row) if rv3d is not None else None
    return (store._cache.get('key'), tuple(SEL.pieces(context)),
            bool(getattr(context.scene.ac9_cloth_sim, 'place_inside', False)), WM.current(context), _running(),
            context.area.as_pointer() if context.area else None, view)


def clear(context=None):
    had = _p['probe'] is not None
    _p.update(probe=None, stamp=None, key=None)
    _cancel_wait()
    if had and context is not None and context.area:
        context.area.tag_redraw()


def _cancel_wait():
    if _p['pending'] is not None:
        try:
            bpy.app.timers.unregister(_p['pending'])
        except ValueError:
            pass
        _p['pending'] = None


def hover(context, event):
    """The Place tool's hover: make or keep the preview for the mouse at event. True when pieces are picked (for the
    note by the cursor). Any failure shows nothing."""
    from . import selection as SEL
    picked = SEL.any_pieces(context)
    try:
        if not picked or not _show(context, event):
            clear(context)
    except Exception as exc:                # noqa: BLE001 -- the hover never stops the mouse: nothing shown
        _p['error'] = repr(exc)             # kept for a bug report and the tests, never shown
        clear(context)
    return picked


def warm(context):
    """A pick in the pattern: start making the garment's mesh on a background thread (dress.prewarm_build), as the
    hover's first outline will read it -- the pieces not placed yet given a placement (where does not change the
    flat mesh, only which pieces and seams are in it). A piece never meshed took 0.7 s on that first outline (one
    450 x 600 mm piece), the main thread stopped; a placed piece picked first after opening a pants, 1.7 s (the
    placed pieces' mesh). Anything wrong: nothing started (the hover makes it itself)."""
    from . import dress as D, selection as SEL, store
    from .core import prepare_plan as PPL
    try:
        spec = store.get(context)[0]
        if spec is None or not SEL.pieces(context):
            return False
        if D.placed_h(context) != context.scene.ac9_cloth_sim.mesh_size:
            return False                    # made at once; the thread is the simulation's mesh's (draft_tool.prewarm_later)
        new = [n for n in SEL.pieces(context) if n not in spec.get('placement', {})]
        guides = spec.get('guides') or {}
        if new and not guides:
            return False
        g = 'torso' if 'torso' in guides else (sorted(guides)[0] if guides else None)
        sp = dict(spec, placement=dict(spec.get('placement', {}),
                                        **{n: dict(guide=g, theta=0.0, h=0.0, anchor=[0.0, 0.0]) for n in new}))
        props = context.scene.ac9_cloth_sim
        inputs = PPL.resolve(sp, props, environ=None if bpy.app.background else {})
        return bool(D.prewarm_build(inputs.spec, props.mesh_size))
    except Exception as exc:                # noqa: BLE001 -- only a head start: the hover makes the mesh itself
        _p['error'] = repr(exc)
        return False


def _probe(context, spec, outlines, sel, ctrl):
    from . import placement as PL, store
    _methods()
    pr = Probe()
    pr.spec, pr.outlines = spec, outlines
    pr.guides = spec.get('guides') or {}
    pr.kind, pr.pressed, pr.dragged = None, False, False
    pr.inside = bool(context.scene.ac9_cloth_sim.place_inside)
    pr.move_flat, pr._drag_guide, pr._drag_face_guide, pr._turn = False, None, None, None
    pr.ctrl, pr.snap_at = bool(ctrl), None
    pr.rel, pr.rel_guide, pr.press, pr.drag_piece = None, None, None, None
    pr.anchors = {pc: PL.piece_anchor(outlines[pc]) for pc in sel}
    pr._candidate_key, pr._candidate = None, {}
    pr._in_body = False                     # the outline only: never committed, the drag makes its own
    pr._source_owner = store.edit_owner(context)
    return pr


def _show(context, event):
    """True when a preview is up for this mouse position."""
    from . import placement as PL, store, toolbar as TB, work_mode as WM
    if context.area is None or context.region_data is None or TB.in_pattern_view(context):
        return False
    if WM.current(context) != WM.NORMAL:
        return False                        # editing guides: a click picks a cylinder there, it places nothing
    if not TB.holding(context):
        return _why('not held')             # let go (placed, Esc): the next click picks, nothing follows the cursor
    spec, outlines = store.get(context)
    if spec is None:
        return _why('no pattern')
    x, y = event.mouse_region_x, event.mouse_region_y
    under = TB.under(context, x, y)
    if not TB.hold_places(context, under[0], event):
        return _why('no hold here: ' + str(under[0]))
    selected, _worn = PL.split_worn(spec, PL.selected_pieces(context))
    if not selected:
        return _why('only worn pieces')
    tg = PL.press_target(context, spec, selected, x, y, under=under)
    if PL.moves_from_where_it_is(spec, tg['piece']):
        return _why('slides from where it is')     # pressed here they slide from where they are: no jump to show
    st = stamp(context)
    if _p['cache_for'] != st[:2]:
        # another pattern or selection: the outlines' cache is stale. Another pick: its first outline is made at once unless its mesh is being made behind (warm; then it waits
        # for the mouse to stop, as the first after opening a file: 1.7 s on a pants). Before, every pick's first
        # waited: on a pants the outline did not follow the mouse until it stopped once, though it took 0.1-0.2 s
        _p['cache'], _p['cache_for'], _p['ms'], _p['recent'], _p['fast'] = {}, st[:2], None, [], True
    pr = _probe(context, spec, outlines, tg['sel'], event.ctrl)
    pr.hit = pr._hit(context, x, y)
    if pr.hit is None:
        return _why('nothing to place on')
    key = json.dumps([pr._placements(pr.hit), st[:5]], sort_keys=True, default=str)
    old, made = _p['probe'], True
    if key == _p['key'] and old is not None:
        pr._candidate = old._candidate             # the same place: the same outline
    elif _p['warm'] and _p['fast'] and not st[4] and not ('inputs' not in _p['cache'] and _meshing()):
        _build(context, pr)
    else:
        made = False
    _p.update(probe=pr, stamp=st, key=key if made else None)
    if not made:
        _wait(context, pr, key, st[4])
    context.area.tag_redraw()
    return True


def _meshing():
    """A mesh being made behind (warm): the first outline would wait for it with the mouse stopped."""
    from . import dress as D
    return D.prewarm_running() and D.placed_h(bpy.context) == bpy.context.scene.ac9_cloth_sim.mesh_size


def _why(text):
    """Why no preview shows here (read by the tests and a bug report, never shown). False."""
    _p['why'] = text
    return False


def _build(context, pr):
    pr._candidate_cache = _p['cache']
    cold = 'inputs' not in _p['cache']      # the first after picking reads the pattern and the body (0.7-0.9 s)
    t0 = time.perf_counter()
    pr._update_candidate(context)
    _p['ms'] = (time.perf_counter() - t0) * 1000.0
    _p['warm'] = True
    if cold:
        _p['fast'] = True                   # says nothing of the next ones (7-9 ms on 1-4 pieces): try them at once
        return
    _p['recent'] = (_p['recent'] + [_p['ms']])[-3:]
    med = sorted(_p['recent'])[len(_p['recent']) // 2]
    _p['fast'] = med <= FAST_MS or (_p['fast'] and med <= SLOW_MS)


def _wait(context, pr, key, running):
    """The outline once the mouse stops: the fill and snap mark now, the outline from a timer WAIT_S later."""
    _cancel_wait()
    if running:
        return                              # a run: the fill and the mark only
    win, area, region = context.window, context.area, context.region
    ptrs = (win.as_pointer() if win else None, area.as_pointer(), region.as_pointer())

    def later():
        _p['pending'] = None
        if _p['probe'] is not pr:
            return None                     # the mouse moved on: that preview is gone
        w, a, r = _find(ptrs)
        if a is None:
            return None
        try:
            with bpy.context.temp_override(window=w, area=a, region=r):
                if stamp(bpy.context)[:5] != _p['stamp'][:5]:
                    return None
                _build(bpy.context, pr)
                _p['key'] = key
        except Exception:                   # noqa: BLE001 -- nothing shown
            pr._candidate = {}
        a.tag_redraw()
        return None
    _p['pending'] = later
    bpy.app.timers.register(later, first_interval=WAIT_S)


def _find(ptrs):
    for w in bpy.context.window_manager.windows:
        if ptrs[0] is not None and w.as_pointer() != ptrs[0]:
            continue
        for a in w.screen.areas:
            if a.as_pointer() == ptrs[1]:
                for r in a.regions:
                    if r.as_pointer() == ptrs[2]:
                        return w, a, r
    return None, None, None


def now(context, event):
    """The press (toolbar's PLACE click): the preview made for here now, so what shows while held is what goes."""
    pr = _p['probe']
    if pr is None or _p['pending'] is None:
        return                              # none, or its outline is made already
    try:
        _cancel_wait()
        if not _p['stamp'][4]:
            _build(context, pr)
            _p['key'] = None
            context.area.tag_redraw()
    except Exception:                       # noqa: BLE001 -- nothing shown
        clear(context)


def draw(context):
    """Drawn from pre_click's handler: the preview when it is still for this area and view."""
    pr = _p['probe']
    if pr is None or context.area is None:
        return
    try:
        if stamp(context) != _p['stamp']:
            return
    except Exception:                       # noqa: BLE001
        return
    pr._draw(context, THIN, FAINT)
