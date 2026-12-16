# SPDX-License-Identifier: GPL-3.0-or-later
"""Blender integration: fold lines running on end to end with the same angle are one fold (place_fold.chain): their
sides split the piece where each alone stops inside it, Turns names the same side on each, one line is folded over."""
import unittest
import bpy
import numpy as np
from ac9_cloth_sim import place_fold as PF, fold_sides as FS, store as ST
from ac9_cloth_sim.core import draft as D, spec as S


class FoldChain(unittest.TestCase):
    def make(self, reverse_second=False, second_deg=-160.):
        sp = S.new_spec('chain')
        D.add_polygon(sp, [[0, 0], [200, 0], [200, 200], [0, 200]], name='P')
        a = D.add_internal(sp, 'P', [[0., 100.], [50., 104.], [100., 110.]], mirror=False)
        second = [[100., 110.], [150., 104.], [200., 100.]]
        b = D.add_internal(sp, 'P', second[::-1] if reverse_second else second, mirror=False)
        sp['folds'] = [dict(piece='P', line=a, deg=-160., side='NONE'), dict(piece='P', line=b, deg=second_deg, side='NONE')]
        return sp, a, b

    def test_chain_order_direction_and_letters(self):
        sp, a, b = self.make()
        self.assertEqual(PF.chain(sp, 'P', a), [(a, False), (b, False)])
        self.assertEqual(PF.chain(sp, 'P', b), [(a, False), (b, False)])
        self.assertEqual(PF.primary(sp, 'P', b), min(a, b))
        self.assertEqual(PF.chain_side(sp, 'P', a, b, False, 'A'), 'A')
        sp, a, b = self.make(reverse_second=True)
        self.assertEqual(PF.chain(sp, 'P', a), [(a, False), (b, True)])
        self.assertEqual(PF.chain(sp, 'P', b), [(b, False), (a, True)])
        self.assertEqual(PF.chain_side(sp, 'P', a, b, True, 'A'), 'B')       # walked the other way: its left is the right
        self.assertEqual(len(PF.chain_path(sp, 'P', PF.chain(sp, 'P', a))), 5)
        sp, a, b = self.make(second_deg=-90.)                                 # another angle: two folds
        self.assertEqual(PF.chain(sp, 'P', a), [(a, False)])
        sp['folds'] = sp['folds'][:1]                                         # no fold on the other: one fold
        self.assertEqual(PF.chain(sp, 'P', a), [(a, False)])

    def test_chain_divides_the_piece_where_each_line_alone_does_not(self):
        sp, a, b = self.make()
        ST.new_text(bpy.context, 'Fold chain'); ST.text(bpy.context).write(S.dumps(sp)); ST.invalidate()
        js = FS.job_spec(bpy.context, sp)
        pm = FS.piece_mesh(bpy.context, js, 'P')
        self.assertIsNotNone(pm)
        pat, _names, i, T = pm
        V = np.asarray(pat[f"V{i}"], float)
        from ac9_cloth_sim import dress as DR
        alone = PF.split_ab(pat, i, DR._fold_fid(pat, 'P', a), T, np.asarray(D.internal(D.piece(sp, 'P'), a)['pts'], float))
        self.assertTrue(alone is None or not PF.cuts_apart(len(V), T, alone[0], alone[1][0], alone[1][1]))
        ab, L = PF.line_split(js, pat, i, 'P', a, T)
        self.assertIsNotNone(ab)
        roll, sides, ia, _ = ab
        self.assertTrue(PF.cuts_apart(len(V), T, roll, sides[0], sides[1]))
        self.assertIsNotNone(ia)
        # the two sides are above and below the line across the whole width
        up, down = (sides[ia], sides[1 - ia])
        self.assertTrue(len(up) > 20 and len(down) > 20)
        self.assertTrue(np.ptp(V[sides[0]][:, 0]) > 150 and np.ptp(V[sides[1]][:, 0]) > 150)
        self.assertEqual(len(L), 5)
        # the fills: no longer "stops inside the piece" for either line
        for line in (a, b):
            d = FS.compute(bpy.context, sp, 'P', line)
            self.assertFalse(d.get('partial'), line)
            self.assertTrue(d.get('n'), line)


if __name__ == '__main__': unittest.main()
