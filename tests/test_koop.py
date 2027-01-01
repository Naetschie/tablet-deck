"""Mit Freunden teilen, Seite des Hubs (bridge/koop.py), gegen den echten Koop-Server über 127.0.0.1. Discord und Browser sind nachgestellt."""
import asyncio
import json
import secrets
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from websockets.asyncio.server import serve

from bridge import i18n
from bridge import koop as K
from bridge.__main__ import Bridge
from tests import test_koop_server as srv

k = srv.k


class Person(K.Koop):
    """Ein Hub samt Ordner, config.json im Speicher und einem Browser, in dem gerade dieser Discord-Name angemeldet ist."""
    def __init__(self, case, name, on=True):
        tmp = tempfile.TemporaryDirectory()
        case.addCleanup(tmp.cleanup)
        self.root, self.case, self.discord, self.opened = Path(tmp.name), case, name, []
        super().__init__(tmp.name, {"koop": {"on": on, "server": case.http}}, self.write, self.browse, wait=(0.01, 0.02))
        self.loop = asyncio.get_running_loop()
        self.states = []
        self.on_change = self.changed

    def write(self, key, value):
        self.cfg.pop(key, None) if value is None else self.cfg.update({key: value})

    async def changed(self):
        self.states.append(self.info()["state"])

    def browse(self, url):                      # läuft in einem Thread wie der echte
        self.opened.append(url)
        if self.discord:
            self.loop.call_soon_threadsafe(self.confirm, url)

    def confirm(self, url):
        logins = self.case.server.logins
        one = logins.open.pop(urllib.parse.parse_qs(urllib.parse.urlsplit(url).query)["s"][0])
        one.done.set_result(self.case.store.sign_in(srv.discord(self.discord), self.discord, one.key))

    async def until(self, what):
        async with asyncio.timeout(5):
            while not what():
                await asyncio.sleep(0.005)


class Hub(srv.Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.http = f"http://127.0.0.1:{self.port}"
        self.server.logins = srv.d.Logins(self.http, "4711", "x", self.store.sign_in)
        self.tasks = []

    async def asyncTearDown(self):
        for t in self.tasks:
            t.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await super().asyncTearDown()

    def start(self, *a, **kw):
        p = Person(self, *a, **kw)
        self.tasks.append(asyncio.create_task(p.run()))
        return p

    async def person(self, name):
        p = self.start(name)
        await p.sign_in()
        await p.until(lambda: p.account)
        return p


class Online(Hub):
    async def test_refused_pc_leaves_no_device_behind(self):
        """Vierter PC: Seine Anmeldung darf keine echten Geräte verdrängen."""
        await self.person("Mika")
        devices = lambda: [r["id"] for r in self.store.all("SELECT id FROM devices ORDER BY id")]  # noqa: E731
        before = devices()
        with mock.patch.object(srv.k, "MAX_HERE", 1), mock.patch.object(srv.k, "MAX_DEVICES", len(before)):
            other = self.start("Mika")
            await other.switch(on=True, server=self.http)
            await other.sign_in()
            await other.until(lambda: other.why == "devices")
        self.assertEqual((devices(), other.keys()), (before, {}))

    async def test_sign_in_and_come_back(self):
        p = self.start("Mika")
        await p.until(lambda: p.info()["state"] == "out")
        await p.sign_in()
        await p.until(lambda: p.account)
        self.assertEqual((p.info()["state"], p.account["name"], p.account["limit"], len(p.opened)), ("online", "Mika", 3, 1))
        self.assertIn("login", p.states)
        key = p.keys()[self.http]
        for text in (json.dumps(p.info()), json.dumps(p.cfg)):
            self.assertNotIn(key, text)
        for ws in list(self.server.who):        # Verbindung reißt ab: von selbst wieder da, ohne Browser
            ws.transport.abort()
        await p.until(lambda: not p.account)
        await p.until(lambda: p.account)
        self.assertEqual(len(p.opened), 1)

    async def test_code_is_shown_while_waiting_and_cancel(self):
        p = self.start("")                      # niemand bestätigt
        await p.sign_in()
        await p.until(lambda: p.code)
        self.assertEqual((p.info()["state"], len(p.info()["code"])), ("login", 4))
        self.assertTrue(p.info()["url"].startswith(self.http + "/login?s="))
        first = p.url
        await p.sign_in()                       # noch einmal gedrückt: neue Anmeldung statt Abbruch
        await p.until(lambda: p.url and p.url != first)
        self.assertEqual(p.info()["state"], "login")
        await p.switch()                        # Abbrechen
        await p.until(lambda: p.info()["state"] == "out")
        self.assertEqual((p.keys(), p.info()["code"], p.info()["url"]), ({}, None, None))

    async def test_cancelled_or_failed_login_keeps_the_old_access(self):
        p = await self.person("Mika")
        key, p.discord = p.keys(), ""
        await p.sign_in()
        await p.until(lambda: p.code)
        one = next(iter(self.server.logins.open.values()))
        one.done.set_exception(srv.d.Failed("no"))
        await p.until(lambda: p.account)
        self.assertEqual((p.keys(), p.info()["state"], p.info()["why"]), (key, "online", K.WHY["login_no"]))        # und der Grund bleibt lesbar
        await p.switch()
        self.assertEqual(p.info()["why"], "")

    async def test_message_on_the_old_connection_does_not_swallow_the_click(self):
        p = await self.person("Mika")
        p.discord, wake = "", p.wake.set
        with mock.patch.object(p.wake, "set"):          # der Klick kommt an, die alte Verbindung lebt noch kurz
            await p.sign_in()
        n = len(p.states)
        self.server.changed({p.account["person"]})
        await p.until(lambda: len(p.states) > n)
        wake()
        await p.until(lambda: p.code)

    async def test_failed_login_says_why(self):
        p = self.start("")
        for why in ("no", "down", "blocked", "full"):
            await p.sign_in()
            await p.until(lambda: p.code)
            next(iter(self.server.logins.open.values())).done.set_exception(srv.d.Failed(why))
            await p.until(lambda: p.info()["state"] == "out")
            self.assertEqual(p.info()["why"], K.WHY["login_" + why])
        with mock.patch.object(srv.d, "LOGIN_S", 0.05):
            await p.sign_in()
            await p.until(lambda: p.why == "login_late")

    async def test_new_invite_uses_the_known_access(self):
        a, b = await self.person("A"), await self.person("Lena")
        made = await a.do("create", {"name": "Hardcore", "game": "conan-exiles"})
        b.account = None                        # verbindet sich gerade
        await b.do("join", {"invite": made["invite"]})
        await b.until(lambda: b.account and b.account["rounds"])
        self.assertEqual(len(b.opened), 1)      # kein zweites Mal zu Discord

    async def test_waiting_invite_is_forgotten_with_the_login(self):
        p = self.start("")
        await p.do("join", {"invite": f"{self.http}/#{self.invite}"})
        await p.until(lambda: p.code)
        next(iter(self.server.logins.open.values())).done.set_exception(srv.d.Failed("no"))
        await p.until(lambda: p.info()["state"] == "out")
        p.discord = "Lena"
        await p.sign_in()
        await p.until(lambda: p.account)
        await asyncio.sleep(0.05)
        self.assertEqual(p.account["rounds"], [])

    async def test_invite_survives_an_access_that_is_no_longer_valid(self):
        p = self.start("Lena")
        p.set_key(self.http, "x" * 40)          # kennt der Server nicht (mehr)
        await p.do("join", {"invite": f"{self.http}/#{self.invite}"})
        await p.until(lambda: p.info()["state"] == "stopped")
        await p.sign_in()
        await p.until(lambda: p.account and p.account["rounds"])

    async def test_disk_errors_are_told_and_lose_nothing(self):
        p = self.start("Mika")
        with mock.patch.object(K.os, "replace", side_effect=PermissionError), self.assertLogs("koop", "ERROR"):
            await p.sign_in()
            await p.until(lambda: p.info()["why"] and p.info()["state"] == "out")
        self.assertEqual((p.info()["why"], p.info()["state"], list(p.path.parent.iterdir())), (K.WHY["unsaved"], "out", []))
        await p.sign_in()
        await p.until(lambda: p.account)
        p.set_key("https://anderer.example", "x" * 40)
        with mock.patch.object(Path, "read_text", side_effect=PermissionError), self.assertLogs("koop", "ERROR"), self.assertRaises(OSError):
            p.set_key(self.http, None)
        self.assertEqual(len(p.keys()), 2)
        with mock.patch.object(p, "save", side_effect=PermissionError), self.assertLogs("koop", "WARNING"):       # config.json gesperrt: Einladung trotzdem da
            self.assertTrue((await p.do("create", {"name": "X", "game": "enshrouded"}))["invite"])
        with mock.patch.object(Path, "read_text", side_effect=PermissionError), self.assertLogs("koop", "ERROR") as logs:
            for ws in list(self.server.who):
                ws.transport.abort()
            await p.until(lambda: p.info()["why"] == K.WHY["unreadable"])
            await asyncio.sleep(0.1)
        self.assertEqual(len(logs.output), 1)   # nicht bei jedem Versuch
        await p.until(lambda: p.account)        # von selbst wieder da

    async def test_rounds(self):
        a, b = await self.person("A"), await self.person("B")
        made = await a.do("create", {"name": "Hardcore", "game": "conan-exiles", "t": "quatsch", "ref": 5})
        self.assertRegex(made["invite"], r"^http://127\.0\.0\.1:\d+/#[0-9a-f]+\.[\w-]+$")
        await a.until(lambda: len(a.account["rounds"]) == 2)
        rnd = next(r for r in a.account["rounds"] if r["name"] == "Hardcore")
        self.assertEqual((rnd["lead"], a.info()["active"]), (True, {"conan-exiles": rnd["id"]}))         # gleich ausgewählt
        await b.do("join", {"invite": "  " + made["invite"] + "\n"})
        await a.until(lambda: [len(r["players"]) for r in a.account["rounds"] if r["id"] == rnd["id"]] == [2])
        self.assertEqual(b.info()["active"], {"conan-exiles": rnd["id"]})
        for what, msg, why in (("delete", {"round": rnd["id"]}, "not_lead"), ("rename", {"round": rnd["id"], "name": "X"}, "not_lead"), ("join", {"invite": "x.y"}, "bad_invite")):
            with self.assertRaises(ValueError) as e:
                await b.do(what, msg)
            self.assertEqual(str(e.exception), K.WHY[why])
        await a.do("kick", {"round": rnd["id"], "person": b.account["person"]})
        await b.until(lambda: not b.account["rounds"])
        await b.until(lambda: b.info()["active"] == {})

    async def test_choose(self):
        a = await self.person("A")
        await a.choose("enshrouded", self.round)
        self.assertEqual(a.info()["active"], {"enshrouded": self.round})
        for game, rnd in (("enshrouded", "x"), ("conan-exiles", self.round), (None, self.round), ("enshrouded", ["x"])):
            with self.assertRaises(ValueError):
                await a.choose(game, rnd)
        await a.choose("enshrouded", None)
        self.assertEqual(a.info()["active"], {})

    async def test_an_invite_is_all_a_friend_needs(self):
        p = self.start("Mika", on=False)
        p.cfg.clear()                           # ganz neu: kein Server, nicht eingeschaltet
        p.again()
        await p.do("join", {"invite": f"{self.http}/#{self.invite}"})
        await p.until(lambda: p.account and p.account["rounds"])
        await p.until(lambda: p.info()["active"])
        self.assertEqual(p.info()["active"], {"enshrouded": self.round})
        q = self.start("Lena")
        await q.do("join", {"invite": f"{self.http}/#{self.invite[:-3]}abc"})
        await q.until(lambda: q.info()["why"])
        self.assertEqual((q.info()["why"], q.info()["state"]), (K.WHY["bad_invite"], "online"))
        with self.assertRaises(ValueError):
            await q.do("join", {"invite": "https://anderer.example/#" + self.invite})

    async def test_logout_and_forget(self):
        a = await self.person("Z")
        key = a.keys()[self.http]
        await a.do("logout", {})
        await a.until(lambda: a.info()["state"] == "out")
        self.assertEqual(a.keys(), {})
        with self.assertRaises(k.Refused):
            self.store.device(key)
        await a.sign_in()
        await a.until(lambda: a.account)
        await a.do("forget_me", {})
        await a.until(lambda: a.info()["state"] == "out")
        self.assertIsNone(self.store.one("SELECT 1 FROM persons WHERE name = 'Z'"))

    async def test_refused_access_stops_trying(self):
        p = await self.person("Mika")
        self.store.db.execute("DELETE FROM devices")
        for ws in list(self.server.who):
            ws.transport.abort()
        await p.until(lambda: p.info()["state"] == "stopped")
        self.assertEqual(p.info()["why"], K.WHY["denied"])
        with mock.patch.object(K, "connect", side_effect=AssertionError):
            await asyncio.sleep(0.1)
        self.assertEqual(p.why, "denied")

    async def test_same_key_twice_does_not_fight(self):
        p = await self.person("Mika")
        await (await self.hello(p.keys()[self.http])).until(lambda m: m["t"] == "account")
        await p.until(lambda: p.info()["state"] == "stopped")
        self.assertEqual(p.info()["why"], K.WHY["replaced"])

    async def test_switched_off_and_server_away(self):
        p = await self.person("Mika")
        await p.switch(on=False)
        await p.until(lambda: not self.server.who and p.info()["state"] == "off")
        with self.assertRaises(ValueError):
            await p.do("create", {"name": "X", "game": "x"})
        await p.switch(on=True, server="http://127.0.0.1:9")
        self.assertEqual(p.info()["state"], "out")
        await p.sign_in()
        await p.until(lambda: p.why == "offline" and not p.signing)
        self.assertEqual(p.info()["why"], K.WHY["offline"])

    async def test_server_is_not_trusted(self):
        async def evil(ws):
            m = json.loads(await ws.recv())
            if m["t"] == "login":
                await ws.send(json.dumps({"t": "login", "url": "https://boese.example/login?s=1", "code": "1234"}))
            for raw in ("kaputt", "[1]", '{"t":"account","rounds":5,"name":["x"]}',
                        json.dumps({"t": "account", "name": "a\nb\u202e" + "x" * 500, "limit": "3", "rounds": [
                            None, {"id": "../x"}, {"id": 5}, {"id": "ok", "name": 7, "players": [1, {"id": -1, "name": None, "on": 1, "age": "x"}]}, {"id": "ok2", "players": 3}]})):
                await ws.send(raw)
            await ws.wait_closed()
        async def pushy(ws):                    # richtige Adresse, aber hundertmal, und dazwischen Unsinn
            m = json.loads(await ws.recv())
            if m["t"] == "login":
                await ws.send("[" * 100000)
                for n in range(100):
                    await ws.send(json.dumps({"t": "login", "url": f"{base}/login?s={n}", "code": "1234"}))
                await ws.close(1001)
        async with serve(pushy, "127.0.0.1", 0) as s:
            base = f"http://127.0.0.1:{s.sockets[0].getsockname()[1]}"
            p = self.start("")
            await p.switch(server=base)
            await p.sign_in()
            await p.until(lambda: p.info()["state"] == "out")
            self.assertEqual((p.opened, p.info()["why"]), ([base + "/login?s=0"], K.WHY["offline"]))
            with mock.patch.object(K, "connect", side_effect=ZeroDivisionError), self.assertLogs("koop", "ERROR"):
                await p.sign_in()
                await p.until(lambda: p.info()["state"] == "out")
            self.assertEqual(p.info()["why"], K.WHY["broken"])
        async with serve(evil, "127.0.0.1", 0) as s:
            p = self.start("Mika")
            await p.switch(server=f"http://127.0.0.1:{s.sockets[0].getsockname()[1]}")
            with self.assertLogs("koop", "ERROR"):
                await p.sign_in()
                await p.until(lambda: p.info()["state"] == "out")
            self.assertEqual(p.info()["why"], K.WHY["strange"])
            self.assertEqual((p.opened, p.keys()), ([], {}))
            p.set_key(p.setting()["server"], secrets.token_urlsafe(24))
            p.again()
            await p.until(lambda: p.account and p.account["rounds"])
            self.assertEqual((p.account["name"], p.account["limit"]), ("ab" + "x" * 78, 0))
            self.assertEqual(p.account["rounds"], [{"id": "ok", "name": "", "game": "", "lead": False, "players": [{"id": 0, "name": "", "on": False, "age": 0}]},
                                                   {"id": "ok2", "name": "", "game": "", "lead": False, "players": []}])


class Parts(unittest.TestCase):
    def test_server_url(self):
        for text, want in (("koop.example", "https://koop.example"), (" https://Koop.Example:444/login?x#y ", "https://koop.example:444"), ("http://localhost:8770", "http://localhost:8770")):
            self.assertEqual(K.server_url(text), want)
        for bad in ("", None, 5, "http://koop.example", "ftp://x", "https://a:b@koop.example", "https://", "https://koop.example:x", "https://a b", "https://a..b", "https://" + "a" * 64, "javascript:alert(1)", "x" * 300):
            with self.subTest(bad=str(bad)[:30]), self.assertRaises(ValueError):
                K.server_url(bad)

    def test_invite(self):
        self.assertEqual(K.split_invite("https://koop.example/#ab12.x-y_z"), ("https://koop.example", "ab12.x-y_z"))
        self.assertEqual(K.split_invite("ab12.xyz"), (None, "ab12.xyz"))
        for bad in ("", None, "hallo", "https://koop.example/", "http://koop.example/#a.b", "https://koop.example/#a.b c", "a.b" * 200):
            with self.subTest(bad=str(bad)[:30]), self.assertRaises(ValueError):
                K.split_invite(bad)

    def test_broken_files_are_harmless(self):
        with tempfile.TemporaryDirectory() as d:
            for cfg in ({}, {"koop": 5}, {"koop": {"on": 1, "server": 7, "active": [1]}}, {"koop": {"active": {"x": 5}}}):
                self.assertEqual(K.Koop(d, cfg, None).setting(), {"on": False, "server": None, "active": {}, "lang": None})
            p = K.Koop(d, {}, None)
            p.set_key("https://a", "geheim")
            p.set_key("https://b", "geheim2")
            p.set_key("https://a", None)
            self.assertEqual(p.keys(), {"https://b": "geheim2"})
            self.assertEqual([f.name for f in p.path.parent.iterdir()], ["koop.json"])
            p.path.write_text("[kaputt", encoding="utf-8")
            with self.assertLogs("koop", "ERROR") as logs:
                self.assertEqual(p.keys(), {})
            self.assertNotIn("kaputt", str(logs.output))


class Editor(unittest.IsolatedAsyncioTestCase):
    async def test_messages(self):
        """Der Editor bekommt seinen Stand, das Tablet nichts davon."""
        sent = []

        async def send(raw):
            sent.append(json.loads(raw))
        ws, p = SimpleNamespace(send=send), K.Koop("nirgends", {}, lambda *_: None)
        b = SimpleNamespace(koop=p, editors=[ws], report=SimpleNamespace(crash=None, on=False))
        b.send_koop = lambda: Bridge.send_koop(b)
        was = i18n.lang()
        self.addCleanup(i18n.set_lang, was)
        i18n.set_lang("en")
        p.why = "denied"
        await Bridge.koop_edit(b, ws, "koop", {})
        self.assertEqual((sent[0]["t"], sent[0]["state"], sent[0]["why"]), ("koop", "off", "This PC is no longer signed in. Please sign in again."))
        for t, msg in (("koop_do", {"do": "quatsch"}), ("koop_do", {"do": "create"}), ("koop_set", {"server": "http://x.example"}), ("koop_active", {"game": 5, "round": "x"}), ("koop_login", {})):
            with self.subTest(t=t), self.assertRaises(ValueError) as e:
                await Bridge.koop_edit(b, ws, t, msg)
            self.assertNotEqual(i18n.tr(str(e.exception)), str(e.exception))
        with mock.patch.object(p, "do", return_value={"invite": "https://x/#a.b"}):
            await Bridge.koop_edit(b, ws, "koop_do", {"do": "invite"})
        self.assertEqual(sent[-2], {"t": "koop_done", "do": "invite", "invite": "https://x/#a.b"})


if __name__ == "__main__":
    unittest.main()
