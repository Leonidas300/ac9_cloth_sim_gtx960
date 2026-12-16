# SPDX-License-Identifier: GPL-3.0-or-later
"""Cut a piece in two along an internal line (no bpy): the line, drawn from outline to outline, becomes an edge of
each half, and a new seam sews the two edges back together (user 2026-10-21: "more important than the darts").

Nothing moves: the two halves keep every point where it was drawn, so the garment hangs as before (the carry to 3D
lays each half on the cloth it was part of, transfer.carry's `sources`). A dart turns into a style line this way:
draw a line from the dart's apex to another edge and cut; the dart's own seam then joins the two halves too.

The half with the placement anchor and the grain line (else the larger) keeps the piece's name; the other is a new
piece with the same fabric, role and settings, placed by the same numbers. Seams, notches and measure points go with
the edge they are on (a seam running across a cut end becomes two there, dart._split_seams_at), internal lines with
the half they are in (a grain line across the cut goes to both, any other line across it refuses the cut). The twin
is cut along the mirror image, and the two new halves are twins too.
"""
import copy
from ._i18n import rpt

import numpy as np

from . import dart as DT
from . import draft as D
from . import spec as S
from . import spread as SP
from . import elastic as EL

ON_LINE_MM = 0.5      # an internal line's point this close to the cut line is on it (either half)


def _seam_side_arc(ol, sd, arc_ids):
    """'a' or 'b': the half an outline seam side lies in, by its middle."""
    s0 = ol.s_of(*sd['from'])
    e, _ = ol.edge_t((s0 + 0.5 * ol.span(sd)) % ol.L)
    return 'a' if e in arc_ids['a'] else 'b'


def _near_line(P, Q, tol):
    """Points of Q within tol of the polyline P."""
    A, B = P[:-1], P[1:]
    Dd = B - A
    ll = np.maximum((Dd * Dd).sum(1), 1e-12)
    t = np.clip(((Q[:, None, :] - A[None]) * Dd[None]).sum(2) / ll[None], 0, 1)
    d = np.linalg.norm(A[None] + t[..., None] * Dd[None] - Q[:, None, :], axis=2)
    return d.min(1) < tol


def _side_samples(cut, line):
    """Sample every open interval between intersections, including collinear overlaps.

    A bent cut can cross one authored segment twice while its ends and midpoint stay in one half.
    """
    samples = list(line)
    p = cut[:-1]
    w = cut[1:] - p
    for a, b in zip(line[:-1], line[1:]):
        v = b - a
        vv = float(v @ v)
        if vv < 1e-20:
            continue
        d = p - a
        den = v[0] * w[:, 1] - v[1] * w[:, 0]
        tol = 1e-10 * np.maximum(np.linalg.norm(w, axis=1) * np.sqrt(vv), 1.0)
        regular = np.abs(den) > tol
        t = np.divide(d[:, 0] * w[:, 1] - d[:, 1] * w[:, 0], den,
                      out=np.zeros(len(den)), where=regular)
        u = np.divide(d[:, 0] * v[1] - d[:, 1] * v[0], den,
                      out=np.zeros(len(den)), where=regular)
        cuts = [0.0, 1.0] + list(t[regular & (t > 0) & (t < 1) & (u >= -1e-10) & (u <= 1 + 1e-10)])
        collinear = ~regular & (np.abs(d[:, 0] * v[1] - d[:, 1] * v[0]) <= tol)
        for start, step in zip(d[collinear], w[collinear]):
            cuts.extend(float(np.clip(q @ v / vv, 0, 1)) for q in (start, start + step))
        cuts = sorted(set(cuts))
        samples.extend(a + v * ((lo + hi) / 2) for lo, hi in zip(cuts[:-1], cuts[1:]) if hi - lo > 1e-12)
    return np.asarray(samples, float)


def _interval_parts(ol, side, arc_ids):
    """Resolve every nonempty part, including intervals crossing the outline origin."""
    start, span = ol.s_of(*side['from']), ol.span(side)
    direction = 1 if span >= 0 else -1
    length = abs(span)
    stops = [0.0, length]
    stops += [float((direction * (ol.edges[e][0] - start)) % ol.L)
              for e in ol.order]
    stops = sorted(set(s for s in stops if 0 <= s <= length))
    parts = []
    for a, b in zip(stops, stops[1:]):
        if b > a:
            eid, _ = ol.edge_t(start + direction * (a + b) / 2)
            half = 'a' if eid in arc_ids['a'] else 'b'
            if parts and parts[-1][0] == half:
                parts[-1][2] = b
            else:
                parts.append([half, a, b])
    if not parts:
        parts = [[_seam_side_arc(ol, side, arc_ids), 0, 0]]
    return [(half, dict(side, **{'from':list(ol.edge_t(start + direction*a)),
                                  'to':list(ol.edge_t(start + direction*b))}))
            for half,a,b in parts]


def _split_band_safe(ol, side, cut_points):
    """Certify a straight band normal to a straight cut, including the solver's 0.001 mm line quantization."""
    line = ol.side_polyline(side)
    delta, cut_delta = line[-1] - line[0], cut_points[-1] - cut_points[0]
    length, cut_length = np.linalg.norm(delta), np.linalg.norm(cut_delta)
    if min(length, cut_length) < 1e-8:
        return False
    tangent, cut_tangent = delta / length, cut_delta / cut_length
    # The solver rounds sampled lines to 0.001 mm. A diagonal re-sampled in two parts can acquire different
    # tiny zigzags; a rounded cut endpoint off the actual cut also loses a thin part of an end cap. Only grid-aligned
    # axis directions certify exact partitioning without changing that existing solver input contract.
    if (min(abs(tangent[0]), abs(tangent[1])) > 1e-9
            or np.max(np.abs(cut_points - np.round(cut_points, 3))) > 1e-9):
        return False
    def straight(points, axis):
        offsets = points - points[0]
        return np.max(np.linalg.norm(offsets - (offsets @ axis)[:, None]*axis, axis=1)) < 1e-7
    return (abs(float(tangent @ cut_tangent)) < 1e-9
            and straight(line, tangent) and straight(cut_points, cut_tangent))


def _polyline_distance(P, Q):
    """Minimum segment distance, not a sampled-point clearance test."""
    P, Q = np.asarray(P, float), np.asarray(Q, float)
    distance = float('inf')
    for points, line in ((P, Q), (Q, P)):
        for k in range(0, len(points), 128):
            distance = min(distance, float(D._dist_to_polyline(points[k:k+128], line).min()))
    # In 2D the minimum is at an endpoint unless two segments intersect.
    def cross(a, b):
        return a[..., 0]*b[..., 1] - a[..., 1]*b[..., 0]
    c, d = Q[:-1], np.diff(Q, axis=0)
    for k in range(0, len(P)-1, 128):
        a = P[:-1][k:k+128, None]
        b = np.diff(P, axis=0)[k:k+128, None]
        offset = c[None] - a
        determinant = cross(b, d[None])
        nonparallel = np.abs(determinant) > 1e-12
        denominator = np.where(nonparallel, determinant, 1.0)
        t = cross(offset, d[None]) / denominator
        u = cross(offset, b) / denominator
        if np.any(nonparallel & (t >= 0) & (t <= 1) & (u >= 0) & (u <= 1)):
            return 0.0
    return distance


def _elastic_line(spec, el):
    side = (dict(piece=el['piece'], line=el['line'], **{'from':0., 'to':1.})
            if el.get('line') is not None else dict(el['side'], piece=el['piece']))
    return np.round(S.side_polyline(spec, side), 3)  # elastic._entry's actual solver line


def _band_reaches_cut(spec, el, cut_points):
    # A finite-width band can cross the cut even when its center interval does not.
    # The shared cut is the separating boundary of the two regions. Testing every segment gives a clearance
    # certificate for all points in the opposite region, with the same 1e-7 mm geometric tie tolerance as points.
    return _polyline_distance(_elastic_line(spec, el), cut_points) + 1e-7 < float(el.get('w', EL.W_DEFAULT))


def _feature_sides(spec, name):
    """Non-seam intervals and their authoritative owner, without activating held features."""
    for el in spec.get('elastic') or []:
        if el.get('piece') == name and isinstance(el.get('side'), dict):
            yield el['side'], el
    for att in spec.get('attach') or []:
        sd = att.get('side')
        if isinstance(sd, dict) and sd.get('piece') == name:
            yield sd, None


def _cut_edges(it, P, used):
    """The cut line as outline edges from its start to its end: one per span between the points the line was drawn
    through (a V cut gives its tip as a corner: as one edge, the tip followed the mouth's corners as a stretched curve
    and swung 53 mm sideways when one of them moved 20 mm, user 2026-10-28), a curved span a curved edge. A line of
    many points with no points of its own (a traced or imported line) stays one edge."""
    from . import iline as IL
    N, C, _, own = IL.shape(it)
    ids = (f"C{i}" for i in range(1, 100000) if f"C{i}" not in used)
    if not (own or len(N) <= IL.DENSE) or len(N) < 3:
        return [{'id': next(ids), 'pts': D._r(P)}]
    out = []
    parts=IL.span_points(it)
    for k in range(len(N) - 1):
        e = {'id': next(ids), 'pts': D._r(parts[k])}
        if C[k] is not None:
            e['ctrl'] = D._r(np.asarray(C[k], float))
            D.refresh_curve(e)
        out.append(e)
    return out


def _cut_one(spec, name, line_id, new_name, keep_point=None):
    if SP.seams_on_line(spec, name, line_id):
        raise ValueError(rpt("the line is sewn: cut along a line that is not part of a seam"))
    pc = D.piece(spec, name)
    it = D.internal(pc, line_id)
    if it.get('closed'):
        raise ValueError(rpt("cut along an open line drawn from outline to outline, not a closed shape"))
    P = np.asarray(it['pts'], float)
    E0, E1 = P[0], P[-1]
    Lp = S.polyline_len(P)
    W = S.resample(P, max(3, int(Lp / 2.0) + 1))
    inner = W[(np.linalg.norm(W - E0, axis=1) > 2.0) & (np.linalg.norm(W - E1, axis=1) > 2.0)]
    if len(inner) and not DT._inside(S.Outline(pc).B, inner).all():
        raise ValueError(rpt("the cut line runs outside the piece: draw it inside, from outline to outline"))
    SP._corner_at(spec, name, E0)
    SP._corner_at(spec, name, E1)
    pc = D.piece(spec, name)
    C = D.corners(pc)
    k0 = int(np.linalg.norm(C - E0, axis=1).argmin())
    k1 = int(np.linalg.norm(C - E1, axis=1).argmin())
    if k0 == k1:
        raise ValueError(rpt("the cut line's ends are on the same point of the outline"))
    n = len(pc['edges'])
    # a seam running through a cut end becomes two there
    split_map = []
    for k in (k0, k1):
        DT._split_seams_at(spec, name, pc['edges'][(k - 1) % n]['id'], pc['edges'][k]['id'], split_map=split_map)
    for parent, child in split_map:
        for key in ('folds', 'attach'):
            rows = spec.get(key) or []
            for row in list(rows):
                if row.get('seam') != parent:
                    continue
                new = copy.deepcopy(row)
                new['seam'] = child
                if key == 'attach' and 'id' in new:
                    used = {entry.get('id') for entry in rows}
                    while new['id'] in used:
                        new['id'] += 'c'
                rows.append(new)
    arcs = {'a': SP._arc(n, k0, k1), 'b': SP._arc(n, k1, k0)}
    regions = {'a': np.vstack([SP._arc_pts(pc, arcs['a']), P[::-1][1:-1]]),
               'b': np.vstack([SP._arc_pts(pc, arcs['b']), P[1:-1]])}
    for k in 'ab':
        if D.signed_area(regions[k]) <= 0:
            raise ValueError(rpt("the cut line leaves the piece: draw it inside, from outline to outline"))
    # the half that keeps the name: the one with the anchor and the grain line, else the larger
    M = SP._marks(spec, name)
    hit = {k: int(DT._inside(regions[k], M).sum()) if len(M) else 0 for k in 'ab'}
    if hit['a'] != hit['b']:
        keep = 'a' if hit['a'] > hit['b'] else 'b'
    else:
        keep = 'a' if D.signed_area(regions['a']) >= D.signed_area(regions['b']) else 'b'
    if keep_point is not None:
        containing = [k for k in 'ab' if DT._inside(regions[k], keep_point)[0]]
        if len(containing) == 1:
            keep = containing[0]
    other = 'b' if keep == 'a' else 'a'
    arc_ids = {k: {pc['edges'][j]['id'] for j in arcs[k]} for k in 'ab'}
    ol = S.Outline(pc)
    # every outline seam side on this piece: which half (before the edges are re-made)
    side_half = []
    for sm in spec.get('seams', []):
        for k in ('a', 'b'):
            sd = sm[k]
            if sd['piece'] == name and 'line' not in sd:
                side_half.append((sd, _seam_side_arc(ol, sd, arc_ids)))
    owned_sides = []
    added_elastic = []
    for sd, owner in list(_feature_sides(spec, name)):
        if 'line' not in sd:
            parts = _interval_parts(ol, sd, arc_ids)
            if len(parts) == 1 and owner is not None and _band_reaches_cut(spec, owner, P):
                raise ValueError(rpt("the elastic band reaches across the cut; remove that setting before cutting"))
            if len(parts) > 1 and (owner is None or not _split_band_safe(ol, sd, P)):
                raise ValueError(rpt("a saved interval crosses the cut and cannot retain its band; remove that setting before cutting"))
            template = copy.deepcopy(owner)
            for index, (h, part) in enumerate(parts):
                row = owner if index == 0 else copy.deepcopy(template)
                target = sd if index == 0 else row['side']
                target.update(part)
                side_half.append((target, h))
                if row is not None:
                    owned_sides.append((row, h))
                    if index:
                        added_elastic.append(row)
    if added_elastic:
        spec['elastic'].extend(added_elastic)
    zipper_sides = []
    for zipper in spec.get('zippers') or []:
        for key in ('a', 'b'):
            sd = zipper[key]
            if sd['piece'] != name:
                continue
            owners = {h for h in 'ab' if set(sd['edges']) & arc_ids[h]}
            if len(owners) != 1:
                raise ValueError(rpt("a zipper crosses the cut; remove the zipper before cutting"))
            zipper_sides.append((sd, owners.pop()))
    # internal lines: which half
    line_half = {}
    for jt in pc.get('internals', []):
        if jt['id'] == line_id:
            continue
        Q = np.asarray(jt['pts'], float)
        if not len(Q):
            line_half[jt['id']] = keep
            continue
        if len(Q) > 1:
            if jt.get('closed') and not np.array_equal(Q[0], Q[-1]):
                Q = np.vstack([Q, Q[0]])
            Q = _side_samples(P, Q)
        free = ~_near_line(P, Q, ON_LINE_MM)
        region = regions[keep]
        # Outer-boundary endpoints belong to their half as well as its interior.
        ins = (DT._inside(region, Q[free]) | _near_line(np.vstack([region, region[0]]), Q[free], ON_LINE_MM)
               if free.any() else np.ones(1, bool))
        if ins.all():
            line_half[jt['id']] = keep
        elif not ins.any():
            line_half[jt['id']] = other
        elif jt.get('kind') == 'baseline':
            line_half[jt['id']] = 'both'
        else:
            raise ValueError(rpt("internal line {0} crosses the cut line: cut it first or remove it", jt['id']))
    # the two outlines: each half's edges, closed by the cut line
    shared_line_elastic = []
    for el in spec.get('elastic') or []:
        lid = el.get('line') or (el.get('side') or {}).get('line')
        if el.get('piece') != name or lid is None:
            continue
        if lid == line_id:
            raise ValueError(rpt("the cut line has elastic; remove that setting before cutting"))
        if line_half.get(lid) == 'both':
            # A baseline already retained in full on both halves can represent the original band exactly.
            clone = copy.deepcopy(el)
            clone['piece'] = new_name
            if isinstance(clone.get('side'), dict):
                clone['side']['piece'] = new_name
            shared_line_elastic.append(clone)
        elif _band_reaches_cut(spec, el, P):
            raise ValueError(rpt("the elastic band reaches across the cut; remove that setting before cutting"))
    edges_of = {k: [copy.deepcopy(pc['edges'][j]) for j in arcs[k]] for k in 'ab'}
    used = {e['id'] for e in pc['edges']}
    chain = _cut_edges(it, P, used)                               # E0 -> E1, one edge per span of the line
    cid = chain[0]['id']
    for e in reversed(chain):                                     # half a: back from E1 to E0
        ea = {'id': e['id'], 'pts': e['pts'][::-1]}
        if e.get('ctrl'):
            ea['ctrl'] = e['ctrl'][::-1]
            D.refresh_curve(ea)
        edges_of['a'].append(ea)
    edges_of['b'].extend(copy.deepcopy(chain))                    # half b: on from E0 to E1
    new_pc = {k: v for k, v in pc.items() if k not in ('edges', 'internals', 'notches', 'name', 'bom', 'label')}
    new_pc['name'] = new_name
    if pc.get('label'):
        new_pc['label'] = pc['label'] + " 2"
    new_pc['edges'] = edges_of[other]
    new_pc['internals'] = [copy.deepcopy(jt) for jt in pc.get('internals', [])
                           if line_half.get(jt['id']) in (other, 'both')]
    notches = pc.get('notches') or []
    keep_notches = [x for x in notches if x['edge'] in arc_ids[keep]]
    new_notches = [x for x in notches if x['edge'] in arc_ids[other]]
    if new_notches:
        new_pc['notches'] = new_notches
    pc['edges'] = edges_of[keep]
    pc['internals'] = [jt for jt in pc.get('internals', []) if jt['id'] != line_id
                       and line_half.get(jt['id']) in (keep, 'both')]
    if notches:
        pc['notches'] = keep_notches
    spec['pieces'].insert(spec['pieces'].index(pc) + 1, new_pc)
    if shared_line_elastic:
        spec['elastic'].extend(shared_line_elastic)
    # outline seam sides: to the half they lie in; an end on a cut corner named by the other half's edge is named
    # again on its own half's outline
    halves = {keep: pc, other: new_pc}
    for owner, h in owned_sides:
        owner['piece'] = halves[h]['name']
    for sd, h in zipper_sides:
        sd['piece'] = halves[h]['name']
    for sd, h in side_half:
        tgt = halves[h]
        sd['piece'] = tgt['name']
        ids = {e['id'] for e in tgt['edges']}
        for end in ('from', 'to'):
            if sd[end][0] not in ids:
                q = ol.at(ol.s_of(*sd[end]))
                (e, t), _ = SP._outline_point(tgt, q)
                sd[end] = [e, round(float(t), 6)]
    for sm in spec.get('seams', []):                 # seams on the internal lines that went to the new half
        for k in ('a', 'b'):
            sd = sm[k]
            if sd['piece'] == name and 'line' in sd and line_half.get(sd['line']) == other:
                sd['piece'] = new_name
    for f in spec.get('folds', []):
        if f.get('piece') == name and line_half.get(f.get('line')) == other:
            f['piece'] = new_name
        if f.get('turn') == name and f.get('seam'):
            seam = next((sm for sm in spec['seams'] if sm['id'] == f['seam']), None)
            if seam is not None and name not in (seam['a']['piece'], seam['b']['piece']):
                if new_name in (seam['a']['piece'], seam['b']['piece']):
                    f['turn'] = new_name
    spec['folds'] = [f for f in spec.get('folds', []) if not (f.get('piece') == name and f.get('line') == line_id)]
    for m in (spec.get('measure') or {}).get('pattern') or []:
        for k in ('a', 'b'):
            q = m.get(k)
            if isinstance(q, dict) and q.get('piece') == name and q.get('edge') in arc_ids[other]:
                q['piece'] = new_name
    internal_sides = list(_feature_sides(spec, name))
    for el in spec.get('elastic', []):
        if el.get('piece') == name and el.get('line') == line_id:
            raise ValueError(rpt("the cut line has elastic; remove that setting before cutting"))
        if el.get('piece') == name and line_half.get(el.get('line')) == other:
            el['piece'] = new_name
    for sd, owner in internal_sides:
        if sd.get('line') == line_id:
            raise ValueError(rpt("the cut line has a saved setting; remove that setting before cutting"))
        if 'line' in sd and line_half.get(sd['line']) == other:
            sd['piece'] = new_name
            if owner is not None:
                owner['piece'] = new_name
    # Cartesian features retain their point, but belong to the half containing it.
    def point_owner(q):
        Q = np.asarray([q], float)
        # A point just beside the cut still belongs to that half; only a geometric tie stays with the old ID.
        return name if _near_line(P, Q, 1e-7)[0] or DT._inside(regions[keep], Q)[0] else new_name
    for button in spec.get('buttons') or []:
        for point in (button, button.get('hole')):
            if isinstance(point, dict) and point.get('piece') == name:
                point['piece'] = point_owner(point['pt'])
    for tack in spec.get('tacks') or []:
        for key in ('a', 'b'):
            if tack.get(key) == name:
                tack[key] = point_owner(tack['p' + key])
    pl = spec.get('placement', {}).get(name)
    if pl is not None:                               # the same numbers: the half lands where it was
        spec['placement'][new_name] = copy.deepcopy(pl)
    # the cut line sewn back: from E1 on half a's cut edge (its start) and on half b's (its end)
    a_name, b_name = halves['a']['name'], halves['b']['name']
    sid = DT._seam_id(spec)
    last = chain[-1]['id']
    spec['seams'].append({'id': sid, 'a': {'piece': a_name, 'from': [last, 0.0], 'to': [cid, 1.0], 'dir': 1},
                          'b': {'piece': b_name, 'from': [last, 1.0], 'to': [cid, 0.0], 'dir': -1},
                          'source': 'user', 'check': '', 'enabled': True})
    return {'new': new_name, 'seam': sid, 'kept': keep}


def _cut_mutating(spec, name, line_id, twins=True, keep_point=None):
    """Cut piece `name` in two along its internal line `line_id` (drawn from outline to outline). Returns
    {piece: {'new': the new half's name, 'seam': the seam sewing the cut, 'kept': 'a' / 'b'}} (the twin too). A piece
    edited symmetrically is cut along the line's mirror image too (that cut in the first entry's 'more': [(piece cut,
    {...})]); cut on its center line, it gives two pieces that are not a pair (user 2026-10-27, b-4). A half no
    longer symmetric is no longer edited symmetrically."""
    if SP.seams_on_line(spec, name, line_id):
        raise ValueError(rpt("the line is sewn: cut along a line that is not part of a seam"))
    # Freeze the parent's layout reflection before either set of fragments changes its bbox.
    # A central cut's two equal halves can keep opposite names on the two parents.
    if twins:
        tw, peer_line, M = D._twin_internal(spec, name, line_id)
        if tw:
            mirrored = bool(D.piece(spec, name).get('mirrored'))
            out = _cut_mutating(spec, name, line_id, twins=False)
            B = S.Outline(D.piece(spec, name)).B
            samples = np.vstack([D.outline_centroid(D.piece(spec, name)),
                                  (B + np.roll(B, 1, 0) + np.roll(B, -1, 0)) / 3.0])
            valid = samples[DT._inside(B, samples)]
            if not len(valid):
                raise ValueError(rpt("Cannot match internal line {0} to its mirror", line_id))
            out.update(_cut_mutating(spec, tw, peer_line, twins=False, keep_point=M(valid[:1])[0]))

            def descendants(root):
                info = out[root]
                return list(dict.fromkeys([root, info['new']] +
                            [p for holder, v in info.get('more', []) for p in (holder, v['new'])]))

            left, right = descendants(name), descendants(tw)
            matches = []
            for a in left:
                ring = S.Outline(D.piece(spec, a)).B
                Q = M(np.vstack([ring, ring[:1]]))
                candidates = []
                for b in right:
                    ring = S.Outline(D.piece(spec, b)).B
                    P = np.vstack([ring, ring[:1]])
                    if max(float(D._dist_to_polyline(Q, P).max()),
                           float(D._dist_to_polyline(P, Q).max())) < D.TWIN_TOL:
                        candidates.append(b)
                if len(candidates) != 1:
                    raise ValueError(rpt("Cannot match internal line {0} to its mirror", line_id))
                matches.append((a, candidates[0]))
            if len(left) != len(right) or len({b for _, b in matches}) != len(right):
                raise ValueError(rpt("Cannot match internal line {0} to its mirror", line_id))
            old_family = D.piece(spec, name).get('family')
            for p in [p for p in left + right if p not in (name, tw)]:
                pc = D.piece(spec, p)
                pc.pop('family', None)
                pc.pop('mirrored', None)
            families = {D.family_of(pc) for pc in spec['pieces']}
            for a, b in matches:
                pa, pb = D.piece(spec, a), D.piece(spec, b)
                if a == name:
                    if b != tw:
                        raise ValueError(rpt("Cannot match internal line {0} to its mirror", line_id))
                    if old_family is not None:pa['family'] = pb['family'] = old_family
                else:
                    family = D._next_free(a, families)
                    families.add(family)
                    pa['family'] = pb['family'] = family
                pa['mirrored'], pb['mirrored'] = mirrored, not mirrored
            return out
    ms = D.self_mirror_line(D.piece(spec, name), line_id)[0]
    new_a = D.unique_name(spec, name + "_2")
    out = {name: _cut_one(spec, name, line_id, new_a, keep_point=keep_point)}
    if ms is not None and ms != line_id:
        holder = next(n for n in (name, new_a) if any(it['id'] == ms for it in D.piece(spec, n).get('internals', [])))
        new_c = D.unique_name(spec, name + "_3")
        out[name]['more'] = [(holder, _cut_one(spec, holder, ms, new_c, keep_point=keep_point))]
        pn = D.piece(spec, new_c)
        pn.pop('family', None)
        pn.pop('mirrored', None)
    pn = D.piece(spec, new_a)
    pn.pop('family', None)
    pn.pop('mirrored', None)
    for v in [out[name]] + [i for _, i in out[name].get('more', [])]:
        for n in (name, v['new']):
            pc = D.piece(spec, n)
            if D.self_mirror_map(pc) is None:
                pc.pop('mirror_edit', None)
                pc.pop('mirror_axis', None)
    return out


def cut(spec, name, line_id, twins=True):
    """Plan all halves first; a rejected cut leaves geometry and saved references untouched."""
    names = {name}
    if twins:
        twin = D.twin_of(spec, name)
        if twin is not None:
            names.add(twin)
    planned = D.edit_copy(spec, names)
    for key in ('folds', 'placement', 'buttons', 'tacks'):
        if key in spec:
            planned[key] = copy.deepcopy(spec[key])
    # a line from the center line to the outline and its mirror image: one cut from outline to outline
    line_id = D.join_axis_halves(planned, name, line_id, twins=twins)
    result = _cut_mutating(planned, name, line_id, twins=twins)
    spec.update(planned)
    return result
