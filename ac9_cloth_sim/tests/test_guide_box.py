# SPDX-License-Identifier: GPL-3.0-or-later
"""A guide as a box, and the ends of a guide at the 3D cursor (core/guide_shape.py, user 2026-12-11):

- A box is closed (four walls, a top, a bottom), and so is a cylinder at the cursor (a top and a bottom); the body's
  guides have no ends. One rule on every face: outside, the nearest face met from outside, the piece's face out;
  Inside, through the faces in front to the far face, the piece's face in.
- A piece's up follows the guide: a wall's up is the box's up, the top's and bottom's the box's back.
- A box is not wrapped round (body_axes.ray_hit passes it by).
- The lines on the far side are not drawn (overlay.facing); with Inside, those on the near side.
- Edit Guides: a guide made a box keeps its width and depth apart; its pair follows; refused while pieces are wrapped
  round it.

Run: blender -b --factory-startup --python tests/test_guide_box.py -- [package parent] [result.json]"""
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
from ac9_cloth_sim import guide_edit as GE, store, units  # noqa: E402
from ac9_cloth_sim.core import body_axes as BA, guide_shape as GS  # noqa: E402

I3 = [[1.0, 0, 0], [0, 1.0, 0], [0, 0, 1.0]]
BOXG = {'o': [0.0, 0.0, 0.0], 'R': I3, 'r': 100.0, 'ry': 50.0, 'h0': 0.0, 'h1': 200.0, 'shape': 'box',
        'kind': 'custom', 'source': 'cursor'}


class Prefs:
    default_unit = 'CM'


class Shapes(unittest.TestCase):
    def test_box_faces(self):
        gd = {'Bag': BOXG}
        front = GS.ray_face(gd, [0, -1000.0, 100.0], [0, 1.0, 0])
        self.assertEqual(front[0], 'Bag')
        np.testing.assert_allclose(front[1], [0, -50.0, 100.0], atol=1e-6)
        np.testing.assert_allclose(front[2], [0, -1.0, 0], atol=1e-9)              # out, toward the viewer
        np.testing.assert_allclose(front[4], [0, 0, 1.0], atol=1e-9)               # up: the box's up
        back = GS.ray_face(gd, [0, -1000.0, 100.0], [0, 1.0, 0], inside=True)
        np.testing.assert_allclose(back[1], [0, 50.0, 100.0], atol=1e-6)
        np.testing.assert_allclose(back[2], [0, -1.0, 0], atol=1e-9)               # in, toward the viewer
        top = GS.ray_face(gd, [10.0, 0, 1000.0], [0, 0, -1.0])                      # closed: the top, up
        np.testing.assert_allclose(top[1], [10.0, 0, 200.0], atol=1e-6)
        np.testing.assert_allclose(top[2], [0, 0, 1.0], atol=1e-9)
        np.testing.assert_allclose(top[4], [0, -1.0, 0], atol=1e-9)                # up: the box's back (-ey)
        inner = GS.ray_face(gd, [10.0, 0, 1000.0], [0, 0, -1.0], inside=True)      # through the top: the bottom
        np.testing.assert_allclose(inner[1], [10.0, 0, 0], atol=1e-6)
        np.testing.assert_allclose(inner[2], [0, 0, 1.0], atol=1e-9)               # in: up
        under = GS.ray_face(gd, [10.0, 0, -1000.0], [0, 0, 1.0])                    # the bottom from below: down
        np.testing.assert_allclose(under[1], [10.0, 0, 0], atol=1e-6)
        np.testing.assert_allclose(under[2], [0, 0, -1.0], atol=1e-9)
        self.assertIsNone(GS.ray_face(gd, [500.0, -1000.0, 100.0], [0, 1.0, 0]))    # beside it
        self.assertIsNone(BA.ray_hit(gd, [0, -1000.0, 100.0], [0, 1.0, 0]))         # not wrapped round

    def test_tilted_box_turns_the_piece(self):
        """A box leaned 30 degrees sideways (about y): a piece laid on its front wall has the box's up as its own,
        not the world's (user 2026-12-11: as round a leaning arm)."""
        a = np.radians(30.0)
        R = [[np.cos(a), 0, -np.sin(a)], [0, 1.0, 0], [np.sin(a), 0, np.cos(a)]]
        hit = GS.ray_face({'Bag': dict(BOXG, R=R)}, [0, -1000.0, 100.0], [0, 1.0, 0])
        fr = BA.flat_frame(hit[1], hit[2], 2.0, up=hit[4])
        np.testing.assert_allclose(fr['R'][1], R[2], atol=1e-6)
        plain = BA.flat_frame(hit[1], hit[2], 2.0)                                  # the world's up, as before
        self.assertLess(float(np.dot(plain['R'][1], R[2])), 0.99)

    def test_cylinder_ends(self):
        cyl = {k: v for k, v in BOXG.items() if k not in ('shape', 'ry')}
        hit = GS.ray_face({'Pot': cyl}, [20.0, 0, -1000.0], [0, 0, 1.0])            # from below: face down
        np.testing.assert_allclose(hit[2], [0, 0, -1.0], atol=1e-9)
        top = GS.ray_face({'Pot': cyl}, [20.0, 0, 1000.0], [0, 0, -1.0])
        np.testing.assert_allclose(top[1], [20.0, 0, 200.0], atol=1e-6)
        inner = GS.ray_face({'Pot': cyl}, [20.0, 0, 1000.0], [0, 0, -1.0], inside=True)
        np.testing.assert_allclose(inner[1], [20.0, 0, 0], atol=1e-6)
        np.testing.assert_allclose(inner[2], [0, 0, 1.0], atol=1e-9)
        self.assertIsNone(GS.ray_face({'Pot': cyl}, [90.0, 90.0, -1000.0], [0, 0, 1.0]))   # past the round edge
        body = dict(cyl, source='bones')
        self.assertIsNone(GS.ray_face({'Arm': body}, [20.0, 0, -1000.0], [0, 0, 1.0]))     # the body's: none
        # a ray slanting in through the top: on the top, not wrapped round the far wall (it was, user 2026-12-11)
        o, d = [-60.0, 0, 230.0], [1.0, 0, -0.5]
        self.assertIsNone(BA.ray_hit({'Pot': cyl}, o, d))
        self.assertEqual(GS.ray_face({'Pot': cyl}, o, d)[5][0], 'top')
        self.assertIsNotNone(BA.ray_hit({'Arm': body}, o, d))           # an open tube: its far wall as before
        side = BA.ray_hit({'Pot': cyl}, [-1000.0, 0, 100.0], [1.0, 0, 0])
        self.assertAlmostEqual(side[3], 900.0)                            # the wall met first
        far = BA.ray_hit({'Pot': cyl}, [-1000.0, 0, 100.0], [1.0, 0, 0], far=True)
        self.assertAlmostEqual(far[3], 1100.0)                            # Inside: the wall it leaves by
        self.assertEqual(len(GS.face_tris(GS.ray_face({'Pot': cyl}, o, d)[5])), 3 * 32)   # the disk drawn on hover

    def test_hover_preview_only_where_a_press_jumps(self):
        """The hover's preview (place_preview) is hidden where a press slides the selection from where it is: a flat
        piece, or one round a guide still there; shown where the pieces would go under the cursor."""
        from ac9_cloth_sim import placement as PL
        sp = {'guides': {'torso': BOXG}, 'placement': {
            'A': {'guide': 'torso', 'theta': 0.0, 'h': 0.0}, 'B': {'guide': 'gone', 'theta': 0.0, 'h': 0.0},
            'F': {'guide': 'flat', 'flat': BA.flat_frame([0, 0, 0], [0, 0, 1.0], 2.0)}}}
        self.assertTrue(PL.moves_from_where_it_is(sp, 'A'))
        self.assertTrue(PL.moves_from_where_it_is(sp, 'F'))
        self.assertFalse(PL.moves_from_where_it_is(sp, 'B'))
        self.assertFalse(PL.moves_from_where_it_is(sp, None))

    def test_face_snap_draws_the_line_held_on(self):
        """On a box's face the snap mark draws only the center line the pieces are held on; both (a cross) at the
        very center (user 2026-12-11)."""
        import types
        from unittest.mock import patch
        from mathutils import Vector
        from ac9_cloth_sim import placement as PL
        top = next(f for f in GS.faces('Box', BOXG) if f[0] == 'top')
        frame = BA.flat_frame(top[1], top[2], PL.LIFT_FLAT)
        with patch.object(PL, 'location_3d_to_region_2d', lambda r, v, p: Vector((p.x * 1000.0, p.y * 1000.0))):
            for ref, held in (([3.0, 40.0, 200.0], [1]), ([40.0, 3.0, 200.0], [0]), ([3.0, 3.0, 200.0], [1, 0])):
                op = types.SimpleNamespace(_ground_ref=lambda f, r=ref: np.asarray(r, float))
                h = PL.AC9_OT_SimPlace._snap_face(op, None, None, (PL.S.FLAT, frame, 'Box', 1.0, None, top))
                self.assertIsNotNone(h[4])
                want = [tuple(np.round(top[3 + 2 * k], 6)) for k in held]          # 0: along u, 1: along v
                self.assertEqual([tuple(np.round(np.asarray(d, float), 6)) for d, _ in op.snap_lines], want)

    def test_flip_through_a_box_face(self):
        """Flip Over on a piece laid on a box's wall takes it to the other side of the wall (user 2026-12-11); on the
        ground it turns over where it lies."""
        from ac9_cloth_sim import placement as PL
        f = BA.flat_frame([100.0, 0.0, 100.0], [1.0, 0.0, 0.0], PL.LIFT_FLAT)
        g1 = PL.flip_flat(f, {'Box': BOXG})
        np.testing.assert_allclose(g1['o'], [100.0 - PL.LIFT_FLAT, 0.0, 100.0], atol=1e-3)
        np.testing.assert_allclose(np.asarray(g1['R'])[2], [-1.0, 0.0, 0.0], atol=1e-6)
        np.testing.assert_allclose(PL.flip_flat(g1, {'Box': BOXG})['o'], f['o'], atol=1e-3)      # and back out
        ground = BA.flat_frame([500.0, 500.0, 0.0], [0.0, 0.0, 1.0], PL.LIFT_FLAT)
        np.testing.assert_allclose(PL.flip_flat(ground, {'Box': BOXG})['o'], ground['o'], atol=1e-6)

    def test_turn_on_a_slanted_thin_guide(self):
        """Held on a cylinder, the mouse along the guide on screen moves the piece along it and across turns it at a
        fixed rate (user 2026-12-11: a thin arm in an A stance); seen end on, the ray as before."""
        from unittest.mock import patch
        from mathutils import Vector
        from ac9_cloth_sim import placement as PL
        q = 0.5 ** 0.5
        arm = {'o': [0.0, 0.0, 0.0], 'R': [[q, 0, -q], [0, 1.0, 0], [q, 0, q]], 'r': 40.0, 'h0': 0.0, 'h1': 400.0}
        # looking along +Y, 1 px per mm on X and Z
        with patch.object(PL, 'location_3d_to_region_2d', lambda r, v, p: Vector((p.x * 1000.0, p.z * 1000.0))), \
                patch.object(PL, 'region_2d_to_origin_3d', lambda r, v, xy: Vector((xy[0] * 0.001, -5.0, xy[1] * 0.001))), \
                patch.object(PL, 'region_2d_to_vector_3d', lambda r, v, xy: Vector((0.0, 1.0, 0.0))):
            t = PL.turn_frame(None, None, 'arm', arm, (200.0 * q, 200.0 * q))
            self.assertAlmostEqual(t['th'], -90.0, delta=0.01)
            self.assertAlmostEqual(t['h'], 200.0, delta=0.01)
            dh, dth = t['inv'] @ np.array([100.0 * q, 100.0 * q])            # along the arm on screen
            self.assertAlmostEqual(dh, 100.0, delta=0.5)
            self.assertAlmostEqual(dth, 0.0, delta=0.5)
            step = 40.0 * np.pi / 180.0 * 30.0                              # 30 deg of the wall facing the eye
            dh, dth = t['inv'] @ np.array([step * q, -step * q])
            self.assertAlmostEqual(dh, 0.0, delta=0.5)
            self.assertAlmostEqual(abs(dth), 30.0, delta=0.5)
            end_on = dict(arm, R=[[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]], h0=-400.0, h1=400.0)
            self.assertIsNone(PL.turn_frame(None, None, 'arm', end_on, (10.0, 10.0)))

    def test_box_before_a_cylinder(self):
        """A box in front of the torso: the box's face, not the torso's wall behind it (Fable 2026-12-11 A-2)."""
        torso = {'o': [0.0, 300.0, 0.0], 'R': I3, 'r': 150.0, 'h0': 0.0, 'h1': 600.0, 'kind': 'custom',
                 'source': 'bones'}
        gd = {'Bag': dict(BOXG), 'torso': torso}
        hit = GS.guide_hit(gd, [0, -1000.0, 100.0], [0, 1.0, 0])
        self.assertEqual((hit[0], hit[1][0]), ('FACE', 'Bag'))
        self.assertAlmostEqual(hit[1][3], 950.0)
        hit = GS.guide_hit(gd, [400.0, -1000.0, 100.0], [-0.2, 1.0, 0])     # past the box: the torso
        self.assertEqual(hit[0], 'WALL')

    def test_cylinder_outline(self):
        """A cylinder seen from 1 m in front (Fable 2026-12-11 B-3): its outline -- two lines where the wall turns
        away, at acos(r / distance) each side of the eye's direction -- and only the near side's arcs and lines, the
        arcs ending on the outline; Inside: the far side, the outline the same. An orthographic view: 90 degrees."""
        from ac9_cloth_sim import overlay as OV
        body = {'o': [0.0, 0.0, 0.0], 'R': I3, 'r': 100.0, 'h0': 0.0, 'h1': 200.0, 'kind': 'custom', 'source': 'bones'}
        eye = np.array([0.0, -1.0, 0.1])                                            # m: 1000 mm in front (-y)
        phi, w = GS.visible_range(body, eye * 1000.0, True)
        self.assertAlmostEqual(phi, -90.0)
        self.assertAlmostEqual(w, np.degrees(np.arccos(0.1)), places=6)
        self.assertEqual(GS.visible_range(body, [0, 0, 1.0], False), 'ALL')
        self.assertEqual(GS.visible_range(body, [0.0, 50.0, 100.0], True), 'IN')
        cols = dict(OV.GUIDE_COLS, outline=(1, 0, 0, 1))
        for inside in (False, True):
            P, C = OV.cylinder_lines('Arm', body, eye, True, inside, cols)
            P = np.reshape(np.asarray(P), (-1, 2, 3)) * 1000.0
            C = np.reshape(np.asarray(C), (-1, 2, 4))[:, 0]
            outline = P[(C == (1, 0, 0, 1)).all(1)]
            self.assertEqual(len(outline), 2)
            ang = sorted(float(np.degrees(np.arctan2(q[0, 1], q[0, 0]))) for q in outline)
            self.assertAlmostEqual(ang[0], -90.0 - w, places=3)
            self.assertAlmostEqual(ang[1], -90.0 + w, places=3)
            ys = P[:, :, 1].mean(1)
            near = ys < -100.0 * np.cos(np.radians(w)) + 1e-6
            rest = ~(C == (1, 0, 0, 1)).all(1)
            self.assertTrue((near[rest] if not inside else ~near[rest]).all(), inside)
            ends = {round(float(np.degrees(np.arctan2(p[1], p[0]))), 3) for q in P[rest] for p in q
                    if abs(np.hypot(p[0], p[1]) - 100.0) < 1e-3}
            self.assertIn(round(-90.0 - w, 3), ends)                                # arcs end on the outline
        P, C = OV.cylinder_lines('Pot', dict(body, source='cursor'), np.array([0.0, -1.0, 2.0]), True, False, cols)
        floor = OV.floor_lines('Pot', dict(body, source='cursor'))
        self.assertFalse(any(np.allclose(P[i], floor[0]) for i in range(len(P))))  # seen from above: no bottom
        P, C = OV.cylinder_lines('Pot', dict(body, source='cursor'), np.array([0.0, -1.0, -2.0]), True, False, cols)
        self.assertTrue(any(np.allclose(P[i], floor[0]) for i in range(len(P))))   # from below: the bottom whole

    def test_far_side_hidden(self):
        """Seen from +x: the lines along the cylinder at 0 degrees (+x) drawn, at 180 not; Inside the other way."""
        from ac9_cloth_sim import overlay as OV
        body = {k: v for k, v in BOXG.items() if k not in ('shape', 'ry')}
        body['source'] = 'bones'
        for name, g in (('Arm', body), ('Bag', BOXG), ('Pot', dict(body, source='cursor'))):
            r, d, fb, sd = OV.guide_parts(g)
            P = r + d + fb + sd + OV.floor_lines(name, g)
            N = OV.guide_normals(name, g)
            self.assertEqual(len(N) * 2, len(P), name)
        r, d, fb, sd = OV.guide_parts(body)
        P = r + d + fb + sd
        N = OV.guide_normals('Arm', body)
        eye = np.array([5.0, 0.0, 0.1])                                             # m, far along +x
        out = OV.facing(P, N, eye, True)
        inn = OV.facing(P, N, eye, True, inside=True)
        k0 = (len(r) + len(d) + len(fb) + 0 * 2) // 2                               # the line at 0 degrees
        k180 = k0 + 1
        self.assertTrue(out[k0])
        self.assertFalse(out[k180])
        self.assertFalse(inn[k0])
        self.assertTrue(inn[k180])
        self.assertTrue(0.3 < out.mean() < 0.7)                                     # about half drawn


class BoxEdit(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_empty=True)
        self.C = bpy.context
        self._prefs = units._prefs
        units._prefs = lambda context: Prefs
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_avatar(), {'FINISHED'})
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G"), {'FINISHED'})

    def tearDown(self):
        units._prefs = self._prefs

    def test_make_box(self):
        self.C.scene.cursor.location = (0.4, 0.0, 1.0)
        bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag")
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        try:
            GE.select(self.C, 'Bag')
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_make_pair(), {'FINISHED'})
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_set_shape(shape='box'), {'FINISHED'})
            self.assertEqual(GE.picked(), ['Bag_L'])
            sc = self.C.scene
            sc.ac9_guide_width = 0.3
            sc.ac9_guide_depth = 0.12
            self.C.view_layer.update()
            GE._mirror_moved(self.C.scene)
            GE._write(self.C)
            gs = store.get(self.C)[0]['guides']
            self.assertEqual((gs['Bag_L'].get('shape'), gs['Bag_R'].get('shape')), ('box', 'box'))
            self.assertAlmostEqual(gs['Bag_L']['r'], 150.0, delta=0.05)
            self.assertAlmostEqual(gs['Bag_L']['ry'], 60.0, delta=0.05)
            self.assertAlmostEqual(gs['Bag_R']['ry'], 60.0, delta=0.05)               # the pair follows
            self.assertEqual(len(GE.objects()['Bag_L'].data.vertices), 8)
            # wrapped pieces round it: back to a cylinder is fine, a box refused
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_set_shape(shape='cylinder'), {'FINISHED'})
            self.assertNotIn('shape', store.get(self.C)[0]['guides']['Bag_L'])
            sp = json.loads(json.dumps(store.get(self.C)[0]))
            sp['placement'] = {'P': {'guide': 'Bag_L', 'theta': 0.0, 'h': 0.0, 'anchor': [0, 0]}}
            self.assertTrue(GE.set_shape(sp, 'Bag_L', 'box'))
        finally:
            GE.finish(self.C)


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    suite = unittest.TestSuite([unittest.defaultTestLoader.loadTestsFromTestCase(c) for c in (Shapes, BoxEdit)])
    res = unittest.TextTestRunner(verbosity=2).run(suite)
    out = {'ok': res.wasSuccessful(), 'run': res.testsRun,
           'failures': [str(t) + ': ' + m[-900:] for t, m in res.failures + res.errors]}
    if len(args) > 1:
        with open(args[1], 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=1)
    sys.exit(0 if res.wasSuccessful() else 1)


main()
