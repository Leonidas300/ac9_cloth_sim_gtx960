# SPDX-License-Identifier: GPL-3.0-or-later
"""Where each kind of message to the person shows: one table, read by say.py (the entry) and by the generated
docs/message_policy.md. Two places are for reading -- a 3D view's upper left (a band under the text) and the note by
the cursor; the status bar at the bottom is a record (it keeps only the last line). The kind of a text in the UI text
catalog comes from the function it is passed to (tests/test_i18n_coverage.py CALLS -> tests/ui_text_catalog.py
KINDS): say.next_step and say.caution give their own kinds. No bpy."""

# kind: (example, where it shows, where else it is kept)
KINDS = (
    ('next step', 'Copy: click in the pattern view to place',
     'upper left of the view that takes the click, white (say.next_step); started in another view: one short line there too',
     'status bar (the key list)'),
    ('drag value', 'Move 12, 3 mm', 'tool header', ''),
    ('tool hint', 'G / R / S', 'tool header (core/tool_policy.py)', ''),
    ('refusal', 'Select a piece first', 'by the cursor (notice.py)', 'status bar, Info'),
    ('done with a caution', 'The copy is left just off its original',
     'upper left, orange (say.caution), until the next press (at most 8 s)', 'status bar, Info (warning)'),
    ('done', 'Copied 1 (A)', 'status bar', 'Info'),
    ('lasting problem', 'Pattern objects do not match: pattern edits are paused',
     'top center, red (say.problem), while it lasts; not tied to a view: both views', 'tool header red line (for now), the panel box'),
    ('progress', 'Simulate', 'Run panel status line; preparing: upper left', ''),
    ('why gray', 'a gray button', 'tooltip', ''),
    ('input', 'a dialog', 'the dialog', ''),
    ('label', 'Hidden in 3D', 'on the thing itself', ''),
)

# the entry functions in say.py and the kind each gives
ENTRIES = {'next_step': 'next step', 'caution': 'done with a caution', 'problem': 'lasting problem'}

LABELS = {
    'next step': '次の一手', 'drag value': 'ドラッグ中の数値', 'tool hint': '道具の待ちの案内', 'refusal': '断り',
    'done with a caution': 'できたが注意あり', 'done': 'できた', 'lasting problem': '続いている困った状態',
    'progress': '長い計算の進み', 'why gray': '押せない理由', 'input': '入力・確認', 'label': '状態のラベル',
}
WHERE_JA = {
    'next step': 'クリックを受けるビューの左上の帯（白）。別のビューで始めたときは、始めたビューにも短い 1 行',
    'drag value': '道具のヘッダー', 'tool hint': '道具のヘッダー（core/tool_policy.py の表）',
    'refusal': 'カーソルの横（notice.py）', 'done with a caution': '左上の帯（オレンジ）。次に何か押すまで（長くて 8 秒）',
    'done': '画面下',
    'lasting problem': 'ビューの上部中央に赤で、続く間ずっと（2 行まで: 何が・どう直す）。型紙の問題は型紙ビュー、服の問題は服のビュー、ビューに結び付かない物は両方',
    'progress': 'Run パネルの状態の行。準備中だけ左上', 'why gray': 'ツールチップ', 'input': '小窓の中',
    'label': 'その物の上',
}
ALSO_JA = {'next step': '画面下（キーの一覧）', 'lasting problem': '道具のヘッダーの赤い行（当面）・パネルの赤い箱', 'refusal': '画面下・Info', 'done with a caution': '画面下・Info（警告）',
           'done': 'Info'}

CAUTION_SECONDS = 8.0

# where say.py draws each kind it carries, and in which color: one line here moves a kind (user 2026-12-10: decide
# after using it a while). upper_left: a band under the text at a view's upper left; top_center: centered at the top
# (the place for what stops or loses work: user 2026-12-10 "it should stand out").
PLACE = {
    'next step': ('upper_left', (1.0, 1.0, 1.0, 1.0)),
    'done with a caution': ('upper_left', (1.0, 0.62, 0.2, 1.0)),
    'lasting problem': ('top_center', (1.0, 0.25, 0.2, 1.0)),
}
PROBLEM_LINES = 2          # a lasting problem says what and how to fix it, in two lines at most


def reference():
    """docs/message_policy.md: generated, never edited by hand."""
    lines = ['# メッセージの出し先', '',
             'この表は `core/message_policy.py` から生成します。手で変更しません。', '',
             '読む所は、2D・3D のどちらのビューも同じ並びの 3 つ: 左上（次の一手・注意）、上部中央の赤（続けると作業が消える・'
             '止まる問題）、カーソルの横（今のクリックへの断り）。ヘッダーはキーとドラッグ中の数値。画面下（ステータスバー）は記録で、'
             '最後の 1 行しか見えないので、そこだけに大事な物を置きません。', '',
             '| 種類 | 例 | 出る所 | 写し |', '|---|---|---|---|']
    for kind, example, _where, _also in KINDS:
        lines.append(f"| {LABELS[kind]} | {example} | {WHERE_JA[kind]} | {ALSO_JA.get(kind, '')} |")
    lines += ['', '入口の関数（`say.py`）と種類:', '']
    lines += [f"- `say.{f}` → {LABELS[k]}" for f, k in ENTRIES.items()]
    return '\n'.join(lines) + '\n'
