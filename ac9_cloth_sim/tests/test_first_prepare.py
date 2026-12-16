"""Scene-free preparation must retain its child until exit and require a ready receipt."""
import importlib
import json
from pathlib import Path
import sys
import tempfile
import threading
from types import ModuleType
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PKG = '_first_prepare_test'
for name, path in ((PKG, ROOT), (PKG+'.core', ROOT/'core'), (PKG+'.solver', ROOT/'solver')):
    module = ModuleType(name)
    module.__path__ = [str(path)]
    sys.modules[name] = module
C = importlib.import_module(PKG+'.core.first_prepare')


class FirstPrepareTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.code = 0
        self.receipt = True
        self.hold = False
        self.spawned = threading.Event()
        self.kills = 0
        self.poll_errors = 0
        self.options = None
        self.patchers = [patch.object(C, 'warm_args', return_value=('python', {'TEMP': self.temp.name}, 'config')),
                         patch.object(C, 'before_launch'), patch.object(C, 'OwnedProcess', side_effect=self.process)]
        for p in self.patchers:
            p.start()
            self.addCleanup(p.stop)

    def process(self, argv, **kw):
        self.options = kw
        if self.receipt:
            Path(kw['env']['AC9_PRELOAD_STATUS']).write_text(json.dumps(dict(
                version=1, completed=4, total=4, phase='ready', state='ready', error='')))
        self.spawned.set()
        owner = self
        class Process:
            def poll(self):
                if owner.poll_errors:
                    owner.poll_errors -= 1
                    raise OSError('transient job-object failure')
                return None if owner.hold else owner.code
            def kill(self):
                owner.kills += 1
                owner.hold = False
        return Process()

    def start(self, free=4096):
        job = C.FirstPrepare({}, lambda: free, 1024)
        self.addCleanup(lambda: (job.cancel(), job.thread.join(2)))
        return job

    def finish(self, job):
        job.thread.join(2)
        self.assertFalse(job.busy)

    def test_ready_requires_normal_exit_and_ready_receipt(self):
        for code, receipt, expected in ((0, True, 'ready'), (1, True, 'failed'), (0, False, 'failed')):
            with self.subTest(code=code, receipt=receipt):
                self.code, self.receipt = code, receipt
                job = self.start()
                self.finish(job)
                self.assertEqual(job.state, expected)
                self.assertEqual(self.options['stdin'], C.subprocess.DEVNULL)

    def test_low_memory_never_spawns(self):
        job = self.start(512)
        self.finish(job)
        self.assertEqual(job.state, 'gpu_wait')
        self.assertIsNone(job.process)

    def test_runtime_guard_denial_never_spawns(self):
        C.before_launch.side_effect = RuntimeError('locked')
        job = self.start()
        self.finish(job)
        self.assertEqual(job.state, 'failed')
        self.assertIsNone(job.process)

    def test_cancel_retains_owner_through_actual_exit(self):
        self.hold = True
        job = self.start()
        self.assertTrue(self.spawned.wait(2))
        self.assertTrue(job.busy)
        job.cancel()
        self.finish(job)
        self.assertEqual(job.state, 'cancelled')
        self.assertEqual(self.kills, 1)
        self.assertIsNotNone(job.process.poll())

    def test_repeated_poll_failure_still_reaps_owned_process(self):
        self.hold = True
        self.poll_errors = 2
        job = self.start()
        self.finish(job)
        self.assertEqual(job.state, 'failed')
        self.assertGreaterEqual(self.kills, 1)
        self.assertIsNotNone(job.process.poll())


if __name__ == '__main__':
    unittest.main()
