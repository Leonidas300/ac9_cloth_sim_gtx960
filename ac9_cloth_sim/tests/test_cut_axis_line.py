# SPDX-License-Identifier: GPL-3.0-or-later
"""A line from the center line to the outline of a piece edited symmetrically is one line from outline to outline.

On screen its mirror image makes it run outline to outline; Cut and Slash and Spread refused it, each half ending
on the center line, 36 mm off the outline on a test bag panel (2026-12-08). A line drawn so is now made as one line
through the center line (draft.through_axis), and two halves saved before are joined when cut (join_axis_halves)."""
import copy
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from symmetry_fixture import assert_valid, area
from ac9_cloth_sim.core import draft as D, spec as S, cut as C, spread as SP, iline as IL


def panel(paired=False):
    sp = S.new_spec('Axis line')
    n = D.add_polygon(sp, [[0, 0], [400, 0], [400, 500], [0, 500]], 'Panel')
    D.piece(sp, n)['mirror_edit'] = True
    if paired:
        made, _ = D.mirror_group(sp, [n], plane='x')
        D.piece(sp, made[n])['mirror_edit'] = True
    return sp, n


def two_halves(sp, n, y=300.0, reverse=False):
    """The line as add_internal makes it: drawn from the center line (x 200) to the outline, its mirror a second line."""
    P = [[200.0, y], [400.0, y]]
    return D.add_internal(sp, n, P[::-1] if reverse else P, authored=True)


class AxisLine(unittest.TestCase):
    def test_old_two_halves_were_refused_one_by_one(self):
        sp, n = panel()
        lid = two_halves(sp, n)
        self.assertEqual(len(D.piece(sp, n)['internals']), 2)
        pc = D.piece(sp, n)
        P = np.asarray(D.internal(pc, lid)['pts'], float)
        self.assertGreater(SP._outline_point(pc, P[0])[1], 100.0)    # the center-line end is off the outline
        with self.assertRaisesRegex(ValueError, 'off the outline'):
            C._cut_mutating(copy.deepcopy(sp), n, lid)

    def test_cut_joins_saved_halves(self):
        for paired in (False, True):
            for reverse in (False, True):
                with self.subTest(paired=paired, reverse=reverse):
                    sp, n = panel(paired)
                    lid = two_halves(sp, n, reverse=reverse)
                    before = area(sp)
                    out = C.cut(sp, n, lid)
                    assert_valid(sp)
                    self.assertAlmostEqual(area(sp), before, delta=0.5)
                    ys = sorted(round(float(S.Outline(p).B[:, 1].max()), 1) for p in sp['pieces'])
                    # cut straight across, both sides of the center line (and the twin alike)
                    self.assertEqual(ys, [300.0, 300.0, 500.0, 500.0] if paired else [300.0, 500.0])
                    self.assertIn(n, out)

    def test_drawn_line_is_one_line_through_the_center(self):
        for start_on_axis in (True, False):
            for off in (0.0, 2.5):
                with self.subTest(start_on_axis=start_on_axis, off=off):
                    sp, n = panel()
                    P = [[200.0 + off, 300.0], [400.0, 300.0]]
                    if not start_on_axis:
                        P = P[::-1]
                    Q = D.through_axis(D.piece(sp, n), P)
                    lid = D.add_internal(sp, n, Q, authored=True)
                    lines = D.piece(sp, n)['internals']
                    self.assertEqual(len(lines), 1)
                    pts = np.asarray(lines[0]['pts'], float)
                    self.assertEqual(sorted([pts[0, 0], pts[-1, 0]]), [0.0, 400.0])
                    self.assertTrue(np.allclose(pts[1], [200.0, 300.0]))     # its middle vertex on the center line
                    self.assertEqual(D.self_mirror_line(D.piece(sp, n), lid), (lid, -1))
                    # drawn direction kept: the user's own end is where it was put
                    self.assertTrue(np.allclose(pts[-1 if start_on_axis else 0], [400.0, 300.0]))
                    before = area(sp)
                    C.cut(sp, n, lid)
                    assert_valid(sp)
                    self.assertAlmostEqual(area(sp), before, delta=0.5)

    def test_line_not_from_the_center_is_left_alone(self):
        sp, n = panel()
        pc = D.piece(sp, n)
        for P in ([[210.0, 300.0], [400.0, 300.0]],          # 10 mm off the center line
                  [[150.0, 300.0], [400.0, 300.0]],          # across it
                  [[200.0, 100.0], [300.0, 200.0], [200.0, 300.0]]):   # both ends on it
            self.assertTrue(np.array_equal(D.through_axis(pc, P), np.asarray(P, float)))
        pc.pop('mirror_edit')
        P = [[200.0, 300.0], [400.0, 300.0]]
        self.assertTrue(np.array_equal(D.through_axis(pc, P), np.asarray(P, float)))

    def test_spread_joins_saved_halves(self):
        sp, n = panel()
        lid = two_halves(sp, n)
        before = area(sp)
        SP.spread(sp, n, lid, 20.0, mode='parallel')
        assert_valid(sp)
        self.assertAlmostEqual(area(sp) - before, 400.0 * 20.0, delta=1.0)
        self.assertIsNotNone(D.self_mirror_map(D.piece(sp, n)))

    def test_flare_across_the_center_line_is_refused_with_what_to_do(self):
        """It could only open one side (the piece no longer symmetric); gathers, and a line on one side, still open
        both sides alike (user 2026-12-09)."""
        sp, n = panel()
        lid = D.add_internal(sp, n, D.through_axis(D.piece(sp, n), [[200.0, 300.0], [400.0, 300.0]]), authored=True)
        before = copy.deepcopy(sp)
        with self.assertRaisesRegex(ValueError, 'gathers'):
            SP.spread(sp, n, lid, 20.0, mode='hinge')
        self.assertEqual(sp, before)
        SP.spread(sp, n, lid, 20.0, mode='parallel')
        self.assertIsNotNone(D.self_mirror_map(D.piece(sp, n)))
        sp, n = panel()
        side = D.add_internal(sp, n, [[300.0, 0.0], [300.0, 500.0]], authored=True)    # its mirror at x 100
        self.assertEqual(len(D.piece(sp, n)['internals']), 2)
        a0 = area(sp)
        SP.spread(sp, n, side, 20.0, mode='hinge')
        self.assertIsNotNone(D.self_mirror_map(D.piece(sp, n)))
        self.assertGreater(area(sp) - a0, 2 * 0.5 * 500.0 * 20.0 * 0.9)          # both sides opened

    def test_mirror_half_with_a_seam_is_not_joined(self):
        sp, n = panel()
        lid = two_halves(sp, n)
        ms = D.self_mirror_line(D.piece(sp, n), lid)[0]
        sp.setdefault('seams', []).append({'id': 'S9', 'a': {'piece': n, 'line': ms}, 'b': {'piece': n, 'edge': 'E1'}})
        self.assertEqual(D.join_axis_halves(sp, n, lid), lid)
        self.assertEqual(len(D.piece(sp, n)['internals']), 2)

    def test_joined_line_edits_symmetrically(self):
        sp, n = panel()
        lid = D.add_internal(sp, n, D.through_axis(D.piece(sp, n), [[200.0, 300.0], [400.0, 300.0]]), authored=True)
        IL.move_node(sp, n, lid, 2, (0.0, 40.0))
        pts = np.asarray(D.internal(D.piece(sp, n), lid)['pts'], float)
        self.assertTrue(np.allclose(pts[0], [0.0, 340.0]) and np.allclose(pts[-1], [400.0, 340.0]), pts)
        self.assertTrue(np.allclose(pts[1], [200.0, 300.0]), pts)


if __name__ == '__main__':
    unittest.main()
