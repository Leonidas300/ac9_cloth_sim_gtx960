"""Elapsed notice, empty/drawn scenes, terminal states and native operator poll.
Run: blender -b --factory-startup --python tests/test_initial_prepare_notice.py -- <parent> <out.json>
"""
import copy
import importlib
import json
import os
from pathlib import Path
import sys
from types import SimpleNamespace as NS
from unittest.mock import patch
import traceback

import bpy

args=sys.argv[sys.argv.index('--')+1:]
os.environ['AC9_STANDBY']='0'
sys.path.insert(0,args[0])
A=importlib.import_module('ac9_cloth_sim')
if not hasattr(bpy.types.Scene,'ac9_cloth_sim'):A.register()
from ac9_cloth_sim import distribution as R, dress as D, diagnose, text_band, toolbar, store
from ac9_cloth_sim.core import draft, overlay_policy as OP

result={'ok':False,'checks':[]}
try:
    p=bpy.context.scene.ac9_cloth_sim
    p.show_overlays=False;p.show_overlays_pattern=False
    area=next(a for a in bpy.context.screen.areas if a.type=='VIEW_3D')
    region=next(r for r in area.regions if r.type=='WINDOW')
    captured=[]
    def draw(fid,lines):captured.extend(lines)
    def notice(domain):
        captured.clear()
        with bpy.context.temp_override(area=area,region=region), patch.object(toolbar,'_work_view',return_value=domain):
            diagnose._draw_px()
        return list(captured)
    job=NS(busy=True,state='loading',started_at=100.)
    with patch.object(R,'_FIRST_PREPARE_REQUESTED',False),patch.object(R,'_FIRST_PREPARE',job),\
         patch.object(R.time,'monotonic',return_value=132.4),patch.object(text_band,'draw',side_effect=draw):
        assert store.get(bpy.context)[0] is None
        for domain in ('PATTERN','WORLD'):
            lines=notice(domain)
            assert len(lines)==2,lines
            assert '32' in lines[0][2] and tuple(lines[0][3][:3])==OP.PREPARATION_NOTICE['color'],lines
        result['checks'].append('blue elapsed in both empty views with overlays off')
        assert bpy.ops.ac9_cloth_sim.new_pattern(name='Notice trial')=={'FINISHED'}
        sp=copy.deepcopy(store.get(bpy.context)[0])
        name=draft.add_polygon(sp,[[0,0],[100,0],[100,100],[0,100]],name='Trial')
        sp['placement'][name]={'guide':'flat','flat':{'o':[0,0,1000],
            'R':[[1,0,0],[0,1,0],[0,0,1]]},'anchor':[50,50]}
        store.put(bpy.context,sp)
        before=store.text(bpy.context).as_string()
        assert not bpy.ops.ac9_cloth_sim.dress.poll()
        with patch.object(D.AC9_OT_SimDress,'running',return_value='LIVE'):
            assert bpy.ops.ac9_cloth_sim.dress.poll(),'Stop must remain accessible'
        result['checks'].append('native Simulate poll blocked; Stop kept')
        with patch.object(R.time,'monotonic',return_value=133.4):
            assert '33' in notice('WORLD')[0][2]
        result['checks'].append('elapsed advances')
        # Reservations block immediately, before any process object exists.
        with patch.object(R,'_FIRST_PREPARE',None),patch.object(R,'_FIRST_PREPARE_REQUESTED',True),\
             patch.object(R,'_FIRST_PREPARE_REQUESTED_AT',100.):
            assert abs(R.initial_prepare_elapsed()-32.4)<1e-6
            assert not bpy.ops.ac9_cloth_sim.dress.poll()
            assert len(notice('PATTERN'))==2
        result['checks'].append('reserved interval visible and blocked')
        for state in ('ready','failed','cancelled','gpu_wait'):
            job.state=state;job.busy=False
            assert R.initial_prepare_elapsed() is None
            assert bpy.ops.ac9_cloth_sim.dress.poll(),state
            assert notice('WORLD')==[],state
        result['checks'].append('completion/failure/cancel/GPU wait clear notice and restore poll')
        assert store.text(bpy.context).as_string()==before
        result['checks'].append('notice and poll do not mutate pattern')
        # An ordinary start still uses its previous one-line progress notice.
        with patch.object(D,'run_preparing',return_value=(12.,None)),patch.object(D,'run_kernels_built',return_value=0):
            assert len(notice('WORLD'))==1
        result['checks'].append('ordinary simulation-start notice retained')
    result['ok']=True
except BaseException:result['error']=traceback.format_exc()
Path(args[1]).write_text(json.dumps(result,indent=2),encoding='utf8')
if not result['ok']:raise RuntimeError(result['error'])
