"""A sewn internal line over the tip of a slit in the outline still meshes.

A pocket cloned and sewn (Clone as Pattern with Sew) whose top runs just over the tip of an opened dart: a sample
within 0.5 h of the outline is put on one leg of the dart, and the step to the next sample crossed the other leg.
The triangulation added a vertex there and the build stopped with "Could not mesh" (a 70 x 90 mm pocket on a shirt
front at 6 mm, 2026-12-09). A fold line already ended its run at such a step; a sewn line now does too.
Synthetic: a 300 mm square with a 4 mm wide slit from the top down to 110 mm, the pocket's top at 112.6 mm.
"""
import unittest
import numpy as np
from ac9_cloth_sim import dress as DR
from ac9_cloth_sim.core import draft as D, spec as S, pattern_build as PB

H = 6.0
TIP_Y = 110.0


def slit_spec(top):
    sp = S.new_spec('SewnOverSlit')
    D.add_polygon(sp, [[0, 0], [300, 0], [300, 300], [152, 300], [150, TIP_Y], [148, 300], [0, 300]], name='Front')
    w, h = 70.0, 90.0
    q = [[150 - w / 2, top - h], [150 + w / 2, top - h], [150 + w / 2, top], [150 - w / 2, top]]
    lid = D.add_internal(sp, 'Front', q, kind='line', closed=True, mirror=False)
    return sp, lid


class SewnLineOverSlit(unittest.TestCase):
    def mesh(self, top, sew):
        sp, lid = slit_spec(top)
        self.assertEqual(D.problems(sp, ['Front']), [])
        child = D.clone_shape(sp, 'Front', lid, sew=sew)
        seams = [sm for sm in sp['seams'] if 'line' in sm['a'] or 'line' in sm['b']]
        self.assertEqual(bool(seams), sew)
        pat, rep = PB.build(sp, H)
        tris, bad = DR.triangulate(pat)
        return pat, tris, bad, child

    def test_sewn_pocket_over_the_slit_tip_meshes(self):
        pat, tris, bad, child = self.mesh(TIP_Y + 2.6, sew=True)
        self.assertEqual(bad, [])
        names = [str(n) for n in pat['names']]
        i = names.index('Front')
        V = np.asarray(pat[f'V{i}'], float)
        T = np.asarray(tris[i])
        # every vertex used, no triangle flat: the slit stays open, the pocket's samples stay in the mesh
        self.assertEqual(len(np.unique(T)), len(V))
        a, b, c = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
        area = 0.5 * ((b[:, 0] - a[:, 0]) * (c[:, 1] - a[:, 1]) - (b[:, 1] - a[:, 1]) * (c[:, 0] - a[:, 0]))
        self.assertGreater(area.min(), 0.0)
        # no triangle over the slit: none has its centroid in the open slit above the tip
        cen = (a + b + c) / 3
        in_slit = (cen[:, 1] > TIP_Y + 1.0) & (np.abs(cen[:, 0] - 150.0) < 2.0 * (cen[:, 1] - TIP_Y) / (300 - TIP_Y))
        self.assertFalse(in_slit.any())
        self.assertIn(child, names)

    def test_not_sewn_and_clear_of_the_slit_unchanged(self):
        for top, sew in ((TIP_Y + 2.6, False), (TIP_Y - 10.0, True)):
            with self.subTest(top=top, sew=sew):
                _pat, _tris, bad, _child = self.mesh(top, sew)
                self.assertEqual(bad, [])

    def test_step_rule(self):
        ring = np.array([[0, 0], [300, 0], [300, 300], [152, 300], [150, TIP_Y], [148, 300], [0, 300]], float)
        # from a sample on the left leg across the right leg: crosses; from it along the inside: does not
        left = np.array([148 + 2 * (TIP_Y + 2.6 - 300) / (TIP_Y - 300) * 1.0, TIP_Y + 2.6])
        self.assertTrue(PB.seg_meets_ring(left, [160.0, TIP_Y + 2.6], ring, PB.LINE_GAP))
        self.assertFalse(PB.seg_meets_ring([140.0, TIP_Y + 2.6], [140.0, TIP_Y - 10], ring, PB.LINE_GAP))


if __name__ == '__main__':
    unittest.main()
