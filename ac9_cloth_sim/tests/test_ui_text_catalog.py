# SPDX-License-Identifier: GPL-3.0-or-later
"""The marks of docs/ui_text_catalog.md (tests/ui_text_catalog.py), without Blender.

A rerun with nothing changed leaves the file as it is; a confirmation date clears 引き継ぎ; a rewritten English text
is 英語変更 with the old English; a changed Japanese is 訳変更 and clears the date; a new text is 新規; a text the
dictionary does not have is 未訳 until it has one; 検査の外 stays while no check sees the text.

Run: python tests/test_ui_text_catalog.py
"""
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ui_text_catalog as C                                  # noqa: E402


def run(path, texts, ja, unseen=()):
    cat = C.Catalog(path, english_left=lambda en: en)
    for en, place in texts:
        cat.see(en, 'label', 'ui.py', place)
    for en in unseen:
        cat.see(en, 'unseen', 'ui.py', 'ui.py')
        cat.rows[en]['unseen'] = True
    cat.write(lambda en: ja.get(en, ''))
    return cat._old()


def confirm(path, en, date='2026-12-01', **cells):
    """Write the confirmation date of a row by hand (and, for a test, any other cell by its column)."""
    lines = path.read_text(encoding='utf-8').splitlines()
    for i, l in enumerate(lines):
        c = C.Catalog._cells(l) if l.startswith('| ') else []
        if len(c) == len(C.COLUMNS) and c[C.COLUMNS.index('英語')] == en:
            c[C.COLUMNS.index('確認日')] = date
            for k, v in cells.items():
                c[C.COLUMNS.index(k)] = v
            lines[i] = '| ' + ' | '.join(C.Catalog._cell(x) for x in c) + ' |'
    path.write_text('\n'.join(lines) + '\n', encoding='utf-8')


class Marks(unittest.TestCase):
    def setUp(self):
        # the autotest sets AC9_CATALOG_OUT for the i18n test; these tests write their own temporary table
        self.out_env = os.environ.pop('AC9_CATALOG_OUT', None)
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / 'ui_text_catalog.md'
        self.texts = [('Add Seam', 'AC9_PT_a'), ('Pick the piece to sew', 'AC9_PT_a')]
        self.ja = {'Add Seam': '縫い目を追加', 'Pick the piece to sew': '縫うピースを選ぶ'}

    def tearDown(self):
        self.dir.cleanup()
        if self.out_env is not None:
            os.environ['AC9_CATALOG_OUT'] = self.out_env

    def test_first_run_is_carried_and_rerun_is_stable(self):
        rows = run(self.path, self.texts, self.ja)
        self.assertEqual({r['印'] for r in rows.values()}, {'引き継ぎ'})
        before = self.path.read_text(encoding='utf-8')
        run(self.path, self.texts, self.ja)
        self.assertEqual(self.path.read_text(encoding='utf-8'), before)

    def test_confirmation_clears_the_mark(self):
        run(self.path, self.texts, self.ja)
        confirm(self.path, 'Add Seam')
        rows = run(self.path, self.texts, self.ja)
        self.assertEqual(rows['Add Seam']['印'], '')
        self.assertEqual(rows['Add Seam']['確認日'], '2026-12-01')
        self.assertEqual(rows['Pick the piece to sew']['印'], '引き継ぎ')
        rows = run(self.path, self.texts, self.ja)          # a confirmed row (empty mark) stays confirmed
        self.assertEqual((rows['Add Seam']['印'], rows['Add Seam']['確認日']), ('', '2026-12-01'))

    def test_rewritten_english_new_text_and_changed_japanese(self):
        run(self.path, self.texts, self.ja)
        confirm(self.path, 'Add Seam')
        confirm(self.path, 'Pick the piece to sew')
        texts = [('Add Seam', 'AC9_PT_a'), ('Pick the pieces to sew', 'AC9_PT_a'), ('Swap Sides', 'AC9_PT_b')]
        ja = dict(self.ja, **{'Add Seam': '縫い目を足す', 'Pick the pieces to sew': '縫うピースを選ぶ'})
        rows = run(self.path, texts, ja)
        self.assertEqual(rows['Pick the pieces to sew']['印'], '英語変更')
        self.assertEqual(rows['Pick the pieces to sew']['前の英語'], 'Pick the piece to sew')
        self.assertEqual(rows['Add Seam']['印'], '訳変更')
        self.assertEqual(rows['Add Seam']['確認日'], '')
        self.assertEqual(rows['Swap Sides']['印'], '未訳・新規')

    def test_marks_stay_until_confirmed(self):
        run(self.path, self.texts, self.ja)
        confirm(self.path, 'Add Seam')
        ja = dict(self.ja, **{'Add Seam': '縫い目を足す'})
        texts = [('Add Seam', 'AC9_PT_a'), ('Pick the piece to sew', 'AC9_PT_b')]
        run(self.path, texts, ja)
        rows = run(self.path, texts, ja)                   # a second run with nothing new: the marks stay
        self.assertEqual(rows['Add Seam']['印'], '訳変更')
        self.assertIn('場所変更', rows['Pick the piece to sew']['印'])
        confirm(self.path, 'Add Seam')
        self.assertEqual(run(self.path, texts, ja)['Add Seam']['印'], '')

    def test_last_change(self):
        run(self.path, self.texts, self.ja)
        confirm(self.path, 'Add Seam', '2026-12-05')
        run(self.path, self.texts, self.ja)
        text = self.path.read_text(encoding='utf-8')
        self.assertIn('| 2026-12-05 |', text)
        today = [r for r in run(self.path, self.texts, self.ja).values()][0]['初めて見た日']
        confirm(self.path, 'Add Seam', '2026-12-05', **{'初めて見た日': '2026-11-01', '最後に変わった日': '2026-11-01'})
        rows = run(self.path, self.texts, self.ja)                            # unchanged: the dates stay
        self.assertEqual((rows['Add Seam']['初めて見た日'], rows['Add Seam']['最後に変わった日']),
                         ('2026-11-01', '2026-11-01'))
        rows = run(self.path, self.texts, dict(self.ja, **{'Add Seam': '縫い目を足す'}))
        self.assertEqual(rows['Add Seam']['初めて見た日'], '2026-11-01')
        self.assertEqual(rows['Add Seam']['最後に変わった日'], today)
        self.assertEqual(rows['Add Seam']['確認日'], '')

    def test_reads_the_older_ten_columns(self):
        old = ['| 印 | 機能 | 種類 | 英語 | 日本語 | 使う場所 | 初めて見た日 | 確認日 | 前の英語 | メモ |', '|---|',
               '|  | ui.py | 画面の文 | Add Seam | 縫い目を追加 | AC9_PT_a | 2026-11-30 | 2026-12-01 |  | a note |']
        self.path.write_text('\n'.join(old) + '\n', encoding='utf-8')
        rows = run(self.path, self.texts[:1], self.ja)
        self.assertEqual(rows['Add Seam']['メモ'], 'a note')
        self.assertEqual(rows['Add Seam']['確認日'], '2026-12-01')
        self.assertEqual(rows['Add Seam']['最後に変わった日'], '2026-11-30')
        self.assertNotIn('確認したコミット', rows['Add Seam'])

    def test_versions(self):
        old = ['| 印 | 機能 | 種類 | 英語 | 日本語 | 使う場所 | 初めて見た日 | 確認日 | 前の英語 | メモ |', '|---|',
               '| 引き継ぎ | ui.py | 画面の文 | Add Seam | 縫い目を追加 | AC9_PT_a | 2026-11-30 |  |  |  |',
               '| 引き継ぎ | ui.py | 画面の文 | Pick the piece to sew | 縫うピースを選ぶ | AC9_PT_a | 2026-11-30 |  |  |  |',
               '| 引き継ぎ | ui.py | 画面の文 | Swap Sides | 左右を入れ替え | AC9_PT_b | 2026-11-30 |  |  |  |']
        self.path.write_text('\n'.join(old) + '\n', encoding='utf-8')
        texts = self.texts + [('Swap Sides', 'AC9_PT_b')]
        ja = dict(self.ja, **{'Swap Sides': '左右を入れ替え'})
        cat = C.Catalog(self.path, english_left=lambda en: en)
        cat.baseline = {'texts': {'Add Seam', 'Pick the piece to sew'}, 'ja': {'Add Seam': '縫い目を追加'}}
        for en, place in texts:
            cat.see(en, 'label', 'ui.py', place)
        cat.write(lambda en: ja.get(en, ''))
        v = {en: (r[C.TV.FIRST], r[C.TV.LAST]) for en, r in cat._old().items()}
        B, U = C.TV.BEFORE_COLUMNS, C.TV.UNRELEASED
        self.assertEqual(v['Add Seam'], (B, B))                       # in the release, the same Japanese
        self.assertEqual(v['Pick the piece to sew'], (B, U))          # in the release, translated since
        self.assertEqual(v['Swap Sides'], (U, U))                     # not in the release
        rows = run(self.path, texts, dict(ja, **{'Add Seam': '縫い目を足す'}), )   # later runs: carry, no baseline
        self.assertEqual((rows['Add Seam'][C.TV.FIRST], rows['Add Seam'][C.TV.LAST]), (B, U))
        self.assertEqual((rows['Swap Sides'][C.TV.FIRST], rows['Swap Sides'][C.TV.LAST]), (U, U))

    def test_out_dir_leaves_the_checkout(self):
        run(self.path, self.texts, self.ja)
        before = self.path.read_text(encoding='utf-8')
        out = Path(self.dir.name) / 'out'
        os.environ['AC9_CATALOG_OUT'] = str(out)
        try:
            cat = C.Catalog(self.path, english_left=lambda en: en)
            for en, place in self.texts + [('Swap Sides', 'AC9_PT_b')]:
                cat.see(en, 'label', 'ui.py', place)
            res = cat.write(lambda en: self.ja.get(en, ''))
        finally:
            del os.environ['AC9_CATALOG_OUT']
        self.assertTrue(res['stale'])
        self.assertEqual(self.path.read_text(encoding='utf-8'), before)
        self.assertIn('Swap Sides', (out / self.path.name).read_text(encoding='utf-8'))

    def test_place_change_and_unseen(self):
        run(self.path, self.texts, self.ja)
        confirm(self.path, 'Add Seam')
        rows = run(self.path, [('Add Seam', 'AC9_PT_b')] + self.texts[1:], self.ja, unseen=['Show the seams'])
        self.assertEqual(rows['Add Seam']['印'], '場所変更')
        self.assertIn('検査の外', rows['Show the seams']['印'])


    def test_gray_button_reasons(self):
        """The parts list says, for each button, whether it can be gray and what it then says: no poll / a poll
        without a reason / its reasons / a reason made at run time / internal (never a button)."""
        cat = C.Catalog(self.path, english_left=lambda en: en)
        cat.see('Pick the piece first', 'poll_message_set', 'ui.py', 'ui.py')
        cases = {'AC9_OT_always': {}, 'AC9_OT_silent': {'has_poll': True},
                 'AC9_OT_why': {'has_poll': True, 'poll_texts': ['Pick the piece first']},
                 'AC9_OT_made': {'has_poll': True, 'poll_dynamic': ['MSG.render']},
                 'AC9_OT_inner': {'has_poll': True, 'internal': True}}
        for c, f in cases.items():
            cat.part(c, kind='operator', name=c[7:], **f)
        cat.write(lambda en: {'Pick the piece first': '先にピースを選ぶ'}.get(en, ''))
        text = self.path.read_text(encoding='utf-8')
        cell = {c: next(C.Catalog._cells(l)[C.Catalog.PART_COLUMNS.index('押せない理由')]
                        for l in text.splitlines() if f'| {c} |' in l) for c in cases}
        self.assertEqual(cell['AC9_OT_always'], C.Catalog.NO_POLL)
        self.assertEqual(cell['AC9_OT_silent'], C.Catalog.SILENT)
        self.assertEqual(cell['AC9_OT_why'], '理由 1: Pick the piece first → 先にピースを選ぶ')
        self.assertEqual(cell['AC9_OT_made'], '［状態で決まる: MSG.render］')
        self.assertEqual(cell['AC9_OT_inner'], C.Catalog.INTERNAL)
        self.assertIn('押せない時があるボタン 3（理由を出す 2・出さない 1）', text)
        self.assertIn('押せない理由', C.Catalog._old(cat)['Pick the piece first']['種類'])


if __name__ == '__main__':
    unittest.main()
