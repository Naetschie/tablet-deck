"""Reiter und Layouts der Spiel-Ansicht: Prüfung und Ablage (bridge/fields.py), Nachrichten vom Tablet (keep.py) und vom Editor (__main__.py)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import fields
from bridge.devices import Devices
from bridge.fields import Layouts, check, view
from bridge.keep import Keep
from bridge.macros import Macros
from bridge.saves import Saves

try:
    import bridge.__main__ as hub
except (ImportError, AttributeError):       # nicht Windows
    hub = None

MAP = "https://mapgenie.io/spiel/maps/a"


def lay(*f, width="s", height="auto", zoom=None):
    return {"split": " CBA"[len(f)], "width": width, "height": height, "fields": list(f), "zoom": zoom or [100] * len(f)}


A, B, C = lay("map", "bag", "quests"), lay("map", "craft"), lay("quests", "marks", "box:12")
FARM = {"id": "u1", "name": "Farmen", "icon": "star", "layout": lay("map", "craft")}


def tabs(*own, main=None, **zoom):
    """Vollständige Ansicht: eingebaute Reiter in Standardreihenfolge, eigene dahinter."""
    return {"tabs": [{"id": "main", "layout": main}, *({"id": t, "zoom": zoom.get(t, 100)} for t in ("craft", "chest", "kept", "macros")), *own]}


class Check(unittest.TestCase):
    def test_only_known_layouts(self):
        for good in (A, B, C, lay("kept", "all", "stock", width="l", height="3"), lay("bag", "quests", zoom=[60, 125]), lay("map", "bag", zoom=[100, 75]), lay("map"), lay("all", zoom=[60])):
            self.assertEqual(check(dict(good, extra=1)), good)
        for bad in (None, [], {}, dict(A, split="D"), dict(A, split=[]), dict(A, width="xl"), dict(A, width=["s"]), dict(A, height=1), dict(A, fields="map"),
                    dict(A, split="B"), dict(A, split="C"), lay("quests", "map", "bag"), lay("map", "bag", "bag"), lay("map", "box:", "bag"), lay("map", "bagss", "quests"),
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
        for name, x in (("TABS", fields.TABS), ("ICONS", fields.ICONS)):
            self.assertIn(f"{name} = {json.dumps(list(x))}", js)
        self.assertIn(f"OWN_MAX = {fields.OWN_MAX}", js)
        icons = (Path(fields.__file__).parents[1] / "web/lib/icons.svg").read_text(encoding="utf-8")
        for x in fields.ICONS:
            self.assertIn(f'<symbol id="{x}"', icons)
        for name in ("map", "bag", "bags", "all", "stock", "craft", "quests", "marks", "kept", "macros"):
            self.assertTrue(fields.BLOCK.fullmatch(name))
            self.assertIn(f'"{name}"', js)


class View(unittest.TestCase):
    def test_built_in_tabs_never_get_lost(self):
        self.assertEqual(view({"tabs": []}), tabs())
        got = view({"tabs": [FARM, {"id": "macros", "zoom": 75, "off": True, "more": 1}]})
        self.assertEqual([t["id"] for t in got["tabs"]], ["u1", "macros", "main", "craft", "chest", "kept"])
        self.assertEqual(got["tabs"][:2], [FARM, {"id": "macros", "off": True, "zoom": 75}])
        self.assertEqual(view(got), got)

    def test_names_icons_and_the_overview(self):
        got = view({"tabs": [{"id": "main", "name": " Alles ", "icon": "home", "off": True}, dict(FARM, name="16 Zeichen lang.")]})["tabs"]
        self.assertEqual(got[0], {"id": "main", "name": "Alles", "icon": "home", "layout": None})      # lässt sich nicht ausblenden
        self.assertEqual(got[1]["name"], "16 Zeichen lang.")

    def test_bad_views(self):
        for bad in (None, [], {}, {"tabs": None}, {"tabs": [None]}, {"tabs": [{}]}, {"tabs": [{"id": ["main"]}]}, {"tabs": [{"id": "x"}]}, {"tabs": [{"id": "u0"}]},
                    {"tabs": [{"id": "u10"}]}, {"tabs": [FARM, FARM]}, {"tabs": [dict(FARM, name="")]}, {"tabs": [dict(FARM, name="  ")]}, {"tabs": [dict(FARM, name="x" * 17)]},
                    {"tabs": [dict(FARM, name="a\nb")]}, {"tabs": [dict(FARM, name="\ud800")]}, {"tabs": [dict(FARM, name=5)]}, {"tabs": [dict(FARM, icon="../x")]},
                    {"tabs": [dict(FARM, icon=None)]}, {"tabs": [dict(FARM, layout=None)]}, {"tabs": [dict(FARM, layout={"split": "A"})]}, {"tabs": [{"id": "craft", "zoom": 50}]},
                    {"tabs": [{"id": "craft", "zoom": 75.0}]}, {"tabs": [{"id": "craft", "zoom": True}]}, {"tabs": [{"id": "craft", "name": 5}]},
                    {"tabs": [dict(FARM, id=f"u{n}") for n in range(1, 7)]}, {"tabs": [FARM] * 50}):
            with self.assertRaises(ValueError, msg=bad):
                view(bad)


class Store(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.l = Layouts(self.dir)

    def shown(self, dev, gid="spiel"):
        x = self.l.of(gid, dev)
        return x["view"], x["swapped"]

    def write(self, d):
        (self.dir / "spiel").mkdir(exist_ok=True)
        (self.dir / "spiel" / "layout.json").write_text(json.dumps(d), encoding="utf-8")

    def test_own_view_beats_shared(self):
        self.assertEqual(self.shown("a"), (None, []))            # Vorlage
        self.l.set("spiel", None, tabs(main=A))
        self.l.set("spiel", "b", tabs(FARM, main=B))
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(tabs(main=A), []), (tabs(FARM, main=B), []), (tabs(main=A), [])])
        self.assertEqual(self.shown("a", "anderes"), (None, []))
        self.l.set("spiel", "b", None)
        self.assertEqual(self.shown("b"), (tabs(main=A), []))

    def test_old_file_becomes_the_overview(self):
        z = lay("map", "all", "quests", zoom=[100, 60, 75])
        self.write({"all": A, "devices": {"b": B}, "tablet": {"a": z}})
        self.assertEqual([self.shown(d) for d in ("a", "b", "c")], [(tabs(main=z), ["main"]), (tabs(main=B), []), (tabs(main=A), [])])
        self.write({"all": None, "devices": {}, "tablet": {"a": z}})
        self.assertEqual(self.shown("a"), (tabs(main=z), ["main"]))
        self.l.swap("spiel", "a", "craft", {"zoom": 60})         # schreibt die neue Form
        self.assertEqual(self.shown("a"), (tabs(main=z, craft=60), ["main", "craft"]))

    def test_swap_on_the_tablet_lasts_until_this_tab_changes_on_the_pc(self):
        self.l.set("spiel", "b", tabs(main=B))
        for dev in ("a", "b", None):
            self.l.swap("spiel", dev, "main", {"layout": C})
            self.l.swap("spiel", dev, "chest", {"zoom": 60})
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(tabs(main=C, chest=60), ["main", "chest"])] * 3)
        self.l.set("spiel", None, tabs(FARM, main=A))            # b hat ein eigenes, das ändert sich damit nicht. Kisten blieben am PC gleich
        self.assertEqual([self.shown(d) for d in ("a", "b", None)], [(tabs(FARM, main=A, chest=60), ["chest"]), (tabs(main=C, chest=60), ["main", "chest"]),
                                                                     (tabs(FARM, main=A, chest=60), ["chest"])])
        self.l.set("spiel", "b", tabs(main=B, chest=75))
        self.assertEqual(self.shown("b"), (tabs(main=C, chest=75), ["main"]))
        self.l.swap("spiel", "a", "u1", {"layout": C})
        self.l.swap("spiel", "a", "chest", None)
        self.assertEqual(self.shown("a"), (tabs(dict(FARM, layout=C), main=A), ["u1"]))
        self.l.set("spiel", None, tabs(main=A))                  # Reiter gelöscht
        self.assertEqual(self.shown("a"), (tabs(main=A), []))
        self.l.swap("spiel", "a", "kept", {"zoom": 60})
        self.l.set("spiel", None, None)                          # zurück zur Vorlage gilt ganz
        self.assertEqual(self.shown("a"), (None, []))

    def test_undo_keeps_what_was_changed_on_the_tablet(self):
        self.l.swap("spiel", "a", "craft", {"zoom": 75})
        self.l.set("spiel", None, tabs(FARM, main=A))
        self.l.swap("spiel", "a", "u1", {"layout": C})
        self.l.set("spiel", None, None, undo=True)               # wieder Vorlage: Rezepte blieben am PC gleich, den Reiter u1 gibt es nicht mehr
        self.assertEqual(self.shown("a"), (tabs(craft=75), ["craft"]))
        self.l.set("spiel", "a", tabs(main=B))
        self.l.set("spiel", "a", None, undo=True)
        self.assertEqual(self.shown("a"), (tabs(craft=75), ["craft"]))

    def test_bad_view_changes_nothing(self):
        self.l.set("spiel", None, tabs(main=A))
        for call in (lambda: self.l.set("spiel", None, {"split": "A"}), lambda: self.l.swap("spiel", "a", "main", []), lambda: self.l.swap("spiel", "a", "main", {"zoom": 60}),
                     lambda: self.l.swap("spiel", "a", "craft", {"layout": A}), lambda: self.l.swap("spiel", "a", "u1", {"layout": A}), lambda: self.l.swap("spiel", "a", None, None),
                     lambda: self.l.swap("spiel", "a", ["main"], {"layout": A})):
            with self.assertRaises(ValueError):
                call()
        self.assertEqual(self.shown("a"), (tabs(main=A), []))

    def test_locked_file_loses_nothing(self):
        self.l.set("spiel", None, tabs(main=A))
        with mock.patch.object(Path, "read_text", side_effect=PermissionError):
            with self.assertLogs("merken", "WARNING"):
                self.assertEqual(self.shown("a"), (None, []))
            for call in (lambda: self.l.set("spiel", "b", tabs(main=B)), lambda: self.l.swap("spiel", "a", "main", {"layout": C})):
                with self.assertRaises(OSError):
                    call()
        self.assertEqual([self.shown(d) for d in ("a", "b")], [(tabs(main=A), [])] * 2)

    def test_broken_file_is_kept_aside(self):
        for text in ("{", '{"all": {"split": "Z"}}', '{"devices": []}', "[]", '{"tablet": {"a": 1}}', '{"tablet": {"a": {"x": {}}}}', '{"all": {"tabs": [{"id": "u1"}]}}'):
            (self.dir / "spiel").mkdir(exist_ok=True)
            (self.dir / "spiel" / "layout.json").write_text(text, encoding="utf-8")
            with self.assertLogs("merken", "ERROR"):
                self.assertEqual(self.shown("a"), (None, []), text)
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
            cfg={}, game="spiel", ctl_device={}, device_of=lambda ws: ws.dev, ctl_keep=nothing, devices=Devices(d / "devices.json"), editors=set(), editor_url="", opened=[],
            mapfollow=SimpleNamespace(last=None, installed=lambda: True, teachable=lambda gid: False, again=lambda gid: False, here=lambda gid: False, near=lambda at: None),
            profiles=SimpleNamespace(game=lambda g: g in games and {"id": g, "maps": [{"name": "A", "url": MAP}] if g == "spiel" else []},
                                     summary=lambda g: {"name": games.get(g, g), "panels": []}, game_ids=lambda: list(games), known=lambda g: g in games),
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

    async def test_each_tablet_gets_its_view(self):
        a, b, editor = await self.page("a"), await self.page("b"), Ws()
        seen = lambda w: (w.last("keep")["view"], w.last("keep")["swapped"])  # noqa: E731
        self.assertEqual(seen(a), (None, []))
        await self.bridge.save_fields(editor, {"game": "spiel", "dev": None, "view": tabs(main=A)})
        await self.bridge.save_fields(editor, {"game": "spiel", "dev": "b", "view": tabs(FARM, main=B)})
        self.assertEqual([seen(w)[0] for w in (a, b)], [tabs(main=A), tabs(FARM, main=B)])
        self.assertTrue(editor.last("fields")["mine"])
        await self.keep.on_message(a, {"t": "keep_layout", "tab": "main", "layout": C})
        await self.keep.on_message(a, {"t": "keep_layout", "tab": "macros", "zoom": 125})
        self.assertEqual([seen(w) for w in (a, b)], [(tabs(main=C, macros=125), ["main", "macros"]), (tabs(FARM, main=B), [])])
        await self.keep.on_message(a, {"t": "keep_layout", "tab": "main"})
        self.assertEqual(seen(a), (tabs(main=A, macros=125), ["macros"]))

    async def test_bad_layout_from_the_tablet(self):
        a = await self.page("a")
        for bad in ({"tab": "main", "layout": {"split": "A"}}, {"tab": "main", "layout": "x"}, {"tab": "main", "layout": lay("quests", "map", "bag")}, {"layout": A},
                    {"tab": "u1", "layout": A}, {"tab": "craft", "zoom": 61}, {"tab": "main", "zoom": 60}):
            with self.assertLogs("merken", "WARNING"):
                await self.keep.on_message(a, {"t": "keep_layout", **bad})
            self.assertEqual(a.last("keep_info")["why"], "error")
        self.assertIsNone(a.last("keep")["view"])
        with mock.patch.object(self.keep.layouts, "save", side_effect=PermissionError), self.assertLogs("merken", "WARNING"):
            await self.keep.on_message(a, {"t": "keep_layout", "tab": "main", "layout": A})      # Verbindung bleibt
        self.assertIsNone(a.last("keep")["view"])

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
        self.assertEqual(m["facts"], {"kind": "rpg", "map": True, "chests": False, "bags": False, "crafts": False, "boxes": []})
        self.assertEqual([(d["id"], d["size"], d["connected"], d["main"]) for d in m["devices"]], [("a", [866, 602], True, True), ("b", None, False, False)])
        self.assertEqual(self.bridge.fields_msg("enshrouded")["facts"], {"kind": "survival", "map": False, "chests": True, "bags": False, "crafts": True, "boxes": []})
        for koop, on in ((None, False), ({"active": None}, False), ({"active": "r", "can": [], "bags": []}, False), ({"active": "r", "can": ["bags"], "bags": []}, True)):
            with mock.patch.object(self.keep.chests, "share", mock.Mock(info=lambda gid, koop=koop: koop, merge=lambda gid, d: d)):       # ohne Runde und mit altem Server keine Rucksäcke
                self.assertIs(self.bridge.fields_msg("enshrouded")["facts"]["bags"], on)
        self.assertEqual(self.bridge.fields_msg("../x")["game"], "spiel")

    async def test_other_editors_follow(self):
        one, two = Ws(), Ws()
        self.bridge.editors = {one, two}
        await self.bridge.save_fields(one, {"game": "spiel", "dev": None, "view": tabs(main=A)})
        self.assertEqual((two.last("fields")["all"], two.last("fields")["saved"], len(one.sent)), (tabs(main=A), True, 1))
        a = await self.page("a")
        await self.keep.on_message(a, {"t": "keep_layout", "tab": "main", "layout": C})
        self.assertEqual(two.last("fields")["devices"][0]["swapped"], ["main"])

    async def test_editor_cannot_save_elsewhere(self):
        for bad in ({"game": "../x", "view": tabs(main=A)}, {"game": None, "view": tabs(main=A)}, {"game": "star-citizen", "view": tabs(main=A)}, {"game": "spiel", "dev": "fremd", "view": tabs(main=A)},
                    {"game": "spiel", "dev": "", "view": tabs(main=A)}, {"game": "spiel", "dev": ["a"], "view": tabs(main=A)}, {"game": "spiel", "view": {"split": "A"}}):
            with self.assertRaises(ValueError, msg=bad):
                await self.bridge.save_fields(Ws(), bad)
        self.assertFalse(list(self.dir.glob("**/layout.json")))

    async def test_every_offered_game_can_be_saved(self):
        """Auch ein Ordner mit Tasten-Panel, dessen Spiel nirgends eingetragen ist, steht im Editor zur Wahl."""
        p, listed = self.bridge.profiles, self.bridge.profiles.game_ids
        p.game_ids, p.known = lambda: [*listed(), "alt"], lambda g: g in p.game_ids()
        self.assertIn("alt", [g["id"] for g in self.bridge.fields_msg()["games"]])
        for g in self.bridge.fields_msg()["games"]:
            await self.bridge.save_fields(Ws(), {"game": g["id"], "dev": None, "view": tabs(main=A)})
            self.assertEqual(self.bridge.fields_msg(g["id"])["all"], tabs(main=A), g["id"])

    async def test_open_the_editor_from_the_tablet(self):
        a = await self.page("a")
        await self.keep.on_message(a, {"t": "keep_layout_edit"})
        self.assertEqual((self.bridge.opened, a.last("keep_info")["why"]), ([("layout", "spiel")], "layout"))


if __name__ == "__main__":
    unittest.main()
