# SPDX-License-Identifier: GPL-3.0-or-later
"""The edits one goes into and finishes, one place (the table: core/focus_edit.py).

- current(context): the open edit's row, or None, read from the .blend each time;
- draw_finish(layout, context, key): its red finish button;
- a notice at the top of the 3D views while one is open (say.problem, as Edit Guides');
- finish_first(op, context, cls): another AC9 operation that changes the file finishes the open edit first (as
  Edit Guides, work_mode.done_first; owner 12/15).
"""
import bpy

from .core import focus_edit as FE
from .i18n import CTX, tx

def _open_pins(context):
    from . import pin_paint
    return pin_paint.painted_object(context) is not None


OPEN = {'pins': _open_pins}


def _detail_pins(context):
    from . import pin_paint
    ob = pin_paint.painted_object(context)
    g = ob.vertex_groups.active if ob is not None else None      # the pin painted, from the canvas
    return g.name if g is not None else ''


DETAIL = {'pins': _detail_pins}


def current(context):
    """The open edit's row (core/focus_edit.ENTRIES), or None."""
    for e in FE.ENTRIES:
        try:
            if OPEN[e['key']](context):
                return e
        except (AttributeError, ReferenceError):
            continue
    return None


def draw_finish(layout, context, key, scale=1.4):
    """The edit's red finish button (as Edit Guides' Done)."""
    e = FE.BY_KEY[key]
    row = layout.row(align=True)
    row.alert = True
    row.scale_y = scale
    row.operator(e['finish_op'], text=e['finish_label'], text_ctxt=CTX, icon='CHECKMARK')
    return row


def _notice(context):
    """The open edit at the top center of the 3D views (say.problem, as Edit Guides' notice)."""
    e = current(context)
    if e is None:
        return None
    detail = DETAIL.get(e['key'], lambda c: '')(context)
    line = tx(FE.BANNER, tx(e['name']), tx(e['finish_label']))
    return [detail + "  " + line if detail else line]


def finish_first(op, context, cls):
    """undo_guard's call before an operator runs, as Edit Guides' (work_mode.done_first, owner 12/15 "auto"): while an
    edit is open, an AC9 operation that changes the file (UNDO) and is not the edit's own finishes the edit first, in
    its own undo step, then runs. Said in one line. Simulate ends painting itself (dress.push_before_run)."""
    e = current(context)
    if e is None:
        return
    name = getattr(cls, 'bl_idname', '')
    from . import undo_guard
    if (FE.allowed(e['key'], name) or 'UNDO' not in getattr(cls, 'bl_options', ())
            or name.removeprefix(FE.PREFIX) in undo_guard.INSPECTION):
        return
    mod, _, fn = e['finish_op'].partition('.')
    try:
        getattr(getattr(bpy.ops, mod), fn)('EXEC_DEFAULT', True)
    except RuntimeError:
        return
    from . import messages as MSG
    try:
        op.report({'INFO'}, MSG.message(e['done']))
    except Exception:                           # noqa: BLE001 -- an operator that cannot report
        pass


def register():
    from . import say
    say.problem('focus edit', _notice)


def unregister():
    pass                                    # say.unregister forgets the notice with the others
