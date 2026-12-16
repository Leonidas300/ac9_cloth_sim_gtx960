# SPDX-License-Identifier: GPL-3.0-or-later
"""Guides a person adds (guide_add.py) on the avatar Add Avatar brings in.

- At the 3D cursor: a guide of its own (not the body's), placed round with no body; the ground stays open.
- From bones: the left upper and lower arm selected give one guide each side, measured from the body round them, the
  right one found by name, the pair's frames mirror images, each naming the other.
- Rebuild Auto Guides finds the six again and keeps the added guides as they are; the body keeps the six and the
  bone guides for the next garment, not the cursor guide.
- Remove: refused while a piece is placed round the guide or its partner; else both gone, the six too, and a garment
  whose six were removed keeps them off until Rebuild (user 2026-12-11).
- Two points: one guide on the center plane when near it; measured once, a pose does not move it.
- Edit Guides' mirror moves a pair's partner as its mirror image and keeps what the partner is.

Run: blender -b --factory-startup --python tests/test_guide_add.py -- [package parent] [result.json]"""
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
from ac9_cloth_sim import guide_add as GA, placement as PL, store, toolbar as TB, units  # noqa: E402
from ac9_cloth_sim.core import bone_guide as BG, guide_kind as GK  # noqa: E402

ARM_L = ('upperarm_l', 'lowerarm_l')


class Prefs:
    default_unit = 'CM'


class GuideAdd(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_empty=True)
        self.C = bpy.context
        self._prefs = units._prefs
        units._prefs = lambda context: Prefs
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_avatar(), {'FINISHED'})
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G"), {'FINISHED'})
        self.body = self.C.scene.ac9_cloth_sim.body
        self.arm, why = GA.armature_of(self.body)
        self.assertIsNotNone(self.arm, why)

    def tearDown(self):
        units._prefs = self._prefs

    def select(self, names):
        for pb in self.arm.pose.bones:
            pb.select = pb.name in names

    def spec(self):
        return store.get(self.C)[0]

    def add_arms(self, name="Sleeve"):
        self.select(ARM_L)
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_bones('EXEC_DEFAULT', name=name), {'FINISHED'})
        return self.spec()['guides']

    def test_cursor_guide(self):
        self.C.scene.cursor.location = (0.4, 0.1, 0.8)
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag"), {'FINISHED'})
        gs = self.spec()['guides']
        g = gs['Bag']
        self.assertEqual((GK.kind('Bag', g), GK.source('Bag', g), GK.attached('Bag', g)), ('custom', 'cursor', False))
        np.testing.assert_allclose(g['o'], [400.0, 100.0, 800.0], atol=1e-3)
        self.assertEqual((g['h0'], g['h1']), (0.0, 300.0))          # standing on the cursor (user 2026-12-11)
        # a reserved name is given another
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="torso"), {'FINISHED'})
        self.assertIn('torso.001', self.spec()['guides'])
        # no body: the cursor guides are still there to place round, the body's are not; the ground stays open
        self.C.scene.ac9_cloth_sim.body = None
        pg = TB.placement_guides(self.C, self.spec())
        self.assertEqual(sorted(pg), ['Bag', 'torso.001'])
        self.assertTrue(PL.ground_allowed(self.C))

    def test_bag_without_body(self):
        """Pieces round a guide added at the 3D cursor are placed and prepared with no body (core/prepare_plan); a
        piece round one of the body's is still refused then."""
        from ac9_cloth_sim import dress as D, placed_view as PLV
        from ac9_cloth_sim.core import draft as DR
        self.C.scene.cursor.location = (0.0, 0.0, 1.0)
        bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag")
        sp = json.loads(json.dumps(self.spec()))
        w = round(np.pi * 80.0 * 1.15, 1)
        DR.add_polygon(sp, [[0, 0], [w, 0], [w, 250], [0, 250]], name='BF')
        DR.add_polygon(sp, [[w + 100, 0], [2 * w + 100, 0], [2 * w + 100, 250], [w + 100, 250]], name='BB')
        sp['placement'] = {'BF': {'guide': 'Bag', 'theta': 90.0, 'h': 0.0, 'anchor': [w / 2, 125.0]},
                           'BB': {'guide': 'Bag', 'theta': -90.0, 'h': 0.0, 'anchor': [1.5 * w + 100, 125.0]}}
        store.put(self.C, sp)
        from ac9_cloth_sim import pattern_view as PV
        PV.rebuild(self.C, *store.get(self.C))
        self.C.scene.ac9_cloth_sim.body = None
        self.assertEqual(PL.remake_missing(self.C, self.spec(), ['BF', 'BB']), [])
        self.assertEqual(sorted(PLV.objects(self.spec())), ['BB', 'BF'])
        D.prepare(self.C, 20.0)                                       # no refusal
        sp = json.loads(json.dumps(self.spec()))
        sp['placement']['BB'] = dict(sp['placement']['BB'], guide='torso')
        store.put(self.C, sp)
        with self.assertRaises(ValueError):
            D.prepare(self.C, 20.0)

    def test_bones_both_sides(self):
        gs = self.add_arms()
        L, R = gs['Sleeve_L'], gs['Sleeve_R']
        self.assertEqual((L['side'], R['side'], L['mirror'], R['mirror']), ('L', 'R', 'Sleeve_R', 'Sleeve_L'))
        self.assertEqual(L['bones']['names'], list(ARM_L))
        self.assertEqual(R['bones']['names'], ['upperarm_r', 'lowerarm_r'])
        self.assertTrue(GK.attached('Sleeve_L', L))
        self.assertAlmostEqual(L['r'], R['r'], delta=0.5)
        self.assertTrue(50.0 < L['r'] < 90.0, L['r'])               # the avatar's arm, with the margin
        np.testing.assert_allclose(np.asarray(R['R']), BG.mirrored_frame(L['R']), atol=1e-4)
        cx = float(gs['torso']['o'][0])
        self.assertLess(abs((L['o'][0] - cx) + (R['o'][0] - cx)), 2.0)
        self.assertTrue(GK.on_arm(self.spec(), 'Sleeve_L'))
        # kept on the body for the next garment (the six and the bone guides, never a cursor guide)
        kept = json.loads(self.body[PL.BODY_GUIDES])['guides']
        self.assertIn('Sleeve_L', kept)
        bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag")
        kept = json.loads(self.body[PL.BODY_GUIDES])['guides']
        self.assertNotIn('Bag', kept)
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G2"), {'FINISHED'})
        g2 = self.spec()['guides']
        self.assertIn('Sleeve_R', g2)
        self.assertNotIn('Bag', g2)

    def test_detect_keeps_added(self):
        gs = self.add_arms()
        bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag")
        six = {k: gs[k] for k in GK.AUTO if k in gs}
        self.assertEqual(bpy.ops.ac9_cloth_sim.detect_guides(), {'FINISHED'})
        after = self.spec()['guides']
        self.assertEqual(sorted(after), sorted(set(six) | {'Sleeve_L', 'Sleeve_R', 'Bag'}))
        for k in six:
            self.assertEqual(json.dumps(after[k], sort_keys=True), json.dumps(six[k], sort_keys=True), k)
        self.assertEqual(json.dumps(after['Sleeve_L'], sort_keys=True), json.dumps(gs['Sleeve_L'], sort_keys=True))
        self.assertEqual(after['Sleeve_R']['mirror'], 'Sleeve_L')
        self.assertEqual(PL.guide_state(self.C, self.spec()), 'ok')

    def test_remove(self):
        self.add_arms()
        sp = self.spec()
        cx0 = PL.PLV.center_x(sp)
        store.put(self.C, dict(sp, placement={'P1': {'guide': 'Sleeve_R'}}))
        sp = json.loads(json.dumps(self.spec()))
        self.assertTrue(GA.remove(sp, 'Sleeve_L')[1])                 # a piece is round its partner
        sp['placement'] = {}
        self.assertEqual(GA.remove(sp, 'Sleeve_R'), (['Sleeve_R', 'Sleeve_L'], ''))     # the pair together
        self.assertEqual(GA.remove(sp, 'arm_L'), (['arm_L', 'arm_R'], ''))              # the six too
        self.assertTrue(sp['body']['no_auto'])
        self.assertEqual(GA.remove(sp, 'torso'), (['torso'], ''))
        self.assertAlmostEqual(PL.PLV.center_x(sp), cx0, delta=1e-6)  # the mirror plane stays the body's
        store.put(self.C, sp)
        # the six stay off: a new garment on this body does not bring them, nor does the automatic detection
        self.assertEqual(PL.auto_guides(self.C), '')
        self.assertNotIn('arm_L', self.spec()['guides'])
        # Rebuild Auto Guides brings them back
        self.assertEqual(bpy.ops.ac9_cloth_sim.detect_guides(), {'FINISHED'})
        self.assertTrue(set(GK.AUTO) <= set(self.spec()['guides']))
        self.assertNotIn('no_auto', self.spec()['body'])

    def test_edit_mirror_keeps_attributes(self):
        from ac9_cloth_sim import guide_edit as GE
        x0 = self.add_arms()['Sleeve_R']['o'][0]
        self.C.scene.ac9_cloth_sim.guide_mirror = True
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        try:
            obs = GE.objects()
            obs['Sleeve_L'].location.x += 0.02
            self.C.view_layer.update()
            GE._mirror_moved(self.C.scene)
            GE._write(self.C)
        finally:
            GE.finish(self.C)
        gs = self.spec()['guides']
        self.assertEqual((gs['Sleeve_R']['side'], gs['Sleeve_R']['mirror']), ('R', 'Sleeve_L'))
        self.assertEqual(gs['Sleeve_R']['bones']['names'], ['upperarm_r', 'lowerarm_r'])
        cx = float(gs['torso']['o'][0])
        self.assertAlmostEqual(gs['Sleeve_L']['o'][0] - cx, -(gs['Sleeve_R']['o'][0] - cx), delta=0.5)
        self.assertAlmostEqual(gs['Sleeve_R']['o'][0] - x0, -20.0, delta=0.5)      # the partner moved too

    def _clicks(self):
        """A left shoulder's top and the left wrist: the skin points nearest a little above the bones' heads."""
        from ac9_cloth_sim.core import measure as ME
        B = GA._body(self.C, self.body)
        Mw = np.array(self.arm.matrix_world)
        at = lambda n: (Mw[:3, :3] @ np.array(self.arm.pose.bones[n].head) + Mw[:3, 3]) * 1000.0 + [0, 0, 40.0]
        return ME.surface_anchor(B, at('upperarm_l'))[2], ME.surface_anchor(B, at('hand_l'))[2]

    def _angle(self, g, h):
        return np.degrees(np.arccos(min(1.0, abs(float(np.asarray(g['R'])[2] @ np.asarray(h['R'])[2])))))

    def test_points_both_sides_measured_once(self):
        """Two points on the arm's top give a guide through the arm's middle (as the one along its bones), its mirror
        on the other side. Measured once: posed 30 degrees, Rebuild leaves it as it was (user 2026-12-11)."""
        sp = json.loads(json.dumps(self.spec()))
        keys, notes = GA.add_from_points(self.C, sp, 'Pts', *self._clicks())
        self.assertEqual((keys, notes), (['Pts_L', 'Pts_R'], []))
        self.select(ARM_L)
        GA.add_from_bones(self.C, sp, 'Bones')
        store.put(self.C, sp)
        gs = self.spec()['guides']
        L, R, BL = gs['Pts_L'], gs['Pts_R'], gs['Bones_L']
        self.assertEqual((L['source'], L['side'], L['mirror'], R['mirror']), ('points', 'L', 'Pts_R', 'Pts_L'))
        self.assertNotIn('anchors', L)
        self.assertNotIn('measured', L)
        self.assertTrue(GK.attached('Pts_L', L))
        self.assertLess(self._angle(L, BL), 2.0)                     # 0.25 deg (2026-12-10)
        self.assertAlmostEqual(L['r'], BL['r'], delta=5.0)           # 67.5 / 68.4 mm
        np.testing.assert_allclose(np.asarray(R['R']), BG.mirrored_frame(L['R']), atol=1e-3)
        self.assertAlmostEqual(L['r'], R['r'], delta=0.5)
        # the guide's root (the first click, the shoulder) is its h1 end, at its origin
        self.assertAlmostEqual(L['h1'], 0.0, delta=1e-6)
        for side in ('l', 'r'):
            pb = self.arm.pose.bones['upperarm_' + side]
            pb.rotation_mode = 'XYZ'
            pb.rotation_euler = (0.0, 0.0, np.radians(30.0))
        self.C.view_layer.update()
        before = json.dumps({k: gs[k] for k in ('Pts_L', 'Pts_R')}, sort_keys=True)
        level, _msg = PL.detect(self.C, self.body)
        self.assertEqual(level, 'INFO')
        gs = self.spec()['guides']
        self.assertEqual(json.dumps({k: gs[k] for k in ('Pts_L', 'Pts_R')}, sort_keys=True), before)

    def test_points_on_the_center(self):
        """Two points a little off the body's center (the neck's front, 20 mm to one side) make one guide, on the
        center plane."""
        from ac9_cloth_sim.core import measure as ME
        sp = json.loads(json.dumps(self.spec()))
        n = sp['guides']['neck']
        cx = PL.PLV.center_x(sp)
        o = np.asarray(n['o'], float)
        B = GA._body(self.C, self.body)
        a = ME.surface_anchor(B, o + [cx - o[0] + 20.0, -80.0, n['h0'] + 10.0])[2]
        b = ME.surface_anchor(B, o + [cx - o[0] + 20.0, -80.0, n['h1'] - 10.0])[2]
        keys, _ = GA.add_from_points(self.C, sp, 'Collar', a, b)
        self.assertEqual(keys, ['Collar'])
        g = sp['guides']['Collar']
        self.assertAlmostEqual(g['o'][0], cx, delta=1e-6)
        self.assertAlmostEqual(g['R'][2][0], 0.0, delta=1e-9)

    def test_points_body_not_a_person(self):
        """A body that is not a person standing (a capsule lying along x): the guide is added between two points and
        Rebuild does not stop on it; the guide stays as it was."""
        from ac9_cloth_sim.core import measure as ME
        bpy.ops.mesh.primitive_cylinder_add(vertices=32, radius=0.15, depth=0.8, rotation=(0, np.pi / 2, 0),
                                            location=(0, 0, 0.5))
        lying = self.C.active_object
        self.C.scene.ac9_cloth_sim.body = lying
        sp = json.loads(json.dumps(self.spec()))
        sp['guides'] = {}
        B = GA._body(self.C, lying)
        a = ME.surface_anchor(B, np.array([-300.0, 0.0, 700.0]))[2]
        b = ME.surface_anchor(B, np.array([300.0, 0.0, 700.0]))[2]
        keys, _ = GA.add_from_points(self.C, sp, 'Back', a, b)
        store.put(self.C, sp)
        self.assertEqual(keys, ['Back'])                               # on the center: one guide
        g = self.spec()['guides']['Back']
        self.assertAlmostEqual(g['r'], 165.0, delta=1.0)
        self.assertEqual(PL.guide_state(self.C, self.spec()), 'ok')
        level, _msg = PL.detect(self.C, lying)
        self.assertEqual(level, 'WARNING')                             # "no standing person found"
        self.assertEqual(json.dumps(self.spec()['guides']['Back'], sort_keys=True), json.dumps(g, sort_keys=True))
        self.assertEqual(self.spec()['body']['center'], [0.0, 0.0])

    def test_edit_pivot_tool_tab(self):
        """Edit Guides: a pair's cylinder is held at its root (the arm at the shoulder), the others at the middle, the
        guide's own o kept; the Tool tab's length keeps the root; a cursor guide renamed, made a pair, removed."""
        from ac9_cloth_sim import guide_edit as GE
        self.C.scene.cursor.location = (0.4, 0.0, 1.0)
        bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag")
        gs0 = json.loads(json.dumps(self.spec()['guides']))
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        try:
            obs = GE.objects()
            for k in ('arm_L', 'leg_R', 'torso', 'Bag'):
                g = gs0[k]
                hp = g['h1'] if k in ('arm_L', 'leg_R') else g['h0'] if k == 'Bag' else 0.5 * (g['h0'] + g['h1'])
                at = np.asarray(g['o']) + np.asarray(g['R'])[2] * hp
                np.testing.assert_allclose(np.array(obs[k].matrix_world.translation) * 1000.0, at, atol=0.1)
            for k, g in GE.live().items():                    # read back unchanged
                np.testing.assert_allclose(g["o"], gs0[k]["o"], atol=0.1)
                self.assertAlmostEqual(g['h0'], gs0[k]['h0'], delta=0.01)
            # the arm 100 mm shorter from the Tool tab: the shoulder end stays
            GE.select(self.C, 'arm_L')
            self.assertEqual(GE.picked(), ['arm_L'])
            sc = self.C.scene
            L0 = sc.ac9_guide_length
            sc.ac9_guide_length = L0 - 0.1
            sc.ac9_guide_radius = 0.05
            self.C.view_layer.update()
            g = GE.live()['arm_L']
            g0 = gs0['arm_L']
            root = lambda g: np.asarray(g['o']) + np.asarray(g['R'])[2] * g['h1']
            np.testing.assert_allclose(root(g), root(g0), atol=0.15)
            self.assertAlmostEqual(g['h1'] - g['h0'], g0['h1'] - g0['h0'] - 100.0, delta=0.05)
            self.assertAlmostEqual(g['r'], 50.0, delta=0.01)
            # the cursor guide: renamed, made a pair (it is on the left: Pouch_L, its mirror Pouch_R), removed
            GE.select(self.C, 'Bag')
            sc.ac9_guide_name = "Pouch"
            self.assertEqual(GE.picked(), ['Pouch'])
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_make_pair(), {'FINISHED'})
            gs = self.spec()['guides']
            self.assertEqual((gs['Pouch_L']['mirror'], gs['Pouch_R']['mirror']), ('Pouch_R', 'Pouch_L'))
            cx = PL.PLV.center_x(self.spec())
            self.assertAlmostEqual(gs['Pouch_R']['o'][0] - cx, -(gs['Pouch_L']['o'][0] - cx), delta=0.01)
            self.assertEqual(GE.picked(), ['Pouch_L'])
            self.assertEqual(sc.ac9_guide_name, "Pouch")
            sc.ac9_guide_name = "Bag"                       # a pair renamed together
            self.assertTrue({'Bag_L', 'Bag_R'} <= set(self.spec()['guides']))
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_remove_picked(), {'FINISHED'})
            self.assertFalse({'Bag_L', 'Bag_R'} & set(self.spec()['guides']))
            self.assertFalse({'Bag_L', 'Bag_R'} & set(GE.objects()))
            # the arm's shortening was written before the pair was made
            self.assertAlmostEqual(self.spec()['guides']['arm_L']['r'], 50.0, delta=0.01)
        finally:
            GE.finish(self.C)

    def test_add_duplicate_remove_while_editing(self):
        """In Edit Guides (user 2026-12-11: the add buttons are shown only there): a guide added joins the edit as a
        cylinder, picked, the moves made before it kept; Duplicate copies a pair as a new pair in front; Remove Guide
        with All removes every guide, and Edit Guides opens with none."""
        from ac9_cloth_sim import guide_edit as GE
        C = self.C
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        try:
            GE.objects()['torso'].location.z += 0.05
            C.view_layer.update()
            z0 = store.get(C)[0]['guides']['torso']['o'][2]
            C.scene.cursor.location = (0.5, 0.0, 0.6)
            self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Bag"), {'FINISHED'})
            self.assertIn('Bag', GE.objects())
            self.assertEqual(GE.picked(), ['Bag'])
            gs = store.get(C)[0]['guides']
            self.assertAlmostEqual(gs['torso']['o'][2], z0 + 50.0, delta=0.5)      # the move before it kept
            GE.select(C, 'arm_L')
            self.assertEqual(bpy.ops.ac9_cloth_sim.guide_duplicate(), {'FINISHED'})
            gs = store.get(C)[0]['guides']
            self.assertEqual(GE.picked(), ['arm.001_L'])
            self.assertEqual(GK.partner(gs, 'arm.001_L'), 'arm.001_R')
            self.assertFalse(GK.is_auto('arm.001_L'))
            self.assertTrue(GK.attached('arm.001_L', gs['arm.001_L']))                  # on the body as the arm
            self.assertLess(gs['arm.001_R']['o'][1], gs['arm_R']['o'][1] - 50.0)        # in front
            self.assertEqual(bpy.ops.ac9_cloth_sim.remove_guide('EXEC_DEFAULT', every=True), {'FINISHED'})
            self.assertEqual(store.get(C)[0].get('guides') or {}, {})
            self.assertTrue(GE.editing())                                               # Done still to press
        finally:
            GE.finish(C)
        self.assertTrue(bpy.ops.ac9_cloth_sim.edit_guides.poll())                       # none: still opens


    def test_edit_deleted_and_changed_meanwhile(self):
        """Edit Guides (user 2026-12-11): a cylinder deleted in the 3D view (X) takes its guide and its partner with
        it at Done, as Remove Guide does -- it used to come back; one pieces are placed round stays, with why; a
        pattern written by another operation meanwhile (a piece placed) does not keep Done from leaving the edit."""
        from ac9_cloth_sim import guide_edit as GE
        from ac9_cloth_sim.core import draft as DR
        C = self.C
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        bpy.data.objects.remove(GE.objects()['arm_L'])
        sp = json.loads(json.dumps(store.get(C)[0]))
        DR.add_polygon(sp, [[0, 0], [200, 0], [200, 150], [0, 150]], name='P1')
        sp['placement'] = {'P1': {'guide': 'leg_L', 'theta': 0.0, 'h': 0.5 * (sp['guides']['leg_L']['h0']
                                  + sp['guides']['leg_L']['h1']), 'anchor': [100, 75]}}
        store.put(C, sp)                                    # another operation writes the pattern meanwhile
        from ac9_cloth_sim import pattern_view as PV
        PV.rebuild(C, *store.get(C))
        PL.remake_missing(C, store.get(C)[0], ['P1'])
        bpy.data.objects.remove(GE.objects()['leg_R'])      # its partner has a piece round it
        GE.objects()['torso'].location.z += 0.05
        C.view_layer.update()
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})      # Done
        self.assertFalse(GE.editing())
        sp = store.get(C)[0]
        gs = sp['guides']
        self.assertNotIn('arm_L', gs)
        self.assertNotIn('arm_R', gs)                       # the pair together
        self.assertIn('leg_L', gs)
        self.assertIn('leg_R', gs)                          # kept: a piece is placed round its partner
        self.assertTrue(GE._state['kept'])
        self.assertIn('P1', sp['placement'])                # the placement made meanwhile is kept
        self.assertTrue(sp['body'].get('no_auto'))
        # the six deleted one by one, then Done: none come back
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        sp = json.loads(json.dumps(store.get(C)[0]))
        sp['placement'] = {}
        store.put(C, sp)
        PV.rebuild(C, *store.get(C))
        for ob in list(GE.objects().values()):
            bpy.data.objects.remove(ob)
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        self.assertEqual(store.get(C)[0].get('guides') or {}, {})


    def test_edit_locks_the_other_objects(self):
        """Edit Guides (user 2026-12-11): the body and the scene's other objects cannot be picked while editing (the
        gizmo moved the body); Done gives them back, and one already unselectable before stays so."""
        from ac9_cloth_sim import guide_edit as GE
        C = self.C
        self.arm.hide_select = True                         # unselectable before the edit
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        self.assertTrue(self.body.hide_select)
        self.assertTrue(all(not ob.hide_select for ob in GE.objects().values()))
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Pot"), {'FINISHED'})
        self.assertFalse(GE.objects()['Pot'].hide_select)  # a guide added in the edit can be picked
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})      # Done
        self.assertFalse(self.body.hide_select)
        self.assertTrue(self.arm.hide_select)
        self.assertTrue(all(not ob.hide_select for ob in C.scene.objects if ob != self.arm))

    def test_edit_keys_and_lock_marks(self):
        """While editing (Fable 2026-12-11 A-1, A-4): X on a picked cylinder removes its guide (Whole Pieces' delete
        no longer takes it), Shift+D duplicates the guide; the locked objects carry their own mark, so renaming one
        or deleting the guide collection still gives them back."""
        import types
        from unittest.mock import patch
        from ac9_cloth_sim import guide_edit as GE, work_mode as WM, draft_tool as DT
        C = self.C
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Pot"), {'FINISHED'})
        self.assertEqual(WM.current(C), WM.GUIDE_EDIT)
        ev = types.SimpleNamespace(mouse_region_x=0, mouse_region_y=0, shift=False)
        with patch.object(WM, '_in_3d', return_value=True):
            GE.select(C, 'Pot')
            self.assertEqual(WM.take(types.SimpleNamespace(), C, ev, DT.AC9_OT_SimDuplicatePieces), {'FINISHED'})
            copies = [n for n in GE.objects() if n.startswith('Pot') and n != 'Pot']
            self.assertEqual(len(copies), 1)
            GE.select(C, copies[0])
            self.assertEqual(WM.take(types.SimpleNamespace(), C, ev, DT.AC9_OT_SimDeleteSelected), {'FINISHED'})
            self.assertNotIn(copies[0], self.spec()['guides'])
        self.assertTrue(self.body.hide_select)
        self.body.name = "Renamed"
        bpy.data.collections.remove(bpy.data.collections[GE.GUIDE_COLL])
        GE.unlock_stray()
        self.assertFalse(self.body.hide_select)
        self.assertNotIn(GE.LOCK, self.body)

    def test_other_operation_ends_the_edit(self):
        """Another AC9 operation that changes the file ends Edit Guides first (user 2026-12-11 b-1); the guide ones
        and selecting do not. Done makes again only the pieces round a changed guide (Fable A-9)."""
        import types
        from ac9_cloth_sim import guide_edit as GE, work_mode as WM
        C = self.C
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        keep = types.SimpleNamespace(bl_idname='ac9_cloth_sim.guide_duplicate', bl_options={'UNDO'})
        sel = types.SimpleNamespace(bl_idname='ac9_cloth_sim.select_piece', bl_options={'UNDO'})
        other = types.SimpleNamespace(bl_idname='ac9_cloth_sim.flip_over', bl_options={'REGISTER', 'UNDO'})
        op = types.SimpleNamespace(report=lambda *a: None)
        for cls in (keep, sel):
            WM.done_first(op, C, cls)
            self.assertTrue(GE.editing(), cls.bl_idname)
        WM.done_first(op, C, other)
        self.assertFalse(GE.editing())
        sp = json.loads(json.dumps(self.spec()))
        GE._state['g_start'] = json.dumps(sp['guides'])
        sp['guides']['torso'] = dict(sp['guides']['torso'], r=sp['guides']['torso']['r'] + 5.0)
        sp['placement'] = {'A': {'guide': 'torso', 'theta': 0.0, 'h': 0.0}, 'B': {'guide': 'neck', 'theta': 0.0, 'h': 0.0}}
        self.assertEqual(GE.only_changed(sp, ['A', 'B']), ['A'])
        self.assertEqual(GE.only_changed(sp, ['A', 'B']), ['A', 'B'])      # start unknown: all

    def test_zero_scale_keeps_the_guide(self):
        """S 0 on a cylinder (Fable 2026-12-11 A-3): the guide as it was, no NaN written."""
        from ac9_cloth_sim import guide_edit as GE
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_guide_cursor('EXEC_DEFAULT', name="Pot"), {'FINISHED'})
        g0 = dict(self.spec()['guides']['Pot'])
        ob = GE.objects()['Pot']
        ob.scale = (0.0, 0.0, 0.0)
        self.C.view_layer.update()
        self.assertEqual(bpy.ops.ac9_cloth_sim.edit_guides(), {'FINISHED'})      # Done
        g = self.spec()['guides']['Pot']
        self.assertEqual((g['r'], g['o']), (g0['r'], g0['o']))


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(GuideAdd))
    out = {'ok': res.wasSuccessful(), 'run': res.testsRun,
           'failures': [str(t) + ': ' + m[-600:] for t, m in res.failures + res.errors]}
    if len(args) > 1:
        with open(args[1], 'w', encoding='utf-8') as f:
            json.dump(out, f, indent=1)
    sys.exit(0 if res.wasSuccessful() else 1)


main()
