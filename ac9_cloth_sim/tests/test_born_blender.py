# SPDX-License-Identifier: GPL-3.0-or-later
"""A piece born from a pattern operation shows where it was born (born.py): Clone as Pattern and Duplicate of a piece
laid flat, through the operators' copy placement. After that it is a piece of its own: it does not follow its original
placed again (user 2026-12-10), and moving or turning either piece in the layout does not move it in 3D. Synthetic rectangles laid flat (no body, no solver)."""
import bpy, sys, json, unittest
from types import SimpleNamespace
from unittest.mock import patch
import numpy as np
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import ac9_cloth_sim as A
from ac9_cloth_sim import store as ST, placed_view as PV, placement as PL, pattern_view as FV, selection as SEL
from ac9_cloth_sim import draft_tool as DT, copy_place as CP, born as B, say, outside as OUT
from ac9_cloth_sim.core import spec as S, draft as DR, born as BN
A.register()
ctx = bpy.context
Z = 100.0


class Born(unittest.TestCase):
    def setUp(self):
        if CP._active is not None:
            CP._active.cancel(ctx)
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        sp = S.new_spec('BornTest')
        DR.add_polygon(sp, [[0, 0], [200, 0], [200, 300], [0, 300]], name='Front')
        DR.piece(sp, 'Front')['internals'] = [{'id': 'Pocket', 'closed': True,
                                               'pts': [[50, 100], [130, 100], [130, 200], [50, 200], [50, 100]]}]
        sp['placement']['Front'] = {'guide': S.FLAT, 'flat': {'o': [0, 0, Z], 'R': np.eye(3).tolist()}, 'anchor': [0, 0]}
        self.assertEqual(DR.problems(sp, ['Front']), [])
        ST.new_text(ctx, sp['name'])
        DT.commit(ctx, sp, ['Front'])
        PL.show_placed(ctx, placed_only=True)
        self.assertIn('Front', PV.objects(ST.get(ctx)[0]))

    def _copy(self, op_call, point):
        self.assertEqual(op_call(), {'RUNNING_MODAL'})
        op = CP._active
        names = list(op._copy_names)
        self.assertIn(id(op), say._shown)                 # the next step at the upper left (say.py)
        area = next(a for a in ctx.screen.areas if a.type == 'VIEW_3D')
        region = next(r for r in area.regions if r.type == 'WINDOW')
        ev = lambda t, v: SimpleNamespace(type=t, value=v, mouse_x=5, mouse_y=5, mouse_region_x=5, mouse_region_y=5,
                                          shift=False, ctrl=False, alt=False)
        with patch.object(CP, 'viewport', return_value=(area, region)), \
                patch.object(DT, 'mouse_mm', return_value=np.asarray(point, float)):
            op.modal(ctx, ev('MOUSEMOVE', 'NOTHING'))
            self.assertEqual(op.modal(ctx, ev('LEFTMOUSE', 'PRESS')), {'FINISHED'})
        self.assertNotIn(id(op), say._shown)              # gone with the operation
        return names

    def _shape(self, name):
        ob = PV.objects(ST.get(ctx)[0])[name]
        F, T, W = PV.hand_shape(ob)
        return ob, np.asarray(F), np.asarray(W)

    def _move_front(self, dz_mm):
        ob = PV.objects(ST.get(ctx)[0])['Front']
        ob.location.z += dz_mm * 0.001
        bpy.context.view_layer.update()

    def _layout(self, name, deg=0.0, shift=(0.0, 0.0)):
        """A layout move (G / R) as the editor makes it, then 3D Update (the placed objects carried, born.follow)."""
        spec, _, owner = ST.begin_edit(ctx)
        sp = S.loads(S.dumps(spec))
        rigid = DR.move_piece(sp, name, deg=deg, shift=shift)
        DT.commit(ctx, sp, list(rigid), old_spec=spec, rigid=rigid, owner=owner)
        note = DT.refresh_placed(ctx, ST.get(ctx)[0], [name])
        self.assertFalse(note, note)

    def test_clone_shows_on_the_shape_moved_out(self):
        SEL.apply(ctx, ['Front'], 'SET', active='Front', interaction=True)
        (child,) = self._copy(lambda: bpy.ops.ac9_cloth_sim.clone_shape('EXEC_DEFAULT', piece='Front', line='Pocket'),
                              [600, 150])
        spec = ST.get(ctx)[0]
        rec = spec['placement'][child][BN.KEY]
        self.assertEqual(rec['from'], 'Front')
        self.assertAlmostEqual(rec['lift'], BN.MIN_LIFT_MM)
        ob, F, W = self._shape(child)
        self.assertTrue(ob.get(PV.BORN_PROP))
        self.assertTrue(PV.is_moved(ob))
        # where the pocket was drawn on the front, moved Move Outside's 8 mm off its face (no body: its front)
        np.testing.assert_allclose(W[:, :2], BN.apply(rec['map'], F), atol=1e-3)
        np.testing.assert_allclose(np.abs(W[:, 2] - Z), OUT.GAP_MM, atol=1e-3)
        self.assertTrue((W[:, :2].min(0) >= [50 - 1e-3, 100 - 1e-3]).all() and (W[:, :2].max(0) <= [130 + 1e-3, 200 + 1e-3]).all())
        # the gizmo on the piece: the origin at the middle of its vertices
        np.testing.assert_allclose(np.asarray(ob.matrix_world.translation) * 1000.0, W.mean(0), atol=0.5)
        # the front placed again 25 mm higher: the pocket stays where it is (a piece of its own)
        self._move_front(25.0)
        self.assertEqual(B.follow(ctx), [])
        ob, F2, W2 = self._shape(child)
        np.testing.assert_allclose(W2, W, atol=1e-6)
        # moved aside and turned in the layout: it stays where it is on the front (it does not slide or turn there)
        self._layout(child, shift=(300.0, 40.0))
        _, _, W3a = self._shape(child)
        np.testing.assert_allclose(np.sort(W3a, 0), np.sort(W2, 0), atol=1e-2)
        self._layout(child, deg=90.0)
        _, F3, W3 = self._shape(child)
        # turned, the pattern is meshed again (another vertex count): the same box on the front, the same height
        np.testing.assert_allclose([W3.min(0), W3.max(0)], [W2.min(0), W2.max(0)], atol=1e-2)
        # the front moved in the layout: the same
        self._layout('Front', shift=(-500.0, 0.0))
        _, _, W4 = self._shape(child)
        np.testing.assert_allclose([W4.min(0), W4.max(0)], [W2.min(0), W2.max(0)], atol=1e-2)

    def test_sewn_clone_stays_where_it_was_born(self):
        SEL.apply(ctx, ['Front'], 'SET', active='Front', interaction=True)
        (child,) = self._copy(lambda: bpy.ops.ac9_cloth_sim.clone_shape('EXEC_DEFAULT', piece='Front', line='Pocket',
                                                                       sew=True), [600, 150])
        ob, F, W = self._shape(child)
        self.assertTrue(B.shown(ctx, child))           # not carried onto its seams
        np.testing.assert_allclose(np.abs(W[:, 2] - Z), OUT.GAP_MM, atol=1e-3)

    def test_duplicate_shows_on_the_original_and_stays_when_it_moves(self):
        SEL.apply(ctx, ['Front'], 'SET', active='Front', interaction=True)
        (child,) = self._copy(lambda: bpy.ops.ac9_cloth_sim.duplicate_pieces('EXEC_DEFAULT'), [700, 150])
        ob, F, W = self._shape(child)
        _, Fp, Wp = self._shape('Front')
        np.testing.assert_allclose(np.sort(W[:, :2], 0), np.sort(Wp[:, :2], 0), atol=1e-3)
        np.testing.assert_allclose(np.abs(W[:, 2] - Z), OUT.GAP_MM, atol=1e-3)
        self._move_front(25.0)                    # the original placed again or moved by hand
        self.assertEqual(B.follow(ctx), [])
        _, _, W2 = self._shape(child)
        np.testing.assert_allclose(W2, W, atol=1e-6)    # the copy stays where it was shown

    def test_unplaced_original_gives_an_unplaced_copy(self):
        sp = ST.get(ctx)[0]
        sp = S.loads(S.dumps(sp))
        sp['placement'].pop('Front')
        ST.put(ctx, sp)
        SEL.apply(ctx, ['Front'], 'SET', active='Front', interaction=True)
        (child,) = self._copy(lambda: bpy.ops.ac9_cloth_sim.duplicate_pieces('EXEC_DEFAULT'), [700, 150])
        self.assertNotIn(child, ST.get(ctx)[0].get('placement', {}))

    def test_with_a_body_the_copy_is_moved_outside_as_move_outside_does(self):
        """With a body, the copy is its original's shape moved 8 mm outward as Move Outside moves a piece (one
        direction, user 2026-12-10), and Move Outside pressed twice moves it 8 mm more each time, as it is."""
        me = bpy.data.meshes.new('Floor')
        me.from_pydata([(-2, -2, 0), (2, -2, 0), (2, 2, 0), (-2, 2, 0)], [], [(0, 1, 2, 3)])
        floor = bpy.data.objects.new('Floor', me)
        ctx.scene.collection.objects.link(floor)
        ctx.scene.ac9_cloth_sim.body = floor
        try:
            SEL.apply(ctx, ['Front'], 'SET', active='Front', interaction=True)
            (child,) = self._copy(lambda: bpy.ops.ac9_cloth_sim.duplicate_pieces('EXEC_DEFAULT'), [700, 150])
            ob, F, W = self._shape(child)
            _, _, Wp = self._shape('Front')
            np.testing.assert_allclose(np.sort(W[:, :2], 0), np.sort(Wp[:, :2], 0), atol=1e-3)   # moved along Z only
            dz = W[:, 2] - Z
            self.assertLess(float(np.ptp(dz)), 1e-3)                                           # rigid
            self.assertAlmostEqual(float(abs(dz[0])), OUT.GAP_MM, places=3)
            self.assertTrue(PV.is_moved(ob) and B.shown(ctx, child))
            for k in (1, 2):
                SEL.apply(ctx, [child], 'SET', active=child, interaction=True)
                self.assertEqual(bpy.ops.ac9_cloth_sim.move_outside('EXEC_DEFAULT'), {'FINISHED'})
                _, _, Wk = self._shape(child)
                np.testing.assert_allclose(Wk - W, np.broadcast_to(Wk[0] - W[0], W.shape), atol=1e-3)   # as it is
                self.assertAlmostEqual(float(abs(Wk[0, 2] - W[0, 2])), k * OUT.GAP_MM, places=3)
        finally:
            ctx.scene.ac9_cloth_sim.body = None

    def test_drawn_new_stays_unplaced(self):
        sp = S.loads(S.dumps(ST.get(ctx)[0]))
        nm = DR.add_polygon(sp, [[900, 0], [1000, 0], [1000, 100], [900, 100]], name='New')
        DT.commit(ctx, sp, [nm])
        self.assertNotIn(nm, ST.get(ctx)[0].get('placement', {}))


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
