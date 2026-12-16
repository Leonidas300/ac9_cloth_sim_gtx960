# SPDX-License-Identifier: GPL-3.0-or-later
"""Soft pins in the solve (a test feature): the patched kernel adds f = -k (x - t) and H = k I to the pinned vertex,
only for the vertex's color (and dependent points, color < 0), and nothing to other vertices. No target particle.

  <newton_env python> tests/test_pin_kernel.py
"""
import os
import sys
import unittest

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
import importlib.util  # noqa: E402

import warp as wp  # noqa: E402
import newton._src.solvers.vbd  # noqa: E402,F401  (the package the patched module's relative imports name)

wp.config.quiet = True
_spec = importlib.util.spec_from_file_location(
    'newton._src.solvers.vbd.ac9_test_particle_vbd_kernels',
    os.path.join(HERE, '..', 'solver', 'newton_patch', 'particle_vbd_kernels.py'))
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _mod   # warp reads the kernels' annotations from the module by its name
_spec.loader.exec_module(_mod)
K = _mod.ac9_accumulate_pin_force_and_hessian


def run(color):
    pos = wp.array(np.array([[0, 0, 0], [0.001, -0.002, 0.003], [1, 1, 1]], np.float32), dtype=wp.vec3, device='cpu')
    colors = wp.array(np.array([0, 1, -1], np.int32), dtype=int, device='cpu')
    idx = wp.array(np.array([1, 2], np.int32), dtype=int, device='cpu')
    tgt = wp.array(np.array([[0, 0, 0], [1, 1, 0.9]], np.float32), dtype=wp.vec3, device='cpu')
    k = wp.array(np.array([2.5, 4.0], np.float32), dtype=float, device='cpu')
    f = wp.zeros(3, dtype=wp.vec3, device='cpu')
    h = wp.zeros(3, dtype=wp.mat33, device='cpu')
    wp.launch(K, dim=2, inputs=[color, pos, colors, idx, tgt, k], outputs=[f, h], device='cpu')
    return f.numpy(), h.numpy()


class PinKernel(unittest.TestCase):
    def test_own_color(self):
        f, h = run(1)
        np.testing.assert_allclose(f[1], [-0.0025, 0.005, -0.0075], rtol=1e-5)
        np.testing.assert_allclose(h[1], 2.5 * np.eye(3), rtol=1e-6)
        np.testing.assert_allclose(f[0], 0)
        np.testing.assert_allclose(h[0], 0)

    def test_other_color(self):
        f, h = run(0)
        np.testing.assert_allclose(f[1], 0)
        np.testing.assert_allclose(h[1], 0)

    def test_dependent_point_every_color(self):
        for c in (0, 1):
            f, h = run(c)
            np.testing.assert_allclose(f[2], [0, 0, -0.4], atol=1e-6)
            np.testing.assert_allclose(h[2], 4.0 * np.eye(3), rtol=1e-6)


if __name__ == '__main__':
    unittest.main()
