# SPDX-License-Identifier: GPL-3.0-or-later
"""The one way a piece born from a 2D pattern operation shows in 3D (user 2026-12-08: "2D で生まれた図形は、生まれた所の
3D の形に出る"): Clone as Pattern, Duplicate and Mirror Copy call records() on their candidate before it is published
and show() after. Nothing else writes a born piece's 3D shape.

records(): the new piece's placement is its original's (a pair's follower: as mirror_twins makes it) with the anchor
carried into its own layout, plus the born record (core/born.py) -- drawn and simulated under "a piece without a
placement is not". show(): its placed object made, its shape written on the original's shape now (a placed object as
shown, else the dressed garment as shown, else the rule: place_seam.shapes, as Part to Seam reads it) through
place_seam.write_shape (the origin put back on the shape there) moved outside.GAP_MM outward as it is, and marked
placed_view.BORN_PROP:
a placed piece the user's (placed_view.is_moved), so a run starts it from the screen, not on its guide's cylinder. Then
landing in the body or through other cloth is said in one line, not avoided (the user places it again by hand).
After it is shown a born piece is a piece of its own, like one moved by hand: it does not follow its original when that
one is placed again or the body changes (user 2026-12-10: no automatic work the user cannot see for a small
convenience; the 2026-12-08 answer b-2 taken back, DECISIONS cloth-sim-born-in-3d-answers-2026-12-10).
follow(): one born while a simulation ran (not shown then) is shown before the next run reads the screen
(dress.screen_ready) or at 3D Update."""
import json
import numpy as np

from . import messages as MSG
from .core import born as BN
from .core import spec as S
from .core import draft as D
from .i18n import tx



def births_for_copies(spec, made, kind, sources=None):
    """{new piece: {'from', 'map', 'mirror'?}} for the copies `made` ({source key: new piece}) in the published spec.
    kind: 'shape' (made {(piece, line): new}: the new piece is the closed internal shape `line` of `piece`), 'piece'
    (made {piece: copy}) or 'mirror' (made {piece: its mirrored twin})."""
    out = {}
    for key, child in made.items():
        cc = D.piece_center(D.piece(spec, child))
        if kind == 'shape':
            parent, line = key
            out[child] = {'from': parent, 'map': BN.shift_map(cc, D.group_center(spec, lines=[(parent, line)]))}
            # the piece is the line's points shifted (core/draft.clone_shape): its first corner on the line's vertex
            # (two box centers differ a little on a curve)
            it = next((x for x in D.piece(spec, parent).get('internals', []) if x.get('id') == line), None)
            c0 = np.asarray(D.piece(spec, child)['edges'][0]['pts'][0], float)
            if it is not None and len(it.get('pts', [])):
                L = np.asarray(it['pts'], float).reshape(-1, 2)
                q = BN.apply(out[child]['map'], [c0])[0]
                k = int(np.argmin(np.linalg.norm(L - q, axis=1)))
                if np.linalg.norm(L[k] - q) < 5.0:
                    out[child]['map'] = BN.shift_map(c0, L[k])
        elif kind == 'piece':
            out[child] = {'from': key, 'map': BN.shift_map(cc, D.piece_center(D.piece(spec, key)))}
        else:
            axis = S.axis_of(S.Outline(D.piece(spec, child)).layout)
            out[child] = {'from': key, 'map': BN.mirror_map(cc, D.piece_center(D.piece(spec, key)), axis),
                          'mirror': True}
    return out


def _thickness(spec, name):
    from .core import fabric as FA
    try:
        return FA.thickness(FA.piece_fabric(spec, name))
    except (KeyError, TypeError, ValueError):
        return None


COPY_KEYS = S.SIDE_KEYS + ('anchor', 'tilt', 'spin', 'wrap', 'wrap_b')   # where on the body, from the original


def records(spec, births):
    """Write each born piece's placement into the candidate spec (before it is published): its original's, the
    anchor carried into the new layout, and the born record. An original not placed: the new piece is not either
    (nothing to be born onto: it waits for Place, as before). A mirror copy keeps the mirrored placement its operator
    wrote (the pair follows its original); it gets the record too. Returns the pieces given a placement."""
    full, _ = S.mirror_twins(spec)
    pl = spec.setdefault('placement', {})
    out = []
    for child, b in births.items():
        parent = b['from']
        if parent not in full or 'anchor' not in full[parent]:
            continue
        lift = 0.0 if b.get('mirror') else BN.lift_mm(_thickness(spec, parent), _thickness(spec, child))
        rec = {'from': parent, 'map': b['map'], 'lift': round(lift, 4)}
        if b.get('mirror'):
            rec['mirror'] = True            # the plane and its center are read when written (the body may change)
        if b.get('mirror'):
            if child not in pl:
                continue
            pl[child] = dict(pl[child], **{BN.KEY: rec})
        else:
            # where on the body only: no hand pose (it turns about the piece's own box center, and the made-at points
            # written with it read as moved by hand), no band settings (ring, ends) of the original
            p = {k: v for k, v in full[parent].items() if k in COPY_KEYS}
            p['anchor'] = [round(float(x), 4) for x in BN.apply(BN.inverse(b['map']), [p['anchor']])[0]]
            p[BN.KEY] = rec
            pl[child] = p
        out.append(child)
    full, _ = S.mirror_twins(spec)
    for child in out:                       # the two anchors and spins now: later layout moves are taken out of the map
        fc, fp = BN.frame(full.get(child)), BN.frame(full.get(births[child]['from']))
        if fc is not None and fp is not None:
            pl[child][BN.KEY]['at'] = {'c': fc, 'p': fp}
    return out


def _side(context):
    """side(Y, N): +1 when the points Y moved along N go away from the body (more of them farther), else -1; +1 with
    no body."""
    from . import placement as PL
    from . import dress as DR
    body = context.scene.ac9_cloth_sim.body
    if body is None:
        return None
    co, tri = PL.body_arrays(context, body)
    bvh = DR.body_bvh(co, tri)

    def side(Y, N):
        k = np.linspace(0, len(Y) - 1, min(len(Y), 64)).astype(int)
        s = 0.0
        for y, n in zip(Y[k], N[k]):
            a = bvh.find_nearest((y + 2.0 * n) * 0.001)[3]
            b = bvh.find_nearest((y - 2.0 * n) * 0.001)[3]
            if a is not None and b is not None:
                s += a - b
        return 1 if s >= 0 else -1
    return side


def show(context, births, placed):
    """The born pieces `placed` (records() gave them a placement) shown on their originals' shapes now. Returns
    report lines (why a piece was left on its guide)."""
    if not placed:
        return []
    from . import store, place_seam as PSM, placed_view as PLV, dress as DR
    if DR.AC9_OT_SimDress.running():
        return [tx("{0}: not shown in 3D while a simulation runs; it shows when the next run starts", ', '.join(placed))]
    spec = store.get(context)[0]
    PLV.leave_edit(context)
    mirror_worn = []
    obs = PLV.objects(spec)
    for c in placed:
        if births[c].get('mirror') and births[c]['from'] not in obs:
            mirror_worn.append(c)
    if mirror_worn:
        # the original is on the dressed garment, no placed object to mirror: the copy is shown on its own (its
        # placement set apart from the pair, the pattern and the seams still a pair)
        sp = S.loads(S.dumps(spec))
        for c in mirror_worn:
            sp['placement'][c]['unlinked'] = True
            sp['placement'][c].pop('pose', None)       # the shape is written as it is (see records())
        store.put(context, sp)
        spec = store.get(context)[0]
    own = [c for c in placed if not births[c].get('mirror') or c in mirror_worn]
    if not own:
        return []
    try:
        # one preparation for both: the objects made, then the shapes read from the same prepare (it ran twice, 1.6 s
        # each on a 14-piece garment, 2026-12-10)
        with DR.preparation(context) as prep:
            read = []
            spec = PSM.objects_for(context, spec, own, preparation=prep, prepared=read)
            got, why = PSM.shapes(context, spec, preparation=prep, prepared=read[0] if read else None)
    except ValueError as exc:
        return [MSG.message("{0}: left on its guide ({1})", ', '.join(own), MSG.exception_message(exc))]
    if got is None:
        return [tx("{0}: left on its guide ({1})", ', '.join(own), why)]
    notes, written = _write(context, spec, got, own, _side(context) or (lambda Y_, N_: 1))
    PLV.invalidate_shown()
    return notes


def shown(context, name):
    """Is `name` shown where it was born (its own placed object marked placed_view.BORN_PROP)?"""
    from . import store, placed_view as PLV
    ob = PLV.objects(store.get(context)[0]).get(name)
    return ob is not None and ob.get(PLV.PROP) == name and bool(ob.get(PLV.BORN_PROP))


def _mirror(spec, c, rec):
    """(plane, center) of a mirror copy's record, read now (the body's center moves with the body), else None."""
    if not rec.get('mirror'):
        return None
    plane = rec['mirror'] if isinstance(rec['mirror'], str) else (S.pair_plane(spec, c) or 'x')
    return plane, S.mirror_center(spec, plane, c)


def _write(context, spec, got, own, side):
    """Write each piece of `own` on its original's shape in got (place_seam.shapes) through its record's map now
    (core.born.current_map: the layout moves since it was born taken out), on it as it is and moved outside.GAP_MM
    outward as Move Outside moves a piece (outside.direction; a mirror copy is not moved: it is across its plane from
    the original). Landing in the body or through other cloth is said, not avoided (user 2026-12-10: the user places
    it again by hand; pushing each point out and checking took 7 s on a big piece). side: side(Y, N). Returns
    (report lines, pieces written)."""
    from . import store, place_seam as PSM, placed_view as PLV, dress as DR, outside as OUT, placement as PL
    from . import place_settle as PT
    notes, written = [], []
    body = context.scene.ac9_cloth_sim.body
    bv = PT._bvh_mm(*PL.body_arrays(context, body)) if body is not None else None
    pat, tris, X = got
    names = [str(n) for n in pat['names']]
    obs = PLV.objects(spec)
    full, _ = S.mirror_twins(spec)
    for c in own:
        rec = BN.record_of(spec, c)
        ob = obs.get(c)
        if rec is None or c not in names or rec['from'] not in names or ob is None or ob.get(PLV.PROP) != c:
            notes.append(tx("{0}: left on its guide (its original's shape could not be read)", c))
            continue
        m = BN.current_map(rec, full.get(c), full.get(rec['from']))
        i, j = names.index(c), names.index(rec['from'])
        mirror = _mirror(spec, c, rec)
        Y, sgn = (None, 0) if m is None else BN.shape_on(dict(rec, map=m, lift=0.0), pat[f'V{i}'], pat[f'V{j}'],
                                                         tris[j], X[j], DR._bary_map_extend, side=side, mirror=mirror)
        if Y is None:
            notes.append(tx("{0}: left as it is (no longer over {1} in the pattern)", c, rec['from']))
            continue
        if mirror is None:
            Y = Y + OUT.direction(Y, tris[i], bv) * OUT.GAP_MM
            line = OUT.note(c, *OUT.overlaps(Y, tris[i], [(X[k], tris[k]) for k in range(len(names)) if k != i], bv))
            if line is not None:
                notes.append(line)
        why = PSM.write_shape(ob, pat[f'V{i}'], tris[i], Y, spec=spec)
        if why:
            notes.append(why)
            continue
        r = dict(rec)
        if mirror is not None:
            r['mirror'] = mirror[0]
        if r != rec:
            sp = S.loads(S.dumps(spec))
            sp['placement'][c][BN.KEY] = r
            store.put(context, sp)
            spec = store.get(context)[0]
        ob[PLV.BORN_PROP] = json.dumps(r, sort_keys=True)
        written.append(c)
    return notes, written


def follow(context, names=None, from_start=False):
    """Born pieces (of `names`; None: all) with a born record but no placed object and not on the dressed garment
    (born while a simulation ran) shown on their originals' shapes as shown now. A born piece already shown is not
    written again (it is a piece of its own). from_start: for a run from the start, the originals on the dressed
    garment read where that run places them (not their result). Called before a run reads the screen
    (dress.screen_ready) and after 3D Update. Returns report lines."""
    from . import store, place_seam as PSM, placed_view as PLV, dress as DR
    spec = store.get(context)[0]
    if spec is None or DR.AC9_OT_SimDress.running():
        return []
    obs = PLV.objects(spec)
    missing = [p['name'] for p in spec.get('pieces', [])
               if (names is None or p['name'] in names) and p.get('enabled', True)
               and BN.record_of(spec, p['name']) is not None and obs.get(p['name']) is None]
    if missing:
        on = set(PSM.on_garment(spec, missing))
        missing = [n for n in missing if n not in on]
    if not missing:
        return []
    PLV.leave_edit(context)
    try:
        spec = PSM.objects_for(context, spec, missing)
        obs = PLV.objects(spec)
        missing = [n for n in missing if obs.get(n) is not None and obs[n].get(PLV.PROP) == n]
        got, why = PSM.shapes(context, spec, result=not from_start)
    except ValueError as exc:
        return [MSG.message("{0}: not made again on its original ({1})", ', '.join(missing), MSG.exception_message(exc))]
    if got is None:
        return [tx("{0}: not made again on its original ({1})", ', '.join(missing), why)]
    notes, written = _write(context, spec, got, missing, _side(context) or (lambda Y_, N_: 1))
    PLV.invalidate_shown()
    return notes
