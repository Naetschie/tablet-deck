"""Aktionen ohne Taste über die Schnittstelle des Spiels (Bridge.api_action/_trigger): nur auf Tipp, nur aus
dem mitgelieferten Cockpit Live, eine belegte Taste geht vor."""
import asyncio
import json
import unittest
from types import SimpleNamespace

from bridge.__main__ import Bridge

LIVE, OWN = "star-citizen/std--live", "star-citizen/meins"


class FakeWs:
    def __init__(self):
        self.sent = []

    async def send(self, d):
        self.sent.append(json.loads(d))


class ApiActionTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.calls, self.holds = [], []

        async def trigger(action, hold_ms=None):
            self.calls.append(action)
            self.holds.append(hold_ms)
            await asyncio.sleep(0)
            if action == "v_kaputt":
                raise OSError("weg")
            return "map_inactive" if action == "v_nein" else "ok"
        b = self.b = object.__new__(Bridge)
        b.out = SimpleNamespace(name="keyboard", can=lambda x: bool(x.get("key")))
        b.profiles = SimpleNamespace(get=lambda k: {LIVE: {"origin": "bundled"}, OWN: {"origin": "own"},
                                                    "star-citizen/std--x": {"origin": "bundled"}}.get(k))
        b.sc = SimpleNamespace(trigger=trigger)
        b.api_running, b.api_tasks = set(), set()
        self.ws = FakeWs()

    def btn(self, act="v_doors", panel=LIVE, **kw):
        return dict({"id": act, "sc": act, "api": True, "_panel": panel}, **kw)

    async def press(self, btn):
        self.b.fire(btn, True, owner=self.ws)
        self.b.fire(btn, False)
        while self.b.api_tasks:
            await asyncio.gather(*self.b.api_tasks)
            await asyncio.sleep(0)

    async def test_einmal_je_tipp_und_rueckmeldung(self):
        await self.press(self.btn())
        self.assertEqual(self.calls, ["v_doors"])   # Loslassen löst nichts aus
        await self.press(self.btn("v_nein"))
        await self.press(self.btn("v_kaputt"))
        self.assertEqual([m["status"] for m in self.ws.sent], ["ok", "map_inactive", "unavailable"])
        self.assertFalse(self.b.api_running)

    async def test_haltedauer_geht_mit(self):
        await self.press(self.btn(press_ms=1000))
        await self.press(self.btn())
        self.assertEqual(self.holds, [1000, None])

    async def test_doppelter_tipp_waehrend_sie_laeuft(self):
        self.b.fire(self.btn(), True, owner=self.ws)
        await self.press(self.btn())
        self.assertEqual(self.calls, ["v_doors"])

    async def test_nur_cockpit_live_nur_mit_feld(self):
        for b in (self.btn(panel=OWN), self.btn(panel="star-citizen/std--x"), self.btn(panel="gibt/esnicht"),
                  self.btn(api=False), self.btn(api="true"), self.btn(sc=None)):
            await self.press(b)
        self.assertEqual(self.calls, [])

    def test_taste_geht_vor(self):
        self.assertIsNone(self.b.api_action(self.btn(key="F13"), LIVE))

    def test_unmapped(self):
        self.b.profiles = SimpleNamespace(get=lambda k: {"origin": "bundled", "buttons": {
            "a": {"id": "a", "sc": "a", "api": True}, "b": {"id": "b", "sc": "b"}, "c": {"id": "c", "sc": "c", "key": "F13"}}})
        self.assertEqual(self.b.unmapped(LIVE), ["b"])


if __name__ == "__main__":
    unittest.main()
