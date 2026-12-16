# SPDX-License-Identifier: GPL-3.0-or-later
"""Who does what on the screen: actions on what is selected are the right-click menu's rows, in the Tool tab too.

- The garment's actions with nothing selected (tool_tab.GARMENT_ACTIONS) are rows of the dressed piece's menu
  (draft_tool._MENU_ITEMS['garment']): one English name for each, never a second spelling.
- A selected piece's 3D Placement actions: a placed piece's, a dressed piece's, and for a piece not placed yet while
  others are, Part to Seam only (the Back to rows would act on every placed piece under this piece's heading).
- The Tool tab's rows keep a row that cannot run now (grayed with its reason); the right-click menu leaves it out.
- Part to Seam pressed in the Properties editor picks its targets in this window's 3D view that is not the pattern
  view, and says to start in a 3D View where there is none.

Run: blender -b --factory-startup --python tests/test_panel_roles.py -- <parent of ac9_cloth_sim> [out.json]
"""
import contextlib
import json
import sys
import types
import unittest
from unittest.mock import patch
from pathlib import Path

ARGS = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
sys.path.insert(0, ARGS[0] if ARGS else str(Path(__file__).resolve().parents[2]))

import ac9_cloth_sim                                         # noqa: E402
from ac9_cloth_sim import tool_tab as TT, draft_tool as DT, place_targets as PT, dress as D  # noqa: E402


class GarmentActions(unittest.TestCase):
    def test_rows_of_the_dressed_piece_menu(self):
        menu = {(r[0], r[1]) for r in DT._MENU_ITEMS['garment'] if r is not None}
        menu_ops = {op for _label, op in menu}
        for label, op in TT.GARMENT_ACTIONS:
            self.assertIn(op, menu_ops, op)
            if label is not None:                    # None: the state's name (core.spec.UNPLACE_NAME)
                self.assertIn((label, op), menu, label)

    def test_every_row_is_offered(self):
        # grayed where it cannot run, never left out (user 2026-12-15)
        self.assertEqual(len(TT.garment_action_rows()), len(TT.GARMENT_ACTIONS))


class PieceHits(unittest.TestCase):
    def hits(self, spec, name):
        with patch.object(D, 'garment', return_value=None):
            return TT._piece_hits(spec, name)

    def test_placed_piece(self):
        self.assertEqual(self.hits({'placement': {'A': {}}}, 'A'), [('piece', 'A'), ('placed', 'A', None)])

    def test_piece_not_placed_while_others_are(self):
        self.assertEqual(self.hits({'placement': {'A': {}}}, 'B'), [('piece', 'B'), ('placed', 'B', None)])

    def test_nothing_placed(self):
        self.assertEqual(self.hits({'placement': {}}, 'B'), [('piece', 'B')])
        self.assertEqual(self.hits({}, 'B'), [('piece', 'B')])

    def test_not_placed_shows_part_to_seam_only(self):
        self.assertEqual(TT.UNPLACED_OPS, {'ac9_cloth_sim.move_to_seam'})
        rows = DT.panel_rows({'pieces': []}, [('placed', 'B', None)], can_run=lambda op: True)
        kept = [r for r in rows if r is not None and r[1] in TT.UNPLACED_OPS]
        self.assertEqual([r[1] for r in kept], ['ac9_cloth_sim.move_to_seam'])


class GrayedRows(unittest.TestCase):
    def test_tool_tab_keeps_what_cannot_run(self):
        hit = ('placed', 'A', None)
        everything = DT.panel_rows({'pieces': []}, [hit], can_run=lambda op: True)
        nothing_runs = DT.panel_rows({'pieces': []}, [hit], can_run=lambda op: False)
        self.assertEqual(everything, nothing_runs)
        ops = {r[1] for r in everything if r is not None}
        for op in ('ac9_cloth_sim.move_to_seam', 'ac9_cloth_sim.move_outside', 'ac9_cloth_sim.settle_placed',
                   'ac9_cloth_sim.reset', 'ac9_cloth_sim.reset_placed', 'ac9_cloth_sim.clear_placement',
                   'ac9_cloth_sim.unplace'):
            self.assertIn(op, ops, op)


class _Area:
    def __init__(self, kind, w=100, h=100):
        self.type, self.width, self.height = kind, w, h
        self.regions = [types.SimpleNamespace(type='WINDOW')]
        self.spaces = types.SimpleNamespace(active=types.SimpleNamespace(kind=kind))


class _Context:
    def __init__(self, areas, area):
        self.window = types.SimpleNamespace(screen=types.SimpleNamespace(areas=areas))
        self.area = area

    @contextlib.contextmanager
    def temp_override(self, area=None, region=None, space_data=None, **_):
        old = self.area
        self.area = area if area is not None else old
        try:
            yield self
        finally:
            self.area = old


class PartToSeamFromTheToolTab(unittest.TestCase):
    def setUp(self):
        self.reports = []
        self.op = types.SimpleNamespace(report=lambda kind, text: self.reports.append(text))
        self.pattern = _Area('VIEW_3D', 900, 900)            # the biggest, but the pattern view
        self.model = _Area('VIEW_3D', 400, 400)
        self.props = _Area('PROPERTIES', 200, 600)
        from ac9_cloth_sim import silhouette as SIL
        self.sil = patch.object(SIL, 'pattern_view', side_effect=lambda ctx: ctx.area is self.pattern)
        self.sil.start()
        self.addCleanup(self.sil.stop)

    def test_model_area_skips_the_pattern_view(self):
        ctx = _Context([self.pattern, self.model, self.props], self.props)
        self.assertIs(PT._model_area(ctx)[0], self.model)

    def test_no_model_view_says_where_to_start(self):
        ctx = _Context([self.pattern, self.props], self.props)
        self.assertIsNone(PT._model_area(ctx))
        with patch.object(PT, '_active', None):
            self.assertEqual(PT.invoke(self.op, ctx, None), {'CANCELLED'})
        self.assertEqual(len(self.reports), 1)

    def test_pressed_in_properties_starts_in_the_model_view(self):
        ctx = _Context([self.pattern, self.model, self.props], self.props)
        seen = []
        from ac9_cloth_sim import store

        def stop(context):                                   # the area invoke goes on with, then out
            seen.append(context.area)
            raise RuntimeError('stop here')
        with patch.object(PT, '_active', None), patch.object(store, 'get', side_effect=stop):
            with self.assertRaises(RuntimeError):
                PT.invoke(self.op, ctx, None)
        self.assertEqual(seen, [self.model])
        self.assertIs(ctx.area, self.props)                  # the override ends with the call


if __name__ == '__main__':
    result = unittest.main(argv=[sys.argv[0]], exit=False, verbosity=2).result
    if len(ARGS) > 1:
        Path(ARGS[1]).write_text(json.dumps({'ok': result.wasSuccessful(), 'run': result.testsRun}), encoding='utf-8')
    sys.exit(0 if result.wasSuccessful() else 1)
