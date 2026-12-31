"""Tablet springt mit (bridge/mapfollow.py): Regeln, Adressen, Abläufe mit dem Tablet; Bildteil nur mit OpenCV."""
import asyncio
import base64
import importlib
import json
import math
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from bridge import mapfollow as m

ROOT = Path(__file__).resolve().parent.parent
U = "https://mapgenie.io/spiel/maps/"
LIBS = m.libs()


class FakeWs:
    def __init__(self):
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))


class FakeProfiles:
    def __init__(self, names):
        self.maps = [{"name": n, "url": U + n} for n in names]

    def game(self, gid):
        return {"id": gid, "maps": self.maps}

    def map_games(self):
        return [self.game("spiel")]

    def detect(self, procs):
        return "spiel" if "spiel.exe" in procs else None

    def match_library(self, paths):
        return None


class FakeBridge:
    def __init__(self, names=("a",)):
        self.game, self.profiles, self.sent = "spiel", FakeProfiles(names), []
        self.keep, self.ctl_clients = mock.MagicMock(moved=mock.AsyncMock()), {}
        self.ctl_device, self.shown = {}, "spiel"        # Spiel, das das Tablet zeigt
        self.map_game = lambda dev: self.shown

    async def ctl_send(self, msg, to=None):
        if not to or to(None):
            self.sent.append(msg)


class Window(unittest.IsolatedAsyncioTestCase):
    """Kartenfenster am PC (extension-map/)."""
    async def asyncSetUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ws, self.f = FakeWs(), m.MapFollow(FakeBridge(("a", "b")), store=self.tmp)
        self.f.bridge.ctl_device = {self.ws: m.pcview.DEV}
        self.f._libs = lambda: (1, 2)

    async def test_hidden_window_does_not_start_reading(self):
        await self.f.handle(self.ws, ("spiel", "a"), {"t": "map_ready", "url": U + "a", "hidden": True})
        self.assertEqual((self.ws.sent, self.f.shots), ([], {}))
        await self.f.handle(self.ws, ("spiel", "a"), {"t": "map_ready", "url": U + "a", "hidden": False})
        self.assertEqual([x["t"] for x in self.ws.sent], ["map_scan"])
        self.f.gone(self.ws)

    async def test_covered_while_reading_is_no_failure(self):
        ready = {"t": "map_ready", "url": U + "a"}
        await self.f.handle(self.ws, ("spiel", "a"), ready)
        job = self.f.shots[self.ws]
        await self.f.handle(self.ws, ("spiel", "a"), dict(ready, hidden=True))
        job["at"] -= m.LOAD_S
        with mock.patch.object(m, "LOAD_S", 0.01):
            self.f.watch(self.ws, job)
            await asyncio.sleep(0.05)
        self.assertEqual((self.f.shots, self.f.fails), ({}, {}))

    async def test_follows_the_running_game_whatever_the_overview_shows(self):
        b, sent = self.f.bridge, []
        b.shown, b.ctl_send = "anderes", mock.AsyncMock(side_effect=lambda msg, to: sent.append(to(self.ws)))
        self.f.look, self.f._capture = lambda *a: {"map": ("spiel", "a"), "x": 1, "y": 1, "dir": None, "n": 30}, lambda *a: None
        for windows in (set(), {self.ws}):
            self.f.windows = windows
            await self.f.follow("spiel", None, {("spiel", "a"): U + "a"})
        self.assertEqual(sent, [False, True])

    async def test_reads_only_the_open_map(self):
        self.f.active = lambda: ("spiel", None, {("spiel", n): U + n for n in "ab"})
        await self.f.tour(self.ws, ("spiel", "a"), U + "a")
        self.assertEqual(self.ws.sent, [])
        self.f.bridge.ctl_device = {self.ws: "TAB1"}             # am Tablet geht es mit der nächsten weiter
        await self.f.tour(self.ws, ("spiel", "a"), U + "a")
        self.assertEqual([x["url"] for x in self.ws.sent if x["t"] == "map_open"], [U + "b"])
        self.f.gone(self.ws)


class Rules(unittest.TestCase):
    def test_bundled(self):
        r = m.validate_rules(json.loads((ROOT / "mapfollow.json").read_text(encoding="utf-8")))
        self.assertIn(None, r)
        self.assertEqual(r["tainted-grail-the-fall-of-avalon"], {"key": "M", "player": "center"})

    def test_invalid(self):
        ok = {"key": "M", "player": None}
        for bad in ({}, {"games": {}}, {"default": {"key": "LWIN"}}, {"default": ok, "games": {"../x": {}}},
                    {"default": ok, "games": {"x": {"player": "links"}}}, {"default": ok, "games": {"x": 1}},
                    {"default": ok, "games": {"x": {"player": {"hue": [0, 400], "sat": 1, "val": 1, "area": [1, 2]}}}},
                    {"default": ok, "games": {"x": {"player": {"hue": [0, 4], "sat": 1, "val": 1, "area": [2, 1]}}}}):
            with self.assertRaises(ValueError, msg=bad):
                m.validate_rules(bad)

    def test_urls(self):
        self.assertEqual(m.parse_url(U + "a?locationIds=5"), ("spiel", "a"))
        for bad in ("http://mapgenie.io/spiel/maps/a", "https://mapgenie.io.evil.de/spiel/maps/a", U + "../x", U, None, 5,
                    "https://mapgenie.io/spiel/maps/a%2f..", "https://["):
            self.assertIsNone(m.parse_url(bad), bad)

    def test_lat(self):
        self.assertAlmostEqual(m.lat_of(0), 0)
        self.assertAlmostEqual(m.lat_of(57.29577951 * 0.881373587), 45, places=5)


class Flow(unittest.IsolatedAsyncioTestCase):
    def make(self, names=("a",)):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        f = m.MapFollow(FakeBridge(names), store=Path(d.name))
        f.installed = lambda: True
        f.libs = (None, None)
        self.addCleanup(f.pool.shutdown)
        self.addCleanup(f.eye.shutdown)

        def finish(key, parts, fine=False):
            f.path(key).write_bytes(b"x")
            f.refs[key] = object()
            return True
        f._finish = finish
        return f

    async def scan(self, f, ws, name):
        n = len(ws.sent)
        await f.on_message(ws, {"t": "map_ready", "url": U + name})
        self.assertEqual([x for x in ws.sent[n:] if x["t"] != "map_state"], [{"t": "map_scan", "url": U + name}])
        await f.on_message(ws, {"t": "map_scanned", "url": U + name, "n": 0, "err": ""})

    async def test_teaching_the_own_mark(self):
        f = self.make()
        f.bridge.keep, gid, key = mock.AsyncMock(), "spiel", ("spiel", "a")
        cv = mock.Mock()
        cv.imencode.return_value = True, mock.Mock(tobytes=lambda: b"bild")
        f.libs, f.refs = (cv, mock.Mock()), {key: object()}
        img = mock.Mock(shape=(1080, 1920, 3))

        async def opened(hit, player=None):              # Karte im Spiel geöffnet
            def capture(_gid, look):
                look.frames += [(0.1 * i, img) for i in range(3)]
                look.done.set()
            f._capture = capture
            with mock.patch.object(m, "position", lambda *a: {"map": key, "n": 30, **hit}):
                await f.follow(gid, {"key": "M", "player": player}, {key: U + "a"})
            return f.teachable(gid)
        lost = {"area": (0, 0, 9, 9)}
        here = {"x": 1, "y": 0, "dir": None, **lost}
        view = {**here, "view": True}
        self.assertEqual((f.again(gid), (await f.learn(gid, {"again": True}))["why"]), (False, "gone"))
        self.assertFalse(await opened(here, "center"))
        self.assertTrue(f.again(gid))                                           # gefunden, vielleicht falsch: Zeigen geht trotzdem
        self.assertTrue(await opened(view))                                     # Zeichen unbekannt: gleich fragen
        self.assertFalse(await opened(here))                                    # gefunden: Der Knopf ist weg
        known = {"rim": 170, "dark": 0.2, "area": [0.3, 0.5]}
        self.assertEqual([await opened(lost, known), await opened(lost, known)], [False, True])      # bekannt: Vielleicht lag nur etwas darüber
        self.assertEqual((await f.learn(gid, {"id": 1}))["why"], "gone")
        first = await f.learn(gid, {})
        self.assertEqual((first["size"], f.lessons.still(gid, first["id"]), f.lessons.still(gid, 1)), ([1920, 1080], b"bild", None))
        rules = [({**known, "rim": v}, (960, 540, 10)) for v in (200, 140)]
        with mock.patch.object(m, "teach", return_value=rules) as teach:
            got = [await f.learn(gid, {"id": first["id"], "at": [0.5, 0.5], "skip": k}) for k in (0, 1, 2)]
            self.assertEqual((await f.learn(gid, {}))["id"], first["id"])         # ein zweites Tablet fängt an und sucht: Bestätigt wird, was man sah
            other = await f.learn(gid, {"id": first["id"], "at": [0.5, 0.5]})
            self.assertEqual(len({got[0]["nr"], got[1]["nr"], other["nr"]}), 3)
            self.assertEqual(teach.call_args[0][3:], ((960, 540), (0, 0, 9, 9)))
            self.assertEqual([g["mark"] and g["mark"][:2] for g in got], [[0.5, 0.5], [0.5, 0.5], None])
            for bad in ("x", [2, 0], [0.5], [None, 0]):
                self.assertEqual((await f.learn(gid, {"id": first["id"], "at": bad}))["why"], "gone")
        for ok in (True, 99):
            self.assertEqual((await f.learn(gid, {"id": first["id"], "ok": ok}))["why"], "gone")
        with mock.patch.object(f, "_keep_own", side_effect=OSError(28, "voll")), self.assertLogs("lernen", "ERROR"):
            self.assertEqual((await f.learn(gid, {"id": first["id"], "ok": got[1]["nr"]}))["why"], "error")
        self.assertTrue(f.teachable(gid))
        self.assertEqual((await f.learn(gid, {"id": first["id"], "ok": got[1]["nr"]}))["why"], "learned")
        self.assertFalse(f.teachable(gid))
        again = m.MapFollow(f.bridge, store=f.store)                            # auch nach einem Neustart des Hubs
        self.assertEqual((again.rule("spiel")["player"], again.rule("anderes")["player"]), (rules[1][0], None))
        (f.store / m.OWN).write_text('{"spiel": {"rim": "x"}}', encoding="utf-8")
        with self.assertLogs("karte", "ERROR"):
            self.assertIsNone(m.MapFollow(f.bridge, store=f.store).rule("spiel")["player"])
        self.assertTrue((f.store / "eigene-kaputt.json").exists())
        # Beim Start gesperrt: Der Hub läuft, und das nächste Anlernen löscht nicht, was in der Datei steht
        (f.store / m.OWN).write_text(json.dumps({"alt": known}), encoding="utf-8")
        f.own = None
        with mock.patch.object(Path, "read_text", side_effect=PermissionError("gesperrt")), self.assertLogs("karte", "ERROR"), self.assertLogs("lernen", "ERROR"):
            self.assertEqual(m.MapFollow(f.bridge, store=f.store).learned(), {})
            await opened(view)
            nr = (await f.learn(gid, {}))["id"]
            with mock.patch.object(m, "teach", return_value=rules):
                seen = await f.learn(gid, {"id": nr, "at": [0.5, 0.5]})
            self.assertEqual((await f.learn(gid, {"id": nr, "ok": seen["nr"]}))["why"], "error")
        self.assertEqual((await f.learn(gid, {"id": nr, "ok": seen["nr"]}))["why"], "learned")
        self.assertEqual(set(json.loads((f.store / m.OWN).read_text(encoding="utf-8"))), {"alt", "spiel"})
        # Eine ältere Serie, die erst nach einer neueren fertig wird, zählt nicht; gefunden verwirft auch das Standbild
        await opened(view)
        nr = (await f.learn(gid, {}))["id"]
        self.assertTrue(f.lessons.still(gid, nr))
        hits = [{"map": key, "n": 30, **view}, {"map": key, "n": 30, **here}]

        def look(_rule, _urls, series):
            hit = hits.pop(0)
            time.sleep(0.1)
            series.shot = b"bild", [1920, 1080], hit["area"]
            return hit
        with mock.patch.object(f, "look", look), mock.patch.object(f, "_capture", lambda *a: None):
            old = asyncio.ensure_future(f.follow(gid, {"key": "M", "player": None}, {key: U + "a"}))
            await asyncio.sleep(0.03)
            await asyncio.gather(old, f.follow(gid, {"key": "M", "player": None}, {key: U + "a"}))
        self.assertEqual((f.teachable(gid), f.lessons.still(gid, nr)), (False, None))

    async def test_teaching_again(self):
        """Der Hub findet etwas Falsches: Der Nutzer zeigt sein Zeichen trotzdem, auch wenn dabei die Karte noch einmal aufgeht."""
        f = self.make()
        f.bridge.keep, gid = mock.AsyncMock(), "spiel"
        f.libs = mock.Mock(), mock.Mock()
        hit, known = {"map": ("spiel", "a"), "x": 1, "y": 0, "n": 30}, {"rim": 170, "dark": 0.2, "area": [0.3, 0.5]}

        async def opened(jpg):
            look = m.Look()
            look.shot = jpg, [1920, 1080], None
            await f.missed(gid, {"player": known}, look, hit)
        await opened(b"eins")
        self.assertEqual((f.teachable(gid), f.bridge.keep.moved.await_count), (False, 1))        # die Seiten erfahren, dass es den Knopf gibt
        self.assertEqual((await f.learn(gid, {}))["why"], "gone")                                # angeboten wird es nicht
        start = await f.learn(gid, {"again": True})
        self.assertTrue(start["again"])
        await opened(b"zwei")
        self.assertEqual((f.lessons.still(gid, start["id"]), f.bridge.keep.moved.await_count), (b"eins", 1))
        with mock.patch.object(m, "teach", return_value=[({**known, "rim": 140}, (960, 540, 10))]):
            seen = await f.learn(gid, {"id": start["id"], "at": [0.5, 0.5]})
        self.assertEqual((await f.learn(gid, {"id": start["id"], "ok": seen["nr"]}))["why"], "learned")
        self.assertEqual((f.rule("spiel")["player"]["rim"], f.lessons.open), (140, {}))
        again = await f.learn(gid, {"again": True})                                              # wieder falsch: gleich noch einmal
        self.assertEqual(f.lessons.still(gid, again["id"]), b"zwei")

    async def test_tour_reads_all_maps_and_returns(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        opened = []
        for name in ("a", "b", "c"):
            await self.scan(f, ws, name)
            opened.append(ws.sent[-1]["url"][-1])
        self.assertEqual(opened, ["b", "c", "a"])
        n = len(ws.sent)
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
        self.assertEqual((len(ws.sent), f.tours), (n, {}))

    async def test_tour_stops_when_user_switches(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        await self.scan(f, ws, "a")
        await f.on_message(ws, {"t": "map_ready", "url": U + "c"})     # statt "b"
        self.assertEqual(f.tours, {})

    async def test_interrupted_tour_goes_on_when_it_is_quiet(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        await self.scan(f, ws, "a")
        with mock.patch.object(m, "QUIET_S", 0.05):
            f.last = (time.monotonic(), {"t": "map_pos", "url": U + "a"})        # Karte im Spiel geöffnet: Das Tablet springt zurück
            await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
            n = len(ws.sent)
            self.assertEqual(f.tours, {})
            f.last = (time.monotonic() + 0.1, f.last[1])                         # und gleich noch einmal: weiter warten
            await asyncio.sleep(0.08)
            self.assertEqual(len(ws.sent), n)
            await asyncio.sleep(0.2)
            self.assertEqual([(x["t"], x["url"][-1]) for x in ws.sent[n:]], [("map_open", "b")])
            f.gone(ws)
            self.assertEqual((f.tours, f.later), ({}, {}))

    async def test_map_chosen_by_hand_is_left_alone(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        await self.scan(f, ws, "a")
        with mock.patch.object(m, "QUIET_S", 0.02):
            n = len(ws.sent) + 1
            await self.scan(f, ws, "c")                                            # statt "b", im Spiel war keine Karte offen
            self.assertEqual(ws.sent[-1]["t"], "map_scan")
            await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
            await asyncio.sleep(0.08)
        self.assertEqual((ws.sent[n:], f.later), ([], {}))

    async def test_missing_maps_on_request(self):
        """Knopf „Fehlende jetzt einlesen“: auch ohne laufendes Spiel, auch was schon aufgegeben war."""
        f, ws = self.make(("a", "b", "c")), FakeWs()
        f.bridge.ctl_clients, f.bridge.game = {ws: None}, None
        await self.scan(f, ws, "a")
        f.fails[("spiel", "b")], f.hand = m.MAX_FAILS, {"spiel"}
        self.assertEqual(f.state(ws)["games"], {"spiel": {"have": 1, "all": 3, "now": None, "busy": False}})
        n = len(ws.sent)
        await f.on_message(ws, {"t": "map_missing", "game": "spiel", "url": U + "a"})
        self.assertEqual(ws.sent[-1]["games"]["spiel"], {"have": 1, "all": 3, "now": "b", "busy": True})
        await self.scan(f, ws, "b")
        self.assertEqual(ws.sent[-1]["games"]["spiel"], {"have": 2, "all": 3, "now": "c", "busy": True})
        await self.scan(f, ws, "c")
        self.assertEqual((ws.sent[-1]["games"], f.tours), ({}, {}))
        self.assertEqual([x["url"][-1] for x in ws.sent[n:] if x["t"] == "map_open"], ["b", "c", "a"])
        n = len(ws.sent)
        for bad in ({"game": "gibtesnicht"}, {"game": 5}, {}, {"game": "spiel", "url": "https://evil.example/x"}):
            await f.on_message(ws, {"t": "map_missing", **bad})
        self.assertEqual({x["t"] for x in ws.sent[n:]}, {"map_state"})

    async def test_missing_starts_with_the_map_on_screen(self):
        f, ws = self.make(("a", "b")), FakeWs()
        await f.on_message(ws, {"t": "map_missing", "game": "spiel", "url": U + "b"})
        self.assertEqual([(x["t"], x["url"][-1]) for x in ws.sent], [("map_scan", "b")])      # nicht erst neu laden
        self.assertEqual(f.state(ws)["games"]["spiel"]["now"], "b")

    async def test_map_that_does_not_load_ends_the_tour(self):
        f, ws = self.make(("a", "b")), FakeWs()
        f.bridge.ctl_clients = {ws: None}
        with mock.patch.object(m, "LOAD_S", 0.03):
            await f.on_message(ws, {"t": "map_missing", "game": "spiel", "url": None})
            self.assertEqual(ws.sent[-1]["games"]["spiel"]["now"], "a")
            await asyncio.sleep(0.1)
        self.assertEqual((ws.sent[-1]["games"]["spiel"]["now"], f.tours), (None, {}))

    async def test_scan_that_breaks_off_silently_ends(self):
        f, ws = self.make(("a", "b")), FakeWs()
        f.bridge.ctl_clients = {ws: None}
        with mock.patch.object(m, "LOAD_S", 0.06), mock.patch.object(m, "shot_features", lambda *a: ([], [], 1, None)):
            await f.on_message(ws, {"t": "map_missing", "game": "spiel", "url": U + "a"})
            for _ in range(4):                                                     # langsam, aber es kommt noch etwas
                await asyncio.sleep(0.03)
                await f.on_message(ws, {"t": "map_shot", "url": U + "a"})
            self.assertEqual(ws.sent[-1]["games"]["spiel"]["now"], "a")
            self.assertIn(ws, f.shots)
            await asyncio.sleep(0.2)
        self.assertEqual((ws.sent[-1]["games"]["spiel"], f.shots, f.tours), ({"have": 0, "all": 2, "now": None, "busy": False}, {}, {}))

    async def test_error_while_reading_ends_the_tour(self):
        """Platte voll beim Speichern: „Liest …“ verschwindet, der Knopf kommt wieder."""
        f, ws = self.make(("a", "b")), FakeWs()
        f.bridge.ctl_clients = {ws: None}
        f._finish = mock.Mock(side_effect=OSError(28, "voll"))
        f.submit(ws, {"t": "map_missing", "game": "spiel", "url": U + "a"})
        f.submit(ws, {"t": "map_scanned", "url": U + "a", "n": 0})
        await asyncio.sleep(0.1)
        self.assertEqual((ws.sent[-1]["games"]["spiel"], f.tours), ({"have": 0, "all": 2, "now": None, "busy": False}, {}))
        f.queues[ws][1].cancel()

    async def test_map_read_by_another_tablet_meanwhile(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        await self.scan(f, ws, "a")
        await self.scan(f, FakeWs(), "b")
        n = len(ws.sent)
        await f.on_message(ws, {"t": "map_ready", "url": U + "b"})
        self.assertEqual([(x["t"], x["url"][-1]) for x in ws.sent[n:]], [("map_open", "c")])

    async def test_returns_to_the_map_of_another_game(self):
        f, ws = self.make(("a",)), FakeWs()
        other = {"id": "anderes", "name": "Anderes", "maps": [{"name": "x", "url": "https://mapgenie.io/anderes/maps/x"}]}
        f.bridge.profiles.map_games = lambda: [f.bridge.profiles.game("spiel"), other]
        await f.on_message(ws, {"t": "map_missing", "game": "spiel", "url": other["maps"][0]["url"]})
        await self.scan(f, ws, "a")
        self.assertEqual([(x["game"], x["url"][-1]) for x in ws.sent if x["t"] == "map_open"], [("spiel", "a"), ("anderes", "x")])

    async def test_hand_choice_counts_for_this_game_only(self):
        f, ws = self.make(("a", "b")), FakeWs()
        await self.scan(f, ws, "a")
        f.tours.clear()
        f.hand, f.bridge.game = {"spiel"}, "anderes"
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
        self.assertEqual(f.hand, set())
        f.gone(ws)

    async def test_map_that_never_loads_is_given_up(self):
        f, ws = self.make(("a", "b")), FakeWs()
        await self.scan(f, ws, "a")
        with mock.patch.object(m, "QUIET_S", 0.01):
            for _ in range(5):
                f.last = (time.monotonic(), {"t": "map_pos", "url": U + "a"})
                await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
                await asyncio.sleep(0.05)
        self.assertEqual(sum(x["t"] == "map_open" for x in ws.sent), m.MAX_FAILS)

    async def test_no_tour_with_many_maps_or_other_game(self):
        f, ws = self.make([chr(97 + i) for i in range(m.TOUR_MAX + 1)]), FakeWs()
        await self.scan(f, ws, "a")
        self.assertEqual(ws.sent[-1]["t"], "map_scan")
        f, ws = self.make(("a", "b")), FakeWs()
        f.bridge.game = None
        await self.scan(f, ws, "a")
        self.assertEqual(ws.sent[-1]["t"], "map_scan")

    async def test_failed_scan_is_not_stored(self):
        f, ws = self.make(), FakeWs()
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
        await f.on_message(ws, {"t": "map_scanned", "url": U + "a", "n": 0, "err": "x"})
        self.assertEqual((f.refs, f.shots), ({}, {}))

    async def test_library_is_loaded_for_the_first_map(self):
        f, ws = self.make(), FakeWs()
        f.libs, calls = None, []

        def load():
            calls.append(1)
            f.libs = (None, None)
            return f.libs
        f._libs = load
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
        self.assertEqual((ws.sent[0]["t"], len(calls)), ("map_scan", 1))

    async def test_locked_library_is_reported_once_and_loads_after_the_repair(self):
        lib, path, real = Path(tempfile.mkdtemp()), list(sys.path), {k: v for k, v in sys.modules.items() if k.split(".")[0] in ("cv2", "numpy")}
        self.addCleanup(shutil.rmtree, lib, True)

        def restore():
            sys.path[:] = path
            for k in [k for k in sys.modules if k.split(".")[0] in ("cv2", "numpy")]:
                del sys.modules[k]
            sys.modules.update(real)
        self.addCleanup(restore)
        for k in real:
            del sys.modules[k]
        for name in ("cv2", "numpy"):                    # gesperrte Ordner: Python sieht sie, aber keine Datei darin
            (lib / name).mkdir()
        sys.path[:] = [str(lib)]
        f = self.make()
        f.libs = None
        with mock.patch.object(m, "LIB", lib), mock.patch.object(m, "locked", lambda p: True), self.assertLogs("karte", "WARNING") as logs:
            self.assertIsNone(f._libs())
            self.assertIsNone(f._libs())
            self.assertEqual(len(logs.output), 1)
            self.assertIn("update.bat", logs.output[0])
            (lib / "cv2" / "__init__.py").write_text("import numpy; numpy.array; setNumThreads = print")     # nur OpenCV wieder lesbar
            importlib.invalidate_caches()
            self.assertIsNone(f._libs())
            (lib / "numpy" / "__init__.py").write_text("array = list")
            importlib.invalidate_caches()
            self.assertIsNotNone(f._libs())

    async def test_faint_map_is_read_again_closer(self):
        f, ws = self.make(), FakeWs()
        done, seen = f._finish, []
        f._finish = lambda key, parts, fine: done(key, parts) if fine else 1.5
        with mock.patch.object(m, "AGAIN_S", 0), mock.patch.object(m, "shot_features", lambda cv, np, msg, fine: seen.append(fine) or ([], [], 1, [])):
            await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
            for n in (1, 50):                            # grob, dann mehr Aufnahmen, als grob erlaubt sind
                for _ in range(n):
                    await f.on_message(ws, {"t": "map_shot", "url": U + "a"})
                await f.on_message(ws, {"t": "map_scanned", "url": U + "a", "n": n, "err": ""})
        self.assertEqual([x for x in ws.sent if x["t"] == "map_scan"], [{"t": "map_scan", "url": U + "a"}, {"t": "map_scan", "url": U + "a", "fine": 1.5}])
        self.assertEqual((seen, f.shots, f.path(("spiel", "a")).exists()), ([False] + [True] * 50, {}, True))

    async def test_unreadable_maps_do_not_loop(self):
        f, ws = self.make(("a", "b", "c")), FakeWs()
        f._finish = lambda key, parts, fine: False
        name, loads = "a", 0
        while name and loads < 30:                       # Tablet: jede verlangte Karte laden und einlesen
            loads, n = loads + 1, len(ws.sent)
            await f.on_message(ws, {"t": "map_ready", "url": U + name})
            if [x["t"] for x in ws.sent[n:]] != ["map_scan"]:
                break
            n = len(ws.sent)
            await f.on_message(ws, {"t": "map_scanned", "url": U + name, "n": 0, "err": ""})
            name = next((x["url"][-1] for x in ws.sent[n:] if x["t"] == "map_open"), None)
        self.assertLess(loads, 6)

    async def test_incomplete_scan_is_not_stored(self):
        f, ws = self.make(), FakeWs()
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})
        await f.on_message(ws, {"t": "map_scanned", "url": U + "a", "n": 3, "err": ""})
        self.assertEqual((f.refs, f.fails), ({}, {("spiel", "a"): 1}))

    async def test_error_keeps_the_queue_alive(self):
        f, ws = self.make(("a", "b")), FakeWs()

        def full(key, parts, fine):
            raise OSError("Platte voll")
        f._finish = full
        with self.assertLogs("karte", "ERROR"):
            for t in ("map_ready", "map_scanned", "map_ready"):
                f.submit(ws, {"t": t, "url": U + "a", "n": 0, "err": ""})
            f.submit(ws, {"t": "map_ready", "url": U + "b"})
            for _ in range(100):
                await asyncio.sleep(0.01)
                if len(ws.sent) == 2:
                    break
        self.assertEqual([x["url"][-1] for x in ws.sent], ["a", "b"])  # a nicht noch einmal
        f.gone(ws)
        self.assertEqual((f.queues, f.shots), ({}, {}))

    async def test_unrequested_shots_are_ignored(self):
        f, ws = self.make(), FakeWs()
        await f.on_message(ws, {"t": "map_shot", "url": U + "a", "img": "x"})
        await f.on_message(ws, {"t": "map_scanned", "url": U + "a"})
        self.assertEqual((ws.sent, f.refs), ([], {}))

    async def follow(self, hits):   # hits = Ergebnis der Auswertung
        f = self.make()
        f.look = lambda *a: hits
        f._capture = lambda *a: None
        return f, await f.follow("spiel", {"key": "M", "player": None}, {("spiel", "a"): U + "a"})

    async def test_position_is_sent_and_repeated(self):
        k = ("spiel", "a")
        f, r = await self.follow({"map": k, "x": 0.5, "y": 0.25, "dir": 90.4, "n": 99})
        self.assertTrue(r)
        msg = f.bridge.sent[0]
        self.assertEqual((msg["t"], msg["url"], msg["lng"], msg["dir"]), ("map_pos", U + "a", 0.5, 90))
        f.bridge.keep.moved.assert_awaited_once()
        f.refs[k] = mock.MagicMock(span=lambda: 2.0)
        near = [f.near({"url": U + u, "lng": x, "lat": m.lat_of(0.25)}) for u, x in (("a", 0.6), ("a", 0.8), ("b", 0.5))]
        self.assertAlmostEqual(near[0], 0.1)                           # höchstens ein Zehntel der Kartenbreite
        self.assertEqual(near[1:], [None, None])
        ws = FakeWs()
        await f.on_message(ws, {"t": "map_ready", "url": U + "a"})     # Karte neu geladen
        self.assertEqual(ws.sent, [dict(msg, old=True)])

    async def test_tablet_showing_another_game_stays_there(self):
        f = self.make()
        f.look, f._capture, f.bridge.shown = lambda *a: {"map": ("spiel", "a"), "x": 0.5, "y": 0.25, "dir": None, "n": 99}, lambda *a: None, "anderes"
        self.assertTrue(await f.follow("spiel", {"key": "M", "player": None}, {("spiel", "a"): U + "a"}))
        self.assertEqual((f.bridge.sent, f.last[1]["lng"]), ([], 0.5))       # gemerkt ist die Stelle trotzdem

    async def test_no_position_sends_nothing(self):
        k = ("spiel", "a")
        for hits in (None, {"map": k, "n": 40}):
            f, r = await self.follow(hits)
            self.assertEqual((r, f.bridge.sent), (False, []))

    async def test_only_the_running_game_is_captured(self):
        f = self.make()
        self.assertTrue(f._is_game("spiel", r"C:\Spiele\Spiel.exe"))
        self.assertFalse(f._is_game("spiel", r"C:\Windows\explorer.exe"))
        self.assertFalse(f._is_game(None, r"C:\Windows\explorer.exe"))
        f.bridge.game = None
        self.assertIsNone(f.active())


class Keys(unittest.IsolatedAsyncioTestCase):
    """run(): Kartentaste zu bestimmten Zeiten; die Aufnahme dauert 0,2 s, jede Auswertung 0,15 s."""

    async def press(self, times, opened):
        """opened(n) -> ist die Karte nach n Drücken zu sehen? Ergebnis: Zahl der gesendeten Positionen."""
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        f = m.MapFollow(FakeBridge(), store=Path(d.name))
        cv = mock.Mock()
        cv.imencode.return_value = True, mock.Mock(tobytes=lambda: b"bild")
        f.installed, f.libs, f.refs = (lambda: True), (cv, None), {("spiel", "a"): object()}
        f.bridge.ctl_clients = {1: None}
        t0 = time.monotonic()

        self.bursts = []

        def capture(gid, look):
            self.bursts.append(look)
            start = time.monotonic()
            while time.monotonic() - start < 0.2 and not look.stop.is_set():
                look.frames.append((time.monotonic() - start, mock.Mock(shape=(1080, 1920, 3), open=bool(look.frames) and opened(len(times) - len(left)))))
                time.sleep(0.05)
            look.done.set()

        def position(cv, np, img, refs, player):
            time.sleep(0.15)
            return {"map": ("spiel", "a"), "x": 1, "y": 0, "dir": None, "n": 50, "area": None} if img.open else None
        f._capture, left, down = capture, sorted(times), []

        def key(vk):                                     # je Druck einmal True, auch wenn die Abfrage hängt
            if left and not down and time.monotonic() - t0 >= left[0]:
                down.append(left.pop(0))
                return True
            down.clear()
            return False
        with mock.patch.object(m, "position", position), mock.patch.object(m, "OPEN_S", 0.1), mock.patch.object(
                m, "key_down", key):
            task = asyncio.ensure_future(f.run(0.005))
            await asyncio.sleep(1.6)
            task.cancel()
        f.pool.shutdown()
        f.eye.shutdown()
        return len(f.bridge.sent)

    async def test_closed_while_still_computing(self):
        self.assertEqual(await self.press([0.1, 0.38], lambda n: n == 1), 1)

    async def test_quick_look(self):
        self.assertEqual(await self.press([0.1, 0.22], lambda n: n == 1), 1)

    async def test_stay_open(self):
        self.assertEqual(await self.press([0.1], lambda n: n == 1), 1)

    async def test_closed_and_opened_again_at_once(self):
        """Der zweite Druck kommt noch während der ersten Serie: Auch er bekommt eine eigene."""
        self.assertEqual(await self.press([0.1, 0.22], lambda n: n == 2), 1)
        self.assertEqual([look.closed.is_set() for look in self.bursts], [True, False])

    async def test_stale_burst_is_not_computed(self):
        with tempfile.TemporaryDirectory() as d:
            f = m.MapFollow(FakeBridge(), store=Path(d))
            f._ref, look = mock.Mock(side_effect=AssertionError("gerechnet")), m.Look()
            look.frames.append((0, "bild"))
            look.stale.set()
            look.done.set()
            self.assertIsNone(f.look({}, {("spiel", "a"): ""}, look))
            self.assertEqual(look.frames, [])

    async def test_many_presses_do_not_pile_up(self):
        """Etwa beim Tippen im Chat: Serien, die noch warten, während zwei neuere da sind, werden nicht mehr gerechnet."""
        await self.press([0.05 + 0.03 * i for i in range(8)], lambda n: False)
        self.assertEqual([look.stale.is_set() for look in self.bursts[-2:]], [False, False])
        self.assertGreaterEqual(sum(look.stale.is_set() for look in self.bursts), 4)

    async def test_no_map(self):
        self.assertEqual(await self.press([0.1, 0.5], lambda n: False), 0)


class Burst(unittest.TestCase):
    """Bilderserie: Buchstabe = Karte an dieser Stelle, "-" = keine Karte im Bild, "?" = Karte ohne eigene Position."""

    def run_(self, frames, closed=False, step=0.15):
        done, shut, seen = threading.Event(), threading.Event(), []
        done.set()
        if closed:
            shut.set()

        def find(c):
            seen.append(c)
            return None if c == "-" else {"map": "k", "n": 50} if c == "?" else {
                "map": "k", "x": ord(c), "y": 0, "dir": None, "n": 100 - ord(c) % 50}
        r = m.evaluate([(i * step, c) for i, c in enumerate(frames)], done, shut, find)
        return (chr(r["x"]) if "x" in r else "?") if r else None, len(seen)

    def test_open_and_stay(self):
        self.assertEqual(self.run_("---aaaaaaa")[0], "a")
        self.assertLessEqual(self.run_("---aaaaaaa")[1], 3)         # nicht die ganze Serie rechnen

    def test_short_look(self):
        for frames in ("-a", "-aa-", "a", "aa", "-a--", "--a", "aa--"):
            self.assertEqual(self.run_(frames, closed=True)[0], "a", frames)

    def test_sliding_in_uses_resting_place(self):
        self.assertEqual(self.run_("-bcaaaaaaa")[0], "a")
        self.assertEqual(self.run_("-bcaa", closed=True)[0], "a")

    def test_closing_is_ignored(self):
        self.assertEqual(self.run_("aa--------"), (None, 2))        # nur erstes und letztes Bild gerechnet
        self.assertIsNone(self.run_("abc-------")[0])

    def test_closed_and_opened_again(self):
        self.assertEqual(self.run_("a-----------", closed=True), (None, 3))       # sonst rechnete er 14 s an allen Bildern

    def test_opens_at_once(self):
        self.assertEqual(self.run_("aaaaaaaaaa")[0], "a")

    def test_closed_with_other_key(self):
        self.assertEqual(self.run_("-aaa------")[0], "a")           # Esc: kein zweiter Druck der Kartentaste

    def test_nothing(self):
        self.assertIsNone(self.run_("----------")[0])
        self.assertIsNone(self.run_("")[0])
        self.assertEqual(self.run_("-???", closed=True)[0], "?")
        self.assertLessEqual(self.run_("-" * 14)[1], m.LATE)

    def test_closing_is_ignored_when_everything_is_done_early(self):
        done, frames = threading.Event(), [(0, "a"), (0.1, "-"), (0.2, "-")]
        threading.Timer(0.1, done.set).start()          # Ende der Aufnahme kommt erst nach der letzten Auswertung
        r = m.evaluate(frames, done, threading.Event(), lambda c: None if c == "-" else {
            "map": "k", "x": 1, "y": 0, "dir": None, "n": 50})
        self.assertIsNone(r)


@unittest.skipUnless(LIBS, "OpenCV nicht installiert")
class Vision(unittest.TestCase):
    def setUp(self):
        self.cv, self.np = LIBS
        rng = self.np.random.default_rng(7)
        w = self.np.full((1000, 1600, 3), 150, self.np.uint8)
        for _ in range(900):
            x, y, a, b = (int(v) for v in rng.integers([0, 0, 4, 4], [1600, 1000, 60, 60]))
            c = tuple(int(v) for v in rng.integers(40, 200, 1).repeat(3))
            self.cv.ellipse(w, (x, y), (a, b), int(rng.integers(0, 180)), 0, 360, c, int(rng.integers(1, 4)))
        self.world = w

    def shot(self, x, y, w=800, h=500):
        ok, jpg = self.cv.imencode(".jpg", self.world[y:y + h, x:x + w])
        return {"img": base64.b64encode(jpg.tobytes()).decode(), "x0": x / 1000, "x1": (x + w) / 1000,
                "y0": -y / 1000, "y1": -(y + h) / 1000}

    def ref(self):
        parts = [m.shot_features(self.cv, self.np, self.shot(x, y)) for x in (0, 800) for y in (0, 500)]
        c = self.np.concatenate
        return m.Reference(self.cv, self.np, c([p[0] for p in parts]), c([p[1] for p in parts]), parts[0][2])

    def test_locate_after_save(self):
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "x" / "spiel--a.npz"
            self.ref().save(p)
            ref = m.Reference.load(cv, np, p)
        view = cv.resize(self.world[200:700, 500:1300], None, fx=1.7, fy=1.7, interpolation=cv.INTER_CUBIC)
        refs = {("spiel", "a"): ref}
        r = m.position(cv, np, view, refs, "center")
        self.assertAlmostEqual(r["x"], 0.9, delta=0.003)
        self.assertAlmostEqual(r["y"], -0.45, delta=0.003)
        self.assertTrue(m.position(cv, np, view, refs, None)["view"])
        whole = m.position(cv, np, self.world, refs, None)
        self.assertNotIn("x", whole)                       # ganze Karte sichtbar: kein Ausschnitt
        noise = np.random.default_rng(1).integers(0, 255, view.shape, dtype=np.uint8)
        self.assertIsNone(m.position(cv, np, noise, refs, "center"))

    def test_faint_map(self):
        """Nur dünne Linien und weiche Flächen, das Spiel zeigt sie viel näher und deckt einen Teil zu."""
        cv, np = LIBS
        rng = np.random.default_rng(3)
        soft = cv.GaussianBlur(rng.random((1000, 1600)).astype(np.float32), (0, 0), 14)
        soft = (soft - soft.min()) / np.ptp(soft)
        world = (120 + 20 * soft).astype(np.uint8)
        for level in np.linspace(0.2, 0.8, 16):
            cv.drawContours(world, cv.findContours((soft > level).astype(np.uint8), cv.RETR_LIST, cv.CHAIN_APPROX_NONE)[0], -1, 112, 1)
        self.world = cv.cvtColor(world, cv.COLOR_GRAY2BGR)
        f = m.MapFollow(FakeBridge(), store=Path(tempfile.mkdtemp()))
        self.addCleanup(shutil.rmtree, f.store)
        self.addCleanup(f.pool.shutdown)
        self.addCleanup(f.eye.shutdown)
        f.libs, key = (cv, np), ("spiel", "a")
        spots = [(x, y) for x in (0, 800) for y in (0, 500)]
        with mock.patch.object(m, "FAINT", 10 ** 6):
            self.assertEqual(f._finish(key, [m.shot_features(cv, np, self.shot(x, y)) for x, y in spots]), 2.0)
        self.assertFalse(f.path(key).exists())
        self.assertTrue(f._finish(key, [m.shot_features(cv, np, self.shot(x, y), True) for x, y in spots], True))
        refs = {key: m.Reference.load(cv, np, f.path(key))}
        view = cv.resize(self.world[300:660, 500:1140], None, fx=3, fy=3, interpolation=cv.INTER_CUBIC)
        view[:, :300] = 40                                 # noch nicht aufgedeckt
        r = m.position(cv, np, view, refs, "center")
        self.assertAlmostEqual(r["x"], 0.82, delta=0.003)
        self.assertAlmostEqual(r["y"], -0.48, delta=0.003)
        near = cv.resize(self.world[400:625, 600:1000], (1920, 1080), interpolation=cv.INTER_CUBIC)      # erst die zweite Höhe erkennt sie
        self.assertAlmostEqual(m.position(cv, np, near, refs, "center")["x"], 0.8, delta=0.003)
        fog = np.random.default_rng(4).integers(48, 60, (68, 120), dtype=np.uint8)                        # weit herausgezoomt, ringsum Nebel
        fog = cv.cvtColor(cv.resize(fog, (1920, 1080), interpolation=cv.INTER_CUBIC), cv.COLOR_GRAY2BGR)
        fog[200:300, 300:433] = cv.resize(self.world[200:700, 500:1167], (133, 100), interpolation=cv.INTER_AREA)
        with mock.patch.object(m, "FINE_H", m.FINE_H[:2]):
            self.assertIsNone(m.position(cv, np, fog, refs, "center"))
        with mock.patch.object(m, "TRACE", 99):            # ohne Spur in den groben Höhen wird die große gar nicht gerechnet
            self.assertIsNone(m.position(cv, np, fog, refs, "center"))
        r = m.position(cv, np, fog, refs, "center")
        self.assertAlmostEqual(r["x"], 0.5 + (960 - 300) * 0.667 / 133, delta=0.02)
        self.assertAlmostEqual(r["y"], -0.2 - (540 - 200) * 0.5 / 100, delta=0.02)
        noise = cv.GaussianBlur(np.random.default_rng(1).integers(0, 255, view.shape, dtype=np.uint8), (0, 0), 3)
        self.assertIsNone(m.position(cv, np, noise, refs, "center"))
        self.assertIsNone(m.position(cv, np, np.full_like(view, 90), refs, "center"))
        world = np.random.default_rng(2).integers(0, 255, (270, 480), dtype=np.uint8)
        world = cv.cvtColor(cv.resize(world, (1920, 1080), interpolation=cv.INTER_CUBIC), cv.COLOR_GRAY2BGR)       # überall Einzelheiten
        with mock.patch.object(m.Reference, "vote", return_value=None) as vote:
            m.position(cv, np, world, refs, "center")
        self.assertEqual([len(c.args[0]) for c in vote.call_args_list], [0, 0])    # so ein Bild wird gar nicht erst verglichen
        self.assertIsNone(refs[key].desc)                  # nur noch verdichtet im Speicher
        f.refs = dict(refs)
        f.free()                                           # Spiel zu Ende
        self.assertIsNone(f.refs[key].matcher)
        self.assertGreater(f.refs[key].span(), 0)          # „In der Nähe“ geht weiter
        self.assertAlmostEqual(m.position(cv, np, view, {key: f._ref(key)}, "center")["x"], 0.82, delta=0.003)

    def test_old_faint_file_is_read_again(self):
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "a.npz"
            np.savez_compressed(p, version=m.VERSION, pts=np.zeros((900, 2)), desc=np.zeros((900, 128), np.uint8), unit=1)
            with self.assertRaises(ValueError):
                m.Reference.load(cv, np, p)

    def test_mark_with_direction(self):
        cv, np = LIBS
        rule = {"hue": [172, 8], "sat": 150, "val": 70, "area": [0.2, 2.0]}
        img = np.full((1440, 2000, 3), 170, np.uint8)
        cv.circle(img, (900, 700), 16, (30, 30, 210), -1)
        cv.fillPoly(img, [np.array([(912, 690), (912, 710), (934, 700)])], (30, 30, 210))
        (x, y), turn = m.find_mark(cv, np, img, rule)
        self.assertTrue(abs(x - 900) <= 3 and abs(y - 700) <= 3, (x, y))
        self.assertAlmostEqual(turn, 90, delta=6)
        cv.circle(img, (300, 300), 16, (30, 30, 210), -1)  # zweites rotes Zeichen: nicht eindeutig
        self.assertIsNone(m.find_mark(cv, np, img, rule))
        (x, y), _ = m.find_mark(cv, np, img, rule, (600, 100, 1900, 1300))  # das zweite liegt neben der Karte
        self.assertTrue(abs(x - 900) <= 3 and abs(y - 700) <= 3, (x, y))
        self.assertIsNone(m.find_mark(cv, np, img, rule, (320, 100, 1900, 1300)))  # knapp am Rand: nicht eindeutig

    def test_arrow_between_orange_markers(self):
        """Enshrouded: Die Quest-Rauten sind fast so rot wie der Pfeil (Farbton 10 und 5, gemessen)."""
        cv, np = LIBS
        rule = m.validate_rules(json.loads(m.RULES.read_text(encoding="utf-8")))["enshrouded"]["player"]
        def color(hue, sat, val):
            return [int(v) for v in cv.cvtColor(np.uint8([[[hue, sat, val]]]), cv.COLOR_HSV2BGR)[0, 0]]
        img = np.full((1080, 3840, 3), 130, np.uint8)
        cv.fillPoly(img, [np.array([(1000, 500), (1015, 538), (1000, 530), (985, 538)])], color(5, 189, 245))
        for x in (400, 1800):
            cv.fillPoly(img, [np.array([(x, 300), (x + 16, 316), (x, 332), (x - 16, 316)])], color(10, 199, 214))
        (x, y), turn = m.find_mark(cv, np, img, rule)
        self.assertLess(max(abs(x - 1000), abs(y - 522)), 10)
        self.assertLess(min(turn, 360 - turn), 10)

    def test_arrow_below_another_player(self):
        """Enshrouded: Das blaue Zeichen eines Mitspielers liegt über dem Pfeil, vom Rot bleibt die Hälfte (gemessen 0,14 bis 0,26)."""
        cv, np = LIBS
        rule = m.validate_rules(json.loads(m.RULES.read_text(encoding="utf-8")))["enshrouded"]["player"]
        def draw(*at):
            img = np.full((1080, 3840, 3), 130, np.uint8)
            for x, y in at:
                cv.fillPoly(img, [np.array([(x, y - 22), (x + 15, y + 16), (x, y + 8), (x - 15, y + 16)])], (64, 88, 245))
                cv.circle(img, (x + 5, y), 7, (235, 165, 90), -1)
                cv.fillPoly(img, [np.array([(x - 3, y + 8), (x + 13, y + 8), (x + 5, y + 22)])], (235, 165, 90))
            return img
        (x, y), turn = m.find_mark(cv, np, draw((1000, 522)), rule)
        self.assertLess(max(abs(x - 1000), abs(y - 522)), 15)
        self.assertIsNone(turn)                            # die Spitze kann verdeckt sein
        self.assertIsNone(m.find_mark(cv, np, draw((1000, 522)), {k: v for k, v in rule.items() if k != "part"}))
        self.assertIsNone(m.find_mark(cv, np, draw((1000, 522), (1500, 600)), rule))       # welches?
        for edge in ((70, 200), (1885, 86), (3790, 500), (1500, 1020)):                    # dort liegen Reiter und Symbole des Spiels
            self.assertIsNone(m.find_mark(cv, np, draw(edge), rule), edge)
            self.assertIsNotNone(m.find_mark(cv, np, draw(edge, (1000, 522)), rule), edge)
        self.assertIsNone(m.find_mark(cv, np, draw((1000, 522)), rule, (1500, 100, 3000, 900)))      # liegt neben der Karte
        img = np.full((1080, 3840, 3), 130, np.uint8)
        cv.circle(img, (1000, 522), 7, (64, 88, 245), -1)  # kleines rotes Zeichen, auf dem niemand steht: nicht der Pfeil
        self.assertIsNone(m.find_mark(cv, np, img, rule))
        img = np.full((1080, 3840, 3), 130, np.uint8)      # nur ein Flügel verdeckt: groß genug, die Spitze wäre aber geraten
        cv.fillPoly(img, [np.array([(1000, 500), (1015, 538), (1000, 530), (985, 538)])], (64, 88, 245))
        whole = m.find_mark(cv, np, img, rule)
        cv.circle(img, (1012, 534), 9, (235, 165, 90), -1)
        (x, y), turn = m.find_mark(cv, np, img, rule)
        self.assertIsNotNone(whole[1])
        self.assertLess(max(abs(x - 1000), abs(y - 522)), 15)
        self.assertIsNone(turn)
        with self.assertRaises(ValueError):
            m.validate_rules({"default": {"key": "M", "player": {**rule, "part": 0.9}}})

    def test_mark_with_white_rim(self):
        """Conan: schwarzer Tropfen mit weißem Rand. Weiße Schrift, ein heller Fleck und ein dunkler ohne Rand sind es nicht."""
        cv, np = LIBS
        rule = m.validate_rules(json.loads(m.RULES.read_text(encoding="utf-8")))["conan-exiles"]["player"]
        img = np.full((1080, 3840, 3), (40, 110, 140), np.uint8)
        cv.circle(img, (400, 300), 13, (240, 240, 240), -1)
        cv.circle(img, (700, 300), 13, (20, 20, 20), -1)
        cv.putText(img, "Player", (1000, 300), cv.FONT_HERSHEY_SIMPLEX, 1, (255, 255, 255), 2)
        self.assertIsNone(m.find_mark(cv, np, img, rule))

        def drop(x, y):                          # Spitze nach rechts
            for r, tip, tone in ((12, 19, 245), (8, 12, 15)):
                cv.circle(img, (x, y), r, (tone,) * 3, -1)
                cv.fillPoly(img, [np.array([(x + r // 2, y - r + 1), (x + r // 2, y + r - 1), (x + tip, y)])], (tone,) * 3)
        drop(1900, 540)
        (x, y), turn = m.find_mark(cv, np, img, rule)
        self.assertLess(max(abs(x - 1900), abs(y - 540)), 4)
        self.assertAlmostEqual(turn, 90, delta=8)
        cv.circle(img, (1900, 540), 120, (255, 255, 255), 3)      # ein weißer Kreis darum stört nicht
        self.assertAlmostEqual(m.find_mark(cv, np, img, rule)[1], 90, delta=8)
        small = cv.resize(img, None, fx=2 / 3, fy=2 / 3, interpolation=cv.INTER_AREA)
        (x, y), _ = m.find_mark(cv, np, small, rule)
        self.assertLess(max(abs(x - 1267), abs(y - 360)), 4)
        drop(2500, 540)                          # zwei: nicht eindeutig
        self.assertIsNone(m.find_mark(cv, np, img, rule))
        self.assertTrue(m.find_mark(cv, np, img, rule, (1000, 100, 2200, 1000)))      # das zweite liegt neben der Karte
        for bad in ({"rim": 170, "area": [0.3, 0.5]}, {**rule, "part": 0.1}, {**rule, "hue": [2, 8]}, *({**rule, "rim": v} for v in (0, 300, True, "170")),
                    *({**rule, "dark": v} for v in (0, 1.5, True, "0.2"))):
            with self.assertRaises(ValueError):
                m.validate_rules({"default": {"key": "M", "player": bad}})

    def test_mark_is_learned_from_one_tap(self):
        """Ein Tipp daneben reicht, die Regel findet das Zeichen dann auch an anderer Stelle und gedreht."""
        cv, np = LIBS

        def view(at, turn, tone, rim=False):
            img = np.full((1080, 1920, 3), (90, 120, 130), np.uint8)
            cv.circle(img, (300, 300), 12, (200, 80, 40), -1)                     # blaues Symbol
            cv.putText(img, "Lager", (900, 200), cv.FONT_HERSHEY_SIMPLEX, 1, (250, 250, 250), 2)
            ahead, side = (np.array(v) for v in ((np.sin(np.radians(turn)), -np.cos(np.radians(turn))), (np.cos(np.radians(turn)), np.sin(np.radians(turn)))))
            for r, tip, c in ((12, 21, (245, 245, 245)), (8, 13, tone)) if rim else ((11, 21, tone),):       # Tropfen mit Spitze nach turn
                cv.circle(img, at, r, c, -1)
                cv.fillPoly(img, [np.array([at + r / 2 * ahead - (r - 1) * side, at + r / 2 * ahead + (r - 1) * side, at + tip * ahead]).round().astype(int)], c)
            return img
        for tone, rim in (((40, 40, 220), False), ((15, 15, 15), True)):
            found = m.teach(cv, np, view((800, 600), 30, tone, rim), (806, 594))
            rule, (x, y, r) = found[0]
            self.assertEqual("rim" in rule, rim)
            self.assertLess(math.dist((x, y), (800, 600)), 9)
            m.validate_rules({"default": {"key": "M", "player": json.loads(json.dumps(rule))}})
            (x, y), turn = m.find_mark(cv, np, view((1300, 420), 200, tone, rim), rule)
            self.assertLess(math.dist((x, y), (1300, 420)), 6)
            self.assertAlmostEqual(turn, 200, delta=12)
        img = view((800, 600), 30, (40, 40, 220))
        for at in ((1500, 900), (0, 0), (1920, 1080)):
            self.assertEqual(m.teach(cv, np, img, at), [])

    def test_mark_pinned_to_the_edge(self):
        """Steht die Figur außerhalb des Ausschnitts, heftet das Spiel ihr Zeichen in einer Plakette an den Rand: Das ist nicht ihre Position."""
        cv, np = LIBS
        rule, seen = {"hue": [172, 8], "sat": 150, "val": 70, "area": [0.2, 2.0]}, []
        for badge in (None, (60, 45, 45), (245, 245, 245)):
            img = np.full((1440, 2000, 3), 140, np.uint8)
            cv.rectangle(img, (0, 0), (905, 1440), (110, 115, 120), -1)            # Grenze zweier Flächen genau unter dem Zeichen
            if badge:
                cv.circle(img, (902, 700), 48, badge, -1)
                cv.circle(img, (902, 700), 48, (90, 190, 220), 4)
            cv.fillPoly(img, [np.array([(880, 680), (880, 720), (928, 700)])], (30, 30, 210))
            seen.append(bool(m.find_mark(cv, np, img, rule)))
        self.assertEqual(seen, [True, False, False])
        img = np.full((1440, 2000, 3), 60, np.uint8)       # helle und dunkle Flecken ringsum sind Landschaft, keine Plakette
        cv.circle(img, (902, 700), 48, (200, 200, 200), -1)
        for turn in range(0, 360, 45):
            cv.ellipse(img, (902, 700), (48, 48), 0, turn, turn + 15, (90, 90, 90), -1)
        cv.fillPoly(img, [np.array([(880, 680), (880, 720), (928, 700)])], (30, 30, 210))
        self.assertTrue(m.find_mark(cv, np, img, rule))

    def test_bad_shots(self):
        good = self.shot(0, 0)
        for change in ({"img": "%%%"}, {"img": base64.b64encode(b"GIF89a").decode()}, {"img": None}, {"x1": -5},
                       {"x0": float("nan")}, {"y0": True}, {"img": "A" * (m.MAX_IMG + 1)},
                       {"img": base64.b64encode(b"\xff\xd8kaputt").decode()}):
            with self.assertRaises(ValueError, msg=str(change)[:60]):
                m.shot_features(self.cv, self.np, {**good, **change})


if __name__ == "__main__":
    unittest.main()
