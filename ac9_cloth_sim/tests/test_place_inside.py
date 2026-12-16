# SPDX-License-Identifier: GPL-3.0-or-later
"""A piece placed on the inside of a guide (3D Placement's Inside, Flip Over; a lining):

- The preview (overlay.laid_mm) and the start shape Dress makes (the placed object) lie INSIDE_GAP inside the guide's
  wall, the cloth's face in; on the outside, at the wall or out, the face out.
- Seen from inside, the piece reads as drawn: its anchor stays where it was put.
- Flip Over turns a wrapped piece in and back out, and a flat piece over where it lies (its face the other way).
- 3D Placement's Inside takes the far wall of a guide under the cursor (core/body_axes.ray_hit far).

Run: blender -b --factory-startup --python tests/test_place_inside.py -- [package parent] [result.json]"""
import importlib.util
import json
import sys
import unittest
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if 'ac9_cloth_sim' not in sys.modules:
    spec = importlib.util.spec_from_file_location('ac9_cloth_sim', ROOT / '__init__.py',
                                                  submodule_search_locations=[str(ROOT)])
    addon = importlib.util.module_from_spec(spec)
    sys.modules['ac9_cloth_sim'] = addon
    spec.loader.exec_module(addon)
    addon.register()
from ac9_cloth_sim import placement as PL, store, overlay as OV, placed_view as PLV, units  # noqa: E402
from ac9_cloth_sim.core import body_axes as BA, spec as S, draft as DR  # noqa: E402


class Prefs:
    default_unit = 'CM'


W, H = 300.0, 200.0


class PlaceInside(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_empty=True)
        self.C = bpy.context
        self._prefs = units._prefs
        units._prefs = lambda context: Prefs
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_avatar(), {'FINISHED'})
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G"), {'FINISHED'})
        sp = json.loads(json.dumps(store.get(self.C)[0]))
        DR.add_polygon(sp, [[0, 0], [W, 0], [W, H], [0, H]], name='P')
        h = 0.5 * (sp['guides']['torso']['h0'] + sp['guides']['torso']['h1'])
        sp['placement'] = {'P': {'guide': 'torso', 'theta': -90.0, 'h': h, 'anchor': [W / 2, H / 2]}}
        store.put(self.C, sp)
        from ac9_cloth_sim import pattern_view as PV
        PV.rebuild(self.C, *store.get(self.C))

    def tearDown(self):
        units._prefs = self._prefs

    def spec(self):
        return store.get(self.C)[0]

    def facing(self, pl):
        """(radius of the anchor's world point, the face's normal along the outward radius) from the preview."""
        g = self.spec()['guides']['torso']
        Q = np.array([[W / 2, H / 2], [W / 2 + 10, H / 2], [W / 2, H / 2 + 10]])
        A, B, C = OV.laid_mm(self.spec(), pl, Q)
        R = np.asarray(g['R'], float)
        rel = A - np.asarray(g['o'], float)
        rad = rel - (rel @ R[2]) * R[2]
        n = np.cross(B - A, C - A)
        return float(np.linalg.norm(rad)), float(n @ rad / np.linalg.norm(rad) / np.linalg.norm(n))

    def placed_radius(self):
        if 'P' not in PLV.objects(self.spec()):
            self.assertEqual(PL.remake_missing(self.C, self.spec(), ['P']), [])
        g = self.spec()['guides']['torso']
        ob = PLV.objects(self.spec())['P']
        X = np.array([ob.matrix_world @ v.co for v in ob.data.vertices]) * 1000.0
        R = np.asarray(g['R'], float)
        rel = X - np.asarray(g['o'], float)
        rad = rel - (rel @ R[2])[:, None] * R[2]
        # the faces' normals along the outward radius at their first corner: + out, - in
        M3 = np.array(ob.matrix_world.to_3x3())
        sgn = [float((M3 @ np.array(f.normal)) @ rad[f.vertices[0]]) for f in ob.data.polygons]
        self.last_facing = float(np.mean(np.sign(sgn)))
        return float(np.median(np.linalg.norm(rad, axis=1)))

    def flip(self):
        bpy.ops.object.select_all(action='DESELECT')
        from ac9_cloth_sim import selection as SEL
        SEL.apply(self.C, ['P'], 'SET', active='P', view='world')
        done, why = PL.set_flip(self.C, ['P'])
        self.assertEqual(done, ['P'], why)

    def test_wrapped_inside_and_back(self):
        r = self.spec()['guides']['torso']['r']
        ra, out = self.facing(self.spec()['placement']['P'])
        self.assertGreater(out, 0.99)
        self.assertGreaterEqual(ra, r - 0.01)
        r0 = self.placed_radius()
        self.assertGreater(self.last_facing, 0.9)
        self.flip()
        pl = self.spec()['placement']['P']
        self.assertTrue(pl.get('inside'))
        ri, inn = self.facing(pl)
        self.assertLess(inn, -0.99)                                  # the face in
        self.assertAlmostEqual(ri, r - S.INSIDE_GAP, delta=0.01)
        r1 = self.placed_radius()
        self.assertLess(self.last_facing, -0.9)                      # the placed object's faces in
        self.assertLess(r1, r - S.INSIDE_GAP + 1.0)                  # the start shape inside the wall, as drawn
        self.assertLess(r1, r0)
        self.flip()
        self.assertNotIn('inside', self.spec()['placement']['P'])
        self.assertGreater(self.facing(self.spec()['placement']['P'])[1], 0.99)

    def test_flat_flip(self):
        sp = json.loads(json.dumps(self.spec()))
        sp['placement']['P'] = {'guide': S.FLAT, 'flat': BA.flat_frame([0, -400.0, 0], [0, 0, 1.0], 2.0),
                                'anchor': [W / 2, H / 2]}
        store.put(self.C, sp)
        n0 = np.asarray(self.spec()['placement']['P']['flat']['R'])[2]
        self.flip()
        f = self.spec()['placement']['P']['flat']
        np.testing.assert_allclose(np.asarray(f['R'])[2], -n0, atol=1e-6)
        Q = np.array([[0, 0], [10, 0], [0, 10]], float)
        A, B, C = BA.lay_flat(f, Q, [0, 0])
        self.assertLess(float(np.cross(B - A, C - A) @ n0), 0.0)      # the face down now

    def test_ray_far(self):
        g = self.spec()['guides']['torso']
        o = np.asarray(g['o'], float) + np.array([0, -2000.0, 0.5 * (g['h0'] + g['h1'])])
        near = BA.ray_hit({'torso': g}, o, [0, 1.0, 0])
        far = BA.ray_hit({'torso': g}, o, [0, 1.0, 0], far=True)
        self.assertLess(near[3], far[3])
        self.assertAlmostEqual(far[3] - near[3], 2 * g['r'], delta=2.0)


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(PlaceInside))
    out = {'ok': res.wasSuccessful(), 'run': res.testsRun,
           'failures': [str(t) + ': ' + m[-900:] for t, m in res.failures + res.errors]}
    if len(args) > 1:
        with open(args[1], 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=1)
    sys.exit(0 if res.wasSuccessful() else 1)


main()
