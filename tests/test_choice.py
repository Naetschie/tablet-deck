"""Spielwahl am Tablet und Zuordnung unbekannter Programme (bridge/choice.py, Keep.views)."""
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge.keep import Keep
from bridge.macros import Macros
from bridge.profiles import Profiles
from bridge.saves import Saves

try:
    import bridge.__main__ as hub
    from bridge import choice
except (ImportError, AttributeError):       # nicht Windows
    hub = choice = None

LIB = [{"id": name.lower(), "name": name, "dir": rf"D:\Spiele\{name}", "exe": "", "source": "steam"} for name in ("Gothic", "Anno", "Zoo")]


class Ws:
    def __init__(self, dev, host="127.0.0.1"):
        self.dev, self.remote_address, self.sent = dev, (host, 1), []

    async def send(self, raw):
        self.sent.append(json.loads(raw))

    def last(self, t):
        return next((m for m in reversed(self.sent) if m["t"] == t), None)


@unittest.skipUnless(choice, "nur Windows")
class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        d = self.dir = Path(tmp.name)
        (d / "games.json").write_text(json.dumps({"games": [{"id": "sc", "name": "SC", "exe": ["sc.exe"]}, {"id": "fehlt", "name": "Fehlt"}]}), encoding="utf-8")
        (d / "panels" / "sc").mkdir(parents=True)
        button = {"id": "a", "label": "A", "key": "F5"}
        (d / "panels" / "sc" / "live.json").write_text(json.dumps({"pages": [{"id": "p", "title": "P", "buttons": [button]}]}), encoding="utf-8")
        p = Profiles(d / "profiles", d / "games.json", bundled=d / "panels")
        p.load_games()
        p.scan()
        p.set_library(LIB)
        self.sent = []                           # an die Launcher: (Gerät, Nachricht)

        async def ctl_keep(msg, dev=False):
            self.sent.append((dev, msg))
        b = self.bridge = SimpleNamespace(
            cfg={}, profiles=p, game=None, clients={}, ctl_device={}, ctl_keep=ctl_keep, require_secret=True, report=SimpleNamespace(on=False), out=SimpleNamespace(name="x"),
            device_of=lambda ws: ws.dev, macro_store=Macros(d / "makros.json"), saves=Saves(d / "orte.json", d / "sicherungen", 0), start_macro=mock.Mock(),
            mapfollow=SimpleNamespace(last=None, installed=lambda: False, teachable=lambda gid: False, again=lambda gid: False, here=lambda gid: False))
        b.dashboards = SimpleNamespace(save_setting=lambda k, v: b.cfg.pop(k, None) if v is None else b.cfg.update({k: v}))
        b.tiles, b.ctl_clients = [{"id": "karten", "type": "maps"}, {"id": "panel", "type": "web"}], {}
        b.map_game = lambda dev: hub.Bridge.map_game(b, dev)
        b.wlan_games = lambda: hub.Bridge.wlan_games(b)
        b.game_view = lambda ws: hub.Bridge.game_view(b, ws)
        b.drop_view = lambda ws: hub.Bridge.drop_view(b, ws)
        b.hello_msg = lambda ws=None: hub.Bridge.hello_msg(b, ws)
        b.keep = self.keep = Keep(b, d / "gemerkt")
        self.jobs = []

        async def order(job):
            self.jobs.append(job)
        self.keep.order, self.keep.start, self.keep.read = order, mock.AsyncMock(), None
        self.front = None
        b.choice = self.choice = choice.Choice(b, lambda: self.front and (self.front, (0, 0, 1920, 1080)))
        self.a, self.b = self.client("a"), self.client("b")

    def client(self, dev, host="127.0.0.1"):
        ws, launcher = Ws(dev, host), object()
        self.bridge.clients[ws] = {}
        self.bridge.ctl_device[launcher], self.bridge.ctl_clients[launcher] = dev, "panel"
        return ws

    async def say(self, ws, t, **more):
        part = self.choice if t.startswith("view_") else self.keep
        await part.on_message(ws, {"t": t, **more})


class View(Base):
    async def test_only_this_tablet_changes(self):
        for ws in (self.a, self.b):
            await self.say(ws, "keep_sub")
        self.bridge.game = "gothic"
        await self.say(self.a, "view_set", game="anno")
        self.assertEqual((self.a.last("view")["view"]["id"], self.b.last("view")), ("anno", None))
        self.assertEqual((self.keep.gid("a"), self.keep.gid("b"), self.keep.gid()), ("anno", "gothic", "gothic"))
        self.assertEqual({dev: m["game"] for dev, m in self.sent[-2:]}, {"a": "anno", "b": "gothic"})       # Marken je Launcher
        await self.keep.refresh()
        self.assertEqual((self.a.last("keep")["game"], self.b.last("keep")["game"]), ("anno", "gothic"))
        self.assertEqual(self.bridge.hello_msg(self.a)["view"]["id"], "anno")          # auch nach dem Neuverbinden

    async def test_ends_with_the_next_game(self):
        await self.say(self.a, "view_set", game="anno")
        self.assertIsNone(self.keep.looking("a"))                 # es läuft nichts, also alles erlaubt
        self.keep.played("gothic")
        self.bridge.game = "gothic"
        self.assertEqual((self.keep.gid("a"), self.bridge.hello_msg(self.a)["view"]), ("gothic", None))

    async def test_back_to_the_running_game(self):
        self.bridge.game = "gothic"
        for back in (None, "gothic"):
            await self.say(self.a, "view_set", game="anno")
            await self.say(self.a, "view_set", game=back)
            self.assertEqual((self.keep.views, self.a.last("view")["view"], self.a.last("view")["game"]["id"]), ({}, None, "gothic"))

    async def test_map_tile_keeps_the_running_game(self):
        self.bridge.game = "gothic"
        await self.say(self.a, "view_set", game="anno")
        self.assertEqual((self.bridge.map_game("a"), self.bridge.map_game("b")), ("anno", "gothic"))
        for launcher, dev in self.bridge.ctl_device.items():
            if dev == "a":
                self.bridge.ctl_clients[launcher] = "karten"
        self.assertEqual(self.bridge.map_game("a"), "gothic")
        self.bridge.game = None
        self.assertEqual(self.bridge.map_game("a"), "anno")

    async def test_wlan_permission_withdrawn(self):
        ws = self.client("c", "192.0.2.7")
        self.bridge.cfg["wlan_games"], self.bridge.ctl_clients = True, {}
        await self.say(ws, "view_set", game="anno")
        await self.say(self.a, "view_set", game="anno")
        await hub.Bridge.set_wlan_games(self.bridge, False)
        self.assertEqual((self.keep.views, ws.last("hello")["view"]), ({"a": "anno"}, None))

    async def test_reconnect_over_wlan_without_permission(self):
        self.bridge.cfg["wlan_games"] = False
        ws, usb = self.client("c", "192.0.2.7"), self.a
        self.keep.views.update({"a": "anno", "c": "anno"})
        for x in (ws, usb):
            self.bridge.drop_view(x)
        self.assertEqual(self.keep.views, {"a": "anno"})          # per USB bleibt die Wahl
        self.keep.views["c"] = "sc"                               # Tasten-Panels gibt es auch ohne Spiel-Ansicht
        self.bridge.drop_view(ws)
        self.bridge.cfg["wlan_games"], self.keep.views["d"] = True, "anno"
        self.bridge.drop_view(self.client("d", "192.0.2.8"))
        self.assertEqual(self.keep.views, {"a": "anno", "c": "sc", "d": "anno"})

    async def test_permission_sends_the_marks_of_the_shown_map(self):
        launcher = Ws("c", "192.0.2.7")
        self.bridge.game, self.bridge.clients = "gothic", {}
        self.bridge.ctl_device, self.bridge.ctl_clients = {launcher: "c"}, {launcher: "karten"}
        self.keep.views["c"] = "anno"
        asked = []
        self.keep.pins = lambda dev=False, gid=None: asked.append(gid) or {"t": "map_pins", "pins": []}
        await hub.Bridge.set_wlan_games(self.bridge, True)
        self.assertEqual(asked, ["gothic"])                       # die Karten-Kachel zeigt das laufende Spiel

    async def test_unknown_games_are_ignored(self):
        for bad in ("gibtsnicht", "../x", 5, ["anno"], {}):
            await self.say(self.a, "view_set", game=bad)
        self.assertEqual((self.keep.views, self.a.sent), ({}, []))

    async def test_view_only(self):
        self.bridge.game = "gothic"
        await self.say(self.a, "view_set", game="anno")
        for t in ("keep_shot", "keep_frame", "keep_quests", "keep_recipe", "keep_macro"):
            await self.say(self.a, t, id="m1")
            self.assertEqual(self.a.sent.pop(), {"t": "keep_info", "why": "look"}, t)
        self.assertEqual((self.jobs, self.bridge.start_macro.called), ([], False))
        await self.say(self.a, "keep_note")                       # Notizen brauchen das Spiel nicht
        await self.say(self.b, "keep_shot")
        self.assertEqual([j["ref"]["gid"] for j in self.jobs], ["anno", "gothic"])

    async def test_news_reach_only_their_game(self):
        for ws in (self.a, self.b):
            await self.say(ws, "keep_sub")
        self.bridge.game = "gothic"
        await self.say(self.a, "view_set", game="anno")
        await self.keep.tell({"t": "keep_info", "why": "quests"}, "gothic")
        self.assertEqual((self.a.last("keep_info"), self.b.last("keep_info")["why"]), (None, "quests"))

    async def test_wlan_without_permission(self):
        self.bridge.cfg["wlan_games"] = False
        ws = self.client("c", "192.0.2.7")
        (self.dir / "gemerkt" / "anno").mkdir(parents=True)
        self.front = r"D:\x\unbekannt.exe"
        await self.say(ws, "view_list")
        m = ws.last("view_list")
        self.assertEqual(([g["id"] for g in m["keys"]], m["saved"], m["more"], m["program"], m["own"]), (["sc"], [], [], None, []))
        await self.say(ws, "view_set", game="anno")
        await self.say(ws, "view_assign", exe="unbekannt.exe", game="anno")
        self.assertEqual((self.keep.views, self.bridge.cfg), ({}, {"wlan_games": False}))
        await self.say(ws, "view_set", game="sc")                 # Tasten-Panels gibt es dort auch so
        self.assertEqual(self.keep.views, {"c": "sc"})


    async def test_no_keys_for_the_other_game(self):
        for shown, presses in ((None, 1), ("sc", 0)):
            me = mock.MagicMock(clients={}, client_panel={}, volume_state=None, mixer_state=None, profiles=self.bridge.profiles)
            me.report.missed.return_value = None
            me.hello_msg.return_value = {}
            me.pc.handle.return_value = False
            me.keep.looking, me.keep.gone = lambda dev, shown=shown: shown, mock.AsyncMock()

            class Finger(Ws):
                request = SimpleNamespace(path="/ws")

                async def __aiter__(self):
                    yield json.dumps({"t": "down", "id": "a", "panel": "sc/std--live"})
            await hub.Bridge.handler(me, Finger("a"))
            self.assertEqual(sum(c.args[1] is True for c in me.fire.call_args_list), presses, shown)


class Listing(Base):
    async def test_order(self):
        (self.dir / "gemerkt" / "zoo").mkdir(parents=True)
        self.bridge.game = "gothic"
        await self.say(self.a, "view_list")
        m = self.a.last("view_list")
        self.assertEqual(([g["id"] for g in m["saved"]], [g["id"] for g in m["more"]]), (["zoo"], ["anno", "gothic"]))
        self.assertEqual((m["now"], m["running"]), ("gothic", "gothic"))
        self.assertEqual([g["id"] for g in m["keys"]], ["sc"])

    async def test_keys_without_an_entry_open(self):
        """Ordner mit einem Tasten-Panel, das Spiel steht weder in games.json noch in der Bibliothek."""
        (self.dir / "profiles" / "alt").mkdir(parents=True)
        (self.dir / "profiles" / "alt" / "x.json").write_text((self.dir / "panels" / "sc" / "live.json").read_text(encoding="utf-8"), encoding="utf-8")
        self.bridge.profiles.scan()
        await self.say(self.a, "view_list")
        self.assertEqual([(g["id"], g.get("bare")) for g in self.a.last("view_list")["keys"]], [("alt", True), ("sc", None)])
        await self.say(self.a, "view_set", game="alt")
        self.assertEqual(self.a.last("view")["view"]["id"], "alt")
        await self.say(self.a, "keep_sub")                        # auch die Spiel-Ansicht verträgt es
        self.assertEqual((self.a.last("keep")["game"], self.a.last("keep")["map"]), ("alt", False))
        self.choice.offered.add("neu.exe")
        await self.say(self.a, "view_assign", exe="neu.exe", game="alt")      # erkennen kann der Hub es nicht
        self.assertEqual(self.bridge.cfg, {})

    async def test_star_citizen_has_only_its_cockpit(self):
        p = self.bridge.profiles
        p.panels = {k.replace("sc/", "star-citizen/"): v for k, v in p.panels.items()}
        for folder in (False, True):
            if folder:
                (self.dir / "gemerkt" / "star-citizen").mkdir(parents=True)
            for ws, keys, rest in ((self.a, 1, 0), (self.client(choice.pcview.DEV), 0, 1)):      # am PC gibt es keine Tasten, das Cockpit schon
                await self.say(ws, "view_list")
                m = ws.last("view_list")
                self.assertEqual([[g["id"] for g in part].count("star-citizen") for part in (m["keys"], m["saved"] + m["more"])], [keys, rest], (ws.dev, folder))

    async def test_program_is_assigned_and_released(self):
        self.front = r"D:\Andere\G1R.exe"
        await self.say(self.a, "view_list")
        self.assertEqual(self.a.last("view_list")["program"], "g1r.exe")
        await self.say(self.a, "view_assign", exe="g1r.exe", game="gothic")
        self.assertEqual(self.bridge.cfg, {"game_exes": {"g1r.exe": "gothic"}})
        p = self.bridge.profiles
        self.assertEqual((p.detect({"g1r.exe"}), p.exe_names("gothic")), ("gothic", ["g1r.exe"]))
        m = self.a.last("view_list")
        self.assertEqual((m["program"], m["own"]), (None, [{"exe": "g1r.exe", "name": "Gothic"}]))
        await self.say(self.a, "view_unassign", exe="g1r.exe")
        self.assertEqual((self.bridge.cfg, p.detect({"g1r.exe"})), ({}, None))

    async def test_locked_config_keeps_the_connection(self):
        self.front = r"D:\Andere\G1R.exe"
        await self.say(self.a, "view_list")
        self.bridge.dashboards.save_setting = mock.Mock(side_effect=PermissionError)
        with self.assertLogs("wahl", "WARNING"):
            await self.say(self.a, "view_assign", exe="g1r.exe", game="gothic")
        self.assertEqual((self.a.last("view_list")["own"], self.bridge.profiles.own_exes), ([], {}))

    async def test_only_offered_programs(self):
        await self.say(self.a, "view_assign", exe="explorer.exe", game="gothic")
        self.assertEqual(self.bridge.cfg, {})

    async def test_no_candidates(self):
        for path in (r"C:\Windows\explorer.exe", r"D:\x\chrome.exe", r"D:\x\steam.exe", r"D:\x\UnityCrashHandler64.exe", r"D:\Spiele\Anno\anno.exe", r"D:\x\sc.exe"):
            self.front = path
            with mock.patch.dict("os.environ", SystemRoot=r"C:\Windows"):
                self.assertIsNone(await self.choice.program(), path)
        self.front, self.bridge.game = r"D:\x\neu.exe", "gothic"  # ein Spiel ist erkannt
        self.assertIsNone(await self.choice.program())

    def test_damaged_config(self):
        self.assertEqual(choice.valid_exes({"A.exe": "anno", "b": "anno", "c.exe": "../x", "d.exe": 5}), {"a.exe": "anno"})
        for bad in (None, [], "x", 5):
            self.assertEqual(choice.valid_exes(bad), {})


if __name__ == "__main__":
    unittest.main()
