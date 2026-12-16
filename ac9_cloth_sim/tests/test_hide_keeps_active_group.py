# SPDX-License-Identifier: GPL-3.0-or-later
"""Hiding pieces on the garment (dress.hide_pieces, run again at every undo) keeps the active vertex group: a group
made new becomes the active one, and in Weight Paint the brush then painted into the hiding group, so every stroke
after an undo hid what it touched.

  blender -b --factory-startup --python tests/test_hide_keeps_active_group.py
"""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
import bpy  # noqa: E402
from ac9_cloth_sim import dress as D  # noqa: E402


def garment():
    """Two quads side by side, two triangles each: piece A (faces 0, 1) and piece B (faces 2, 3)."""
    me = bpy.data.meshes.new('hide_test')
    V = [(0, 0, 0), (1, 0, 0), (1, 1, 0), (0, 1, 0), (2, 0, 0), (2, 1, 0)]
    F = [(0, 1, 2), (0, 2, 3), (1, 4, 5), (1, 5, 2)]
    me.from_pydata(V, [], F)
    a = me.attributes.new('ac9_piece', 'INT', 'FACE')
    a.data.foreach_set('value', [0, 0, 1, 1])
    ob = bpy.data.objects.new('hide_test', me)
    bpy.context.scene.collection.objects.link(ob)
    ob['ac9_piece_names'] = json.dumps(['A', 'B'])
    return ob


class HideKeepsActiveGroup(unittest.TestCase):
    def setUp(self):
        self.g = garment()
        self.paint = self.g.vertex_groups.new(name='Paint')
        self.g.vertex_groups.new(name='Other')
        self.g.vertex_groups.active_index = self.paint.index

    def tearDown(self):
        me = self.g.data
        bpy.data.objects.remove(self.g)
        bpy.data.meshes.remove(me)

    def hidden(self):
        vg = self.g.vertex_groups.get(D.HIDE_GROUP)
        return None if vg is None else sorted(v.index for v in self.g.data.vertices
                                              for e in v.groups if e.group == vg.index)

    def test_made_and_made_again(self):
        D.hide_pieces(self.g, ['B'])
        self.assertEqual(self.hidden(), [4, 5])               # B's own vertices; the shared edge stays shown
        self.assertEqual(self.g.vertex_groups.active.name, 'Paint')
        D.hide_pieces(self.g, ['B'])                           # what every undo does
        self.assertEqual(self.g.vertex_groups.active.name, 'Paint')

    def test_taken_away(self):
        D.hide_pieces(self.g, ['B'])
        self.g.vertex_groups.active_index = self.g.vertex_groups.find('Other')
        D.hide_pieces(self.g, [])
        self.assertIsNone(self.hidden())
        self.assertEqual(self.g.vertex_groups.active.name, 'Other')

    def test_no_active_group(self):
        for vg in list(self.g.vertex_groups):
            self.g.vertex_groups.remove(vg)
        D.hide_pieces(self.g, ['B'])
        self.assertEqual(self.hidden(), [4, 5])


if __name__ == '__main__':
    unittest.main(argv=[sys.argv[0]])
