# SPDX-License-Identifier: GPL-3.0-or-later
"""One way for an operator's refusal to reach the person.

Every operator's `report` passes through here (install(), before registration, as undo_guard; Blender's report
is reached through the operator's attribute lookup, the one place a class can change). Two things were lost
before: an operator called from Python (a tool's press starting Place, the X key, the right-click menu) has its ERROR
turned into an exception and its WARNING printed to the console only, so a refused drag did nothing on screen; and a
refusal went only to the status bar, far from where the person was looking. Now:

- a WARNING or ERROR met while answering a press or key in a 3D view (the 3D view and the pattern view) is also
  shown by the cursor for a few seconds when the operator that reported it did not finish (CANCELLED, still running,
  or an exception) (preference "Show Refusals by the Cursor", on by default); "done, but note this" (the operator
  finished) goes to the upper left in orange until the next press (say.show_caution). The operator's own return decides, not the outermost one's: a tool's click returns FINISHED after
  the operator it started refused;
- a WARNING or ERROR from an operator called inside another is reported again by the outer one when it returns, so
  it reaches the status bar too;
- the note by the cursor goes at the next press (any operator answering a click, drag or key) or when the cursor
  moves away (toolbar.moved_away, from the hover); NOTE_SECONDS is only the upper bound;
- every report is kept in RING (the last 200), so a test or a reader can tell what was shown and where.
"""
import collections
import time

import bpy
from . import messages as MSG

SHOWN = frozenset(('ERROR', 'WARNING', 'ERROR_INVALID_INPUT', 'ERROR_INVALID_CONTEXT', 'ERROR_OUT_OF_MEMORY'))
NOTE_SECONDS = 4.0
RING = collections.deque(maxlen=200)
_NOT_INPUT = frozenset(('TIMER', 'TIMER_REPORT', 'NONE'))

_stack = []                 # [op, answering a person's input] of the operators running now, outermost first
_pending = {}               # id(outermost op) -> [(kinds, text)] reported inside it by a nested operator
_held = []                  # RING entries met while answering, waiting for their operator's return
_pointer = {'area': None, 'xy': None}


def cursor_notes_on(context=None):
    from . import dress
    p = dress.addon_prefs(bpy.context)
    return bool(getattr(p, 'cursor_notes', True)) if p is not None else True


def _view_window(context):
    area, region = getattr(context, 'area', None), getattr(context, 'region', None)
    if area is None or getattr(area, 'type', None) != 'VIEW_3D' or region is None or getattr(region, 'type', None) != 'WINDOW':
        return None
    return area


def track(context, event):
    """Where the person is pointing in a 3D view's main region: the place a refusal is shown."""
    area = _view_window(context)
    if area is not None and hasattr(event, 'mouse_region_x'):
        _pointer.update(area=area.as_pointer(), xy=(event.mouse_region_x, event.mouse_region_y))


def _at_cursor(context, text):
    area = _view_window(context)
    if area is None or _pointer['xy'] is None or _pointer['area'] != area.as_pointer():
        return False
    if not cursor_notes_on(context):
        return False
    from . import toolbar as TB
    TB.show_notice(area, _pointer['xy'], text, NOTE_SECONDS)
    return True


def _first_line(text):
    lines = [s.strip() for s in str(text).strip().splitlines() if s.strip()]
    return lines[0] if lines else ''


def _report(self, kinds, message, rep):
    kinds = set(kinds)
    product = message if isinstance(message, MSG.Message) else MSG.product_text(message)
    text = MSG.render(product)
    report_text = MSG.render(product, report=True)
    nested = bool(_stack) and _stack[0][0] is not self
    entry = dict(t=round(time.time(), 3), op=getattr(self, 'bl_idname', type(self).__name__), kinds=sorted(kinds),
                 text=text, nested=nested, cursor=False)
    if kinds & SHOWN:
        if bool(_stack) and _stack[0][1]:
            entry.update(frame=id(self), decided=None)   # shown or not when this operator returns (_decide)
            _held.append(entry)
        if nested:
            _pending.setdefault(id(_stack[0][0]), []).append((sorted(kinds), product))
    RING.append(entry)
    return rep(kinds, report_text)


def _relay(op):
    """The outermost operator says again what the operators it called reported (theirs reached no status bar)."""
    items = _pending.pop(id(op), ())
    seen = set()
    for kinds, product in items:
        text = MSG.render(product)
        if text in seen:
            continue
        seen.add(text)
        try:
            _BASE_GET(op, 'report')(set(kinds), MSG.render(product, report=True))
            RING.append(dict(t=round(time.time(), 3), op=getattr(op, 'bl_idname', type(op).__name__), kinds=kinds,
                             text=text, nested=False, cursor=False, relayed=True))
        except Exception:                               # noqa: BLE001 -- the op may be gone (a cancelled modal)
            pass


def _decide(op, failed):
    for e in _held:
        if e['frame'] == id(op) and e['decided'] is None:
            e['decided'] = 'show' if failed else 'quiet'


def _show_held(context):
    """The outermost operator returned: the last refusal decided 'show' goes by the cursor (once per text); a warning
    of an operator that finished ('quiet': done, with something to know) goes to the upper left in orange
    (say.show_caution, core/message_policy 'done with a caution'; before, it reached the status bar only)."""
    done = [e for e in _held if e['decided'] == 'quiet' and 'WARNING' in e['kinds']]
    if done:
        try:
            from . import say
            for e in done:
                say.show_caution(_first_line(e['text']))
                e['upper_left'] = True
        except Exception as exc:                        # noqa: BLE001 -- a note must never stop the operator
            done[-1]['caution_error'] = repr(exc)
    items = [e for e in _held if e['decided'] == 'show']
    _held.clear()
    if not items:
        return
    e = items[-1]
    try:
        e['cursor'] = _at_cursor(context, _first_line(e['text']))
    except Exception as exc:                            # noqa: BLE001 -- a note must never stop the operator
        e['cursor_error'] = repr(exc)


def _answers(self, event):
    if event is None:
        return True
    kind = getattr(event, 'type', 'NONE')
    if kind not in _NOT_INPUT:
        return True
    # a hold timed by the operator's own window timer answers the press it is holding (the Place tool's press)
    return kind == 'TIMER' and getattr(type(self), 'notice_answers_timer', False)


_PRESSES = frozenset(('PRESS', 'CLICK', 'DOUBLE_CLICK'))


def _a_press(event):
    """A click, the start of a drag or a key: the person has moved on, the note by the cursor goes."""
    return event is not None and getattr(event, 'value', '') in _PRESSES and         getattr(event, 'type', 'NONE') not in _NOT_INPUT and getattr(event, 'type', '') != 'MOUSEMOVE'


def _dismiss():
    try:
        from . import toolbar as TB
        TB.dismiss_note('press')
    except Exception:                                   # noqa: BLE001 -- a note must never stop the operator
        pass
    try:
        from . import say
        say.pressed()                                   # an orange caution at the upper left goes too
    except Exception:                                   # noqa: BLE001
        pass


def _run(fn, self, context, event):
    answering = _answers(self, event)
    if event is not None and answering and getattr(event, 'type', '') != 'TIMER':
        track(context, event)
    if not _stack:
        _held.clear()
        if _a_press(event):
            _dismiss()
    _stack.append((self, answering))
    failed = True
    try:
        r = fn(self, context) if event is None else fn(self, context, event)
        failed = not (isinstance(r, (set, frozenset)) and 'FINISHED' in r)
        return r
    finally:
        _decide(self, failed)
        _stack.pop()
        if not _stack:
            if answering:
                _show_held(bpy.context)
            _held.clear()
            _relay(self)


_BASE_GET = bpy.types.Operator.__getattribute__


def _getattribute(self, name):
    if name == 'report':
        rep = _BASE_GET(self, 'report')
        return lambda kinds, message: _report(self, kinds, message, rep)
    return _BASE_GET(self, name)


def _wrap(fn, name):
    # Blender counts the arguments of execute (2) and invoke / modal (3): no *args
    if name == 'execute':
        def run(self, context):
            return _run(fn, self, context, None)
    else:
        def run(self, context, event):
            return _run(fn, self, context, event)
    run.__name__, run.__qualname__, run.__doc__ = fn.__name__, getattr(fn, '__qualname__', name), fn.__doc__
    run.__wrapped__ = fn
    run._ac9_notice = True
    return run


def install(modules):
    for mod in modules:
        if mod.__name__ == __name__:
            continue
        for cls in list(vars(mod).values()):
            if not (isinstance(cls, type) and cls.__module__ == mod.__name__ and issubclass(cls, bpy.types.Operator)):
                continue
            for name in ('execute', 'invoke', 'modal'):
                fn = getattr(cls, name, None)
                if fn is not None and not getattr(fn, '_ac9_notice', False):
                    setattr(cls, name, _wrap(fn, name))
            # report is Blender's own function: a class attribute named report is never looked up (tried, 2026-11-30),
            # so the operator's attribute lookup hands out a wrapped one (about 8 % slower attribute reads, measured)
            if '__getattribute__' not in vars(cls):
                cls.__getattribute__ = _getattribute


def shown_since(t):
    """Whether a refusal reported at or after t was (or, its operator having refused, will be) shown by the cursor."""
    return any(e.get('cursor') or e.get('decided') == 'show' for e in since(t))


def since(t):
    """The reports made at or after time t (time.time())."""
    return [e for e in RING if e['t'] >= round(t, 3) - 0.001]
