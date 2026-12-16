# SPDX-License-Identifier: GPL-3.0-or-later
"""Which pieces of a Live are sewn (no bpy, no warp): sew_first's per-piece state.

A piece is sewn once it belongs to a group of pieces joined by closed stitches whose stitches among themselves are
all closed; a piece with no stitch at all is sewn from the start. Sewn pieces feel the gravity and the bending
hysteresis; the others float (the gravity cancelled on them) until they join. So a collar placed by a garment that
is already sewn floats to its neckline, and pieces placed apart all float until their seams close, as one sewing
without gravity. While a piece floats by sewn pieces, GarmentHold (below) holds the sewn ones still, so the stitches
bring the piece to them instead of lifting them; it lets go when the piece is sewn, or when its stitches stop closing
(a neckline it cannot reach then comes to meet it). Any group sewn while another still floats is held, not only a
garment Reset around one piece: pieces placed apart of which one pair already closed, a piece with no seam.

Which pieces may be held (eligible, core/hold_eligible.py): only those that come untouched from the result the run
goes on from. A closed seam alone does not make a garment that is done (DECISIONS
cloth-sim-start-shapes-must-run-2026-11-27): plackets pressed together, a collar on its stand. Only eligible pieces
are sewn by their group's closed seams at the first frame, and only they are held. A piece not eligible floats until
every stitch on it -- and on the pieces not eligible sewn to it -- is closed (a collar and its stand closed to each
other stayed sewn at the start while their seam to the body was open). Two pieces not eligible sewn to each other
(two plackets put back, a collar added with its stand) hold nothing at all (12/02 plan A). eligible None: every
piece, as before.

Closed: a stitch shorter than gap_mm. All the stitches count as closed once the widest is under gap_mm, once p99 is
under it and the widest no longer shrinks (by 0.5 mm over 30 frames: eased or body-pressed seams that stay a few mm
open), or after max_frames.
"""
import numpy as np


class PieceSewing:
    def __init__(self, stitches, piece_of_vertex, n_pieces, gap_mm=3.0, max_frames=600, stall_frames=30,
                 stall_mm=0.5, eligible=None):
        self.E = np.asarray(stitches, np.int64).reshape(-1, 2)
        self.vp = np.asarray(piece_of_vertex, np.int64)
        self.n = int(n_pieces)
        self.pa, self.pb = self.vp[self.E[:, 0]], self.vp[self.E[:, 1]]
        self.set_eligible(eligible)
        self.gap_mm, self.max_frames = float(gap_mm), int(max_frames)
        self.stall_frames, self.stall_mm = int(stall_frames), float(stall_mm)
        self.sewn_frame = np.full(self.n, -1, np.int64)     # the frame each piece joined; -1 floating
        self.first = None
        self.hist = {}
        self.all_closed_by = None                           # 'widest' / 'stalled' / 'max_frames' when forced
        # 'per_piece' when a group of pieces is sewn at the first frame (a garment going on from its result with a
        # piece added); 'together' when none is (pieces placed apart): then they all join at once, when every stitch
        # is closed -- joining group by group let the groups that closed first start falling while the others were
        # still sewn (a jacket's overshoot 6 -> 20-25 mm)
        self.mode = None

    def set_eligible(self, eligible):
        """eligible: per piece, may it be held (None: all). Also which pieces not eligible are sewn to each other."""
        self.el = np.ones(self.n, bool) if eligible is None else np.asarray(eligible, bool).copy()
        both = ~self.el[self.pa] & ~self.el[self.pb] & (self.pa != self.pb)
        self.replaced_pairs = sorted({(int(min(a, b)), int(max(a, b))) for a, b in zip(self.pa[both], self.pb[both])})

    def _groups(self, closed):
        """The root of each piece's group joined by the stitches `closed` (a mask over the stitches)."""
        parent = list(range(self.n))

        def find(i):
            while parent[i] != i:
                parent[i] = parent[parent[i]]
                i = parent[i]
            return i
        for a, b in zip(self.pa[closed], self.pb[closed]):
            ra, rb = find(int(a)), find(int(b))
            if ra != rb:
                parent[ra] = rb
        return np.array([find(i) for i in range(self.n)])

    def step(self, f, X):
        """X: the garment's vertex positions (m). Returns the pieces that joined at this frame."""
        if self.first is None:
            self.first = f
        if len(self.E) == 0:
            new = np.nonzero(self.sewn_frame < 0)[0]
            self.sewn_frame[new] = f
            return new
        gap = np.linalg.norm(X[self.E[:, 0]] - X[self.E[:, 1]], axis=1) * 1000.0
        closed = gap < self.gap_mm
        widest = float(gap.max())
        self.hist[f] = widest
        self.hist.pop(f - self.stall_frames - 1, None)
        forced = None
        if widest < self.gap_mm:
            forced = 'widest'
        elif (f - self.stall_frames in self.hist and self.hist[f - self.stall_frames] - widest < self.stall_mm
              and float(np.percentile(gap, 99)) < self.gap_mm):
            forced = 'stalled'
        elif f - self.first >= self.max_frames:
            forced = 'max_frames'
        if forced:
            closed[:] = True
            self.all_closed_by = self.all_closed_by or forced
        if self.mode == 'together' and not forced:
            return np.zeros(0, np.int64)
        el = self.el
        sewn = np.zeros(self.n, bool)
        has_stitch = np.zeros(self.n, bool)
        has_stitch[self.pa] = True; has_stitch[self.pb] = True
        sewn[~has_stitch] = True
        # eligible pieces: a group joined by closed stitches among them, all of its own stitches closed
        root = self._groups(closed & el[self.pa] & el[self.pb])
        for r in np.unique(root[el]):
            members = (root == r) & el
            inside = members[self.pa] & members[self.pb]
            if inside.any() and closed[inside].all():
                sewn |= members
        # the others: a group of them sewn to each other (closed or not), every stitch on any of them closed
        if (~el).any():
            comp = self._groups(~el[self.pa] & ~el[self.pb])
            for r in np.unique(comp[~el & has_stitch]):
                members = (comp == r) & ~el
                touch = members[self.pa] | members[self.pb]
                if touch.any() and closed[touch].all():
                    sewn |= members
        if self.mode is None:
            # a group sewn at the start that may be held: only an eligible one makes the sewing go piece by piece
            self.mode = 'per_piece' if (sewn & has_stitch & el).any() else 'together'
            if self.mode == 'together':
                sewn &= ~has_stitch                       # only the pieces without a seam
        new = np.nonzero(sewn & (self.sewn_frame < 0))[0]
        self.sewn_frame[new] = f
        return new

    def floating(self):
        return self.sewn_frame < 0


class GarmentHold:
    """While a piece still floats (one placed again on a garment already sewn), the pieces already sewn are held still
    (their particles' mass 0, as the user's Freeze), so the stitches bring the piece to the garment instead of lifting
    it; let go once nothing floats, or for good when the widest stitch gap has not closed by stall_mm over
    stall_frames frames (a partner the piece cannot reach: the garment then comes to meet it). The pieces the user
    froze are never taken over: not held, and not let go when the hold ends. Only the eligible pieces are held
    (PieceSewing.el); none at all while two pieces not eligible are sewn to each other (PieceSewing.replaced_pairs)."""

    def __init__(self, n_particles, stall_frames=0, stall_mm=0.5, eligible=None, replaced_pairs=()):
        self.mask = np.zeros(int(n_particles), bool)     # the particles held now
        self.last = None                                  # the pieces held at the last change
        self.off = False
        self.stalled_at = None
        self.stall_frames, self.stall_mm = int(stall_frames), float(stall_mm)
        self.hist = {}                                    # the widest stitch gap (mm) per frame while holding
        self.set_eligible(eligible, replaced_pairs)

    def set_eligible(self, eligible, replaced_pairs=()):
        self.el = None if eligible is None else np.asarray(eligible, bool).copy()
        self.blocked = bool(len(replaced_pairs))          # 12/02 plan A: hold nothing

    def update(self, f, floating, user_frozen, vp, pim, widest):
        """floating, user_frozen: per piece; vp: the piece of each particle (-1: none); pim: the inverse masses now;
        widest: the widest stitch gap at this frame (mm, PieceSewing.hist[f]; None: not measured). Returns (pieces
        held, particles to hold, particles to let go) when the held set changes, else None."""
        floating = np.asarray(floating, bool)
        user_frozen = np.asarray(user_frozen, bool)
        held = (~floating) & floating.any()
        if self.el is not None:
            held &= self.el
        if self.blocked:
            held[:] = False
        sf = self.stall_frames
        if sf and held.any() and not self.off and widest is not None:
            self.hist[f] = float(widest)
            self.hist.pop(f - sf - 1, None)
            if f - sf in self.hist and self.hist[f - sf] - self.hist[f] < self.stall_mm:
                self.off, self.stalled_at = True, int(f)
        if self.off:
            held = np.zeros_like(held)
        held &= ~user_frozen
        if self.last is not None and np.array_equal(held, self.last):
            return None
        on = np.isin(vp, np.nonzero(held)[0]) & ((np.asarray(pim) > 0) | self.mask)
        back = self.mask & ~on & ~np.isin(vp, np.nonzero(user_frozen)[0])
        self.mask, self.last = on, held.copy()
        return held, on, back
