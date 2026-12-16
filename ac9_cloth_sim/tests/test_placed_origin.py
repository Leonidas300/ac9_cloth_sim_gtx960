# SPDX-License-Identifier: GPL-3.0-or-later
"""A placed object is made with its origin on the piece (placed_view.build calls center_control_origins), not only
after Move by Hand: a placed piece clicked and turned with R turns about its own middle. The world shape stays where
it was made (not "moved"), and a pose read from the object puts it back where it is.

Run: blender -b --factory-startup --python tests/test_placed_origin.py -- <parent of ac9_cloth_sim> [out.json]
"""
import json
import math
import sys
import unittest
from pathlib import Path

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.path.insert(0, ARGS[0] if ARGS else str(Path(__file__).resolve().parents[2]))

import bpy                                                   # noqa: E402
import numpy as np                                           # noqa: E402
from mathutils import Matrix                                 # noqa: E402
import ac9_cloth_sim                                         # noqa: E402
from ac9_cloth_sim import dress as DR, placed_view as PLV, store as ST  # noqa: E402
from ac9_cloth_sim.core import spec as S, draft as D        # noqa: E402


def setUpModule():
    ac9_cloth_sim.register()


def tearDownModule():
    try:
        ac9_cloth_sim.unregister()
    except Exception:                                       # noqa: BLE001 -- teardown only
        pass


def world(ob):
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get('co', co)
    return (np.c_[co.reshape(-1, 3), np.ones(len(me.vertices))] @ np.array(ob.matrix_world).T)[:, :3]


class PlacedOrigin(unittest.TestCase):
    def setUp(self):
        ctx = bpy.context
        self.previous_body = ctx.scene.ac9_cloth_sim.body
        bpy.ops.mesh.primitive_cube_add(size=.1)
        self.body = ctx.object
        ctx.scene.ac9_cloth_sim.body = self.body
        # a piece 300 mm wide bent round a 100 mm cylinder: the middle of its box lies off the piece
        self.sp = S.new_spec('PlacedOrigin')
        D.add_polygon(self.sp, [[0, 0], [300, 0], [300, 200], [0, 200]], name='A')
        self.sp['placement'] = {'A': dict(guide='torso', theta=90., h=0., anchor=[150, 100])}
        self.sp['guides'] = {'torso': dict(o=[0, 0, 0], R=np.eye(3).tolist(), r=100, h0=-200, h1=200, points=[])}
        self.text = ST.new_text(ctx, self.sp['name'])
        ST.write(ctx, self.sp, keep=True)
        res = DR.prepare(ctx, 20., shapes_only=True, placed_only=True)
        PLV.build(ctx, ST.get(ctx)[0], res['pat'], res['tris'], res['X'], res['pairs'])
        self.ob = PLV.objects(ST.get(ctx)[0])['A']

    def tearDown(self):
        sp = ST.get(bpy.context)[0]
        PLV.remove(list(PLV.objects(sp)), sp)
        bpy.context.scene.ac9_cloth_sim.body = self.previous_body
        me = self.body.data
        bpy.data.objects.remove(self.body, do_unlink=True)
        if me.users == 0:
            bpy.data.meshes.remove(me)
        bpy.data.texts.remove(self.text)
        ST._discard_cache()

    def test_origin_on_the_piece(self):
        W = world(self.ob)
        mid = W.mean(0)
        box_mid = 0.5 * (W.min(0) + W.max(0))
        self.assertGreater(np.linalg.norm(box_mid - mid) * 1000.0, 5.0)        # the case it is about
        self.assertLess(np.linalg.norm(np.array(self.ob.matrix_world.translation) - mid) * 1000.0, 0.01)

    def test_made_shape_not_moved(self):
        self.assertFalse(PLV.is_moved(self.ob))
        self.assertIsNone(PLV.pose_of(self.ob))

    def test_pose_round_trip(self):
        M0 = self.ob.matrix_world.copy()
        self.ob.matrix_world = (Matrix.Translation(M0.translation) @ Matrix.Rotation(math.radians(30), 4, 'Z')
                                @ Matrix.Translation(-M0.translation) @ M0)
        bpy.context.view_layer.update()
        before = world(self.ob)
        mid0 = before.mean(0)
        pose = PLV.pose_of(self.ob)
        self.assertIsNotNone(pose)
        self.assertTrue(PLV.is_moved(self.ob))
        self.ob.matrix_world = PLV.matrix_for_pose(self.ob, pose)
        bpy.context.view_layer.update()
        self.assertLess(np.abs(world(self.ob) - before).max() * 1000.0, 0.01)
        # turned about its origin: its middle stayed where it was
        self.assertLess(np.linalg.norm(mid0 - np.array(M0.translation)) * 1000.0, 0.01)


    def test_written_shape_recenters_origin(self):
        """Part to Seam, Lay on Edge and Settle write a new shape into the vertices (place_seam.write_shape): the
        origin follows it, so the gizmo is on the piece (a pocket sewn on showed it off the piece, user 2026-12-08)."""
        from ac9_cloth_sim import place_seam as PS
        ctx = bpy.context
        sp, _ = ST.get(ctx)
        res = DR.prepare(ctx, 20., shapes_only=True, placed_only=True)
        i = [str(n) for n in res['pat']['names']].index('A')
        Y = np.asarray(res['X'][i], float) + np.array([60., -40., 25.])       # the shape written somewhere else
        self.assertIsNone(PS.write_shape(self.ob, res['pat'][f"V{i}"], res['tris'][i], Y, spec=sp))
        self.ob = PLV.objects(ST.get(ctx)[0])['A']
        W = world(self.ob)
        np.testing.assert_allclose(W * 1000.0, Y, atol=0.01)                   # the shape is where it was written
        self.assertLess(np.linalg.norm(np.array(self.ob.matrix_world.translation) - W.mean(0)) * 1000.0, 0.01)
        # the made-at positions follow the shape: written, not moved by hand since
        self.assertFalse(PLV.moved_since_made(self.ob))

    def test_conflicting_saved_shapes_refuse_before_writing(self):
        """The origin step refuses a piece whose saved shapes disagree: write_shape asks first, so the refusal leaves
        the vertices as they were (Settle has no undo of its own) and comes back as a message."""
        from unittest.mock import patch
        from ac9_cloth_sim import place_seam as PS
        ctx = bpy.context
        sp, _ = ST.get(ctx)
        res = DR.prepare(ctx, 20., shapes_only=True, placed_only=True)
        i = [str(n) for n in res['pat']['names']].index('A')
        before = world(self.ob)
        with patch.object(PLV, 'before_seam', side_effect=ValueError('A: retained shapes conflict')):
            why = PS.write_shape(self.ob, res['pat'][f"V{i}"], res['tris'][i], np.asarray(res['X'][i]) + 60., spec=sp)
        self.assertIn('conflict', why)
        np.testing.assert_array_equal(world(PLV.objects(ST.get(ctx)[0])['A']), before)


class PairFollowerKept(unittest.TestCase):
    """A pair shown as two objects (meshed differently): the leader's origin moved onto its piece must not carry the
    follower (which copies the leader's matrix, mirrored) off its shape. It did, by the shift mirrored, and the
    follower then counted as moved by hand, so placing again never made it again."""
    def setUp(self):
        ctx = bpy.context
        self.previous_body = ctx.scene.ac9_cloth_sim.body
        bpy.ops.mesh.primitive_cube_add(size=.1)
        self.body = ctx.object
        ctx.scene.ac9_cloth_sim.body = self.body
        self.sp = S.new_spec('PairFollower')
        D.add_polygon(self.sp, [[0, 0], [300, 0], [300, 200], [0, 200]], name='A')
        # the mirror image with one more outline point: meshed differently, so two objects, one following
        D.add_polygon(self.sp, [[500, 0], [800, 0], [800, 200], [650, 200], [500, 200]], name='B')
        self.sp['pairs'] = [['A', 'B']]
        self.sp['placement'] = {'A': dict(guide='torso', theta=40., h=0., anchor=[150, 100]),
                                'B': dict(guide='torso', theta=140., h=0., anchor=[650, 100])}
        self.sp['guides'] = {'torso': dict(o=[0, 0, 0], R=np.eye(3).tolist(), r=100, h0=-200, h1=200, points=[])}
        self.sp['placement'], _ = S.mirror_twins(self.sp, sources={'A'})
        self.text = ST.new_text(ctx, self.sp['name'])
        ST.write(ctx, self.sp, keep=True)
        res = DR.prepare(ctx, 20., shapes_only=True, placed_only=True)
        PLV.build(ctx, ST.get(ctx)[0], res['pat'], res['tris'], res['X'], res['pairs'])
        self.obs = PLV.objects(ST.get(ctx)[0])

    tearDown = PlacedOrigin.tearDown

    def test_follower_on_its_shape(self):
        a, b = self.obs['A'], self.obs['B']
        self.assertIsNot(a, b)
        fol = a if a.get(PLV.LEAD_PROP) else b
        lead = b if fol is a else a
        self.assertTrue(fol.get(PLV.LEAD_PROP))                              # the case it is about
        self.assertGreater(np.abs(np.asarray(lead.get(PLV.ORIGIN_SHIFT_PROP, (0, 0, 0)))).max() * 1000.0, 5.0)
        for ob in (lead, fol):
            self.assertFalse(PLV.moved_since_made(ob), ob.name)

    def test_written_shape_on_the_follower_stays_written(self):
        """write_shape on a pair's following side leaves its origin to the leader: moving its matrix is undone by the
        constraint that copies the leader's, so only the mesh's shift back would show and the shape would land off
        where it was written."""
        from ac9_cloth_sim import place_seam as PS
        ctx = bpy.context
        sp, _ = ST.get(ctx)
        fol = self.obs['A'] if self.obs['A'].get(PLV.LEAD_PROP) else self.obs['B']
        n = fol[PLV.PROP]
        res = DR.prepare(ctx, 20., shapes_only=True, placed_only=True)
        i = [str(x) for x in res['pat']['names']].index(n)
        ctx.view_layer.update()
        Y = np.asarray(res['X'][i], float) + np.array([60., -40., 25.])      # written away from the made-at middle
        self.assertIsNone(PS.write_shape(fol, res['pat'][f"V{i}"], res['tris'][i], Y, spec=sp))
        ctx.view_layer.update()
        fol = PLV.objects(ST.get(ctx)[0])[n]
        np.testing.assert_allclose(world(fol) * 1000.0, Y, atol=0.01)

    def test_follower_remeshed_alone_stays_made_by_the_rule(self):
        """Refresh (shape_sync.refresh, run by Simulate's screen_ready) remeshing a pair's following side alone, its
        pattern changed (an internal shape added, as before Clone as Pattern) and its leader not: the follower stays
        where the rule made it, not moved. The origin step moved its vertices by their new middle while its matrix,
        held by the leader's, could not follow: 0.39 mm off on a test shirt, and then counted as moved by hand."""
        from ac9_cloth_sim import shape_sync as SS
        ctx = bpy.context
        fol = self.obs['A'] if self.obs['A'].get(PLV.LEAD_PROP) else self.obs['B']
        n = fol[PLV.PROP]
        lead = PLV.objects(ST.get(ctx)[0])[fol[PLV.LEAD_PROP]]
        nv, lead_nv = len(fol.data.vertices), len(lead.data.vertices)
        shift = np.asarray(fol.get(PLV.ORIGIN_SHIFT_PROP, (0, 0, 0)), float).copy()
        sp = S.loads(S.dumps(ST.get(ctx)[0]))
        c = S.Outline(D.piece(sp, n)).B.mean(0)
        # off the middle, so the new mesh's middle moves (the origin step has something to shift)
        q = [[c[0] + 20, c[1] + 10], [c[0] + 110, c[1] + 10], [c[0] + 110, c[1] + 80], [c[0] + 20, c[1] + 80]]
        D.piece(sp, n).setdefault('internals', []).append({'id': 'Pocket', 'closed': True, 'pts': q})
        from ac9_cloth_sim import pattern_view as PAT
        had = set(bpy.data.objects)
        PAT.rebuild(ctx, *ST.get(ctx))                                        # the pattern objects a write checks
        made = [o for o in bpy.data.objects if o not in had]
        self.addCleanup(lambda: [bpy.data.objects.remove(o, do_unlink=True) for o in made])
        ST.write(ctx, sp, keep=True)
        size = ctx.scene.ac9_cloth_sim.mesh_size
        ctx.scene.ac9_cloth_sim.mesh_size = 20.                               # as setUp made them
        self.addCleanup(setattr, ctx.scene.ac9_cloth_sim, 'mesh_size', size)
        SS.refresh(ctx, ST.get(ctx)[0], [n])
        ctx.view_layer.update()
        obs = PLV.objects(ST.get(ctx)[0])
        fol, lead = obs[n], obs[lead[PLV.PROP]]
        self.assertNotEqual(len(fol.data.vertices), nv)                       # the follower was made again
        self.assertEqual(len(lead.data.vertices), lead_nv)                    # alone
        self.assertFalse(PLV.moved_since_made(fol))
        self.assertFalse(PLV.is_moved(fol))
        np.testing.assert_allclose(np.asarray(fol.get(PLV.ORIGIN_SHIFT_PROP, (0, 0, 0)), float), shift, atol=1e-9)


if __name__ == '__main__':
    r = unittest.main(argv=[sys.argv[0]], exit=False).result
    if len(ARGS) > 1:
        Path(ARGS[1]).write_text(json.dumps({'run': r.testsRun, 'failures': [str(f[0]) for f in r.failures],
                                             'errors': [str(e[0]) + e[1][-600:] for e in r.errors]}),
                                 encoding='utf-8')
