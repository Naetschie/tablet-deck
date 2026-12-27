"""Meldungen aus Game.log (bridge/gamelog.py)."""
import asyncio
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path

from bridge import gamelog as G

HEAD = "<2026-01-02T10:00:00.000Z> BackupNameAttachment\n"
BEGAN = datetime(2026, 1, 2, 10, tzinfo=timezone.utc).timestamp()


def line(text):
    return f'<2026-01-02T10:05:00.000Z> [Notice] <SHUDEvent_OnNotification> Added notification "{text}" [3] to queue.\n'


HANGAR, QUEUE = line("Hangar Request Completed: "), line("Joined hangar queue.")
BLOCKED = line("Quantum Travel: Your destination is obstructed and Quantum Travel cannot be initiated.")


class GameLogTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.file = self.dir / "Game.log"
        self.g = G.GameLog(lambda: (self.dir, BEGAN), poll=.01, find=.01)

    def add(self, text):
        with open(self.file, "a", encoding="utf-8", newline="") as f:
            f.write(text)

    def test_lines(self):
        self.assertEqual([G.note(x.encode()) for x in (HANGAR, QUEUE, BLOCKED)], ["hangar_ready", "hangar_queue", "qt_blocked"])
        for other in (line("Jemand: Hangar Request Completed"), 'x "Hangar Request Completed: " [3]\n', "\n",
                      '<x> <UpdateNotificationItem> Notification "Hangar Request Completed: " [3], Action: Next\n'):
            self.assertIsNone(G.note(other.encode()), other)

    def test_only_new_and_complete_lines(self):
        self.add(HEAD + HANGAR)
        self.assertTrue(self.g._open())
        self.assertEqual(self.g._read(), [])                    # stand schon da
        self.add(QUEUE + HANGAR[:90])
        self.assertEqual(self.g._read(), ["hangar_queue"])
        self.add(HANGAR[90:] + "Müll\n")
        self.assertEqual(self.g._read(), ["hangar_ready"])
        self.assertEqual(self.g._read(), [])
        self.file.write_text(BLOCKED, encoding="utf-8")         # neu begonnen
        self.assertEqual(self.g._read(), ["qt_blocked"])

    def test_waits_for_the_log_of_this_session(self):
        self.assertFalse(self.g._open())
        self.add(HEAD.replace("10:00", "08:00"))
        self.assertFalse(self.g._open())
        self.g.game = lambda: None
        self.assertFalse(self.g._open())

    async def test_reports_while_game_runs(self):
        got = asyncio.Queue()
        self.g.on_note = got.put
        self.add(HEAD)
        self.g.set_game(None, "star-citizen")
        while self.g.path is None:
            await asyncio.sleep(.01)
        self.add(HANGAR)
        self.assertEqual(await asyncio.wait_for(got.get(), 5), "hangar_ready")
        self.g.set_game("star-citizen", None)
        self.assertIsNone(self.g.task)


if __name__ == "__main__":
    unittest.main()
