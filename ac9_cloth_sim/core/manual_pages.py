# SPDX-License-Identifier: GPL-3.0-or-later
"""Which manual page each panel opens, and in which language (plain Python; manual_links.py draws the buttons).

The languages come from docs_languages.json, the same table the manual site builds its languages from. A released
add-on keeps the pages it was built with, so a page named here must stay on the site (tests/test_manual_links.py).
"""
import json
import re
from pathlib import Path

SITE = 'https://openfashion-labs.github.io/ac9_cloth_sim/'
LANGUAGES_FILE = Path(__file__).resolve().parent.parent/'docs_languages.json'

# Top panel (class name) -> manual page (path under docs/<language>/, without .md). A panel not listed has no button.
PANEL_PAGES = {
    # the AC9 Cloth Sim tab of the sidebar
    'AC9_PT_SimMain': 'features/setup',
    'AC9_PT_SimBody': 'features/body-and-guides',
    'AC9_PT_SimDraft': 'features/pattern',
    'AC9_PT_SimRoles': 'features/roles',
    'AC9_PT_SimDiagnosis': 'features/diagnosis',
    'AC9_PT_SimLists': 'features/pieces',
    # the Tool tab
    'AC9_PT_ToolRun': 'features/run',
    'AC9_PT_ToolGarment': 'features/run',
    'AC9_PT_ToolPiece': 'features/pieces',
    'AC9_PT_ToolFabric': 'features/fabric',
    'AC9_PT_ToolInterlining': 'features/fabric',
    'AC9_PT_ToolSeam': 'features/seams',
    'AC9_PT_ToolMeasure': 'features/measure',
    'AC9_PT_ToolGuide': 'features/placement',
    'AC9_PT_ToolButton': 'features/pattern',
    'AC9_PT_ToolInternal': 'features/fold-roles',
}

_TABLE = None


def languages():
    global _TABLE
    if _TABLE is None:
        _TABLE = json.loads(LANGUAGES_FILE.read_text(encoding='utf-8'))
    return _TABLE


def site_language(locale, table=None):
    """The manual's language for a Blender locale ('ja_JP', 'zh_HANS', 'fr_FR'): an exact match first, then the
    language part when the rest is a region ('fr' of 'fr_CA'), else the default. A script (zh_HANT, sr_RS@latin) is
    not a region: Traditional Chinese does not go to Simplified."""
    table = table or languages()
    locale = locale or ''
    for row in table['languages']:
        if locale in row['blender']:
            return row['site']
    head, _, rest = locale.partition('_')
    if head and re.fullmatch(r'[A-Z]{2}|\d{3}|', rest):
        for row in table['languages']:
            if any(b.partition('_')[0] == head for b in row['blender']):
                return row['site']
    return table['default']


def page_url(page, locale, table=None):
    """The address of a manual page ('' for the manual's start page) in the language for `locale`."""
    table = table or languages()
    lang = site_language(locale, table)
    prefix = '' if lang == table['default'] else lang + '/'
    return SITE + prefix + (page.strip('/') + '/' if page else '')
