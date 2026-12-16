"""The mesher run on a background thread (a pattern edit's mesh made before the press) gives the same arrays as on
the main thread, also while both threads build at once through the shared cache."""
import importlib, sys, threading, types, unittest
from pathlib import Path
import numpy as np

package = types.ModuleType('_pattern_threads_core')
package.__path__ = [str(Path(__file__).resolve().parents[1] / 'core')]
sys.modules[package.__name__] = package
PB = importlib.import_module(package.__name__ + '.pattern_build')


def rect(name, x, w=180., height=240.):
    q = [[x, 0.], [x + w, 0.], [x + w, height], [x, height]]
    return {'name': name, 'edges': [{'id': str(i), 'pts': [q[i], q[(i + 1) % 4]]} for i in range(4)]}


def spec(w=180.):
    side = lambda n: {'piece': n, 'from': ['0', 0.], 'to': ['0', 1.], 'dir': 1}
    return {'name': 'threads', 'pieces': [rect('A', 0, w), rect('B', 300, w)],
            'seams': [{'id': 's', 'a': side('A'), 'b': side('B'), 'enabled': True}]}


def arrays(pat):
    return {k: v for k, v in pat.items() if isinstance(v, np.ndarray)}


class ThreadedBuildTests(unittest.TestCase):
    def setUp(self):
        PB.CACHE_DIR = None
        PB._INTERIOR.clear()

    def assertSame(self, a, b):
        a, b = arrays(a), arrays(b)
        self.assertEqual(sorted(a), sorted(b))
        for k in a:
            self.assertTrue(np.array_equal(a[k], b[k]), k)

    def test_background_build_equals_main(self):
        main, _ = PB.build(spec(), 6.)
        PB._INTERIOR.clear()
        out = {}
        t = threading.Thread(target=lambda: out.setdefault('pat', PB.build(spec(), 6.)[0]))
        t.start(); t.join()
        self.assertSame(main, out['pat'])

    def test_a_moved_piece_reads_its_points_shifted_and_a_piece_made_again_gets_the_same(self):
        Vb = np.array([[0., 0.], [180., 0.], [180., 240.], [0., 240.]]) + [17.3, 41.9]
        none, ca = np.zeros((0, 2)), np.zeros((0, 2), np.int64)
        made, cnt, hit = PB._interior_cached(Vb, none, ca, [], 6.)
        self.assertFalse(hit)
        self.assertTrue(np.array_equal(made, PB._interior(Vb, none, ca, [], 6.)[0]))   # made where it is, as before
        again, _, hit = PB._interior_cached(Vb, none, ca, [], 6.)
        self.assertTrue(hit)
        self.assertLess(np.abs(again - made).max(), 1e-9)
        moved, cnt2, hit = PB._interior_cached(Vb + [412.7, -88.1], none, ca, [], 6.)   # a copy beside it
        self.assertTrue(hit)
        self.assertEqual(cnt2, cnt)
        self.assertLess(np.abs(moved - (made + [412.7, -88.1])).max(), 1e-9)

    def test_two_threads_at_once(self):
        ref = {w: PB.build(spec(w), 6.)[0] for w in (170., 190.)}
        PB._INTERIOR.clear()
        out = {}
        ts = [threading.Thread(target=lambda w=w: out.setdefault(w, PB.build(spec(w), 6.)[0])) for w in (170., 190.)]
        ts.append(threading.Thread(target=lambda: out.setdefault('again', PB.build(spec(170.), 6.)[0])))
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        self.assertSame(ref[170.], out[170.])
        self.assertSame(ref[190.], out[190.])
        self.assertSame(ref[170.], out['again'])

    def test_a_stopped_build_raises_and_the_next_one_is_whole(self):
        ref = PB.build(spec(), 6.)[0]
        PB._INTERIOR.clear()
        stop = threading.Event(); stop.set()
        with self.assertRaises(PB.Stopped):
            PB.build(spec(), 6., stop=stop)
        self.assertSame(ref, PB.build(spec(), 6., stop=threading.Event())[0])

    def test_stopped_between_pieces(self):
        ref = PB.build(spec(), 6.)[0]
        PB._INTERIOR.clear()
        stop = threading.Event()
        made = []
        real = PB._interior_cached

        def once(*a, **kw):                         # the first piece made, then a newer edit asks to stop
            made.append(1); stop.set()
            return real(*a, **kw)
        PB._interior_cached = once
        try:
            with self.assertRaises(PB.Stopped):
                PB.build(spec(), 6., stop=stop)
        finally:
            PB._interior_cached = real
        self.assertTrue(made)                       # the first piece was made, the second never started
        self.assertSame(ref, PB.build(spec(), 6.)[0])

    def test_stopped_inside_a_piece_is_not_cached(self):
        # a piece of a fine mesh takes seconds: the stop is looked at while relaxing it too, and the half-made piece
        # is not kept (the next build makes it whole)
        ref = PB.build(spec(), 6.)[0]
        PB._INTERIOR.clear()
        stop = threading.Event()
        real = PB._relax

        def relax(*a, **kw):
            stop.set()
            return real(*a, **kw)
        PB._relax = relax
        try:
            with self.assertRaises(PB.Stopped):
                PB.build(spec(), 6., stop=stop)
        finally:
            PB._relax = real
        self.assertEqual(len(PB._INTERIOR), 0)
        self.assertIsNone(getattr(PB._STOP, 'event', None))     # the thread's stop is cleared on the way out
        self.assertSame(ref, PB.build(spec(), 6.)[0])


if __name__ == '__main__':
    unittest.main()
