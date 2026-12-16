"""Internal-line menu commands retain their clicked owner across span selections."""
import copy, inspect, unittest
from types import SimpleNamespace
from unittest.mock import patch
import bpy
import numpy as np
from ac9_cloth_sim import draft_tool as T, spread_ui as U
from ac9_cloth_sim.core import draft as D, spec as S

def fixture():
    sp=S.new_spec('Internal command targets')
    for offset,name in ((0,'A'),(500,'B')):
        D.add_polygon(sp,[[offset,0],[offset+400,0],[offset+400,400],[offset,400]],name=name)
        D.add_internal(sp,name,[[offset+125,y] for y in (0,100,200,300,400)],mirror=False,authored=True)
        D.add_internal(sp,name,[[offset+300,50],[offset+300,350]],mirror=False,authored=True)
    assert not D.problems(sp,['A','B'])
    return sp

COMMANDS={'ac9_cloth_sim.cut_line':U.AC9_OT_SimCutLine,'ac9_cloth_sim.spread':U.AC9_OT_SimSpread,
          'ac9_cloth_sim.parallel_line':T.AC9_OT_SimParallelLine}

class InternalLineCommands(unittest.TestCase):
    def test_authored_span_menu_has_all_whole_line_commands(self):
        sp=fixture()
        for hit in (('iline','A','I1',0),('iline','A','I1',3),('iline','A','I1')):
            rows=[r for r in T.menu_items(sp,hit,'EDIT_PATTERN') if r]
            for name in COMMANDS:
                row=next(r for r in rows if r[1]==name)
                self.assertEqual(row[3],dict(piece='A',line='I1',menu_target=True,_invoke=True))
            self.assertTrue(any(r[2]=='SPLIT' for r in rows))
            self.assertTrue(any(r[2]=='CURVE' for r in rows))

    def test_multiple_span_selections_keep_clicked_line_on_invoke(self):
        sp=fixture()
        selections=[[('A','I1',0)],[('A','I1',0),('A','I1',1)],[('A','I1',0),('A','I1',2)],
                    [('A','I1',i) for i in range(4)],[('A','I1',0),('A','I2',0)],[('A','I1',0),('B','I1',0)]]
        for selection in selections:
            with self.subTest(selection=selection),patch.object(T,'_companion_scope'),patch('ac9_cloth_sim.tool_tab.publish'):
                for i,(piece,line,span) in enumerate(selection):T.select_span(bpy.context,sp,piece,line,span,extend=bool(i))
                before=list(T._span_sel)
                for piece,line in (selection[0][:2],selection[-1][:2],('B','I2')):
                    rows=T.menu_items(sp,('iline',piece,line,0),'EDIT_PATTERN')
                    for row in (r for r in rows if r and r[1] in COMMANDS):
                        chosen=[];reports=[]
                        op=SimpleNamespace(piece=row[3]['piece'],line=row[3]['line'],menu_target=True,edges='E1',
                                           report=lambda *a:reports.append(a),execute=lambda ctx:chosen.append((piece,line)) or {'FINISHED'})
                        def opened(operator,context):chosen.append((operator.piece,operator.line));return {'FINISHED'}
                        with patch.object(T.AC9_OT_SimPatternDrag,'poll',return_value=True),patch.object(T.store,'get',return_value=(sp,{})),patch.object(T,'pick',side_effect=AssertionError('must not re-hit')),patch.object(T,'parameter_open',side_effect=opened):
                            self.assertEqual(inspect.unwrap(COMMANDS[row[1]].invoke)(op,bpy.context,SimpleNamespace()),{'FINISHED'},(row[1],piece,line,reports))
                        self.assertEqual(chosen,[(piece,line)]);self.assertEqual(T._span_sel,before)

    def test_missing_menu_target_refuses_without_fallback(self):
        sp=fixture();before=copy.deepcopy(sp)
        for cls in COMMANDS.values():
            reports=[];op=SimpleNamespace(piece='A',line='missing',menu_target=True,edges='',report=lambda *a:reports.append(a))
            with patch.object(T.AC9_OT_SimPatternDrag,'poll',return_value=True),patch.object(T.store,'get',return_value=(sp,{})),patch.object(T,'pick',side_effect=AssertionError('must not fall back')),patch.object(T,'parameter_open',side_effect=AssertionError('must refuse')):
                self.assertEqual(inspect.unwrap(cls.invoke)(op,bpy.context,SimpleNamespace()),{'CANCELLED'})
            self.assertTrue(reports);self.assertEqual(sp,before)

    def test_cut_discards_missing_spans_but_keeps_other_piece_selection(self):
        from ac9_cloth_sim.core import cut as C
        sp=fixture()
        with patch.object(T,'_companion_scope'),patch('ac9_cloth_sim.tool_tab.publish'):
            for i,(nm,lid,j) in enumerate([('A','I1',0),('A','I1',2),('B','I1',0)]):
                T.select_span(bpy.context,sp,nm,lid,j,extend=bool(i))
        C.cut(sp,'A','I1',twins=False)
        # A saved stale selection must also be safe before its next commit.
        self.assertTrue(all(row[1]=='B' for row in T.picked_lines(sp) if row[0]=='ipoint'))
        T.prune_span_selection(sp)
        self.assertEqual(T._span_sel,[('B','I1',0)])

    def test_removed_vertex_selection_is_safe_for_draw_and_undo(self):
        from ac9_cloth_sim.core import cut as C
        sp=fixture();old=copy.deepcopy(sp)
        with patch.object(T,'_psel',[('A','I1',1),('B','I1',1)]),patch.object(T,'_span_sel',[('A','I1',0),('B','I1',0)]):
            C.cut(sp,'A','I1',twins=False)
            self.assertEqual(T.valid_point_selection(sp),[('B','I1',1)])
            self.assertEqual(T.valid_span_selection(sp),[('B','I1',0)])
            # Read paths must not discard valid references of a different undo snapshot.
            self.assertEqual(len(T.valid_point_selection(old)),2)
            self.assertEqual(len(T.valid_span_selection(old)),2)
            with patch.object(T.store,'get',return_value=(sp,{})),patch.object(T.VV,'pattern_names',return_value={'A','B'}),patch.object(T.PV,'layout_matrix',return_value=__import__('numpy').eye(4)),patch.object(T,'shown_handles',return_value=[]):
                T._draw_shown_handles(SimpleNamespace())
            T.prune_span_selection(sp)
            self.assertEqual(T._psel,[('B','I1',1)])

    def test_pair_restore_rows_keep_both_explicit_directions(self):
        sp=fixture()
        sp['pairs']=[['A','B']]
        for tool in ('EDIT_PATTERN','TRANSFORM_PATTERN'):
            rows=[r for r in T.menu_items(sp,('piece','A'),tool)
                  if r and r[1]=='ac9_cloth_sim.restore_pair']
            self.assertEqual([(r[3]['source'],r[3]['other']) for r in rows],[('A','B'),('B','A')])
            self.assertTrue(all(r[3]['_invoke'] for r in rows))

    def test_whole_tool_and_endpoints_do_not_offer_invalid_commands(self):
        sp=fixture()
        rows=T.menu_items(sp,('iline','A','I1'),'TRANSFORM_PATTERN')
        self.assertFalse(any(r and r[1] in COMMANDS for r in rows))
        rows=T.menu_items(sp,('iend','A','I1','start'),'EDIT_PATTERN')
        self.assertFalse(any(r and r[2]=='REMOVE' for r in rows))
        D.add_internal(sp,'A',[[20,20],[60,20],[60,60],[20,20]],closed=True,mirror=False,authored=True)
        rows=T.menu_items(sp,('iline','A','I3',0),'EDIT_PATTERN')
        self.assertFalse(any(r and r[1] in COMMANDS for r in rows))



class ToolTabMatchesMenu(unittest.TestCase):
    """The Tool tab's Actions of an internal line and an edge are their right-click rows (user 2026-11-29: Parallel Line
    was missing, and an internal line had no Add Point / Curve where an edge had)."""

    def _rows(self, sp, hits):
        with patch.object(T, '_span_sel', []), patch.object(T, 'selected_edges', return_value=[]):
            return [r for r in T.panel_rows(sp, hits, can_run=lambda op: True) if r]

    def _run(self, sp, row):
        import json
        from ac9_cloth_sim.core import iline as IL
        out = {}
        op = SimpleNamespace(action=row[2], target=row[3]['target'], report=lambda *a: None)
        with patch.object(T.store, 'get', return_value=(sp, {})), \
                patch.object(T, 'commit', side_effect=lambda c, s, ch, old_spec=None: out.update(spec=s)), \
                patch.object(T, 'mouse_mm', side_effect=AssertionError('must not read the cursor')):
            self.assertEqual(inspect.unwrap(T.AC9_OT_SimPatternEdit.invoke)(op, bpy.context, SimpleNamespace()),
                             {'FINISHED'})
        return out['spec'], json.loads(row[3]['target'])

    def test_internal_line_has_the_menu_rows(self):
        from ac9_cloth_sim.core import iline as IL
        sp = fixture()
        labels = [r[0] for r in self._rows(sp, [('iline', 'A', 'I1')])]
        for want in ("Cut Along Line", "Slash and Spread", "Parallel Line", "Add Point at Middle", "Curve"):
            self.assertIn(want, labels)
        # one span: a point at its middle, and Curve bends that span
        rows = self._rows(sp, [('iline', 'A', 'I2')])
        split = next(r for r in rows if r[2] == 'SPLIT')
        new, t = self._run(sp, split)
        self.assertEqual(len(IL.shape(D.internal(D.piece(new, 'A'), 'I2'))[0]), 3)
        self.assertAlmostEqual(t[4], 200.0, places=3)
        curve = next(r for r in rows if r[2] == 'CURVE')
        new, t = self._run(sp, curve)
        self.assertEqual(t[5], 0)
        self.assertIsNotNone(IL.shape(D.internal(D.piece(new, 'A'), 'I2'))[1][0])
        # several spans and none picked: Curve bends them all, a second time straightens them all
        curve = next(r for r in self._rows(sp, [('iline', 'A', 'I1')]) if r[2] == 'CURVE')
        new, t = self._run(sp, curve)
        self.assertEqual(t[5], -1)
        C = IL.shape(D.internal(D.piece(new, 'A'), 'I1'))[1]
        self.assertTrue(C and all(c is not None for c in C))
        again, _ = self._run(new, next(r for r in self._rows(new, [('iline', 'A', 'I1')]) if r[2] == 'CURVE'))
        self.assertTrue(all(c is None for c in IL.shape(D.internal(D.piece(again, 'A'), 'I1'))[1]))

    def test_edge_has_parallel_line_and_dart(self):
        sp = fixture()
        eid = D.piece(sp, 'A')['edges'][0]['id']
        rows = self._rows(sp, [('edge', 'A', eid)])
        par = next(r for r in rows if r[1] == 'ac9_cloth_sim.parallel_line')
        self.assertEqual((par[3]['piece'], par[3]['edges'], par[3]['line'], par[3]['menu_target']), ('A', eid, '', True))
        dart = next(r for r in rows if r[1] == 'ac9_cloth_sim.add_dart')
        self.assertEqual((dart[0], dart[3]['edge'], dart[3]['t']), ("Add Dart at Middle", eid, 0.5))
        opened = []
        op = SimpleNamespace(piece='A', line='', edges=eid, menu_target=True, report=lambda *a: None)
        with patch.object(T.store, 'get', return_value=(sp, {})), \
                patch.object(T, 'pick', side_effect=AssertionError('must not read the cursor')), \
                patch.object(T, 'parameter_open', side_effect=lambda o, c: opened.append((o.piece, o.edges, o.line)) or {'FINISHED'}):
            inspect.unwrap(T.AC9_OT_SimParallelLine.invoke)(op, bpy.context, SimpleNamespace())
        self.assertEqual(opened, [('A', eid, '')])

    def test_seam_rows_grouped(self):
        rows = T._MENU_ITEMS['seam']
        groups, cur = [], []
        for r in rows + [None]:
            if r is None:
                groups.append([x[0] for x in cur]); cur = []
            else:
                cur.append(r)
        self.assertEqual(groups[0], ["Reverse Direction"])
        self.assertEqual(groups[1], ["Match Length A", "Match Length B"])
        self.assertEqual(groups[-1], ["Turn Off", "Delete"])


class EditDeletesWholeLineAndPickedPoints(unittest.TestCase):
    """Edit Pieces (user 2026-12-08): the right-click on a line's point, end or span deletes the line whole; X on
    several picked corners and line points removes them all at once."""

    def test_edit_menu_has_the_whole_line_row(self):
        sp = fixture()
        for hit in (('iend', 'A', 'I1', 'start'), ('inode', 'A', 'I1', 2), ('iline', 'A', 'I1', 1)):
            rows = [r for r in T.menu_items(sp, hit, 'EDIT_PATTERN') if r]
            self.assertIn(("Delete Whole Line", 'ac9_cloth_sim.delete_internal_line', '', dict(piece='A', line='I1')),
                          rows, hit)
        # Whole Pieces keeps its own Delete (the picked lines together)
        rows = [r for r in T.menu_items(sp, ('iline', 'A', 'I1'), 'TRANSFORM_PATTERN') if r]
        self.assertFalse(any(r[1] == 'ac9_cloth_sim.delete_internal_line' for r in rows))

    def test_whole_line_row_deletes_the_named_line_in_edit(self):
        sp = fixture()
        out = {}
        op = SimpleNamespace(piece='A', line='I1', report=lambda *a: None)
        with patch.object(T.store, 'get', return_value=(sp, {})),                 patch.object(T.VV, 'pattern_names', return_value={'A', 'B'}),                 patch.object(T, 'commit', side_effect=lambda c, s, ch, old_spec=None: out.update(spec=s, ch=ch)):
            self.assertEqual(inspect.unwrap(T.AC9_OT_SimDeleteInternalLine.execute)(op, bpy.context), {'FINISHED'})
        self.assertEqual([it['id'] for it in D.piece(out['spec'], 'A')['internals']], ['I2'])
        self.assertEqual(out['ch'], ['A'])
        self.assertEqual(len(D.piece(sp, 'A')['internals']), 2)                 # the stored pattern untouched
        op = SimpleNamespace(piece='A', line='I9', report=lambda *a: None)
        with patch.object(T.store, 'get', return_value=(sp, {})):
            self.assertEqual(inspect.unwrap(T.AC9_OT_SimDeleteInternalLine.execute)(op, bpy.context), {'CANCELLED'})

    def hexagon(self):
        sp = S.new_spec('Picked points')
        D.add_polygon(sp, [[0, 0], [200, 0], [300, 100], [200, 200], [0, 200], [-100, 100]], name='A')
        D.add_internal(sp, 'A', [[0, 100], [50, 100], [100, 100], [150, 100], [200, 100]], mirror=False, authored=True)
        assert not D.problems(sp, ['A'])
        return sp

    def test_remove_points_takes_every_picked_point(self):
        from ac9_cloth_sim.core import iline as IL
        sp = self.hexagon()
        pc = D.piece(sp, 'A')
        corners = [('A', pc['edges'][2]['id']), ('A', pc['edges'][5]['id'])]
        points = [('A', 'I1', 1), ('A', 'I1', 3)]
        ch, n, left = T.remove_points(sp, corners, points)
        self.assertEqual((ch, n, left), (['A'], 4, 0))
        pc = D.piece(sp, 'A')
        self.assertEqual(len(pc['edges']), 4)
        self.assertEqual(IL.shape(D.internal(pc, 'I1'))[0].tolist(), [[0, 100], [100, 100], [200, 100]])
        self.assertFalse(D.problems(sp, ['A']))

    def test_remove_points_finds_a_point_moved_by_a_copy_and_tells_one_left(self):
        """A mirror line is copied again after each removal (stored to 1e-4 mm): a picked point moved that little is
        still found; one moved further is kept and counted, not skipped silently."""
        from ac9_cloth_sim.core import iline as IL
        real = IL.delete_node
        for shift, want in ((5e-4, (2, 0)), (0.1, (1, 1))):
            sp = self.hexagon()

            def moved(spec, name, lid, i, shift=shift):
                ch = real(spec, name, lid, i)
                it = D.internal(D.piece(spec, name), lid)
                N, C, _, _ = IL.shape(it)
                IL.set_shape(it, np.asarray(N, float) + [0.0, shift], C)
                return ch
            with patch.object(IL, 'delete_node', side_effect=moved):
                _, n, left = T.remove_points(sp, [], [('A', 'I1', 1), ('A', 'I1', 3)])
            self.assertEqual((n, left), want, shift)

    def test_remove_points_refuses_a_piece_left_with_two_corners(self):
        sp = self.hexagon()
        pc = D.piece(sp, 'A')
        with self.assertRaises(ValueError):
            T.remove_points(sp, [('A', e['id']) for e in pc['edges'][:4]], [])

    def test_x_with_points_picked_removes_them_in_one_step(self):
        sp = self.hexagon()
        pc = D.piece(sp, 'A')
        out, said = {}, []
        op = SimpleNamespace(report=lambda kind, m: said.append(str(m)))
        with patch.object(T, '_csel', [('A', pc['edges'][1]['id']), ('A', pc['edges'][4]['id'])]),                 patch.object(T, '_psel', [('A', 'I1', 2)]), patch.object(T.store, 'get', return_value=(sp, {})),                 patch.object(T, 'select_corner'), patch.object(T, 'select_ipoint'),                 patch.object(T, 'commit', side_effect=lambda c, s, ch, old_spec=None: out.update(spec=s) or ''):
            self.assertEqual(T._remove_picked(op, bpy.context), {'FINISHED'})
        self.assertEqual(len(D.piece(out['spec'], 'A')['edges']), 4)
        self.assertEqual(len(D.piece(sp, 'A')['edges']), 6)                    # worked on a copy


class EditXOnLineEnds(unittest.TestCase):
    """Edit Pieces' X on an internal line's end removes that point, as on any other point of the line (user
    2026-12-08: one way for X on a line's points); a line of 2 points refuses and points at the right-click's
    Delete Whole Line, and X on a span never deletes the line."""

    def _x(self, sp, hit):
        import json
        out, said = {}, []
        op = SimpleNamespace(action='REMOVE', target=json.dumps(list(hit)), report=lambda kind, m: said.append(m))
        with patch.object(T.store, 'get', return_value=(sp, {})), patch.object(T, 'tool_mode', return_value='EDIT'),                 patch.object(T, 'commit', side_effect=lambda c, s, ch, old_spec=None: out.update(spec=s, ch=ch)):
            got = inspect.unwrap(T.AC9_OT_SimPatternEdit.invoke)(op, bpy.context, SimpleNamespace())
        return got, out, said

    def test_x_on_an_end_removes_that_point(self):
        from ac9_cloth_sim.core import iline as IL
        for end, want in (('start', [[125, 100], [125, 200], [125, 300], [125, 400]]),
                          ('end', [[125, 0], [125, 100], [125, 200], [125, 300]])):
            sp = fixture()
            got, out, _ = self._x(sp, ('iend', 'A', 'I1', end))
            self.assertEqual(got, {'FINISHED'}, end)
            self.assertEqual(IL.shape(D.internal(D.piece(out['spec'], 'A'), 'I1'))[0].tolist(), want)
            self.assertEqual(len(IL.shape(D.internal(D.piece(sp, 'A'), 'I1'))[0]), 5)   # worked on a copy

    def test_seam_along_the_line_follows_the_shorter_line(self):
        sp = fixture()
        eid = D.piece(sp, 'B')['edges'][0]['id']
        sp['seams'] = [dict(id='S1', a=dict(piece='A', line='I1', **{'from': 0., 'to': 1.}),
                            b=dict(piece='B', **{'from': [eid, 0.], 'to': [eid, 1.]}))]
        self.assertFalse(D.problems(sp, ['A', 'B']))
        got, out, _ = self._x(sp, ('iend', 'A', 'I1', 'end'))
        self.assertEqual(got, {'FINISHED'})
        self.assertEqual([sm['id'] for sm in out['spec']['seams']], ['S1'])
        self.assertAlmostEqual(S.side_length(out['spec'], out['spec']['seams'][0]['a']), 300.0, places=3)
        self.assertFalse(D.problems(out['spec'], ['A', 'B']))

    def test_two_point_line_refuses_pointing_at_the_right_click(self):
        sp = fixture()
        got, out, said = self._x(sp, ('iend', 'A', 'I2', 'start'))
        self.assertEqual(got, {'CANCELLED'})
        self.assertFalse(out)
        self.assertIn(S.WHOLE_LINE_NAME, T.MSG.render(said[-1]))

    def test_x_on_a_span_keeps_the_line_and_points_at_the_right_click(self):
        sp = fixture()
        got, out, said = self._x(sp, ('iline', 'A', 'I1', 1))
        self.assertEqual(got, {'CANCELLED'})
        self.assertFalse(out)
        self.assertIn(S.WHOLE_LINE_NAME, T.MSG.render(said[-1]))


if __name__ == '__main__':
    unittest.main()
