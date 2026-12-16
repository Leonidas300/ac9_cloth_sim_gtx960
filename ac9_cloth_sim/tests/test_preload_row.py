# SPDX-License-Identifier: GPL-3.0-or-later
"""The solver preload line under the run buttons is always exactly one row, whatever the preload's state and while a
run goes: a bar that came and went moved everything under it up and down. Drawn on a fake layout.
Run: blender -b --factory-startup --python tests/test_preload_row.py -- <folder holding ac9_cloth_sim> <out.json>
"""
import sys, json, traceback, importlib
from pathlib import Path
ARGS = sys.argv[sys.argv.index('--') + 1:]
OUT = Path(ARGS[1])
sys.path.insert(0, ARGS[0])
import bpy

A = importlib.import_module('ac9_cloth_sim')
A.register()
UI, D, J = [importlib.import_module('ac9_cloth_sim.' + n) for n in ('ui', 'dress', 'i18n_ja')]
R = {'rows': {}, 'ok': False}


class Layout:
    def __init__(self):
        self.calls = []

    def label(self, **kw):
        self.calls.append(('label', kw.get('text'), kw.get('icon', 'NONE')))

    def __getattr__(self, name):                   # progress, row, column, ... would be extra rows
        def call(*a, **kw):
            self.calls.append((name, kw.get('text'), kw.get('icon', 'NONE')))
            return self
        return call


try:
    orig = D.solver_preload_status
    from ac9_cloth_sim import distribution as runtime
    initial_state = runtime.initial_prepare_state
    try:
        for state in ('loading', 'failed', 'gpu_wait'):
            runtime.initial_prepare_state = lambda state=state: state
            lay = Layout()
            UI.draw_solver_preload(lay, bpy.context, running=False)
            assert len(lay.calls) == 1 and lay.calls[0][0] == 'label', (state, lay.calls)
            R['rows']['initial ' + state] = lay.calls
    finally:
        runtime.initial_prepare_state = initial_state
    for state in ('waiting', 'loading', 'ready', 'failed', 'gpu_wait', 'idle', 'disabled'):
        for running in (False,):
            D.solver_preload_status = lambda s=state: dict(state=s, completed=0, total=4, phase='imports')
            lay = Layout()
            UI.draw_solver_preload(lay, bpy.context, running=running)
            R['rows'][f"{state}{' running' if running else ''}"] = lay.calls
            assert len(lay.calls) == 1 and lay.calls[0][0] == 'label', (state, running, lay.calls)
    D.solver_preload_status = orig
    # while a run goes the same one row shows the run's own progress (the bar that showed up at the press moved the
    # panel): computing programs, a preparation step, the share done, or nothing yet
    Op = D.AC9_OT_SimDress
    saved = (Op.running, Op._shown, D.run_preparing, D.run_kernels_built)
    Op.running = staticmethod(lambda: object())
    cases = {'starting': ({}, None, 0, 'label'), 'kernels': ({}, (0, (1, 4, 'kernels')), 3, 'progress'),
             'preparing': ({}, (0, (1, 4, 'device')), 0, 'label'),
             'share': ({'frac': 0.4}, None, 0, 'progress'), 'share starting': ({'frac': 0.0, 'starting': True}, None, 0, 'label')}
    try:
        for name, (shown, prep, built, kind) in cases.items():
            Op._shown = shown
            D.run_preparing = lambda p=prep: p
            D.run_kernels_built = lambda b=built: b
            lay = Layout()
            UI.draw_solver_preload(lay, bpy.context, running=True)
            R['rows']['run ' + name] = lay.calls
            assert len(lay.calls) == 1 and lay.calls[0][0] == kind, (name, lay.calls)
            st = Layout()
            UI.draw_run_status(st, bpy.context, {'pieces': [], 'placement': {}})
            assert not any(c[0] == 'progress' for c in st.calls), (name, st.calls)
    finally:
        Op.running, Op._shown, D.run_preparing, D.run_kernels_built = saved
    src = Path(J.__file__).read_text(encoding='utf-8')
    for en in ('Preparing the simulation...', 'Simulation ready'):
        assert repr(en) in src, en
    R['ok'] = True
except Exception:
    R['error'] = traceback.format_exc()
OUT.write_text(json.dumps(R, indent=1, ensure_ascii=False), encoding='utf-8')
