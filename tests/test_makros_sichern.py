"""Makros (bridge/macros.py) und Kopien der Spielstände (bridge/saves.py) der Seite /merken/."""
import asyncio
import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import keep as k
from bridge import saves as s
from bridge.macros import MAX_MACROS, Macros, rev

try:
    import bridge.__main__ as hub
except (ImportError, AttributeError):       # nicht Windows
    hub = None

ROOT = Path(__file__).resolve().parent.parent


def macro(mid="m1", game="spiel", label="Heilen", steps=None):
    return {"id": mid, "game": game, "label": label, "macro": steps or [{"key": "f5"}, {"wait": 10}]}


class FakeWs:
    def __init__(self):
        self.sent = []

    async def send(self, data):
        self.sent.append(json.loads(data))


class Temp(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)


class Store(Temp):
    def test_save_and_buttons_without_steps(self):
        m = Macros(self.dir / "makros.json")
        self.assertEqual(m.load(), [])
        m.save([macro(), macro("m2", "", "Stumm", [{"media": "mute"}]), macro("m3", "anderes")])
        self.assertEqual(m.buttons("spiel"), {"game": [{"id": "m1", "label": "Heilen"}], "all": [{"id": "m2", "label": "Stumm"}]})
        self.assertEqual((m.find("m1", "spiel")["label"], m.find("m3", "spiel"), m.find("m2", "spiel")["id"]), ("Heilen", None, "m2"))
        self.assertEqual(list(self.dir.glob("*.tmp")), [])

    def test_invalid_input_keeps_the_old_file(self):
        m = Macros(self.dir / "makros.json")
        m.save([macro()])
        for bad in (None, {}, [1], [macro(mid="../x")], [macro(), macro()], [macro(game="A B")], [macro(label="  ")],
                    [macro(label="x" * 31)], [macro(steps=[{"key": "gibtsnicht"}])], [macro(steps=[{"open": "cmd"}])],
                    [macro(str(i)) for i in range(MAX_MACROS + 1)]):
            with self.assertRaises(ValueError, msg=bad):
                m.save(bad)
        self.assertEqual([x["id"] for x in m.load()], ["m1"])

    def test_broken_file_is_put_aside(self):
        (self.dir / "makros.json").write_text('{"macros": [{"id": 1}]}', encoding="utf-8")
        with self.assertLogs("merken", "ERROR"):
            self.assertEqual(Macros(self.dir / "makros.json").load(), [])
        self.assertEqual(len(list(self.dir.glob("makros-kaputt-*.json"))), 1)


class Saving(Temp):
    def setUp(self):
        super().setUp()
        self.game = self.dir / "spielstand"
        (self.game / "Saved").mkdir(parents=True)
        (self.game / "Logs").mkdir()
        (self.game / "Saved" / "slot1.sav").write_bytes(b"eins")
        (self.game / "Logs" / "log.txt").write_bytes(b"log")
        env = mock.patch.dict(os.environ, {"TD_TEST_DIR": str(self.dir)})
        env.start()
        self.addCleanup(env.stop)
        self.var = "%TD_TEST_DIR%" if os.name == "nt" else "$TD_TEST_DIR"
        (self.dir / "orte.json").write_text(json.dumps({
            "spiel": {"pfad": self.var + os.sep + "spielstand", "ohne": ["Logs"]},
            "fehlt": {"pfad": self.var + os.sep + "nirgends"},
            "unbekannt": {"pfad": "%TD_GIBT_ES_NICHT%/x"}}), encoding="utf-8")
        self.saves = s.Saves(self.dir / "orte.json", self.dir / "sicherungen", 0)

    def made(self):
        return sorted((self.dir / "sicherungen" / "spiel").iterdir())

    def test_only_known_places(self):
        self.assertIsNotNone(self.saves.source("spiel"))
        for gid in ("fehlt", "unbekannt", "anderes", "allgemein"):
            self.assertIsNone(self.saves.source(gid), gid)
        (self.dir / "orte.json").write_text("{", encoding="utf-8")
        with self.assertLogs("merken", "WARNING"):
            self.assertIsNone(self.saves.source("spiel"))

    def test_copy(self):
        self.assertIsNone(self.saves.last("spiel"))
        name = self.saves.backup("spiel")
        copy = self.dir / "sicherungen" / "spiel" / name
        self.assertEqual((copy / "Saved" / "slot1.sav").read_bytes(), b"eins")
        self.assertFalse((copy / "Logs").exists())
        self.assertEqual((self.game / "Saved" / "slot1.sav").read_bytes(), b"eins")
        self.assertLess(self.saves.last("spiel"), 60)

    def test_only_own_old_copies_are_removed(self):
        folder = self.dir / "sicherungen" / "spiel"
        for i in range(s.KEEP + 3):
            (folder / f"20200101-0000{i:02d}-000").mkdir(parents=True)
        (folder / "mein-stand").mkdir()
        (folder / "20200101-000000-000 behalten").mkdir()
        self.saves.backup("spiel")
        self.assertEqual(len(self.saves.copies("spiel")), s.KEEP)
        self.assertEqual(self.saves.copies("spiel")[0].name, "20200101-000004-000")
        self.assertTrue((folder / "mein-stand").exists() and (folder / "20200101-000000-000 behalten").exists())

    def test_new_copy_survives_a_clock_set_back(self):
        for i in range(s.KEEP):
            (self.dir / "sicherungen" / "spiel" / f"29990101-0000{i:02d}-000").mkdir(parents=True)
        name = self.saves.backup("spiel")
        self.assertIn(name, [c.name for c in self.saves.copies("spiel")])
        self.assertEqual(len(self.saves.copies("spiel")), s.KEEP)

    def fails(self, why):
        with self.assertRaises(s.Failed) as e:
            self.saves.backup("spiel")
        self.assertEqual(e.exception.args[0], why)
        folder = self.dir / "sicherungen" / "spiel"
        self.assertEqual(list(folder.iterdir()) if folder.exists() else [], [])   # nichts Halbes bleibt liegen

    def test_too_big(self):
        with mock.patch.object(s, "MAX_BYTES", 3):
            self.fails("big")

    def test_empty_never_replaces_good_copies(self):
        (self.game / "Saved" / "slot1.sav").unlink()
        self.fails("empty")

    def test_disk_error(self):
        with mock.patch.object(s.shutil, "copyfile", side_effect=OSError(28, "voll")), self.assertLogs("merken", "ERROR"):
            self.fails("error")

    def test_file_being_written(self):
        real = shutil.copyfile
        writes = [99]

        def busy(a, b):
            real(a, b)
            if writes[0]:
                writes[0] -= 1
                with open(a, "ab") as f:
                    f.write(b"+")
        with mock.patch.object(s.shutil, "copyfile", busy):
            self.fails("changing")
            writes[0] = 1                               # einmal mittendrin geschrieben: zweiter Versuch passt
            name = self.saves.backup("spiel")
        self.assertEqual((self.dir / "sicherungen" / "spiel" / name / "Saved" / "slot1.sav").read_bytes(),
                         (self.game / "Saved" / "slot1.sav").read_bytes())

    def test_locked_file(self):
        with mock.patch.object(s.shutil, "copyfile", side_effect=PermissionError):
            self.fails("changing")

    def test_shipped_places_use_variables(self):
        for gid, e in json.loads((ROOT / "spielstaende.json").read_text(encoding="utf-8")).items():
            self.assertRegex(e["pfad"], r"^%[A-Z]+%\\", gid)
            self.assertNotRegex(e["pfad"], r"\d{6}", gid)        # keine Konto-Nummern


class Page(Temp):
    def setUp(self):
        super().setUp()
        self.started, self.stopped, self.edited = [], [], []
        self.bridge = SimpleNamespace(
            cfg={}, game="spiel", ctl_device={}, device_of=lambda ws: "tab", ctl_keep=mock.AsyncMock(), mapfollow=SimpleNamespace(last=None, installed=lambda: True, teachable=lambda gid: False, again=lambda gid: False, here=lambda gid: False),
            profiles=SimpleNamespace(game=lambda g: {"id": g, "maps": []}, summary=lambda g: {"name": g, "panels": []}),
            macro_store=Macros(self.dir / "makros.json"), saves=s.Saves(self.dir / "orte.json", self.dir / "sicherungen", 0),
            start_macro=lambda *a: self.started.append(a), cancel_macros=lambda owner: self.stopped.append(owner),
            open_editor=lambda tab, gid: self.edited.append((tab, gid)) or True)
        self.keep, self.ws = k.Keep(self.bridge, self.dir / "gemerkt"), FakeWs()
        self.keep.subs.add(self.ws)

    async def send(self, t, **more):
        await self.keep.on_message(self.ws, {"t": t, **more})

    async def test_tablet_sends_only_the_id(self):
        self.bridge.macro_store.save([macro(), macro("m2", "anderes")])
        await self.send("keep_macro", id="m1", macro=[{"text": "eingeschleust"}])
        self.assertEqual(self.started, [("makro/m1", [{"key": "f5"}, {"wait": 10}], self.ws, "m1")])
        for bad in ("m2", "m9", None, 1, ["m1"]):
            await self.send("keep_macro", id=bad)
        self.assertEqual(len(self.started), 1)
        await self.send("keep_macro_stop")
        await self.send("keep_macro_edit")
        self.assertEqual((self.stopped, self.edited, self.ws.sent[-1]["why"]), ([self.ws], [("macros", "spiel")], "edit"))
        self.assertNotIn("macro\"", json.dumps(self.keep.msg()["macros"]))

    async def test_backup_button_only_with_known_place(self):
        self.assertIsNone(self.keep.msg()["save"])
        await self.send("keep_backup")
        self.assertIsNone(self.keep.saving)
        (self.dir / "stand").mkdir()
        (self.dir / "stand" / "a.sav").write_bytes(b"a")
        (self.dir / "orte.json").write_text(json.dumps({"spiel": {"pfad": str(self.dir / "stand")}}), encoding="utf-8")
        self.assertEqual(self.keep.msg()["save"], {"last": None})
        await self.send("keep_backup")
        await self.keep.saving
        self.assertEqual([m.get("why") for m in self.ws.sent], ["save_run", None, "saved"])
        self.assertIsNotNone(self.ws.sent[1]["save"]["last"])
        (self.dir / "stand" / "a.sav").unlink()
        await self.send("keep_backup")
        await self.keep.saving
        self.assertEqual(self.ws.sent[-1]["why"], "save_empty")


@unittest.skipUnless(hub, "nur Windows")
class Hub(Temp):
    async def test_macro_and_backup_messages_only_with_the_game_view(self):
        for host, on, calls in (("192.0.2.7", False, 0), ("192.0.2.7", None, 3), ("127.0.0.1", False, 3)):
            me = mock.MagicMock(clients={}, client_panel={}, volume_state=None, mixer_state=None, cfg={"wlan_games": on}, require_secret=True)
            me.report.missed.return_value = None
            me.wlan_games = lambda me=me: hub.Bridge.wlan_games(me)
            me.game_view = lambda ws, me=me: hub.Bridge.game_view(me, ws)
            me.hello_msg.return_value = {}
            me.keep.on_message = mock.AsyncMock()
            me.keep.gone = mock.AsyncMock()

            class Ws(FakeWs):
                remote_address = (host, 1)
                request = SimpleNamespace(path="/ws")

                async def __aiter__(self):
                    for t in ("keep_macro", "keep_backup", "keep_macro_edit"):
                        yield json.dumps({"t": t, "id": "m1"})
            await hub.Bridge.handler(me, Ws())
            self.assertEqual(me.keep.on_message.await_count, calls, host)
            me.cancel_macros.assert_called_once()           # Verbindung weg: laufende Makros abbrechen

    async def test_disconnect_cancels_a_running_macro(self):
        me = SimpleNamespace(macros={}, pc=SimpleNamespace(run_macro=lambda steps: asyncio.sleep(30)))
        me._macro_done = lambda i, t: hub.Bridge._macro_done(me, i, t)
        owner = object()
        hub.Bridge.start_macro(me, "makro/m1", [], owner, "m1")
        task = me.macros["makro/m1"][0]
        hub.Bridge.start_macro(me, "makro/m1", [], owner, "m1")       # nie doppelt parallel
        self.assertIs(me.macros["makro/m1"][0], task)
        hub.Bridge.cancel_macros(me, owner=owner)
        with self.assertRaises(asyncio.CancelledError):
            await task
        await asyncio.sleep(0)
        self.assertEqual(me.macros, {})

    async def test_two_editors_never_overwrite_each_other(self):
        a, b = FakeWs(), FakeWs()
        me = mock.MagicMock(macro_store=Macros(self.dir / "makros.json"), editors={a, b}, game=None)
        me.keep.refresh = mock.AsyncMock()
        me.macros_msg = lambda: {"t": "macros", "rev": rev(me.macro_store.load())}
        old = me.macros_msg()["rev"]
        await hub.Bridge.save_macros(me, a, {"macros": [macro("m1")], "rev": old})
        self.assertEqual(([x["t"] for x in a.sent], [x["t"] for x in b.sent]), (["macros_saved"], ["macros"]))
        self.assertEqual(a.sent[0]["rev"], b.sent[0]["rev"])
        for stale in (old, None):
            with self.assertRaises(ValueError):
                await hub.Bridge.save_macros(me, b, {"macros": [macro("m2")], "rev": stale})
        await hub.Bridge.save_macros(me, b, {"macros": [macro("m1"), macro("m2")], "rev": b.sent[0]["rev"]})
        self.assertEqual([x["id"] for x in me.macro_store.load()], ["m1", "m2"])

    async def test_editor_opens_on_the_pc_once(self):
        me = SimpleNamespace(editor_url=None, editor_opened=-1e9)
        self.assertFalse(hub.Bridge.open_editor(me, "macros", "spiel"))
        me.editor_url = "http://localhost:1/editor/#k=x"
        with mock.patch.object(hub, "open_on_pc") as opened:
            self.assertTrue(hub.Bridge.open_editor(me, "macros", "spiel"))
            self.assertTrue(hub.Bridge.open_editor(me, "macros", "spiel"))
            await asyncio.sleep(.2)
        opened.assert_called_once_with("http://localhost:1/editor/#k=x&tab=macros&game=spiel")


if __name__ == "__main__":
    unittest.main()
