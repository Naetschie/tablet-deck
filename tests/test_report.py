"""Problem melden (bridge/report.py): Bereinigen, Vorschau, Senden an den echten Koop-Server über 127.0.0.1, sonst als ZIP."""
import asyncio
import base64
import contextlib
import io
import json
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import report as R
from bridge.__main__ import Bridge
from tests import test_koop, test_koop_server as srv

k = srv.k


class Cleaning(unittest.TestCase):
    def test_personal_things_are_replaced(self):
        c = R.Clean({"Mika", "MIKAS-PC"}, {"Lenas Handy", "a1b2c3d4"})
        out = c("\n".join((
            "12:00:01.123 Client verbunden: 192.168.7.31 (2 aktiv)", "Client getrennt: 192.168.7.31", "Client verbunden: 10.1.2.3",
            "fe80::1c2d:3e4f:5a6b:7c8d%12 und 2001:db8::42", "Tablet HGAABBCC: Zustand", "Shell zu Tablet HGAABBCC beendet", "Seriell QX12AB34CD5678",
            r"File \"C:\Users\Mika\deck\x.py\"", "'c:\\\\Users\\\\Anderer Name\\\\x'", "C:/Users/Mika/y", "Rechner MIKAS-PC, Ordner mika_alt", "Launcher verbunden: 10.1.2.3 (Lenas Handy)", "Gerät a1b2c3d4 weg",
            "MAC 00:1A:2B:3c:4d:5e", "wer@firma.example.com", "https://intern.example/geheim?token=abc", "Webseite ans Tablet: www.beispiel.de",
            "Audio-Ausgabe zurück auf Mein Kopfhörer (statt Boxen)", "Ausgabegerät 'Wohnzimmer' wechseln fehlgeschlagen: x", "key=sk_" + "live_abcdefghijklmnop0123456789")))
        for bad in ("192.168", "10.1.2", "fe80", "2001:db8", "HGAABBCC", "QX12AB", "Mika", "mika", "Anderer", "MIKAS", "Lena", "a1b2c3d4", "1A:2B", "firma", "intern", "geheim",
                    "token", "beispiel", "Kopfhörer", "Boxen", "Wohnzimmer", "abcdefghijkl"):
            self.assertNotIn(bad, out)
        self.assertRegex(out, r"^12:00:01.123 Client verbunden: (<IP \d>) \(2 aktiv\)\nClient getrennt: \1\nClient verbunden: (?!\1)<IP \d>\n")       # Gleiches bleibt gleich

    def test_names_in_unusual_places(self):
        out = R.Clean({"Mika"})("\n".join((
            "Audio-Ausgabe 'Kopfhörer von Lena' nicht gefunden, bleibe bei Lautsprecher (Lenas AirPods)", r"C:\Users\O'Brien\x und 'C:\Users\Mika' weg", r"D:\OneDrive - Musterfirma\x",
            r"\\LENAS-NAS\filme\x", r"open('\\\\LENAS-NAS\\filme')", "Webseite ans Tablet: nas:8080", "lena-muster.me", r"Steam\userdata\12345678\config, 76561198000000001",
            "Peer ::ffff:192.168.77.5", "key sk-" + "ant-api03-abcDEF-ghi456", "AbCdEfGh.Ab3dEf-hIj4kLmN_oPqRsTuVwXyZ-12")))
        for bad in ("Lena", "LENA", "Brien", "Musterfirma", "nas:", "muster", "12345678", "7656119", "77.5", "ghi456", "hIj4"):
            self.assertNotIn(bad, out)
        self.assertIn("' weg", out)
        for key in ("-".join(("xoxb", "123456789012", "1234567890123", "AbCdEfGhIjKlMnOpQrStUvWx")), "aB-cdEFghIJklMNopQRstUVwxYZ-abcd", "a1b2-c3d4e5f6-A7b8C9d0E1f2-g3h4"):
            self.assertNotIn(key[-12:], R.Clean()("Zugang " + key))

    def test_code_and_program_files_stay(self):
        text = "\n".join(("Traceback (most recent call last):", '  File "P:\\deck\\bridge\\keep.py", line 12, in x', "    log.info(m.at, x[::2])", "x[::2]", "VictorGameSteam-Win64-Shipping.exe",
                          "Spiel stalker-2-heart-of-chornobyl", "Stanton-Microtech-NewBabbage-2", "Tablet-Deck-Launcher-Release-6", r"'C:\\Program Files (x86)\\Steam\\x'", r"'bridge\\keep.py'"))
        self.assertEqual(R.Clean()(text), text)
        self.assertNotIn("fritz", R.Clean()(text + "\n    peer meinhost.fritz.box"))         # nur die Zeile unter „File“ ist Quelltext

    def test_long_lines_do_not_stop_the_hub(self):
        for text in ("wort" * 50_000, "a." * 50_000, "a-" * 50_000, "a:" * 50_000, "a1B" * 60_000, "\\\\a" * 30_000, "C:\\Users\\" + "o'b" * 30_000, "Audio-Ausgabe '" * 14_000):
            at = time.process_time()
            R.Clean({"Mika"})(text)
            self.assertLess(time.process_time() - at, 2, text[:10])

    def test_useful_things_stay(self):
        text = "\n".join(("15:59:30.075 Bridge läuft: http://127.0.0.1:8765  (Modus: keyboard)", "Profil star-citizen/std--live geladen (mitgeliefert): 5 Seiten", "Spiel: S.T.A.L.K.E.R. 2",
                          "Sitzungsende: Windows wird beendet (QUERYENDSESSION)", "Tablet nicht verbunden", "PresentMon-Ziel: stalker2-win64-shipping.exe", "WebSocket /ws ohne gültige Kopplung",
                          "Startbildschirm war com.android.settings/.FallbackHome", "Windows: 10.0.26300", "File \"P:\\deck\\bridge\\keep.py\", line 12, in x", "ValueError: 1:2:3"))
        self.assertEqual(R.Clean({"Mika"}, {"Tablet", "gamingPC"})(text), text)


class Sending(test_koop.Hub):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        (self.dir / "CHANGELOG.md").write_text("# Änderungen\n\n## Nächste Version\n\n## 6.5 – heute\n", encoding="utf-8")
        (self.dir / "bridge.log").write_text("alt\n" * 60000 + "Client verbunden: 192.168.7.31\n", encoding="utf-8")
        (self.dir / "gemerkt" / "spiel").mkdir(parents=True)
        (self.dir / "gemerkt" / "spiel" / "kisten.json").write_text('{"boxes": []}', encoding="utf-8")
        (self.dir / "secrets").mkdir()
        (self.dir / "secrets" / "koop.json").write_text("NIEMALS", encoding="utf-8")
        self.shot = None
        p = mock.patch.object(R, "picture", lambda is_game: self.shot)
        p.start()
        self.addCleanup(p.stop)

    def reports(self, koop, on=True):
        cfg = {"report": on}
        return R.Reports(self.dir, cfg, lambda key, v: cfg.update({key: v}), koop)

    async def test_what_is_shown_arrives_at_the_server(self):
        r = self.reports(await self.person("Mika"))
        self.shot = b"\xff\xd8" + bytes(range(256)) * 200, "2560x1440"       # mehrere Teile
        m = await r.prepare("spiel", set(), {"Weg": "USB"}, None)
        shown = {f["name"]: f["text"] for f in m["files"]}
        self.assertEqual((sorted(shown), m["server"]), (["angaben.txt", "bridge.log", "kisten.json"], True))
        self.assertIn("Version: 6.5\n", shown["angaben.txt"])
        self.assertLess(len(shown["bridge.log"]), 200_001)
        self.assertTrue(shown["bridge.log"].endswith("Client verbunden: <IP 1>\n"))
        self.assertNotIn("NIEMALS", json.dumps(m))
        done = await r.send(m["id"], "Kisten fehlen", True)
        out = io.BytesIO()
        with mock.patch.object(sys, "stdout", SimpleNamespace(buffer=out)):
            self.assertEqual(k.command(["--db", self.path, "meldung", str(done["number"])]), 0)
        with zipfile.ZipFile(out) as z:
            got = {n: z.read(n) for n in z.namelist()}
        self.assertEqual((got.pop("nachricht.txt").decode(), got.pop("bild.jpg")), ("Kisten fehlen", self.shot[0]))
        self.assertEqual({n: b.decode() for n, b in got.items()}, shown)
        self.assertEqual(await r.send(m["id"], "", False), done)                 # nach einem Abriss noch einmal gefragt: gleiche Antwort, keine zweite Meldung
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM reports")["n"], 1)
        self.assertFalse((self.dir / "meldungen").exists())
        m = await r.prepare("spiel", set(), {}, None)                               # Bild nur, wenn angekreuzt
        n = (await r.send(m["id"], "", False))["number"]
        data = b"".join(p["data"] for p in self.store.all("SELECT data FROM report_parts WHERE report = ? ORDER BY n", n))
        self.assertNotIn("bild.jpg", zipfile.ZipFile(io.BytesIO(data)).namelist())

    async def test_without_server_it_becomes_a_file(self):
        r = self.reports(SimpleNamespace(account=None))
        m = await r.prepare("spiel", set(), {}, None)
        self.assertFalse(m["server"])
        done = await r.send(m["id"], "Hallo", False)
        with zipfile.ZipFile(self.dir / done["file"].replace("\\", "/")) as z:
            self.assertEqual(z.read("nachricht.txt"), b"Hallo")
        m = await r.prepare("spiel", set(), {}, None)
        with mock.patch.object(r, "write", side_effect=OSError), self.assertLogs("bridge", "ERROR"):
            self.assertEqual((await r.send(m["id"], "", False))["why"], "disk")
        self.assertIn("file", await r.send(m["id"], "", False))                    # Vorschau ist noch da

    async def test_refused_by_the_server_becomes_a_file(self):
        r = self.reports(await self.person("Mika"))
        with mock.patch.object(k, "MAX_A_DAY", 0), self.assertLogs("bridge", "WARNING"):
            m = await r.prepare("spiel", set(), {}, None)
            done = await r.send(m["id"], "", False)
        self.assertIn("morgen", done["msg"])
        self.assertTrue((self.dir / done["file"].replace("\\", "/")).exists())

    async def test_restart_while_sending_keeps_the_file(self):
        r = self.reports(SimpleNamespace(account={"id": 1}))
        m = await r.prepare("spiel", set(), {}, None)
        started = asyncio.Event()

        async def hang(data):
            started.set()
            await asyncio.Event().wait()
        with mock.patch.object(r, "upload", hang):
            job = asyncio.ensure_future(r.send(m["id"], "Mein Text", False))
            await started.wait()
            self.assertIsNone(await r.send(m["id"], "Mein Text", False))             # läuft schon
            job.cancel()
            await asyncio.gather(job, return_exceptions=True)
        (name,) = (self.dir / "meldungen").iterdir()
        with zipfile.ZipFile(name) as z:
            self.assertEqual(z.read("nachricht.txt"), b"Mein Text")
        after = await self.reports(SimpleNamespace(account=None)).send(m["id"], "Mein Text", False)       # der neue Hub kennt die Meldung nicht, aber die Datei
        self.assertEqual((after["file"], "unklar" in after["msg"], len(list((self.dir / "meldungen").iterdir()))), (f"meldungen\\{name.name}", True, 1))
        for bad in ("*", "..", "", None, "0" * 8):
            self.assertIsNone(r.left(bad))

    async def test_answer_finds_the_device_after_a_cut(self):
        """USB weg, WLAN da: Die alte Seite gibt es nicht mehr, die neue bekommt die Antwort."""
        r, done = self.reports(SimpleNamespace(account=None)), {"t": "report_done", "number": 7, "id": "n1"}
        got, lost = [], []

        async def send(data):
            got.append(json.loads(data))

        async def cut(data):
            raise ConnectionError

        async def swallow(data):                # halb abgerissen: kein Fehler, kommt aber nie an
            lost.append(data)
        for dead in (cut, swallow):
            old, new, keys, other = (mock.Mock(send=f, dev=d) for f, d in ((dead, "a"), (send, "a"), (send, "a"), (send, "b")))
            hub = SimpleNamespace(report=r, clients={old: {}, keys: {}, other: {}}, keep=SimpleNamespace(subs={old, other}), device_of=lambda ws: ws.dev)
            hub.report_tell = lambda ws, out, hub=hub: Bridge.report_tell(hub, ws, out)
            with mock.patch.object(r, "send", mock.AsyncMock(return_value=done)):
                await Bridge.report_problem(hub, old, {"t": "report_send", "id": "n1"})
                self.assertEqual((got, r.waiting("b"), r.waiting("a"), r.waiting("a")), ([], [], [done], [done]))      # die Tasten-Seite bekommt nichts, die Antwort wartet
                hub.keep.subs.add(new)
                await Bridge.report_problem(hub, old, {"t": "report_send", "id": "n1"})
            r.keep("a", {"id": "n2"})
            r.seen("a", "n1")                   # nur diese eine
            self.assertEqual((got, r.waiting("a")), ([done], [{"id": "n2"}]))
            r.seen("a", [])
            r.seen("a", "n2")
            got.clear()
        r.keep("a", done)
        r.clock = lambda: time.monotonic() + R.LATE_S
        self.assertEqual(r.waiting("a"), [])

    async def test_crash_is_sent_only_when_wanted(self):
        r = self.reports(await self.person("Mika"), on=False)
        old, new = "2026-12-01 10:00:00 Bridge beendet mit Code 1 - Neustart in 5 s\n", time.strftime(R.STAMP, time.localtime(time.time() + 5)) + " Bridge beendet mit Code -5 - Neustart in 5 s\n"
        f = self.dir / "supervise.log"
        f.write_text(old + new, encoding="utf-8")
        count = lambda: self.store.one("SELECT COUNT(*) n FROM reports")["n"]
        with mock.patch.object(R, "CRASH_WAIT_S", 0):
            await r.watch_crash(set)
            self.assertEqual(count(), 0)                                        # ab Werk aus
            r.switch_crash(True)
            f.write_text(old, encoding="utf-8")
            await r.watch_crash(set)
            self.assertEqual(count(), 0)                                        # von vor dem Einschalten
            f.write_text(old + new, encoding="utf-8")
            await r.watch_crash(lambda: {"Lenas Handy"})
            self.assertEqual(count(), 1)
            await r.watch_crash(set)                                            # derselbe, und nur einer am Tag
            self.assertEqual(count(), 1)
            r.switch_crash(False)
            r.switch_crash(True)
            upload = r.upload

            async def off(data, wanted):
                r.switch_crash(False)                                           # Haken weg, während gesendet wird
                return await upload(data, wanted)
            with mock.patch.object(r, "upload", off):
                await r.watch_crash(set)
            self.assertEqual((count(), r.crash), (1, None))
            r.switch_crash(True)
            f.write_text(new.replace("Code -5", "Code -75"), encoding="utf-8")   # ein anderes Programm hatte den Port
            self.assertIsNone(r.crashed())
            koop, r.koop = r.koop, SimpleNamespace(account=None)
            f.write_text(new, encoding="utf-8")
            job = asyncio.create_task(r.watch_crash(set))                       # wartet auf den Server
            await asyncio.sleep(0.2)
            r.save("report_crash", {"after": "2999-01-01 00:00:00", "sent": ""})     # aus und wieder ein
            r.koop = koop
            await asyncio.wait_for(job, 5)
            self.assertEqual(count(), 1)
        data = b"".join(p["data"] for p in self.store.all("SELECT data FROM report_parts ORDER BY n"))
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            self.assertEqual(sorted(z.namelist()), ["angaben.txt", "bridge.log", "nachricht.txt", "supervise.log"])      # keine Kisten, kein Bild
            self.assertIn("Code -5", z.read("nachricht.txt").decode())
            self.assertNotIn(b"192.168", z.read("bridge.log"))
        r.switch_crash(False)
        self.assertIsNone(r.crash)
        self.assertRaises(ValueError, r.switch_crash, "ja")

    async def test_off_and_old(self):
        r = self.reports(SimpleNamespace(account=None))
        r.clock = lambda: 0
        m = await r.prepare("spiel", set(), {}, None)
        r.clock = lambda: R.KEEP_S
        self.assertEqual((await r.send(m["id"], "", False))["why"], "old")
        m = await r.prepare("spiel", set(), {}, None)
        r.switch(False)
        self.assertEqual(((await r.send(m["id"], "", False))["why"], r.on), ("old", False))
        self.assertRaises(ValueError, r.switch, "ja")


for name in [n for n in dir(test_koop.Hub) if n.startswith("test_")]:
    setattr(Sending, name, None)                # laufen schon in test_koop


class Server(srv.Base):
    async def test_limits(self):
        a, b = await self.hub("A", enter=False), await self.hub("B", enter=False)
        part = base64.b64encode(b"x" * k.MAX_PART).decode()
        n = (await a.ask("report", n=0, data=part))["report"]
        for h, msg, why in ((b, {"n": 1, "report": n, "data": "eA=="}, "bad_report"), (a, {"n": 2, "report": n, "data": "eA=="}, "bad_part"), (a, {"n": 1, "data": "eA=="}, "bad_report"),
                            (a, {"n": k.MAX_PARTS, "report": n, "data": "eA=="}, "bad_part"), (b, {"n": 0, "data": ""}, "bad_data"), (a, {"n": 1, "report": n, "data": "?"}, "bad_data"), (a, {"n": 1, "report": n, "data": "A" * 28100}, "bad_data")):
            self.assertEqual((await h.ask("report", **msg)).get("why"), why, msg["n"])
        self.assertEqual((await a.ask("report", n=1, report=n, data="eA==", last=True))["t"], "ok")
        self.assertEqual((await a.ask("report", n=2, report=n, data="eA=="))["why"], "bad_report")      # fertig
        for _ in range(k.MAX_A_DAY - 1):
            await a.ask("report", n=0, data="eA==")
        self.assertEqual((await a.ask("report", n=0, data="eA=="))["why"], "reports")
        with mock.patch.object(k, "MAX_A_DAY", 99), mock.patch.object(k, "MAX_MINE", 5):
            self.assertEqual((await a.ask("report", n=0, data="eA=="))["why"], "reports_full")
        with mock.patch.object(k, "MAX_REPORTS", 5):
            self.assertEqual((await b.ask("report", n=0, data="eA=="))["why"], "full")

    async def test_old_and_forgotten_ones_are_deleted(self):
        a, b = await self.hub("A", enter=False), await self.hub("B", enter=False)
        for h in (a, a, a, b):
            await h.ask("report", n=0, data="eA==", last=True)
        await a.ask("report", n=0, data="eA==")                                    # abgebrochen
        day = 24 * 3600 * 1000
        self.store.db.execute("UPDATE reports SET created = created - ? WHERE id = 1", (31 * day,))
        self.store.db.execute("UPDATE reports SET created = created - ? WHERE id IN (2, 5)", (2 * day,))
        self.server.look()
        left = lambda table, col: [r[0] for r in self.store.all(f"SELECT {col} FROM {table} ORDER BY 1")]  # noqa: E731
        self.assertEqual((left("reports", "id"), left("report_parts", "report")), ([2, 3, 4], [2, 3, 4]))
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            self.assertEqual([k.command(["--db", self.path, *c]) for c in (["meldungen"], ["meldung-weg", "3"], ["meldung", "3"])], [0, 0, 1])
        self.assertRegex(out.getvalue(), r"2  .*Person \d+ A  0 KB\n")
        await a.ask("forget_me")
        self.assertEqual((left("reports", "id"), left("report_parts", "report")), ([4], [4]))
