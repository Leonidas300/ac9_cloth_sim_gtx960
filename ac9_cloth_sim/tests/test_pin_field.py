# SPDX-License-Identifier: GPL-3.0-or-later
"""Painted pins kept on the pattern (core/pin_field.py, a test feature; no bpy): the paint read off one mesh lands on
the same place of the pattern on another mesh of it -- the same mesh, renumbered vertices, every triangle split in
four, the piece moved on the layout with its field -- and the springs share the garment's weight as asked.

  python tests/test_pin_field.py   (from the folder holding ac9_cloth_sim, or with it on the path)
"""
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
from ac9_cloth_sim.core import pin_field as PF  # noqa: E402


def grid(nx, ny, size, x0=0.0):
    """A square piece on the layout as triangles: (flat mm, triangles)."""
    xs, ys = np.meshgrid(np.linspace(0, size, nx), np.linspace(0, size, ny))
    P = np.stack([xs.ravel() + x0, ys.ravel()], 1)
    T = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            T += [[a, a + 1, a + nx + 1], [a, a + nx + 1, a + nx]]
    return P, np.array(T)


def garment():
    """Two pieces side by side; paint on the first falls off from a point over 40 mm, a patch on the second."""
    P0, T0 = grid(11, 11, 100.0)
    P1, T1 = grid(6, 6, 50.0, x0=200.0)
    flat = np.concatenate([P0, P1])
    F = np.concatenate([T0, T1 + len(P0)])
    piece = np.r_[np.zeros(len(P0), int), np.ones(len(P1), int)]
    w = np.clip(1 - np.linalg.norm(flat - [30.0, 40.0], axis=1) / 40.0, 0, 1) * (piece == 0)
    w[(piece == 1) & (flat[:, 0] < 225) & (flat[:, 1] < 25)] = 0.5
    return flat, F, piece, w, ['front', 'pocket']


def split4(flat, F, piece, w):
    E = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
    Eu, inv = np.unique(E, axis=0, return_inverse=True)
    mid = len(flat) + inv.reshape(3, -1).T
    a, b, c = F.T
    ab, bc, ca = mid.T
    F2 = np.concatenate([np.stack(x, 1) for x in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))])
    return (np.concatenate([flat, flat[Eu].mean(1)]), F2, np.concatenate([piece, piece[Eu[:, 0]]]),
            np.concatenate([w, w[Eu].mean(1)]))


class PinField(unittest.TestCase):
    def setUp(self):
        self.flat, self.F, self.piece, self.w, self.names = garment()
        self.fields = PF.capture(self.flat, self.piece, self.F, self.w, self.names)

    def test_only_painted_pieces_are_kept(self):
        self.assertEqual(sorted(self.fields), ['front', 'pocket'])
        self.assertLess(len(self.fields['front']['pts']), (self.piece == 0).sum())

    def test_same_mesh(self):
        got = PF.resolve(self.fields, self.flat, self.piece, self.names)
        self.assertLess(np.abs(got - self.w).max(), 1e-4)

    def test_renumbered_vertices(self):
        perm = np.random.default_rng(1).permutation(len(self.flat))
        got = PF.resolve(self.fields, self.flat[perm], self.piece[perm], self.names)
        self.assertLess(np.abs(got - self.w[perm]).max(), 1e-4)

    def test_finer_mesh(self):
        f2, F2, p2, w2 = split4(self.flat, self.F, self.piece, self.w)
        got = PF.resolve(self.fields, f2, p2, self.names)
        self.assertLess(np.abs(got - w2).max(), 1e-4)

    def test_piece_order_changed(self):
        # the run lists the pieces the other way round: fields are found by name, not by number
        got = PF.resolve(self.fields, self.flat, 1 - self.piece, self.names[::-1])
        self.assertLess(np.abs(got - self.w).max(), 1e-4)

    def test_gone_piece_is_named(self):
        self.assertEqual(PF.missing(self.fields, ['front']), ['pocket'])
        got = PF.resolve(self.fields, self.flat[self.piece == 0], self.piece[self.piece == 0], ['front'])
        self.assertLess(np.abs(got - self.w[self.piece == 0]).max(), 1e-4)

    def test_springs_share_the_weight(self):
        mass = np.full(len(self.flat), 0.001)
        ke, capped = PF.springs(self.w, mass, PF.sink_mm('MEDIUM'))
        self.assertEqual(capped, 0)
        # all the garment's weight on the pin sinks it 0.4 mm
        self.assertAlmostEqual(mass.sum() * 9.81 / ke.sum() * 1000, 0.4, places=6)
        self.assertEqual(int((ke > 0).sum()), int((self.w > 0).sum()))

    def test_small_spot_is_capped(self):
        w = np.zeros(len(self.flat)); w[0] = 1
        ke, capped = PF.springs(w, np.full(len(self.flat), 0.1), 0.2)
        self.assertEqual(capped, 1)
        self.assertEqual(ke.max(), PF.KE_MAX)

    def test_steps(self):
        self.assertEqual([PF.sink_mm(s) for s in ('FIRM', 'MEDIUM', 'SOFT')], [0.2, 0.4, 0.8])
        self.assertEqual(PF.DEFAULT_SINK, 'MEDIUM')


if __name__ == '__main__':
    unittest.main()
