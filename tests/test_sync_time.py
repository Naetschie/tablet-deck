"""Uhrzeit vom PC: altes Android ohne "cmd alarm" wird nicht alle 30 s erneut versucht."""
import unittest
from unittest import mock

from bridge import __main__ as hub


class SyncTime(unittest.IsolatedAsyncioTestCase):
    async def sync(self, rc, out):
        async def run(*_args):
            return rc, out
        with mock.patch.object(hub, "run", run):
            return await hub.sync_time("adb", "X", {})

    async def test_ok(self):
        self.assertTrue(await self.sync(0, ""))

    async def test_android8_ohne_befehl(self):
        self.assertTrue(await self.sync(255, "No shell command implementation.\n"))
        self.assertTrue(await self.sync(0, "No shell command implementation.\n"))

    async def test_anderer_fehler_wird_wiederholt(self):
        self.assertFalse(await self.sync(1, "error: device offline"))


if __name__ == "__main__":
    unittest.main()
