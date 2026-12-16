# SPDX-License-Identifier: GPL-3.0-or-later
"""Display-setting names, destinations and consumers; no viewport-local state.

Keep stored property identifiers unchanged. UI entries and the maintained reference
read these records. Tool-specific seam visibility remains in tool_policy.
"""
TITLE = 'Overlays'
MASTER = TITLE
# the eye: one per destination, the pattern's and 3D's (user 2026-11-29, Fable docs/reviews/
# REVIEW_fable_overlay_per_view_gizmo_2026-11-29.md). By what is drawn, not by the view: outside the Work Screen a view
# shows both. show_overlays keeps its name (files) and is 3D's; overlay.master is the one place that reads them.
MASTER_KEYS = {'PATTERN': 'show_overlays_pattern', 'WORLD': 'show_overlays'}
MASTER_NOTES = {'PATTERN': "Draw the add-on's overlays on the pattern (seams, piece colors, names, ...)",
                'WORLD': "Draw the add-on's overlays in 3D (seams, piece colors, guides, ...)"}
MASTER_ENTRANCES = ('ui.draw_overlay_switch', 'ui.AC9_PT_SimOverlays')
SHARED = 'Shared across views of this scene'
BOTH_NOTE = 'Also draws in the other view: the same setting'
OFF = 'Overlays are off'
WORKING = 'Pattern seams stay visible while sewing'
PATTERN_ACTION = 'Use the pattern view to move silhouettes'
DOMAINS = {'PATTERN': 'Pattern', 'WORLD': '3D', 'BOTH': 'Pattern & 3D', 'NONE': ''}
# Operational status, outside the user's decoration switches; no stored property.
PREPARATION_NOTICE = {'domain': 'BOTH', 'follows_master': False, 'color': (0.55, 0.8, 1.0)}


def preparation_notice_in(view):
    return PREPARATION_NOTICE['domain'] in ('BOTH', view)


GROUPS = (('seams', 'Seams'), ('pieces', 'Pieces'), ('measure', 'Measure'),
          ('placement', 'Placement & Silhouettes'), ('diagnosis', None))
# Not Overlays: what the Work Screen's 3D view shows (view_show; user 2026-11-29, DECISIONS
# cloth-sim-3d-show-toggles-garment-term-2026-11-29). In the 3D view's header only, outside the Overlays eye.
SHOW = 'show3d'
SHOW_TITLE = 'Show in 3D'
SHOW_ENTRANCES = ('view_show.AC9_PT_View3DShow', 'view_show.draw_buttons')
# where a setting draws, as icons left of its name: the pattern slot, then the 3D slot (an empty slot keeps the names
# lined up, user 2026-11-29)
DOMAIN_ICONS = {'PATTERN': ('UV', 'BLANK1'), 'WORLD': ('BLANK1', 'VIEW3D'), 'BOTH': ('UV', 'VIEW3D'),
                'NONE': ('BLANK1', 'BLANK1')}


def _entry(key, label, group, domain, *, owner='cloth', parent=None, note='', extra=(), kind='PROP', icon=None):
    base = SHOW_ENTRANCES if group == SHOW else ('ui.AC9_PT_SimOverlays',)
    return dict(key=key, label=label, group=group, domain=domain, owner=owner, icon=icon,
                parent=parent, note=note, entrances=base + extra, kind=kind)


ENTRIES = (
    _entry('show_overlay', 'Seams', 'seams', 'WORLD',
           note='Show seams in 3D; pattern seams are controlled separately'),
    _entry('show_pattern_seams_always', 'Show Seams with Other Tools', 'seams', 'PATTERN',
           note='Show pattern seams for reference with other tools; this does not enable seam editing'),
    _entry('show_lengths', 'Selected Seam Lengths', 'seams', 'PATTERN',
           note='Show the selected seam lengths and their difference on the pattern'),
    _entry('show_notches', 'Notches', 'seams', 'PATTERN',
           note='Show pattern notches and matching lines; the selected seam dots in 3D follow Seams'),
    _entry('show_piece_colors', 'Piece Colors', 'pieces', 'BOTH',
           note='Show piece state colors on the pattern and in 3D; selection highlighting remains visible'),
    _entry('show_fabric_colors', 'Color by Fabric', 'pieces', 'BOTH', parent='show_piece_colors',
           note='Color pieces by fabric while piece colors are enabled; Freeze and Off keep their state colors',
           extra=('ui.draw_fabric_list',)),
    _entry('show_names', 'Piece Names', 'pieces', 'PATTERN', note='Show piece names on the pattern'),
    _entry('show_pattern_grid', 'Grid', 'pieces', 'PATTERN',
           note='Show a grid under the pattern (1 / 10 / 100 mm as you zoom); snapping to it works only while shown',
           extra=('shape_tool.draw_snap_settings',)),
    _entry('show_pins', 'Pins', 'pieces', 'WORLD',
           note='Show the painted pins in 3D while Simulate runs'),
    _entry('show_internal_3d', 'Internal Lines', 'pieces', 'WORLD',
           note='Show internal lines in 3D; selected lines may remain highlighted when this is off'),
    _entry('show_back_hatch', 'Back Hatching', 'pieces', 'WORLD',
           note="Hatch the back of the pieces in 3D in black and white, whatever the fabric's color"),
    _entry('show_body', 'Body & Garment Measurements', 'measure', 'WORLD', owner='measure',
           note='Show body measurement lines and labels, and corresponding garment measurement lines in 3D',
           extra=('measure_tool.AC9_PT_SimMeasure',)),
    _entry('show', 'Measuring Tapes', 'measure', 'BOTH', owner='measure',
           note='Show manual tapes in 3D and measurement lines and values on the pattern',
           extra=('measure_tool.AC9_PT_SimMeasure',)),
    _entry('show_guides', 'Placement Guides', 'placement', 'WORLD',
           note='Show placement guides in 3D'),
    _entry('show_silhouette_avatar', 'Avatar Silhouette', 'placement', 'PATTERN',
           note='Show the avatar silhouette on the pattern'),
    _entry('show_silhouette_collisions', 'Collision Silhouettes', 'placement', 'PATTERN',
           note='Show collision mesh silhouettes on the pattern without changing simulation collisions'),
    _entry('silhouette_position', 'Move Silhouettes', 'placement', 'PATTERN', kind='OPERATOR',
           note='Click on the pattern to move the silhouettes; Esc cancels'),
    _entry('diagnosis_display', 'Diagnosis Display', 'diagnosis', 'MODE',
           note='Problem areas: pattern and 3D; stretch and face side: 3D',
           extra=('ui.AC9_PT_SimDiagnosis',)),
    _entry('show_garment_3d', 'Garment', SHOW, 'WORLD', owner='view', kind='VIEW', icon='MOD_CLOTH',
           note='Show the garments and placed pieces in this 3D view; the simulation, collisions and seams do not change'),
    _entry('show_body_3d', 'Body', SHOW, 'WORLD', owner='view', kind='VIEW', icon='ARMATURE_DATA',
           note='Show the body and the rest of its avatar in 3D; it still collides and is still measured'),
    _entry('show_others_3d', 'Other Objects', SHOW, 'WORLD', owner='view', kind='VIEW', icon='MESH_MONKEY',
           note='Show everything that is not a garment, a piece or the body in 3D (Collision objects, references, '
                'an avatar not set as the Body); a hidden Collision object still collides'),
    _entry('show_garment_wire', 'Garment Wireframe', SHOW, 'WORLD', icon='MESH_ICOSPHERE',
           note="Show the garments' wireframe in 3D: the cloth the simulation moves, before its display thickness"),
    _entry('show_thickness', 'Show Fabric Thickness', SHOW, 'WORLD',
           note='Show garment thickness in 3D independently of Overlays'),
    _entry('thickness_side', 'Direction', SHOW, 'WORLD', parent='show_thickness',
           note='The side on which the existing garment display thickness is added'),
)
BY_KEY = {e['key']: e for e in ENTRIES}
DIAGNOSIS_DOMAINS = {'NONE': 'NONE', 'PROBLEMS': 'BOTH', 'STRETCH': 'WORLD', 'SIDE': 'WORLD'}
DOC_NAMES = {
    'title': tuple(f'docs/{lang}/features/{page}.md' for lang in ('ja','en')
                   for page in ('screen','setup','fabric','placement')),
    'show_body': tuple(f'docs/{lang}/{page}.md' for lang in ('ja','en')
                       for page in ('features/measure','features/screen','first-garment')),
    'show': tuple(f'docs/{lang}/{page}.md' for lang in ('ja','en')
                  for page in ('features/measure','features/screen','first-garment')),
    'show_thickness': tuple(f'docs/{lang}/features/{page}.md' for lang in ('ja','en') for page in ('screen','setup')),
    'show_fabric_colors': tuple(f'docs/{lang}/features/fabric.md' for lang in ('ja','en')),
    'show_pattern_seams_always': tuple(f'docs/{lang}/features/pattern.md' for lang in ('ja','en')),
    'diagnosis_display': tuple(f'docs/{lang}/{page}.md' for lang in ('ja','en')
                              for page in ('features/placement','features/setup','first-garment')),
    'show_silhouette_avatar': ('docs/ja/glossary.md','docs/en/glossary.md'),
    'show_silhouette_collisions': ('docs/ja/glossary.md','docs/en/glossary.md'),
}


def master_key(domain):
    return MASTER_KEYS[domain]


def visible_in(view):
    """The Overlays rows a view's popover lists (user 2026-11-29): the Work Screen's pattern view ('PATTERN') and 3D
    view ('WORLD') their own and those for both; elsewhere (None) every row, as a view there shows both."""
    out = []
    for e in ENTRIES:
        if e['group'] == SHOW:
            continue
        if view is None or e['domain'] in (view, 'BOTH', 'MODE'):
            out.append(e)
    return out


def group_label(group):
    if group == SHOW:
        return SHOW_TITLE
    return label('diagnosis_display') if group=='diagnosis' else dict(GROUPS)[group]


def icons(key, mode='NONE'):
    domain = BY_KEY[key]['domain']
    return DOMAIN_ICONS[DIAGNOSIS_DOMAINS[mode] if domain == 'MODE' else domain]


def label(key):
    return BY_KEY[key]['label']


def note(key):
    return BY_KEY[key]['note']


def destination(key, mode='NONE'):
    domain = BY_KEY[key]['domain']
    return DOMAINS[DIAGNOSIS_DOMAINS[mode] if domain == 'MODE' else domain]


def reference(translate=lambda s: s):
    rows = ['# Display settings / 表示設定', '',
            'Generated from `core/overlay_policy.py`. Do not edit this table by hand.', '',
            'All values are shared by views of the same scene. / 設定値は同じシーンの各画面で共有します。', '',
            '| ID | Group / 区画 | Label / 名前 | Destination / 表示先 | Dependency / 依存 | Entrances / 入口 |',
            '|---|---|---|---|---|---|']
    for d in ('PATTERN', 'WORLD'):
        rows.append(f"| cloth.{MASTER_KEYS[d]} | — | {MASTER} / {translate(MASTER)} | {DOMAINS[d]} | — | {', '.join(MASTER_ENTRANCES)} |")
    for e in ENTRIES:
        domain = ('; '.join(f'{mode}: {destination(e["key"], mode)}' for mode in DIAGNOSIS_DOMAINS if mode!='NONE')
                  if e['domain']=='MODE' else destination(e['key']))
        rows.append(f"| {e['owner']}.{e['key']} | {translate(group_label(e['group']))} | {e['label']} / {translate(e['label'])} | {domain} | {e['parent'] or '—'} | {', '.join(e['entrances'])} |")
    rows += ['', f"{SHOW_TITLE} ({SHOW}) is not Overlays: the 3D view header's own switches, outside the master switch. "
             'Selection highlighting may remain visible with Overlays off.',
             '「3D の表示」は補助表示ではなく、3D ビューのヘッダーの別のスイッチ（主スイッチの外）。選択中の強調表示は残る場合があります。', '',
             "Work Screen: each view's Overlays lists its own rows and those for both (Pattern & 3D); its eye is that "
             "view's master switch. Elsewhere every row and one eye for both.",
             '作業画面: 各ビューのオーバーレイは自分の表示先の行と両方に効く行だけ。目はそのビューの主スイッチ。ほかのワークスペースでは全部の行と、両方を切る目 1 つ。', '']
    rows += ['Preparation status / 準備状態: ' + DOMAINS[PREPARATION_NOTICE['domain']] +
             ' / 型紙・3D。' + (' Follows Overlays. / オーバーレイに従う。' if PREPARATION_NOTICE['follows_master'] else
             ' Independent of Overlays; an operational notice, not a decoration setting. / オーバーレイの目と独立した動作状態の知らせ。'),
             'Initial preparation shows elapsed time before Simulate is pressed; pattern creation and placement remain available. / '
             '初回準備ではシミュレートを押す前から経過時間と型紙作成・配置を続けられる案内を表示。', '']
    return '\n'.join(rows)
