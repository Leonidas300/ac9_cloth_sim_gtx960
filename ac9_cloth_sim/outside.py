# SPDX-License-Identifier: GPL-3.0-or-later
"""Move Outside: a piece's current shape moved GAP_MM outward, as it is (user 2026-12-10: the copy and the button need
no careful placement; the user places it again by hand anyway). Nothing is refused for crossing other cloth or
entering the body: it is moved, counted once, and said in one line. Press again to move another GAP_MM.

Outward: a piece that does not wrap the body moves along the mean of its faces' fronts, signed away from the body; one
that wraps it (no such mean, core.born.wraps) moves along the body's surface nearest its center. Distances are world
millimeters. Triangle winding defines a cloth's front."""
from . import messages as MSG
from . import prepare_build as PB
import json
import numpy as np
from mathutils import Vector
from . import selection as SEL
from .core import born as BN


GAP_MM = 8.0           # how far one press of Move Outside moves a piece (and a copy is moved off its original)


def direction(X, T, body, scale=1.0):
    """The unit outward direction of the shape X (world mm, triangles T): see the module. body: a BVH of the body in
    mm (place_settle._bvh_mm), or in its units of `scale` per mm (dress.body_bvh is in metres: 0.001), or None. A
    wrapping piece with no body: zero (not moved)."""
    X = np.asarray(X, float)
    N = BN.vertex_normals(X, T)
    c = X.mean(0)
    near = body.find_nearest(Vector(c * scale)) if body is not None else (None, None, None, None)
    out = np.asarray(near[1], float) if near[0] is not None else None
    if BN.wraps(N):
        return out / np.linalg.norm(out) if out is not None else np.zeros(3)
    d = N.mean(0)
    d /= np.linalg.norm(d)
    if out is not None and float(d @ out) < 0:
        d = -d
    return d


def overlaps(W, T, others, body):
    """(points inside the body, other shapes crossed) of the shape W: counted once where it lands, said, not refused."""
    from . import place_settle as PT
    inside = 0
    if body is not None:
        for p in W:
            q, n, _, _ = body.find_nearest(Vector(p))
            if q is not None and (Vector(p) - q).dot(n) < -1e-4:
                inside += 1
    crossed = sum(1 for X, Tt in others
                  if len(Tt) and PT._crossing_tris(W, T, [(X, Tt)], np.zeros(len(W), bool)).size)
    return inside, crossed


def note(name, inside, crossed):
    """The one line said when a moved piece lands in the body or through other cloth, else None."""
    if not inside and not crossed:
        return None
    if inside and crossed:
        return MSG.message("{0}: {1} points inside the body and through {2} other pieces; move it by hand", name,
                           inside, crossed)
    if inside:
        return MSG.message("{0}: {1} points inside the body; move it by hand", name, inside)
    return MSG.message("{0}: through {1} other pieces; move it by hand", name, crossed)


def snapshot(context, spec, *, preparation=None):
    """Current world shapes with their exact write-back indices, before modifiers."""
    import bpy
    from . import display_state as DS, placed_view as PV, dress as D
    from .core import spec as S
    g = D.garment(spec)
    states = DS.snapshot(spec, g)
    out, raw = {}, None
    obs = PV.objects(spec)
    for name, state in states.items():
        if not state['solid'] or state['source'] != 'placed':
            continue
        ob = obs[name]
        hs = PV.hand_shape(ob)
        if hs is None:
            raise ValueError("The adjusted shape has no pattern correspondence: " + name)
        V, T, X = hs
        # a mirrored matrix turns the cloth's front over, except on a pair's following side (LEAD_PROP): its vertices
        # are written for its leader's matrix mirrored (placed_view.link), so its triangles already face out.
        # Turned over, Move Outside sent it inward through the body (the standard garment's back follower: 9.5 % of
        # its faces outward as read, 2026-12-10)
        if np.linalg.det(np.asarray(ob.matrix_world)[:3,:3]) < 0 and not ob.get(PV.LEAD_PROP):
            T=T[:,::-1]
        if name != ob[PV.PROP]:
            pl_=S.pair_plane(spec,name)
            X=S.mirror_points(X,pl_,S.mirror_center(spec,pl_,name)); T=T[:,::-1]
            pcs={pc['name']:pc for pc in spec['pieces']}
            V=PV.mirror_flat(V,S.Outline(pcs[ob[PV.PROP]]).B,S.Outline(pcs[name]).B,pl_)
        out[name] = dict(X=X,T=T,flat=V,owner='placed',ob=ob)
    if g is not None and any(s['source']=='result' and s['solid'] for s in states.values()):
        raw = D.garment_co(context,g).astype(float)
        M = np.asarray(g.matrix_world)
        W = (raw @ M[:3,:3].T+M[:3,3])*1000
        me = g.data; me.calc_loop_triangles()
        tri = np.asarray([tuple(t.vertices) for t in me.loop_triangles],int)
        faces = np.asarray([t.polygon_index for t in me.loop_triangles],int)
        pa = np.asarray([a.value for a in me.attributes['ac9_piece'].data],int)
        names = json.loads(g['ac9_piece_names'])
        flat=None
        if me.uv_layers:
            flat=np.zeros((len(raw),2))
            loops=np.asarray([loop.vertex_index for loop in me.loops],int)
            uv=np.empty(len(me.loops)*2,np.float32)
            me.uv_layers[0].data.foreach_get('uv',uv)
            flat[loops]=uv.reshape(-1,2).astype(float)*1000
        for j,name in enumerate(names):
            if name not in states or not states[name]['solid'] or states[name]['source']!='result':continue
            T=tri[pa[faces]==j]
            if not len(T):continue
            idx=np.unique(T);inv=np.full(len(raw),-1,int);inv[idx]=np.arange(len(idx))
            T=inv[T]
            if np.linalg.det(M[:3,:3])<0:T=T[:,::-1]
            out[name]=dict(X=W[idx],T=T,idx=idx,flat=flat[idx] if flat is not None else None,owner='result',ob=g)
    # Shapes not materialized yet remain pure guide input until commit.
    missing=[n for n,s in states.items() if s['solid'] and s['source']=='proxy']
    if missing:
        res=D.prepare(context,context.scene.ac9_cloth_sim.mesh_size,shapes_only=True,placed_only=True, preparation=preparation)
        for i,name in enumerate(map(str,res['pat']['names'])):
            if name in missing:
                out[name]=dict(X=np.asarray(res['X'][i],float),T=np.asarray(res['tris'][i]),flat=np.asarray(res['pat'][f'V{i}']),owner='proxy',ob=None)
    return out, g, raw


def move_selected(context, names, *, preparation=None):
    """Move each piece of `names` GAP_MM outward (direction()), as it is; a pair's mirror moves with it. Returns
    {piece: {'distance', 'direction', 'note'}} (note: the one line from note(), or None)."""
    from . import store, placed_view as PV, placement as PL, dress as D, piece_move as PM
    from . import place_seam as PS, place_settle as PT
    from .core import spec as S
    if context.mode != 'OBJECT':
        raise MSG.error(ValueError, "Return to Object Mode before correcting the current shapes")
    spec = store.get(context)[0]
    selected=[ob.name for ob in SEL.objects(context)]
    active=context.view_layer.objects.active.name if context.view_layer.objects.active else None
    backup = PV.PreparedResetBackup(context, spec)
    try:
        with PB.operation(context, owner=preparation, consumer_backup=backup) as preparation:
            shapes,g,raw = snapshot(context,spec, preparation=preparation)
            if not names or any(n not in shapes for n in names):
                raise MSG.error(ValueError, "Select pieces with a current 3D shape first")
            body = context.scene.ac9_cloth_sim.body
            bv = PT._bvh_mm(*PL.body_arrays(context, body)) if body is not None else None
            plans,seen=[],set()
            for n in names:
                row=shapes[n];ob=row['ob']
                key=ob.name if row['owner']=='placed' else n
                if key in seen:continue
                seen.add(key)
                d=direction(row['X'],row['T'],bv)
                plans.append((n,row['X']+d*GAP_MM,dict(distance=GAP_MM if d.any() else 0.0,direction=d.tolist())))
            final={n:r['X'] for n,r in shapes.items()}
            for n,W,_ in plans:
                final[n]=W
                row=shapes[n]
                if row['owner']=='result':
                    for k,r in shapes.items():
                        if k!=n and r['owner']=='result' and np.intersect1d(row['idx'],r['idx']).size:
                            raise MSG.error(ValueError, "The result shares vertices across pieces: separate them before moving")
                if row['owner']=='placed':
                    ob=row['ob'];twin=ob.get(PV.TWIN_PROP)
                    other=twin if n==ob[PV.PROP] else ob[PV.PROP]
                    if twin and other in shapes:
                        pl_=S.pair_plane(spec,other);final[other]=S.mirror_points(W,pl_,S.mirror_center(spec,pl_,other))
            for n,W,num in plans:
                inside,crossed=overlaps(W,shapes[n]['T'],[(final[k],r['T']) for k,r in shapes.items() if k!=n],bv)
                num['note']=note(n,inside,crossed)
            if any(shapes[n]['owner']=='result' for n,_,_ in plans):
                for m in g.modifiers:
                    if m.type=='MESH_CACHE':m.show_viewport=m.show_render=False
                D.set_positions(g,raw)
            proxy=[n for n,_,_ in plans if shapes[n]['owner']=='proxy']
            if proxy:
                spec=PS.objects_for(context,spec,proxy, preparation=preparation)
                for n in proxy:
                    ob=PV.objects(spec).get(n)
                    hs=PV.hand_shape(ob) if ob is not None else None
                    if hs is None or hs[2].shape!=shapes[n]['X'].shape or not np.allclose(hs[2],shapes[n]['X'],atol=1e-3):
                        raise MSG.error(ValueError, "The saved adjusted shape differs from the guide: show it first")
            for n,W,num in plans:
                row=shapes[n];delta=W[0]-row['X'][0]
                if row['owner']=='result':
                    M=np.asarray(g.matrix_world);loc=(W*.001-M[:3,3])@np.linalg.inv(M[:3,:3]).T
                    raw[row['idx']]=loc
                else:
                    ob=row['ob'] if row['owner']=='placed' else PV.objects(spec)[n]
                    if n!=ob[PV.PROP]:delta=delta.copy();delta[S.axis_of(S.pair_plane(spec,n))]*=-1
                    M=ob.matrix_world.copy();M.translation+=Vector(delta*.001);ob.matrix_world=M
            if raw is not None and any(shapes[n]['owner']=='result' for n,_,_ in plans):
                D.set_positions(g,raw)
            sp=PV.sync_pose(context,spec)
            if sp is not None:store.put(context,sp); PB.replan_source(preparation)
            PM.rebase_handles()
            PV.invalidate_shown()
            return {n:num for n,_,num in plans}
    except Exception:
        if backup.can_restore():
            backup.rollback()
            PL.restore_selection(context,selected,active)
        raise
    finally:
        backup.close()
