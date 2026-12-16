# SPDX-License-Identifier: GPL-3.0-or-later
"""One owned, scene-free compute preparation after a successful runtime install."""
from pathlib import Path
import subprocess
import tempfile
import threading
import time

from ..solver import preload_status
from ..solver.process_tree import OwnedProcess
from ..solver.runtime_guard import before_launch
from .session_acquire import warm_args


class FirstPrepare:
    def __init__(self, snapshot, gpu_free, minimum):
        self.started_at = time.monotonic()
        self.state = 'loading'
        self.message = ''
        self.root = None
        self.process = None
        self.cancelled = threading.Event()
        self.thread = threading.Thread(target=self._run, args=(snapshot, gpu_free, minimum),
                                       name='AC9 first compute preparation', daemon=True)
        try:
            self.thread.start()
        except RuntimeError as exc:
            self.state, self.message = 'failed', str(exc)

    @property
    def busy(self):
        return self.thread.is_alive()

    def cancel(self):
        self.cancelled.set()

    def _run(self, snapshot, gpu_free, minimum):
        try:
            args = warm_args(snapshot)
            if args is None:
                raise RuntimeError('Simulation runtime is unavailable')
            python, environment, config = args
            before_launch(environment)
            free = gpu_free()
            if free is not None and free < minimum:
                self.state = 'gpu_wait'
                return
            if self.cancelled.is_set():
                self.state = 'cancelled'
                return
            self.root = Path(tempfile.mkdtemp(prefix='ac9_first_prepare_', dir=environment['TEMP']))
            status = self.root / 'status.json'
            env = dict(environment, AC9_PRELOAD_STATUS=str(status))
            script = Path(__file__).resolve().parents[1] / 'solver' / 'run_stages.py'
            with (self.root / 'stdout.txt').open('w', encoding='utf8') as log:
                self.process = OwnedProcess([python, str(script), '--standby', config],
                    stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, env=env,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
                deadline = time.monotonic() + 600
                while self.process.poll() is None:
                    if self.cancelled.is_set() or time.monotonic() >= deadline:
                        self.process.kill()
                    time.sleep(.05)
                code = self.process.poll()
            row = preload_status.read(str(status))
            if self.cancelled.is_set():
                self.state = 'cancelled'
            elif code == 0 and row is not None and row['state'] == 'ready':
                self.state = 'ready'
            else:
                raise RuntimeError('Initial compute preparation did not finish')
        except BaseException as exc:
            # Never drop a process owner, even when kill itself fails transiently.
            if self.process is not None:
                while True:
                    try:
                        if self.process.poll() is not None:
                            break
                    except OSError:
                        pass
                    try:
                        self.process.kill()
                    except OSError:
                        pass
                    time.sleep(.05)
            self.state, self.message = 'failed', str(exc)
