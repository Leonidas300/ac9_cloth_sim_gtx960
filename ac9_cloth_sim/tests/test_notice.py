# SPDX-License-Identifier: GPL-3.0-or-later
"""A refusal reaches the person (notice.py): by the cursor while answering a press or key in a 3D view, and, from an
operator called inside another, again from the outer one so the status bar has it too.

Run: blender -b --factory-startup --python tests/test_notice.py -- <parent of ac9_cloth_sim> [out.json]
"""
import inspect
import json
import sys
import time
import types
import unittest
from unittest.mock import patch

import bpy

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if ARGS:
    sys.path.insert(0, ARGS[0])
import ac9_cloth_sim                                         # noqa: E402
from ac9_cloth_sim import notice, say, toolbar as TB         # noqa: E402


class TEST_OT_notice_inner(bpy.types.Operator):
    bl_idname = "test_notice.inner"
    bl_label = "Inner"
    level: bpy.props.StringProperty(default='WARNING')

    def execute(self, context):
        self.report({self.level}, "Inner refused")
        return {'CANCELLED'}


class TEST_OT_notice_outer(bpy.types.Operator):
    bl_idname = "test_notice.outer"
    bl_label = "Outer"
    level: bpy.props.StringProperty(default='WARNING')

    def execute(self, context):
        try:
            bpy.ops.test_notice.inner(level=self.level)
        except RuntimeError:
            pass                                             # an ERROR from a nested call: the exception, nothing shown
        return {'FINISHED'}


class TEST_OT_notice_done(bpy.types.Operator):
    bl_idname = "test_notice.done"
    bl_label = "Done"

    def execute(self, context):
        self.report({'WARNING'}, "Done, but note this")
        return {'FINISHED'}


def setUpModule():
    ac9_cloth_sim.register()
    notice.install([sys.modules[__name__]])
    bpy.utils.register_class(TEST_OT_notice_inner)
    bpy.utils.register_class(TEST_OT_notice_outer)
    bpy.utils.register_class(TEST_OT_notice_done)


def tearDownModule():
    for c in (TEST_OT_notice_done, TEST_OT_notice_outer, TEST_OT_notice_inner):
        bpy.utils.unregister_class(c)
    try:
        ac9_cloth_sim.unregister()
    except Exception:                                        # noqa: BLE001 -- teardown only
        pass


class Notice(unittest.TestCase):
    def test_every_operator_of_the_add_on_reports_through_notice(self):
        pkg = 'ac9_cloth_sim.'
        ops = {c for m, mod in list(sys.modules.items()) if m.startswith(pkg) and mod is not None
               for c in vars(mod).values()
               if isinstance(c, type) and issubclass(c, bpy.types.Operator) and c.__module__ == m}
        self.assertGreater(len(ops), 100)
        self.assertEqual(sorted(c.__name__ for c in ops if c.__getattribute__ is not notice._getattribute), [])

    def nested(self, level):
        notice.RING.clear()                                  # the tests run within a millisecond of each other
        t0 = time.time()
        shown = []
        with patch.object(notice, '_at_cursor', side_effect=lambda c, text: shown.append(text) or True):
            try:
                bpy.ops.test_notice.outer(level=level)
            except RuntimeError:
                pass                                         # the outer one says the ERROR again: from Python, raised
        return [e for e in notice.since(t0) if e['text'] == "Inner refused"], shown

    def test_nested_warning_is_shown_by_the_cursor_and_reported_again(self):
        got, shown = self.nested('WARNING')
        self.assertEqual([(e['op'], e['nested'], e.get('relayed', False)) for e in got],
                         [('TEST_NOTICE_OT_inner', True, False), ('TEST_NOTICE_OT_outer', False, True)])
        self.assertEqual(shown, ["Inner refused"])

    def test_nested_error_is_reported_again_too(self):
        got, shown = self.nested('ERROR')
        self.assertTrue(any(e.get('relayed') for e in got))
        self.assertEqual(shown, ["Inner refused"])

    def test_a_warning_from_an_operator_that_finished_goes_to_the_upper_left_in_orange(self):
        # done, with something to know: not by the cursor (that is for refusals) but at the upper left, orange, until
        # the next press (core/message_policy 'done with a caution'); before, the status bar only
        notice.RING.clear()
        shown, orange = [], []
        with patch.object(notice, '_at_cursor', side_effect=lambda c, text: shown.append(text) or True), \
                patch.object(say, 'show_caution', side_effect=orange.append):
            bpy.ops.test_notice.done()
        self.assertEqual(shown, [])
        self.assertEqual(orange, ["Done, but note this"])
        self.assertEqual([e['decided'] for e in notice.RING if e['text'] == "Done, but note this"], ['quiet'])

    def test_a_refusal_is_not_orange(self):
        orange = []
        with patch.object(say, 'show_caution', side_effect=orange.append):
            got, shown = self.nested('WARNING')
        self.assertEqual(shown, ["Inner refused"])
        self.assertEqual(orange, [])

    def test_the_same_caution_twice_is_kept_once(self):
        say._shown.clear()
        say.show_caution("Twice")
        say.show_caution("Twice")
        self.assertEqual(sum(1 for e in say._shown.values() if e['lines'] == ["Twice"]), 1)
        say._shown.clear()

    def test_a_hold_timer_answers_the_press(self):
        class Hold:
            notice_answers_timer = True
        self.assertTrue(notice._answers(Hold(), types.SimpleNamespace(type='TIMER')))
        self.assertFalse(notice._answers(object(), types.SimpleNamespace(type='TIMER')))

    def test_info_is_not_shown_by_the_cursor(self):
        got, shown = self.nested('INFO')
        self.assertEqual(shown, [])
        self.assertFalse(any(e.get('relayed') for e in got))

    def test_a_timer_step_is_not_answering_the_person(self):
        op = types.SimpleNamespace(bl_idname='X')
        calls = []

        def modal(self, context, event):
            notice._report(self, {'WARNING'}, "During a run", lambda k, m: None)
            return {'RUNNING_MODAL'}
        wrapped = notice._wrap(modal, 'modal')
        with patch.object(notice, '_at_cursor', side_effect=lambda c, t: calls.append(t)):
            wrapped(op, bpy.context, types.SimpleNamespace(type='TIMER'))
            self.assertEqual(calls, [])
            wrapped(op, bpy.context, types.SimpleNamespace(type='X', mouse_region_x=1, mouse_region_y=2))
            self.assertEqual(calls, ["During a run"])

    def test_cursor_only_in_a_3d_main_region_where_pointed_and_when_on(self):
        area = types.SimpleNamespace(type='VIEW_3D', as_pointer=lambda: 7, tag_redraw=lambda: None)
        ctx = types.SimpleNamespace(area=area, region=types.SimpleNamespace(type='WINDOW'))
        notice._pointer.update(area=7, xy=(10, 20))
        with patch.object(TB, 'show_notice') as show, patch.object(notice, 'cursor_notes_on', return_value=True):
            self.assertTrue(notice._at_cursor(ctx, "Why"))
            show.assert_called_once_with(area, (10, 20), "Why", notice.NOTE_SECONDS)
            side = types.SimpleNamespace(area=area, region=types.SimpleNamespace(type='UI'))
            self.assertFalse(notice._at_cursor(side, "Why"))             # a sidebar button: the status bar only
        with patch.object(TB, 'show_notice') as show, patch.object(notice, 'cursor_notes_on', return_value=False):
            self.assertFalse(notice._at_cursor(ctx, "Why"))               # the preference turned off
            show.assert_not_called()

    def test_preference_is_on_by_default(self):
        p = bpy.context.preferences.addons.get('ac9_cloth_sim')
        if p is None:
            self.skipTest("the add-on is imported, not enabled: no preferences")
        self.assertTrue(p.preferences.cursor_notes)

    def test_hover_notes_wait_for_the_refusal(self):
        area = types.SimpleNamespace(as_pointer=lambda: 7, tag_redraw=lambda: None)
        with patch.object(bpy.app.timers, 'register'):
            TB.show_notice(area, (5, 6), "Why", 4.0)
        ctx = types.SimpleNamespace(area=area)
        ev = types.SimpleNamespace(mouse_region_x=9, mouse_region_y=9)
        tool = next(iter(TB.WORKS))
        ok_kind = next(iter(TB.WORKS[tool][2]))
        TB.hint(ctx, ev, tool, ok_kind)                      # a hover with nothing to say leaves the refusal
        self.assertEqual(TB._hint['text'], "Why")
        TB._hint['until'] = 0.0
        TB.hint(ctx, ev, tool, ok_kind)
        self.assertIsNone(TB._hint['text'])

    def test_wrapped_methods_stay_reachable(self):
        self.assertIs(inspect.unwrap(TEST_OT_notice_outer.execute).__name__, 'execute')


if __name__ == '__main__':
    r = unittest.main(argv=['x'], exit=False, verbosity=2).result
    if len(ARGS) > 1:
        json.dump({'passed': r.wasSuccessful(), 'tests': r.testsRun,
                   'failures': [str(t) for t, _ in r.failures + r.errors]}, open(ARGS[1], 'w'), indent=1)
