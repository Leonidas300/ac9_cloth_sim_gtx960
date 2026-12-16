"""The keys a tool tells the user about are written in several places: the header hint (core/tool_policy.HEADER_HINTS
and EDIT_HINTS), the tool's tooltip (bl_description) and the Keys list of the Pattern panel (toolbar.KEYS, and
draft_tool.TRANSFORM_KEYS / ALL_KEYS for the two pattern tools). The Keys list is the full one: a key that the header
or the tooltip names has to be in it too, or the user finds the key in one place and not in the other.

The key that starts and stops Simulate is also written in the manual (docs/*/preferences.md); it has to be live_key's default key.

Blender is not needed: the files are read as source. Known gaps are listed in KNOWN_GAPS with the tool; fixing one
changes an English string (a translation), so they are fixed together with the translation of the next version and then
taken out of the list. A new gap fails.
"""
import ast
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_tool_names import TOOL_FILES, _str, _tree, policy_rows  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT.parent / 'docs'
TOKEN = re.compile(r'Shift\+D|Ctrl\+N|Ctrl\+wheel|Ctrl\+K|(?i:right-click|double-click)|Backspace|Enter|Esc|Del\b|F2|Tab\b'
                   r'|Ctrl\b|Alt\b|Shift\b|\b[CGKMNRSWX]\b')
BOTH_PATTERN_TOOLS = {'TRANSFORM_PATTERN': 'TRANSFORM_KEYS', 'EDIT_PATTERN': 'ALL_KEYS'}
HINT_OF = {'MOVE_LEVEL_RING': 'MOVE_LEVEL'}             # a header hint of a tool's sub-state: its tool's Keys list
# (tool, token, where it is named): named in the header or the tooltip, missing from the Keys list (2026-12-01)
KNOWN_GAPS = {
    ('DRAW_PIECE', 'Ctrl', 'tooltip'),
    ('MOVE_LEVEL', 'Shift', 'tooltip'),
    ('PLACE', 'Shift', 'tooltip'),
}


def _assigned(tree, name):
    for n in tree.body:
        if isinstance(n, ast.Assign) and any(getattr(t, 'id', '') == name for t in n.targets):
            return ast.literal_eval(n.value)
    raise AssertionError(f'{name} not found')


def tokens(text):
    return {t.lower() for t in TOKEN.findall((text or '').replace('M:N', ''))}   # 'an M:N seam' names no key


def keys_lists():
    """{tool key: the text of its Keys list}, with the keys every tool shares (core/tool_policy.COMMON_KEYS, shown
    once at the top of the Keys list)"""
    out = dict(_assigned(_tree('toolbar.py'), 'KEYS'))
    draft = _tree('draft_tool.py')
    for key, name in BOTH_PATTERN_TOOLS.items():
        out[key] = '  '.join(f'{a}: {b}' for a, b in _assigned(draft, name))
    common = '  '.join(f'{k}: {what}' for k, what, _, _ in _assigned(_tree('core/tool_policy.py'), 'COMMON_KEYS'))
    return {k: f'{v}  {common}  right-click: the menu' for k, v in out.items()}


def tooltips():
    """{bl_idname: bl_description} of the tools whose description is written as a string"""
    out = {}
    for f in TOOL_FILES:
        tree = _tree(f)
        consts = {t.id: _str(s.value) for s in tree.body if isinstance(s, ast.Assign)
                  for t in s.targets if isinstance(t, ast.Name) and _str(s.value)}
        for n in ast.walk(tree):
            if isinstance(n, ast.ClassDef) and any(getattr(b, 'attr', '') == 'WorkSpaceTool' for b in n.bases):
                vals = {}
                for s in n.body:
                    if isinstance(s, ast.Assign):
                        for t in s.targets:
                            if isinstance(t, ast.Name):
                                try:
                                    vals[t.id] = ast.literal_eval(s.value)
                                except ValueError:
                                    vals[t.id] = consts.get(getattr(s.value, 'id', None))
                if isinstance(vals.get('bl_description'), str):
                    out[vals.get('bl_idname')] = vals['bl_description']
            elif isinstance(n, ast.Call) and getattr(n.func, 'id', '') == '_tool' and len(n.args) >= 3:
                if _str(n.args[2]):
                    out[_str(n.args[0])] = _str(n.args[2])
    return out


def gaps():
    keys = {k: tokens(v) for k, v in keys_lists().items()}
    policy = _tree('core/tool_policy.py')
    found = set()
    for key, hint in _assigned(policy, 'HEADER_HINTS').items():
        tool = HINT_OF.get(key, key)
        found |= {(tool, t, 'header') for t in tokens(hint) - keys[tool]}
    for hint in _assigned(policy, 'EDIT_HINTS').values():
        found |= {('EDIT_PATTERN', t, 'header') for t in tokens(hint) - keys['EDIT_PATTERN']}
    tips = tooltips()
    for key, (ident, _) in policy_rows().items():
        found |= {(key, t, 'tooltip') for t in tokens(tips.get(ident)) - keys[key]}
    return found


class KeyHelpAgrees(unittest.TestCase):
    def test_every_tool_has_a_keys_list(self):
        self.assertEqual(sorted(set(policy_rows()) - set(keys_lists())), [])

    def test_header_and_tooltip_keys_are_in_the_keys_list(self):
        known = {(a, b.lower(), c) for a, b, c in KNOWN_GAPS}
        found = gaps()
        self.assertEqual(sorted(found - known), [], 'a key named in the header or the tooltip is not in the Keys list')
        self.assertEqual(sorted(known - found), [], 'a known gap was fixed: take it out of KNOWN_GAPS')

    def test_manual_names_the_live_key(self):
        if not DOCS.is_dir():
            self.skipTest('docs/ is not in the distributed add-on')
        tree = _tree('live_key.py')
        ret = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == 'play_key')
        key, ctrl, alt = next(ast.literal_eval(r.value) for r in ast.walk(ret) if isinstance(r, ast.Return))
        name = '+'.join([m for m, on in (('Ctrl', ctrl), ('Alt', alt)) if on] + [key.title()])
        for lang in ('ja', 'en'):
            text = (DOCS / lang / 'preferences.md').read_text(encoding='utf-8')
            self.assertTrue(f'**{name}**' in text, f'docs/{lang}/preferences.md does not name the Live key {name}')


if __name__ == '__main__':
    unittest.main()
