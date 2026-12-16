# SPDX-License-Identifier: GPL-3.0-or-later
"""The catalog of every text the add-on shows: docs/ui_text_catalog.md.

tests/test_i18n_coverage.py already walks every text a user can read (registered labels and tooltips, the shown
literals in the source, every panel drawn over a set of synthetic scenes, every tx()/rpt() looked up while drawing).
The translation ledger keeps only the ones without Japanese; this catalog keeps all of them, one row per English text:
the feature (the file it comes from), the kind (button, tooltip, field, report ...), the English, the Japanese, where
it is used, the date it was first seen, the date it was last confirmed and a mark when it needs a look again.

A row's mark (印):
- 未訳: no Japanese yet
- 新規: not in the catalog at the last run
- 英語変更: a new text that replaces one gone since the last run (the old English is in 前の英語)
- 訳変更: the Japanese changed since the last run
- 場所変更: used in other places than at the last run
- 引き継ぎ: there before the catalog was kept (never confirmed)
A mark clears the confirmation date; whoever reads the row writes the date (and may write メモ) by hand, and the
next run keeps both while the row stays the same (the commit that wrote the date is in git's history of this file;
the commit at a run is not recorded: a confirmation made with the feature's change would record the one before it).
最後に変わった日 is the date the English or the Japanese last changed.
The run writes the file; nothing else is hand-written.
"""
import difflib
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import table_versions as TV                                  # noqa: E402  the version columns, shared with saved names

COLUMNS = ('印', '機能', '種類', '英語', '日本語', '使う場所', '初めて見た日', '最後に変わった日', TV.FIRST, TV.LAST, '確認日',
           '前の英語', 'メモ')
KEEP_BY_HAND = ('確認日', 'メモ')

# kind of a text, by where the tests saw it
KINDS = {
    'label': '画面の文', 'op': 'ボタン名', 'menu': 'ボタン名', 'popover': 'ボタン名', 'prop': '項目名',
    'enum': '選択肢', 'tx': '画面の文', 'rpt': '報告', 'report': '報告', 'message': '報告',
    'message-error': '報告', 'ContractError': '報告', 'MessageError': '報告',
    'poll_message_set': '押せない理由', 'header_text_set': 'ヘッダーの案内', 'status_text_set': 'ステータスの案内',
    'next_step': '次の一手', 'caution': 'できたが注意あり',
    'label text=': '画面の文', 'operator text=': 'ボタン名', 'prop text=': '項目名', 'menu text=': 'ボタン名',
    'popover text=': 'ボタン名', 'operator_menu_enum text=': 'ボタン名', 'description=': 'ツールチップ', '+': '画面の文（つなぎ）',
    'panel': 'パネル名', 'operator': 'ボタン名', 'tool': 'ツール名', 'tooltip': 'ツールチップ',
    'field': '項目名', 'item': '選択肢', 'looked up': '実行時の文', 'unseen': '不明（検査で通らない）',
}

HEAD = """# 画面の文の管理表（自動で作る）

`tests/test_i18n_coverage.py` を回すたびに作り直す表。アドオンが画面に出す文を、訳の有無にかかわらず全部 1 行ずつ持つ
（本人決定 2026-12-01）。未訳だけの一覧は `translation_ledger.md`。

- **印**: 未訳／新規／英語変更（前の英語あり）／訳変更／場所変更／引き継ぎ（表を作る前からある行、まだ誰も確かめていない）。
  印が付くと確認日は空になる。
- **検査の外**: 辞書に訳があり、コードにも英語が残っているのに、試験のどの見方（登録・ソースの表示用の書き方・見本の状態での描画・
  実行時に引いた文）にも出てこなかった行。画面のどこかには出るが、試験が通っていない所（描画の手書き部分・ポップオーバー・
  見本で通らない分岐など）。表には載せるが「画面に出ることを試験で確かめていない」の意味。
- **確認日・メモ**は人（担当の AI）が書く。行が変わらない限り、作り直しても残る。ほかの列は手で書かない。
- どのコミットで確かめたかは、この表の git の履歴で確認日を書き込んだコミットをたどる（そのコミットに、確かめた機能のコードも入っている）。
- **最後に変わった日**: 英語か日本語が最後に変わった日（英語変更は前の英語から続く行として数える）。
- **初めて出た版・最後に変わった版**: 保存名の表と同じ決まり（`tests/table_versions.py`）。新しい行・変わった行は「未公開」、公開の版が
  決まるときに公開の道具が版番号に書き換える。列を足したとき（2026-12-01）は、公開済み 0.5.0 のソースにその英語があれば「0.5.0 以前」、
  無ければ「未公開」、0.5.0 から訳が変わった行は最後に変わった版を「未公開」にした。**次の版で確かめる行＝最後に変わった版が「未公開」の行。**
- **機能**は文が書かれているファイル、**使う場所**はクラス・プロパティ・ファイル。
- 表の外（この表に載らない文）: 状態で変わるツールチップ（`description()` の戻り値）のうち見本の状態で通らない分岐、
  Blender 自身の文、実行ログ（`log()`）と問題の記録（`mark()`、英語のまま）、ソルバーの別プロセスの文。
- **押せない理由**（種類）: ボタンがグレーのとき、ツールチップの下に Blender が「無効: 〈理由〉」と足して出す文（`poll_message_set`）。
  「無効:」は Blender 自身の文で表の外。どのボタンが理由を出す／出さないかは末尾の「部品の一覧」の列「押せない理由」。

"""


class Catalog:
    def __init__(self, path, english_left, fixtures=()):
        self.path = Path(path)
        self.english_left = english_left
        self.fixtures = set(fixtures)
        self.rows = {}                 # English -> {'kinds': set, 'features': set, 'places': set}
        self.parts = {}                # class name -> what the second section shows (generated, nothing by hand)
        self.drawn = {}                # bl_idname or class name -> the panels and menus that drew it
        # the last release's texts ({'texts': [...], 'ja': {en: ja}}), read only when the version columns are first
        # added to a table that has rows: a row then gets the release's version or UNRELEASED from the source itself
        self.baseline = None

    def part(self, cls, **fields):
        """A part with a name (operator, menu, tool, panel): its name, tooltip and where it sits."""
        self.parts.setdefault(cls, {}).update(fields)

    def drawn_in(self, ref, where):
        self.drawn.setdefault(ref, set()).add(where)

    def see(self, en, kind, feature, place):
        if not isinstance(en, str):
            return
        en = ' '.join(en.split())
        if (not en or en in self.fixtures or not re.search(r'[A-Za-z]{2,}', en)
                or re.search(r'[　-ヿ一-鿿]', en)):    # already Japanese: its English is a row
            return
        r = self.rows.setdefault(en, {'kinds': set(), 'features': set(), 'places': set()})
        r['kinds'].add(KINDS.get(kind, kind))
        if feature:
            r['features'].add(feature)
        if place:
            r['places'].add(place)

    # ---- writing
    @staticmethod
    def _cells(line):
        return [c.strip().replace('\\|', '|') for c in re.split(r'(?<!\\)\|', line.strip())[1:-1]]

    @staticmethod
    def _cell(s):
        return ' '.join(str(s).split()).replace('|', '\\|')

    def _old(self):
        """The main table's rows of the last run, read by its own header (an older file had fewer columns)."""
        old, head = {}, None
        if self.path.exists():
            for line in self.path.read_text(encoding='utf-8').splitlines():
                c = self._cells(line) if line.startswith('|') else []
                if not c:
                    continue
                if c[0] in ('印', '種類'):                      # a header: the main table's, or the parts section's
                    head = c if c[0] == '印' else None
                # the |---| line, not a row whose mark is empty (a confirmed row: an empty set is a subset too)
                elif head and len(c) == len(head) and not (c[0] and set(c[0]) <= set('-')):
                    r = dict(zip(head, c))
                    old[r['英語']] = r
        return old

    def _versions(self, en, ja, prev, first_table):
        """(初めて出た版, 最後に変わった版): table_versions' one rule; when the columns are new to a table with rows and
        the last release's texts are given, a row is that release's (or BEFORE_COLUMNS) if the release had the English,
        and its last version is UNRELEASED when the Japanese is not the release's."""
        shown = '' if ja == '（英語のまま）' else ja
        if self.baseline and (prev is None and first_table or prev is not None and not prev.get(TV.FIRST)):
            if en not in self.baseline['texts']:
                return TV.UNRELEASED, TV.UNRELEASED
            same = self.baseline['ja'].get(en, '') == shown
            return TV.BEFORE_COLUMNS, TV.BEFORE_COLUMNS if same else TV.UNRELEASED
        changed = prev is not None and prev.get('日本語', '') != ja
        return TV.carry(prev, changed, first_table=first_table)

    def write(self, ja_of, drop=lambda en: False):
        """ja_of(en) -> the Japanese the dictionary gives ('' when none). drop(en): a filled-in format, not a row."""
        today = time.strftime('%Y-%m-%d')
        old = self._old()
        first = not old
        rows = {en: r for en, r in self.rows.items() if not drop(en)}
        gone = {en: o for en, o in old.items() if en not in rows}
        out = []
        for en, r in rows.items():
            prev = old.get(en)
            ja = ' '.join((ja_of(en) or '').split())          # the form the cell keeps, so a rerun compares alike
            left = not ja and self.english_left and not self.english_left(en)
            if left:
                ja = '（英語のまま）'       # units, keys, the brand, file formats: the same in Japanese
            # every place and feature in full: a cut list hid the fifth place on and marked a reorder as a change
            places = ' / '.join(sorted(r['places'])) or ('（場所不明）' if r.get('unseen') else '')
            row = {'機能': ' / '.join(sorted(r['features'])) or ('（不明）' if r.get('unseen') else ''),
                   '種類': ' / '.join(sorted(r['kinds'])),
                   '英語': en, '日本語': ja, '使う場所': places, '前の英語': '', 'メモ': ''}
            marks = []
            if prev is None:
                best = max(gone, key=lambda g: difflib.SequenceMatcher(None, g, en).ratio(), default=None)
                if first:
                    marks.append('引き継ぎ')
                elif best is not None and difflib.SequenceMatcher(None, best, en).ratio() >= 0.6:
                    marks.append('英語変更')
                    row['前の英語'] = best
                    row['メモ'] = gone[best].get('メモ', '')
                else:
                    marks.append('新規')
                row['初めて見た日'] = gone[best].get('初めて見た日', today) if '英語変更' in marks else today
                row['最後に変わった日'] = today
                row['確認日'] = ''
            else:
                row['初めて見た日'] = prev.get('初めて見た日') or today
                row['最後に変わった日'] = prev.get('最後に変わった日') or row['初めて見た日']
                row['メモ'] = prev.get('メモ', '')
                row['前の英語'] = prev.get('前の英語', '')
                if prev.get('日本語', '') != ja and prev.get('日本語', ''):
                    marks.append('訳変更')
                    row['最後に変わった日'] = today
                # only a new place is worth a look: a place gone or files reordered changes nothing on screen
                if set(places.split(' / ')) - set(prev.get('使う場所', '').split(' / ')):
                    marks.append('場所変更')
                keep = prev.get('印', '')
                # a date written by hand confirms the row: what it carried is done with
                # every mark stays until someone confirms the row, not only until the next run (B2)
                carried = [] if prev.get('確認日') else [m for m in ('引き継ぎ', '新規', '英語変更', '訳変更', '場所変更')
                                                       if m in keep]
                row['確認日'] = '' if marks else prev.get('確認日', '')
                if not row['確認日']:
                    marks = carried + [m for m in marks if m not in carried]
            row[TV.FIRST], row[TV.LAST] = self._versions(en, ja, prev, first)
            if not ja:
                marks.insert(0, '未訳')
            if r.get('unseen'):
                marks.append('検査の外')
            row['印'] = '・'.join(dict.fromkeys(marks))
            out.append(row)
        out.sort(key=lambda r: (r['機能'], r['英語'].lower()))
        n = len(out)
        count = lambda m: sum(m in r['印'] for r in out)
        summary = (f"全 {n} 行・訳あり {n - count('未訳')}・未訳 {count('未訳')}・印あり {sum(bool(r['印']) for r in out)}"
                   f"（引き継ぎ {count('引き継ぎ')}・新規 {count('新規')}・英語変更 {count('英語変更')}・"
                   f"訳変更 {count('訳変更')}・場所変更 {count('場所変更')}）・確認済み {sum(bool(r['確認日']) for r in out)}"
                   f"・検査の外 {count('検査の外')}"
                   f"・最後に変わった版が{TV.UNRELEASED} {sum(r[TV.LAST] == TV.UNRELEASED for r in out)}")
        lines = [HEAD + summary, '', '| ' + ' | '.join(COLUMNS) + ' |', '|' + '---|' * len(COLUMNS)]
        lines += ['| ' + ' | '.join(self._cell(r[k]) for k in COLUMNS) + ' |' for r in out]
        part_lines, unplaced = self._parts_section(ja_of, {r['英語']: r for r in out})
        text = '\n'.join(lines + part_lines) + '\n'
        stale = not self.path.exists() or self.path.read_text(encoding='utf-8') != text
        # AC9_CATALOG_OUT: a run that must not touch the checkout (the autotest checks that the source stays fixed)
        # writes the new table there instead; 'stale' says the checked-in table is behind the code
        out_dir = os.environ.get('AC9_CATALOG_OUT')
        target = Path(out_dir) / self.path.name if out_dir else self.path
        if out_dir:
            target.parent.mkdir(parents=True, exist_ok=True)
        if stale or out_dir:
            target.write_text(text, encoding='utf-8', newline='\n')
        return {'stale': stale, 'rows': n, 'untranslated': count('未訳'), 'marked': sum(bool(r['印']) for r in out),
                'parts': sum(bool(p.get('kind')) for p in self.parts.values()), 'parts_not_drawn': unplaced}

    # ---- the second section: one row per part with a name (read only, made from the run)
    PART_COLUMNS = ('種類', 'クラス', '名前（英 → 日）', 'ツールチップ（英 → 日）', '押せない理由', '出る場所', '機能',
                    '印', '確認日')
    PART_KINDS = {'panel': 'パネル', 'menu': 'メニュー', 'tool': 'ツール', 'operator': 'ボタン'}

    NO_POLL, SILENT, INTERNAL = 'poll なし', 'poll あり・理由なし', '［内部用］'

    def _reason(self, p, pair):
        """The 押せない理由 cell of a part: only a button or tool can be gray."""
        if p.get('kind') not in ('operator', 'tool'):
            return ''
        if p.get('internal'):
            return self.INTERNAL
        texts, dyn = p.get('poll_texts') or [], p.get('poll_dynamic') or []
        if not (texts or dyn):
            return self.SILENT if p.get('has_poll') else self.NO_POLL
        out = [f"理由 {len(texts)}: " + ' ／ '.join(pair(t, 50) for t in texts)] if texts else []
        out += [f"［状態で決まる: {d}］" for d in dyn]
        return ' '.join(out)

    def _parts_section(self, ja_of, table):
        """table: English -> the main table's row. A part's mark and date are its name's and tooltip's, read from
        there (the older date; empty while either is unconfirmed): the dates are kept in one place only."""
        def state(*texts):
            rs = [table.get(' '.join((t or '').split())) for t in texts if t]
            rs = [r for r in rs if r]
            marks = '・'.join(dict.fromkeys(m for r in rs for m in r['印'].split('・') if m))
            dates = [r['確認日'] for r in rs]
            return marks, (min(dates) if dates and all(dates) else '')
        def pair(en, cut=0):
            en = ' '.join((en or '').split())
            if not en:
                return ''
            ja = ' '.join((ja_of(en) or '').split())
            if cut:
                en, ja = (s if len(s) <= cut else s[:cut] + '…' for s in (en, ja))
            return f"{en} → {ja}" if ja and ja != en else en
        parts = {c: p for c, p in self.parts.items() if p.get('kind')}     # a poll count alone is no part
        label = {c: p.get('name') or c for c, p in parts.items()}
        rows, unplaced = [], 0
        for c, p in parts.items():
            kind = p.get('kind', '')
            if kind == 'panel':
                where = '・'.join(x for x in (p.get('space', ''), p.get('category', '')) if x)
                if p.get('parent'):
                    where += f" ＞ {label.get(p['parent'], p['parent'])}"
            elif kind == 'tool':
                where = '・'.join(x for x in (p.get('space', ''), p.get('mode', '')) if x)
            else:
                at = self.drawn.get(p.get('idname') or '', set()) | self.drawn.get(c, set())
                where = ' / '.join(sorted(label.get(a, a) for a in at))
                if not where:
                    unplaced += 1
                    where = '（見本の描画では出ない：キー・ツールの中・状態で出る所など）'
            tip = pair(p.get('tip', ''), 60)
            if p.get('internal'):           # INTERNAL: never a button, its tooltip never shown (the table leaves it out)
                tip = '［内部用：ツールチップは出ない］'
            elif p.get('dynamic_tip'):
                tip = (tip + ' ' if tip else '') + '［状態で変わる］'
            marks, date = state(p.get('name', ''), '' if p.get('internal') else p.get('tip', ''))
            rows.append({'種類': self.PART_KINDS.get(kind, kind), 'クラス': c, '名前（英 → 日）': pair(p.get('name', '')),
                         'ツールチップ（英 → 日）': tip, '押せない理由': self._reason(p, pair),
                         '出る場所': where, '機能': p.get('feature', ''), '印': marks, '確認日': date})
        order = list(self.PART_KINDS.values())
        buttons = [r for r in rows if r['種類'] in ('ボタン', 'ツール')]
        polled = [r for r in buttons if r['押せない理由'] not in (self.NO_POLL, self.INTERNAL)]
        silent = sum(r['押せない理由'] == self.SILENT for r in polled)
        rows.sort(key=lambda r: (order.index(r['種類']) if r['種類'] in order else 9, r['機能'], r['クラス']))
        out = ['', '## 部品の一覧（自動で作る・読むだけ）', '',
               '名前を持つ部品（パネル・メニュー・ツール・ボタン）ごとに、名前とツールチップと出る場所を並べた見方。'
               '訳と確認日の正本は上の表で、ここは手で書かない。「出る場所」はパネルの置き場（タブ ＞ 親パネル）、'
               'ボタン・メニューは見本の状態で描いたときにそれを描いたパネル・メニュー。押せない理由はクラスの中の '
               '（ボタン・ツールだけ）: グレーで押せないときツールチップの下に足される理由（`poll_message_set`）。'
               f'「{self.NO_POLL}」はいつも押せる、「{self.SILENT}」はグレーになっても理由が出ない、'
               '「理由 N: …」は出す理由の英語（N 通り、上の表に種類「押せない理由」の行）、'
               '「［状態で決まる: …］」はその関数が作る文。描画側の `enabled = False` で灰色にするボタンは数えていない（表の外）。'
               '印と確認日は、名前とツールチップの行（上の表）から引いたもの'
               '（確認日は古いほう、どちらかが未確認なら空）。', '',
               f"部品 {len(rows)}・見本の描画では出ないボタン／メニュー {unplaced}・"
               f"押せない時があるボタン {len(polled)}（理由を出す {len(polled) - silent}・出さない {silent}）", '',
               '| ' + ' | '.join(self.PART_COLUMNS) + ' |', '|' + '---|' * len(self.PART_COLUMNS)]
        out += ['| ' + ' | '.join(self._cell(r[k]) for k in self.PART_COLUMNS) + ' |' for r in rows]
        return out, unplaced


def code_literals(root):
    """Every string literal in the package's code and data (tests and the dictionary left out): text -> files."""
    import ast
    import json
    out = {}
    for p in sorted(Path(root).rglob('*')):
        rel = p.relative_to(root).as_posix()
        if rel.startswith(('tests/', 'docs/')) or p.name == 'i18n_ja.py' or p.suffix not in ('.py', '.json'):
            continue
        try:
            text = p.read_text(encoding='utf-8')
            if p.suffix == '.py':
                vals = [n.value for n in ast.walk(ast.parse(text)) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
            else:
                vals = []

                def walk(v):
                    if isinstance(v, str):
                        vals.append(v)
                    elif isinstance(v, dict):
                        for x in v.values():
                            walk(x)
                    elif isinstance(v, list):
                        for x in v:
                            walk(x)
                walk(json.loads(text))
        except Exception:                                   # noqa: BLE001 -- a file that does not parse adds nothing
            continue
        for v in vals:
            out.setdefault(' '.join(v.split()), set()).add(rel)
    return out


def add_unseen(catalog, dictionary, root):
    """A text the dictionary translates and the code still holds, though no check above came across it: it is shown
    somewhere the checks do not walk (a draw handler, a popover, a branch the synthetic scenes miss). It is a row too,
    marked so: the table still lists it, and the mark says no check has seen it on screen."""
    lits = code_literals(root)
    n = 0
    for en in dictionary:
        if en in catalog.rows or en not in lits:
            continue
        # no place: the files that hold the same string mostly hold it as an identifier ('flat'), not on screen
        catalog.see(en, 'unseen', '', '')
        key = ' '.join(en.split())
        if key in catalog.rows:                             # see() leaves out a text with no words ('{0} {1:.0f} %')
            catalog.rows[key]['unseen'] = True
            n += 1
    return n


def feature_of(filename, root):
    """The feature of a file: its path in the package ('dress.py', 'core/fabric.py')."""
    try:
        return Path(filename).resolve().relative_to(root).as_posix()
    except (ValueError, OSError, TypeError):
        return ''


def module_feature(module_name, pkg):
    m = sys.modules.get(module_name)
    f = getattr(m, '__file__', None)
    root = Path(sys.modules[pkg].__file__).resolve().parent
    return feature_of(f, root) if f else module_name


def watch_lookups(i18n_module, catalog, root):
    """Record every text tx()/rpt() looks up (found or not), with the file that asked."""
    look = i18n_module._look

    def _look(get, msg):
        try:
            f = sys._getframe(2)
            catalog.see(msg, 'looked up', feature_of(f.f_code.co_filename, root), feature_of(f.f_code.co_filename, root))
        except Exception:                                   # noqa: BLE001 -- the catalog never breaks a draw
            pass
        return look(get, msg)
    i18n_module._look = _look
    return look


if __name__ == '__main__':
    print(__doc__, file=sys.stderr)
    sys.exit(os.EX_USAGE if hasattr(os, 'EX_USAGE') else 2)
