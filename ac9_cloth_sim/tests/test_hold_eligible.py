"""Which pieces sew_first may hold (core/hold_eligible.py, solver/sew_first.py): a closed seam alone is not a garment
that is done. Only the pieces that come untouched from the result the run goes on from are sewn at the start and
held; the others float until every stitch on them (and on the others sewn to them) is closed; two of the others sewn
to each other hold nothing (plackets put back, a collar added with its stand). No Blender, no GPU."""
import sys
import unittest
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'solver'))
from sew_first import PieceSewing, GarmentHold
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ac9_cloth_sim.core import hold_eligible as HE

BODY, STAND, COLLAR, FRONT = 0, 1, 2, 3


def _collar_garment(stand_body_mm=40.0, collar_stand_mm=0.5, body_mm=0.5):
    """body (0) sewn to a front (3); a stand (1) sewn to the body; a collar (2) sewn to the stand. Two vertices a
    piece, one stitch between each pair."""
    vp = np.array([0, 0, 1, 1, 2, 2, 3, 3])
    X = np.zeros((8, 3))
    X[0] = [0, 0, 0]; X[1] = [0.1, 0, 0]
    X[6] = X[0] + [body_mm / 1000, 0, 0]; X[7] = X[1] + [body_mm / 1000, 0, 0]      # front on the body
    X[2] = X[0] + [0, 0, stand_body_mm / 1000]                                     # stand: to the body
    X[3] = X[2] + [0, 0.01, 0]
    X[4] = X[3] + [collar_stand_mm / 1000, 0, 0]                                   # collar: to the stand
    X[5] = X[4] + [0, 0.01, 0]
    E = np.array([[0, 6], [1, 7], [0, 2], [3, 4]])
    return X, vp, E


def _el(*pieces):
    m = np.zeros(4, bool)
    m[list(pieces)] = True
    return m


class SewingOfPiecesNotEligibleTest(unittest.TestCase):
    def test_all_placed_collar_and_stand_closed_float_together(self):
        # scene 1: everything placed (nothing from a result), the collar and the stand closed to each other: nothing
        # is sewn at the start, the whole garment is sewn together (before: collar+stand sewn and held)
        X, vp, E = _collar_garment()
        ps = PieceSewing(E, vp, 4, eligible=_el())
        new = ps.step(1, X)
        self.assertEqual(ps.mode, 'together')
        self.assertEqual(new.tolist(), [])
        self.assertTrue(ps.floating().all())

    def test_before_closed_collar_and_stand_were_sewn_at_start(self):
        # what the old rule (every piece eligible) did with the same placed garment
        X, vp, E = _collar_garment()
        ps = PieceSewing(E, vp, 4)
        ps.step(1, X)
        self.assertEqual(ps.mode, 'per_piece')
        self.assertFalse(ps.floating()[[STAND, COLLAR]].any())

    def test_collar_and_stand_added_to_a_result_float_until_the_neckline_closes(self):
        # scene 2: body + front from the result, collar and stand added (closed to each other)
        X, vp, E = _collar_garment()
        ps = PieceSewing(E, vp, 4, eligible=_el(BODY, FRONT))
        ps.step(1, X)
        self.assertEqual(ps.mode, 'per_piece')
        self.assertEqual(ps.floating().tolist(), [False, True, True, False])
        X2, _, _ = _collar_garment(stand_body_mm=1.0)
        self.assertEqual(sorted(ps.step(2, X2).tolist()), [STAND, COLLAR])
        self.assertFalse(ps.floating().any())
        self.assertEqual(ps.replaced_pairs, [(STAND, COLLAR)])      # plan A: nothing held

    def test_collar_added_to_a_result_with_its_stand(self):
        # scene 3: stand from the result too, only the collar added (open): the collar floats, the rest is held
        X, vp, E = _collar_garment(stand_body_mm=0.5, collar_stand_mm=30.0)
        ps = PieceSewing(E, vp, 4, eligible=_el(BODY, STAND, FRONT))
        ps.step(1, X)
        self.assertEqual(ps.floating().tolist(), [False, False, True, False])
        self.assertEqual(ps.replaced_pairs, [])

    def test_a_piece_not_eligible_with_no_seam_is_sewn_at_once(self):
        vp = np.array([0, 0, 1, 1, 2, 2])
        X = np.zeros((6, 3)); X[1] = [0.1, 0, 0]; X[2] = [0.0005, 0, 0]; X[3] = [0.1005, 0, 0]
        X[4] = [0, 0.2, 0]; X[5] = [0.1, 0.2, 0]
        ps = PieceSewing(np.array([[0, 2], [1, 3]]), vp, 3, eligible=np.array([True, True, False]))
        self.assertEqual(sorted(ps.step(1, X).tolist()), [0, 1, 2])

    def test_unreachable_collar_closes_by_the_rules_that_close_everything(self):
        # scene 5: a collar it cannot reach -- the widest gap stops shrinking with p99 still open, then max_frames
        X, vp, E = _collar_garment(stand_body_mm=0.5, collar_stand_mm=80.0)
        ps = PieceSewing(E, vp, 4, eligible=_el(BODY, STAND, FRONT), max_frames=5)
        ps.step(1, X)
        self.assertTrue(ps.floating()[COLLAR])
        for f in range(2, 7):
            ps.step(f, X)
        self.assertFalse(ps.floating().any())
        self.assertEqual(ps.all_closed_by, 'max_frames')


class HoldTest(unittest.TestCase):
    vp = np.array([0, 0, 1, 1, 2, 2, 3, 3])

    def test_only_eligible_pieces_are_held(self):
        h = GarmentHold(8, eligible=_el(BODY, FRONT))
        held, on, back = h.update(1, np.array([False, True, False, False]), np.zeros(4, bool), self.vp,
                                  np.ones(8), 30.0)
        self.assertEqual(held.tolist(), [True, False, False, True])      # the collar, sewn but not eligible: free

    def test_plan_a_holds_nothing(self):
        h = GarmentHold(8, eligible=_el(BODY, FRONT), replaced_pairs=[(STAND, COLLAR)])
        for f in (1, 2):
            ch = h.update(f, np.array([False, True, True, False]), np.zeros(4, bool), self.vp, np.ones(8), 30.0)
            self.assertTrue(ch is None or not ch[0].any())
        self.assertFalse(h.mask.any())

    def test_user_frozen_piece_is_still_not_taken_over(self):
        # scene 4: the user froze the front; held only the body
        h = GarmentHold(8, eligible=_el(BODY, STAND, FRONT))
        held, _, _ = h.update(1, np.array([False, False, True, False]), _el(FRONT), self.vp, np.ones(8), 30.0)
        self.assertEqual(held.tolist(), [True, True, False, False])

    def test_eligible_none_holds_as_before(self):
        h = GarmentHold(8)
        held, _, _ = h.update(1, np.array([False, False, True, False]), np.zeros(4, bool), self.vp, np.ones(8), 3.0)
        self.assertEqual(held.tolist(), [True, True, False, True])


def _piece(name, dx=0.0, bend=0.0):
    pts = [[0.0 + dx, 0.0], [100.0 + dx, 0.0], [100.0 + dx, 80.0 + bend], [0.0 + dx, 80.0]]
    return {'name': name, 'edges': [{'id': k, 'pts': [pts[k], pts[(k + 1) % 4]]} for k in range(4)],
            'internals': []}


class EligibleTest(unittest.TestCase):
    def test_pattern_moved_whole_is_unchanged(self):
        self.assertTrue(HE.pattern_unchanged(_piece('a'), _piece('a', dx=35.0)))

    def test_pattern_edited_is_changed(self):
        self.assertFalse(HE.pattern_unchanged(_piece('a'), _piece('a', bend=4.0)))

    def test_not_known_is_changed(self):
        self.assertFalse(HE.pattern_unchanged(None, _piece('a')))

    def test_eligible(self):
        names = ['body', 'front', 'stand', 'collar']
        dressed = {n: _piece(n) for n in names}
        current = dict(dressed, front=_piece('front', bend=5.0))
        # collar not carried (added), stand taken from its placed object, front's pattern edited
        self.assertEqual(HE.eligible(names, ['body', 'front', 'stand'], ['stand'], dressed, current), ['body'])
        # the pattern not known: not checked
        self.assertEqual(HE.eligible(names, ['body', 'front'], (), None, current), ['body', 'front'])


if __name__ == '__main__':
    unittest.main()
