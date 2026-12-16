# SPDX-License-Identifier: GPL-3.0-or-later
"""blender -b --factory-startup --python tests/test_arms_collide.py -- <package parent> <result.json>

The arms are body like the rest (user 2026-12-15, DECISIONS cloth-sim-arms-always-collide-2026-12-15): no stage of any
run takes them out of the collision body, the start shapes and the start check count them, and a leg piece starts
where it is placed, not kept to its side of the center plane. Nothing is pushed out of the body: a piece starts where
it was placed, what is in the body said."""
import io
import json
import sys
import unittest
from pathlib import Path

args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import numpy as np
from mathutils.bvhtree import BVHTree
import ac9_cloth_sim
from ac9_cloth_sim import dress as D


def grid(w, h, step=10):
    V = np.array([[x, y] for y in range(0, h + 1, step) for x in range(0, w + 1, step)], float)
    n = w // step + 1
    T = np.array([t for y in range(h // step) for x in range(w // step)
                  for t in ((n*y+x, n*y+x+1, n*(y+1)+x), (n*y+x+1, n*(y+1)+x+1, n*(y+1)+x))])
    return V, T


def box(lo, hi):
    """Closed box (mm) as outward triangles."""
    x0, y0, z0 = lo
    x1, y1, z1 = hi
    P = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0), (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    Q = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)]
    return np.array(P, float), np.array([t for a, b, c, d in Q for t in ((a, b, c), (a, c, d))])


class ArmsCollide(unittest.TestCase):
    def setUp(self):
        V, _ = grid(100, 100)
        # the pattern holds the placed pieces only (prepare's placed_only)
        self.pat = dict(names=np.array(['panel']), V0=V, nb=np.array([len(V)]), stitch=np.zeros((0, 4), int), h=10.)
        self.pat2 = dict(names=np.array(['panel', 'sleeve']), V0=V, V1=V.copy(), nb=np.array([len(V), len(V)]),
                         stitch=np.zeros((0, 4), int), h=10.)
        rect = [dict(id=str(i), pts=[a, b]) for i, (a, b) in enumerate(
            (([0, 0], [100, 0]), ([100, 0], [100, 100]), ([100, 100], [0, 100]), ([0, 100], [0, 0])))]
        eye = np.eye(3).tolist()
        self.spec = dict(name='ArmsCollideFixture', units='mm', seams=[],
                         pieces=[dict(name='panel', edges=rect), dict(name='sleeve', edges=rect)],
                         guides={'torso': dict(o=[0., 0., 0.], R=eye, r=100., h0=-200., h1=200.),
                                 'arm_L': dict(o=[0., 600., 0.], R=eye, r=50., h0=-200., h1=200.)},
                         body={'torso_half_width_armpit': 60.0, 'z_armpit': 500.0},
                         placement={'panel': dict(guide='torso', theta=0., h=0., anchor=[50., 50.])})
        # an "arm" right where the panel lies at the torso guide's radius: body like any other face now
        P, T = box((85., -70., -70.), (140., 70., 70.))
        self.bvh = BVHTree.FromPolygons((P * 0.001).tolist(), T.tolist(), all_triangles=True)

    def radius(self, X):
        return float(np.median(np.hypot(X[:, 0], X[:, 1])))

    def test_a_torso_piece_on_an_arm_is_in_the_body(self):
        # the panel lies in the "arm" box: it stays where placed and its vertices in the body are said, sleeve or not
        X, _r, rep, *_ = D.initial_shape(self.spec, self.pat, self.bvh, None)
        self.assertAlmostEqual(self.radius(X[0]), 100.0, delta=0.5)
        self.assertGreater(len(D.IN_BODY_LAST.get('panel', [])), 0)
        self.assertTrue(any(l.startswith(D.IN_BODY + 'panel') for l in rep))

    def test_placing_a_sleeve_does_not_move_the_torso_piece(self):
        X0 = D.initial_shape(self.spec, self.pat, self.bvh, None)[0][0]
        self.spec['placement']['sleeve'] = dict(guide='arm_L', theta=0., h=0., anchor=[50., 50.])
        X1 = D.initial_shape(self.spec, self.pat2, self.bvh, None)[0][0]
        self.assertLess(float(np.abs(X0 - X1).max()), 1e-6)

    def test_no_stage_takes_the_arms_out(self):
        from ac9_cloth_sim.core import recipe as RC
        sp = dict(self.spec, pieces=[dict(p) for p in self.spec['pieces']])
        for kind in ('generic', 'sleeved'):
            _k, stg = RC.stages(sp, ['panel'], [], 'p.npz', [0., 1., 1.], kind=kind)
            self.assertTrue(stg)
            self.assertFalse([lb for lb, cfg in stg if 'drop_arms' in cfg or 'arms out' in lb], kind)
        for live in (False, True):
            _k, stg = RC.continue_stages(sp, ['panel'], 'p.npz', [0., 1., 1.], live=live)
            self.assertFalse([lb for lb, cfg in stg if 'drop_arms' in cfg], live)
        self.assertFalse(hasattr(RC, 'drop_arms'))
        self.assertFalse(hasattr(D, 'arm_skip'))

    def test_a_leg_piece_is_kept_to_its_side_only_by_a_mirrored_pair(self):
        # a left leg guide 60 mm off the center: a piece laid round it toward the inside (its middle at x = 10, its
        # inner end at x = -25) reaches past x = 0. Alone (no leg_R) it starts there (no guess from one guide, user
        # 2026-12-15); with its mirrored leg_R it keeps to x >= 3 mm (left / right guides that overlap, user
        # 2026-12-16, tests/test_mirror_guide_split.py). A piece laid wholly across (theta 180) stays where laid
        leg = lambda x: dict(o=[x, 0., 0.], R=np.eye(3).tolist(), r=100., h0=-200., h1=200.)
        far = BVHTree.FromPolygons(((box((900., 900., 900.), (950., 950., 950.))[0]) * 0.001).tolist(),
                                   box((0., 0., 0.), (1., 1., 1.))[1].tolist(), all_triangles=True)
        pl = {'panel': dict(guide='leg_L', theta=120., h=0., anchor=[50., 50.])}
        X = D.initial_shape(dict(self.spec, guides={'leg_L': leg(60.)}, placement=pl), self.pat, far, None)[0][0]
        self.assertLess(float(X[:, 0].min()), -20.0)
        X = D.initial_shape(dict(self.spec, guides={'leg_L': leg(60.), 'leg_R': leg(-60.)}, placement=pl),
                            self.pat, far, None)[0][0]
        self.assertGreaterEqual(float(X[:, 0].min()), 3.0 - 1e-6)
        self.assertGreater(D.SPLIT_LAST.get('panel', 0), 0)
        pl = {'panel': dict(guide='leg_L', theta=180., h=0., anchor=[50., 50.])}
        X = D.initial_shape(dict(self.spec, guides={'leg_L': leg(60.), 'leg_R': leg(-60.)}, placement=pl),
                            self.pat, far, None)[0][0]
        self.assertLess(float(X[:, 0].min()), -30.0)

    def test_the_report_of_pieces_across_the_center(self):
        # a pair not cut (radius 30 % apart) says its piece across the center only when the other guide has pieces
        # too; the arms' pair is never cut and never said (design 2026-12-16 section 5, Fable)
        leg = lambda x, r=100.: dict(o=[x, 0., 0.], R=np.eye(3).tolist(), r=r, h0=-200., h1=200.)
        far = BVHTree.FromPolygons(((box((900., 900., 900.), (950., 950., 950.))[0]) * 0.001).tolist(),
                                   box((0., 0., 0.), (1., 1., 1.))[1].tolist(), all_triangles=True)
        pl = {'panel': dict(guide='leg_L', theta=120., h=0., anchor=[50., 50.]),
              'sleeve': dict(guide='leg_R', theta=0., h=0., anchor=[50., 50.])}
        g = {'leg_L': leg(60.), 'leg_R': leg(-60., 70.)}
        X = D.initial_shape(dict(self.spec, guides=g, placement=pl), self.pat2, far, None)[0][0]
        self.assertLess(float(X[:, 0].min()), -20.0)                    # not cut
        self.assertNotIn('panel', D.SPLIT_LAST)
        self.assertGreater(D.OVER_CENTER_LAST.get('panel', 0), 0)        # said
        D.initial_shape(dict(self.spec, guides=g, placement={'panel': pl['panel']}), self.pat, far, None)
        self.assertNotIn('panel', D.OVER_CENTER_LAST)                    # nothing on leg_R: not said
        t = np.radians(40.)                                              # A-pose: 40 deg out from vertical
        arms = {'arm_L': dict(leg(200., 50.), o=[200., 0., 900.],
                              R=[[np.cos(t), 0., -np.sin(t)], [0., 1., 0.], [np.sin(t), 0., np.cos(t)]]),
                'arm_R': dict(leg(-200., 50.), o=[-200., 0., 900.],
                              R=[[np.cos(t), 0., np.sin(t)], [0., 1., 0.], [-np.sin(t), 0., np.cos(t)]])}
        pla = {'panel': dict(guide='arm_L', theta=120., h=0., anchor=[50., 50.]),
               'sleeve': dict(guide='arm_R', theta=0., h=0., anchor=[50., 50.])}
        D.initial_shape(dict(self.spec, guides=arms, placement=pla), self.pat2, far, None)
        self.assertEqual((D.SPLIT_LAST, D.OVER_CENTER_LAST), ({}, {}))  # arms far apart: nothing across

if __name__ == '__main__':
    ac9_cloth_sim.register()
    log = io.StringIO()
    result = unittest.TextTestRunner(stream=log, verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(ArmsCollide))
    Path(args[1]).write_text(json.dumps(dict(passed=result.wasSuccessful(), tests=result.testsRun,
                                             log=log.getvalue()), indent=2), encoding='utf8')
    if not result.wasSuccessful(): raise RuntimeError(log.getvalue())
