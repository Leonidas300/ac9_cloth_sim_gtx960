# SPDX-License-Identifier: GPL-3.0-or-later
"""Text for the person goes through one entry per kind (core/message_policy.py, say.py), no new place writes it
straight to a screen spot (no Blender: a file scan).

Why (2026-12-10): messages had spread over the status bar, the tool header, text drawn at a view's upper left and
the note by the cursor, each operation choosing its own; the duplicate's "click in the pattern view" stood in the
status bar alone while Part to Seam said the same kind of thing at the upper left, and people missed it. The counts
are today's: a new direct status bar line, header line or text drawn by hand fails here -- go through say.py
(next_step / caution), or raise the count with a reason in the same change.

Run: python tests/test_message_sinks_guard.py (from the add-on folder; no Blender)."""
import os
import re
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP_DIRS = ('tests', 'solver', '__pycache__', 'LLM', 'docs')

# a status bar line set (clearing it with None is not counted)
STATUS = re.compile(r"\.status_text_set\(\s*(?!None\s*\))")
STATUS_ALLOWED = {'button_tool.py': 1, 'button_ui.py': 1, 'copy_place.py': 1, 'place_targets.py': 1, 'toolbar.py': 1,
                  'pin_live.py': 1}   # pin_live: the keys of G / R while they go, as Blender's own G shows them
# a header line set over a view's header (it hides the tool's settings)
HEADER = re.compile(r"\.header_text_set\(\s*(?!None\s*\))")
HEADER_ALLOWED = {'dart_ui.py': 1, 'draft_tool.py': 6, 'measure_edit.py': 2, 'measure_tool.py': 6,
                  'placement.py': 1, 'seam_edit_tool.py': 3, 'seam_tool.py': 2, 'shape_tool.py': 1}
# text drawn over a dark band in a view (say.py draws the upper-left lines)
BAND = re.compile(r"\btext_band\.draw\(")
BAND_ALLOWED = {'diagnose.py': 3, 'fold_sides.py': 1, 'measure_tool.py': 1, 'overlay.py': 4, 'say.py': 2,
                'toolbar.py': 1, 'walk_ui.py': 1}
# text drawn with no band (labels on things, the red text on top)
BLF = re.compile(r"\bblf\.draw\(")
BLF_ALLOWED = {'boundary_picker.py': 1, 'draft_tool.py': 1, 'edit_window.py': 1, 'overlay.py': 2, 'text_band.py': 1}


def _sources():
    for root, dirs, files in os.walk(HERE):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for f in files:
            if f.endswith('.py'):
                p = os.path.join(root, f)
                yield os.path.relpath(p, HERE).replace(os.sep, '/'), open(p, encoding='utf-8').read()


class MessageSinks(unittest.TestCase):
    def _check(self, pattern, allowed, what):
        seen = {}
        for rel, text in _sources():
            n = len(pattern.findall(text))
            if n:
                seen[rel] = n
        over = {f: (n, allowed.get(f, 0)) for f, n in seen.items() if n > allowed.get(f, 0)}
        self.assertFalse(over, f"new {what} (file: (now, allowed)); go through say.py, or raise the count with a "
                               f"reason: {over}")

    def test_status_bar_lines(self):
        self._check(STATUS, STATUS_ALLOWED, 'status bar lines')

    def test_header_lines(self):
        self._check(HEADER, HEADER_ALLOWED, 'header lines')

    def test_text_over_a_band(self):
        self._check(BAND, BAND_ALLOWED, 'text drawn over a band')

    def test_text_drawn_by_hand(self):
        self._check(BLF, BLF_ALLOWED, 'text drawn by hand')


if __name__ == '__main__':
    unittest.main()
