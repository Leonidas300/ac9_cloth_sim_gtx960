"""After Blender's "Update All" rebuilds the shared wheel folder without the runtime's wheels, the re-registered main
add-on starts the existing repair by itself (no download), and says so in the preferences when it cannot. No Blender."""
import importlib.util
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
PKG = 'heal_fixture'


class Timers:
    def __init__(self):
        self.registered = []

    def register(self, fn, first_interval=0, persistent=False):
        self.registered.append((fn, first_interval, persistent))

    def is_registered(self, fn):
        return any(f is fn for f, *_ in self.registered)

    def unregister(self, fn):
        self.registered = [r for r in self.registered if r[0] is not fn]


def load():
    bpy = ModuleType('bpy')
    bpy.app = SimpleNamespace(timers=Timers(), online_access=True, background=False)
    bpy.types = SimpleNamespace(Operator=object)
    bpy.utils = SimpleNamespace(register_class=lambda c: None, unregister_class=lambda c: None,
                                user_resource=lambda k: str(ROOT))
    bpy.context = SimpleNamespace()
    pkg = ModuleType(PKG)
    pkg.__path__ = []
    messages = ModuleType(PKG + '.messages')
    messages.error = lambda kind, text: kind(text)
    i18n = ModuleType(PKG + '.i18n')
    i18n.CTX = 'fixture'
    i18n.tx = lambda s, *a: s
    i18n.wrap = lambda s, width: [s]
    saved = {k: sys.modules.get(k) for k in ('bpy', PKG, PKG + '.messages', PKG + '.i18n', PKG + '.distribution')}
    sys.modules.update({'bpy': bpy, PKG: pkg, PKG + '.messages': messages, PKG + '.i18n': i18n})
    spec = importlib.util.spec_from_file_location(PKG + '.distribution', ROOT / 'distribution.py')
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module, bpy, saved


class Layout:
    def __init__(self):
        self.labels = []
        self.operators = []

    def box(self):
        return self

    def label(self, text='', **kw):
        self.labels.append(text)

    def operator(self, name, **kw):
        self.operators.append(name)


class RuntimeHeal(unittest.TestCase):
    def test_elapsed_redraw_is_once_per_displayed_second_and_only_status_surfaces(self):
        counts={kind:0 for kind in ('VIEW_3D','PROPERTIES','PREFERENCES','OUTLINER','TEXT_EDITOR')}
        def area(kind):
            def redraw():counts[kind]+=1
            return SimpleNamespace(type=kind,tag_redraw=redraw)
        self.bpy.context.window_manager=SimpleNamespace(windows=[SimpleNamespace(
            screen=SimpleNamespace(areas=[area(k) for k in counts]))])
        self.d._FIRST_PREPARE=SimpleNamespace(busy=True,state='loading',started_at=100.)
        with patch.object(self.d.time,'monotonic',return_value=132.):
            for _ in range(5):self.d._redraw_initial_prepare()
        self.assertEqual(counts,dict(VIEW_3D=1,PROPERTIES=1,PREFERENCES=1,OUTLINER=0,TEXT_EDITOR=0))
        with patch.object(self.d.time,'monotonic',return_value=133.):self.d._redraw_initial_prepare()
        self.assertEqual(counts,dict(VIEW_3D=2,PROPERTIES=2,PREFERENCES=1,OUTLINER=0,TEXT_EDITOR=0))
        self.d._FIRST_PREPARE.busy=False;self.d._FIRST_PREPARE.state='ready'
        self.d._redraw_initial_prepare()
        self.assertEqual(counts,dict(VIEW_3D=3,PROPERTIES=3,PREFERENCES=2,OUTLINER=0,TEXT_EDITOR=0))

    def test_queue_clock_is_adopted_by_worker_and_end_clears_elapsed(self):
        self.d._REGISTERED=True;self.d._INSTALL_GENERATION=3
        self.d._FIRST_PREPARE_REQUESTED_AT=90.
        self.d._FIRST_PREPARE_REQUESTED=False
        self.d._workers_released=lambda **kw:True
        self.d.worker_blocked=lambda:False
        calls=[]
        dress=ModuleType(PKG+'.dress')
        dress.standby_enabled=lambda ctx:True
        dress._session_snapshot=lambda ctx,**kw:{}
        dress._gpu_free_mb=lambda:4096
        dress.STANDBY_MIN_FREE_MB=1024
        dress.standby_wake=lambda ctx:calls.append('wake')
        core=ModuleType(PKG+'.core');core.__path__=[]
        first=ModuleType(PKG+'.core.first_prepare')
        first.FirstPrepare=lambda *a:SimpleNamespace(busy=True,state='loading',started_at=100.)
        with patch.dict(sys.modules,{PKG+'.dress':dress,PKG+'.core':core,PKG+'.core.first_prepare':first}),\
             patch.object(self.d.time,'monotonic',return_value=110.):
            self.d.prepare_after_install(self.bpy.context,generation=3)
            self.assertIsNone(self.d._FIRST_PREPARE_REQUESTED_AT)
            self.assertEqual(self.d.initial_prepare_elapsed(),20.)
            self.assertEqual(self.d._FIRST_PREPARE_TICK(),.2)
            job=self.d._FIRST_PREPARE
            job.state='ready'
            self.assertEqual(self.d.initial_prepare_state(),'loading')
            job.busy=False
            self.assertIsNone(self.d.initial_prepare_elapsed())
            self.assertIsNone(self.d._FIRST_PREPARE_TICK())
            self.assertEqual(calls,['wake'])

    def test_disabled_install_generation_cannot_start_delayed_preparation(self):
        self.d._REGISTERED = True
        self.d._INSTALL_GENERATION = 3
        self.d.request_initial_prepare(3)
        callback = self.d._PREPARE_REQUEST_TICK
        self.d._REGISTERED = False
        self.assertIsNone(callback())
        self.d._REGISTERED = True
        self.d._INSTALL_GENERATION = 4
        self.assertIsNone(callback())
        self.assertIsNone(self.d._FIRST_PREPARE)

    def test_request_survives_pending_owner_retirement(self):
        self.d._REGISTERED = True
        self.d._INSTALL_GENERATION = 3
        released, calls = [False], []
        dress = ModuleType(PKG+'.dress')
        dress.AC9_OT_SimDress = SimpleNamespace(running=lambda: None)
        dress.standby_enabled = lambda ctx: True
        dress.standby_end = lambda reason: calls.append(reason)
        self.d._workers_released = lambda **kw: released[0]
        self.d.prepare_after_install = lambda ctx, **kw: calls.append(kw)
        with patch.dict(sys.modules, {PKG+'.dress': dress}):
            self.d.request_initial_prepare(3)
            self.assertTrue(self.d.worker_blocked())
            self.assertIn('continue creating patterns', self.d.launch_error())
            self.assertEqual(self.d._PREPARE_REQUEST_TICK(), .2)
            released[0] = True
            self.assertIsNone(self.d._PREPARE_REQUEST_TICK())
        self.assertEqual(calls, ['initial_compute_preparation', {'generation': 3}])
        self.assertFalse(self.d._FIRST_PREPARE_REQUESTED)

    def test_acquisition_and_first_prepare_both_block_runtime_replacement(self):
        dress = ModuleType(PKG+'.dress')
        dress.AC9_OT_SimDress = SimpleNamespace(running=lambda: None)
        dress._LIVE_SESSION = None
        dress._SESSION_ACQUIRE = object()
        dress._STANDBY = {'proc': None}
        dress._PREPARED = SimpleNamespace(candidate=None)
        dress.retired_running = lambda: False
        self.d._workers_released = self.original_workers_released
        self.d.contract = lambda: True
        with patch.dict(sys.modules, {PKG+'.dress': dress}):
            self.assertFalse(self.d._workers_released())
            with self.assertRaisesRegex(RuntimeError, 'Release the owned'):
                self.d.restore_local(self.bpy.context)
            dress._SESSION_ACQUIRE = None
            self.assertTrue(self.d._workers_released())
            self.d._FIRST_PREPARE = SimpleNamespace(busy=True)
            self.assertFalse(self.d._workers_released())
            with self.assertRaisesRegex(RuntimeError, 'Release the owned'):
                self.d.restore_local(self.bpy.context)

    def test_checking_explains_editing_without_claiming_simulation_ready(self):
        self.d._REPAIR = SimpleNamespace(state='validating', busy=True, cancellable=False)
        layout = Layout()
        self.d.draw(layout, self.bpy.context)
        self.assertIn(self.d.EDIT_WHILE_PREPARING, layout.labels)
        self.assertIn(self.d.SIMULATION_AFTER_PREPARING, layout.labels)
        self.assertIn('You can close Preferences and start working.', layout.labels)
        self.assertNotIn('Runtime ready', layout.labels)

    def test_installer_alone_does_not_claim_preferences_can_close(self):
        self.d._INSTALLING = True
        layout = Layout()
        self.d.draw(layout, self.bpy.context)
        self.assertNotIn('You can close Preferences and start working.', layout.labels)

    def test_initial_preparation_blocks_worker_launch_but_not_drawing(self):
        self.d._FIRST_PREPARE = SimpleNamespace(state='loading', busy=True)
        self.assertTrue(self.d.worker_blocked())
        self.assertIn('continue creating patterns', self.d.launch_error())
        layout = Layout()
        self.d.draw(layout, self.bpy.context)
        self.assertIn(self.d.EDIT_WHILE_PREPARING, layout.labels)
        self.d._FIRST_PREPARE = SimpleNamespace(state='failed', busy=False)
        self.assertFalse(self.d.worker_blocked())

    def setUp(self):
        self.d, self.bpy, self.saved = load()
        self.repairs = []
        self.d._CONTRACT_ENABLED = True
        self.d._INSTALLING = False
        self.d._VERIFY_PENDING = False
        self.d._REPAIR = None
        self.d._MISSING = False
        self.d.runtime_enabled = lambda context: True
        self.d.dependencies_present = lambda: False
        self.original_workers_released = self.d._workers_released
        self.d._workers_released = lambda: True
        self.d.begin_repair = lambda context, **kw: self.repairs.append(context)
        self.notices = []
        self.d._HEAL_NOTIFY = None
        self.d._notify = lambda message, icon='INFO': self.notices.append(message)

    def tearDown(self):
        for k, v in self.saved.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v

    def test_missing_packages_start_one_repair(self):
        self.assertIsNone(self.d.heal_after_load())
        self.assertEqual(len(self.repairs), 1)
        self.assertTrue(self.d._MISSING)

    def test_present_packages_do_nothing(self):
        self.d.dependencies_present = lambda: True
        self.d.heal_after_load()
        self.assertEqual(self.repairs, [])
        self.assertFalse(self.d._MISSING)

    def test_no_repair_without_split_build_runtime_or_while_busy(self):
        cases = [('_CONTRACT_ENABLED', False), ('_INSTALLING', True), ('_VERIFY_PENDING', True),
                 ('_REPAIR', SimpleNamespace(busy=True, state='staging'))]
        for name, value in cases:
            with self.subTest(name):
                old = getattr(self.d, name)
                setattr(self.d, name, value)
                self.d.heal_after_load()
                setattr(self.d, name, old)
        self.d.runtime_enabled = lambda context: False
        self.d.heal_after_load()

        def dev_checkout(context):
            raise RuntimeError('Split installation requires an extension repository')
        self.d.runtime_enabled = dev_checkout
        self.d.heal_after_load()
        self.assertEqual(self.repairs, [])

    def test_running_simulation_is_left_alone_but_flagged(self):
        self.d._workers_released = lambda: False
        self.d.heal_after_load()
        self.assertEqual(self.repairs, [])
        self.assertTrue(self.d._MISSING)

    def test_failed_start_leaves_the_notice(self):
        def refuse(context, **kw):
            raise RuntimeError('Another extension operation is in progress')
        self.d.begin_repair = refuse
        self.d.heal_after_load()
        layout = Layout()
        self.d.draw(layout, None)
        self.assertIn('The physics engine files are missing; press Repair Runtime', layout.labels)
        self.assertIn('ac9_cloth.runtime_repair', layout.operators)

    def test_notice_hides_while_repairing_and_after(self):
        self.d._MISSING = True
        for state, busy in (('staging', True), ('ready', False)):
            self.d._REPAIR = SimpleNamespace(state=state, busy=busy, cancellable=False)
            layout = Layout()
            self.d.draw(layout, None)
            self.assertNotIn('The physics engine files are missing; press Repair Runtime', layout.labels)

    def test_press_starts_the_repair_when_register_never_saw_it(self):
        # another extension's "Update All" removed the packages; this add-on was not re-registered
        def start(context, **kw):
            self.repairs.append(context)
            self.d._REPAIR = SimpleNamespace(busy=True, state='staging')
        self.d.begin_repair = start
        self.assertEqual(self.d.launch_error(), self.d.HEAL_STARTED_PRESS)
        self.assertEqual(len(self.repairs), 1)
        self.assertEqual(self.d.launch_error(), 'The runtime is being prepared; please wait')  # pressed again meanwhile
        self.assertEqual(len(self.repairs), 1)
        self.assertEqual(self.notices, [])  # the press reports it; no second popup
        self.d._heal_finished('ready')
        self.assertEqual(self.notices, [self.d.HEAL_DONE_PRESS])

    def test_automatic_repair_says_when_it_ends(self):
        self.d.heal_after_load()
        self.assertEqual(self.notices, [])  # no popup at the start (Blender kept it open over the preferences)
        self.d._heal_finished('ready')
        self.assertEqual(self.notices, [self.d.HEAL_DONE])
        self.d._heal_finished('ready')  # once only
        self.assertEqual(len(self.notices), 1)

    def test_failure_is_told_and_cancel_is_quiet(self):
        self.d._HEAL_NOTIFY = 'auto'
        self.d._heal_finished('failed')
        self.assertEqual(self.notices, ["Runtime repair failed; use Blender's installer"])
        self.d._HEAL_NOTIFY = 'auto'
        self.d._heal_finished('cancelled')
        self.assertEqual(len(self.notices), 1)
        self.d._heal_finished('ready')  # a repair the user started from the preferences: no popup
        self.assertEqual(len(self.notices), 1)

    def test_press_without_a_repair_keeps_the_old_message(self):
        self.d._workers_released = lambda: False
        self.assertEqual(self.d.launch_error(), 'Simulation runtime is unavailable; open add-on preferences')
        self.assertEqual(self.repairs, [])

    def test_unexpected_start_error_is_reported_not_raised(self):
        def broken(context, **kw):
            raise AttributeError('private helper changed')
        self.d.begin_repair = broken
        self.assertIsNone(self.d.heal_after_load())
        self.assertTrue(self.d._MISSING)

    def test_notice_goes_to_the_preferences_window(self):
        area = lambda kind: SimpleNamespace(type=kind)
        main = SimpleNamespace(screen=SimpleNamespace(areas=[area('VIEW_3D')]))
        prefs = SimpleNamespace(screen=SimpleNamespace(areas=[area('PREFERENCES')]))
        wm = SimpleNamespace(windows=[main, prefs])
        self.assertIs(self.d._notice_window(wm, SimpleNamespace(window=None)), prefs)
        wm.windows = [main]
        self.assertIs(self.d._notice_window(wm, SimpleNamespace(window=None)), main)

    def test_register_schedules_one_check(self):
        self.d.contract = lambda: {'wheels': []}
        sys.modules[PKG + '.solver.runtime_guard'] = SimpleNamespace(pending_journals=lambda root: [])
        sys.modules[PKG + '.solver'] = ModuleType(PKG + '.solver')
        try:
            self.d.register()
            self.d.register()
            fns = [f for f, *_ in self.bpy.app.timers.registered if f is self.d.heal_after_load]
            self.assertEqual(len(fns), 1)
            self.d.unregister()
            self.assertFalse(self.bpy.app.timers.is_registered(self.d.heal_after_load))
        finally:
            sys.modules.pop(PKG + '.solver.runtime_guard', None)
            sys.modules.pop(PKG + '.solver', None)


if __name__ == '__main__':
    unittest.main()
