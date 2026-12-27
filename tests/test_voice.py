"""Ausgabe der Ansagen (bridge/voice.py). Es wird kein Ton abgespielt."""
import array
import asyncio
import importlib.util
import tempfile
import unittest
import wave
from pathlib import Path

from bridge import voice as V
from bridge.sctelemetry.callouts import ETAS, GROUPS, HEIGHTS

ROOT = Path(__file__).resolve().parent.parent
FLY = {"ship.class": "X", "flight.landed": False, "flight.ralt": 900, "flight.vs": -5, "flight.gear": "deployed"}


def peak(path):
    with wave.open(str(path)) as w:
        return max(map(abs, array.array("h", w.readframes(w.getnframes()))))


class VoiceTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.cfg, self.played, self.sent, self.tablets = {}, [], [], 1

        async def tablet(m):
            self.sent.append(m)
            return self.tablets
        self.v = V.Voice(ROOT, self.cfg, self.cfg.__setitem__, tablet, player=self.played.append)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.v.cache = Path(tmp.name)

    async def descend(self):
        self.v.frame(FLY)
        self.v.frame({**FLY, "flight.ralt": 95})
        for _ in range(100):
            await asyncio.sleep(.01)
            if self.played or self.sent:
                break

    def test_file_for_every_callout(self):
        keys = {k for k in GROUPS if k not in ("height", "eta")} | {f"height.{h}" for h in HEIGHTS} | {f"eta.{t}" for t in ETAS}
        self.assertEqual({p.stem for p in self.v.files.glob("*.wav")}, keys | {"test"})
        spec = importlib.util.spec_from_file_location("make_callouts", ROOT / "scripts/make_callouts.py")
        make = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(make)
        self.assertEqual(set(make.TEXTS), keys | {"test"})

    async def test_off_by_default(self):
        self.assertEqual(self.v.set["output"], "off")
        self.v.frame(FLY)
        self.v.frame({**FLY, "flight.ralt": 95})
        await asyncio.sleep(.02)
        self.assertEqual((self.played, self.sent), ([], []))

    async def test_pc_only_and_quieter(self):
        self.v.change({"output": "pc", "volume": 50})
        await self.descend()
        self.assertEqual(([p.name for p in self.played], self.sent), (["height.100.wav"], []))
        self.assertAlmostEqual(peak(self.played[0]) / peak(self.v.files / "height.100.wav"), .25, delta=.01)

    async def test_tablet_only(self):
        self.v.change({"output": "tablet", "volume": 100})
        await self.descend()
        self.assertEqual((self.played, self.sent), ([], [{"t": "say", "id": "height.100", "gain": 1}]))
        self.tablets = 0
        self.assertFalse(await self.v.say("test"))          # nicht verbunden: stumm, kein Wechsel auf den PC
        self.assertEqual(self.played, [])

    async def test_silent_after_data_gap(self):
        self.v.change({"output": "pc"})
        self.v.frame(FLY)
        self.v.frame(None)
        self.v.frame({**FLY, "flight.ralt": 95})
        await asyncio.sleep(.02)
        self.assertEqual(self.played, [])

    async def test_player_error_is_no_crash(self):
        self.v.change({"output": "pc"})

        def broken(_):
            raise RuntimeError
        self.v.player = broken
        self.assertFalse(await self.v.say("test"))

    def test_settings(self):
        for bad in ({}, {"callouts": 1}, {"callouts": {"output": "x", "volume": True, "groups": 3}}):
            self.assertEqual(V.settings(bad), {"output": "off", "volume": V.VOLUME, "groups": list(V.ALL_GROUPS)})
        self.v.change({"groups": ["combat"]})
        self.assertEqual((self.cfg["callouts"]["groups"], self.v.callouts.groups), (["combat"], {"combat"}))
        for bad in ({"output": "handy"}, {"volume": 101}, {"volume": "5"}, {"groups": ["x"]}, {"groups": [["x"]]}):
            with self.assertRaises(ValueError):
                self.v.change(bad)


if __name__ == "__main__":
    unittest.main()
