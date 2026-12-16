"""Material landmarks survive layout organization, remeshing and serialization."""
import copy
import importlib.util
import json
from pathlib import Path
import sys
import unittest

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PACKAGE = '_ac9_material_test'
definition = importlib.util.spec_from_file_location(PACKAGE, ROOT / '__init__.py',
                                                   submodule_search_locations=[str(ROOT)])
package = importlib.util.module_from_spec(definition)
sys.modules[PACKAGE] = package
definition.loader.exec_module(package)
S = __import__(PACKAGE + '.core.spec', fromlist=['spec'])
D = __import__(PACKAGE + '.core.draft', fromlist=['draft'])
TR = __import__(PACKAGE + '.core.transfer', fromlist=['transfer'])


def fixture():
    s = S.new_spec('material-test')
    D.add_polygon(s, [(0, 0), (30, 0), (30, 20), (0, 20)], name='A')
    s['placement']['A'] = {'guide': 'flat', 'anchor': [15, 10],
                            'flat': {'o': [0, 0, 100], 'R': np.eye(3).tolist()}}
    v = np.array([[0, 0], [30, 0], [30, 20], [0, 20], [15, 10]], float)
    t = np.array([[0, 1, 4], [1, 2, 4], [2, 3, 4], [3, 0, 4]])
    x = np.c_[v, [100, 100, 100, 100, 105]]
    p = {'names': np.array(['A']), 'V0': v, 'nb': np.array([4])}
    idx = {'flat': v, 'F': t, 'fp': np.zeros(4, int), 'offs': np.array([0])}
    return s, p, idx, x, [t]


class MaterialFrames(unittest.TestCase):
    def test_a_piece_not_moved_is_kept_and_a_moved_one_mapped(self):
        # normalized_target no longer maps a piece by the identity (2026-12-10): the result must stay the same
        from importlib import import_module
        mf = import_module(PACKAGE + '.core.material_frame')
        old, pat, *_ = fixture()
        D.add_polygon(old, [(50, 0), (80, 0), (80, 20), (50, 20)], name='B')
        old = S.loads(S.dumps(old))
        new = S.loads(S.dumps(old))
        D.move_piece(new, 'B', shift=(20.0, 0.0))
        target, pat2, maps = mf.normalized_target(old, new, pat)
        self.assertEqual(sorted(maps), ['A', 'B'])
        self.assertEqual(D.piece(target, 'A')['edges'], D.piece(new, 'A')['edges'])
        self.assertIsNot(D.piece(target, 'A'), D.piece(new, 'A'))        # still a copy, not the caller's piece
        np.testing.assert_allclose(mf.map_points(D.piece(target, 'B')['edges'][0]['pts'], None),
                                   D.piece(old, 'B')['edges'][0]['pts'], atol=1e-9)
        np.testing.assert_array_equal(pat2['V0'], pat['V0'])

    def test_cut_ownership_uses_the_nearest_published_region_after_reopen(self):
        from importlib import import_module
        mf = import_module(PACKAGE + '.core.material_frame')
        original, *_ = fixture()
        def split(spec, parent, child):
            candidate = copy.deepcopy(spec)
            candidate['pieces'].append(dict(copy.deepcopy(D.piece(candidate, parent)), name=child))
            mf.begin_edit(spec, candidate, [parent, child], {child: parent})
            return S.loads(S.dumps(candidate))
        first = split(original, 'A', 'B')
        second = split(first, 'B', 'C')
        self.assertEqual(mf.split_sources(second, {'A': None}), {'B': 'A', 'C': 'A'})
        regions = {p['name']: mf.region_id(p['name'], p[mf.KEY]) for p in first['pieces']}
        self.assertEqual(mf.split_sources(second, regions), {'C': 'B'})
        # The remainder named A no longer covers its first child. A normal new piece gets its own placement preview.
        self.assertEqual(mf.split_sources(second, {'A': regions['A']}), {})
        second['pieces'].append(dict(copy.deepcopy(D.piece(second, 'C')), name='Copy'))
        self.assertNotIn('Copy', mf.split_sources(second, {'A': None}))

    def test_legacy_translation_is_proven_by_all_material_references(self):
        s, p, idx, x, tris = fixture()
        n = copy.deepcopy(s)
        # An old saved document has no persistent frame. Different mesh count/order is intentional.
        for e in n['pieces'][0]['edges']:
            e['pts'] = (np.asarray(e['pts']) + [196.8198, -50]).tolist()
        n['placement']['A']['anchor'] = [211.8198, -40]
        q = dict(p, V0=np.vstack([p['V0'][:4], [7.5, 5], p['V0'][4:]]) + [196.8198, -50])
        nt = [np.array([[0, 1, 5], [1, 2, 5], [2, 3, 5], [3, 0, 5]])]
        result, _ = TR.carry(s, n, p, idx, x, q, nt)
        np.testing.assert_allclose(result['A'][[0, 1, 2, 3, 5]], x, atol=1e-6)

    def test_global_move_persists_across_save_and_remesh(self):
        s, p, idx, x, tris = fixture()
        n = copy.deepcopy(s)
        D.move_piece(n, 'A', shift=(240, -70))
        n = json.loads(json.dumps(n))
        q = dict(p, V0=p['V0'] + [240, -70])
        result, _ = TR.carry(s, n, p, idx, x, q, tris)
        np.testing.assert_allclose(result['A'], x, atol=1e-6)

    def test_rotation_keeps_shape_across_adoption_and_resume(self):
        s, p, idx, x, tris = fixture()
        n = copy.deepcopy(s)
        D.move_piece(n, 'A', deg=90, shift=(200, -80))
        r = np.array([[0., -1.], [1., 0.]])
        v = (p['V0'] - [15, 10]) @ r.T + [215, -70]
        q = dict(p, V0=v)
        y, _ = TR.carry(s, n, p, idx, x, q, tris)
        expected = x.copy()
        np.testing.assert_allclose(y['A'], expected, atol=1e-6)
        # A result adopted at this generation must not apply that rotation on the next resume.
        new_idx = dict(idx, flat=v)
        z, _ = TR.carry(n, json.loads(json.dumps(n)), q, new_idx, y['A'], q, tris)
        np.testing.assert_allclose(z['A'], expected, atol=1e-6)

    def test_local_edit_is_not_classified_as_layout_translation(self):
        s, p, idx, x, tris = fixture()
        n = copy.deepcopy(s)
        n['pieces'][0]['edges'][0]['pts'][0][0] -= 5
        from importlib import import_module
        mc = import_module(PACKAGE + '.core.material_frame')
        self.assertIsNone(mc.legacy_translation(s['pieces'][0], n['pieces'][0]))

    def test_legacy_spin_accumulates_only_new_rotation(self):
        s, *_ = fixture()
        s['placement']['A']['spin'] = 25
        D.move_piece(s, 'A', deg=90)
        self.assertEqual(s['placement']['A']['spin'], 115)

    def test_organization_survives_a_geometry_edit_and_reload(self):
        s, p, idx, x, tris = fixture()
        edit = copy.deepcopy(s)
        D.scale_piece(edit, 'A', 1.2, 1.0)
        stretched = (p['V0'] - [15, 10]) * [1.2, 1.0] + [15, 10]
        expected, _ = TR.carry(s, edit, p, idx, x, dict(p, V0=stretched), tris)
        n = copy.deepcopy(s)
        D.move_piece(n, 'A', shift=(200, -60))
        D.scale_piece(n, 'A', 1.2, 1.0)
        D.move_piece(n, 'A', shift=(-80, 40))
        n = json.loads(json.dumps(n))
        actual, _ = TR.carry(s, n, p, idx, x, dict(p, V0=stretched + [120, -20]), tris)
        np.testing.assert_allclose(actual['A'], expected['A'], atol=1e-5)

    def test_shared_material_points_reject_a_corrupted_mapper(self):
        from unittest.mock import patch
        s, p, idx, x, tris = fixture()
        n = copy.deepcopy(s)
        D.move_piece(n, 'A', shift=(200, 0))
        q = dict(p, V0=np.vstack([p['V0'][:4], [7.5, 5], p['V0'][4:]]) + [200, 0])
        nt = [np.array([[0, 1, 5], [1, 2, 5], [2, 3, 5], [3, 0, 5]])]
        real = TR.bind
        with patch.object(TR, 'bind', side_effect=lambda *args: real(*args) + [20, 0, 0]):
            with self.assertRaisesRegex(ValueError, 'material points'):
                TR.carry(s, n, p, idx, x, q, nt)

    def test_rotated_twins_record_opposite_layout_directions(self):
        s, *_ = fixture()
        twin = D.mirror_copy(s, 'A')
        D.move_piece(s, 'A', deg=90)
        self.assertEqual(D.piece(s, 'A')['material_frame']['angle'], 90)
        self.assertEqual(D.piece(s, twin)['material_frame']['angle'], -90)
        self.assertNotEqual(D.piece(s, 'A')['material_frame']['id'], D.piece(s, twin)['material_frame']['id'])

    def test_hand_rotated_result_keeps_its_current_orientation(self):
        s, p, idx, x, tris = fixture()
        # A result manually rotated 90 degrees about world X. Its old placement
        # guide still has world-Z normal, while the cloth's normal is world -Y.
        hand = np.array([[1., 0., 0.], [0., 0., -1.], [0., 1., 0.]])
        x = x @ hand.T
        n = copy.deepcopy(s); D.move_piece(n, 'A', deg=90)
        r = np.array([[0., -1.], [1., 0.]])
        v = (p['V0'] - [15, 10]) @ r.T + [15, 10]
        # Nonplanar center in this fixture defines a tilted local tangent; use a
        # truly planar result for an independently known right-handed rotation.
        x = np.c_[p['V0'], np.full(5, 100.)] @ hand.T
        from importlib import import_module
        mf = import_module(PACKAGE + '.core.material_frame')
        y, _ = TR.carry(s, n, p, idx, x, dict(p, V0=v), tris)
        expected = x
        np.testing.assert_allclose(y['A'], expected, atol=1e-6)

    def test_asymmetric_twins_keep_their_own_mesh_under_mirror_conjugate_rotation(self):
        from importlib import import_module
        mf=import_module(PACKAGE+'.core.material_frame')
        s,p,idx,x,tris=fixture()
        twin=D.mirror_copy(s,'A')
        cb=D.piece_center(D.piece(s,twin))
        s['placement'][twin]={'guide':'flat','anchor':cb.tolist(),
                             'flat':{'o':[180,20,90],'R':np.eye(3).tolist()}}
        vb=np.array([[-15,-10],[15,-10],[15,10],[-15,10],[0,0],[7.5,-7]])+cb
        tb=np.array([[0,1,5],[1,4,5],[4,0,5],[1,2,4],[2,3,4],[3,0,4]])
        xb=np.c_[vb-cb+[180,20],[90,91,92,89,97,94]]
        self.assertTrue(np.isfinite(xb).all())
        self.assertTrue((np.abs(TR.signed_areas(vb,tb))>1e-6).all())
        p={'names':np.array(['A',twin]),'V0':p['V0'],'V1':vb,'nb':np.array([4,4])}
        idx={'flat':np.vstack([p['V0'],vb]),'F':np.vstack([tris[0],tb+5]),
             'fp':np.r_[np.zeros(4,int),np.ones(6,int)],'offs':np.array([0,5])}
        old=np.vstack([x,xb]); n=copy.deepcopy(s)
        maps=D.move_piece(n,'A',deg=37)
        q=dict(p)
        for i,name in enumerate(['A',twin]):
            r,t=maps[name]; q[f'V{i}']=p[f'V{i}']@r.T+t
        actual,_=TR.carry(s,n,p,idx,old,q,[tris[0],tb])
        a=np.radians(37); r=np.array([[np.cos(a),-np.sin(a),0],[np.sin(a),np.cos(a),0],[0,0,1]])
        h=np.diag([-1.,1.,1.])
        for name,points,center,turn in [('A',x,x[4],r),(twin,xb,xb[4],h@r@h)]:
            expected=points
            np.testing.assert_allclose(actual[name],expected,atol=1e-6)


if __name__ == '__main__':
    unittest.main()
