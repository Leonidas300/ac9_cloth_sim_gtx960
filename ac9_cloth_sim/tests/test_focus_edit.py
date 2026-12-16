# SPDX-License-Identifier: GPL-3.0-or-later
"""The table of the edits one goes into and finishes (core/focus_edit.py; no Blender).

- every operator it names exists in the source once, and its names and sentences are translated;
- focus.py knows how to tell each edit is open;
- no hand-written refusal or red finish button is left beside the table.
"""
import ast
import importlib.util
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('focus_edit_test', ROOT / 'core/focus_edit.py')
FE = importlib.util.module_from_spec(spec)
spec.loader.exec_module(FE)


def _idnames():
    out = []
    for f in ROOT.glob('*.py'):
        out += re.findall(r'bl_idname\s*=\s*["\'](ac9_cloth_sim\.[a-z0-9_]+)["\']', f.read_text(encoding='utf-8'))
    return out


def _ja():
    t = ast.parse((ROOT / 'i18n_ja.py').read_text(encoding='utf-8'))
    keys = set()
    for n in t.body:
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Dict):
            keys |= {k.value for k in n.value.keys if isinstance(k, ast.Constant)}
    return keys


class FocusEdit(unittest.TestCase):
    def test_operators_exist_once(self):
        ids = _idnames()
        for e in FE.ENTRIES:
            for op in (e['finish_op'],) + e['own']:
                self.assertEqual(ids.count(op), 1, op)
            self.assertIn(e['finish_op'], e['own'])
        for op in FE.FREE:
            self.assertEqual(ids.count(op), 1, op)
        self.assertEqual(len(FE.BY_KEY), len(FE.ENTRIES))

    def test_translated(self):
        ja = _ja()
        for text in [FE.BANNER] + [e[k] for e in FE.ENTRIES for k in ('name', 'finish_label', 'done')]:
            self.assertIn(text, ja, text)

    def test_focus_knows_every_edit(self):
        src = (ROOT / 'focus.py').read_text(encoding='utf-8')
        m = re.search(r"OPEN = \{(.*?)\}", src)
        self.assertEqual(set(re.findall(r"'(\w+)':", m.group(1))), set(FE.BY_KEY))

    def test_no_hand_written_refusal_or_finish_button(self):
        for f in ROOT.glob('*.py'):
            s = f.read_text(encoding='utf-8')
            self.assertNotIn('Finish Edit Guides first', s, f.name)
            if f.name == 'focus.py':
                continue
            for e in FE.ENTRIES:
                self.assertIsNone(re.search(r'operator\("%s", text="%s"' % (re.escape(e['finish_op']),
                                                                              re.escape(e['finish_label'])), s), f.name)


if __name__ == '__main__':
    unittest.main()
