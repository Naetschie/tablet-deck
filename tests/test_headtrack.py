"""Headtracking (bridge/headtrack): Rechnung, Einrichtung, Steuerung. Ohne Kamera, MediaPipe und opentrack.

Aufruf: python -m unittest tests.test_headtrack
"""
import asyncio
import json
import logging
import math
import random
import socket
import struct
import tempfile
import threading
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import headtrack
from bridge.headtrack import pose, setup, worker

ROOT = Path(__file__).resolve().parents[1]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def ry(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return [[c, 0, s], [0, 1, 0], [-s, 0, c]]


def rx(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return [[1, 0, 0], [0, c, -s], [0, s, c]]


def rz(d):
    c, s = math.cos(math.radians(d)), math.sin(math.radians(d))
    return [[c, -s, 0], [s, c, 0], [0, 0, 1]]


class PoseTest(unittest.TestCase):
    CAM = mul(ry(-15), rx(-8))      # Kamera schräg unter dem Bildschirm

    def tracker(self, **cfg):
        t = pose.Tracker(cfg)
        self.now = 0.0
        for _ in range(pose.ZERO_FRAMES):
            out = self.feed(t, 0, 0)
        self.assertIsNotNone(out)
        return t

    def feed(self, t, yaw, pitch, n=1):
        for _ in range(n):
            self.now += 1 / 30
            out = t.feed(mul(self.CAM, mul(ry(yaw), rx(pitch))), self.now)
        return out

    def test_curve_one_to_one_then_steeper_without_jump(self):
        for v in (-5, -1, 0, 3, 5):
            self.assertAlmostEqual(pose.curve(v, 4.2, 5, 150, 5), v)
        last = 0
        for i in range(1, 400):
            v = pose.curve(i / 10, 4.2, 5, 150, 5)
            self.assertTrue(0 < v - last < 0.45, i)     # monoton, höchstens Steigung 4,2
            last = v
        self.assertEqual(pose.curve(80, 6, 5, 80, 3), 80)
        self.assertEqual(pose.curve(-80, 6, 5, 80, 3), -80)

    def test_zero_needs_a_calm_head(self):
        t = pose.Tracker()
        random.seed(1)
        for i in range(100):
            self.assertIsNone(t.feed(mul(self.CAM, ry(random.choice((-4, 4)))), i / 30))
        self.now = 10
        self.assertIsNotNone(self.feed(t, 0, 0, pose.ZERO_FRAMES))

    def test_axes_stay_apart_and_down_is_stronger(self):
        side = self.feed(self.tracker(), 20, 0, 60)
        self.assertGreater(abs(side[0]), 45)
        self.assertLess(abs(side[1]), 0.5)
        down, up = self.feed(self.tracker(), 0, 12, 60), self.feed(self.tracker(), 0, -12, 60)
        self.assertLess(down[1], 0)
        self.assertGreater(up[1], 0)
        self.assertGreater(-down[1], up[1] * 1.3)

    def test_center_follows_posture_but_not_a_side_look(self):
        t = self.tracker()
        self.assertLess(abs(self.feed(t, 4, 0, 30 * 30)[0]), 0.3)      # anders hingesetzt: Mitte zieht nach
        t = self.tracker()
        self.assertGreater(abs(self.feed(t, 20, 0, 30 * 30)[0]), 45)   # Blick zur Seite bleibt stehen
        t = self.tracker()
        self.assertGreater(abs(self.feed(t, 0, 8, 30 * 30)[1]), 15)    # Blick auf die unteren Panels auch

    def test_upright(self):
        for d in (0, 90, 180, 270):
            self.assertEqual(pose.upright(mul(rz(d), rx(-10))), d)

    def test_settings_ignore_nonsense(self):
        s = pose.settings({"yaw": 3, "pitch": "x", "tau": float("nan"), "raw": -1, "soft": 0, "beta": True, "neu": 1})
        self.assertEqual((s["yaw"], s["pitch"], s["tau"], s["raw"], s["beta"]), (3, 3.5, 6, 5, .06))
        self.assertGreater(s["soft"], 0)
        self.assertNotIn("neu", s)
        self.assertEqual(pose.settings(None), pose.DEFAULTS)

    def test_blend_is_smooth_and_returns_to_center(self):
        b = pose.Blend()
        self.assertIsNone(b.at(0))
        b.put((0, 0), 0)
        b.put((10, 0), .033)
        self.assertLess(b.at(.034)[0], 2)
        self.assertAlmostEqual(b.at(.2)[0], 10)
        self.assertAlmostEqual(b.at(1.4)[0], 10)        # kurz verdeckt: Blick bleibt
        self.assertEqual(b.at(3), (0, 0))               # länger weg: zur Mitte
        b.put((10, 0), 3)
        b.release(3.5)
        self.assertEqual(b.at(3.5 + b.HOME_S + .01), (0, 0))


    def test_pause_on_foot(self):
        b = pose.Blend()
        b.put((10, 0), 0)
        self.assertEqual(b.at(.1), (10, 0))
        b.pause(True, 1)
        self.assertAlmostEqual(b.at(1 + b.HOME_S / 2)[0], 5)
        b.put((10, 0), 1.9)
        self.assertEqual(b.at(2), (0, 0))               # neue Bilder ändern nichts
        b.pause(False, 2)
        b.put((10, 0), 2.6)
        self.assertAlmostEqual(b.at(2 + b.HOME_S / 2)[0], 5)
        b.pause(True, 2 + b.HOME_S / 2)                 # mitten im Übergang umdrehen: kein Sprung
        self.assertAlmostEqual(b.at(2 + b.HOME_S / 2)[0], 5)


class WorkerTest(unittest.TestCase):
    def run_session(self, mats):
        """Bilder durch worker.session schicken; mats: Drehmatrix je Bild (None = kein Gesicht)."""
        a, b = socket.socketpair()
        rots, looks, events = [], [], []
        it = iter(mats)
        face = SimpleNamespace(find=lambda jpeg, rot: (rots.append(rot), next(it))[1])
        tr = pose.Tracker()

        def client():
            for i in range(len(mats)):
                a.sendall(worker.HEAD.pack(3, 270, int(i / 30 * 1e9), 20.0) + b"jpg")
                self.assertEqual(struct.unpack(">q", worker.read(a, 8))[0], int(i / 30 * 1e9))
            a.close()
        th = threading.Thread(target=client)
        th.start()
        with mock.patch.object(worker, "say", lambda ev, **kw: events.append((ev, kw))):
            with self.assertRaises(OSError):
                worker.session(b, face, tr, SimpleNamespace(put=looks.append))
        th.join()
        b.close()
        return rots, looks, events

    def test_turned_image_never_moves_the_view(self):
        rots, looks, _ = self.run_session([rz(90)] * 8 + [rz(0)] * 40)
        self.assertEqual((rots[0], rots[7], rots[8]), (270, 270, 0))
        self.assertEqual(len(looks), 11)                # erst nach 30 ruhigen, aufrechten Bildern
        self.assertTrue(all(abs(v) < .01 for look in looks for v in look))

    def test_reports_lost_face(self):
        _, _, ev = self.run_session([rz(0)] * 31 + [None] * 20 + [rz(0)])
        self.assertEqual([k["ok"] for e, k in ev if e == "face"], [True, False, True])
        self.assertIn(("center", {}), ev)

    def test_rejects_bad_size_and_token(self):
        for size in (0, -1, worker.MAX_JPEG + 1):
            a, b = socket.socketpair()
            a.sendall(worker.HEAD.pack(size, 0, 0, 0))
            with self.assertRaises(ConnectionError):
                worker.session(b, None, pose.Tracker(), None)
            a.close(), b.close()
        for sent, ok in ((b"geheim-1\n", True), (b"geheim-2\n", False)):
            a, b = socket.socketpair()
            a.sendall(sent)
            self.assertIs(worker.check_token(b, "geheim-1"), ok)
            a.close(), b.close()


class SetupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.reg = {}
        for p in (mock.patch.object(setup, "_values", lambda: dict(self.reg)),
                  mock.patch.object(setup, "_set", lambda k, v: self.reg.pop(k, None) if v is None else self.reg.update({k: v}))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(self.tmp.cleanup)

    def test_opentrack_entry_keeps_other_games(self):
        other = setup.format_list({"DCS.exe": "dcs.ini"})
        self.reg["executable-list"] = other
        self.assertTrue(setup.configure_opentrack(self.dir))
        self.assertTrue(setup.configure_opentrack(self.dir))      # zweimal = einmal
        self.assertEqual(setup.parse_list(self.reg["executable-list"]),
                         {"DCS.exe": "dcs.ini", "StarCitizen.exe": "tablet-deck.ini"})
        self.assertTrue((self.dir / setup.PROFILE).is_file())
        setup.unconfigure_opentrack(self.dir)
        self.assertEqual(self.reg, {"executable-list": other, "executable-detector-enabled": "true"})
        self.assertFalse((self.dir / setup.PROFILE).exists())

    def test_remove_restores_detector(self):
        for before in ("false", "true", None):
            self.reg.clear()
            if before:
                self.reg["executable-detector-enabled"] = before
            old, state = dict(self.reg), self.dir / "opentrack.json"
            setup.configure_opentrack(self.dir, state)
            setup.configure_opentrack(self.dir, state)            # zweiter Lauf überschreibt das Gemerkte nicht
            self.assertEqual(self.reg["executable-detector-enabled"], "true")
            setup.unconfigure_opentrack(self.dir, state)
            self.assertEqual(self.reg, old)

    def test_own_star_citizen_profile_stays(self):
        self.reg["executable-list"] = setup.format_list({"StarCitizen.exe": "meins.ini"})
        before = dict(self.reg)
        self.assertFalse(setup.configure_opentrack(self.dir))
        setup.unconfigure_opentrack(self.dir)
        self.assertEqual(self.reg, before)

    def test_changed_profile_is_kept(self):
        (self.dir / setup.PROFILE).write_text("eigenes")
        setup.configure_opentrack(self.dir)
        self.assertEqual((self.dir / setup.PROFILE).read_text(), "eigenes")

    def test_model_hash(self):
        with self.assertRaises(ValueError):
            setup.install_model(self.dir, get=lambda url, limit: b"falsch")
        self.assertEqual(list(self.dir.iterdir()), [])


class HubTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        logging.disable(logging.CRITICAL)
        self.addCleanup(logging.disable, logging.NOTSET)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.sent = []

    def head(self, ready=True, cfg=None):
        if ready:
            headtrack.folder(self.root).mkdir(parents=True)
            (headtrack.folder(self.root) / "version.json").write_text("{}")

        async def send(ws, m):
            self.sent.append((ws, m))
        h = headtrack.Headtrack(self.root, cfg or {}, send)
        h.ensure_opentrack = mock.AsyncMock()
        return h

    async def test_off_unless_installed(self):
        h = self.head(ready=False)
        self.assertFalse(h.available)
        self.assertEqual(h.ports(), [])
        await h.message("ws", {"t": "camera", "on": True}, True)
        self.assertFalse(h.active)
        await h.set_game("star-citizen")
        h.ensure_opentrack.assert_not_awaited()

    async def test_only_main_device_by_usb(self):
        h = self.head()
        self.assertEqual(h.ports(), [headtrack.PORT])
        await h.message("ws", {"t": "camera", "on": True}, False)
        self.assertFalse(h.active)
        self.assertEqual(self.sent[0][1]["state"], "off")
        await h.message("ws", {"t": "camera", "on": "ja"}, True)
        self.assertFalse(h.active)

    async def start(self, h):
        reader = asyncio.StreamReader()
        done = asyncio.Event()

        async def wait():
            await done.wait()
        proc = SimpleNamespace(stdout=reader, wait=wait, kill=done.set, lines=[], stdin=SimpleNamespace(
            write=lambda b: proc.lines.append(json.loads(b)), close=done.set))
        with mock.patch.object(asyncio, "create_subprocess_exec", mock.AsyncMock(return_value=proc)) as ex:
            await h.message("tablet", {"t": "camera", "on": True}, True)
        self.assertNotIn(proc.lines[0]["token"], " ".join(map(str, ex.call_args.args)))   # nie in der Prozessliste
        return proc

    async def test_flow(self):
        h = self.head()
        proc = await self.start(h)
        self.assertEqual(self.sent, [])
        proc.stdout.feed_data(b'{"ev":"ready"}\nMuell\n{"ev":"camera"}\n{"ev":"face","ok":false}\n')
        await asyncio.sleep(.01)
        self.assertEqual([m["state"] for _, m in self.sent], ["go", "noface"])
        self.assertEqual(self.sent[0][1]["token"], proc.lines[0]["token"])
        self.assertTrue(h.center())
        self.assertEqual(proc.lines[-1], {"cmd": "center"})
        await h.message("anderes", {"t": "camera", "on": False}, True)   # fremdes Gerät schaltet nichts aus
        self.assertTrue(h.active)
        await h.message("tablet", {"t": "camera", "on": False}, True)
        self.assertFalse(h.active)
        self.assertFalse(h.center())
        self.assertEqual(len(self.sent), 2)              # wer selbst ausschaltet, bekommt kein verspätetes "off"

    async def test_only_seated(self):
        need = []
        h = self.head()
        h.need = need.append
        h.on_move("on_foot")                            # Kamera aus: nichts tun
        proc = await self.start(h)
        for m in ("seated", "on_foot", "on_foot", None, "eva", "seated"):
            h.on_move(m)
        self.assertEqual(proc.lines[1:], [{"cmd": "pause", "on": True}, {"cmd": "pause", "on": False}])
        await h.stop("Test")
        self.assertEqual(need, [True, False])
        h = self.head(ready=False, cfg={"headtracking": {"on_foot": True}})
        proc = await self.start(h)
        h.on_move("on_foot")
        self.assertEqual(len(proc.lines), 1)

    async def test_telemetry_without_panel(self):
        from bridge.sctelemetry.client import SCTelemetry
        sc = SCTelemetry()
        sc.set_game("star-citizen")
        self.assertFalse(sc.wanted())
        sc.hold(True)
        self.assertTrue(sc.wanted())
        sc.set_game(None)
        self.assertFalse(sc.wanted())

    async def test_game_end_and_crash_turn_it_off(self):
        h = self.head()
        await h.set_game("star-citizen")
        h.ensure_opentrack.assert_awaited_once()
        await self.start(h)
        await h.set_game(None)
        self.assertFalse(h.active)
        self.assertEqual(self.sent[-1], ("tablet", {"t": "camera", "state": "off"}))
        proc = await self.start(h)
        proc.stdout.feed_eof()
        await asyncio.sleep(.01)
        self.assertFalse(h.active)
        self.assertIn("ausgefallen", self.sent[-1][1]["msg"])

    async def test_quick_on_off_keeps_order(self):
        h = self.head()
        seen = []

        async def message(ws, msg, allowed):
            await asyncio.sleep(.02 if msg["on"] else 0)
            seen.append(msg["on"])
        h.message = message
        await asyncio.gather(*[h.submit("tablet", {"on": on}, True) for on in (True, False, True)])
        self.assertEqual(seen, [True, False, True])

    async def test_only_one_opentrack(self):
        h = self.head()
        del h.ensure_opentrack                          # die echte Funktion
        started = []
        proc = mock.Mock(poll=lambda: None)
        with mock.patch.object(headtrack, "find_opentrack", lambda cfg: Path("opentrack.exe")), \
                mock.patch.object(headtrack, "opentrack_running", lambda: bool(started)), \
                mock.patch.object(headtrack.subprocess, "Popen", lambda *a, **k: (started.append(1), proc)[1]):
            await asyncio.gather(h.ensure_opentrack(), h.ensure_opentrack())
            self.assertEqual(len(started), 1)
            await self.start(h)
            await h.stop("ohne Spiel")
        proc.terminate.assert_called_once()

    async def test_launcher_gone_while_starting(self):
        h = self.head()
        proc = SimpleNamespace(stdout=asyncio.StreamReader(), wait=mock.AsyncMock(), kill=lambda: None,
                               stdin=SimpleNamespace(write=lambda b: None, close=lambda: None))

        async def spawn(*a, **k):
            await asyncio.sleep(.02)
            return proc
        with mock.patch.object(asyncio, "create_subprocess_exec", spawn):
            job = h.submit("tablet", {"t": "camera", "on": True}, True)
            await asyncio.sleep(0)
            await h.launcher_gone("tablet")
            await job
        self.assertFalse(h.active)

    async def test_launcher_gone(self):
        h = self.head()
        await self.start(h)
        await h.launcher_gone("anderes")
        self.assertTrue(h.active)
        await h.launcher_gone("tablet")
        self.assertFalse(h.active)


class LauncherTest(unittest.TestCase):
    def test_camera_only_after_a_tap(self):
        """Der Hub darf die Kamera nicht einschalten: "go" wirkt nur im Zustand CAM_WAIT, den nur der Tipp setzt."""
        src = (ROOT / "android/src/app/tabletdeck/launcher/HomeActivity.java").read_text("utf-8")
        self.assertEqual(src.count("camState = CAM_WAIT;"), 1)
        self.assertEqual(src.count("cameraWanted();"), 2)       # Tipp und bestätigte Berechtigung
        self.assertIn("if (camState != CAM_WAIT || cam != null", src)
        self.assertEqual(src.count("toggleCamera()"), 2)        # Definition und Knopf


if __name__ == "__main__":
    unittest.main()
