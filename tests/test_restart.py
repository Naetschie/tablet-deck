"""Gewollter Neustart des Hubs (bridge/restart.py) und die Pausen des Wächters (bridge/supervise.py)."""
import os
import sys
import threading
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bridge import restart, supervise  # noqa: E402


class Pause(unittest.TestCase):
    def test_wanted_restart_is_no_crash(self):
        self.assertEqual(supervise.pause(restart.EXIT_RESTART, 3, 5), (0, 5))
        self.assertEqual(supervise.pause(restart.EXIT_RESTART, 3, 40), (0, 40))        # verkürzt die Pause echter Abstürze nicht
        self.assertNotIn(restart.EXIT_RESTART, supervise.NO_RESTART)

    def test_crashes_wait_longer_each_time(self):
        wait, got = supervise.MIN_WAIT, []
        for _ in range(8):
            now, wait = supervise.pause(1, 3, wait)
            got.append(now)
        self.assertEqual(got, [5, 10, 20, 40, 80, 160, 300, 300])
        self.assertEqual(supervise.pause(1, supervise.STABLE_S, wait), (5, 10))


class Accept(unittest.TestCase):
    def test_not_during_an_ai_request(self):
        for busy, asking, want in ((True, {}, False), (False, {("spiel", 1): "Frage"}, False), (False, {}, True)):
            shut, out = mock.Mock(), mock.Mock(closing=False)
            bridge = SimpleNamespace(ai_busy=busy, keep=SimpleNamespace(asking=asking), out=out)
            with self.subTest(busy=busy, asking=asking), mock.patch.object(restart, "end_late") as late, self.assertLogs("bridge", "INFO"):
                self.assertIs(restart.accept(bridge, shut), want)
                self.assertEqual((shut.call_count, late.call_count), (want, want))
        out.release_all.side_effect = lambda: self.assertTrue(out.closing)
        late.call_args.args[0]()                         # hängt es, erst sperren, dann loslassen
        out.release_all.assert_called_once()


class EndLate(unittest.TestCase):
    def test_hanging_shutdown_ends_with_released_keys(self):
        done, left = [], threading.Event()

        def release():
            done.append("Tasten")
            raise OSError                                # auch dann muss der Hub enden
        with self.assertLogs("bridge", "ERROR"), mock.patch.object(threading, "excepthook"):
            restart.end_late(release, 0.05, lambda code: done.append(code) or left.set())
            self.assertTrue(left.wait(5))
        self.assertEqual(done, ["Tasten", restart.EXIT_RESTART])


@unittest.skipUnless(os.name == "nt", "nur Windows")
class Event(unittest.TestCase):
    def test_hub_hears_the_request(self):
        name, heard = f"Local\\TabletDeckTest{os.getpid()}", threading.Event()
        self.assertFalse(restart.ask(name))              # niemand horcht
        answers = [False, True]
        restart.listen(lambda: heard.set() or answers.pop(0), name)
        self.assertFalse(heard.wait(0.1))
        self.assertTrue(restart.ask(name))
        self.assertTrue(heard.wait(5))
        self.assertIn("nicht neu", restart.swapped(name, refused=0.2))       # abgelehnt: horcht weiter
        heard.clear()
        self.assertTrue(restart.ask(name))
        self.assertTrue(heard.wait(5))
        self.assertIn("nicht wieder", restart.swapped(name, 0.3))

    def test_waits_for_the_new_hub(self):
        name, yes = f"Local\\TabletDeckTestB{os.getpid()}", lambda: True
        restart.listen(lambda: threading.Timer(0.3, restart.listen, [yes, name]).start() or True, name)
        restart.ask(name)
        start = time.monotonic()
        self.assertIsNone(restart.swapped(name, 5))
        self.assertGreater(time.monotonic() - start, 0.2)
        restart.ask(name)                                                    # der neue endet und kommt nicht wieder
        self.assertIn("nicht wieder", restart.swapped(name, 0.3))


if __name__ == "__main__":
    unittest.main()
