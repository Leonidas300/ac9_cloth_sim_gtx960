"""Guides a person adds (core/guide_kind.py, core/bone_guide.py; no Blender).

- What a guide is comes from core/guide_kind.py alone: no other source tells an arm, a leg or a side from the
  guide's name (a person may call a guide "arm2" or "Wing_L"). Counted here like tests/test_shape_source_guard.py.
- The six found on the body answer as before (their kinds, sides, partners) with no attributes written.
- A person's guide answers from its attributes; a partner that is gone is none.
- A guide along bones: as thick as the body round them, its axis fitted to the body's sections (a bent run), pointing
  from the tip to the root as an arm guide does, and its pair's frame the mirror image of the first's.
- Which pieces are sleeves to the stages: an arm guide, or a person's guide where the arms are (not a tail's).

Run: python tests/test_guide_kind.py (from the add-on folder; no Blender)."""
import os
import re
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ac9_cloth_sim.core import body_axes as BA          # noqa: E402
from ac9_cloth_sim.core import bone_guide as BG         # noqa: E402
from ac9_cloth_sim.core import guide_kind as GK         # noqa: E402
from ac9_cloth_sim.core import recipe as RC             # noqa: E402
from ac9_cloth_sim.core import seam_twin as ST          # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ('tests', '__pycache__', 'LLM', 'docs')
# a guide's kind or side told from its name
BY_NAME = re.compile(r"startswith\(\s*['\"](arm|leg|torso|neck)|endswith\(\s*['\"]_?[LR]['\"]\s*\)|_\(L\|R\)")
BY_NAME_ALLOWED = {'core/guide_kind.py': 10 ** 6}

OLD_MIRROR = {'arm_L': 'arm_R', 'arm_R': 'arm_L', 'leg_L': 'leg_R', 'leg_R': 'leg_L'}


def tube(path, radius, n=24, step=5.0):
    """A closed tube round a polyline (mm): body_axes.Body."""
    path = np.asarray(path, float)
    rings = []
    for a, b in zip(path, path[1:]):
        L = float(np.linalg.norm(b - a))
        for t in np.arange(0.0, L, step):
            rings.append((a + t / L * (b - a), (b - a) / L))
    rings.append((path[-1], (path[-1] - path[-2]) / np.linalg.norm(path[-1] - path[-2])))
    V, ref = [], np.array([0.0, 0.0, 1.0])
    for c, d in rings:
        r0 = ref - (ref @ d) * d
        if np.linalg.norm(r0) < 1e-6:
            r0 = np.array([1.0, 0.0, 0.0]) - d[0] * d
        e1 = r0 / np.linalg.norm(r0)
        e2 = np.cross(d, e1)
        for k in range(n):
            a = 2 * np.pi * k / n
            V.append(c + radius * (np.cos(a) * e1 + np.sin(a) * e2))
    T = []
    for i in range(len(rings) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            T += [[a, b, b + n], [a, b + n, a + n]]
    return BA.Body(np.array(V), np.array(T))


def arm_spec():
    """The six's arm guides as body_axes writes them, and the body levels guide_kind.on_arm reads."""
    def g(o, ez):
        return {'o': list(o), 'R': BG.ring_frame(ez).tolist(), 'r': 50.0, 'h0': -500.0, 'h1': 0.0}
    return {'guides': {'torso': {'o': [0, 0, 900], 'R': np.eye(3).tolist(), 'r': 150, 'h0': -100, 'h1': 500},
                       'arm_L': g([180, 0, 1350], [-0.5, 0, 0.866]), 'arm_R': g([-180, 0, 1350], [0.5, 0, 0.866])},
            'body': {'torso_half_width_armpit': 130.0, 'z_armpit': 1300.0}, 'placement': {}}


class TestNoNameChecks(unittest.TestCase):
    def test_kind_and_side_only_from_guide_kind(self):
        found = {}
        for root, dirs, files in os.walk(HERE):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                if f.endswith('.py'):
                    p = os.path.join(root, f)
                    rel = os.path.relpath(p, HERE).replace(os.sep, '/')
                    with open(p, encoding='utf-8') as fh:
                        n = len(BY_NAME.findall(fh.read()))
                    if n:
                        found[rel] = n
        over = {k: v for k, v in found.items() if v > BY_NAME_ALLOWED.get(k, 0)}
        self.assertEqual(over, {}, "tell a guide's kind / side with core/guide_kind (kind, side, partner)")


class TestKinds(unittest.TestCase):
    def test_six_as_before(self):
        want = {'torso': ('torso', ''), 'neck': ('neck', ''), 'arm_L': ('arm', 'L'), 'arm_R': ('arm', 'R'),
                'leg_L': ('leg', 'L'), 'leg_R': ('leg', 'R')}
        for k, (kind, side) in want.items():
            self.assertEqual((GK.kind(k), GK.side(k), GK.source(k), GK.attached(k)), (kind, side, 'detect', True))
        gs = {k: {} for k in GK.AUTO}
        for k in GK.AUTO:
            self.assertEqual(GK.partner_name(k), OLD_MIRROR.get(k, k))
            self.assertEqual(GK.partner(gs, k), OLD_MIRROR.get(k))
            self.assertEqual(ST._mirror_guide(k, 'x', gs), OLD_MIRROR.get(k, k))
            self.assertEqual(ST._mirror_guide(k, 'y', gs), k)

    def test_names_mean_nothing(self):
        gs = {'arm_x_L': {'kind': 'custom', 'side': 'R', 'source': 'cursor'},
              'torso2': {'kind': 'custom', 'source': 'bones', 'mirror': 'gone'}}
        self.assertEqual((GK.kind('arm_x_L', gs['arm_x_L']), GK.side('arm_x_L', gs['arm_x_L'])), ('custom', 'R'))
        self.assertFalse(GK.attached('arm_x_L', gs['arm_x_L']))
        self.assertTrue(GK.attached('torso2', gs['torso2']))
        self.assertIsNone(GK.partner(gs, 'torso2'))                 # its partner is gone
        self.assertEqual(GK.partner_name('arm_x_L', gs), 'arm_x_L')
        self.assertEqual(GK.partner_name('Wing_L'), 'Wing_L')       # no attributes, no partner: not told from its name

    def test_partner_both_ways(self):
        gs = {'Arm2_L': {'kind': 'custom', 'side': 'L', 'mirror': 'Arm2_R'},
              'Arm2_R': {'kind': 'custom', 'side': 'R', 'mirror': 'Arm2_L'}}
        self.assertEqual((GK.partner(gs, 'Arm2_L'), GK.partner(gs, 'Arm2_R')), ('Arm2_R', 'Arm2_L'))

    def test_names(self):
        for bad in ('torso', 'arm_L', 'flat', 'PLACED', '', '  '):
            self.assertTrue(GK.valid_name(bad))
        self.assertEqual(GK.valid_name('Tail'), '')
        self.assertEqual(GK.valid_name('Tail', {'Tail': {}}), 'taken')
        self.assertEqual(GK.unique_name('Tail', {'Tail': {}, 'Tail.001': {}}), 'Tail.002')
        self.assertEqual(GK.unique_name('flat'), 'flat.001')

    def test_auto_custom_split(self):
        gs = {'torso': {}, 'Tail': {'kind': 'custom'}}
        self.assertEqual((list(GK.auto(gs)), list(GK.custom(gs))), (['torso'], ['Tail']))

    def test_wrap_radii_custom_like_arm(self):
        gs = {'Arm2_L': {'r': 30.0}, 'torso': {'r': 150.0}}
        r = BA.wrap_radii(gs, {'a': ('Arm2_L', 150.0, 400.0), 'b': ('Arm2_L', 150.0, 400.0)}, panels={'a', 'b'})
        self.assertAlmostEqual(r['a'], (300.0 + 2 * BA.WRAP_GAP) / (2 * np.pi), places=6)


class TestOnArm(unittest.TestCase):
    def test_arm_place_and_tail(self):
        sp = arm_spec()
        ez = np.array([-0.5, 0, 0.866])                     # up the arm, towards the shoulder (an arm guide's)
        sp['guides']['Arm2_L'] = {'o': [180, 0, 1350], 'R': BG.ring_frame(ez).tolist(), 'r': 50.0, 'h0': -450.0,
                                  'h1': 0.0, 'kind': 'custom', 'side': 'L', 'source': 'bones'}
        sp['guides']['Tail'] = {'o': [0, 120, 950], 'R': BG.ring_frame([0, -1, 0.2]).tolist(), 'r': 30.0,
                                'h0': -400.0, 'h1': 0.0, 'kind': 'custom', 'source': 'bones'}
        self.assertTrue(GK.on_arm(sp, 'arm_L'))
        self.assertTrue(GK.on_arm(sp, 'Arm2_L'))
        self.assertFalse(GK.on_arm(sp, 'Tail'))
        self.assertFalse(GK.on_arm(sp, 'torso'))
        sp['pieces'] = [{'name': n} for n in ('sl', 'tl', 'fr')]
        sp['placement'] = {'sl': {'guide': 'Arm2_L'}, 'tl': {'guide': 'Tail'}, 'fr': {'guide': 'torso'}}
        body, collar, sleeves, top = RC.groups(sp, ['sl', 'tl', 'fr'])
        self.assertEqual((sorted(body), sleeves), (['fr', 'tl'], ['sl']))


class TestBoneGuide(unittest.TestCase):
    def test_straight(self):
        path = [[100, 0, 1300], [300, 0, 1000]]
        g, info = BG.guide(tube(path, 40.0), np.array(path, float))
        self.assertAlmostEqual(g['r'], 40.0 + BG.MARGIN, delta=1.0)
        ez = np.asarray(g['R'])[2]
        u = np.array(path[0], float) - np.array(path[1], float)
        self.assertGreater(ez @ (u / np.linalg.norm(u)), 0.999)     # from the tip towards the root
        self.assertAlmostEqual(-g['h0'], float(np.linalg.norm(u)), delta=1.0)
        self.assertLess(np.linalg.norm(np.array(g['o']) - path[0]), 1.0)
        self.assertEqual((info['sections'], info['bend_deg']), (len(BG.SECTIONS), 0.0))

    def test_bent_fits_the_sections(self):
        # bent 30 degrees in the middle: the fitted axis lies nearer the tube than the root-to-tip line
        a, b = np.array([0.0, 0, 1000]), np.array([0.0, 0, 800])
        d = np.array([np.sin(np.radians(30)), 0, -np.cos(np.radians(30))])
        path = np.array([a, b, b + 200 * d])
        g, info = BG.guide(tube(path, 35.0), path)
        self.assertAlmostEqual(info['bend_deg'], 30.0, delta=0.5)
        chord = path[-1] - path[0]
        chord /= np.linalg.norm(chord)

        def off(o, u):
            v = path[1] - o
            return float(np.linalg.norm(v - (v @ u) * u))
        self.assertLess(off(np.array(g['o']), np.asarray(g['R'])[2]), off(path[0], chord))

    def test_pair_frames_mirror(self):
        L = np.array([[150.0, -10, 1300], [320, -20, 1050]])
        R = L * np.array([-1.0, 1, 1])
        gl, _ = BG.guide(tube(L, 40.0), L)
        gr, _ = BG.guide(tube(R, 40.0), R, frame_like=BG.mirrored_frame(gl['R']))
        np.testing.assert_allclose(np.asarray(gr['R']), BG.mirrored_frame(gl['R']), atol=1e-5)
        # a point at theta on the left is at 180 - theta on the right, mirrored
        for th in (0.0, 30.0, 90.0, -120.0):
            pl = BA.point(gl, th, -100.0)
            pr = BA.point(gr, 180.0 - th, -100.0)
            np.testing.assert_allclose(pr, pl * np.array([-1.0, 1, 1]), atol=0.05)

    def test_bones_outside(self):
        with self.assertRaises(ValueError):
            BG.guide(tube([[0, 0, 0], [0, 0, 300]], 40.0), np.array([[500.0, 0, 0], [500, 0, 300]]))

    def test_cursor(self):
        g = BG.cursor_guide([10.0, 20.0, 30.0])
        self.assertEqual((g['o'], g['h0'], g['h1']), ([10.0, 20.0, 30.0], 0.0, 300.0))


if __name__ == '__main__':
    unittest.main()
