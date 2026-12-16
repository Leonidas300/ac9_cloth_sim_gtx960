# SPDX-License-Identifier: GPL-3.0-or-later
"""The table of where each kind of message shows (core/message_policy.py): every kind has a place, the entry
functions exist in say.py, and the generated docs/message_policy.md is current. No Blender."""
import ast
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ac9_cloth_sim.core import message_policy as MP

ROOT = Path(__file__).resolve().parents[1]


class MessagePolicy(unittest.TestCase):
    def test_every_kind_has_a_place(self):
        kinds = [k for k, *_ in MP.KINDS]
        self.assertEqual(len(kinds), len(set(kinds)))
        for k in kinds:
            self.assertTrue(MP.WHERE_JA.get(k) and MP.LABELS.get(k), k)

    def test_the_entries_exist_in_say(self):
        tree = ast.parse((ROOT / 'say.py').read_text(encoding='utf-8'))
        defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
        for f, kind in MP.ENTRIES.items():
            self.assertIn(f, defined)
            self.assertIn(kind, [k for k, *_ in MP.KINDS])

    def test_generated_reference_is_current(self):
        self.assertEqual((ROOT.parent / 'docs/message_policy.md').read_text(encoding='utf-8'), MP.reference())


if __name__ == '__main__':
    unittest.main()
