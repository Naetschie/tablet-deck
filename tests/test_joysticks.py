"""Joystick-Prüfung (bridge/joysticks.py) mit nachgestellten Logs; Geräte und Kennungen sind erfunden."""
import asyncio
import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

from bridge import joysticks as J

A, B, C = (f"{x * 8}-0000-0000-0000-504944564944" for x in "ABC")
T0 = "2026-01-02T10:00:00.000"


def line(n, name, guid):
    return f"<2026-01-02T10:00:08.000Z> - Connected joystick{n}: {name}  {{{guid}}}\n"


def text(*devs, t=T0):
    return f"<{t}Z> BackupNameAttachment\n" + "".join(line(n, nm, g) for n, nm, g in devs) + "<x> Rest\n"


BOTH = ((0, "Stick", A), (1, "Schubregler", B))


class ParseTest(unittest.TestCase):
    def test_lines(self):
        self.assertEqual(J.parse(text(*BOTH)), {A: {"name": "Stick", "nums": [0]}, B: {"name": "Schubregler", "nums": [1]}})
        self.assertEqual(J.parse(f"<x> Stick  {{{A}}}\tjoystick1 (1)\tEnabled Connected\n"), {})
        self.assertEqual(J.parse(text((0, "Zwilling", A), (1, "Zwilling", A)))[A]["nums"], [0, 1])

    def test_compare(self):
        both = J.parse(text(*BOTH))
        self.assertEqual(J.compare(both, both), ([], []))
        self.assertEqual(J.compare(both, J.parse(text((0, "Schubregler", B)))), ([(A, "Stick", 1)], []))
        self.assertEqual(J.compare(both, {}), ([(A, "Stick", 1), (B, "Schubregler", 1)], []))
        self.assertEqual(J.compare(both, J.parse(text((0, "Schubregler", B), (1, "Stick", A)))), ([], ["Stick", "Schubregler"]))
        self.assertEqual(J.compare(both, J.parse(text(*BOTH, (2, "Neu", C)))), ([], []))
        twins = J.parse(text((0, "Zwilling", A), (1, "Zwilling", A)))
        self.assertEqual(J.compare(twins, J.parse(text((0, "Zwilling", A)))), ([(A, "Zwilling", 1)], []))

    def test_missing_device_keeps_usual_numbers(self):
        both = J.parse(text(*BOTH))
        known = J.learn(both, J.parse(text((0, "Schubregler", B))))
        self.assertEqual(known, both)
        self.assertEqual(J.compare(known, both), ([], []))              # wieder eingesteckt: alles wie sonst


class HubTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.sent = Path(tmp.name), []
        self.hub()

    def hub(self):
        self.began = 0
        self.j = J.Joysticks(self.dir, lambda: (self.dir, self.began), poll=.01,
                             now=lambda: datetime(2026, 1, 3, tzinfo=timezone.utc).timestamp())

        async def got(m):
            self.sent.append(m)
        self.j.on_change = got

    async def start(self, body):
        (self.dir / "Game.log").write_text(body, encoding="utf-8")
        await self.j.check()
        return self.j.message()

    async def test_first_start_is_silent_then_missing(self):
        self.assertEqual((await self.start(text(*BOTH)))["missing"], [])
        self.assertEqual([m["missing"] for m in self.sent], [[]])        # sagt den Seiten nur: geprüft
        m = await self.start(text((0, "Schubregler", B), t="2026-01-02T12:00:00.000"))
        self.assertEqual([x["name"] for x in m["missing"]], ["Stick"])
        self.assertTrue(self.sent[-1]["new"])
        self.assertNotIn(A, json.dumps(self.sent))                       # GUID bleibt am PC
        self.assertTrue(self.j.forget(m["missing"][0]["id"]))
        self.assertEqual(self.j.message()["missing"], [])
        self.assertEqual(self.j.message()["moved"], ["Schubregler"])     # rutscht von 1 auf 0: gleich sagen ...
        m = await self.start(text((0, "Schubregler", B), t="2026-01-02T13:00:00.000"))
        self.assertEqual((m["missing"], m["moved"]), ([], []))           # ... und nicht erst beim nächsten Start
        self.assertEqual([x["name"] for x in (await self.start(text(t="2026-01-02T14:00:00.000")))["missing"]], ["Schubregler"])

    async def test_old_log_does_not_count(self):
        await self.start(text(*BOTH))
        self.began = datetime(2026, 1, 2, 12, tzinfo=timezone.utc).timestamp()
        (self.dir / "Game.log").write_text(text(), encoding="utf-8")     # 10 Uhr: Sitzung davor
        task = asyncio.ensure_future(self.j.check())
        await asyncio.sleep(.05)
        self.assertFalse(task.done())
        (self.dir / "Game.log").write_text(text(*BOTH, t="2026-01-02T12:00:05.000"), encoding="utf-8")
        await asyncio.wait_for(task, 5)
        self.assertEqual([m["missing"] for m in self.sent], [[], []])

    async def test_unknown_line_format_claims_nothing(self):
        await self.start(text(*BOTH))
        m = await self.start(text(t="2026-01-02T12:00:00.000") + "<x> - Connected joystick0: Stick [neu]\n")
        self.assertEqual(m["missing"], [])

    async def test_save_error_keeps_the_notice(self):
        await self.start(text(*BOTH))
        with mock.patch.object(J, "write_atomic", side_effect=PermissionError):
            m = await self.start(text((0, "Schubregler", B), t="2026-01-02T12:00:00.000"))
            self.assertEqual(len(m["missing"]), 1)
            self.assertTrue(self.j.forget(m["missing"][0]["id"]))

    async def test_order_reported_once_and_after_hub_restart(self):
        await self.start(text(*BOTH))
        swapped = ((0, "Schubregler", B), (1, "Stick", A))
        self.assertEqual((await self.start(text(*swapped, t="2026-01-02T12:00:00.000")))["moved"], ["Stick", "Schubregler"])
        self.hub()
        self.assertEqual((await self.start(text(*swapped, t="2026-01-02T12:00:00.000")))["moved"], ["Stick", "Schubregler"])
        self.assertEqual((await self.start(text(*swapped, t="2026-01-02T14:00:00.000")))["moved"], [])

    async def test_broken_files(self):
        (self.dir / J.FILE).write_text('{"devices": {"x": 1, "y": {"name": "N", "nums": []}}, "moved": 3}', encoding="utf-8")
        self.assertEqual((await self.start(text(*BOTH)))["missing"], [])
        self.assertFalse(self.j.forget("x"))
        before = (self.dir / J.FILE).read_bytes()
        with mock.patch.object(J, "TRIES", 2):
            await self.start("kein Zeitstempel\n")
        self.assertEqual((self.dir / J.FILE).read_bytes(), before)

    async def test_hub_start_without_game_clears_old_notice(self):
        self.j.idle("star-citizen")
        self.assertFalse(self.j.checked)
        for _ in range(3):
            self.j.idle(None)
        await asyncio.sleep(0)
        self.assertEqual([m["checked"] for m in self.sent], [True])

    async def test_game_change(self):
        self.j.poll = 60
        self.assertFalse(self.j.message()["checked"])
        self.j.set_game(None, "star-citizen")
        task = self.j.task
        self.j.set_game("star-citizen", "star-citizen")
        self.assertIs(self.j.task, task)
        self.j.set_game("star-citizen", None)
        await asyncio.sleep(0)
        self.assertTrue(task.cancelled() or task.cancelling())
        self.assertIsNone(self.j.task)
        self.assertTrue(self.j.message()["checked"])


if __name__ == "__main__":
    unittest.main()
