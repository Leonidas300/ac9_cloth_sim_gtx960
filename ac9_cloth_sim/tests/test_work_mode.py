# SPDX-License-Identifier: GPL-3.0-or-later
"""Every operator a tool's key calls has a line in work_mode.IN_3D (no Blender: a file scan).

Why (2026-12-11): Edit Guides was added to the tools with an if in each, and some were missed (X did not remove a
guide, the cursor note spoke of the pattern). work_mode answers for every way in, from one place (undo_guard asks it
before each operator's invoke). A new tool key whose operator has no line here fails: say what it does while editing
guides (RUN when nothing changes).

Run: python tests/test_work_mode.py (from the add-on folder; no Blender)."""
import ast
import glob
import os
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def keymap_ops():
    """The ac9_cloth_sim operators in a keymap item ("ac9_cloth_sim.x", {"type": ...}, ...) anywhere in the add-on
    (tools' bl_keymap, the shared keys of core/tool_policy)."""
    out = set()
    for f in glob.glob(os.path.join(HERE, '*.py')) + glob.glob(os.path.join(HERE, 'core', '*.py')):
        tree = ast.parse(open(f, encoding='utf-8').read())
        for node in ast.walk(tree):
            if not (isinstance(node, ast.Tuple) and len(node.elts) >= 2):
                continue
            op, ev = node.elts[0], node.elts[1]
            if (isinstance(op, ast.Constant) and isinstance(op.value, str) and op.value.startswith('ac9_cloth_sim.')
                    and isinstance(ev, ast.Dict)
                    and any(isinstance(k, ast.Constant) and k.value == 'type' for k in ev.keys)):
                out.add(op.value.removeprefix('ac9_cloth_sim.'))
    return out


def in_3d():
    tree = ast.parse(open(os.path.join(HERE, 'work_mode.py'), encoding='utf-8').read())
    for node in tree.body:
        if isinstance(node, ast.Assign) and getattr(node.targets[0], 'id', '') == 'IN_3D':
            return {k.value for k in node.value.keys}
    return set()


class WorkMode(unittest.TestCase):
    def test_every_tool_key_is_answered(self):
        ops = keymap_ops()
        self.assertGreater(len(ops), 15)
        self.assertEqual(sorted(ops - in_3d()), [])


if __name__ == '__main__':
    unittest.main()
