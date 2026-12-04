import asyncio
import logging
import sys
import unittest
from unittest import mock

from bridge import loopwatch, priority


class FakeK32:
    def __init__(self, cls):
        self.cls, self.set_calls, self.opened, self.closed = cls, [], [], []

    def GetPriorityClass(self, h):
        return self.cls[h]

    def SetPriorityClass(self, h, c):
        self.set_calls.append((h, c))
        self.cls[h] = c
        return 1

    def OpenProcess(self, access, inherit, pid):
        self.opened.append(pid)
        return pid if pid in self.cls else 0

    def CloseHandle(self, h):
        self.closed.append(h)


class Proc:
    def __init__(self, pid, name, exe):
        self.info = {"pid": pid, "name": name, "exe": exe}


class PriorityTest(unittest.TestCase):
    def test_raise_only_when_lower(self):
        k = FakeK32({1: 0x20, 2: 0x80, 3: 0x8000, 4: 0x4000})
        self.assertTrue(priority.raise_handle(k, 1))     # normal -> höher als normal
        self.assertFalse(priority.raise_handle(k, 2))    # hoch bleibt hoch
        self.assertFalse(priority.raise_handle(k, 3))
        self.assertTrue(priority.raise_handle(k, 4))     # unter normal -> höher als normal
        self.assertEqual(k.set_calls, [(1, 0x8000), (4, 0x8000)])

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_raise_adb_only_own_exe(self):
        adb = r"C:\deck\tools\platform-tools\adb.exe"
        k = FakeK32({10: 0x20, 11: 0x20, 12: 0x20})
        procs = [Proc(10, "adb.exe", adb), Proc(11, "adb.exe", r"C:\other\adb.exe"), Proc(12, "python.exe", adb)]
        with mock.patch.object(priority, "_k32", return_value=k):
            self.assertEqual(priority.raise_adb(adb, procs), 1)
            self.assertEqual(priority.raise_adb(adb, procs), 0)   # schon angehoben
        self.assertEqual(k.opened, [10, 10])
        self.assertEqual(k.closed, [10, 10])

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_raise_self_swallows_errors(self):
        with mock.patch.object(priority, "_k32", side_effect=OSError("verweigert")):
            with self.assertLogs("priority", logging.WARNING):
                self.assertFalse(priority.raise_self())

    def test_sensor_helper_raise_never_fails(self):
        from bridge import sensors
        with mock.patch.object(sensors.ctypes, "WinDLL", side_effect=OSError("kein Windows")):
            self.assertFalse(sensors.raise_priority())

    def test_no_adb_path(self):
        self.assertEqual(priority.raise_adb(None, []), 0)


class LoopWatchTest(unittest.TestCase):
    def test_reports_blocking_call(self):
        import time

        async def scenario():
            task = asyncio.create_task(loopwatch.watch_loop(threshold=0.2, tick=0.05))
            await asyncio.sleep(0.1)
            time.sleep(0.6)                      # blockiert den Loop
            await asyncio.sleep(0.2)
            task.cancel()

        with self.assertLogs("loopwatch", logging.WARNING) as cm:
            asyncio.run(scenario())
        text = "\n".join(cm.output)
        self.assertIn("Hub-Loop hängt", text)
        self.assertIn("time.sleep(0.6)", text)
        self.assertIn("Hub-Loop hing", text)

    def test_stack_detail_once_per_period_and_thread_stops(self):
        import threading
        import time

        async def scenario():
            task = asyncio.create_task(loopwatch.watch_loop(threshold=0.2, tick=0.05, detail_every=60))
            await asyncio.sleep(0.1)
            time.sleep(0.8)                  # weit über Schwelle (0,2 s) und Takt (0,05 s): auch unter Last sicher
            await asyncio.sleep(0.8)         # lange Pause: der Hilfs-Thread meldet das Ende des ersten Hängers
            time.sleep(0.8)
            await asyncio.sleep(0.8)
            task.cancel()

        with self.assertLogs("loopwatch", logging.WARNING) as cm:
            asyncio.run(scenario())
        starts = [l for l in cm.output if "hängt seit" in l]
        self.assertEqual(len(starts), 2)
        self.assertIn("time.sleep", starts[0])           # erster mit Stapel
        self.assertNotIn("File", starts[1])              # zweiter nur kurz
        deadline = time.monotonic() + 2      # Hilfs-Thread endet nach dem Abbruch (stop-Event)
        while any(t.name == "loopwatch" for t in threading.enumerate()) and time.monotonic() < deadline:
            time.sleep(0.02)
        self.assertFalse([t for t in threading.enumerate() if t.name == "loopwatch"])


if __name__ == "__main__":
    unittest.main()
