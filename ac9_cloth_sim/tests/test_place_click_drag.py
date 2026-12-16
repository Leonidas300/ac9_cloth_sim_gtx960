# SPDX-License-Identifier: GPL-3.0-or-later
"""The Place tool's press (toolbar.AC9_OT_SimPlacePress) and the 3D box select of pieces (box_pieces, Whole Pieces).

A click only selects: on a placed piece or a dressed piece it picks that piece (Shift adds); on the body, the ground or
empty space in 3D it keeps the selection (with pieces selected, a note says to hold or drag), on the pattern's plane it
drops it (Shift: keeps it). A press held HOLD_S or moved past the drag threshold is a drag, wherever it is pressed in
3D (not on the pattern's plane): Place starts with the press event (from_press); a hold let go on a placed piece without
moving changes nothing. The press's window timer is removed on every way out (_timers). A click never places, and leaves no undo step (it ends CANCELLED, what it picked kept). A drag from the dressed garment does not move it (it is a surface to
place on); pieces being worn are left out of a placing drag (split_worn). A placed piece slides on its guide wherever it
is held (body_axes.ray_nearest). The box picks placed pieces and the dressed garment's pieces one by one (SET / ADD /
SUB), and a box over nothing picks nothing.

The modal parts (the move past the drag threshold, the release) need a window; here the press's click and drag
decisions are called directly, as its modal calls them.

Run: blender -b --factory-startup --python tests/test_place_click_drag.py -- <parent of ac9_cloth_sim> [out.json]
"""
import inspect
import json
import sys
import types
import unittest
from unittest.mock import Mock, patch
from pathlib import Path

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.path.insert(0, ARGS[0] if ARGS else str(Path(__file__).resolve().parents[2]))

import bpy                                                   # noqa: E402
from mathutils import Matrix                                 # noqa: E402
import ac9_cloth_sim                                         # noqa: E402
from ac9_cloth_sim import (selection as SEL, toolbar as TB, pattern_view as PV, placed_view as PLV,  # noqa: E402
                           piece_move as PM, store as ST, dress as D, box_pieces as BX,
                           placement as PL, messages as MSG)
from ac9_cloth_sim.core import spec as S, draft as DR, body_axes as BA  # noqa: E402
import numpy as np                                           # noqa: E402

PLACED = ('A',)
WORN = ('C', 'E')
ALL = ('A', 'B', 'C', 'E')
SIZE = 1000                     # region pixels; the view looks along +Y, 1 m across: x -> px, z -> py


def setUpModule():
    ac9_cloth_sim.register()


def tearDownModule():
    try:
        ac9_cloth_sim.unregister()
    except Exception:                                       # noqa: BLE001 -- teardown only
        pass


class _View:
    """bpy.context with a front orthographic 3D view (region, region_data) and no space (every object allowed)."""
    region = types.SimpleNamespace(width=SIZE, height=SIZE, type='WINDOW')
    # x in [-0.5, 0.5] m and z in [-0.5, 0.5] m fill the region
    region_data = types.SimpleNamespace(perspective_matrix=Matrix(((2, 0, 0, 0), (0, 0, 2, 0), (0, -1, 0, 0),
                                                                  (0, 0, 0, 1))))
    space_data = None

    def __getattr__(self, name):
        return getattr(bpy.context, name)


class _Ctx:
    """A context with a few fields of its own; the rest is bpy.context's."""
    def __init__(self, **kw):
        self.__dict__.update(kw)

    def __getattr__(self, name):
        return getattr(bpy.context, name)


def px(x, z):
    return ((x * 2) * 0.5 + 0.5) * SIZE, ((z * 2) * 0.5 + 0.5) * SIZE


def box(x0, z0, x1, z1):
    (a, b), (c, d) = px(x0, z0), px(x1, z1)
    return (min(a, c), min(b, d), max(a, c), max(b, d))


class PlaceClickDrag(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        ctx = bpy.context
        spec = S.new_spec('PlaceClickDrag')
        for i, n in enumerate(ALL):
            DR.add_polygon(spec, [[i * 100, 0], [i * 100 + 30, 0], [i * 100, 30]], name=n)
            # placed, as every piece shown on a dressed garment is (an unplaced piece is not drawn from the result)
            spec['placement'][n] = {'guide': S.FLAT, 'flat': {'o': [i * 100, 0, 0], 'R': [[1, 0, 0], [0, 1, 0], [0, 0, 1]]},
                                    'anchor': [i * 100, 0]}
        ST.new_text(ctx, spec['name'])
        ST.text(ctx).write(S.dumps(spec))
        ST.invalidate()
        spec, outlines = ST.get(ctx)
        PV.rebuild(ctx, spec, outlines)
        # the flat pattern sits far off the 3D view's boxes (it is not what these tests box)
        for ob in PV.piece_objects().values():
            ob.location.z += 5.0
        me = bpy.data.meshes.new('PCD_placed_A')
        me.from_pydata([(-0.40, 0, 0.0), (-0.35, 0, 0.0), (-0.40, 0, 0.05)], [], [(0, 1, 2)])
        ob = bpy.data.objects.new('PCD_placed_A', me)
        PLV._collection(ctx).objects.link(ob)
        ob[PLV.PROP] = 'A'
        ob[PLV.GARMENT_PROP] = spec['name']
        ob[PLV.ORG_PROP] = [0, 0, 0]
        cls.placed = ob
        # the dressed garment: piece C round x = 0.0, piece E round x = 0.3
        me = bpy.data.meshes.new('PCD_garment')
        me.from_pydata([(0.0, 0.2, 0.0), (0.05, 0.2, 0.0), (0.0, 0.2, 0.05),
                        (0.3, 0.2, 0.0), (0.35, 0.2, 0.0), (0.3, 0.2, 0.05)], [], [(0, 1, 2), (3, 4, 5)])
        g = bpy.data.objects.new(D.garment_name(spec), me)
        ctx.scene.collection.objects.link(g)
        g['ac9_piece_names'] = json.dumps(list(WORN))
        g[D.JOB_MISSING_PROP] = True         # dressed (its result is its own mesh): its pieces are worn
        a = me.attributes.new(name='ac9_piece', type='INT', domain='FACE')
        a.data.foreach_set('value', [0, 1])
        cls.g = g
        cls.other = bpy.data.objects.new('PCD_other', bpy.data.meshes.new('PCD_other'))
        ctx.scene.collection.objects.link(cls.other)
        ctx.view_layer.update()

    def setUp(self):
        PM.clear(bpy.context)
        SEL.deselect_all(bpy.context)
        bpy.context.view_layer.update()

    def picked(self):
        bpy.context.view_layer.update()
        return sorted(SEL.ids(bpy.context))

    def press(self, kind, ob=None, idx=0, shift=False):
        """The press as the Place tool leaves it for its operator."""
        ev = types.SimpleNamespace(mouse_region_x=10, mouse_region_y=10, mouse_x=10, mouse_y=10, shift=shift,
                                   ctrl=False, alt=False, oskey=False, type='LEFTMOUSE', value='PRESS')
        op = types.SimpleNamespace(p=dict(kind=kind, ob=ob.name if ob is not None else None, idx=idx, event=ev))
        op._ob = lambda: bpy.data.objects.get(op.p['ob']) if op.p['ob'] else None
        return op

    def click(self, *a, **k):
        op = self.press(*a, **k)
        return TB.AC9_OT_SimPlacePress._click(op, bpy.context)

    # ---- a click selects, never places

    def test_click_on_the_pattern_plane_drops_the_selection(self):
        TB.select_piece(bpy.context, 'B')
        TB.select_object(bpy.context, self.placed, extend=True)
        self.other.select_set(True)
        self.assertEqual(self.picked(), ['A', 'B'])
        spec_before = ST.text(bpy.context).as_string()
        self.assertEqual(self.click('PLANE'), {'CANCELLED'})
        self.assertEqual(self.picked(), [])
        self.assertFalse(self.other.select_get())
        self.assertEqual(ST.text(bpy.context).as_string(), spec_before)   # nothing placed

    def test_click_on_empty_space_in_3d_deselects(self):
        # empty space (nothing under it, no guide, no ground to lay on) drops the selection, as in the pattern view
        # and Whole Pieces, with no note (user 2026-12-11: the drag note there was in the way)
        TB.select_piece(bpy.context, 'B')
        op = self.press('NONE', None)
        op.p['selection'] = ('B',)
        op.empty = True
        notes = []
        with patch.object(TB, 'flash', side_effect=lambda c, e, t: notes.append(t)):
            self.assertEqual(TB.AC9_OT_SimPlacePress._click(op, bpy.context), {'CANCELLED'})
        self.assertEqual(notes, [])
        self.assertEqual(self.picked(), [])
        self.assertEqual(TB._branch['name'], 'click_nothing')

    def test_click_on_nothing_in_3d_keeps_the_selection(self):
        # the body, a guide and the ground are where the pieces go, never a deselect (user 2026-11-30); with pieces
        # selected a short click says to hold or drag, for a few seconds (flash)
        for kind in ('NONE', 'BODY', 'OTHER'):
            TB.select_piece(bpy.context, 'B')
            spec_before = ST.text(bpy.context).as_string()
            op = self.press(kind, self.other if kind == 'OTHER' else None)
            op.p['selection'] = ('B',)
            notes = []
            with patch.object(TB, 'flash', side_effect=lambda c, e, t: notes.append(t)):
                self.assertEqual(TB.AC9_OT_SimPlacePress._click(op, bpy.context), {'CANCELLED'})
            self.assertEqual(notes, [TB.DRAG_NOTE], kind)
            self.assertEqual(self.picked(), ['B'], kind)
            self.assertEqual(TB._branch['name'], 'click_nothing_kept', kind)
            self.assertEqual(ST.text(bpy.context).as_string(), spec_before, kind)   # nothing placed

    def test_esc_deselects_what_is_held(self):
        # 3D Placement holds what was picked; Esc puts it down (deselects) -- no selection is left shown but not held
        # (user 2026-12-12: orange pieces looked held). Picking again holds
        TB.take_hold()
        TB.select_piece(bpy.context, 'B')
        self.assertTrue(TB.holding(bpy.context))
        TB.AC9_OT_SimPlaceEscape.invoke(types.SimpleNamespace(), bpy.context,
                                        types.SimpleNamespace(type='ESC', value='PRESS'))
        self.assertEqual(self.picked(), [])
        self.assertFalse(TB.holding(bpy.context))
        TB.select_piece(bpy.context, 'B')
        self.assertTrue(TB.holding(bpy.context))

    def test_right_click_lets_go_only_while_held(self):
        """Held, the tool's right click puts the pieces down (deselects) as Esc does and opens no menu; not held, it
        opens the menu and the selection stays (user 2026-12-16). Only one item on the key: Blender ran the later of
        two."""
        from ac9_cloth_sim import draft_tool as DT
        keys = [k for k in TB.AC9_WT_Place.bl_keymap if k[1]['type'] == 'RIGHTMOUSE']
        self.assertEqual([k[0] for k in keys], ['ac9_cloth_sim.context_menu'])
        menus = []
        real, real_hit = DT._open_menu, DT._menu_hit
        DT._open_menu = lambda: menus.append(1)
        DT._menu_hit = lambda *_a: None         # what is under the cursor: no view to ray in a test
        try:
            op = types.SimpleNamespace(tool='PLACE')
            ev = types.SimpleNamespace(type='RIGHTMOUSE', value='PRESS', mouse_x=0, mouse_y=0,
                                       mouse_region_x=0, mouse_region_y=0)
            TB.take_hold()
            TB.select_piece(bpy.context, 'B')
            self.assertTrue(TB.holding(bpy.context))
            DT.AC9_OT_SimContextMenu.invoke(op, bpy.context, ev)
            self.assertEqual(self.picked(), [])
            self.assertEqual(menus, [])
            TB.select_piece(bpy.context, 'B')
            TB.release_hold(bpy.context)                 # selected, not held: the menu
            DT.AC9_OT_SimContextMenu.invoke(op, bpy.context, ev)
            self.assertEqual(len(menus), 1)
        finally:
            DT._open_menu, DT._menu_hit = real, real_hit
            TB.take_hold()

    def test_a_held_press_places_at_once(self):
        # held, a press on the body (or anything that takes pieces) starts Place at once, with no hold to wait for
        TB.take_hold()
        TB.select_piece(bpy.context, 'B')
        op = self.press('BODY', None)
        op.p['selection'] = ('B',)
        op._drag_ = TB.AC9_OT_SimPlacePress._drag_.__get__(op)
        op._worn_note = lambda: None
        called = []
        with patch.object(TB, '_call', side_effect=lambda *a, **k: called.append(k) or {'FINISHED'}):
            r = TB.AC9_OT_SimPlacePress._drag(op, bpy.context, op.p['event'], branch='click_place')
        self.assertEqual(r, {'CANCELLED'})
        self.assertEqual(called, [dict(dragged=True, from_press=True)])

    def invoke_press(self, kind, ob=None):
        """The Place tool's press as AC9_OT_SimPlacePress.invoke receives it; returns (result, _call calls, handlers)."""
        ev = types.SimpleNamespace(mouse_region_x=10, mouse_region_y=10, mouse_x=10, mouse_y=10, shift=False,
                                   ctrl=False, alt=False, oskey=False, type='LEFTMOUSE', value='PRESS')
        TB._press.update(kind=kind, ob=ob.name if ob is not None else None, idx=0, event=ev)
        op = types.SimpleNamespace()
        for n in ('_ob', '_drag', '_drag_', '_end_timer', '_modal', '_click'):
            setattr(op, n, getattr(TB.AC9_OT_SimPlacePress, n).__get__(op))
        op._worn_note = lambda: None
        calls, handlers = [], []
        self.timers = []

        def add(t, window=None):
            self.timers.append(object())
            return self.timers[-1]
        wm = types.SimpleNamespace(modal_handler_add=lambda o: handlers.append(o), event_timer_add=add,
                                   event_timer_remove=lambda t: self.timers.remove(t))
        ctx = _Ctx(window_manager=wm, window=object())
        self.op, self.ctx = op, ctx
        pieces = SEL.pieces
        with patch.object(TB, '_call', side_effect=lambda *a, **k: calls.append((a[0], k)) or {'RUNNING_MODAL'}), \
                patch.object(SEL, 'pieces', side_effect=lambda c: pieces(bpy.context)), \
                patch.object(TB.store, 'text', side_effect=lambda c, _t=TB.store.text: _t(bpy.context)):
            r = inspect.unwrap(TB.AC9_OT_SimPlacePress.invoke)(op, ctx, None)   # past undo_guard / timing
        return r, calls, handlers

    def test_press_waits_for_click_hold_or_drag_everywhere(self):
        # the same everywhere in 3D (user 2026-11-30); the pattern's plane has no hold (no timer). The pieces were
        # let go (placed already): a press waits; held, it places at once (test_a_held_press_starts_place)
        for sel, kind, ob in (([], 'BODY', None), (['B'], 'BODY', None), (['B'], 'NONE', None),
                              (['B'], 'PLACED', self.placed), (['B'], 'GARMENT', self.g), (['B'], 'PLANE', None)):
            SEL.deselect_all(bpy.context)
            if sel:
                SEL.apply(bpy.context, sel, active=sel[0])
            TB.release_hold(bpy.context)
            live = TB._timers['live']
            r, calls, handlers = self.invoke_press(kind, ob)
            self.assertEqual(r, {'RUNNING_MODAL'}, kind)
            self.assertEqual(calls, [], kind)
            self.assertEqual(len(handlers), 1, kind)
            self.assertEqual(len(self.timers), 0 if kind == 'PLANE' else 1, kind)
            self.op._end_timer(self.ctx)
            self.assertEqual((TB._timers['live'] - live + (0 if kind == 'PLANE' else 1), self.timers),
                             (0 if kind == 'PLANE' else 1, []), kind)

    def test_pattern_view_only_selects(self):
        # the tool is shared by both views: in the pattern view a hold or a drag on its grid laid the pieces on it as on
        # the floor (user 2026-12-01). There a press never starts placing; an empty click drops the selection
        with patch.object(TB, 'in_pattern_view', return_value=True):
            live = TB._timers['live']
            SEL.apply(bpy.context, ['B'], active='B')
            r, calls, handlers = self.invoke_press('NONE')
            self.assertEqual((r, calls, len(self.timers), TB._timers['live']), ({'RUNNING_MODAL'}, [], 0, live))
            notes, placed = [], []
            move = types.SimpleNamespace(type='MOUSEMOVE', value='NOTHING', mouse_region_x=300, mouse_region_y=300)
            with patch.object(TB, 'flash', side_effect=lambda c, e, t: notes.append(t)), \
                    patch.object(TB, '_call', side_effect=lambda *a, **k: placed.append(a) or {'RUNNING_MODAL'}), \
                    patch.object(TB, 'drag_px', return_value=3):
                self.assertEqual(self.op._modal(self.ctx, move), {'CANCELLED'})
            self.assertEqual((placed, notes), ([], [TB.PATTERN_VIEW_NOTE]))
            self.assertEqual(self.picked(), ['B'])                      # a drag changes nothing
            op = self.press('NONE')
            op.p['selection'] = ('B',)
            op.pattern = True
            self.assertEqual(TB.AC9_OT_SimPlacePress._click(op, bpy.context), {'CANCELLED'})
            self.assertEqual(self.picked(), [])
        # Place itself refuses there too (started some other way)
        rep = []
        op = types.SimpleNamespace(report=lambda lv, msg: rep.append(msg))
        with patch.object(TB, 'in_pattern_view', return_value=True):
            self.assertEqual(PL.AC9_OT_SimPlace.invoke(op, bpy.context, types.SimpleNamespace()), {'CANCELLED'})
        self.assertEqual(len(rep), 1)

    def test_a_held_press_starts_place(self):
        # held (just picked), a press on anything that takes pieces starts Place at once; on the pattern's plane it
        # does not
        for kind, ob, places in (('BODY', None, True), ('PLACED', self.placed, True), ('PLANE', None, False)):
            SEL.apply(bpy.context, ['B'], active='B')
            TB.take_hold()
            r, calls, handlers = self.invoke_press(kind, ob)
            self.assertEqual([c[0] for c in calls], ['ac9_cloth_sim.place'] if places else [], kind)
            self.assertEqual(calls[0][1], dict(dragged=True, from_press=True)) if places else None
        TB.release_hold(bpy.context)

    def hold(self, kind, ob=None, held=1.0):
        SEL.apply(bpy.context, ['B'], active='B')
        TB.release_hold(bpy.context)
        self.invoke_press(kind, ob)
        self.op.t0 -= held
        calls = []
        tick = types.SimpleNamespace(type='TIMER', value='NOTHING', mouse_region_x=99, mouse_region_y=99)
        pieces, text = SEL.pieces, TB.store.text
        with patch.object(TB, '_call', side_effect=lambda *a, **k: calls.append((a[0], a[1], k)) or {'RUNNING_MODAL'}), \
                patch.object(SEL, 'pieces', side_effect=lambda c: pieces(bpy.context)), \
                patch.object(TB.store, 'text', side_effect=lambda c: text(bpy.context)):
            r = self.op._modal(self.ctx, tick)
        return r, calls

    def test_a_held_press_at_the_last_pick_goes_to_the_piece_behind(self):
        """Two pieces under one place (a placed piece A over the garment's piece E): the press/release path itself.
        The first click picks A and holds it; pressed again there, the press does not place -- its release picks E
        behind, then A again. Pressed elsewhere, the held piece is placed as before (user 2026-12-16: the hold had
        made the piece behind a pocket unreachable in 3D)."""
        from mathutils import Vector
        from ac9_cloth_sim import garment_mark as GM
        under = [dict(kind='PLACED', ob=self.placed, idx=0, name='A', loc=Vector((-0.38, 0, 0.01))),
                 dict(kind='GARMENT', ob=self.g, idx=1, name='E', loc=Vector((-0.38, 0.2, 0.01)))]
        TB._cycle.update(area=None, xy=None, keys=(), picked=None)
        with patch.object(TB, 'pieces_under', return_value=under), patch.object(GM, 'mark'), \
                patch.object(GM, 'mark_ray'), \
                patch.object(TB, 'region_2d_to_vector_3d', return_value=Vector((0, 1, 0))):
            self.click('PLACED', self.placed)
            self.assertEqual(self.picked(), ['A'])
            self.assertTrue(TB.holding(bpy.context))
            seen = []
            for _ in range(2):
                r, calls, handlers = self.invoke_press('PLACED', self.placed)
                self.assertEqual(calls, [])                         # not placed
                self.assertEqual(r, {'RUNNING_MODAL'})
                self.op.p['event'] = TB._press['event'] or self.op.p['event']
                self.assertEqual(TB.AC9_OT_SimPlacePress._click(self.op, bpy.context), {'CANCELLED'})
                seen.append(self.picked())
                self.assertTrue(TB.holding(bpy.context))
            self.assertEqual(seen, [['E'], ['A']])
            TB._cycle['xy'] = (200, 200)                            # pressed away from the last pick: placed
            r, calls, handlers = self.invoke_press('PLACED', self.placed)
            self.assertEqual([c[0] for c in calls], ['ac9_cloth_sim.place'])
        TB._cycle.update(area=None, xy=None, keys=(), picked=None)
        TB.release_hold(bpy.context)

    def test_hold_starts_place_from_the_press(self):
        live = TB._timers['live']
        for kind, ob in (('BODY', None), ('NONE', None), ('PLACED', self.placed), ('GARMENT', self.g)):
            r, calls = self.hold(kind, ob)
            self.assertEqual(r, {'CANCELLED'}, kind)              # Place holds the gesture from here
            self.assertEqual(len(calls), 1, kind)
            name, ev, kw = calls[0]
            self.assertEqual((name, kw), ('ac9_cloth_sim.place', dict(dragged=True, from_press=True)), kind)
            self.assertEqual((ev.mouse_region_x, ev.mouse_region_y), (10, 10), kind)   # where it was pressed
            self.assertEqual(TB._branch['name'], 'hold_place', kind)
            self.assertEqual((TB._timers['live'], self.timers), (live, []), kind)

    def test_a_short_hold_waits_and_other_timers_pass(self):
        r, calls = self.hold('BODY', held=0.0)
        self.assertEqual((r, calls), ({'PASS_THROUGH'}, []))
        self.op._end_timer(self.ctx)

    def test_every_way_out_removes_the_timer(self):
        live = TB._timers['live']
        modal = inspect.unwrap(TB.AC9_OT_SimPlacePress.modal)     # the try / finally, past the wrappers
        for ev in (types.SimpleNamespace(type='ESC', value='PRESS', mouse_region_x=10, mouse_region_y=10),
                   types.SimpleNamespace(type='LEFTMOUSE', value='RELEASE', mouse_region_x=10, mouse_region_y=10,
                                         shift=False)):
            self.invoke_press('BODY')
            self.op.p['selection'] = ()
            with patch.object(TB, 'flash'):
                self.assertEqual(modal(self.op, self.ctx, ev), {'CANCELLED'})
            self.assertEqual((TB._timers['live'], self.timers), (live, []), ev.type)
        self.invoke_press('BODY')                                  # an exception on the way
        self.op._modal = Mock(side_effect=ValueError("x"))
        with self.assertRaises(ValueError):
            modal(self.op, self.ctx, types.SimpleNamespace(type='MOUSEMOVE', value='NOTHING'))
        self.assertEqual((TB._timers['live'], self.timers), (live, []))
        self.invoke_press('BODY')                                  # a file opened: only cancel is called
        TB.AC9_OT_SimPlacePress.cancel(self.op, self.ctx)
        self.assertEqual((TB._timers['live'], self.timers), (live, []))

    def place_release(self, dx, from_press=True, pressed=True, rel=None, hit=None):
        """Place's modal given a left release dx pixels from its press."""
        notes = []
        area = types.SimpleNamespace(tag_redraw=lambda: None, as_pointer=lambda: 1, header_text_set=lambda t: None)
        ctx = _Ctx(area=area, preferences=bpy.context.preferences)
        op = types.SimpleNamespace(from_press=from_press, pressed=pressed, _gesture=dict(xy=(10, 10)), mouse=(10, 10),
                                   hit=hit, rel=rel, dragged=True, press_xy=(10, 10), touched=(self.placed.name, 0))
        op._finish = lambda c: notes.append('finish')
        op._hit = lambda *a, **k: None
        op.report = lambda kinds, text: notes.append(MSG.render(text, report=True))
        ev = types.SimpleNamespace(type='LEFTMOUSE', value='RELEASE', ctrl=False, mouse_region_x=10 + dx,
                                   mouse_region_y=10, is_tablet=False)
        r = PL.AC9_OT_SimPlace._modal(op, ctx, ev)
        return r, notes

    def test_hold_let_go_on_a_placed_piece_changes_nothing(self):
        # a hold is a drag that did not move: on a placed piece it is selected, never placed again (snapped, its hand
        # moves and folds dropped)
        SEL.apply(bpy.context, ['B'], active='B')
        spec_before = ST.text(bpy.context).as_string()
        r, notes = self.place_release(1, rel={'A': {}}, hit=('torso', 0.0, 0.0, 1.0, None))
        self.assertEqual(r, {'FINISHED'})
        self.assertEqual(notes, ['finish'])
        self.assertEqual(self.picked(), ['A'])
        self.assertEqual(ST.text(bpy.context).as_string(), spec_before)

    def test_place_let_go_with_nothing_to_place_on_says_so(self):
        # a drag that never met a guide, a surface or the ground ends with one line (it used to end in silence)
        r, notes = self.place_release(40, pressed=False)
        self.assertEqual(r, {'CANCELLED'})
        self.assertEqual(notes[0], 'finish')
        self.assertIn("nothing to place on here", notes[1])

    def test_tablet_threshold(self):
        ctx = types.SimpleNamespace(preferences=bpy.context.preferences)
        inputs = bpy.context.preferences.inputs
        self.assertEqual(TB.drag_px(ctx, types.SimpleNamespace(is_tablet=True)), inputs.drag_threshold_tablet)
        self.assertEqual(TB.drag_px(ctx, types.SimpleNamespace(is_tablet=False)), inputs.drag_threshold_mouse)

    def test_shift_click_on_nothing_keeps_it(self):
        TB.select_piece(bpy.context, 'B')
        self.assertEqual(self.click('NONE', shift=True), {'CANCELLED'})
        self.assertEqual(self.picked(), ['B'])

    def test_click_on_a_placed_piece_picks_it(self):
        TB.select_piece(bpy.context, 'B')
        self.assertEqual(self.click('PLACED', self.placed), {'CANCELLED'})
        self.assertEqual(self.picked(), ['A'])
        self.assertEqual(self.click('PLACED', self.placed, shift=True), {'CANCELLED'})   # Shift: taken out
        self.assertEqual(self.picked(), [])

    def test_click_on_the_garment_picks_its_piece(self):
        TB.select_piece(bpy.context, 'B')                 # pieces to place selected: still only a pick
        self.assertEqual(self.click('GARMENT', self.g, idx=1), {'CANCELLED'})
        self.assertEqual(self.picked(), ['E'])
        self.assertEqual(self.click('GARMENT', self.g, idx=0, shift=True), {'CANCELLED'})
        self.assertEqual(self.picked(), ['C', 'E'])

    def test_drag_from_nothing_with_nothing_selected_places_nothing(self):
        op = self.press('NONE')
        spec_before = ST.text(bpy.context).as_string()
        self.assertEqual(TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event']), {'CANCELLED'})
        self.assertEqual(ST.text(bpy.context).as_string(), spec_before)

    def test_drag_from_the_garment_does_not_move_it(self):
        TB.pick_garment_piece(bpy.context, self.g, 'C')
        m0 = self.g.matrix_world.copy()
        op = self.press('GARMENT', self.g, idx=0)
        op._drag_ = lambda c, e, b='drag_place': TB.AC9_OT_SimPlacePress._drag_(op, c, e, b)
        op._worn_note = lambda: None
        # in the background Place's poll fails (no 3D view): the drag goes to Place, which the wrapper reports
        self.assertEqual(TB.AC9_OT_SimPlacePress._drag(op, bpy.context, op.p['event']), {'CANCELLED'})
        self.assertFalse(getattr(op, 'movers', None))
        self.assertEqual(self.g.matrix_world, m0)

    def test_drag_over_unselected_piece_keeps_selection(self):
        for shift in (False, True):
            SEL.apply(bpy.context, ['B'], active='B')
            op = self.press('PLACED', self.placed, shift=shift)
            op.p['selection'] = ('B',)
            op._worn_note = lambda: None
            calls = []
            with patch.object(TB, '_call', side_effect=lambda *a, **k: calls.append(SEL.pieces(bpy.context)) or {'RUNNING_MODAL'}):
                TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event'])
            self.assertEqual(calls, [['B']])
            self.assertEqual(self.picked(), ['B'])

    def test_drag_with_empty_selection_does_not_grab_piece(self):
        op = self.press('PLACED', self.placed)
        with patch.object(TB, '_call') as call, patch.object(TB, 'flash'):
            self.assertEqual(TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event']), {'CANCELLED'})
            call.assert_not_called()
        self.assertEqual(self.picked(), [])

    def test_drag_accepts_the_same_selection_read_in_another_order(self):
        op = self.press('NONE')
        op.p['selection'] = ('A', 'B', 'C')
        op._worn_note = lambda: None
        with patch.object(SEL, 'pieces', return_value=['A', 'C', 'B']), \
                patch.object(TB, '_call', return_value={'RUNNING_MODAL'}) as call:
            TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event'])
            call.assert_called_once()
        op.p['selection'] = ('B', 'A', 'C')                    # another lead: a change
        with patch.object(SEL, 'pieces', return_value=['A', 'C', 'B']), patch.object(TB, '_call') as call:
            self.assertEqual(TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event']), {'CANCELLED'})
            call.assert_not_called()

    def test_place_that_fails_to_start_says_why_by_the_cursor(self):
        op = self.press('NONE')
        op._drag_ = Mock(side_effect=RuntimeError("Error: The placement source changed; place the piece again\n"))
        notes = []
        with patch.object(TB, 'flash', side_effect=lambda c, e, t: notes.append(t)):
            self.assertEqual(TB.AC9_OT_SimPlacePress._drag(op, bpy.context, op.p['event']), {'CANCELLED'})
        self.assertEqual(notes, ["The placement source changed; place the piece again"])
        op._drag_ = Mock(side_effect=RuntimeError(""))
        with patch.object(TB, 'flash', side_effect=lambda c, e, t: notes.append(t)):
            TB.AC9_OT_SimPlacePress._drag(op, bpy.context, op.p['event'])
        self.assertEqual(notes[-1], "Place could not start")

    def test_drag_refuses_changed_selection_since_press(self):
        SEL.apply(bpy.context, ['B'], active='B')
        op = self.press('PLACED', self.placed)
        op.p['selection'] = ('A',)
        with patch.object(TB, '_call') as call:
            self.assertEqual(TB.AC9_OT_SimPlacePress._drag_(op, bpy.context, op.p['event']), {'CANCELLED'})
            call.assert_not_called()
        self.assertEqual(self.picked(), ['B'])

    def test_worn_pieces_are_left_out(self):
        spec = ST.get(bpy.context)[0]
        self.assertEqual(PL.split_worn(spec, ['A', 'B', 'C', 'E']), (['A', 'B'], ['C', 'E']))
        self.assertEqual(PL.split_worn(spec, ['C']), ([], ['C']))
        D.set_shown_as_placed(self.g, spec, ['C'])           # C put back to placed: placed again by a drag
        try:
            self.assertEqual(PL.split_worn(spec, ['C', 'E']), (['C'], ['E']))
        finally:
            D.set_shown_as_placed(self.g, spec, [])

    def test_right_click_rows(self):
        # a placed piece and a dressed piece: each its own rows; both can be moved, turned, set a state and hidden
        from ac9_cloth_sim import draft_tool as DTL
        spec = ST.get(bpy.context)[0]
        labels = {k: [r[0] for r in DTL.menu_items(spec, (k, 'A')) if r is not None] for k in ('placed', 'garment')}
        for k in ('placed', 'garment'):
            for want in ("Move", "Rotate", "Back to Placed Shape", "Back to Flat", "Mirror Placement", "Swap Sides", "State",
                         "Hide"):
                self.assertIn(want, labels[k], k)
        # a placed piece too: one piece's Part to Seam taken off (user 2026-12-15)
        self.assertIn("Back to Adjusted Shape", labels['placed'])
        self.assertIn("Back to Adjusted Shape", labels['garment'])

    # ---- sliding on the guide wherever the piece is held

    def test_guides_go_with_the_body(self):
        ctx = bpy.context
        props = ctx.scene.ac9_cloth_sim
        spec = {'guides': {'torso': {'o': [0, 0, 0], 'R': np.eye(3).tolist(), 'r': 100.0, 'h0': 0.0, 'h1': 500.0}}}
        mesh = bpy.data.meshes.new('GuidesBody')
        body = bpy.data.objects.new('GuidesBody', mesh)
        ctx.scene.collection.objects.link(body)
        old = props.body
        try:
            props.body = None
            self.assertEqual(TB.placement_guides(ctx, spec), {})          # no body: no cylinders to place round
            props.body = body
            self.assertEqual(list(TB.placement_guides(ctx, spec)), ['torso'])
        finally:
            props.body = old
            bpy.data.objects.remove(body)
            bpy.data.meshes.remove(mesh)

    def test_ray_nearest_slides_beside_the_cylinder(self):
        g = {'o': [0, 0, 0], 'R': np.eye(3).tolist(), 'r': 100.0, 'h0': 0.0, 'h1': 500.0}
        d = [0, 1, 0]                                     # looking along +y
        # beside the cylinder (x = 150 > r): the spot on the side wall nearest the ray, at the ray's height
        th, h, _ = BA.ray_nearest(g, [150, -1000, 200], d)
        self.assertAlmostEqual(th, 0.0, places=6)
        self.assertAlmostEqual(h, 200.0, places=6)
        th, _, _ = BA.ray_nearest(g, [-150, -1000, 200], d)
        self.assertAlmostEqual(abs(th), 180.0, places=6)
        # past the end: held at the end
        self.assertAlmostEqual(BA.ray_nearest(g, [150, -1000, 900], d)[1], 500.0)
        # grazing the wall: the same spot as the hit, so the slide does not jump where it leaves the cylinder
        hit = BA.ray_hit({'t': g}, [99.999, -1000, 200], d)
        near = BA.ray_nearest(g, [100.001, -1000, 200], d)
        self.assertLess(abs(hit[1] - near[0]), 1.0)
        self.assertAlmostEqual(hit[2], near[1], places=6)
        # along the axis: nothing
        self.assertIsNone(BA.ray_nearest(g, [0, 0, -1000], [0, 0, 1]))

    def guide_gesture(self):
        # Valid finite cylinders: torso starts above the lower part of the leg and covers its upper part.
        guides={n:dict(o=[0,0,0],R=np.eye(3).tolist(),r=r,h0=lo,h1=hi)
                for n,r,lo,hi in [('torso',150.,60.,200.),('leg_L',70.,0.,100.)]}
        op=types.SimpleNamespace(guides=guides,kind=None,rel_guide=None,_drag_guide=None,rel=None,
                                 ctrl=True,dragged=True,live=True,pressed=False,mouse=(0,0))
        op._hit=lambda c,x,y,**k:PL.AC9_OT_SimPlace._hit(op,c,x,y,**k)
        op._status=lambda *_:None
        op._fix_kind=lambda:PL.AC9_OT_SimPlace._fix_kind(op)
        op._slide_center=lambda *a:PL.AC9_OT_SimPlace._slide_center(op,*a)
        op._turn_hit=lambda *a:None      # the ray path (the held turn: test_guide_box test_turn_on_a_slanted_thin_guide)
        # a body is set: the guides go with it (with no body they are not offered, test_guides_go_with_the_body)
        ctx=types.SimpleNamespace(region=None,region_data=None,area=types.SimpleNamespace(tag_redraw=lambda:None),
                                  scene=types.SimpleNamespace(ac9_cloth_sim=types.SimpleNamespace(body=object())))
        from ac9_cloth_sim import view_visibility as VV
        self.enterContext(patch.object(VV,'object_allowed',return_value=True))
        origin=np.array([30.,-1000.,20.])
        self.enterContext(patch.object(PL,'region_2d_to_origin_3d',side_effect=lambda *a:origin/1000.))
        self.enterContext(patch.object(PL,'region_2d_to_vector_3d',return_value=np.array([0.,1.,0.])))
        self.enterContext(patch.object(PL,'flat_hit',return_value=None))
        op.hit=op._hit(ctx,0,0)
        return op,ctx,origin

    def guide_event(self,op,ctx,type,value='PRESS',ctrl=True):
        return PL.AC9_OT_SimPlace._modal(op,ctx,types.SimpleNamespace(type=type,value=value,ctrl=ctrl,
                                                        mouse_region_x=0,mouse_region_y=0))

    def test_drag_guide_stays_on_first_cylinder_through_overlap(self):
        op,ctx,o=self.guide_gesture()
        self.assertEqual(op.hit[0],'leg_L')
        self.guide_event(op,ctx,'LEFTMOUSE')
        o[2]=80.
        self.assertEqual(BA.ray_hit(op.guides,o,[0,1,0])[0],'torso')
        self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertEqual(op.hit[0],'leg_L')
        self.guide_event(op,ctx,'LEFT_CTRL','PRESS')
        self.assertEqual(op.hit[0],'leg_L')
        self.assertEqual(op._hit(ctx,0,0)[0],'leg_L')  # release uses this same hit path

    def test_new_drag_can_choose_another_cylinder(self):
        op,ctx,o=self.guide_gesture()
        self.guide_event(op,ctx,'LEFTMOUSE')
        o[2]=80.
        other=types.SimpleNamespace(**{k:v for k,v in vars(op).items() if not k.startswith('_')})
        other.kind=None;other.rel_guide=None;other._drag_guide=None;other.pressed=False
        other._hit=lambda c,x,y,**k:PL.AC9_OT_SimPlace._hit(other,c,x,y,**k)
        other._status=lambda *_:None
        other._turn_hit=lambda *a:None
        other._fix_kind=lambda:PL.AC9_OT_SimPlace._fix_kind(other)
        other.hit=other._hit(ctx,0,0)
        self.guide_event(other,ctx,'LEFTMOUSE')
        self.assertEqual(other.hit[0],'torso')
        self.assertEqual(other._drag_guide,'torso')
        self.assertEqual(op._hit(ctx,0,0)[0],'leg_L')

    def test_drag_from_empty_space_locks_first_valid_guide(self):
        op,ctx,o=self.guide_gesture();op.hit=None
        self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertTrue(op.pressed)
        self.assertEqual(op._drag_guide,'leg_L')
        o[2]=80.;self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertEqual(op.hit[0],'leg_L')

    def test_locked_guide_uses_nearest_point_when_cursor_leaves_it(self):
        op,ctx,o=self.guide_gesture();self.guide_event(op,ctx,'LEFTMOUSE')
        o[:]=[100.,-1000.,80.]
        self.assertEqual(BA.ray_hit(op.guides,o,[0,1,0])[0],'torso')
        self.guide_event(op,ctx,'MOUSEMOVE');self.assertEqual(op.hit[0],'leg_L')
        o[2]=300.;self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertEqual(op.hit[0],'leg_L');self.assertEqual(op.hit[2],100.)

    def test_locked_new_torso_placement_keeps_center_snapping(self):
        op,ctx,o=self.guide_gesture();o[2]=80.;op.hit=op._hit(ctx,0,0)
        self.guide_event(op,ctx,'LEFTMOUSE')
        with patch.object(PL,'location_3d_to_region_2d',return_value=__import__('mathutils').Vector((10.,10.))) as project:
            self.guide_event(op,ctx,'LEFT_CTRL','RELEASE',ctrl=False)
            self.assertTrue(project.called)
            self.assertEqual(op.hit[0],'torso');self.assertIsNotNone(op.hit[4])

    def test_hover_can_change_guides_until_press(self):
        op,ctx,o=self.guide_gesture();o[2]=80.
        self.assertEqual(op._hit(ctx,0,0)[0],'torso')
        self.assertIsNone(op._drag_guide)

    def test_flat_gesture_does_not_acquire_a_cylinder(self):
        op,ctx,o=self.guide_gesture()
        flat=(S.FLAT,dict(o=[0,0,0],R=np.eye(3).tolist()),'ground',1.,None)
        op.hit=flat;self.guide_event(op,ctx,'LEFTMOUSE')
        o[2]=80.
        with patch.object(PL,'flat_hit',return_value=flat):
            self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertEqual(op.hit[0],S.FLAT);self.assertIsNone(op._drag_guide)

    def test_locked_guide_keeps_last_hit_when_axis_view_has_no_solution(self):
        op,ctx,o=self.guide_gesture();self.guide_event(op,ctx,'LEFTMOUSE');hit=op.hit
        with patch.object(PL,'region_2d_to_vector_3d',return_value=np.array([0.,0.,1.])):
            self.guide_event(op,ctx,'MOUSEMOVE')
        self.assertEqual(op.hit,hit)

    # ---- the box: pieces one by one, also on the dressed garment

    def test_box_picks_garment_pieces_one_by_one(self):
        v = _View()
        self.assertEqual(BX.world_names(v, box(-0.05, -0.05, 0.1, 0.1)), ['C'])
        self.assertEqual(BX.world_names(v, box(0.25, -0.05, 0.4, 0.1)), ['E'])
        self.assertEqual(BX.world_names(v, box(-0.45, -0.05, 0.4, 0.1)), ['A', 'C', 'E'])
        self.assertEqual(BX.world_names(v, box(0.1, -0.05, 0.2, 0.1)), [])          # between them: nothing

    def test_box_select_modes(self):
        v = _View()
        BX.select_box(v, box(-0.05, -0.05, 0.1, 0.1), 'SET')
        self.assertEqual(self.picked(), ['C'])
        BX.select_box(v, box(-0.45, -0.05, -0.3, 0.1), 'ADD')
        self.assertEqual(self.picked(), ['A', 'C'])
        BX.select_box(v, box(-0.05, -0.05, 0.1, 0.1), 'SUB')
        self.assertEqual(self.picked(), ['A'])
        BX.select_box(v, box(0.25, -0.05, 0.4, 0.1), 'SET')
        self.assertEqual(self.picked(), ['E'])

    def test_hidden_garment_is_not_boxed(self):
        v = _View()
        self.g.hide_set(True)
        try:
            self.assertEqual(BX.world_names(v, box(-0.45, -0.05, 0.4, 0.1)), ['A'])
        finally:
            self.g.hide_set(False)


if __name__ == '__main__':
    out = ARGS[1] if len(ARGS) > 1 else None
    res = unittest.TextTestRunner(verbosity=2, stream=sys.stdout).run(
        unittest.defaultTestLoader.loadTestsFromModule(sys.modules[__name__]))
    if out:
        Path(out).write_text(json.dumps(dict(run=res.testsRun, failures=[str(t[0]) for t in res.failures],
                                             errors=[(str(t[0]), t[1][-400:]) for t in res.errors])), 'utf-8')
