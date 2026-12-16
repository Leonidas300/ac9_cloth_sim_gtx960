# SPDX-License-Identifier: GPL-3.0-or-later
"""Prepare common kernels on a private model after Newton's patches are installed."""
import importlib


def add_static_mesh(builder, newton):
    """A closed, outward tetrahedron, far from the cloth; never a user body."""
    import numpy as np
    vertices = np.asarray([[0, 0, -1], [.01, 0, -1], [0, .01, -1], [0, 0, -1.01]], dtype=np.float32)
    indices = np.asarray([0, 1, 2, 0, 3, 1, 1, 3, 2, 2, 3, 0], dtype=np.int32)
    builder.add_shape_mesh(-1, mesh=newton.Mesh(vertices, indices))


def load_common(wp, device):
    device = wp.get_device(device)
    if not device.is_cuda:
        return
    # These exact variants are exercised by the private preparation model and
    # a garment with a static body mesh. Do not load every registered module:
    # contact factories use other block sizes and CPU kernels are separate.
    kernels = (
        ('newton._src.geometry.inertia', 'compute_solid_mesh_inertia'),
        ('newton._src.geometry.bvh', 'compute_particle_bvh_bounds'),
        ('newton._src.solvers.vbd.particle_vbd_kernels', 'apply_truncation_ts'),
        ('newton._src.solvers.vbd.rigid_vbd_kernels', 'init_body_particle_contacts'),
    )
    modules = [getattr(importlib.import_module(name), kernel).module for name, kernel in kernels]
    wp.force_load(device=device, modules=modules, block_dim=256, max_workers=2)
