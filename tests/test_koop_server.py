"""Koop-Server (server/koop_server.py): Beitritt, Abgleich, Streitfälle, Grenzen. Echte Verbindungen über 127.0.0.1."""
import asyncio
import base64
import contextlib
import io
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import koop_server as k  # noqa: E402


def icon(n=0, size=40):
    return base64.b64encode(b"\xff\xd8\xff" + bytes([n]) * size + b"\xff\xd9").decode()


class Hub:
    """So benimmt sich ein Hub: Alles Empfangene landet in den Listen, ask() wartet auf die Antwort mit derselben Nummer."""
    def __init__(self, ws):
        self.ws, self.n, self.rev, self.epoch = ws, 0, 0, None
        self.things, self.boxes, self.votes, self.players, self.welcome = {}, {}, {}, {}, None

    def take(self, m):
        if m["t"] == "welcome":
            self.welcome = m
        elif m["t"] in ("state", "ready"):
            self.rev, self.epoch = max(self.rev, m["rev"]), m.get("epoch", self.epoch)
            self.things.update({x["id"]: x for x in m.get("things", [])})
            self.boxes.update({x["key"]: x for x in m.get("boxes", [])})
            self.votes.update({(x["thing"], x["player"], x["lang"]): x for x in m.get("votes", [])})
            if "players" in m:
                self.players = {x["name"]: x for x in m["players"]}
        return m

    async def until(self, done):
        while True:
            m = self.take(json.loads(await asyncio.wait_for(self.ws.recv(), 5)))
            if done(m):
                return m

    async def ask(self, t, **msg):
        self.n += 1
        await self.ws.send(json.dumps({"t": t, "ref": self.n, **msg}))
        return await self.until(lambda m: m.get("ref") == self.n)

    async def thing(self, n):
        return (await self.ask("thing", icon=icon(n), seen=max([x["rev"] for x in self.things.values()], default=0)))["id"]


class Koop(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "koop.db")
        self.store = k.Store(self.path)
        self.addCleanup(self.store.db.close)
        self.round, self.secret = self.store.create("Unsere Welt", "enshrouded")
        p = mock.patch.object(k, "DENY_S", 0)
        p.start()
        self.addCleanup(p.stop)
        self.server, listening = k.listen(self.store, "127.0.0.1", 0)
        self.listening = await listening
        self.port = self.listening.sockets[0].getsockname()[1]
        self.open = []

    async def asyncTearDown(self):
        for ws in self.open:
            await ws.close()
        self.listening.close()
        await self.listening.wait_closed()

    async def dial(self, **kw):
        ws = await connect(f"ws://127.0.0.1:{self.port}", **kw)
        self.open.append(ws)
        return ws

    async def hub(self, name="A", lang="en", wait=True, **msg):
        h = Hub(await self.dial())
        h.key = msg.pop("key", None) or secrets.token_urlsafe(24)
        await h.ws.send(json.dumps({"t": "hello", "v": 1, "round": self.round, "name": name, "lang": lang, "key": h.key, **(msg or {"secret": self.secret})}))
        if wait:
            await h.until(lambda m: m["t"] == "state" and "players" in m)
        return h

    async def why(self, h):
        m = await h.until(lambda m: m["t"] == "error")
        with self.assertRaises(ConnectionClosed):
            await asyncio.wait_for(h.ws.recv(), 5)
        return m["why"]

    async def test_box_reaches_others(self):
        a, b = await self.hub("A"), await self.hub("B", "de")
        t = await a.thing(1)
        self.assertEqual((await a.ask("box", key="storage", title="STORAGE 1", cells=[[1, 0, t, 5], [0, 0, t, None]], age=60000))["t"], "ok")
        await b.until(lambda m: "boxes" in m)
        box = b.boxes["storage"]
        self.assertEqual((box["title"], box["cells"], box["by"], box["gone"]), ("STORAGE 1", [[0, 0, t, None], [1, 0, t, 5]], "A", False))
        self.assertTrue(60000 <= box["age"] < 65000)
        self.assertEqual(b.things[t]["icon"], icon(1))
        self.assertEqual({n: p["on"] for n, p in b.players.items()}, {"A": True, "B": True})

    async def test_newest_reading_wins_not_the_last_to_arrive(self):
        a, b = await self.hub("A"), await self.hub("B")
        await a.ask("box", key="x", title="X", cells=[], age=1000)
        self.assertEqual((await b.ask("box", key="x", title="ALT", cells=[], age=3600_000))["t"], "old")
        self.assertEqual((await b.ask("drop", key="x", age=3600_000))["t"], "old")
        c = await self.hub("C")
        self.assertEqual((c.boxes["x"]["title"], c.boxes["x"]["by"], c.boxes["x"]["gone"]), ("X", "A", False))

    async def test_drop_and_return(self):
        a = await self.hub()
        t = await a.thing(1)
        await a.ask("box", key="x", title="X", cells=[[0, 0, t, 1]], age=5000)
        await a.ask("drop", key="x", age=1000)
        self.assertEqual((a.boxes["x"]["gone"], a.boxes["x"]["cells"]), (True, []))
        await a.ask("box", key="x", title="X", cells=[[0, 0, t, 2]], age=0)
        self.assertFalse(a.boxes["x"]["gone"])
        past = (await a.ask("history", key="x"))["boxes"]
        self.assertEqual([(p["gone"], p["cells"]) for p in past], [(True, []), (False, [[0, 0, t, 1]])])
        self.assertEqual((await a.ask("drop", key="nie", age=0))["why"], "bad_key")

    async def test_history_is_short_and_skips_repeats(self):
        a = await self.hub()
        t = await a.thing(1)
        for n in range(15):
            for _ in range(2):
                await a.ask("box", key="x", title="X", cells=[[0, 0, t, n]], age=0)
        past = (await a.ask("history", key="x"))["boxes"]
        self.assertEqual([p["cells"][0][3] for p in past], list(range(13, 3, -1)))

    async def test_same_thing_from_two_hubs(self):
        a, b = await self.hub("A"), await self.hub("B")
        first = await a.thing(1)
        late = await b.ask("thing", icon=icon(1), seen=0)           # b wusste davon noch nichts
        self.assertEqual((late["t"], [x["id"] for x in late["things"]]), ("stale", [first]))
        self.assertEqual(await b.thing(2), first + 1)               # jetzt schon

    async def test_same_never_goes_round(self):
        a = await self.hub()
        x, y, z = [await a.thing(n) for n in (1, 2, 3)]
        await a.ask("same", a=y, b=z)
        await a.ask("same", a=z, b=x)
        await a.ask("same", a=x, b=z)
        self.assertEqual([a.things[i].get("same") for i in (x, y, z)], [None, x, y])
        self.assertEqual((await a.ask("same", a=x, b=99))["why"], "bad_thing")

    async def test_votes(self):
        a, b = await self.hub("A"), await self.hub("B", "de")
        t = await a.thing(1)
        await a.ask("vote", thing=t, name="Twigs")
        await b.until(lambda m: "votes" in m)
        await b.ask("vote", thing=t, name="Äste", hand=True)
        self.assertEqual((await b.ask("vote", thing=t, name="Aste"))["t"], "old")       # verlesen, von Hand gilt
        await b.ask("vote", thing=t, name="Zweige", hand=True)
        self.assertEqual({(v["lang"], v["name"], v["hand"]) for v in b.votes.values()}, {("en", "Twigs", False), ("de", "Zweige", True)})

    async def test_only_news_after_a_break(self):
        a = await self.hub("A")
        await a.ask("box", key="x", title="X", cells=[], age=0)
        await a.ws.close()
        me = {"player": a.welcome["player"], "key": a.key, "epoch": a.epoch}
        b = await self.hub("B")
        await b.ask("box", key="y", title="Y", cells=[], age=0)
        again = await self.hub("A", since=a.rev, **me)
        self.assertEqual((set(again.boxes), again.welcome["full"], again.rev), ({"y"}, False, b.rev))
        await again.ws.close()
        ahead = await self.hub("A", since=10 ** 6, **me)            # der Server kommt aus einer Sicherung
        self.assertEqual((set(ahead.boxes), ahead.welcome["full"], ahead.rev), ({"x", "y"}, True, b.rev))
        await ahead.ws.close()
        self.server.epoch = "neu"                                   # Server neu gestartet, vielleicht mit einer Sicherung
        self.assertTrue((await self.hub("A", since=b.rev, **me)).welcome["full"])

    async def test_many_things_arrive_in_parts(self):
        with self.store:
            for i in range(1, 601):
                self.store.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, ?, ?, ?)", (self.round, i, b"\xff" * k.MAX_ICON, self.store.bump(self.round)))
        a = await self.hub()
        self.assertEqual((len(a.things), a.rev), (600, 600))

    async def test_wrong_keys(self):
        a = await self.hub("A")
        pid, good = a.welcome["player"], secrets.token_urlsafe(24)
        for msg, why in (({"secret": "falsch"}, "denied"), ({"secret": ""}, "bad_secret"), ({"player": pid, "key": good}, "denied"), ({"player": pid + 1, "key": a.key}, "denied"),
                         ({"since": 0}, "bad_player"), ({"player": pid, "key": self.secret}, "denied"), ({"secret": self.secret, "key": "kurz"}, "bad_key"),
                         ({"secret": self.secret, "lang": "xx1"}, "bad_lang"), ({"secret": self.secret, "lang": "DE"}, "bad_lang")):
            with self.subTest(msg=msg):
                self.assertEqual(await self.why(await self.hub("Z", wait=False, **msg)), why)
        other, _ = self.store.create("Andere", "conan-exiles")
        for rnd in (other, "gibtsnicht"):
            self.assertEqual(await self.why(await self.hub("A", wait=False, player=pid, key=a.key, round=rnd)), "denied")
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM players")["n"], 1)
        self.assertEqual(await self.why(await self.hub("a", wait=False)), "name_taken")

    async def test_joining_twice_is_one_player(self):
        a = await self.hub("A")                                     # die Antwort ging verloren, der Hub weiß nichts von seiner Nummer
        again = await self.hub("A", key=a.key, secret=self.secret)
        self.assertEqual((again.welcome["player"], len(again.players)), (a.welcome["player"], 1))
        with self.assertRaises(ConnectionClosed) as e:              # und je Spieler gibt es nur eine Verbindung
            await a.until(lambda m: False)
        self.assertEqual(e.exception.rcvd.code, k.REPLACED)
        self.assertEqual((await again.ask("history", key="x"))["t"], "history")

    async def test_other_language_replaces_the_votes(self):
        a = await self.hub("A")
        t = await a.thing(1)
        await a.ask("vote", thing=t, name="Twigs", hand=True)
        b = await self.hub("A", "de", key=a.key, player=a.welcome["player"])
        self.assertEqual(self.store.all("SELECT * FROM votes"), [])
        await b.ask("vote", thing=t, name="Äste")
        self.assertEqual([(v["lang"], v["name"]) for v in self.store.all("SELECT * FROM votes")], [("de", "Äste")])

    async def test_a_hub_that_does_not_read_costs_no_memory(self):
        with self.store:
            for i in range(1, 41):
                self.store.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, ?, ?, ?)", (self.round, i, os.urandom(k.MAX_ICON), self.store.bump(self.round)))
        a = await self.hub("A")
        ws = next(iter(self.server.rooms[self.round]))
        a.ws.transport.pause_reading()
        self.addCleanup(a.ws.transport.abort)
        for _ in range(200):                                        # je Antwort rund 550 KB, zusammen über 100 MB
            await a.ws.send(json.dumps({"t": "thing", "icon": icon(1), "seen": 0}))
        most = 0
        for _ in range(50):
            await asyncio.sleep(0.01)
            most = max(most, ws.transport.get_write_buffer_size())
        self.assertLess(most, 2 * 1024 * 1024)
        behind = ws.transport.get_write_buffer_size()
        self.assertTrue(100_000 < behind < 2 * 1024 * 1024, behind)
        with mock.patch.object(k, "MAX_BEHIND", behind - 1):        # und die anderen warten nicht auf ihn
            b = await self.hub("B")
            await b.ask("box", key="x", title="X", cells=[], age=0)
            while b.players["A"]["on"]:                             # die Nachricht kann schon mit der vorigen Antwort gekommen sein
                await b.until(lambda m: "players" in m)
        a.ws.transport.abort()                                      # sonst wartet das Schließen auf ihn

    async def stuck(self, name="A", **msg):
        """Ein Hub, der viel anfordert und nichts abholt. -> (Hub, seine Verbindung auf der Seite des Servers)"""
        if not self.store.one("SELECT 1 FROM things"):
            with self.store:
                for i in range(1, 41):
                    self.store.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, ?, ?, ?)", (self.round, i, os.urandom(k.MAX_ICON), self.store.bump(self.round)))
        a = await self.hub(name, **msg)
        self.addCleanup(a.ws.transport.abort)
        ws = self.server.live[a.welcome["player"]]
        a.ws.transport.pause_reading()
        for _ in range(30):
            await a.ws.send(json.dumps({"t": "thing", "icon": icon(1), "seen": 0}))
        while not ws.transport.get_write_buffer_size():
            await asyncio.sleep(0.01)
        return a, ws

    async def gone(self, *there):
        async with asyncio.timeout(3):
            while any(ws in self.listening.all_connections for ws in there):
                await asyncio.sleep(0.01)

    async def test_replaced_hub_that_does_not_read_is_cut_off(self):
        with mock.patch.object(k, "CLOSE_S", 0.1):
            a, first = await self.stuck()
            b, second = await self.stuck(key=a.key, player=a.welcome["player"])
            await self.gone(first)
            c = await self.hub("A", key=a.key, player=a.welcome["player"])
            await self.gone(second)
            self.assertEqual((len(self.server.rooms[self.round]), (await c.ask("history", key="x"))["t"]), (1, "history"))
        for h in (a, b):
            h.ws.transport.abort()

    async def test_hub_that_never_reads_is_cut_off(self):
        with mock.patch.object(k, "SEND_S", 0.2):
            a, ws = await self.stuck()
            await self.gone(ws)
        self.assertEqual((self.server.live, self.server.rooms), ({}, {}))
        a.ws.transport.abort()

    async def test_shutdown_does_not_wait_for_it(self):
        with mock.patch.object(k, "CLOSE_S", 0.2):
            a, _ = await self.stuck()
            async with asyncio.timeout(3):
                await k.end(self.listening)
        self.assertTrue(all(ws.transport.is_closing() for ws in self.listening.all_connections))
        a.ws.transport.abort()

    async def test_replaced_connection_writes_nothing_more(self):
        a = await self.hub("A")
        t = await a.thing(1)
        with mock.patch.object(self.server, "close"):               # die alte Verbindung ist noch offen
            b = await self.hub("A", "de", key=a.key, player=a.welcome["player"])
            await a.ws.send(json.dumps({"t": "vote", "thing": t, "name": "Twigs", "hand": True}))
            with self.assertRaises(ConnectionClosed) as e:
                await a.until(lambda m: False)
        self.assertEqual(e.exception.rcvd.code, k.REPLACED)
        await b.ask("vote", thing=t, name="Äste")
        self.assertEqual([(v["lang"], v["name"]) for v in self.store.all("SELECT * FROM votes")], [("de", "Äste")])

    async def test_replaced_during_the_first_sync(self):
        await (await self.hub("A")).thing(1)
        real = k.Store.since

        def slow(store, rnd, rev, last):
            for part in real(store, rnd, rev, last):
                yield part
                self.server.live = dict.fromkeys(self.server.live)  # derselbe Spieler hat sich gerade woanders angemeldet
        with mock.patch.object(k.Store, "since", slow):
            b, got = await self.hub("B", wait=False), []
            with self.assertRaises(ConnectionClosed):
                await b.until(lambda m: got.append(m["t"]))
        self.assertEqual((got, len(self.server.rooms[self.round])), (["welcome", "state"], 1))

    async def test_box_pushed_out_during_the_first_sync(self):
        a = await self.hub("A")
        for key in "xy":
            await a.ask("box", key=key, title=key, cells=[], age=0)
        real, once = k.Store.since, []

        def slow(store, rnd, rev, last):
            for part in real(store, rnd, rev, last):
                yield part
                if not once:                                        # x ging gerade hinaus
                    once.append(1)
                    store.add_drop(rnd, {"name": "A"}, {"key": "x", "age": 0})
                    store.add_box(rnd, {"name": "A"}, {"key": "z", "title": "Z", "cells": [], "age": 0})
        with mock.patch.object(k.Store, "since", slow), mock.patch.object(k, "MAX_BOXES", 2):
            b = await self.hub("B", wait=False)
            with self.assertRaises(ConnectionClosed) as e:
                await b.until(lambda m: m["t"] == "ready")
        self.assertEqual(e.exception.rcvd.code, 1012)
        self.assertEqual(set((await self.hub("B", key=b.key, player=b.welcome["player"])).boxes), {"y", "z"})

    async def test_changes_during_the_first_sync_arrive(self):
        a = await self.hub("A")
        for n in range(3):
            await a.thing(n)
        real = k.Store.since

        def slow(store, rnd, rev, last):
            for i, part in enumerate(real(store, rnd, rev, last)):
                if not i and not store.one("SELECT 1 FROM boxes"):  # jemand ist mittendrin schneller
                    store.add_box(rnd, {"name": "A"}, {"key": "x", "title": "X", "cells": [], "age": 0})
                yield part
        with mock.patch.object(k.Store, "since", slow):
            b = await self.hub("B")
        self.assertEqual((len(b.things), set(b.boxes), b.rev), (3, {"x"}, self.server.rev(self.round)))

    async def test_rounds_stay_apart(self):
        a = await self.hub("A")
        await a.ask("box", key="x", title="X", cells=[], age=0)
        mine, secret = self.round, None
        self.round, secret = self.store.create("Andere", "enshrouded")
        b = await self.hub("A", secret=secret)
        self.assertEqual((b.boxes, list(b.players)), ({}, ["A"]))
        await b.ask("box", key="y", title="Y", cells=[], age=0)
        await a.ask("history", key="x")
        self.assertEqual(set(a.boxes), {"x"})
        self.assertNotEqual(mine, self.round)

    async def test_nothing_secret_is_stored_or_logged(self):
        with self.assertLogs("koop", "INFO") as logs:
            a = await self.hub("Stefanie")
            await (await self.hub("B", wait=False, secret="falschesgeheimnis")).until(lambda m: m["t"] == "error")
        raw = b"".join(Path(p).read_bytes() for p in (self.path, self.path + "-wal") if os.path.exists(p))
        for s in (self.secret, a.key, "falschesgeheimnis"):
            self.assertNotIn(s.encode(), raw)
            self.assertNotIn(s, str(logs.output))
        self.assertNotIn("Stefanie", str(logs.output))
        self.assertNotIn("127.0.0.1", str(logs.output))

    async def test_bad_messages_change_nothing(self):
        a = await self.hub()
        t = await a.thing(1)
        rev = a.rev
        ok = {"key": "x", "title": "X", "cells": [[0, 0, t, 1]], "age": 0}
        bad = [{**ok, **c} for c in ({"key": ""}, {"key": "x" * 81}, {"title": 5}, {"title": "a\nb"}, {"title": "\ud800"}, {"cells": None}, {"cells": [[0, 0, t]]},
               {"cells": [[0, 0, 99, 1]]}, {"cells": [[0, 0, t, -1]]}, {"cells": [[0, 0, t, True]]}, {"cells": [[0, 0, t, 1.5]]}, {"cells": [[0, 0, t, 10 ** 30]]},
               {"cells": [[0, 0, t, 1], [0, 0, t, 2]]}, {"cells": [["a", 0, t, 1]]}, {"cells": [[0, 0, t, 1]] * 401}, {"age": -1}, {"age": 10 ** 12}, {"age": "1"})]
        for m in bad:
            with self.subTest(m=str(m)[:80]):
                self.assertEqual((await a.ask("box", **m))["t"], "error")
        png = base64.b64encode(b"\x89PNG" + bytes(20)).decode()
        for i in (None, "", "kein base64!", png, icon(1, k.MAX_ICON + 1), icon(1) + "\n"):
            with self.subTest(icon=str(i)[:20]):
                self.assertEqual((await a.ask("thing", icon=i, seen=rev))["why"], "bad_icon")
        for t_ in ("hello", "gibtsnicht", "__init__"):
            self.assertEqual((await a.ask(t_))["why"], "bad_message")
        for raw in ("", "[]", "{", "null", "[" * 50000, b"\x00", '{"t":["box"]}'):
            await a.ws.send(raw)
            self.assertEqual((await a.until(lambda m: m["t"] == "error"))["why"], "bad_message")
        self.assertEqual(self.store.one("SELECT rev FROM rounds")["rev"], rev)
        self.assertEqual((await a.ask("box", **ok))["t"], "ok")

    async def test_too_big_or_too_fast_ends_the_connection(self):
        a = await self.hub("A")
        await a.ws.send("x" * (k.MAX_MSG + 1))
        with self.assertRaises(ConnectionClosed):
            await a.until(lambda m: False)
        with mock.patch.object(k, "BURST", 5), mock.patch.object(k, "PER_S", 0):
            b = await self.hub("B")
            for _ in range(5):
                await b.ask("history", key="x")
            with self.assertRaises(ConnectionClosed):
                await b.ask("history", key="x")

    async def test_removed_player_is_cut_off(self):
        a, b = await self.hub("A"), await self.hub("B")
        t = await a.thing(1)
        await a.ask("vote", thing=t, name="Twigs")
        with contextlib.closing(k.Store(self.path)) as other:                   # wie der Befehl: eine zweite Verbindung zur Datei
            self.assertTrue(other.remove(a.welcome["player"]))
        self.assertEqual((await a.ask("box", key="x", title="X", cells=[], age=0))["why"], "denied")
        with mock.patch.object(k, "GONE_S", 0.01):
            watch = asyncio.create_task(self.server.watch())
            await b.until(lambda m: "players" in m and len(m["players"]) == 1)
            watch.cancel()
        self.assertEqual(self.store.all("SELECT * FROM votes"), [])
        h = await self.hub("A", wait=False, player=a.welcome["player"], key=a.key)
        self.assertEqual(await self.why(h), "denied")

    async def test_limits(self):
        with mock.patch.multiple(k, MAX_THINGS=1, MAX_BOXES=2, MAX_PLAYERS=1):
            a = await self.hub("A")
            await a.thing(1)
            self.assertEqual((await a.ask("thing", icon=icon(2), seen=a.rev))["why"], "too_many")
            for key in "xy":
                await a.ask("box", key=key, title=key, cells=[], age=0)
            self.assertEqual((await a.ask("box", key="z", title="Z", cells=[], age=0))["why"], "too_many")
            await a.ask("drop", key="x", age=0)
            self.assertEqual((await a.ask("box", key="z", title="Z", cells=[], age=0))["t"], "ok")       # eine gelöschte macht Platz
            self.assertEqual({b["key"] for b in self.store.all("SELECT key FROM boxes")}, {"y", "z"})
            late = await self.hub("A", key=a.key, player=a.welcome["player"], epoch=a.epoch, since=3)      # kennt x noch
            self.assertEqual((late.welcome["full"], set(late.boxes)), (True, {"y", "z"}))
            self.assertEqual(await self.why(await self.hub("B", wait=False)), "full")

    async def test_full_disk_loses_nothing_and_recovers(self):
        a = await self.hub()
        t = await a.thing(1)
        await a.ask("box", key="x", title="X", cells=[[0, 0, t, 1]], age=0)
        before = [tuple(r) for table in ("rounds", "boxes", "history") for r in self.store.all(f"SELECT * FROM {table}")]
        with mock.patch.object(k.Store, "bump", side_effect=sqlite3.OperationalError("disk full")), self.assertLogs("koop", "ERROR"):
            # Der alte Stand steht da schon im Verlauf, alles muss zurück
            self.assertEqual((await a.ask("box", key="x", title="X", cells=[], age=0))["why"], "storage")
        self.assertEqual([tuple(r) for table in ("rounds", "boxes", "history") for r in self.store.all(f"SELECT * FROM {table}")], before)
        self.assertEqual((await a.ask("box", key="x", title="X", cells=[], age=0))["t"], "ok")

    async def test_unexpected_error_is_logged(self):
        a = await self.hub()
        with mock.patch.object(k.Store, "get_history", side_effect=ZeroDivisionError) as broken, self.assertLogs("koop", "ERROR") as logs, \
                mock.patch.dict(k.Server.DO, history=broken):
            with self.assertRaises(ConnectionClosed) as e:
                await a.ask("history", key="x")
        self.assertEqual(e.exception.rcvd.code, 1011)
        self.assertIn("ZeroDivisionError", str(logs.output))

    async def test_first_message_browser_and_health(self):
        h = Hub(await self.dial())
        await h.ws.send('{"t":"box"}')
        self.assertEqual(await self.why(h), "hello_first")
        h = Hub(await self.dial())
        await h.ws.send('{"t":"hello","v":99}')
        self.assertEqual(await self.why(h), "version")
        with mock.patch.object(k, "HELLO_S", 0.01), self.assertRaises(ConnectionClosed):
            await (await self.dial()).recv()
        with self.assertRaises(InvalidStatus):
            await self.dial(origin="https://example.org")
        r, w = await asyncio.open_connection("127.0.0.1", self.port)
        w.write(b"GET /health HTTP/1.1\r\nHost: x\r\n\r\n")
        self.assertIn(b"200 OK", await r.readline())
        w.close()

    async def test_silent_connections_keep_nobody_out(self):
        with mock.patch.object(k, "MAX_WAITING", 3):
            silent = [await self.dial() for _ in range(8)]
            a = await self.hub("A")
            self.assertEqual((await a.ask("history", key="x"))["t"], "history")
            self.assertLessEqual(len(self.server.waiting), 3)
            with self.assertRaises(ConnectionClosed):
                await asyncio.wait_for(silent[0].recv(), 2)


class Commands(unittest.TestCase):
    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, KOOP_URL="wss://koop.example/"):
            code = k.command(["--db", self.path, *args])
        return code, out.getvalue()

    def test_commands(self):
        with tempfile.TemporaryDirectory() as d:
            self.path = os.path.join(d, "k.db")
            code, out = self.run_it("neu", "Unsere Welt", "--spiel", "enshrouded")
            self.assertRegex(out, r"wss://koop\.example/#[0-9a-f]{12}\.[\w-]{32}\n")
            rnd = out.split("#")[1].split(".")[0]
            new = self.run_it("einladung", rnd)
            self.assertEqual(new[0], 0)
            self.assertNotEqual(new[1].strip(), out.split("\n")[1])
            self.assertIn("Unsere Welt (enshrouded): 0 Kisten, 0 Dinge", self.run_it("liste")[1])
            self.assertEqual((self.run_it("einladung", "x")[0], self.run_it("raus", "7")[0]), (1, 1))


if __name__ == "__main__":
    unittest.main()
