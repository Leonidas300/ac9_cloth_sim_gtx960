# SPDX-License-Identifier: GPL-3.0-or-later
"""Move Outside moves a piece GAP_MM outward as it is, refusing nothing: the direction, the count of where it lands
and the one line said (Blender: mathutils)."""
import unittest
import bpy  # noqa: F401  (run in Blender: mathutils)
import numpy as np
from ac9_cloth_sim import outside as O
from ac9_cloth_sim import place_settle as PT


def sheet(z=0., size=10., flip=False):
    T = np.array([[0, 1, 2], [0, 2, 3]])
    return np.array([[-size, -size, z], [size, -size, z], [size, size, z], [-size, size, z]]), T[:, ::-1] if flip else T


def box(lo=(-50., -50., -50.), hi=(50., 50., -40.)):
    a, b, c = lo; d, e, f = hi
    X = np.array([[a, b, c], [d, b, c], [d, e, c], [a, e, c], [a, b, f], [d, b, f], [d, e, f], [a, e, f]])
    F = np.array([[0, 2, 1], [0, 3, 2], [4, 5, 6], [4, 6, 7], [0, 1, 5], [0, 5, 4], [1, 2, 6], [1, 6, 5], [2, 3, 7],
                  [2, 7, 6], [3, 0, 4], [3, 4, 7]])
    return X, F


def tube(r, n=48, h=200.0, rows=9):
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    X = np.array([[r * np.cos(t), r * np.sin(t), z] for z in np.linspace(0, h, rows) for t in a])
    T = []
    for k in range(rows - 1):
        for i in range(n):
            p, q = k * n + i, k * n + (i + 1) % n
            T += [[p, q, q + n], [p, q + n, p + n]]
    return X, np.array(T)


class Outward(unittest.TestCase):
    def test_a_flat_piece_moves_along_its_front_away_from_the_body(self):
        body = PT._bvh_mm(*box())
        for flip in (False, True):            # the winding does not matter: away from the body
            X, T = sheet(0., flip=flip)
            np.testing.assert_allclose(O.direction(X, T, body), [0, 0, 1], atol=1e-9)

    def test_no_body_the_front_is_out(self):
        X, T = sheet(0., flip=True)
        np.testing.assert_allclose(O.direction(X, T, None), [0, 0, -1], atol=1e-9)

    def test_a_piece_wrapping_the_body_moves_along_the_body_surface_nearest_its_center(self):
        Xb, Tb = tube(140.0)
        X, T = tube(150.0)
        X = X + [0.0, 3.0, 0.0]              # nearer the body's +y side
        d = O.direction(X, T, PT._bvh_mm(Xb, Tb))
        self.assertAlmostEqual(float(np.linalg.norm(d)), 1.0, places=9)
        self.assertAlmostEqual(float(d[2]), 0.0, places=6)          # across the body's surface, not along its axis
        self.assertIsNotNone(O.direction(X, T, None))
        np.testing.assert_array_equal(O.direction(X, T, None), [0, 0, 0])   # wrapping, no body: not moved

    def test_landing_is_counted_and_said_not_refused(self):
        Xb, Tb = tube(140.0)
        X, T = tube(150.0)
        bv = PT._bvh_mm(Xb, Tb)
        W = X + O.direction(X, T, bv) * O.GAP_MM          # through its original on one side
        inside, crossed = O.overlaps(W, T, [(X, T)], bv)
        self.assertEqual(crossed, 1)
        self.assertIsNotNone(O.note('Copy', inside, crossed))
        self.assertEqual(O.overlaps(X * [1.2, 1.2, 1], T, [], bv), (0, 0))
        self.assertIsNone(O.note('Copy', 0, 0))
        inside, _ = O.overlaps(X * [0.8, 0.8, 1], T, [], bv)               # inside a body of radius 140
        self.assertEqual(inside, len(X))


if __name__ == '__main__':
    unittest.main()
