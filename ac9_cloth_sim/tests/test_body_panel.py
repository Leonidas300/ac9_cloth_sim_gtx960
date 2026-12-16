# SPDX-License-Identifier: GPL-3.0-or-later
"""The Body panel and the first garment: the body, the guides and the units are set up from the top of the tab.

- The panels' order is Setup, Body, Pattern, Placement, Diagnosis, Lists; Measure is folded under Body.
- A garment and a body, either first, find the guides without a press (placement.auto_guides).
- A body changed under a garment with placed pieces keeps the guides it was placed on; without placed pieces they are
  found again on the new body.
- A new garment's scene takes the unit pressed last (kept in the Preferences), unless someone set the scene's units.

Run: blender -b --factory-startup --python tests/test_body_panel.py -- [package parent] [result.json]"""
import importlib.util
import json
import sys
import time
import unittest
from pathlib import Path
from types import SimpleNamespace as NS

import bpy

ROOT = Path(__file__).resolve().parents[1]
if 'ac9_cloth_sim' not in sys.modules:
    spec = importlib.util.spec_from_file_location('ac9_cloth_sim', ROOT / '__init__.py',
                                                  submodule_search_locations=[str(ROOT)])
    addon = importlib.util.module_from_spec(spec)
    sys.modules['ac9_cloth_sim'] = addon
    spec.loader.exec_module(addon)
    addon.register()
from ac9_cloth_sim import ui, measure_tool, placement as PL, store, units  # noqa: E402


class Layout:
    """Records what a panel draws; enough of UILayout for the Body panel."""
    def __init__(self, log):
        self.log = log
        self.alert = self.enabled = self.active = True

    def row(self, *a, **k):
        return Layout(self.log)
    column = row

    def separator(self, *a, **k):
        pass

    def label(self, text='', **k):
        self.log.append(('label', text))

    def prop(self, owner, key, **k):
        self.log.append(('prop', key))

    def operator(self, idname, **k):
        self.log.append(('operator', idname, k.get('text')))
        return NS()


def draw_body(context):
    log = []
    t = time.perf_counter()
    ui.AC9_PT_SimBody.draw(NS(layout=Layout(log)), context)
    return log, (time.perf_counter() - t) * 1000.0


def shift_first_number(data, by):
    """A copy of JSON `data` with its first float moved by `by` (a stand-in for a guide dragged by hand)."""
    data = json.loads(json.dumps(data))
    done = [False]

    def walk(x):
        if isinstance(x, dict):
            for k in sorted(x):
                x[k] = walk(x[k])
        elif isinstance(x, list):
            return [walk(v) for v in x]
        elif isinstance(x, float) and not done[0]:
            done[0] = True
            return x + by
        return x
    out = walk(data)
    assert done[0], "no number in the guides"
    return out


class Prefs:
    default_unit = 'CM'


class BodyPanel(unittest.TestCase):
    def setUp(self):
        bpy.ops.wm.read_homefile(use_empty=True)
        self.C = bpy.context
        self._prefs = units._prefs
        units._prefs = lambda context: Prefs        # the add-on is not enabled through the Preferences here
        Prefs.default_unit = 'CM'

    def tearDown(self):
        units._prefs = self._prefs

    def test_panel_order_and_measure_under_body(self):
        names = [c.__name__ for c in ui.CLASSES if getattr(c, 'bl_category', None) and not getattr(c, 'bl_parent_id', None)
                 and 'HIDE_HEADER' not in getattr(c, 'bl_options', set()) and getattr(c, 'bl_region_type', '') == 'UI'
                 and getattr(c, 'bl_space_type', '') == 'VIEW_3D']
        want = ['AC9_PT_SimMain', 'AC9_PT_SimBody', 'AC9_PT_SimDraft', 'AC9_PT_SimDiagnosis',
                'AC9_PT_SimLists']
        self.assertEqual([n for n in names if n in want], want)
        self.assertEqual(measure_tool.AC9_PT_SimMeasure.bl_parent_id, 'AC9_PT_SimBody')

    def test_garment_then_body(self):
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G"), {'FINISHED'})
        self.assertEqual(self.C.scene.unit_settings.length_unit, 'CENTIMETERS')       # the kept unit
        self.assertFalse(store.get(self.C)[0].get('guides'))
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_avatar(), {'FINISHED'})
        sp = store.get(self.C)[0]
        self.assertTrue(sp.get('guides'), "guides found when the body came in")
        self.assertEqual(sp['body']['object'], self.C.scene.ac9_cloth_sim.body.name)
        self.assertEqual(PL.guide_state(self.C, sp), 'ok')

    def test_body_then_garment(self):
        self.assertEqual(bpy.ops.ac9_cloth_sim.add_avatar(), {'FINISHED'})
        log, _ms = draw_body(self.C)                 # no garment: the body and Add Avatar, no Detect
        self.assertIn(('prop', 'body'), log)
        self.assertNotIn('ac9_cloth_sim.detect_guides', [e[1] for e in log])
        self.assertEqual(bpy.ops.ac9_cloth_sim.new_pattern(name="G"), {'FINISHED'})
        self.assertTrue(store.get(self.C)[0].get('guides'), "guides found when the garment came in")

    def test_scene_units_set_by_someone_are_left(self):
        self.C.scene.unit_settings.length_unit = 'MILLIMETERS'
        bpy.ops.ac9_cloth_sim.new_pattern(name="G")
        self.assertEqual(self.C.scene.unit_settings.length_unit, 'MILLIMETERS')

    def test_units_button_is_kept(self):
        Prefs.default_unit = 'MM'
        bpy.ops.ac9_cloth_sim.set_units(unit='IN')
        self.assertEqual(Prefs.default_unit, 'IN')

    def test_body_changed_under_placed_pieces(self):
        bpy.ops.ac9_cloth_sim.add_avatar()
        first = self.C.scene.ac9_cloth_sim.body
        bpy.ops.ac9_cloth_sim.new_pattern(name="G")
        other = first.copy()
        other.data = first.data.copy()
        self.C.scene.collection.objects.link(other)
        # a placed piece (only its record: the guides it was placed on must stay)
        sp = store.get(self.C)[0]
        sp = dict(sp, placement={'P1': {'guide': 'torso'}})
        store.put(self.C, sp)
        before = json.dumps(store.get(self.C)[0]['guides'], sort_keys=True)
        self.C.scene.ac9_cloth_sim.body = other
        sp = store.get(self.C)[0]
        self.assertEqual(json.dumps(sp['guides'], sort_keys=True), before)
        self.assertEqual(PL.guide_state(self.C, sp), 'other')
        log, _ms = draw_body(self.C)
        self.assertTrue(any(e[0] == 'label' and first.name in e[1] for e in log), log)
        # without placed pieces they follow the new body at once
        store.put(self.C, dict(sp, placement={}))
        self.C.scene.ac9_cloth_sim.body = first
        self.C.scene.ac9_cloth_sim.body = other
        self.assertEqual(store.get(self.C)[0]['body']['object'], other.name)

    def test_body_keeps_guides_for_the_next_garment(self):
        """b-2: guides corrected by hand on one garment are the body's default for the next garment; a garment already
        there keeps its own; a body moved since is not given guides made on its old place."""
        from ac9_cloth_sim import guide_edit as GE
        bpy.ops.ac9_cloth_sim.add_avatar()
        body = self.C.scene.ac9_cloth_sim.body
        self.assertNotIn(PL.BODY_GUIDES, body.keys(), "nothing kept before a garment")
        bpy.ops.ac9_cloth_sim.new_pattern(name="G1")
        g1 = store.get(self.C)[0]
        kept = json.loads(body[PL.BODY_GUIDES])
        self.assertEqual(json.dumps(kept['guides'], sort_keys=True), json.dumps(g1['guides'], sort_keys=True))
        # a hand correction (what Edit Guides' Done writes), then kept on the body
        edited = shift_first_number(g1['guides'], 25.0)
        store.put(self.C, dict(g1, guides=edited))
        self.assertTrue(GE._remember_on_body(self.C))
        g1_text = store.get(self.C)[0]['name']
        bpy.ops.ac9_cloth_sim.new_pattern(name="G2")
        g2 = store.get(self.C)[0]
        self.assertNotEqual(g2['name'], g1_text)
        self.assertEqual(json.dumps(g2['guides'], sort_keys=True), json.dumps(edited, sort_keys=True),
                         "the next garment takes the corrected guides")
        # the body moved: its kept guides are world mm of the old place, so they are found again
        body.location.y += 0.1
        self.C.view_layer.update()
        bpy.ops.ac9_cloth_sim.new_pattern(name="G3")
        g3 = store.get(self.C)[0]
        self.assertNotEqual(json.dumps(g3['guides'], sort_keys=True), json.dumps(edited, sort_keys=True))
        self.assertEqual(g3['body']['object'], body.name)

    def test_guides_of_another_body_are_not_kept(self):
        from ac9_cloth_sim import guide_edit as GE
        bpy.ops.ac9_cloth_sim.add_avatar()
        first = self.C.scene.ac9_cloth_sim.body
        bpy.ops.ac9_cloth_sim.new_pattern(name="G")
        sp = store.get(self.C)[0]
        store.put(self.C, dict(sp, placement={'P1': {'guide': 'torso'}}))
        other = first.copy()
        other.data = first.data.copy()
        for k in list(other.keys()):
            del other[k]
        self.C.scene.collection.objects.link(other)
        self.C.scene.ac9_cloth_sim.body = other           # placed pieces: the guides stay those of `first`
        self.assertFalse(GE._remember_on_body(self.C))
        self.assertNotIn(PL.BODY_GUIDES, other.keys())

    def test_old_file_is_not_written(self):
        """A file from before: a garment with guides, a body without kept ones. Drawing and reading write nothing."""
        bpy.ops.ac9_cloth_sim.add_avatar()
        bpy.ops.ac9_cloth_sim.new_pattern(name="G")
        body = self.C.scene.ac9_cloth_sim.body
        del body[PL.BODY_GUIDES]
        draw_body(self.C)
        PL.guide_state(self.C, store.get(self.C)[0])
        self.assertNotIn(PL.BODY_GUIDES, body.keys())

    def test_pattern_view_frames_the_silhouettes(self):
        """What the Work Screen's pattern view is framed on: nothing (None, the 1.5 m box round the origin is used),
        then the avatar's three silhouettes, about the avatar's height."""
        from ac9_cloth_sim import view_setup as VS
        self.assertIsNone(VS.pattern_bounds(self.C))
        bpy.ops.ac9_cloth_sim.add_avatar()
        lo, hi = VS.pattern_bounds(self.C)
        body = self.C.scene.ac9_cloth_sim.body
        height = body.dimensions.z
        self.assertAlmostEqual(hi[1] - lo[1], height, delta=0.02)
        self.assertGreater(hi[0] - lo[0], 1.5 * body.dimensions.x)      # three columns side by side

    def test_draw_is_quick(self):
        bpy.ops.ac9_cloth_sim.add_avatar()
        bpy.ops.ac9_cloth_sim.new_pattern(name="G")
        draw_body(self.C)
        ms = min(draw_body(self.C)[1] for _ in range(5))
        self.assertLess(ms, 2.0, f"Body panel draw {ms:.2f} ms")
        print(f"Body panel draw {ms:.3f} ms")


if __name__ == '__main__':
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    out = next((a for a in argv if a.endswith('.json')), None)
    res = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(BodyPanel))
    if out:
        Path(out).write_text(json.dumps({'passed': res.wasSuccessful(), 'tests': res.testsRun}), encoding='utf-8')
