"""Layout der Übersicht: Prüfung und Ablage (bridge/fields.py), Nachrichten vom Tablet (keep.py) und vom Editor (__main__.py)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import fields
from bridge.devices import Devices
from bridge.fields import Layouts, check
from bridge.keep import Keep
from bridge.macros import Macros
from bridge.saves import Saves

try:
    import bridge.__main__ as hub
except (ImportError, AttributeError):       # nicht Windows
    hub = None

MAP = "https://mapgenie.io/spiel/maps/a"


def lay(*f, width="s", height="auto", zoom=None):
    return {"split": "A" if len(f) == 3 else "B", "width": width, "height": height, "fields": list(f), "zoom": zoom or [100] * len(f)}


A, B, C = lay("map", "bag", "quests"), lay("map", "craft"), lay("quests", "marks", "box:12")


class Check(unittest.TestCase):
    def test_only_known_layouts(self):
        for good in (A, B, C, lay("kept", "all", "stock", width="l", height="3"), lay("bag", "quests", zoom=[60, 125]), lay("map", "bag", zoom=[100, 75])):
            self.assertEqual(check(dict(good, extra=1)), good)
        for bad in (None, [], {}, dict(A, split="C"), dict(A, split=[]), dict(A, width="xl"), dict(A, width=["s"]), dict(A, height=1), dict(A, fields="map"),
                    lay("map"), dict(A, split="B"), lay("quests", "map", "bag"), lay("map", "bag", "bag"), lay("map", "box:", "bag"),
                    lay("map", "box:1/../2", "bag"), lay("map", None, "bag"), lay("map", ["bag"], "quests"), lay("map", "bag\n", "quests"),
                    lay("map", "bag", zoom=[75, 100]), lay("map", "bag", zoom=[100]), lay("map", "bag", zoom=[100, 50]), lay("map", "bag", zoom=[100, "75"]),
                    lay("map", "bag", zoom=[100, 75.0]), lay("map", "bag", zoom="75"), dict(A, zoom=None)):
            with self.assertRaises(ValueError, msg=bad):
                check(bad)

    def test_size_may_be_missing(self):
        old = {k: v for k, v in A.items() if k != "zoom"}
        self.assertEqual(check(old), A)

    def test_same_names_as_in_the_browser(self):
        js = (Path(fields.__file__).parents[1] / "web/lib/fields.js").read_text(encoding="utf-8")
        self.assertIn(f'WIDTHS = {json.dumps(list(fields.WIDTHS))}, HEIGHTS = {json.dumps(list(fields.HEIGHTS))}, ZOOMS = {json.dumps(list(fields.ZOOMS))}', js)
        for name in ("map", "bag", "all", "stock", "craft", "quests", "marks", "kept", "macros"):
            self.assertTrue(fields.BLOCK.fullmatch(name))
            self.assertIn(f'"{name}"', js)


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.l = Layouts(self.dir)

    def shown(self, dev, gid="spiel"):
        x = self.l.of(gid, dev)
        return x["layout"], x["swapped"]

    def test_own_layout_beats_shared(self):
        self.assertEqual(self.shown("a"), (None, False))         # Vorlage
        self.l.set("spiel", None, A)
        self.l.set("spiel", "b", B)
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(A, False), (B, False), (A, False)])
        self.assertEqual(self.shown("a", "anderes"), (None, False))
        self.l.set("spiel", "b", None)
        self.assertEqual(self.shown("b"), (A, False))

    def test_swap_on_the_tablet_lasts_until_the_next_change_on_the_pc(self):
        self.l.set("spiel", "b", B)
        for dev in ("a", "b", None):
            self.l.swap("spiel", dev, C)
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(C, True)] * 3)
        self.l.set("spiel", None, A)                             # b hat ein eigenes, das ändert sich damit nicht
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(A, False), (C, True), (A, False)])
        self.l.set("spiel", "b", A)
        self.assertEqual(self.shown("b"), (A, False))
        self.l.swap("spiel", "a", C)
        self.l.swap("spiel", "a", None)
        self.assertEqual(self.shown("a"), (A, False))

    def test_bad_layout_changes_nothing(self):
        self.l.set("spiel", None, A)
        for call in (lambda: self.l.set("spiel", None, {"split": "A"}), lambda: self.l.swap("spiel", "a", [])):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(self.shown("a"), (A, False))

    def test_locked_file_loses_nothing(self):
        self.l.set("spiel", None, A)
        with mock.patch.object(Path, "read_text", side_effect=PermissionError):
            with self.assertLogs("merken", "WARNING"):
                self.assertEqual(self.shown("a"), (None, False))
            for call in (lambda: self.l.set("spiel", "b", B), lambda: self.l.swap("spiel", "a", C)):
                with self.assertRaises(OSError):
                    call()
        self.assertEqual([self.shown(d) for d in ("a", "b")], [(A, False)] * 2)

    def test_broken_file_is_kept_aside(self):
        for text in ("{", '{"all": {"split": "Z"}}', '{"devices": []}', "[]", '{"tablet": {"a": 1}}'):
            (self.dir / "spiel").mkdir(exist_ok=True)
            (self.dir / "spiel" / "layout.json").write_text(text, encoding="utf-8")
            with self.assertLogs("merken", "ERROR"):
                self.assertEqual(self.shown("a"), (None, False), text)
            bad = list((self.dir / "spiel").glob("layout-kaputt-*.json"))
            self.assertEqual([b.read_text(encoding="utf-8") for b in bad], [text])
            bad[0].unlink()


class Ws:
    def __init__(self, dev=None):
        self.dev, self.sent = dev, []

    async def send(self, raw):
        self.sent.append(json.loads(raw))

    def last(self, t):
        return next((m for m in reversed(self.sent) if m["t"] == t), None)


@unittest.skipUnless(hub, "nur Windows")
class Messages(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = self.dir = Path(tmp.name)

        async def nothing(*a):
            pass
        games = {"spiel": "Spiel", "enshrouded": "Enshrouded", "star-citizen": "Star Citizen"}
        b = self.bridge = SimpleNamespace(
            game="spiel", ctl_device={}, device_of=lambda ws: ws.dev, ctl_keep=nothing, devices=Devices(d / "devices.json"), editors=set(), editor_url="", opened=[],
            mapfollow=SimpleNamespace(last=None, installed=lambda: True, here=lambda gid: False, near=lambda at: None),
            profiles=SimpleNamespace(game=lambda g: g in games and {"id": g, "maps": [{"name": "A", "url": MAP}] if g == "spiel" else []},
                                     summary=lambda g: {"name": games.get(g, g), "panels": []}, game_ids=lambda: list(games)),
            macro_store=Macros(d / "makros.json"), saves=Saves(d / "orte.json", d / "sicherungen", 0))
        b.open_editor = lambda tab, gid: b.opened.append((tab, gid)) or True
        for name in ("fields_msg", "save_fields", "fields_changed"):
            setattr(b, name, getattr(hub.Bridge, name).__get__(b))
        b.keep = self.keep = Keep(b, d / "gemerkt")
        self.keep.start = nothing
        for dev in ("a", "b"):
            b.devices.see(dev, "Tablet " + dev.upper())

    async def page(self, dev, **more):
        ws = Ws(dev)
        await self.keep.on_message(ws, {"t": "keep_sub", **more})
        return ws

    async def test_each_tablet_gets_its_layout(self):
        a, b, editor = await self.page("a"), await self.page("b"), Ws()
        self.assertEqual((a.last("keep")["layout"], a.last("keep")["swapped"]), (None, False))
        await self.bridge.save_fields(editor, {"game": "spiel", "dev": None, "layout": A})
        await self.bridge.save_fields(editor, {"game": "spiel", "dev": "b", "layout": B})
        self.assertEqual([w.last("keep")["layout"] for w in (a, b)], [A, B])
        self.assertTrue(editor.last("fields")["mine"])
        await self.keep.on_message(a, {"t": "keep_layout", "layout": C})
        self.assertEqual([(w.last("keep")["layout"], w.last("keep")["swapped"]) for w in (a, b)], [(C, True), (B, False)])
        await self.keep.on_message(a, {"t": "keep_layout", "layout": None})
        self.assertEqual(a.last("keep")["layout"], A)

    async def test_bad_layout_from_the_tablet(self):
        a = await self.page("a")
        for bad in ({"split": "A"}, "x", lay("quests", "map", "bag")):
            with self.assertLogs("merken", "WARNING"):
                await self.keep.on_message(a, {"t": "keep_layout", "layout": bad})
            self.assertEqual(a.last("keep_info")["why"], "error")
        self.assertIsNone(a.last("keep")["layout"])
        with mock.patch.object(self.keep.layouts, "save", side_effect=PermissionError), self.assertLogs("merken", "WARNING"):
            await self.keep.on_message(a, {"t": "keep_layout", "layout": A})      # Verbindung bleibt
        self.assertIsNone(a.last("keep")["layout"])

    async def test_size_is_remembered_per_device(self):
        a = await self.page("a", size=[866, 602])
        self.assertEqual(self.bridge.devices.size("a"), [866, 602])
        for bad in (None, [866], [866, "602"], [0, 0], [True, 602], [866.5, 602], {"w": 1}, [99999, 602]):
            await self.keep.on_message(a, {"t": "keep_size", "size": bad})
        self.assertEqual(self.bridge.devices.size("a"), [866, 602])
        await self.keep.on_message(a, {"t": "keep_size", "size": [602, 866]})
        self.assertEqual(Devices(self.dir / "devices.json").size("a"), [602, 866])
        await self.page(None, size=[866, 602])                   # Browser am PC, kein Gerät
        await self.page("fremd", size=[866, 602])
        self.assertEqual(set(self.bridge.devices.data), {"a", "b"})

    async def test_editor_sees_games_tablets_and_blocks(self):
        await self.page("a", size=[866, 602])
        m = self.bridge.fields_msg()
        self.assertEqual((m["game"], [g["id"] for g in m["games"]]), ("spiel", ["spiel", "enshrouded"]))      # Star Citizen hat sein eigenes Cockpit
        self.assertEqual(m["facts"], {"kind": "rpg", "map": True, "chests": False, "crafts": False, "boxes": []})
        self.assertEqual([(d["id"], d["size"], d["connected"], d["main"]) for d in m["devices"]], [("a", [866, 602], True, True), ("b", None, False, False)])
        self.assertEqual(self.bridge.fields_msg("enshrouded")["facts"], {"kind": "survival", "map": False, "chests": True, "crafts": True, "boxes": []})
        self.assertEqual(self.bridge.fields_msg("../x")["game"], "spiel")

    async def test_other_editors_follow(self):
        one, two = Ws(), Ws()
        self.bridge.editors = {one, two}
        await self.bridge.save_fields(one, {"game": "spiel", "dev": None, "layout": A})
        self.assertEqual((two.last("fields")["all"], two.last("fields")["saved"], len(one.sent)), (A, True, 1))
        a = await self.page("a")
        await self.keep.on_message(a, {"t": "keep_layout", "layout": C})
        self.assertTrue(two.last("fields")["devices"][0]["swapped"])

    async def test_editor_cannot_save_elsewhere(self):
        for bad in ({"game": "../x", "layout": A}, {"game": None, "layout": A}, {"game": "star-citizen", "layout": A}, {"game": "spiel", "dev": "fremd", "layout": A},
                    {"game": "spiel", "dev": "", "layout": A}, {"game": "spiel", "dev": ["a"], "layout": A}, {"game": "spiel", "layout": {"split": "A"}}):
            with self.assertRaises(ValueError, msg=bad):
                await self.bridge.save_fields(Ws(), bad)
        self.assertFalse(list(self.dir.glob("**/layout.json")))

    async def test_open_the_editor_from_the_tablet(self):
        a = await self.page("a")
        await self.keep.on_message(a, {"t": "keep_layout_edit"})
        self.assertEqual((self.bridge.opened, a.last("keep_info")["why"]), ([("layout", "spiel")], "layout"))


if __name__ == "__main__":
    unittest.main()
