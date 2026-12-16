"""Native transforms own a persistent movement source, including PC2 and Undo/Redo.

Synthetic two-piece finite triangles isolate history; no solver-quality claim.
Blender --factory-startup --python test_move_history.py -- <parent> <report>
"""
import sys, json, tempfile, unittest
from pathlib import Path
import bpy
import numpy as np
args=sys.argv[sys.argv.index('--')+1:]
sys.path.insert(0,args[0])
import ac9_cloth_sim as A
from ac9_cloth_sim import piece_move as PM, dress as D, control_basis as CB, store as ST, pattern_view as PV
from ac9_cloth_sim.core import draft as DR, spec as S
A.register()
metrics={}


class MoveHistory(unittest.TestCase):
    def exercise(self, frame, early_notify=False):
        PM.clear()
        ctx=bpy.context
        ctx.preferences.edit.use_global_undo=True
        sp=S.new_spec('History'+str(frame))
        DR.add_polygon(sp,[[0,0],[40,0],[0,40]],name='A')
        DR.add_polygon(sp,[[100,0],[140,0],[100,40]],name='B')
        self.assertEqual(DR.problems(sp,['A','B']),[])
        sp['placement']={n:{'guide':S.FLAT,'flat':{'o':[0,0,100],'R':np.eye(3).tolist()},'anchor':[0,0]} for n in 'AB'}
        ST.new_text(ctx,sp['name']);ST.write(ctx,sp,keep=True)
        PV.rebuild(ctx,*ST.get(ctx),switch_document=True)
        flat=np.array([[0,0],[40,0],[0,40],[100,0],[140,0],[100,40]],float)
        faces=np.array([[0,1,2],[3,4,5]])
        coords=np.c_[flat,np.array([1,4,2,8,2,6])]
        self.assertTrue(np.isfinite(coords).all())
        self.assertGreater(float(np.linalg.norm(np.cross(coords[faces[:,1]]-coords[faces[:,0]],coords[faces[:,2]]-coords[faces[:,0]]),axis=1).min()),0)
        g=D.garment_object(ctx,D.garment_name(sp),flat,faces,np.array([0,1]),coords,['A','B'],editing_basis={'A':CB.RESULT,'B':CB.RESULT})
        with tempfile.TemporaryDirectory() as td:
            initial=coords*.001
            frames=np.stack([initial+[0,0,.016*i/46] for i in range(47)])
            path=str(Path(td)/'test.pc2')
            D.write_pc2(path,frames);D.set_positions(g,frames[-1]);D.attach_cache(ctx,g,path,47)
            ctx.scene.frame_set(frame);ctx.view_layer.update()
            PM.pick(ctx,g,'A');ctx.view_layer.update()
            bpy.ops.ed.undo_push(message='Accepted history fixture')
            def state():
                g=D.garment(ST.get(bpy.context)[0])
                h=PM.handles()[0]
                return (PM._shown(bpy.context,g).copy(),np.array(h.matrix_world),
                        [(m.show_viewport,m.show_render) for m in g.modifiers if m.type=='MESH_CACHE'],
                        g.get(D.FROM_FRAME_PROP),CB.basis(g),bpy.context.scene.frame_current)
            def equal(a,b):
                np.testing.assert_allclose(a[0],b[0],atol=2e-7)
                np.testing.assert_allclose(a[1],b[1],atol=2e-7)
                self.assertEqual(a[2:],b[2:])
            before=state()
            bpy.ops.transform.translate('EXEC_DEFAULT',True,value=(.025,0,0));ctx.view_layer.update()
            moved=state()
            np.testing.assert_allclose(moved[0][:3],before[0][:3]+[.025,0,0],atol=2e-7)
            np.testing.assert_allclose(moved[0][3:],before[0][3:],atol=2e-7)
            if early_notify:
                # Other observers may evaluate the restored scene before the
                # movement owner's undo_post/redo_post callback. Such an update
                # is restoration, not another user transform of the old source.
                def notify(*_):
                    previous=PM._busy[0]
                    PM._busy[0]=True
                    try:bpy.context.view_layer.update()
                    finally:PM._busy[0]=previous
                    ST.invalidate()
                    PM._moved(bpy.context.scene)
                for hooks in (bpy.app.handlers.undo_post,bpy.app.handlers.redo_post):
                    hooks.insert(0,notify)
                    self.addCleanup(lambda hooks=hooks:hooks.remove(notify) if notify in hooks else None)
            bpy.ops.ed.undo();bpy.context.view_layer.update();undone=state();equal(undone,before)
            bpy.ops.ed.redo();bpy.context.view_layer.update();redone=state();equal(redone,moved)
            # A second, different transform has its own single history step.
            bpy.ops.transform.rotate('EXEC_DEFAULT',True,value=.15,orient_axis='Z');bpy.context.view_layer.update()
            rotated=state()
            bpy.ops.ed.undo();bpy.context.view_layer.update();equal(state(),moved)
            bpy.ops.ed.redo();bpy.context.view_layer.update();equal(state(),rotated)
            metrics[str(frame)+('_early_notify' if early_notify else '')]={'undo_max_mm':float(np.abs(undone[0]-before[0]).max()*1000),
                                 'redo_max_mm':float(np.abs(redone[0]-moved[0]).max()*1000),
                                 'move_mm':25,'vertices':len(coords),'health':'healthy synthetic history fixture'}
        PM.clear()

    def test_middle_frame(self):self.exercise(1)
    def test_final_frame(self):self.exercise(47)
    def test_history_evaluation_before_movement_restore(self):self.exercise(47,early_notify=True)

    def test_failed_open_keeps_movement_live(self):
        self.exercise(47)
        ctx=bpy.context
        g=D.garment(ST.get(ctx)[0])
        PM.pick(ctx,g,'A');ctx.view_layer.update()
        with tempfile.TemporaryDirectory() as td:
            invalid=Path(td)/'invalid.blend'
            invalid.write_bytes(b'not a Blender file')
            for path in (Path(td)/'missing.blend',invalid):
                before=PM._shown(ctx,g).copy()
                with self.assertRaises(RuntimeError):bpy.ops.wm.open_mainfile(filepath=str(path))
                self.assertFalse(PM._restoring[0])
                self.assertEqual(D.garment(ST.get(bpy.context)[0]),g)
                bpy.ops.transform.translate('EXEC_DEFAULT',True,value=(.008,0,0))
                bpy.context.view_layer.update()
                after=PM._shown(bpy.context,g)
                np.testing.assert_allclose(after[:3],before[:3]+[.008,0,0],atol=2e-7)
                np.testing.assert_allclose(after[3:],before[3:],atol=2e-7)
        PM.clear()


r=unittest.TextTestRunner().run(unittest.defaultTestLoader.loadTestsFromTestCase(MoveHistory))
Path(args[1]).write_text(json.dumps({'tests':r.testsRun,'failures':[str(t)+e for t,e in r.failures],
                                  'errors':[str(t)+e for t,e in r.errors],'metrics':metrics},indent=2),'utf8')
if not r.wasSuccessful():raise RuntimeError('Move history contract failed')
