# SPDX-License-Identifier: GPL-3.0-or-later
"""A refused edit keeps the shape it would make and where it goes wrong (core/refusal.Refused), for the edit dialogs'
preview to draw in red under the reason (user 2026-12-08: an extension refused with nothing to see, a 5 mm edge next
to the extended one letting it run over the edge beyond)."""
import copy
import unittest

import numpy as np

from ac9_cloth_sim.core import draft as D, spec as S, extend as EX, refusal as RF


def bag_panel():
    """A panel with 5 mm corner edges and a curved side (E4), as a test bag panel."""
    sp = S.new_spec('Refusal shape')
    n = D.add_polygon(sp, [[0, 4], [3, 0], [200, 0], [203, 4], [203, 134], [200, 138], [3, 138], [0, 134]], 'P')
    D.make_curve(sp, n, 'E4')
    return sp, n


class RefusalShape(unittest.TestCase):
    def test_refused_is_a_value_error(self):
        self.assertTrue(issubclass(RF.Refused, ValueError))
        e = RF.Refused('why', {'P': [[0, 0], [1, 0], [1, 1]]}, [[[0, 0]], [[0, 0], [1, 1]]], [[1, 2]])
        self.assertEqual(str(e), 'why')
        self.assertEqual(len(e.lines), 1)                     # a one-point line is dropped
        self.assertEqual(e.points.shape, (1, 2))

    def test_extension_past_a_short_edge_carries_its_shape(self):
        sp, n = bag_panel()
        before = copy.deepcopy(sp)
        with self.assertRaises(RF.Refused) as cm:
            EX.plan(sp, {n: ['E4']}, [0, -5.0])
        e = cm.exception
        self.assertEqual(sp, before)                          # nothing changed
        self.assertIn('crosses itself', str(e))
        self.assertIn('E3', str(e))                           # the 5 mm edge it runs past, and the numbers
        self.assertIn('5.0 mm', str(e))
        self.assertEqual(list(e.outlines), [n])
        B = e.outlines[n]
        self.assertGreater(len(B), 8)
        self.assertAlmostEqual(float(B[:, 1].min()), -1.0, delta=0.01)   # the would-be shape: the side 4 -> -1
        self.assertGreaterEqual(len(e.points), 1)
        self.assertTrue(np.all(np.isfinite(e.points)))
        self.assertLess(float(np.linalg.norm(e.points - [203.0, 4.0], axis=1).min()), 1.0)

    def test_an_extension_that_fits_is_not_refused(self):
        sp, n = bag_panel()
        out, names, _ = EX.plan(sp, {n: ['E4']}, [5.0, 0])
        self.assertEqual(names, [n])

    def test_crossings_of_a_bow_tie(self):
        pts = RF.crossings(np.array([[0, 0], [10, 10], [10, 0], [0, 10]], float))
        self.assertEqual(len(pts), 1)
        self.assertTrue(np.allclose(pts[0], [5, 5]))
        self.assertEqual(RF.crossings(np.array([[0, 0], [10, 0], [10, 10], [0, 10]], float)), [])

    def test_refuse_problems_marks_the_crossing(self):
        sp = S.new_spec('Refusal shape')
        n = D.add_polygon(sp, [[0, 0], [100, 0], [100, 100], [0, 100]], 'Q')
        RF.refuse_problems(sp, [n])                           # fine: nothing raised
        pc = D.piece(sp, n)
        pc['edges'][1]['pts'][-1] = [-20.0, 50.0]             # the corner dragged across the far side
        pc['edges'][2]['pts'][0] = [-20.0, 50.0]
        with self.assertRaises(RF.Refused) as cm:
            RF.refuse_problems(sp, [n], 'Not applied: ')
        e = cm.exception
        self.assertTrue(str(e).startswith('Not applied: '))
        self.assertIn(n, e.outlines)
        self.assertGreaterEqual(len(e.points), 1)

    def test_line_leaving_the_piece_marks_where_it_crosses(self):
        sp = S.new_spec('Refusal shape')
        n = D.add_polygon(sp, [[0, 0], [100, 0], [100, 100], [0, 100]], 'Q')
        lid = D.add_internal(sp, n, [[50, 50], [150, 50]], mirror=False)
        with self.assertRaises(RF.Refused) as cm:
            RF.refuse_problems(sp, [n], '', {n: [lid]})
        pts = cm.exception.points
        self.assertTrue(any(np.allclose(p, [100, 50]) for p in pts), pts)


if __name__ == '__main__':
    unittest.main()
