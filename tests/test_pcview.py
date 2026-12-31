"""Fenster am PC (bridge/pcview.py): Anmeldung, Gerät „gamingPC“ und dass von dort keine Taste ankommt."""
import asyncio
import json
import os
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from websockets.datastructures import Headers

from bridge import pcview
from bridge.devices import Devices

try:
    import bridge.__main__ as hub
except (ImportError, AttributeError):       # nicht Windows
    hub = None

DEV = pcview.DEV
TILES = [{"id": "web", "type": "browser"}, {"id": "touchpad", "type": "web", "path": "/touchpad/"}, {"id": "panel", "type": "web", "path": "/"},
         {"id": "maps", "type": "maps"}, {"id": "werte", "type": "web", "path": "/stats/"}, {"id": "dienst", "type": "web", "path": "/", "port": 3000},
         {"id": "app", "type": "app", "pkg": "com.example"}]


class Allowed(unittest.TestCase):
    def test_keys_macros_mouse_and_text_are_refused(self):
        for t in ("down", "up", "key", "text", "move", "btn", "wheel", "keep_macro", "keep_macro_edit", "keep_macro_stop", "web_open", "neu", None, 5, ["down"]):
            self.assertFalse(pcview.allowed({"t": t, "id": "x"}), t)

    def test_display_sound_and_game_view_pass(self):
        for t in ("ping", "stats_sub", "sc_sub", "panel", "view_set", "keep_sub", "keep_layout", "keep_quests", "volume", "mute", "media", "app_volume", "output"):
            self.assertTrue(pcview.allowed({"t": t}), t)


class Tiles(unittest.TestCase):
    def test_only_what_makes_sense_on_the_pc(self):
        self.assertEqual([t["id"] for t in pcview.tiles(TILES)], ["web", "panel", "maps", "werte"])

    def test_without_pages_the_standard_applies(self):
        self.assertEqual([t["id"] for t in pcview.tiles([])], ["panel", "pcstats"])


class Device(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "devices.json"
        self.devs = Devices(self.path)

    def test_never_main_even_as_first_device(self):
        self.devs.see(DEV, kind="pc")
        self.assertIsNone(self.devs.main())
        self.assertFalse(self.devs.set_main(DEV))
        self.devs.see("TAB1", "Tablet")
        self.assertEqual(self.devs.main(), "TAB1")
        self.assertFalse(self.devs.multi())                      # ein Tablet und das Fenster: gesendet wird wie mit einem Gerät
        self.assertEqual(Devices(self.path).main(), "TAB1")

    def test_main_by_hand_in_the_file_is_corrected(self):
        self.path.write_text(json.dumps({"devices": {DEV: {"kind": "pc", "main": True}, "TAB1": {}}}), encoding="utf-8")
        self.assertEqual(Devices(self.path).main(), "TAB1")


class Ticket(unittest.TestCase):
    def test_once_and_for_a_minute(self):
        v = pcview.PcView("geheim")
        k = v.ticket()
        self.assertFalse(v.redeem("falsch"))
        self.assertTrue(v.redeem(k))
        self.assertFalse(v.redeem(k))
        old = v.ticket()
        with mock.patch.object(pcview.time, "monotonic", return_value=pcview.time.monotonic() + pcview.TICKET_S + 1):
            self.assertFalse(v.redeem(old))

    def test_cookie_survives_a_restart_and_hides_the_secret(self):
        a, b = pcview.PcView("geheim"), pcview.PcView("geheim")
        self.assertTrue(b.valid(a.value))
        self.assertNotIn("geheim", " ".join(a.cookies()))
        self.assertFalse(pcview.PcView("anders").valid(a.value))
        self.assertTrue(all("HttpOnly" in c and "SameSite=Strict" in c for c in a.cookies()))


class Conn:
    def __init__(self, host="127.0.0.1"):
        self.remote_address = (host, 5)

    def respond(self, status, text):
        return SimpleNamespace(status_code=int(status), headers=Headers(), body=text.encode())


class Page:
    """Verbindung /ws oder /ctl, die nacheinander msgs schickt."""
    def __init__(self, path, dev, msgs=(), host="127.0.0.1"):
        self.request = SimpleNamespace(path=path, headers=Headers([("Cookie", f"deckdev={dev}")]))
        self.remote_address, self.msgs, self.sent = (host, 5), list(msgs), []

    async def send(self, raw):
        self.sent.append(json.loads(raw))

    async def __aiter__(self):
        for m in self.msgs:
            yield json.dumps(m)

    def last(self, t):
        return next((m for m in reversed(self.sent) if m["t"] == t), None)


class Out:
    name = "keyboard"

    def __init__(self):
        self.pressed = []

    def can(self, btn):
        return True

    def press(self, btn):
        self.pressed.append(btn["key"])

    def release(self, btn):
        pass

    def settle(self):
        return True


@unittest.skipUnless(hub, "nur Windows")
class Hub(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "games.json").write_text(json.dumps({"games": [{"id": "spiel", "name": "Spiel", "exe": ["spiel.exe"]}]}), encoding="utf-8")
        (root / "launcher.json").write_text(json.dumps({"tiles": [dict(t, title=t["id"]) for t in TILES]}), encoding="utf-8")
        (root / "profiles" / "spiel").mkdir(parents=True)
        (root / "profiles" / "spiel" / "eins.json").write_text(json.dumps(
            {"pages": [{"id": "p", "title": "P", "buttons": [{"id": "a", "label": "A", "key": "F5", "hold": True}]}]}), encoding="utf-8")
        real = hub.Keep
        for p in (mock.patch.object(hub, "ROOT", root), mock.patch.object(hub, "make_output", lambda cfg: Out()),
                  mock.patch.object(hub, "Keep", lambda b: real(b, root / "gemerkt"))):
            p.start()
            self.addCleanup(p.stop)
        self.b = hub.Bridge({"port": 8799})
        self.b.macro_store = SimpleNamespace(buttons=lambda gid: {"game": [{"id": "m", "label": "M"}], "all": []}, find=lambda i, g: {"id": "m", "macro": [{"key": "F6"}]})
        self.b.game = "spiel"

    def get(self, path, cookie="", host="127.0.0.1"):
        return self.b.http(Conn(host), SimpleNamespace(path=path, headers=Headers([("Cookie", cookie), ("Origin", "http://127.0.0.1:8799")])))

    def window(self):
        return f"{pcview.COOKIE}={self.b.pcview.value}; deckdev={DEV}"

    async def test_new_kind_from_steam_reaches_the_window(self):
        """bridge/steamkind.py meldet über den Hub: Spiel-Ansicht und Layout-Editor bekommen den neuen Stand."""
        page, editor = mock.Mock(send=mock.AsyncMock()), mock.Mock(send=mock.AsyncMock())
        self.b.keep.subs.add(page)
        self.b.editors.add(editor)
        self.b.keep.steam.data["spiel"] = {"appid": 1, "kind": "survival"}
        with mock.patch.object(self.b, "device_of", return_value=DEV):
            await self.b.keep.steam.on_change("spiel")
        self.assertEqual(json.loads(page.send.await_args.args[0])["kind"], "survival")
        self.assertEqual(json.loads(editor.send.await_args.args[0])["facts"]["kind"], "survival")

    def test_login_swaps_the_ticket_for_cookies_once(self):
        path = "/pc/login?k=" + self.b.pcview.ticket()
        r = self.get(path)
        self.assertEqual((r.status_code, r.headers["Location"]), (303, "/pc/"))
        self.assertNotIn(self.b.secret, str(r.headers))
        self.assertEqual(self.b.devices.get(DEV)["kind"], "pc")
        self.assertEqual(self.get(path).status_code, 403)
        self.assertEqual(self.get("/pc/login?k=falsch").status_code, 403)
        self.assertEqual(self.get("/pc/login").status_code, 403)

    def test_login_only_on_this_pc(self):
        k = self.b.pcview.ticket()
        self.assertEqual(self.get("/pc/login?k=" + k, host="192.0.2.5").status_code, 403)
        self.assertEqual(self.get("/pc/login?k=" + k).status_code, 303)      # von dort nicht verbraucht

    def test_cookie_opens_page_and_socket_only_as_this_device_and_here(self):
        self.assertIsNone(self.get("/ws", self.window()))
        self.assertIsNone(self.get("/ctl", self.window()))
        self.assertEqual(self.get("/ws", self.window(), host="192.0.2.5").status_code, 401)
        self.assertEqual(self.get("/ws", self.window().replace(DEV, "TAB1")).status_code, 401)
        self.assertEqual(self.get("/ws", f"deckdev={DEV}").status_code, 401)
        self.assertEqual(self.get("/api/games", self.window(), host="192.0.2.5").status_code, 401)
        self.assertEqual(self.get("/pc/", self.window()).status_code, 200)
        for path in ("/pc/", "/pc", "//pc/index.html", "/./pc/pc.js") + (("/PC/index.html", "/pc./index.html") if os.name == "nt" else ()):
            self.assertEqual(self.get(path).status_code, 401, path)

    def test_only_the_window_may_frame(self):
        self.assertIn("frame-src 'self'", self.get("/pc/", self.window()).headers["Content-Security-Policy"])
        csp = self.get("/stats/").headers["Content-Security-Policy"]
        self.assertIn("frame-src 'none'", csp)
        self.assertIn("frame-ancestors 'self'", csp)

    async def test_no_key_and_no_macro_from_the_window(self):
        msgs = [{"t": "panel", "game": "spiel", "panel": "eins"}, {"t": "down", "id": "a", "panel": "spiel/eins"}, {"t": "key", "k": "F5"},
                {"t": "text", "s": "x"}, {"t": "move", "dx": 5}, {"t": "keep_macro", "id": "m"}]
        with mock.patch.object(self.b, "start_macro") as macro, mock.patch("bridge.pcinput.keys") as keys:
            await self.b.handler(Page("/ws", DEV, msgs))
            macro.assert_not_called()
            keys.assert_not_called()
            self.assertEqual((keys.mock_calls, self.b.out.pressed), ([], []))
        await self.b.handler(Page("/ws", "TAB1", msgs[:2]))              # vom Tablet geht dieselbe Nachricht
        self.assertEqual(self.b.out.pressed, ["F5"])

    async def test_pages_know_that_there_are_no_keys(self):
        ws = Page("/ws", DEV, [{"t": "view_list"}])
        await self.b.handler(ws)
        self.assertTrue(ws.last("hello")["pc"])
        self.assertEqual(ws.last("view_list")["keys"], [])
        tab = Page("/ws", "TAB1", [{"t": "view_list"}])
        await self.b.handler(tab)
        self.assertNotIn("pc", tab.last("hello"))
        self.assertEqual([g["id"] for g in tab.last("view_list")["keys"]], ["spiel"])

    async def test_game_view_without_macros_keys_and_map(self):
        url = "https://mapgenie.io/spiel/maps/welt"
        with mock.patch.object(self.b.keep, "maps", return_value={("spiel", "welt"): url}):
            pc, tab = self.b.keep.msg(DEV), self.b.keep.msg("TAB1")
            self.assertEqual((pc["map"], pc["maplink"], pc["keys"], pc["macros"], pc["pc"]), (False, url, False, {"game": [], "all": []}, True))
            self.assertEqual((tab["map"], tab["keys"], len(tab["macros"]["game"])), (True, True, 1))
            self.assertNotIn("pc", tab)
            pages = [Page("/ws", DEV), Page("/ws", "TAB1")]
            for order in (pages, pages[::-1]):                           # beide zeigen dasselbe Spiel, der Stand wird nur einmal gelesen
                self.b.keep.subs = dict.fromkeys(order)
                await self.b.keep.refresh()
                self.assertEqual([p.last("keep")["map"] for p in pages], [False, True])

    async def test_tablet_keeps_messages_and_held_keys(self):
        tab, pc = Page("/ctl", "TAB1"), Page("/ctl", DEV)
        self.b.devices.see("TAB1", "Tablet")
        self.b.ctl_clients, self.b.ctl_device = {tab: "panel", pc: "panel"}, {tab: "TAB1", pc: DEV}
        self.assertEqual(self.b.send_targets(), [tab])
        self.assertIsNone(await self.b.send_url("https://example.com/"))
        self.assertEqual((len(tab.sent), len(pc.sent)), (1, 0))
        with mock.patch.object(self.b, "release_everything") as release:
            await self.b.ctl_handler(Page("/ctl", DEV, [{"t": "state", "mode": "panel"}, {"t": "state", "mode": "werte"}]))
            release.assert_not_called()
            await self.b.ctl_handler(Page("/ctl", "TAB1", [{"t": "state", "mode": "panel"}, {"t": "state", "mode": "werte"}]))
            release.assert_called_once()

    async def test_window_gets_its_own_tiles_and_follows_the_game(self):
        from bridge.games import to_panel
        ws = Page("/ctl", DEV)
        await self.b.ctl_handler(ws)
        self.assertEqual([t["id"] for t in ws.last("tiles")["tiles"]], ["web", "panel", "maps", "werte"])
        self.assertEqual(ws.last("camera")["state"], "none")
        self.b.ctl_clients[ws], self.b.ctl_device[ws] = "werte", DEV
        await to_panel(self.b, {"panels": []})
        self.assertEqual(ws.last("mode")["mode"], "panel")

    async def test_sending_without_a_tablet_says_so(self):
        pc = Page("/ctl", DEV)
        self.b.ctl_clients, self.b.ctl_device = {pc: None}, {pc: DEV}
        self.assertEqual(await self.b.send_url("https://example.com/"), "Tablet nicht verbunden")

    async def test_games_with_panels_stay_selectable(self):
        """Am PC fehlt die Liste der Tasten-Panels: Ein Spiel, das nur dort stünde, ließe sich sonst nicht wählen."""
        page = Page("/ws", DEV)
        self.b.choice.program = mock.AsyncMock(return_value=None)
        with mock.patch.object(self.b.profiles, "is_installed", return_value=False):
            m = await self.b.choice.listing(page)
        want = {g for g in self.b.profiles.game_ids() if self.b.profiles.summary(g)["panels"]}
        self.assertTrue(want)
        self.assertEqual(m["keys"], [])
        self.assertLessEqual(want, {e["id"] for e in m["saved"] + m["more"]})

    async def test_no_picture_of_the_window_itself(self):
        page, order = Page("/ws", DEV), mock.AsyncMock()
        self.b.keep.order = order
        for game, target in ((None, None), ("spiel", None), (None, "spiel.exe")):
            self.b.game, self.b.stats.target = game, target
            for t in ("keep_shot", "keep_frame", "keep_quests", "keep_recipe"):
                page.sent.clear()
                await self.b.keep.on_message(page, {"t": t})
                self.assertIn("nogame", str(page.sent), t)
        order.assert_not_called()
        await self.b.keep.on_message(page, {"t": "keep_quests", "stop": True})       # anhalten geht immer
        self.assertEqual(order.call_args[0][0]["cmd"], "stop")
        self.b.game, self.b.stats.target = "spiel", "spiel.exe"
        for t in ("keep_shot", "keep_frame", "keep_quests", "keep_recipe"):
            await self.b.keep.on_message(page, {"t": t})
            self.assertIs(order.call_args[0][0].get("only"), True, t)
        self.b.game = self.b.stats.target = None
        self.b.keep.last = lambda: "spiel"
        await self.b.keep.on_message(Page("/ws", "TAB1"), {"t": "keep_shot"})        # am Tablet wie bisher: das Fenster, das vorn ist
        self.assertNotIn("only", order.call_args[0][0])

    async def test_showing_the_own_mark_and_the_backpack(self):
        """Anlernen geht am PC wie am Tablet, nur steht dort keine Karte."""
        page, f, k = Page("/ws", DEV), self.b.mapfollow, self.b.keep
        gid = k.gid(DEV)
        with mock.patch.object(f, "teachable", return_value=True), mock.patch.object(k.chests, "teachable", return_value=True):
            f.lessons.found(gid, b"bild", [1920, 1080], area=None, slug="spiel", known=True)
            m = k.msg(DEV)
            self.assertEqual([m[x] for x in ("pc", "map", "learn", "relearn", "learnbag")], [True, False, True, True, True])
        self.assertTrue(pcview.allowed({"t": "keep_learn", "what": "map", "again": True}))
        await k.on_message(page, {"t": "keep_learn", "what": "map", "again": True})
        got = page.last("keep_lesson")
        self.assertEqual((got["size"], f.lessons.still(gid, got["id"])), ([1920, 1080], b"bild"))

    async def test_map_key_is_only_watched_for_a_tablet_or_an_open_map(self):
        f, page = self.b.mapfollow, Page("/ctl", DEV)
        f.installed, f.active, f._libs = lambda: True, mock.Mock(return_value=None), lambda: None
        self.addCleanup(f.gone, page)
        url = "https://mapgenie.io/spiel/maps/welt"
        for dev, t, watched in ((DEV, None, False), (DEV, "map_ready", True), (DEV, "map_closed", False), ("TAB1", None, True)):
            self.b.ctl_clients, self.b.ctl_device = {page: None}, {page: dev}
            if t:
                f.submit(page, {"t": t, "url": url})
            f.active.reset_mock()
            task = asyncio.ensure_future(f.run(0.005))
            await asyncio.sleep(0.05)
            task.cancel()
            self.assertEqual(f.active.called, watched, (dev, t))

    async def test_map_window_reports_over_the_control_connection(self):
        with mock.patch.object(self.b.mapfollow, "submit") as submit:
            await self.b.ctl_handler(Page("/ctl", DEV, [{"t": t} for t in ("map_ready", "map_shot", "map_scanned", "map_closed", "map_missing", "map_pick", "map_found")]))
        self.assertEqual([c[0][1]["t"] for c in submit.call_args_list], ["map_ready", "map_shot", "map_scanned", "map_closed"])

    async def test_control_connection_takes_only_the_view(self):
        with mock.patch.object(self.b.web, "add_history", return_value=False) as add, mock.patch.object(self.b.devices, "set_light", return_value=False) as light:
            msgs = [{"t": "visited", "url": "https://example.com/", "title": "x"}, {"t": "light_set", "on": True}, {"t": "ping"}]
            page = Page("/ctl", DEV, msgs)
            await self.b.ctl_handler(page)
            self.assertFalse(add.called or light.called)
            self.assertTrue(page.last("pong"))
            await self.b.ctl_handler(Page("/ctl", "TAB1", msgs))
            self.assertTrue(add.called and light.called)

    async def test_control_connection_reports_the_view_and_survives_nonsense(self):
        page = Page("/ctl", DEV, [[1], 5, None, {"t": []}, {"t": "state", "mode": "panel", "say": True}, {"t": "ping"}])
        with mock.patch.object(self.b, "send_voice", mock.AsyncMock()) as voice:
            await self.b.ctl_handler(page)
        voice.assert_called()                    # „state“ kam an
        self.assertTrue(page.last("pong"))

    async def test_unwritable_device_list_leaves_no_ghost(self):
        page = Page("/ctl", DEV)
        with mock.patch.object(self.b.devices, "see", side_effect=OSError):
            await self.b.ctl_handler(page)
        self.assertNotIn(page, self.b.ctl_clients)
        self.assertNotIn(page, self.b.ctl_device)

    def test_editor_lists_the_window(self):
        self.b.devices.see(DEV, kind="pc")
        self.assertEqual([(d["id"], d["pc"]) for d in self.b.fields_msg("spiel")["devices"]], [(DEV, True)])
        self.assertEqual([(d["name"], d["main"]) for d in self.b.devices_info()["devices"]], [(DEV, False)])


@unittest.skipUnless(hub, "nur Windows")
class Browser(unittest.TestCase):
    def test_app_window_and_no_key_in_the_log(self):
        with mock.patch.object(pcview, "browser", return_value=r"C:\x\chrome.exe"), mock.patch.object(pcview.subprocess, "Popen") as run, \
                self.assertLogs("bridge") as logs:
            self.assertTrue(pcview.open_window("http://127.0.0.1:1/pc/login?k=GEHEIM"))
        self.assertIn("--app=http://127.0.0.1:1/pc/login?k=GEHEIM", run.call_args[0][0])
        self.assertNotIn("GEHEIM", " ".join(logs.output))

    def test_edge_gets_its_own_profile_and_the_map_script(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(pcview, "browser", return_value=r"C:\x\msedge.exe"), \
                mock.patch.object(pcview.subprocess, "Popen") as run:
            real = pcview.own_profile
            with mock.patch.object(pcview, "own_profile", lambda: real(tmp)):
                self.assertTrue(pcview.open_window("http://127.0.0.1:1/"))
                self.assertTrue(pcview.open_window("http://127.0.0.1:1/"))       # zweites Öffnen: Ordner ist schon da
            args, (ext,) = run.call_args[0][0], (Path(tmp) / "erweiterung").iterdir()        # gleicher Stand, gleicher Ordner
            self.assertIn(f"--load-extension={ext}", args)
            self.assertIn(f"--user-data-dir={Path(tmp) / 'profil'}", args)
            self.assertLessEqual({"--disable-features=msImplicitSignin", "--disable-sync"}, set(args))     # kein Konto, keine Passwörter
            manifest = json.loads((ext / "manifest.json").read_text(encoding="utf-8"))
            for f in [manifest["background"]["service_worker"]] + [f for c in manifest["content_scripts"] for f in c["js"]]:
                self.assertTrue((ext / f).is_file(), f)

    def test_a_changed_extension_gets_a_new_folder(self):
        """Sonst führt Edge das alte background.js aus seinem Zwischenspeicher aus."""
        with tempfile.TemporaryDirectory() as tmp:
            root, seen = Path(tmp) / "root", []
            for f in ("extension-map/background.js", "extension-map/_locales/de/messages.json", "android/res/raw/mapfollow.js"):
                (root / f).parent.mkdir(parents=True, exist_ok=True)
                (root / f).write_text("alt")
            seen.append(pcview.own_profile(tmp, root)[-1])
            self.assertEqual(pcview.own_profile(tmp, root)[-1], seen[0])
            for f in ("extension-map/background.js", "extension-map/_locales/de/messages.json", "android/res/raw/mapfollow.js"):
                (root / f).write_text("neu")
                seen.append(pcview.own_profile(tmp, root)[-1])
            self.assertEqual(len(set(seen)), 4)

    def test_window_opens_without_the_extension_too(self):
        with mock.patch.object(pcview, "browser", return_value=r"C:\x\msedge.exe"), mock.patch.object(pcview.shutil, "copytree", side_effect=PermissionError), \
                mock.patch.object(pcview.subprocess, "Popen") as run, self.assertLogs("bridge", "WARNING"):
            self.assertTrue(pcview.open_window("http://127.0.0.1:1/"))
        args = " ".join(run.call_args[0][0])
        self.assertIn("--user-data-dir=", args)                  # nie das Profil des Nutzers
        self.assertNotIn("--load-extension", args)

    def test_chrome_keeps_the_users_profile(self):
        with mock.patch.object(pcview, "browser", return_value=r"C:\x\chrome.exe"), mock.patch.object(pcview.subprocess, "Popen") as run:
            pcview.open_window("http://127.0.0.1:1/")
        self.assertFalse([a for a in run.call_args[0][0] if "user-data-dir" in a])

    def test_without_chrome_and_edge(self):
        with mock.patch.object(pcview, "browser", return_value=None):
            self.assertFalse(pcview.open_window("http://127.0.0.1:1/"))


if __name__ == "__main__":
    unittest.main()
