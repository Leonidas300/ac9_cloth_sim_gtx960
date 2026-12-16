# SPDX-License-Identifier: GPL-3.0-or-later
"""Persistent layout frames, independent of physical shape and of mesh vertex numbering.

The display point is R @ material + t. Only whole-piece editor G/R changes this
frame. Geometry edits remain geometry edits in that material frame. Old files
may recover a translation only from every identified geometric reference.
"""
import copy
import uuid
import numpy as np
from ._i18n import rpt

KEY = 'material_frame'
ATOL_MM = 0.002  # persisted outline coordinates are rounded to 0.0001 mm


class MaterialReferenceError(ValueError):
    """A missing/unproven material reference must never trigger an older-shape retry."""


def _geometry(pc):
    return {k: copy.deepcopy(pc.get(k, [])) for k in ('edges', 'internals')}


_NUMBER = (int, float, np.number)


def _number(x):
    return isinstance(x, _NUMBER)


def _references(pc):
    out = {}
    def visit(value, path):
        if not isinstance(value, (list, tuple, np.ndarray)):
            return
        if len(value) == 2 and _number(value[0]) and _number(value[1]):
            out[path] = np.asarray(value, float).reshape(1, 2)
        else:
            for i, child in enumerate(value):
                visit(child, path + (i,))
    for kind in ('edges', 'internals'):
        for item in pc.get(kind, []):
            for key in ('pts', 'ctrl', 'nodes'):
                if item.get(key):
                    visit(item[key], (kind, item['id'], key))
    return out


def legacy_translation(old, new):
    """new - old, only for identical identified geometry, proven at every sample.

    This is deliberately not a bounding-box fit, a rotation fit or a mesh-count test.
    New/missing/reversed edges, changed handles and local edits invalidate recovery.
    """
    a = _references(old)
    # the same lines read the same points: a piece the edit did not touch is read once (2026-12-10)
    b = a if all(old.get(k, []) == new.get(k, []) for k in ('edges', 'internals')) else _references(new)
    if not a or a.keys() != b.keys() or any(a[k].shape != b[k].shape for k in a):
        return None
    p, q = np.vstack(list(a.values())), np.vstack([b[k] for k in a])
    if not np.isfinite(p).all() or not np.isfinite(q).all() or np.linalg.matrix_rank(p - p.mean(0), tol=ATOL_MM) < 2:
        return None
    d = (q - p).mean(0)
    return d if np.max(np.abs(q - p - d)) <= ATOL_MM else None


def frame(pc):
    value = pc.get(KEY)
    if value is None:
        return None
    try:
        r, t = np.asarray(value['R'], float), np.asarray(value['t'], float)
        if (value['schema'] != 1 or not isinstance(value['id'], str) or r.shape != (2, 2) or t.shape != (2,)
                or not np.isfinite(r).all() or not np.isfinite(t).all()
                or not np.allclose(r @ r.T, np.eye(2), atol=1e-9, rtol=0)
                or abs(np.linalg.det(r) - 1) > 1e-9 or not np.isfinite(value['angle'])):
            raise MaterialReferenceError()
        return value
    except (KeyError, TypeError, ValueError):
        raise MaterialReferenceError(rpt('{0}: invalid pattern-to-cloth correspondence', pc.get('name'))) from None


def record(pc, R, t, angle):
    """Compose a known whole-piece editor operation BEFORE changing its geometry."""
    old = frame(pc)
    if old is None:
        old = {'schema': 1, 'id': uuid.uuid4().hex, 'R': np.eye(2).tolist(), 't': [0., 0.],
               'angle': 0., 'revision': 0, 'seed': _geometry(pc)}
    pc[KEY] = dict(old, R=(R @ np.asarray(old['R'])).tolist(),
                   t=(R @ np.asarray(old['t']) + t).tolist(),
                   angle=float(old['angle']) + float(angle), revision=int(old['revision']) + 1)


def require_layout_generation(saved, pc):
    """A shape's flat points must use the editor source frame, including its translation.

    An identity frame may be established at the first geometry edit. A rejected
    organization operation cannot be adopted merely because its angle later cancels.
    """
    a, b = frame({KEY: saved, 'name': pc['name']}), frame(pc)
    r0, t0, angle0 = (np.asarray(a['R']), np.asarray(a['t']), a['angle']) if a else (np.eye(2), np.zeros(2), 0.)
    r1, t1, angle1 = (np.asarray(b['R']), np.asarray(b['t']), b['angle']) if b else (np.eye(2), np.zeros(2), 0.)
    if (a and (not b or a['id'] != b['id'])
            or abs(angle1 - angle0) > 1e-9
            or not np.allclose(r0, r1, atol=1e-9, rtol=0)
            or not np.allclose(t0, t1, atol=1e-6, rtol=0)):
        raise MaterialReferenceError(rpt('{0}: the pattern-to-cloth correspondence is unverified; previous shape kept. Back to Adjusted Shape, then Update 3D', pc['name']))


def begin_edit(old_spec, new_spec, names=None, sources=None):
    """Establish a baseline before the first geometry edit, not only at the first G/R.

    The caller owns a private candidate and its pre-edit spec. The source record
    is never rewritten; saving the candidate retains this baseline through reload.
    """
    old = {p['name']: p for p in old_spec['pieces']}
    for pc in new_spec['pieces']:
        if names is not None and pc['name'] not in names:
            continue
        source = old.get(pc['name'])
        if source is not None and frame(pc) is None:
            if frame(source) is not None:
                pc[KEY] = copy.deepcopy(source[KEY])
            else:
                baseline = copy.deepcopy(source)
                record(baseline, np.eye(2), np.zeros(2), 0.)
                pc[KEY] = baseline[KEY]
    if sources:
        current = {p['name']: p for p in new_spec['pieces']}
        # Both halves get a new material region. A later cut may start from either half.
        # The old name alone cannot identify the original surface: the retained half reuses it.
        for parent in set(sources.values()):
            original = current[parent][KEY]
            path = region_path(parent, original) or [[parent, None]]
            for child in [parent, *(n for n, src in sources.items() if src == parent)]:
                current[child][KEY] = dict(original, regions=[[child, uuid.uuid4().hex], *path])


def region_path(name, material_frame):
    path = material_frame.get('regions') if isinstance(material_frame, dict) else None
    # A normal clone can copy arbitrary piece properties. Its name is a new material owner.
    if (isinstance(path, list) and path and
            all(isinstance(entry, list) and len(entry) == 2 and isinstance(entry[0], str)
                and (entry[1] is None or isinstance(entry[1], str)) for entry in path)
            and path[0][0] == name):
        return path
    return ()


def split_sources(spec, available):
    """Only a region that still contains the child can stand in for it.

    available maps names to their published region IDs (None for pre-split shapes).
    Once all children have appeared this returns no pending ownership, including after reload/undo.
    """
    result = {}
    for pc in spec['pieces']:
        n = pc['name']
        if n in available:
            continue
        for parent, region in region_path(n, pc.get(KEY))[1:]:
            if parent in available and available[parent] == region:
                result[n] = parent
                break
    return result


def region_id(name, material_frame):
    path = region_path(name, material_frame)
    return path[0][1] if path else None


def correspondence(old, new):
    """(R,t,layout_angle) mapping NEW display points into OLD display coordinates.

    None means a normal shape edit, not evidence of organization motion. No
    ambiguous legacy rotation is inferred. The seed bridges the first tracked
    operation to an older result without discarding preexisting geometry edits.
    """
    a, b = frame(old), frame(new)
    if a is not None and b is not None:
        if a['id'] != b['id']:
            raise MaterialReferenceError(rpt('{0}: the pattern and cloth have different material references', new.get('name')))
        r = np.asarray(a['R']) @ np.asarray(b['R']).T
        return r, np.asarray(a['t']) - r @ np.asarray(b['t']), float(b['angle']) - float(a['angle'])
    if a is None and b is not None:
        # The seed records the old display coordinate system at the first tracked edit.
        d = legacy_translation(old, b['seed'])
        if d is None:
            raise MaterialReferenceError(rpt('{0}: the saved material reference cannot be verified; previous shape kept', new.get('name')))
        offset = -d
        r = np.asarray(b['R']).T
        return r, offset - r @ np.asarray(b['t']), float(b['angle'])
    if a is not None:
        raise MaterialReferenceError(rpt('{0}: the saved material reference is missing; previous shape kept', new.get('name')))
    d = legacy_translation(old, new)
    return None if d is None else (np.eye(2), -d, 0.)


def map_points(points, mapping):
    return np.asarray(points, float) if mapping is None else np.asarray(points, float) @ mapping[0].T + mapping[1]


def map_piece(pc, mapping):
    """A private geometry view for existing edit-transfer algorithms; never a spec write."""
    out = copy.deepcopy(pc)
    def visit(value):
        if not isinstance(value, (list, tuple)):
            return value
        if len(value) == 2 and _number(value[0]) and _number(value[1]):
            return map_points([value], mapping)[0].tolist()
        return [visit(child) for child in value]
    for kind in ('edges', 'internals'):
        for item in out.get(kind, []):
            for key in ('pts', 'ctrl', 'nodes'):
                if item.get(key):
                    item[key] = visit(item[key])
    return out


def _identity(mapping):
    r, t, angle = mapping
    return angle == 0 and not np.any(t) and np.array_equal(r, np.eye(2))


def normalized_target(old_spec, new_spec, pattern, sources=None):
    """New geometry/mesh in each source piece's OLD display frame, plus correspondence records."""
    old = {p['name']: p for p in old_spec['pieces']}
    spec, pat, maps = copy.deepcopy(new_spec), dict(pattern), {}
    names = list(map(str, pattern['names']))
    for i, pc in enumerate(spec['pieces']):
        n = pc['name']; src = n if n in old else (sources or {}).get(n)
        if src not in old:
            continue
        mapping = correspondence(old[src], pc)
        if mapping is None:
            continue
        maps[n] = mapping
        if _identity(mapping):
            # a piece not moved in the layout (most of them on a G of one piece): already a copy, nothing to map
            # (mapping it copied and walked every piece of the pattern on each edit, 2026-12-10)
            continue
        spec['pieces'][i] = map_piece(pc, mapping)
        if n in names:
            key = f'V{names.index(n)}'
            pat[key] = map_points(pattern[key], mapping)
        pl = spec.get('placement', {}).get(n)
        if pl and 'anchor' in pl:
            pl['anchor'] = map_points([pl['anchor']], mapping)[0].tolist()
    return spec, pat, maps


def landmarks(old_flat, old_world, new_flat, new_world, tolerance=ATOL_MM):
    """Independent shared-point check: no triangle mapper and no vertex-order assumption."""
    a, b = np.asarray(old_flat, float), np.asarray(new_flat, float)
    def keys(points):
        q = np.ascontiguousarray(np.rint(points / (4 * tolerance)), dtype=np.int64)
        return q.view(np.dtype([('x', np.int64), ('y', np.int64)])).reshape(-1)
    _, ia, ib = np.intersect1d(keys(a), keys(b), return_indices=True)
    valid = np.linalg.norm(a[ia] - b[ib], axis=1) <= tolerance
    d = np.linalg.norm(np.asarray(old_world)[ia[valid]] - np.asarray(new_world)[ib[valid]], axis=1)
    return {'count': len(d), 'max_mm': float(d.max()) if len(d) else None, 'checked': bool(len(d))}
