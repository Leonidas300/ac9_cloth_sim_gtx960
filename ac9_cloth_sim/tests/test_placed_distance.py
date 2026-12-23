# SPDX-License-Identifier: GPL-3.0-or-later
"""The adjusted shapes are made on a mesh no finer than dress.PLACED_MM, whatever the Particle Distance, and a run
starts from them at its own. Headless, as test_place_candidate: pass the package parent after --."""
import copy
import sys
import unittest

import bpy
import numpy as np

if '--' in sys.argv:
    sys.path.insert(0, sys.argv[sys.argv.index('--') + 1])
import ac9_cloth_sim
from ac9_cloth_sim import dress as D, placed_view as PV, placement as PL, store
from ac9_cloth_sim.core import draft, spec as S


class PlacedDistance(unittest.TestCase):
    def setUp(self):
        self.ctx = bpy.context
        for ob in PV.objects(None).values():
            bpy.data.objects.remove(ob)
        self.props = self.ctx.scene.ac9_cloth_sim
        self.props.follow_edits, self.props.body, self.props.mesh_size = False, None, 4.
        sp = S.new_spec(self._testMethodName)
        draft.add_polygon(sp, [[0, 0], [200, 0], [200, 150], [0, 150]], name='A')
        sp['placement'] = {'A': dict(guide='flat', anchor=[0, 0], flat=dict(o=[0, 0, 100], R=np.eye(3).tolist()))}
        store.new_text(self.ctx, sp['name'])
        store.write(self.ctx, sp, keep=True)
        PL.show_placed(self.ctx)

    def piece(self):
        return PV.objects(store.get(self.ctx)[0])['A']

    def test_adjusted_shape_does_not_follow_a_fine_particle_distance(self):
        n = len(self.piece().data.vertices)
        self.assertLess(n, 400)
        self.assertEqual(D.placed_h(self.ctx), D.PLACED_MM)
        self.props.mesh_size = 20.
        self.assertEqual(D.placed_h(self.ctx), 20.)

    def test_a_run_starts_from_the_shape_shown_at_its_own_distance(self):
        ob = self.piece()
        co = np.empty(len(ob.data.vertices) * 3)
        ob.data.vertices.foreach_get('co', co)
        co = co.reshape(-1, 3)
        co[:, 2] += .02 * np.sin(co[:, 0] * 20)                     # shaped by hand, not only moved
        ob.data.vertices.foreach_set('co', co.ravel())
        ob.location.x += .05
        self.ctx.view_layer.update()
        shown = PV.shape_snapshot(ob)
        D.screen_ready(self.ctx, None, mode='START')
        now = PV.shape_snapshot(self.piece())
        self.assertGreater(len(now.world_mm), 5 * len(shown.world_mm))
        want = D._bary_map_extend(now.flat, shown.flat, shown.triangles, shown.world_mm)
        self.assertLess(float(np.linalg.norm(now.world_mm - want, axis=1).max()), .01)
        # a finer shape of its own is never put back on the coarse mesh
        self.assertEqual(D.placed_h(self.ctx), 4.)

    def test_only_moved_the_shape_is_coarse_again_after_a_run(self):
        self.piece().location.x += .05
        self.ctx.view_layer.update()
        D.screen_ready(self.ctx, None, mode='START')
        self.assertGreater(len(self.piece().data.vertices), 1000)
        self.assertEqual(D.placed_h(self.ctx), D.PLACED_MM)

    def test_the_background_mesh_makes_both_and_a_run_does_not_wait_for_the_pause(self):
        import time
        spec = copy.deepcopy(store.get(self.ctx)[0])
        draft.add_polygon(spec, [[300, 0], [420, 0], [420, 90], [300, 90]], name='B')
        wait, D._PREWARM_FINE_S = D._PREWARM_FINE_S, 60.
        before = sys.getswitchinterval()
        try:
            self.assertTrue(D.prewarm_build(spec, 4., D.PLACED_MM))
            t = time.monotonic()
            pat, _ = D._build_cached(spec, 4.)
            self.assertLess(time.monotonic() - t, 30.)
        finally:
            D._PREWARM_FINE_S = wait
        self.assertEqual(sys.getswitchinterval(), before)
        fresh, _ = D.pattern_build.build(spec, 4.)
        for i in range(len(fresh['names'])):
            np.testing.assert_array_equal(pat[f'V{i}'], fresh[f'V{i}'])


if __name__ == '__main__':
    if not hasattr(bpy.types.Scene, 'ac9_cloth_sim'):
        ac9_cloth_sim.register()
    r = unittest.main(argv=['test_placed_distance'], exit=False).result
    sys.exit(not r.wasSuccessful())
