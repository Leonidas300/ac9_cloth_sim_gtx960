# SPDX-License-Identifier: GPL-3.0-or-later
"""A refusal is reported as a WARNING, not as INFO (no Blender: a file scan).

Why: notice.py shows a refusal by the cursor (and in the status bar) only when it is a WARNING or an ERROR. An
operator that refused with INFO ("right-click the line to delete it whole", "nothing picked to delete") put its
reason only in the status bar, far from where the person was looking, while every other refusal was shown by the
cursor. This test finds report({'INFO'}, ...) followed at once by return {'CANCELLED'} or {'RUNNING_MODAL'} (a
refusal inside a running tool). INFO stays right for a report of what was done.

Run: python tests/test_refusal_level.py (from the add-on folder; no Blender)."""
import os
import re
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ('tests', 'solver', '__pycache__', 'LLM', 'docs')
INFO = re.compile(r"\breport\(\s*\{\s*'INFO'\s*\}")
REFUSED = re.compile(r"^return\s*\{\s*'(CANCELLED|RUNNING_MODAL)'\s*\}")


def info_refusals():
    found = []
    for dirpath, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if not fn.endswith('.py'):
                continue
            path = os.path.join(dirpath, fn)
            with open(path, encoding='utf-8') as fh:
                lines = fh.read().split('\n')
            for i, line in enumerate(lines):
                if not INFO.search(line):
                    continue
                depth = line.count('(') - line.count(')')
                j = i + 1
                while depth > 0 and j < len(lines):       # the report's call may go on over several lines
                    depth += lines[j].count('(') - lines[j].count(')')
                    j += 1
                nxt = next((x.strip() for x in lines[j:j + 3] if x.strip()), '')
                if REFUSED.match(nxt):
                    found.append(f"{os.path.relpath(path, HERE)}:{i + 1}")
    return found


class RefusalLevel(unittest.TestCase):
    def test_no_refusal_reported_as_info(self):
        self.assertEqual(info_refusals(), [],
                         "a refusal reported as INFO is not shown by the cursor: report it as a WARNING")


if __name__ == '__main__':
    unittest.main()
