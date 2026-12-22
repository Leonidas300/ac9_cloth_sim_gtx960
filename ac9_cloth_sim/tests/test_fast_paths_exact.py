# SPDX-License-Identifier: GPL-3.0-or-later
"""The array versions of the mesher's, the body's and the carry's searches give what the plain ones give. Run in
Blender (mathutils): blender -b --python tests/test_fast_paths_exact.py"""
import importlib
import sys
import types
import unittest
from pathlib import Path

import bpy  # noqa: F401 -- mathutils is Blender's
import numpy as np
from mathutils import Vector
from mathutils.geometry import delaunay_2d_cdt
from mathutils.kdtree import KDTree

ROOT = Path(__file__).resolve().parents[1]
for name in ('core', 'solver'):
    package = types.ModuleType('_fast_' + name)
    package.__path__ = [str(ROOT / name)]
    sys.modules[package.__name__] = package
PB = importlib.import_module('_fast_core.pattern_build')
TL = importlib.import_module('_fast_core.tri_locate')
MW = importlib.import_module('_fast_solver.mesh_weld')


def flat_mesh(rng, n):
    vo, _eo, fo, *_ = delaunay_2d_cdt([Vector(p) for p in rng.random((n, 2)) * (400, 600)], [], [], 0, 1e-6, True)
    return np.array([v[:] for v in vo]), np.array(fo)


class SameAnswers(unittest.TestCase):
    def setUp(self):
        self.rng = np.random.default_rng(7)

    def test_points_in_polygon(self):
        for m in (3, 7, 60):
            P = np.round(self.rng.random((m, 2)) * 50)        # crossing itself, level edges, points at corners' height
            Q = np.vstack([np.round(self.rng.random((900, 2)) * 50), self.rng.random((900, 2)) * 60 - 5])
            want = np.zeros(len(Q), bool)
            for (xa, ya), (xb, yb) in zip(P, np.roll(P, -1, 0)):
                if ya == yb:
                    continue
                on = (ya > Q[:, 1]) != (yb > Q[:, 1])
                want ^= on & (Q[:, 0] < (xb - xa) * (Q[:, 1] - ya) / (yb - ya) + xa)
            np.testing.assert_array_equal(PB.points_in_polygon(Q, P), want)

    def test_pairs(self):
        for n, size in ((2, 3.), (300, 40.), (300, 1e6)):     # dense, and strewn far apart
            P = self.rng.random((n, 2)) * size
            I, J = PB._pairs(P, 4.)
            d = np.linalg.norm(P[:, None] - P[None], axis=2)
            self.assertEqual(set(zip(I.tolist(), J.tolist())), set(zip(*(k.tolist() for k in np.nonzero(np.triu(d < 4., 1))))))

    def test_lay_is_greedy_in_order(self):
        cand, fixed = self.rng.random((250, 2)) * 60, self.rng.random((20, 2)) * 60
        kept = []
        for p in cand:
            if (np.linalg.norm(fixed - p, axis=1) >= 3.).all() and all(np.linalg.norm(q - p) >= 5. for q in kept):
                kept.append(p)
        np.testing.assert_array_equal(PB._lay(cand, fixed, 5., 3.), np.array(kept))

    def test_rim(self):
        _V, T = flat_mesh(self.rng, 400)
        e, c = np.unique(np.sort(np.r_[T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]], 1), axis=0, return_counts=True)
        np.testing.assert_array_equal(TL.rim_edges(T), e[c == 1])
        self.assertEqual(TL.rim_edges(np.zeros((0, 3), int)).shape, (0, 2))

    def test_weld(self):
        co = self.rng.random((3000, 3)) * (500, 300, 1700)
        co[2000:2500] = co[:500]
        rep = MW.weld_index(co)
        np.testing.assert_array_equal(rep[2000:2500], np.arange(500))
        np.testing.assert_array_equal(np.delete(rep, np.s_[2000:2500]), np.delete(np.arange(3000), np.s_[2000:2500]))

    def test_locate(self):
        V, T = flat_mesh(self.rng, 900)
        Q = np.vstack([self.rng.random((700, 2)) * (440, 640) - 20, V[:50]])     # inside, outside, on the vertices
        t, W, worst = TL.locate(Q, V, T)
        A, B, C = (V[T[:, k]] for k in range(3))
        cen = (A + B + C) / 3
        tree = KDTree(len(T))
        for i, c in enumerate(cen):
            tree.insert((c[0], c[1], 0.), i)
        tree.balance()
        for k, q in enumerate(Q):
            cand = [i for _c, i, _d in tree.find_n((q[0], q[1], 0.), 16)]
            w = [np.min(TL._weights(q, A[i], B[i], C[i])) for i in cand]
            if max(w) > -1e-9 or worst[k] < 0:                 # among the nearest, or outside: the same triangle's
                self.assertAlmostEqual(worst[k], max(w), 9)
            else:                                              # inside one the nearest centers miss: found now
                self.assertGreater(worst[k], 0)
        inside = worst > 0
        np.testing.assert_allclose((V[T[t]] * W[:, :, None]).sum(1)[inside], Q[inside], atol=1e-6)
        again = TL.locate(Q, V, T)
        for a, b in zip((t, W, worst), again):
            np.testing.assert_array_equal(a, b)


result = unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(SameAnswers))
if not result.wasSuccessful():
    raise SystemExit(1)
