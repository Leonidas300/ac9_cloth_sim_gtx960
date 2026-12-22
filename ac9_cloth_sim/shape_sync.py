# SPDX-License-Identifier: GPL-3.0-or-later
"""Operation-owned material synchronization shared by Update 3D, folds and run starts."""
from . import messages as MSG
from dataclasses import dataclass
from contextlib import contextmanager
import json
import hashlib
import numpy as np
from .i18n import tx


class SyncError(ValueError):
    """Required material was not updated; a consumer must not continue with the old shape."""


def _topology_error(name):
    return MSG.error(SyncError, "{0}: saved mesh triangles do not match the material reference; previous shape kept. Use Back to Placed Shape to discard hand adjustments and place this piece again", name)


@contextmanager
def material_candidate(name):
    """A failed private construction has no published owner and must leave no datablock."""
    import bpy
    me = bpy.data.meshes.new(name)
    try:
        yield me
    except BaseException:
        bpy.data.meshes.remove(me)
        raise


def topology_key(triangles, count):
    t = np.asarray(triangles, np.int64).reshape(-1, 3)
    if len(t):
        # Face order is immaterial; winding and vertex correspondence are not.
        # each row rolled to start at its smallest index, all rows at once (one np.roll per row: 0.6 s on a
        # 30 000-triangle piece)
        k = t.argmin(1)[:, None]
        t = np.take_along_axis(t, (k + np.arange(3)) % 3, 1)
        t = t[np.lexsort(t.T[::-1])]
    return hashlib.sha256(np.asarray([count], np.int64).tobytes() + t.tobytes()).hexdigest()


def mesh_triangles(me):
    """The mesh's triangles (n, 3) in polygon order, or None when a polygon is not a triangle. Read as one array: a
    Python tuple per polygon took most of a fine piece's update."""
    count = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get('loop_total', count)
    if (count != 3).any():
        return None
    t = np.empty(len(count) * 3, np.int32)
    me.polygons.foreach_get('vertices', t)
    return t.reshape(-1, 3).astype(np.int64)


def mesh_matches(ob, flat, triangles):
    from . import placed_view as PV
    if not PV.layout_matches(ob, flat):
        return False
    t = mesh_triangles(ob.data)
    if t is None:
        return False
    want = np.asarray(triangles, np.int64).reshape(-1, 3)
    n = len(ob.data.vertices)
    return n == len(flat) and (np.array_equal(t, want) or topology_key(t, n) == topology_key(want, n))


def stamp_mesh(me, triangles, count):
    """Issue evidence from the actual private output, after validating its input elsewhere.

    Never use this to accept an existing live source: that would certify an unknown edit.
    """
    t = mesh_triangles(me)
    if t is None:
        raise ValueError('Material output must contain triangles only')
    actual = topology_key(t, len(me.vertices))
    want = np.asarray(triangles, np.int64).reshape(-1, 3)
    if not (len(me.vertices) == count and np.array_equal(t, want)) and actual != topology_key(want, count):
        raise ValueError('Material output differs from its validated construction')
    me['ac9_material_topology'] = actual
    me['ac9_material_topology_schema'] = 1


def legacy_topology_proven_mesh(me, name, spec, prepared, *, twin=None, linked=False):
    """An old record can be replaced only by exact current canonical material evidence.

    A stale reversed record additionally needs a real linked pair whose canonical
    triangles explain that old record. New records never use this compatibility path.
    This proves the present state, not which historical operation produced it.
    """
    from . import placed_view as PV
    from .core import spec as S
    if me.get('ac9_material_topology_schema') is not None:
        return False
    names = list(map(str, prepared['pat']['names']))
    if name not in names:
        return False
    i = names.index(name)
    from .core.shape_source import same_layout, CARRY_ATOL
    flat = me.attributes.get(PV.FLAT_ATTR)
    if flat is None or flat.data_type != 'FLOAT2' or flat.domain != 'POINT':
        return False
    v = np.empty(len(flat.data)*2);flat.data.foreach_get('vector',v)
    if (not same_layout(v.reshape(-1,2), prepared['pat'][f'V{i}'],atol=CARRY_ATOL)
            or (surface := mesh_triangles(me)) is None or topology_key(surface,len(me.vertices))
            != topology_key(prepared['tris'][i],len(prepared['pat'][f'V{i}']))):
        return False
    saved = me.get('ac9_material_topology')
    if saved is None:
        return True  # Old unrecorded surfaces must also prove every point and triangle.
    if (twin not in names or {name, twin} not in [set(p) for p in S.placement_pairs(spec)]
            or not linked):
        return False
    j = names.index(twin)
    ts = prepared['pat'].get('twin_src')
    if ts is None or not (int(ts[i]) == j or int(ts[j]) == i):
        return False
    triangles = np.asarray(prepared['tris'][i], np.int64)
    return (saved == topology_key(prepared['tris'][j], len(prepared['pat'][f'V{j}']))
            and saved == topology_key(triangles[:, ::-1], len(me.vertices)))


def read_material_data(me, name, *, expected_vertices=None, matrix=None):
    """Validate structure and finite material data before any compatibility allocation."""
    from . import placed_view as PV
    n = len(me.vertices)
    flat, gen = me.attributes.get(PV.FLAT_ATTR), me.attributes.get(PV.GEN_ATTR)
    invalid = (not n or expected_vertices not in (None, n) or flat is None or gen is None
               or len(flat.data) != n or len(gen.data) != n
               or flat.domain != 'POINT' or flat.data_type != 'FLOAT2'
               or gen.domain != 'POINT' or gen.data_type != 'FLOAT_VECTOR'
               or (t := mesh_triangles(me)) is None)
    if invalid:
        raise MSG.error(SyncError, "{0}: material coordinates or triangles are invalid; previous shape kept", name)
    v = np.empty(n * 2); flat.data.foreach_get('vector', v); v = v.reshape(-1, 2)
    x = np.empty(n * 3); me.vertices.foreach_get('co', x); x = x.reshape(-1, 3)
    if matrix is not None:
        x = (np.c_[x, np.ones(n)] @ np.asarray(matrix).reshape(4, 4).T)[:, :3]
    x = x * 1000.
    generated = np.empty(n * 3); gen.data.foreach_get('vector', generated)
    ab, ac = v[t[:, 1]]-v[t[:, 0]], v[t[:, 2]]-v[t[:, 0]]
    if (not len(t) or not np.isfinite(v).all() or not np.isfinite(x).all() or not np.isfinite(generated).all()
            or len(np.unique(np.round(v, 6) @ (1, 1j))) != n
            or (np.abs(ab[:,0]*ac[:,1]-ab[:,1]*ac[:,0]) < 1e-10).any()
            or (np.linalg.norm(np.cross(x[t[:, 1]]-x[t[:, 0]], x[t[:, 2]]-x[t[:, 0]]), axis=1) < 1e-8).any()):
        raise MSG.error(SyncError, "{0}: material coordinates or triangles are invalid; previous shape kept", name)
    return v, t, x


def require_topology(me, name, triangles):
    stamp = me.get('ac9_material_topology')
    schema = me.get('ac9_material_topology_schema')
    if schema not in (None, 1) or (schema is not None and stamp is None) or (stamp is not None and stamp != topology_key(triangles, len(me.vertices))):
        raise _topology_error(name)


def require_mesh(me, name, *, expected_vertices=None, matrix=None):
    """Legacy read compatibility does not grant permission to issue new evidence."""
    result = read_material_data(me,name,expected_vertices=expected_vertices,matrix=matrix)
    require_topology(me,name,result[1])
    return result


def require_input(me, name, *, expected_vertices=None, matrix=None, spec=None, prepared=None, twin=None, linked=False):
    """Validate a surface before an official writer transforms/certifies its material."""
    result = read_material_data(me,name,expected_vertices=expected_vertices,matrix=matrix)
    try:
        require_topology(me,name,result[1])
        if me.get('ac9_material_topology') is not None:
            return result
    except SyncError:
        if me.get('ac9_material_topology_schema') is not None:
            raise
    if (spec is None or prepared is None or not legacy_topology_proven_mesh(me,name,spec,prepared,twin=twin,linked=linked)):
        raise _topology_error(name)
    return result


def require_write_source(ob, *, spec=None, prepared=None, material_target=None):
    import bpy
    from . import placed_view as PV, store, dress as DR
    from .core import spec as S, material_frame as MF
    PV.sync_edit(ob)
    spec = spec if spec is not None else store.get(bpy.context)[0]
    pc = S.piece_index(spec).get(ob.get(PV.PROP)) if spec is not None else None
    if pc is not None:
        saved_frame=json.loads(ob.data.get('ac9_material_frame','null'))
        MF.require_layout_generation(saved_frame,pc)
        if MF.region_path(pc['name'],saved_frame)!=MF.region_path(pc['name'],pc.get(MF.KEY)):
            from . import draft_tool as DT
            pending=DT.pending_sources(bpy.context)
            target=S.piece_index(spec).get(material_target)
            old_region=MF.region_id(pc['name'],saved_frame)
            target_path=MF.region_path(material_target,target.get(MF.KEY)) if target is not None else ()
            # A split keeps the old parent shape until both current regions
            # have been transferred. Only that pending source may stand in for
            # an explicitly recorded ancestor; ordinary control changes cannot.
            proven_parent=(material_target is not None and pc['name'] in pending.values()
                           and pending.get(material_target,material_target)==pc['name']
                           and [pc['name'],old_region] in target_path[1:])
            if not proven_parent:
                raise ValueError('AC9 cannot transform a retained material region that is not current')
    # The usual stamped input does not build another garment merely to validate it.
    data = read_material_data(ob.data,str(ob.get(PV.PROP,ob.name)),expected_vertices=ob.get(PV.NV_PROP))
    try:
        require_topology(ob.data,str(ob.get(PV.PROP,ob.name)),data[1])
        if ob.data.get('ac9_material_topology') is not None:return data
    except SyncError:
        if ob.data.get('ac9_material_topology_schema') is not None:raise
    if prepared is None:
        prepared = DR.prepare(bpy.context,bpy.context.scene.ac9_cloth_sim.mesh_size,shapes_only=True,placed_only=True)
    return require_input(ob.data,str(ob.get(PV.PROP,ob.name)),expected_vertices=ob.get(PV.NV_PROP),
                         spec=spec,prepared=prepared,twin=ob.get(PV.TWIN_PROP),linked=any(m.type=='MIRROR' for m in ob.modifiers))


def require_source(ob):
    """A position-only edit is usable; missing coordinates or changed vertex identity is not."""
    from . import placed_view as PV
    PV.sync_edit(ob)
    return require_mesh(ob.data, str(ob.get(PV.PROP, ob.name)),
                        expected_vertices=ob.get(PV.NV_PROP), matrix=ob.matrix_world)


def require_fold_source(ob):
    from . import place_fold as PF, placed_view as PV
    require_source(ob)
    if PV.has_edits(ob) and PF.folded(ob):
        raise MSG.error(SyncError, "{0}'s adjusted shape was edited vertex by vertex: Back to Placed Shape first", ob.get(PV.PROP))


@dataclass
class Result:
    prepared: dict | None
    updated: tuple = ()
    unchanged: tuple = ()
    deferred: tuple = ()
    note: str = ''


def _consume_if_complete(context, prepared):
    from . import placed_view as PV, store, dress as DR, draft_tool as DT
    spec = store.get(context)[0]
    if spec is None or not context.scene.ac9_cloth_sim.sync_pending:
        return
    # A partial placed-shape operation cannot consume a pending transfer of the dressed result.
    g = DR.garment(spec)
    if g is not None and DR.job_of(g):
        return
    from . import control_basis as CB
    targets = CB.contexts(context, spec)
    garment = DR.garment(spec)
    result_storage = set(CB.names(garment)) if DR.has_result(garment) or DR.job_of(garment) else set()
    enabled = {p['name'] for p in spec['pieces'] if p.get('enabled', True)}
    names = list(map(str, prepared['pat']['names']))
    present = PV.objects(spec)
    if any(n not in present for n in spec.get('placement',{})
           if n in names and n in enabled and n not in result_storage
           and targets.get(n, {}).get('storage') != 'garment'):
        return
    for name, ob in present.items():
        if ob.get(PV.PROP) != name or name not in enabled:
            continue
        if name not in names or not mesh_matches(ob, prepared['pat'][f'V{names.index(name)}'], prepared['tris'][names.index(name)]):
            return
        from . import place_fold as PF
        if not _fold_plan(context, spec, name, PF.folded(ob), prepared)[1]:
            return
    DT.drop_pending(context)


def line_can_turn(context, spec, name, line, prepared=None):
    """Use the placement fold's existing mesh partition; a partial line remains simulation-only."""
    from . import place_fold as PF, dress as DR, fold_sides as FS
    from .core import spec as S, fold_hand as FH
    effective = PF._effective(context, spec)
    if prepared is None:
        pm = FS.piece_mesh(context, effective, name)
        if pm is None:return False
        pat, names, i, triangles = pm
    else:
        pat = prepared['pat']; names = list(map(str, pat['names']))
        if name not in names:return False
        i = names.index(name); triangles = prepared['tris'][i]
    fid = DR._fold_fid(pat, name, str(line))
    pc = S.piece_index(effective).get(name, {})
    il = next((l for l in pc.get('internals', []) if str(l.get('id')) == str(line)), None)
    if fid is None or il is None or len(il.get('pts', ())) < 2:return False
    ab = PF.line_split(effective, pat, i, name, str(line), triangles)[0]     # with the lines running on (chain)
    return bool(ab is not None and PF.cuts_apart(len(pat[f'V{i}']), triangles, ab[0], ab[1][0], ab[1][1]))


def _fold_plan(context, spec, name, history, prepared=None):
    """Desired placed folds, in the order already applied, followed by newly requested turns."""
    from . import place_fold as PF
    effective = PF._effective(context, spec)
    desired = {}
    for f in effective.get('folds', []):
        if (f.get('piece') == name and f.get('deg') and
                (f.get('side') in ('A', 'B') or (f.get('side') is None and
                 any(str(h['line']) == str(f['line']) for h in history)))):
            if line_can_turn(context, effective, name, f['line'], prepared):
                desired[str(f['line'])] = f
        elif f.get('seam') and f.get('deg'):
            sm = next((s for s in effective.get('seams', []) if s['id'] == f['seam']), None)
            if sm and PF.seam_turn(effective, sm) == name:
                desired[PF.SEAM_KEY + str(f['seam'])] = f
    order = [str(h['line']) for h in history]
    order += [line for line in desired if line not in order]
    plan = [dict(line=line, deg=float(desired[line]['deg'])) for line in order if line in desired]
    matches = len(history) == len(plan) and all(
        str(h['line']) == p['line'] and abs(float(h['deg'])-p['deg']) < 1e-6
        for h, p in zip(history, plan))
    return plan, matches


def refresh(context, spec, names, *, prepared=None, preparation=None, sync_folds=True):
    """Update a required set atomically, preserving position edits and fold input snapshots."""
    from . import dress as DR, placed_view as PV, prepare_build as PB, store, draft_tool as DT
    if preparation is None:
        try:
            with DR.preparation(context) as owner:
                return refresh(context, spec, names, prepared=prepared, preparation=owner, sync_folds=sync_folds)
        except Exception:
            context.scene.ac9_cloth_sim.sync_pending = True
            raise
    active = getattr(preparation, '_shape_sync_active', set())
    obs = PV.objects(spec)
    sources = DT.pending_sources(context)
    requested = set(names)
    requested |= {n for n,src in sources.items() if src in requested and n in spec.get('placement',{})}
    # A linked half reads the mesh of its physical owner; do not treat it as another source.
    requested |= {obs[n].get(PV.PROP) for n in tuple(requested) if n in obs}
    from . import placement as PL
    requested = set(PL.with_pairs(spec, requested))
    from . import control_basis as CB
    targets = CB.contexts(context, spec)
    garment = DR.garment(spec)
    result_storage = set(CB.names(garment)) if DR.has_result(garment) or DR.job_of(garment) else set()
    enabled = {p['name'] for p in spec['pieces'] if p.get('enabled', True)}
    requested &= enabled
    requested -= {n for n in requested if n not in obs and
                  (n in result_storage or sources.get(n) in result_storage
                   or (result_storage and sources.get(n) not in obs)
                   or targets.get(n, {}).get('storage') == 'garment')}
    missing = {n for n in requested if n in spec.get('placement',{}) and n not in obs}
    unknown = [n for n in missing if sources.get(n) not in obs or obs[sources[n]].get(PV.PROP) != sources[n]]
    if unknown:
        context.scene.ac9_cloth_sim.sync_pending = True
        raise MSG.error(SyncError, "adjusted shape not updated: {0}", ', '.join(sorted(unknown)))
    todo = sorted(n for n in requested if ((n in obs and obs[n].get(PV.PROP) == n) or n in missing) and n not in active)
    if not todo:
        return Result(prepared)
    source_owner = store.edit_owner(context)
    backup = PV.PreparedResetBackup(context, spec); backup.preparation_owner = preparation
    staged = []
    try:
        PV.require_layout_generations(spec, set(todo))
        legacy = []
        for n in todo:
            ob = obs[n] if n in obs else obs[sources[n]]
            try:
                require_source(ob)
                if ob.data.get('ac9_material_topology') is None:
                    legacy.append(ob)
            except SyncError:
                # A bad GEN/flat/shape is not a legacy topology problem.
                read_material_data(ob.data,str(ob.get(PV.PROP)),expected_vertices=ob.get(PV.NV_PROP),matrix=ob.matrix_world)
                # Build canonical proof without consuming/replacing this source.
                if ob.data.get('ac9_material_topology_schema') is not None:
                    raise
                legacy.append(ob)
        res = prepared if prepared is not None else DR.prepare(context, context.scene.ac9_cloth_sim.mesh_size,
                    shapes_only=True, placed_only=True, preparation=preparation)
        for ob in dict.fromkeys(legacy):
            if not legacy_topology_proven_mesh(ob.data,ob.get(PV.PROP),spec,res,twin=ob.get(PV.TWIN_PROP),linked=any(m.type=='MIRROR' for m in ob.modifiers)):
                raise _topology_error(ob.get(PV.PROP))
            # Never write into an external/shared owner. The enclosing operation
            # backup restores this evidence too if any later participant refuses.
            private = PV.private_material_copy(ob.data)
            try:
                private.use_fake_user=False
                private.pop(PV.KEEP_PROP,None);private.pop(PV.BEFORE_SEAM_PROP,None)
                i = list(map(str, res['pat']['names'])).index(ob.get(PV.PROP))
                stamp_mesh(private, res['tris'][i], len(res['pat'][f'V{i}']))
                require_mesh(private, str(ob.get(PV.PROP)), expected_vertices=ob.get(PV.NV_PROP), matrix=ob.matrix_world)
            except Exception:
                import bpy
                bpy.data.meshes.remove(private)
                raise
            old = ob.data
            ob.data = private
            if old.users == 0:
                import bpy
                bpy.data.meshes.remove(old)
        nm = list(map(str, res['pat']['names']))
        updated, unchanged, deferred = [], [], []
        fp = PL.body_fingerprint(context)
        from . import place_fold as PF
        histories = {}; legacy_body = []
        for n in todo:
            ob = obs[n] if n in obs else obs[sources[n]]
            creating = n not in obs
            if n not in nm:
                deferred.append(n); continue
            i = nm.index(n); V, T = np.asarray(res['pat'][f'V{i}']), np.asarray(res['tris'][i])
            by_rule = not creating and not PV.is_moved(ob)
            history = PF.folded(ob)
            plan, folds_match = _fold_plan(context, spec, n, history, res) if sync_folds else (history, True)
            geometry_matches = not creating and mesh_matches(ob, V, T) and (not by_rule or ob.get(PV.BODY_PROP, fp) == fp)
            if geometry_matches and folds_match:
                if by_rule and PV.BODY_PROP not in ob:legacy_body.append(ob)
                unchanged.append(n); continue
            if creating and history:
                raise MSG.error(SyncError, "{0}: the shape before its fold is missing; previous shape kept", n)
            if history:
                require_fold_source(ob)
                for k in range(len(history)):
                    a = ob.data.attributes.get(f'{PF.BEFORE_ATTR}{k}')
                    if a is None or len(a.data) != len(ob.data.vertices):
                        raise MSG.error(SyncError, "{0}: the shape before its fold is missing; previous shape kept", n)
            if history or plan:
                histories[n] = plan
            if geometry_matches:
                continue
            if by_rule:
                Xi = np.asarray(res['X'][i], float)
                candidate = PV._mesh(ob.data.name, V, T, Xi, np.zeros(3))
                local = PV.generated_co(ob, Xi * PV.MM, inverse=True)
                candidate.vertices.foreach_set('co', local.astype(np.float32).ravel())
                for material in ob.data.materials:candidate.materials.append(material)
            else:
                candidate = PV.remesh_candidate(ob, V, T, extend=True, material_target=n)
            from .core import material_frame as MF
            pc = next(p for p in spec['pieces'] if p['name'] == n)
            candidate['ac9_material_frame'] = json.dumps(pc.get(MF.KEY), sort_keys=True)
            staged.append((n, ob, candidate, V, T))
            co = np.empty(len(candidate.vertices)*3); candidate.vertices.foreach_get('co', co)
            c = co.reshape(-1, 3)
            if not np.isfinite(c).all() or (np.linalg.norm(np.cross(c[T[:,1]]-c[T[:,0]],c[T[:,2]]-c[T[:,0]]),axis=1)<1e-14).any():
                raise MSG.error(SyncError, "{0}: material coordinates or triangles are invalid; previous shape kept", n)
        source_owner.require(context)
        for ob in legacy_body:ob[PV.BODY_PROP] = fp
        for n, ob, candidate, V, T in staged:
            if n not in obs:
                import bpy
                source = ob
                ob = source.copy(); ob.data = candidate; ob.name = PV.PREFIX+n
                PV._tag(ob,spec,n,V)
                for key in (PV.ORG_PROP,PV.ORIGIN_SHIFT_PROP,PV.GEN_FRAME_PROP):
                    if key in source:ob[key]=source[key]
                for key in (PV.TWIN_PROP,PV.LEAD_PROP,PV.FOLLOWER_PROP):ob.pop(key,None)
                for modifier in list(ob.modifiers):
                    if modifier.type=='MIRROR':ob.modifiers.remove(modifier)
                for constraint in list(ob.constraints):
                    if constraint.name=='AC9_Pair':ob.constraints.remove(constraint)
                PV._collection(context).objects.link(ob);obs[n]=ob
            PV.publish_remesh(ob, candidate, V, T)
            if not PV.is_moved(ob):ob[PV.BODY_PROP] = fp
            updated.append(n)
        if updated:
            PV.center_control_origins(context, spec, [obs[n] for n in updated])
        # Reapply existing folds from the mapped pre-fold shape in their saved order, never add another 90 degrees.
        preparation._shape_sync_active = active | set(todo)
        try:
            for n, history in histories.items():
                ob = PV.objects(spec)[n]
                if PF.folded(ob) and not PF._unfold(ob, PF.folded(ob), 0):
                    raise MSG.error(SyncError, "{0}: the shape before its fold is missing; previous shape kept", n)
                effective = PF._effective(context, store.get(context)[0])
                for fold in history:
                    line = fold['line']
                    if str(line).startswith(PF.SEAM_KEY):
                        sid = str(line)[len(PF.SEAM_KEY):]
                        f = next((f for f in effective.get('folds',[]) if f.get('seam')==sid),None)
                    else:
                        p,l = PF.FR.origin(effective,n,line)
                        f = next((f for f in effective.get('folds',[]) if f.get('piece')==p and f.get('line')==l),None)
                    if f is None or f.get('side')=='NONE' or not f.get('deg'):continue
                    answer = PF.refold(context,n,line,float(f['deg']),prepared=res,preparation=preparation)
                    if answer is not None and not answer[0]:raise SyncError(answer[1])
        finally:
            preparation._shape_sync_active = active
        preparation.after_commit(('shape_sync', context.scene.as_pointer()), lambda: _consume_if_complete(context, res))
        return Result(res, tuple(updated), tuple(unchanged), tuple(deferred))
    except Exception as exc:
        backup.rollback()
        context.scene.ac9_cloth_sim.sync_pending = True
        if isinstance(exc, SyncError):raise
        raise SyncError(str(exc)) from exc
    finally:
        for _, ob, candidate, _, _ in staged:
            try:
                if candidate.users == 0:
                    import bpy
                    bpy.data.meshes.remove(candidate)
            except ReferenceError:
                pass  # A rolled-back published candidate was already retired by its owner.
        backup.close()

