# SPDX-License-Identifier: GPL-3.0-or-later
"""Left / right guides that overlap: the pieces round them keep to their side of the center plane (user 2026-12-16,
DECISIONS cloth-sim-mirror-guide-split-2026-12-16; core/guide_kind.split_plane / own_side, used by
dress.initial_shape). Only a pair the add-on knows (the auto legs and arms, or a person's guide with its Mirror set)
near vertical and mirrored is cut; a guide that only looks like its neighbour is not.

Run: python tests/test_mirror_guide_split.py (from the add-on folder; no Blender)."""
import sys
import unittest
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ac9_cloth_sim.core import guide_kind as GK          # noqa: E402


def _R(tilt_deg=0.0):
    t = np.radians(tilt_deg)
    return [[1, 0, 0], [0, np.cos(t), np.sin(t)], [0, -np.sin(t), np.cos(t)]]


def _leg(x, r=77.5, tilt=0.0, **attr):
    return dict({'o': [x, 11.6, 0.2], 'R': _R(tilt), 'r': r, 'h0': 0.0, 'h1': 620.0}, **attr)


LEGS = {'leg_L': _leg(65.85), 'leg_R': _leg(-65.85)}


class SplitPlane(unittest.TestCase):
    def test_auto_legs(self):
        self.assertEqual(GK.split_plane(LEGS, 'leg_L'), (0.0, 1.0))
        self.assertEqual(GK.split_plane(LEGS, 'leg_R'), (0.0, -1.0))

    def test_center_moves_with_the_body(self):
        g = {'leg_L': _leg(75.85), 'leg_R': _leg(-55.85)}
        self.assertEqual(GK.split_plane(g, 'leg_L', 10.0), (10.0, 1.0))

    def test_no_partner(self):
        self.assertIsNone(GK.split_plane({'leg_L': LEGS['leg_L']}, 'leg_L'))
        self.assertIsNone(GK.split_plane(LEGS, 'torso'))

    def test_custom_only_with_mirror_set(self):
        a = _leg(60.0, kind='custom', side='L')
        b = _leg(-60.0, kind='custom', side='R')
        self.assertIsNone(GK.split_plane({'a': a, 'b': b}, 'a'))       # alike and mirrored, no Mirror: not cut
        g = {'a': dict(a, mirror='b'), 'b': dict(b, mirror='a')}
        self.assertEqual(GK.split_plane(g, 'a'), (0.0, 1.0))

    def test_tilted(self):
        self.assertIsNotNone(GK.split_plane({'leg_L': _leg(65.85, tilt=29), 'leg_R': _leg(-65.85, tilt=29)}, 'leg_L'))
        self.assertIsNone(GK.split_plane({'leg_L': _leg(65.85, tilt=31), 'leg_R': _leg(-65.85, tilt=31)}, 'leg_L'))

    def test_not_mirrored(self):
        self.assertIsNone(GK.split_plane({'leg_L': _leg(65.85), 'leg_R': _leg(-65.85, r=95.0)}, 'leg_L'))
        far = _leg(-65.85)
        far['o'] = [-65.85, 11.6 + 20.0, 0.2]                          # 20 mm behind: > 15% of 77.5
        self.assertIsNone(GK.split_plane({'leg_L': _leg(65.85), 'leg_R': far}, 'leg_L'))
        self.assertIsNone(GK.split_plane({'leg_L': _leg(65.85), 'leg_R': _leg(20.0)}, 'leg_L'))   # same side


    def test_same_answer_from_either_side(self):
        # the tolerance on one radius only cut the left at r 100 / 86 and left the right across (Fable 2026-12-16)
        for rl, rr, dy in ((100., 86., 0.), (86., 100., 0.), (100., 100., 14.), (77.5, 70., 5.), (77.5, 77.5, 0.)):
            g = {'leg_L': _leg(65.85, r=rl), 'leg_R': _leg(-65.85, r=rr)}
            g['leg_R']['o'] = [-65.85, 11.6 + dy, 0.2]
            a, b = GK.split_plane(g, 'leg_L'), GK.split_plane(g, 'leg_R')
            self.assertEqual(a is None, b is None, (rl, rr, dy))

    def test_tilted_the_same_way_is_not_a_mirror(self):
        def tilt_x(x, deg):           # tilted toward +x (an arm) or both the same way
            t = np.radians(deg)
            return dict(_leg(x), R=[[np.cos(t), 0, -np.sin(t)], [0, 1, 0], [np.sin(t), 0, np.cos(t)]])
        self.assertIsNotNone(GK.split_plane({'leg_L': tilt_x(65.85, 20), 'leg_R': tilt_x(-65.85, -20)}, 'leg_L'))
        self.assertIsNone(GK.split_plane({'leg_L': tilt_x(65.85, 20), 'leg_R': tilt_x(-65.85, 20)}, 'leg_L'))

    def test_side_from_the_axis_middle(self):
        a = _leg(10.0, kind='custom', side='L', mirror='b')
        b = _leg(-10.0, kind='custom', side='R', mirror='a')
        t = np.radians(25)
        a['R'] = [[np.cos(t), 0, np.sin(t)], [0, 1, 0], [-np.sin(t), 0, np.cos(t)]]     # leans to -x: middle at x < 0
        b['R'] = [[np.cos(t), 0, -np.sin(t)], [0, 1, 0], [np.sin(t), 0, np.cos(t)]]
        # its o is on +x, the middle of its axis (where its pieces go round) on -x: that is its side
        self.assertEqual(GK.split_plane({'a': a, 'b': b}, 'a'), (0.0, -1.0))
        self.assertEqual(GK.split_plane({'a': a, 'b': b}, 'b'), (0.0, 1.0))


class OwnSide(unittest.TestCase):
    def test_only_across_moves(self):
        X = np.array([[50.0, 0, 0], [2.0, 1, 1], [-5.0, 2, 2], [120.0, 3, 3]])
        Y, n = GK.own_side(X, (0.0, 1.0))
        self.assertEqual(n, 2)
        np.testing.assert_allclose(Y[:, 0], [50.0, 3.0, 3.0, 120.0])
        np.testing.assert_allclose(Y[:, 1:], X[:, 1:])
        self.assertEqual(X[2, 0], -5.0)                                 # the input is not changed

    def test_right_side(self):
        Y, n = GK.own_side(np.array([[-50.0, 0, 0], [4.0, 0, 0]]), (0.0, -1.0))
        self.assertEqual(n, 1)
        self.assertEqual(Y[1, 0], -3.0)

    def test_nothing_across(self):
        X = np.array([[50.0, 0, 0], [80.0, 0, 0]])
        Y, n = GK.own_side(X, (0.0, 1.0))
        self.assertEqual(n, 0)
        np.testing.assert_allclose(Y, X)

    def test_piece_mostly_across_left_as_laid(self):
        X = np.array([[-40.0, 0, 0], [-30.0, 0, 0], [10.0, 0, 0]])
        Y, n = GK.own_side(X, (0.0, 1.0))
        self.assertEqual(n, 0)

    def test_no_plane(self):
        X = np.array([[-5.0, 0, 0]])
        self.assertIs(GK.own_side(X, None)[0], X)


if __name__ == '__main__':
    unittest.main()
