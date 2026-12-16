"""Real owned preloader, empty scene, and drawing/placement while it runs.
Run: blender -b --factory-startup --python tests/test_first_prepare_blender.py -- <parent> <out.json>
"""
import json
import os
from pathlib import Path
import sys
import time
import traceback
import copy

import bpy
ARGS=sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,ARGS[0])
import ac9_cloth_sim as A
if not hasattr(bpy.types.Scene,'ac9_cloth_sim'):
    A.register()
from ac9_cloth_sim import distribution as R, dress as D, store, pattern_view as PV, placement as PL
from ac9_cloth_sim.core import draft as DR

result={'ok':False}
job=None
try:
    os.environ['WARP_CACHE_PATH']=str(Path(ARGS[1]).parent/'first_flow_cache')
    os.environ['CUDA_CACHE_PATH']=str(Path(ARGS[1]).parent/'first_flow_cuda')
    bpy.context.scene.ac9_cloth_sim.native_three=True
    assert store.get(bpy.context)[0] is None
    assert D.AC9_OT_SimDress.running() is None
    R.prepare_after_install(bpy.context,generation=R._INSTALL_GENERATION)
    job=R._FIRST_PREPARE
    assert job is not None and job.busy
    assert R.worker_blocked() and 'continue creating patterns' in R.launch_error()
    assert bpy.ops.ac9_cloth_sim.new_pattern(name='Preparation trial')=={'FINISHED'}
    sp=copy.deepcopy(store.get(bpy.context)[0])
    name=DR.add_polygon(sp,[[0,0],[100,0],[100,100],[0,100]],name='Trial')
    sp['placement'][name]={'guide':'flat','flat':{'o':[0,0,1000],
        'R':[[1,0,0],[0,1,0],[0,0,1]]},'anchor':[50,50]}
    store.put(bpy.context,sp)
    sp,outlines=store.get(bpy.context)
    PV.rebuild(bpy.context,sp,outlines)
    errors=PL.remake_missing(bpy.context,sp,[name])
    assert errors==[],errors
    from ac9_cloth_sim import placed_view
    objects=placed_view.objects(sp)
    assert name in objects
    result.update(created_pieces=len(sp['pieces']),placed_vertices=len(objects[name].data.vertices),
                  owner_busy_during_edit=job.busy,simulation_running=D.AC9_OT_SimDress.running() is not None)
    assert result['owner_busy_during_edit'] and not result['simulation_running']
    saved=store.text(bpy.context).as_string()
    deadline=time.monotonic()+180
    while job.busy and time.monotonic()<deadline:
        time.sleep(.05)
    assert not job.busy and job.state=='ready',(job.state,job.message)
    assert not R.worker_blocked()
    assert store.text(bpy.context).as_string()==saved
    assert 'cuda:0' in (job.root/'stdout.txt').read_text(encoding='utf8')
    result.update(ok=True,preparation=job.state,child_exit=job.process.poll(),
                  scene_unchanged_after_prepare=True,root=str(job.root))
except BaseException:
    result['error']=traceback.format_exc()
finally:
    if job is not None:
        job.cancel()
        job.thread.join(10)
        result['owned_worker_finished']=not job.busy
    Path(ARGS[1]).write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf8')
if not result['ok']:
    raise RuntimeError(result.get('error','First preparation failed'))
