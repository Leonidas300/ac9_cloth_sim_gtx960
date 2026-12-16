# SPDX-License-Identifier: GPL-3.0-or-later
"""The edits one goes into and finishes (no bpy): painting pins (Edit Guides: work_mode.py).

While one of them is open its finish button is red, a notice at the top of the 3D views says so, and another AC9
operation that changes the file finishes it first, in its own undo step, then runs (owner 2026-12-15: the same as Edit
Guides, work_mode.py; one Ctrl+Z goes back into the edit). Blender's own operations are not stopped.

One row per edit. Whether it is open is read from the .blend each time (focus.py), never kept in Python: an undo, a
redo or a file opened then shows the right thing with nothing to restore. A new edit puts its "open" mark in the
.blend (an object, a property, a mode) and its enter / finish in operators with UNDO.
"""

PREFIX = "ac9_cloth_sim."

ENTRIES = (
    # Edit Guides is not here yet: it has its own work mode (work_mode.py, owner 2026-12-11: another AC9 operation
    # ends it first, a red header line and a notice at the top). Whether it should refuse as painting pins does is
    # the owner's to say (2026-12-15, merging the pins into master)
    # painting pins on the canvas (pin_paint.py): the list's and the Tool tab's buttons are the edit's own
    dict(key='pins', name="Pin Painting", finish_op=PREFIX + "pin_paint", finish_label="Finish Painting", done="Pin Painting was finished first",
         own=tuple(PREFIX + n for n in ('pin_paint', 'pin_select', 'pin_new', 'pin_remove', 'pin_clear_paint',
                                         'pin_toggle', 'pin_clear', 'pin_brush'))),
)
BY_KEY = {e['key']: e for e in ENTRIES}

# never refused: they only show, hover or report (no data changes)
FREE = tuple(PREFIX + n for n in ('overlays_toggle', 'view_show', 'open_latency_logs', 'log', 'copy_diagnostics',
                                  'tool_hover', 'pattern_hover', 'seam_hover', 'measure_highlight'))

BANNER = "{0}: press {1} to finish"


def allowed(key, idname):
    """Whether an operator runs as it is while the edit `key` is open (else the edit is finished first)."""
    return idname in FREE or idname in BY_KEY[key]['own']
