# SPDX-License-Identifier: GPL-3.0-or-later
"""Which pieces sew_first may hold still while another piece is sewn on (no bpy).

A seam that is closed is not by itself a garment that is done (DECISIONS cloth-sim-start-shapes-must-run-2026-11-27):
plackets pressed together by Part to Seam, a pocket placed on its front, a collar on its stand -- all closed, all
still to be sewn onto the rest. Only a piece that comes from the result the run goes on from, untouched, may be held:

  - carried from the last result (not added since, not put back by Reset),
  - not started from its placed object moved by hand (the start plan took it from the screen),
  - its pattern the same as the one the simulated result was dressed with (a pattern edit counts as before the
    simulation, user 2026-11-27; a pattern edit carried onto the garment without simulating is not a result).

The rest float until every stitch on them (and on the pieces of their own kind sewn to them) is closed
(solver/sew_first.py). Decided once, from the start the run takes; a run resumed from a checkpoint keeps it."""
from . import material_frame as MF


def pattern_unchanged(old, new):
    """The piece's outline and internal lines are the ones it was dressed with, at most moved as a whole in the 2D
    layout. old / new: the piece's spec entry then and now (None: not known -> False)."""
    if old is None or new is None:
        return False
    try:
        mapping = MF.correspondence(old, new)
        view = MF.map_piece(new, mapping) if mapping is not None else new
        return MF.legacy_translation(old, view) is not None
    except (MF.MaterialReferenceError, ValueError, KeyError, TypeError):
        return False


def eligible(names, carried, taken=(), dressed=None, current=None):
    """The pieces (of names, in their order) that may be held. carried: the pieces started from the last result;
    taken: the pieces started from the screen's placed objects instead; dressed / current: {piece: spec entry} of
    the pattern the simulated result was dressed with and of the pattern now (dressed None: not known, the pattern
    is not checked)."""
    carried, taken = set(carried), set(taken)
    out = []
    for n in names:
        if n not in carried or n in taken:
            continue
        if dressed is not None and not pattern_unchanged(dressed.get(n), (current or {}).get(n)):
            continue
        out.append(n)
    return out
