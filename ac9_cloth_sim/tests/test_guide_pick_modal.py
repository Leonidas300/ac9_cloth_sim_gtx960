# SPDX-License-Identifier: GPL-3.0-or-later
"""Edit Guides as a person does it: a click on a cylinder's line in the work screen's 3D view picks it, with Whole
Pieces and with 3D Placement the active tool (the cylinders are wires: no tool could pick one, user 2026-12-10); the
Tool tab then shows the picked guide.
Run in an isolated GUI: blender --factory-startup --enable-event-simulate --python this.py -- <parent> <out.json>.
The timer operates only this Blender window. It never sends operating-system input.
"""
import json
import math
import sys
import time
import traceback
from pathlib import Path

ARGS = sys.argv[sys.argv.index('--') + 1:]
OUT = Path(ARGS[1])
OUT.parent.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, ARGS[0])
import bpy  # noqa: E402
import ac9_cloth_sim as A  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402
from bpy_extras.view3d_utils import location_3d_to_region_2d  # noqa: E402
from ac9_cloth_sim import silhouette as SI  # noqa: E402

A.register()
bpy.context.preferences.use_preferences_save = False
R = {'ok': False, 'phase': 0}
phase = 0
start = time.monotonic()
st = {}


def write():
    OUT.write_text(json.dumps(R, indent=2), encoding='utf-8')


def window_region(area):
    return next(r for r in area.regions if r.type == 'WINDOW')


def click(win, xy):
    win.event_simulate(type='MOUSEMOVE', value='NOTHING', x=xy[0], y=xy[1])
    win.event_simulate(type='LEFTMOUSE', value='PRESS', x=xy[0], y=xy[1])
    win.event_simulate(type='LEFTMOUSE', value='RELEASE', x=xy[0], y=xy[1])


def tick():
    global phase
    try:
        assert time.monotonic() - start < 120, 'timed out'
        win = bpy.context.window_manager.windows[0]
        if phase == 0:
            area = next(a for a in win.screen.areas if a.type == 'VIEW_3D')
            with bpy.context.temp_override(window=win, area=area, region=window_region(area)):
                assert bpy.ops.ac9_cloth_sim.add_avatar() == {'FINISHED'}
                assert bpy.ops.ac9_cloth_sim.new_pattern(name="G") == {'FINISHED'}
                assert bpy.ops.ac9_cloth_sim.work_screen() == {'FINISHED'}
            phase = 1
        elif phase == 1:
            world = None
            for a in [a for a in win.screen.areas if a.type == 'VIEW_3D']:
                with bpy.context.temp_override(window=win, area=a, region=window_region(a)):
                    if not SI.pattern_view(bpy.context):
                        world = a
            assert world is not None
            rv3d = world.spaces.active.region_3d
            rv3d.view_perspective = 'ORTHO'
            rv3d.view_rotation = Quaternion((math.sqrt(0.5), math.sqrt(0.5), 0, 0))     # front
            rv3d.view_location = Vector((0.0, 0.0, 1.0))
            rv3d.view_distance = 2.5
            with bpy.context.temp_override(window=win, area=world, region=window_region(world)):
                assert bpy.ops.ac9_cloth_sim.edit_guides() == {'FINISHED'}
            st.update(world=world)
            phase = 2
        elif phase in (2, 4):
            from ac9_cloth_sim import guide_edit as GE
            world = st['world']
            tool = 'ac9_cloth_sim.transform_pattern_tool' if phase == 2 else 'ac9_cloth_sim.place_tool'
            with bpy.context.temp_override(window=win, area=world, region=window_region(world)):
                bpy.ops.wm.tool_set_by_id(name=tool, space_type='VIEW_3D')
                bpy.ops.object.select_all(action='DESELECT')
            name = 'leg_R' if phase == 2 else 'arm_L'
            ob = GE.objects()[name]
            # points only: Blender drew the edges on the far side too, seen through the body; the overlay draws the
            # lines and the pick below measures them
            assert len(ob.data.edges) == 0 and len(ob.data.vertices) > 0, (len(ob.data.edges), len(ob.data.vertices))
            reg = window_region(world)
            # a point on the cylinder's lower ring, out from the body (the outer side, toward -x for the right leg)
            vs = [ob.matrix_world @ v.co for v in ob.data.vertices]
            far = min(vs, key=lambda v: v.x) if name == 'leg_R' else max(vs, key=lambda v: v.x)
            v = location_3d_to_region_2d(reg, world.spaces.active.region_3d, far)
            assert v is not None
            click(win, (reg.x + int(v.x), reg.y + int(v.y)))
            st['want'] = name
            phase += 1
        elif phase in (3, 5):
            from ac9_cloth_sim import guide_edit as GE
            R['picked_%d' % phase] = GE.picked()
            assert GE.picked() == [st['want']], (GE.picked(), st['want'])
            if phase == 3:
                phase = 4
            else:
                world = st['world']
                assert bpy.context.scene.ac9_guide_length > 0.1
                R['ok'] = True
                write()
                bpy.ops.wm.quit_blender()
                return None
        R['phase'] = phase
        return 0.3
    except Exception:
        R['error'] = traceback.format_exc()
        write()
        bpy.ops.wm.quit_blender()
        return None


bpy.app.timers.register(tick, first_interval=1.0)
