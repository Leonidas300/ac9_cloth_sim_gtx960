"""A piece born from a pattern operation (core/born.py): the map to its original's layout (kept right when either piece
moves or turns in the layout later), the lift, the check that it is still over its original."""
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import numpy as np
from ac9_cloth_sim.core import born as BN, draft as D


def _grid(n=5, size=100.0):
    g = np.linspace(0.0, size, n)
    V = np.array([[x, y] for y in g for x in g], float)
    T = []
    for r in range(n - 1):
        for c in range(n - 1):
            a = r * n + c
            T += [[a, a + 1, a + n + 1], [a, a + n + 1, a + n]]
    return V, np.array(T)


def _mapper(Q, V, T, X):
    # exact for an affine shape on this grid: barycentric in the triangle holding q
    out = []
    for q in np.asarray(Q, float):
        for t in T:
            A, B, C = V[t]
            M = np.array([B - A, C - A]).T
            try:
                u, v = np.linalg.solve(M, q - A)
            except np.linalg.LinAlgError:
                continue
            if u >= -1e-9 and v >= -1e-9 and u + v <= 1 + 1e-9:
                out.append((1 - u - v) * X[t[0]] + u * X[t[1]] + v * X[t[2]])
                break
        else:
            out.append(X[np.argmin(np.linalg.norm(V - q, axis=1))])
    return np.array(out)


class Map(unittest.TestCase):
    def test_shift_and_inverse(self):
        m = BN.shift_map([500.0, 20.0], [40.0, 60.0])
        np.testing.assert_allclose(BN.apply(m, [[500.0, 20.0], [510.0, 25.0]]), [[40.0, 60.0], [50.0, 65.0]])
        np.testing.assert_allclose(BN.apply(BN.inverse(m), [[40.0, 60.0]]), [[500.0, 20.0]])
        self.assertTrue(BN.valid({'from': 'A', 'map': m, 'lift': 1.0}))

    def test_mirror_across_one_axis(self):
        m = BN.mirror_map([300.0, 50.0], [100.0, 50.0], 0)
        np.testing.assert_allclose(BN.apply(m, [[310.0, 60.0]]), [[90.0, 60.0]])
        self.assertTrue(BN.valid({'from': 'A', 'map': m}))

    def test_turn_or_scale_refused(self):
        a = np.radians(30)
        self.assertFalse(BN.valid({'from': 'A', 'map': [[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0]]}))
        self.assertFalse(BN.valid({'from': 'A', 'map': [[2, 0, 0], [0, 1, 0]]}))
        self.assertFalse(BN.valid({'map': [[1, 0, 0], [0, 1, 0]]}))


class Outside(unittest.TestCase):
    """outside_mm reads the layout's border, not each triangle (a minute on a big piece before, 2026-12-10)."""
    def grid(self, hole):
        xs, ys = np.meshgrid(np.arange(5) * 10.0, np.arange(4) * 10.0)
        V = np.c_[xs.ravel(), ys.ravel()]
        T = []
        for i in range(4):
            for j in range(3):
                if (i, j) == hole:
                    continue
                a = j * 5 + i
                T += [[a, a + 1, a + 6], [a, a + 6, a + 5]]
        return V, np.array(T)

    def test_inside_on_border_and_outside(self):
        V, T = self.grid(None)
        self.assertEqual(BN.outside_mm([[5, 5], [0, 0], [40, 30], [20, 15]], V, T), 0.0)
        self.assertAlmostEqual(BN.outside_mm([[5, 5], [-3, 10], [40, 34]], V, T), 4.0)

    def test_a_hole_is_outside(self):
        V, T = self.grid((1, 1))                         # the square 10..20 x 10..20 is a hole
        self.assertAlmostEqual(BN.outside_mm([[15, 13]], V, T), 3.0)
        self.assertEqual(BN.outside_mm([[25, 13]], V, T), 0.0)

    def test_empty(self):
        V, T = self.grid(None)
        self.assertEqual(BN.outside_mm([], V, T), 0.0)
        self.assertEqual(BN.outside_mm([[1, 1]], V, T[:0]), float('inf'))


class Wraps(unittest.TestCase):
    """A copy on a piece wrapping the body is pushed out bent (born._bend), not moved in one direction: wraps() says
    which, with Move Outside's limits."""

    def _cylinder(self, turn):
        a = np.linspace(0.0, turn, 40)
        return np.c_[np.cos(a), np.sin(a), np.zeros_like(a)]

    def test_a_flat_or_gently_curved_piece_does_not_wrap(self):
        self.assertFalse(BN.wraps(np.tile([0.0, 0.0, 1.0], (50, 1))))
        self.assertFalse(BN.wraps(self._cylinder(np.radians(80))))

    def test_a_piece_around_the_body_wraps(self):
        self.assertTrue(BN.wraps(self._cylinder(2 * np.pi)))          # all the way round: the mean cancels
        self.assertTrue(BN.wraps(self._cylinder(np.radians(220))))   # most of the way: the sides face apart

    def test_no_normals_do_not_wrap(self):
        self.assertFalse(BN.wraps(np.zeros((0, 3))))
        self.assertFalse(BN.wraps(np.zeros((4, 3))))


class Lift(unittest.TestCase):
    def test_at_least_one_layer_gap(self):
        self.assertEqual(BN.lift_mm(None, None), BN.MIN_LIFT_MM)
        self.assertEqual(BN.lift_mm(0.4, 0.6), BN.MIN_LIFT_MM)
        self.assertAlmostEqual(BN.lift_mm(2.0, 3.0), 2.5)

    def test_shape_on_original_lifted_away(self):
        V, T = _grid()
        Xp = np.c_[V, np.zeros(len(V))] + [0.0, 0.0, 200.0]      # the original flat at z = 200, normal +z
        F = V[:8] * 0.3 + [600.0, 0.0]                            # the copy's layout, drawn elsewhere
        rec = {'from': 'P', 'map': BN.shift_map(F.mean(0), F.mean(0) - [600.0, 0.0] + [10.0, 10.0]), 'lift': 1.0}
        Y, s = BN.shape_on(rec, F, V, T, Xp, _mapper, side=lambda Y_, N_: -1)
        self.assertEqual(s, -1)
        np.testing.assert_allclose(Y[:, 2], 199.0, atol=1e-9)    # 1 mm off the face, on the side asked
        np.testing.assert_allclose(Y[:, :2], BN.apply(rec['map'], F), atol=1e-9)

    def test_mirror_not_lifted(self):
        V, T = _grid()
        Xp = np.c_[V + [50.0, 0.0], np.zeros(len(V))]
        rec = {'from': 'P', 'map': BN.mirror_map([300.0, 50.0], [50.0, 50.0], 0), 'lift': 0.0}
        F = np.array([[300.0, 50.0], [320.0, 40.0]])
        Y, _ = BN.shape_on(rec, F, V, T, Xp, _mapper, mirror=('x', 0.0))
        np.testing.assert_allclose(Y, [[-100.0, 50.0, 0.0], [-80.0, 40.0, 0.0]], atol=1e-9)


class Follow(unittest.TestCase):
    """born.at keeps the two anchors and spins as born: later layout moves of either piece are taken out."""
    def _rec(self):
        m = BN.shift_map([500.0, 0.0], [50.0, 50.0])
        return {'from': 'P', 'map': m, 'lift': 1.0, 'at': {'c': [500.0, 0.0, 0.0], 'p': [50.0, 50.0, 0.0]}}

    def test_unmoved_is_the_map_as_born(self):
        rec = self._rec()
        m = BN.current_map(rec, {'anchor': [500.0, 0.0]}, {'anchor': [50.0, 50.0]})
        np.testing.assert_allclose(m, rec['map'], atol=1e-9)

    def test_copy_moved_aside_still_on_the_same_place(self):
        rec = self._rec()
        m = BN.current_map(rec, {'anchor': [800.0, 120.0]}, {'anchor': [50.0, 50.0]})
        np.testing.assert_allclose(BN.apply(m, [[810.0, 125.0]]), [[60.0, 55.0]], atol=1e-9)

    def test_copy_turned_in_the_layout_does_not_turn_on_the_original(self):
        rec = self._rec()
        # turned 90 degrees about its anchor (core/draft.transform_piece with spin): a point 10 mm right of the
        # anchor is now 10 mm above it, and still lands 10 mm right of the original's point
        m = BN.current_map(rec, {'anchor': [500.0, 0.0], 'spin': 90.0}, {'anchor': [50.0, 50.0]})
        np.testing.assert_allclose(BN.apply(m, [[500.0, 10.0]]), [[60.0, 50.0]], atol=1e-9)

    def test_original_moved_and_turned(self):
        rec = self._rec()
        m = BN.current_map(rec, {'anchor': [500.0, 0.0]}, {'anchor': [0.0, 0.0], 'spin': 90.0})
        np.testing.assert_allclose(BN.apply(m, [[510.0, 0.0]]), [[0.0, 10.0]], atol=1e-9)

    def test_no_anchor_no_map(self):
        self.assertIsNone(BN.current_map(self._rec(), {}, {'anchor': [0, 0]}))
        old = {'from': 'P', 'map': BN.shift_map([0, 0], [1, 1])}              # a record without 'at': as born
        self.assertEqual(BN.current_map(old, {}, {}), old['map'])

    def test_off_the_original_not_written(self):
        V, T = _grid()
        self.assertEqual(BN.outside_mm([[50.0, 50.0], [100.0, 0.0]], V, T), 0.0)
        self.assertAlmostEqual(BN.outside_mm([[130.0, 50.0]], V, T), 30.0)
        rec = {'from': 'P', 'map': BN.shift_map([0, 0], [80.0, 0.0]), 'lift': 1.0}
        Y, _ = BN.shape_on(rec, [[0.0, 10.0], [50.0, 10.0]], V, T, np.c_[V, np.zeros(len(V))], _mapper)
        self.assertIsNone(Y)

    def test_original_deleted_drops_the_record(self):
        spec = {'pieces': [{'name': 'P', 'edges': []}, {'name': 'C', 'edges': []}], 'seams': [], 'folds': [],
                'placement': {'P': {'anchor': [0, 0]}, 'C': {'anchor': [0, 0], 'born': self._rec()}}}
        D.delete_piece(spec, 'P')
        self.assertNotIn('born', spec['placement']['C'])


if __name__ == '__main__':
    unittest.main()
