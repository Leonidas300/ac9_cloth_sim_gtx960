"""Private preparation geometry and bounded, explicitly selected compilation."""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch
import numpy as np

spec = importlib.util.spec_from_file_location('initial_prewarm', Path(__file__).resolve().parents[1]/'solver/initial_prewarm.py')
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)


class InitialPrewarmTests(unittest.TestCase):
    def test_import_rejection_stops_before_cuda_compilation(self):
        # Run the real standby entry point, with only its environment boundary
        # stubbed. os._exit must write failed instead of swallowing SystemExit.
        runner = Path(__file__).resolve().parents[1]/'solver/run_stages.py'
        worker = r'''
import json,os,runpy,sys,types
from pathlib import Path
runner,cfg,receipt,code=sys.argv[1:]
def module(name,**kw):sys.modules[name]=types.SimpleNamespace(**kw)
module('process_tree',join_owned_job=lambda:None)
module('runtime_guard',verify_actual_environment=lambda:None)
module('compiler_paths',apply=lambda:None)
module('lifecycle_trace',mark=lambda *a,**k:None,directory=lambda:'')
def write(path,done,phase,state,error):
    Path(receipt).write_text(json.dumps(dict(done=done,phase=phase,state=state,error=error)))
module('preload_status',write=write)
def stop(*a,**k):raise SystemExit(json.loads(code))
runpy.run_path=stop
module('warp',is_cuda_available=lambda:False)
os.environ.pop('AC9_ALLOW_CPU',None)
sys.argv=[runner,'--standby',cfg]
exec(compile(Path(runner).read_text(encoding='utf8'),runner,'exec'),dict(__file__=runner,__name__='__main__'))
'''
        with tempfile.TemporaryDirectory() as tmp:
            cfg = Path(tmp)/'cfg.json'
            cfg.write_text('{}')
            receipt = Path(tmp)/'receipt.json'
            for code in ('patch mismatch', 1, None, 0):
                with self.subTest(code=code):
                    p = subprocess.run([sys.executable, '-B', '-c', worker, str(runner), str(cfg),
                        str(receipt), json.dumps(code)], capture_output=True, timeout=10)
                    got = json.loads(receipt.read_text())
                    self.assertEqual(p.returncode, 3 if code in (None, 0) else 1, p.stderr)
                    self.assertEqual(got['state'], 'failed')
                    self.assertEqual(got['phase'], 'device' if code in (None, 0) else 'imports')
                    if code not in (None, 0):self.assertEqual(got['error'], str(code))

    def test_static_mesh_is_closed_outward_and_distant(self):
        builder = Mock()
        newton = SimpleNamespace(Mesh=lambda v, i: (v, i))
        M.add_static_mesh(builder, newton)
        args, kw = builder.add_shape_mesh.call_args
        self.assertEqual(args, (-1,))
        v, i = kw['mesh']
        self.assertEqual(v.dtype, np.float32)
        self.assertEqual(i.dtype, np.int32)
        faces = i.reshape(-1, 3)
        edges = [(int(f[j]), int(f[(j+1)%3])) for f in faces for j in range(3)]
        self.assertEqual(len(set(edges)), 12)
        self.assertTrue(all((b, a) in edges for a, b in edges))
        volume = sum(np.dot(v[f[0]], np.cross(v[f[1]], v[f[2]])) for f in faces)/6
        self.assertGreater(volume, 0)
        centre = v.mean(axis=0)
        for f in faces:
            self.assertGreater(np.dot(np.cross(v[f[1]]-v[f[0]], v[f[2]]-v[f[0]]), v[f].mean(axis=0)-centre), 0)
        self.assertGreater(float(np.min(np.linalg.norm(v, axis=1))), .9)

    def test_common_variants_are_explicit_and_bounded(self):
        wp = Mock()
        device = SimpleNamespace(is_cuda=True)
        wp.get_device.return_value = device
        modules = []
        names = []
        def imported(name):
            names.append(name)
            module = object()
            modules.append(module)
            kernel = SimpleNamespace(module=module)
            return SimpleNamespace(**{k: kernel for k in (
                'compute_solid_mesh_inertia', 'compute_particle_bvh_bounds',
                'apply_truncation_ts', 'init_body_particle_contacts')})
        with patch.object(M.importlib, 'import_module', side_effect=imported):
            M.load_common(wp, 'selected')
        wp.get_device.assert_called_once_with('selected')
        wp.force_load.assert_called_once_with(device=device, modules=modules, block_dim=256, max_workers=2)
        self.assertEqual(names, ['newton._src.geometry.inertia', 'newton._src.geometry.bvh',
            'newton._src.solvers.vbd.particle_vbd_kernels', 'newton._src.solvers.vbd.rigid_vbd_kernels'])

    def test_cpu_uses_normal_model_path(self):
        wp = Mock()
        wp.get_device.return_value = SimpleNamespace(is_cuda=False)
        with patch.object(M.importlib, 'import_module') as imported:
            M.load_common(wp, 'cpu')
        imported.assert_not_called()
        wp.force_load.assert_not_called()

    def test_compile_failure_cannot_claim_ready(self):
        wp = Mock()
        wp.force_load.side_effect = RuntimeError('compile failed')
        kernel = SimpleNamespace(module=object())
        names = ('compute_solid_mesh_inertia', 'compute_particle_bvh_bounds', 'apply_truncation_ts', 'init_body_particle_contacts')
        with patch.object(M.importlib, 'import_module', return_value=SimpleNamespace(**dict.fromkeys(names, kernel))):
            with self.assertRaisesRegex(RuntimeError, 'compile failed'):
                M.load_common(wp, 'selected')


if __name__ == '__main__':
    unittest.main()
