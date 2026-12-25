# SPDX-License-Identifier: GPL-3.0-or-later
"""A placed piece dragged with 3D Placement: its object goes with the mouse, no shape is made until the release, and
it lands where it was held (held_move). Headless: pass the package parent after --."""
import sys
import unittest
from types import SimpleNamespace as NS
from unittest.mock import patch

import bpy
import numpy as np
from mathutils import Matrix

if '--' in sys.argv:
    sys.path.insert(0, sys.argv[sys.argv.index('--') + 1])
import ac9_cloth_sim
from ac9_cloth_sim import dress as D, held_move as HM, place_candidate as PC, placed_view as PV, placement as PL
from ac9_cloth_sim import selection as SEL, store, toolbar as TB
from ac9_cloth_sim.core import draft, spec as S


def raw(f):
    while hasattr(f, '__wrapped__'):
        f = f.__wrapped__
    return f


def world(ob):
    """Every vertex shown, the pair's mirrored half too (mm)."""
    bpy.context.view_layer.update()
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get())
    return np.array([ob.matrix_world @ v.co for v in ev.data.vertices]) * 1000.


def far(P, Q):
    """The farthest any point of P is from the points Q (mm)."""
    return float(np.linalg.norm(np.asarray(P)[:, None] - np.asarray(Q)[None], axis=2).min(1).max())


class HeldMove(unittest.TestCase):
    def setUp(self):
        self.ctx = bpy.context
        for ob in set(PV.objects(None).values()):
            bpy.data.objects.remove(ob)
        props = self.ctx.scene.ac9_cloth_sim
        mesh = bpy.data.meshes.new('HeldMoveBody')               # a body far from the pieces
        mesh.from_pydata([(10, 0, 0), (10.1, 0, 0), (10, .1, 0), (10, 0, .1)], [],
                         [(0, 2, 1), (0, 1, 3), (0, 3, 2), (1, 2, 3)])
        body = bpy.data.objects.new('HeldMoveBody', mesh)
        self.ctx.scene.collection.objects.link(body)
        props.follow_edits, props.body, props.mesh_size = False, body, 12.
        c, s = np.cos(np.radians(25.)), np.sin(np.radians(25.))   # guides that lean, off the center, as the arms'
        arms = {n: dict(o=[k * 300, 20, 1100], R=[[c, 0, -k * s], [0, 1, 0], [k * s, 0, c]], r=60, h0=-300, h1=300)
                for n, k in (('arm_L', 1), ('arm_R', -1))}
        sp = S.new_spec(self._testMethodName)
        draft.add_polygon(sp, [[0, 0], [200, 0], [200, 150], [0, 150]], name='A')
        draft.add_polygon(sp, [[500, 0], [700, 0], [700, 150], [500, 150]], name='B')
        draft.add_polygon(sp, [[0, 300], [90, 300], [90, 360], [0, 360]], name='F')
        sp['pairs'] = [['A', 'B']]
        sp['guides'] = {'torso': dict(o=[0, 0, 1000], R=np.eye(3).tolist(), r=140, h0=-300, h1=300), **arms}
        sp['placement'] = {'A': dict(guide='arm_L', theta=40., h=10., anchor=[100, 75]),
                           'F': dict(guide='flat', anchor=[45, 330], flat=dict(o=[0, 500, 2], R=np.eye(3).tolist()))}
        store.new_text(self.ctx, sp['name'])
        sp['placement'] = S.mirror_twins(sp, sources={'A'})[0]
        store.write(self.ctx, sp, keep=True)
        from ac9_cloth_sim import pattern_view
        pattern_view.rebuild(self.ctx, *store.get(self.ctx), switch_document=True)
        said = []
        self.assertEqual(PL.show_placed(self.ctx, report=lambda k, m: said.append(str(m))), {'FINISHED'}, said)

    def spec(self):
        return store.get(self.ctx)[0]

    def ob(self, name):
        return PV.objects(self.spec())[name]

    def drag(self, piece, hits, end='RELEASE', before_end=lambda op: None):
        cls = PL.AC9_OT_SimPlace
        names = {k: v for k, v in cls.__dict__.items() if callable(v) and not k.startswith('__')}
        op = type('Op', (), dict(names, dragged=True, from_press=False, report=lambda s, *a: s.said.append(a),
                                 as_pointer=lambda s: id(s)))()
        op.said, touched = [], self.ob(piece)
        op._hit = lambda ctx, x, y, snap=True: hits[x]
        target = dict(piece=piece, touched=(touched.name, 0), selected=[piece], sel=[piece], on_selected=False)

        def event(t, v, x):
            return NS(type=t, value=v, mouse_region_x=x, mouse_region_y=0, mouse_x=x, mouse_y=0, ctrl=False,
                      shift=False, alt=False, is_tablet=False)

        def start(self, *_a):
            self.pressed = True
            return {'RUNNING_MODAL'}
        SEL.apply(self.ctx, [piece], active=piece)
        area = NS(header_text_set=lambda t: None, tag_redraw=lambda: None)
        ctx = NS(scene=self.ctx.scene, view_layer=self.ctx.view_layer, area=area, region=None, region_data=None,
                 window_manager=self.ctx.window_manager, window=None, mode='OBJECT', preferences=self.ctx.preferences,
                 evaluated_depsgraph_get=self.ctx.evaluated_depsgraph_get, collection=self.ctx.collection,
                 object=None, blend_data=bpy.data, workspace=None, screen=None, selected_objects=[])
        with patch.object(PL, 'press_target', return_value=target), patch.object(TB, 'start_modal', start), \
                patch.object(TB, 'in_pattern_view', return_value=False), patch.object(D, 'standby_wake') as wake, \
                patch.object(PL, 'still_click', return_value=False), \
                patch.object(PC, 'build', wraps=PC.build) as build:
            self.assertEqual(raw(cls.invoke)(op, ctx, event('LEFTMOUSE', 'PRESS', 0)), {'RUNNING_MODAL'}, op.said)
            for x in range(1, len(hits)):
                raw(cls.modal)(op, ctx, event('MOUSEMOVE', 'NOTHING', x))
            made, woken = build.call_count, wake.call_count
            before_end(op)
            if end == 'ESC':
                r = raw(cls.modal)(op, ctx, event('ESC', 'PRESS', len(hits) - 1))
            else:
                r = raw(cls.modal)(op, ctx, event('LEFTMOUSE', 'RELEASE', len(hits) - 1))
        self.assertFalse(HM.held(self.ctx))
        self.assertEqual(woken, 0)
        return r, made, build.call_count, op

    def around(self, *steps):
        return [('arm_L', 40. + t, 10. + h, 0., None) for t, h in steps]

    def test_the_object_goes_with_the_mouse_and_lands_there(self):
        start, held = world(self.ob('A')), []

        def look(op):
            self.assertTrue(HM.held(self.ctx))
            held.append(world(self.ob('A')))
        r, made, total, op = self.drag('A', self.around((0, 0), (12, 5), (33, -40)), before_end=look)
        self.assertEqual(r, {'FINISHED'}, op.said)
        self.assertEqual((made, total), (0, 1))                 # one shape, at the release
        self.assertGreater(np.abs(held[0] - start).max(), 20.)
        np.testing.assert_allclose(world(self.ob('A')), held[0], atol=.02)
        self.assertAlmostEqual(self.spec()['placement']['A']['theta'], 73., places=2)

    def test_a_pair_moves_together_whichever_half_is_dragged(self):
        for n in ('B', 'A'):
            with self.subTest(dragged=n):
                p, held = self.spec()['placement'][n], []
                before = self.pair()
                hits = [(p['guide'], p['theta'] + t, p['h'] + h, 0., None) for t, h in ((0, 0), (21, 15), (14, -30))]
                r, made, _t, op = self.drag(n, hits, before_end=lambda op: held.append(self.pair()))
                self.assertEqual((r, made), ({'FINISHED'}, 0), op.said)
                self.assertGreater(far(held[0], before), 5.)
                self.assertLess(far(self.pair(), held[0]), .05)
                self.assertLess(far(held[0], self.pair()), .05)

    def pair(self):
        return np.vstack([world(ob) for ob in {self.ob('A').name: self.ob('A'), self.ob('B').name: self.ob('B')}.values()])

    def test_a_flat_piece(self):
        def hit(x, y, deg):
            a = np.radians(deg)
            return (S.FLAT, dict(o=[x, y, 2.], R=[[np.cos(a), np.sin(a), 0.], [-np.sin(a), np.cos(a), 0.], [0., 0., 1.]]),
                    PL.GROUND, 1., None)
        held = []
        r, made, _t, op = self.drag('F', [hit(0, 0, 0), hit(120, -70, 30)],
                                    before_end=lambda op: held.append(world(self.ob('F'))))
        self.assertEqual((r, made), ({'FINISHED'}, 0), op.said)
        np.testing.assert_allclose(world(self.ob('F')), held[0], atol=.02)

    def test_esc_leaves_everything_as_it_was(self):
        ob = self.ob('A')
        ob.matrix_world = Matrix.Translation((.01, .02, .03)) @ Matrix.Rotation(.3, 4, 'Z') @ ob.matrix_world
        self.ctx.view_layer.update()
        matrix, uid = tuple(map(tuple, ob.matrix_world)), ob.data.session_uid
        lines, text = [], []
        r, made, _t, op = self.drag('A', self.around((0, 0), (12, 5), (33, -40)), end='ESC',
                                    before_end=lambda op: (lines.append(op._candidate['lines']),
                                                           text.append(S.dumps(self.spec()))))
        self.assertEqual(r, {'CANCELLED'})
        self.assertEqual(tuple(map(tuple, self.ob('A').matrix_world)), matrix)
        self.assertEqual((S.dumps(self.spec()), self.ob('A').data.session_uid), (text[0], uid))
        self.assertEqual(made, 1)                               # moved by hand: where it lands is outlined, made once
        self.assertTrue(lines[0])

    def test_the_outline_of_a_piece_moved_by_hand_is_where_it_lands(self):
        ob = self.ob('A')
        ob.matrix_world = Matrix.Translation((.03, 0, .05)) @ ob.matrix_world
        self.ctx.view_layer.update()
        lines = []
        r, made, _t, op = self.drag('A', self.around((0, 0), (15, 5), (30, -20)),
                                    before_end=lambda op: lines.append(op._candidate['lines']))
        self.assertEqual((r, made), ({'FINISHED'}, 1), op.said)
        self.assertEqual(set(lines[0]), {'A', 'B'})
        for L in lines[0].values():
            self.assertLess(far(np.asarray(L) * 1000., self.pair()), .05)

    def test_blenders_own_move_is_seen_on_placed_pieces_only(self):
        def ctx(name, ob):
            layer = NS(objects=NS(selected=[ob]))
            return NS(window_manager=NS(windows=[NS(modal_operators=[NS(bl_idname=name)], view_layer=layer)]))
        other = bpy.data.objects.new('Other', None)
        self.addCleanup(bpy.data.objects.remove, other)
        self.assertTrue(HM.held(ctx('TRANSFORM_OT_translate', self.ob('A'))))
        self.assertFalse(HM.held(ctx('TRANSFORM_OT_translate', other)))
        self.assertFalse(HM.held(ctx('VIEW3D_OT_rotate', self.ob('A'))))

    def test_shown_is_not_read_again_while_held(self):
        spec, outlines = store.get(self.ctx)
        before = PV.shown(self.ctx, spec, outlines)
        with patch.object(HM, 'held', return_value=True):
            self.ob('A').location.x += .1
            self.ctx.view_layer.update()
            self.assertIs(PV.shown(self.ctx, spec, outlines), before)
        self.assertNotEqual(PV.shown(self.ctx, spec, outlines)[1], before[1])


if __name__ == '__main__':
    if not hasattr(bpy.types.Scene, 'ac9_cloth_sim'):
        ac9_cloth_sim.register()
    r = unittest.main(argv=['test_held_move'], exit=False).result
    sys.exit(not r.wasSuccessful())
