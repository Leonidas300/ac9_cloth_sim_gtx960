# SPDX-License-Identifier: GPL-3.0-or-later
"""Add from 2 Points as a person does it: the button pressed in the sidebar of the work screen's pattern view, the two
points clicked on the body in the 3D view beside it. Started from the pattern view it looked for the body there only
and took no click (user 2026-12-10). Also: a click in the pattern view is not taken; the header is cleared at the end.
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
import numpy as np  # noqa: E402
import ac9_cloth_sim as A  # noqa: E402
from mathutils import Quaternion, Vector  # noqa: E402
from bpy_extras.view3d_utils import location_3d_to_region_2d  # noqa: E402
from ac9_cloth_sim import guide_add as GA, store, silhouette as SI  # noqa: E402
from ac9_cloth_sim.core import measure as ME, bone_guide as BG  # noqa: E402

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
            views = [a for a in win.screen.areas if a.type == 'VIEW_3D']
            pat = world = None
            for a in views:
                with bpy.context.temp_override(window=win, area=a, region=window_region(a)):
                    if SI.pattern_view(bpy.context):
                        pat = a
                    else:
                        world = a
            assert pat is not None and world is not None, [a.type for a in win.screen.areas]
            body = bpy.context.scene.ac9_cloth_sim.body
            arm, _ = GA.armature_of(body)
            with bpy.context.temp_override(window=win, area=world, region=window_region(world)):
                B = GA._body(bpy.context, body)
            Mw = np.array(arm.matrix_world)

            def head(n):
                return (Mw[:3, :3] @ np.array(arm.pose.bones[n].head) + Mw[:3, 3]) * 1000.0
            fw = np.array([0, -60.0, 0])
            pts = [ME.surface_anchor(B, head('upperarm_l') + fw)[2], ME.surface_anchor(B, head('hand_l') + fw)[2]]
            rv3d = world.spaces.active.region_3d
            rv3d.view_perspective = 'ORTHO'
            rv3d.view_rotation = Quaternion((math.sqrt(0.5), math.sqrt(0.5), 0, 0))     # front: looking along +Y
            rv3d.view_location = Vector(((pts[0] + pts[1]) * 0.0005).tolist())
            rv3d.view_distance = 1.2
            st.update(win=win, pat=pat, world=world, pts=pts, B=B,
                      ref=BG.guide(B, GA.run_points(arm, ['upperarm_l', 'lowerarm_l']))[0])
            phase = 2
        elif phase == 2:
            world, pat = st['world'], st['pat']
            reg = window_region(world)
            xy = []
            for p in st['pts']:
                v = location_3d_to_region_2d(reg, world.spaces.active.region_3d, Vector((p * 0.001).tolist()))
                assert v is not None
                xy.append((reg.x + int(v.x), reg.y + int(v.y)))
            st['xy'] = xy
            pr = window_region(pat)
            st['pat_xy'] = (pr.x + pr.width // 2, pr.y + pr.height // 2)
            ui = next(r for r in pat.regions if r.type == 'UI')
            with bpy.context.temp_override(window=win, area=pat, region=ui):
                assert bpy.ops.ac9_cloth_sim.add_guide_points('INVOKE_DEFAULT') == {'RUNNING_MODAL'}
            phase = 3
        elif phase == 3:
            from ac9_cloth_sim import say
            seen = {}
            for k in ('pat', 'world'):
                a = st[k]
                with bpy.context.temp_override(window=win, area=a, region=window_region(a)):
                    seen[k] = [r[0] for r in say.lines_for(bpy.context)]
            R['lines'] = seen
            assert any('in the 3D view' in t for t in seen['pat']), seen      # the pattern view points to the 3D view
            assert any('where the guide starts' in t for t in seen['world']), seen
            click(win, st['pat_xy'])                # the pattern view: no body there, not taken
            phase = 4
        elif phase == 4:
            click(win, st['xy'][0])
            phase = 5
        elif phase == 5:
            click(win, st['xy'][1])
            phase = 6
        elif phase == 6:
            spec = store.get(bpy.context)[0]
            gs = spec['guides']
            R['guides'] = sorted(gs)
            assert 'Guide_L' in gs and 'Guide_R' in gs, sorted(gs)
            g, ref = gs['Guide_L'], st['ref']
            assert g.get('source') == 'points', g.get('source')
            ang = math.degrees(math.acos(min(1.0, abs(float(np.dot(np.asarray(g['R'])[2], np.asarray(ref['R'])[2]))))))
            R['angle_to_bones_deg'] = round(ang, 2)
            assert ang < 2.0, ang
            R['r'] = round(g['r'], 1)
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
