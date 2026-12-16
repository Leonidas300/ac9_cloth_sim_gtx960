# SPDX-License-Identifier: GPL-3.0-or-later
"""Every AC9 tool gets the keys they all share (core/tool_policy.COMMON_KEYS) and the guard of Blender's object
copy / join / parent / move keys (GUARDED_KEYS), from one table. Before it, Shift+D was in two tools only: with
3D Placement active it ran Blender's object copy, which copied a pattern object with its piece ID and stopped every
pattern edit. The guard stops those keys only with a pattern or placed piece selected."""
import bpy, sys, unittest
args = sys.argv[sys.argv.index('--') + 1:]
sys.path.insert(0, args[0])
import ac9_cloth_sim as A
from ac9_cloth_sim import toolbar as TB, pattern_view as FV, placed_view as PLV
from ac9_cloth_sim.core import tool_policy as TP
A.register()
ctx = bpy.context


def _key(kw):
    return tuple(sorted((k, v) for k, v in kw.items() if k != 'value'))


class CommonKeys(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        TB._unregister_tools()
        TB._register_tools(True, True)
        cls.tools = list(TB._registered)

    def test_3d_follows_edits_is_off_by_default(self):
        # user 2026-12-10: point edits wait (a cut or an extension shows at once, test_cut_line_scene)
        self.assertFalse(type(ctx.scene.ac9_cloth_sim).bl_rna.properties['follow_edits'].default)

    def test_every_tool_is_registered(self):
        self.assertEqual(sorted(c.bl_idname for c in self.tools), sorted(TB.ALL_TOOL_IDS))

    def test_every_tool_has_the_shared_keys_and_the_guard(self):
        for cls in self.tools:
            have = {(op, _key(kw)) for op, kw, _ in cls.bl_keymap}
            for _, _, op, keys in TP.COMMON_KEYS:
                for k in keys:
                    self.assertIn((op, _key(k)), have, f'{cls.bl_idname}: {op} {k}')
            for k in TP.GUARDED_KEYS:
                self.assertIn((TB.AC9_OT_PatternKeyGuard.bl_idname, _key(k)), have, f'{cls.bl_idname}: guard {k}')

    def test_a_tool_s_own_key_comes_first(self):
        for cls in self.tools:
            if cls.bl_idname == 'ac9_cloth_sim.edit_pattern_tool':
                ops = [op for op, kw, _ in cls.bl_keymap if kw.get('type') == 'X' and len(kw) == 2]
                self.assertEqual(ops[0], 'ac9_cloth_sim.pattern_edit')
                self.assertIn('ac9_cloth_sim.delete_selected', ops)

    def test_registering_again_does_not_add_twice(self):
        n = {c.bl_idname: len(c.bl_keymap) for c in self.tools}
        TB._unregister_tools()
        TB._register_tools(True, True)
        self.assertEqual({c.bl_idname: len(c.bl_keymap) for c in TB._registered}, n)

    def test_every_header_shows_a_mismatch_first(self):
        """A piece's object copied with Blender's own copy (the same piece ID twice): every tool's header says so first,
        with how to put it right, and draws nothing else."""
        from ac9_cloth_sim import store as ST
        from ac9_cloth_sim.core import spec as S, draft as DR
        from ac9_cloth_sim import draft_tool as DT
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        sp = S.new_spec('KeysTest')
        DR.add_polygon(sp, [[0, 0], [100, 0], [100, 100], [0, 100]], name='Front')
        ST.new_text(ctx, sp['name'])
        DT.commit(ctx, sp, ['Front'])
        ob = next(o for o in bpy.data.objects if o.get(FV.PIECE_PROP) == 'Front')
        copy = ob.copy(); copy.data = ob.data.copy()
        for c in ob.users_collection:
            c.objects.link(copy)

        class Layout:
            def __init__(self):
                self.texts = []
            def row(self, **k):
                return self
            def label(self, text='', **k):
                self.texts.append(text)
        for cls in self.tools:
            lay = Layout()
            cls.draw_settings(ctx, lay, None)
            self.assertEqual(len(lay.texts), 1, cls.bl_idname)
            self.assertIn('Ctrl+Z', lay.texts[0], cls.bl_idname)
        bpy.data.objects.remove(copy, do_unlink=True)

    def test_guard_only_with_a_pattern_piece_selected(self):
        for ob in list(bpy.data.objects):
            bpy.data.objects.remove(ob, do_unlink=True)
        plain = bpy.data.objects.new('Plain', bpy.data.meshes.new('Plain'))
        piece = bpy.data.objects.new('Piece', bpy.data.meshes.new('Piece'))
        piece[FV.PIECE_PROP] = 'Front'
        placed = bpy.data.objects.new('Placed', bpy.data.meshes.new('Placed'))
        placed[PLV.PROP] = 'Front'
        for ob in (plain, piece, placed):
            ctx.scene.collection.objects.link(ob)
        guard = TB.AC9_OT_PatternKeyGuard
        for ob, stops in ((plain, False), (piece, True), (placed, True)):
            for o in (plain, piece, placed):
                o.select_set(o is ob)
            ctx.view_layer.objects.active = ob
            self.assertEqual(guard.poll(ctx), stops, ob.name)


if __name__ == '__main__':
    r = unittest.main(argv=['x'], exit=False)
    sys.exit(0 if r.result.wasSuccessful() else 1)
