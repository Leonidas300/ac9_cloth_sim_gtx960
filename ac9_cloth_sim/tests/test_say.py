# SPDX-License-Identifier: GPL-3.0-or-later
"""The upper-left lines (say.py, core/message_policy.py): an operation's next step shows in the views that take the
click and one short line in the others, goes when the operation ends or is gone; a caution shows in orange until the
next press (not the press it answered) or CAUTION_SECONDS."""
import bpy, sys, time, unittest
from types import SimpleNamespace
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import ac9_cloth_sim as A
from ac9_cloth_sim import say
A.register()


def view(win=1, area=1):
    return SimpleNamespace(window=SimpleNamespace(as_pointer=lambda: win),
                           area=SimpleNamespace(as_pointer=lambda: area))


class Op:
    def __init__(self):
        self.reports = []

    def report(self, kinds, text):
        self.reports.append((set(kinds), text))


class Say(unittest.TestCase):
    def setUp(self):
        say._shown.clear()
        self._problems = dict(say._problems)
        say._problems.clear()

    def tearDown(self):
        say._shown.clear()
        say._problems.clear()
        say._problems.update(self._problems)

    def test_next_step_where_the_click_goes_and_a_line_elsewhere(self):
        op = Op()
        say.next_step(view(), op, ["Copy: click in the pattern view to place; Esc / right click: cancel"],
                      where=lambda c: c.area.as_pointer() == 2, elsewhere="Copy: click in the pattern view")
        here = say.lines_for(view(area=2))
        there = say.lines_for(view(area=3))
        self.assertEqual(len(here), 1)
        self.assertEqual(len(there), 1)
        self.assertNotEqual(here[0][0], there[0][0])
        self.assertEqual(here[0][1], say.WHITE)
        self.assertEqual(say.lines_for(view(win=9, area=2)), [])           # another window: nothing
        say.clear(op)
        self.assertEqual(say.lines_for(view(area=2)), [])

    def test_lines_given_by_a_function_follow_the_state(self):
        op, state = Op(), {'n': 1}
        say.next_step(view(), op, lambda: [("Moving: {0}", str(state['n']))])
        self.assertIn('1', say.lines_for(view())[0][0])
        state['n'] = 2
        self.assertIn('2', say.lines_for(view())[0][0])

    def test_an_operation_gone_leaves_nothing(self):
        op, alive = Op(), [True]
        say.next_step(view(), op, ["Copy: click in the pattern view"], alive=lambda: alive[0])
        self.assertEqual(len(say.lines_for(view())), 1)
        alive[0] = False
        self.assertEqual(say.lines_for(view()), [])
        self.assertEqual(say._shown, {})

    def test_a_caution_is_reported_and_stays_until_the_next_press(self):
        op = Op()
        say.caution(op, "Copy: click in the pattern view")
        self.assertEqual(op.reports[0][0], {'WARNING'})
        rows = say.lines_for(view())
        self.assertEqual([c for _, c, _ in rows], [say.ORANGE])
        say.pressed()                                   # the press it answered: kept
        self.assertEqual(len(say.lines_for(view())), 1)
        for e in say._shown.values():
            e['at'] -= 1.0
        say.pressed()                                   # the next press: gone
        self.assertEqual(say.lines_for(view()), [])

    def test_a_caution_goes_by_itself_and_comes_before_a_next_step(self):
        op = Op()
        say.next_step(view(), op, ["Copy: click in the pattern view"])
        say.caution(op, "Copy: click in the pattern view to place; Esc / right click: cancel")
        self.assertEqual([c for _, c, _ in say.lines_for(view())], [say.ORANGE, say.WHITE])
        for e in say._shown.values():
            if e['until'] is not None:
                e['until'] = time.monotonic() - 0.01
        say._expire()
        self.assertEqual([c for _, c, _ in say.lines_for(view())], [say.WHITE])


    def test_a_lasting_problem_shows_red_at_the_top_center_while_it_lasts(self):
        state = {'on': True}
        say.problem('test', lambda c: ["Pattern objects do not match: pattern edits are paused",
                                       "Undo (Ctrl+Z), or Restore Pieces in the AC9 Cloth Sim tab", "a third line"]
                    if state['on'] else None)
        op = Op()
        say.next_step(view(), op, ["Copy: click in the pattern view"])
        rows = say.lines_for(view())
        self.assertEqual([(c, p) for _, c, p in rows],
                         [(say.RED, 'top_center'), (say.RED, 'top_center'), (say.WHITE, 'upper_left')])  # 2 lines at most
        state['on'] = False
        self.assertEqual([c for _, c, _ in say.lines_for(view())], [say.WHITE])

    def test_a_failing_check_draws_nothing_and_stops_nothing(self):
        say.problem('broken', lambda c: 1 / 0)
        self.assertEqual(say.lines_for(view()), [])

    def test_the_place_of_a_kind_is_the_table_line(self):
        from ac9_cloth_sim.core import message_policy as MP
        old = MP.PLACE['next step']
        try:
            MP.PLACE['next step'] = ('top_center', old[1])
            say.next_step(view(), Op(), ["Copy: click in the pattern view"])
            self.assertEqual([p for _, _, p in say.lines_for(view())], ['top_center'])
        finally:
            MP.PLACE['next step'] = old

    def test_the_lasting_problems_are_registered(self):
        # 'guide edit': Edit Guides left on (user 2026-12-11), said at the top of every 3D view until Done
        self.assertEqual({'pieces deleted', 'frames playing', 'pattern mismatch', 'guide edit', 'focus edit'}, set(self._problems))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
