"""Koop-Server (server/koop_server.py): Personen, Runden, Abgleich, Streitfälle, Grenzen. Echte Verbindungen über 127.0.0.1, Discord ist nachgestellt."""
import asyncio
import base64
import contextlib
import hashlib
import http.server
import io
import json
import os
import secrets
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.parse
import urllib.request
import zlib
from pathlib import Path
from unittest import mock

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidStatus

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "server"))
import discord_login as d  # noqa: E402
import koop_server as k  # noqa: E402


def icon(n=0, size=40):
    return base64.b64encode(b"\xff\xd8\xff" + bytes([n]) * size + b"\xff\xd9").decode()


class Hub:
    """So benimmt sich ein Hub: Alles Empfangene landet in den Listen, ask() wartet auf die Antwort mit derselben Nummer."""
    def __init__(self, ws):
        self.ws, self.n, self.rev, self.epoch = ws, 0, 0, None
        self.things, self.boxes, self.votes, self.players, self.welcome = {}, {}, {}, {}, None
        self.pins, self.bags = {}, {}

    def take(self, m):
        if m["t"] == "welcome":
            self.welcome = m
        elif m["t"] == "account":
            self.account = m
        elif m["t"] in ("state", "ready"):
            self.rev, self.epoch = max(self.rev, m["rev"]), m.get("epoch", self.epoch)
            self.things.update({x["id"]: x for x in m.get("things", [])})
            self.boxes.update({x["key"]: x for x in m.get("boxes", [])})
            self.votes.update({(x["thing"], x["player"], x["lang"]): x for x in m.get("votes", [])})
            self.pins.update({x["key"]: x for x in m.get("pins", [])})
            self.bags.update({x["by"]: x for x in m.get("bags", [])})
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


def discord(name):
    return str(10 ** 6 + zlib.crc32(name.encode()))


class Base(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = os.path.join(tmp.name, "koop.db")
        self.store = k.Store(self.path)
        self.addCleanup(self.store.db.close)
        self.round, self.invite = self.new_round("A", "Unsere Welt")
        p = mock.patch.multiple(k, DENY_S=0, TELL_S=0)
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

    def new_round(self, lead, name, game="enshrouded"):
        me = self.store.sign_in(discord(lead), lead, secrets.token_urlsafe(24))
        with self.store:
            answer, _ = self.store.create(me, {"name": name, "game": game})
        return answer["round"], answer["invite"]

    async def dial(self, **kw):
        ws = await connect(f"ws://127.0.0.1:{self.port}", **kw)
        self.open.append(ws)
        return ws

    async def hello(self, key):
        h = Hub(await self.dial())
        h.key = key
        await h.ws.send(json.dumps({"t": "hello", "v": 1, "key": key}))
        return h

    async def hub(self, name="A", lang="en", key=None, enter=True, **msg):
        """Angemeldeter Hub dieser Person, in der Runde des Tests. key: dasselbe Gerät noch einmal."""
        if not key:
            self.store.sign_in(discord(name), name, key := secrets.token_urlsafe(24))
        h = await self.hello(key)
        await h.until(lambda m: m["t"] == "account")
        h.person = h.account["person"]
        if enter:
            if self.round not in [r["id"] for r in h.account["rounds"]]:
                self.assertEqual((await h.ask("join", invite=self.invite))["t"], "ok")
            self.assertEqual((await h.ask("enter", round=self.round, lang=lang, **msg))["t"], "ok")
        return h

    async def entering(self, h, **msg):
        """enter schicken, ohne auf etwas zu warten."""
        await h.ws.send(json.dumps({"t": "enter", "round": self.round, "lang": "en", **msg}))
        return h

    async def why(self, h):
        m = await h.until(lambda m: m["t"] == "error")
        with self.assertRaises(ConnectionClosed):
            await asyncio.wait_for(h.ws.recv(), 5)
        return m["why"]

    async def gone(self, *there):
        async with asyncio.timeout(3):
            while any(ws in self.listening.all_connections for ws in there):
                await asyncio.sleep(0.01)

    async def off(self, h, name):
        """Warten, bis dieser Mitspieler bei h als offline ankommt."""
        while h.players.get(name, {"on": True})["on"]:
            await h.until(lambda m: "players" in m)


class Koop(Base):
    async def test_box_reaches_others(self):
        a, b = await self.hub("A"), await self.hub("B", "de")
        t = await a.thing(1)
        self.assertEqual((await a.ask("box", key="storage", title="STORAGE 1", cells=[[1, 0, t, 5], [0, 0, t, None]], age=60000))["t"], "ok")
        await b.until(lambda m: "boxes" in m)
        box = b.boxes["storage"]
        self.assertEqual((box["title"], box["cells"], box["by"], box["gone"]), ("STORAGE 1", [[0, 0, t, None], [1, 0, t, 5]], a.person, False))
        self.assertTrue(60000 <= box["age"] < 65000)
        self.assertEqual(b.things[t]["icon"], icon(1))
        self.assertEqual({n: p["on"] for n, p in b.players.items()}, {"A": True, "B": True})

    async def test_newest_reading_wins_not_the_last_to_arrive(self):
        a, b = await self.hub("A"), await self.hub("B")
        await a.ask("box", key="x", title="X", cells=[], age=1000)
        self.assertEqual((await b.ask("box", key="x", title="ALT", cells=[], age=3600_000))["t"], "old")
        self.assertEqual((await b.ask("drop", key="x", age=3600_000))["t"], "old")
        c = await self.hub("C")
        self.assertEqual((c.boxes["x"]["title"], c.boxes["x"]["by"], c.boxes["x"]["gone"]), ("X", a.person, False))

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

    PLACE = {"map": "/conan-exiles/maps/exiled-lands", "lng": -0.5, "lat": 0.25}

    async def test_pins_reach_others_and_belong_to_their_author(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.assertEqual(a.welcome["can"], ["pins", "bags"])
        pin = {"key": "stelle-0001", "label": "Eisen", "text": "hinter dem\nWasserfall", **self.PLACE}
        self.assertEqual((await b.ask("pin", **pin))["t"], "ok")
        await a.until(lambda m: a.pins)
        self.assertEqual({k: a.pins["stelle-0001"][k] for k in pin}, pin)
        self.assertEqual((await a.ask("pin", **{**pin, "text": "meins"}))["why"], "not_yours")
        rev = self.store.one("SELECT rev FROM rounds")["rev"]
        self.assertEqual((await b.ask("pin", **pin))["t"], "ok")
        self.assertEqual(self.store.one("SELECT rev FROM rounds")["rev"], rev)                   # nichts Neues
        c = await self.hub("C")
        self.assertIn("stelle-0001", c.pins)
        self.assertEqual((await c.ask("unpin", key="stelle-0001"))["why"], "not_yours")
        self.assertEqual((await a.ask("unpin", key="stelle-0001"))["t"], "ok")                   # A leitet die Runde
        await b.until(lambda m: b.pins["stelle-0001"]["gone"])
        self.assertNotIn("text", b.pins["stelle-0001"])
        self.assertEqual(self.store.one("SELECT text FROM pins")["text"], "")

    async def test_bad_pins_and_a_full_list(self):
        a = await self.hub("A")
        pin = {"key": "stelle-0001", "label": "Eisen", **self.PLACE}
        for bad, why in (({"key": "x"}, "bad_key"), ({"label": " "}, "bad_text"), ({"label": "x" * 81}, "bad_label"), ({"text": "x" * 2001}, "bad_text"), ({"text": "\x07"}, "bad_text"), ({"text": 5}, "bad_text"),
                         ({"map": "https://boese.example/maps/x"}, "bad_map"), ({"lng": float("nan")}, "bad_map"), ({"lat": True}, "bad_map"), ({"lat": "1"}, "bad_map")):
            with self.subTest(bad=bad):
                self.assertEqual((await a.ask("pin", **{**pin, **bad}))["why"], why)
        with mock.patch.object(k, "MAX_PINS", 2):
            for n in (1, 2):
                await a.ask("pin", **{**pin, "key": f"stelle-000{n}"})
            self.assertEqual((await a.ask("pin", **{**pin, "key": "stelle-0003"}))["why"], "too_many")
            await a.ask("unpin", key="stelle-0001")
            self.assertEqual((await a.ask("pin", **{**pin, "key": "stelle-0003"}))["t"], "ok")
        self.assertEqual(sorted(r["key"] for r in self.store.all("SELECT key FROM pins")), ["stelle-0002", "stelle-0003"])

    async def test_bag_is_shown_until_withdrawn(self):
        a, b = await self.hub("A"), await self.hub("B")
        t, me = await a.thing(1), a.account["person"]
        self.assertEqual((await a.ask("bag", cells=[[0, 0, t, 5]], age=1000))["t"], "ok")
        await b.until(lambda m: b.bags)
        self.assertEqual(b.bags[me]["cells"], [[0, 0, t, 5]])
        self.assertEqual((await a.ask("bag", cells=[], age=9000))["t"], "old")
        self.assertEqual((await a.ask("bag", cells=[[0, 0, 99, 5]], age=0))["why"], "bad_thing")
        self.assertEqual((await a.ask("bag", cells=None))["t"], "ok")
        await b.until(lambda m: b.bags[me]["cells"] is None)
        self.assertEqual((await a.ask("bag", cells=[[0, 0, t, 7]], age=5000))["t"], "ok")        # wieder eingeschaltet: auch eine etwas ältere Lesung gilt
        await a.ask("away")
        self.assertEqual((await a.ask("bag", cells=None))["why"], "no_round")
        self.assertEqual((await a.ask("bag", cells=[], age=0, round=self.round))["why"], "no_round")      # zeigen nur, wer drin ist
        self.assertEqual((await a.ask("bag", cells=None, round=self.round))["t"], "ok")                    # zurücknehmen geht von draußen
        await b.until(lambda m: b.bags[me]["cells"] is None)

    async def test_who_leaves_takes_pins_and_bag_along(self):
        a, b = await self.hub("A"), await self.hub("B")
        t, me = await a.thing(1), b.account["person"]
        pin = {"label": "Eisen", "text": "geheim", "map": "/conan-exiles/maps/exiled-lands", "lng": 1, "lat": 2}
        await b.ask("pin", key="stelle-0001", new=True, **pin)
        await b.ask("bag", cells=[[0, 0, t, 5]], age=0)
        await a.until(lambda m: a.bags)
        await b.ask("leave", round=self.round)
        await a.until(lambda m: a.bags[me]["cells"] is None)
        self.assertEqual([tuple(r) for r in self.store.all("SELECT gone, label, text FROM pins")], [(1, "", "")])
        self.assertEqual((await b.ask("unpin", key="stelle-0001", round=self.round))["why"], "no_round")

    async def test_late_change_does_not_bring_a_removed_pin_back(self):
        a = await self.hub("A")
        pin = {"key": "stelle-0001", "label": "Eisen", "map": "/conan-exiles/maps/exiled-lands", "lng": 1, "lat": 2}
        for new, gone in ((True, 0), (False, 1), (True, 0)):
            self.assertEqual((await a.ask("pin", new=new, **pin))["t"], "ok")
            self.assertEqual(self.store.one("SELECT gone FROM pins")["gone"], gone)
            await a.ask("unpin", key="stelle-0001")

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
        me = {"key": a.key, "epoch": a.epoch}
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
        for key, why in ((secrets.token_urlsafe(24), "denied"), (self.invite.split(".")[1], "denied"), ("kurz", "bad_key"), ("ä" * 32, "bad_key"), (5, "bad_key"), (None, "bad_key")):
            with self.subTest(key=key):
                self.assertEqual(await self.why(await self.hello(key)), why)
        rnd, secret = self.invite.split(".")
        b = await self.hub("B", enter=False)
        for invite in (rnd + ".falsch", rnd + ".", rnd, "." + secret, "x." + secret):
            with self.subTest(invite=invite):
                self.assertEqual((await b.ask("join", invite=invite))["why"], "bad_invite")
        for round_ in (rnd, "gibtsnicht"):
            self.assertEqual((await b.ask("enter", round=round_, lang="en"))["why"], "no_round")
        for lang in ("xx1", "DE", "d1"):
            self.assertEqual((await a.ask("enter", round=rnd, lang=lang))["why"], "bad_lang")
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM members")["n"], 1)

    async def test_joining_twice_is_one_player(self):
        await self.hub("B")
        b = await self.hub("B")                                     # zweiter PC derselben Person
        self.assertEqual((await b.ask("join", invite=self.invite))["t"], "ok")
        self.assertEqual((list(b.players), len(self.server.rooms[self.round])), (["A", "B"], 2))

    async def test_few_accounts_cannot_take_all_places(self):
        there = [await self.hub("A", enter=False) for _ in range(k.MAX_HERE)]
        self.store.sign_in(discord("A"), "A", key := secrets.token_urlsafe(24))
        self.assertEqual(await self.why(await self.hello(key)), "devices")
        await self.hub("A", key=there[0].key, enter=False)          # dasselbe Gerät noch einmal geht
        await self.hub("B", enter=False)

    async def test_one_connection_per_device(self):
        a = await self.hub("A")
        again = await self.hub("A", key=a.key)
        with self.assertRaises(ConnectionClosed) as e:
            await a.until(lambda m: False)
        self.assertEqual(e.exception.rcvd.code, k.REPLACED)
        self.assertEqual((await again.ask("history", key="x"))["t"], "history")

    async def test_other_language_replaces_the_votes(self):
        a = await self.hub("A")
        t = await a.thing(1)
        await a.ask("vote", thing=t, name="Twigs", hand=True)
        b = await self.hub("A", "de", key=a.key)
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
        b = await self.hub("B")
        with mock.patch.object(k, "MAX_BEHIND", behind - 1):        # und die anderen warten nicht auf ihn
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
        ws = self.server.live[self.store.device(a.key)["device"]]
        a.ws.transport.pause_reading()
        for _ in range(30):
            await a.ws.send(json.dumps({"t": "thing", "icon": icon(1), "seen": 0}))
        while not ws.transport.get_write_buffer_size():
            await asyncio.sleep(0.01)
        return a, ws

    async def test_replaced_hub_that_does_not_read_is_cut_off(self):
        with mock.patch.object(k, "CLOSE_S", 0.1):
            a, first = await self.stuck()
            b, second = await self.stuck(key=a.key)
            await self.gone(first)
            c = await self.hub("A", key=a.key)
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
            b = await self.hub("A", "de", key=a.key)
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
            b, got = await self.hub("B", enter=False), []
            await b.ask("join", invite=self.invite)
            await self.entering(b)
            with self.assertRaises(ConnectionClosed):
                await b.until(lambda m: got.append(m["t"]))
        self.assertEqual(([x for x in got if x != "account"], len(self.server.rooms[self.round])), (["welcome", "state"], 1))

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
                    store.add_drop(rnd, {"id": 1}, {"key": "x", "age": 0})
                    store.add_box(rnd, {"id": 1}, {"key": "z", "title": "Z", "cells": [], "age": 0})
        with mock.patch.object(k.Store, "since", slow), mock.patch.object(k, "MAX_BOXES", 2):
            b = await self.hub("B", enter=False)
            await b.ask("join", invite=self.invite)
            await self.entering(b)
            with self.assertRaises(ConnectionClosed) as e:
                await b.until(lambda m: m["t"] == "ready")
        self.assertEqual(e.exception.rcvd.code, 1012)
        self.assertEqual(set((await self.hub("B", key=b.key)).boxes), {"y", "z"})

    async def test_changes_during_the_first_sync_arrive(self):
        a = await self.hub("A")
        for n in range(3):
            await a.thing(n)
        real = k.Store.since

        def slow(store, rnd, rev, last):
            for i, part in enumerate(real(store, rnd, rev, last)):
                if not i and not store.one("SELECT 1 FROM boxes"):  # jemand ist mittendrin schneller
                    store.add_box(rnd, {"id": 1}, {"key": "x", "title": "X", "cells": [], "age": 0})
                yield part
        with mock.patch.object(k.Store, "since", slow):
            b = await self.hub("B")
        self.assertEqual((len(b.things), set(b.boxes), b.rev), (3, {"x"}, self.server.rev(self.round)))

    async def test_rounds_stay_apart(self):
        a = await self.hub("A")
        await a.ask("box", key="x", title="X", cells=[], age=0)
        mine = self.round
        self.round, self.invite = self.new_round("A", "Andere")
        b = await self.hub("A")                                     # zweiter PC in der anderen Runde
        self.assertEqual((b.boxes, list(b.players)), ({}, ["A"]))
        await b.ask("box", key="y", title="Y", cells=[], age=0)
        await a.ask("history", key="x")
        self.assertEqual(set(a.boxes), {"x"})
        self.assertNotEqual(mine, self.round)

    async def test_nothing_secret_is_stored_or_logged(self):
        with self.assertLogs("koop", "INFO") as logs:
            a = await self.hub("Stefanie")
            made = await a.ask("create", name="Geheimwelt", game="enshrouded")
            await a.ask("join", invite=made["round"] + ".falschesgeheimnis")
            await self.why(await self.hello("falscher-schluessel-" * 2))
        raw = b"".join(Path(p).read_bytes() for p in (self.path, self.path + "-wal") if os.path.exists(p))
        for s in (self.invite.split(".")[1], made["invite"].split(".")[1], a.key, "falschesgeheimnis", "falscher-schluessel-"):
            self.assertNotIn(s.encode(), raw)
            self.assertNotIn(s, str(logs.output))
        for s in (discord("Stefanie"), "Geheimwelt"):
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
        for raw in ("", "[]", "{", "null", "[" * 30000, b"\x00", '{"t":["box"]}'):
            await a.ws.send(raw)
            self.assertEqual((await a.until(lambda m: m["t"] == "error"))["why"], "bad_message")
        self.assertEqual(self.store.one("SELECT rev FROM rounds")["rev"], rev)
        self.assertEqual((await a.ask("box", **ok))["t"], "ok")

    async def test_too_big_or_too_fast_ends_the_connection(self):
        a = await self.hub("A")
        await a.ws.send("x" * (k.MAX_MSG + 1))
        with self.assertRaises(ConnectionClosed):
            await a.until(lambda m: False)
        with mock.patch.object(k, "BURST", 7), mock.patch.object(k, "PER_S", 0):
            b = await self.hub("B")                                 # beitreten und hineingehen zählen mit
            for _ in range(5):
                await b.ask("history", key="x")
            with self.assertRaises(ConnectionClosed):
                await b.ask("history", key="x")

    async def test_limits(self):
        with mock.patch.multiple(k, MAX_THINGS=1, MAX_BOXES=2, MAX_PLAYERS=1, MAX_JOINED=1):
            a = await self.hub("A")
            await a.thing(1)
            self.assertEqual((await a.ask("thing", icon=icon(2), seen=a.rev))["why"], "too_many")
            for key in "xy":
                await a.ask("box", key=key, title=key, cells=[], age=0)
            self.assertEqual((await a.ask("box", key="z", title="Z", cells=[], age=0))["why"], "too_many")
            await a.ask("drop", key="x", age=0)
            self.assertEqual((await a.ask("box", key="z", title="Z", cells=[], age=0))["t"], "ok")       # eine gelöschte macht Platz
            self.assertEqual({b["key"] for b in self.store.all("SELECT key FROM boxes")}, {"y", "z"})
            late = await self.hub("A", key=a.key, epoch=a.epoch, since=3)      # kennt x noch
            self.assertEqual((late.welcome["full"], set(late.boxes)), (True, {"y", "z"}))
            b = await self.hub("B", enter=False)
            self.assertEqual((await b.ask("join", invite=self.invite))["why"], "round_full")
            self.assertEqual((await late.ask("create", name="Noch eine", game="enshrouded"))["why"], "too_many")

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


class Rounds(Base):
    """Verwalten über den Hub: Wer darf was, und wer erfährt es."""
    async def test_create_invite_join(self):
        b, c = await self.hub("B", enter=False), await self.hub("C", enter=False)
        made = await b.ask("create", name="Hardcore", game="conan-exiles")
        self.assertEqual((await c.ask("join", invite=made["invite"]))["round"], made["round"])
        await b.until(lambda m: m["t"] == "account" and len(m["rounds"][0]["players"]) == 2)
        self.assertEqual((b.account["own"], b.account["limit"], b.account["rounds"][0]["lead"], b.account["rounds"][0]["name"]), (1, 3, True, "Hardcore"))
        await c.until(lambda m: m["t"] == "account" and m["rounds"])
        self.assertEqual((c.account["own"], c.account["rounds"][0]["lead"], [p["name"] for p in c.account["rounds"][0]["players"]]), (0, False, ["B", "C"]))
        fresh = (await b.ask("invite", round=made["round"]))["invite"]
        d_ = await self.hub("D", enter=False)
        self.assertEqual(((await d_.ask("join", invite=made["invite"]))["why"], (await d_.ask("join", invite=fresh))["t"]), ("bad_invite", "ok"))
        for name, game in (("", "x"), ("a\nb", "x"), ("x" * 41, "x"), ("ok", "../x"), ("ok", "Groß"), ("ok", "")):
            self.assertEqual((await b.ask("create", name=name, game=game))["t"], "error")

    async def test_only_the_lead_manages(self):
        a, b, c = await self.hub("A"), await self.hub("B"), await self.hub("C", enter=False)
        for t, msg in (("rename", {"name": "X"}), ("invite", {}), ("kick", {"person": a.person}), ("delete", {})):
            with self.subTest(t=t):
                self.assertEqual((await b.ask(t, round=self.round, **msg))["why"], "not_lead")
                self.assertEqual((await c.ask(t, round=self.round, **msg))["why"], "no_round")
        self.assertEqual((await a.ask("leave", round=self.round))["why"], "lead_stays")
        for person in (a.person, c.person, 999, -1, "1", None):
            self.assertEqual((await a.ask("kick", round=self.round, person=person))["t"], "error")
        self.assertEqual((await a.ask("rename", round=self.round, name="Neue Welt"))["t"], "ok")
        await b.until(lambda m: m["t"] == "account" and m["rounds"][0]["name"] == "Neue Welt")

    async def test_kicked_player_is_out_and_the_invite_is_dead(self):
        a, b = await self.hub("A"), await self.hub("B")
        t = await a.thing(1)
        await b.ask("vote", thing=t, name="Twigs")
        self.assertIn("invite", await a.ask("kick", round=self.round, person=b.person))
        self.assertEqual((await b.until(lambda m: m["t"] == "closed"))["round"], self.round)
        self.assertEqual((await b.ask("box", key="x", title="X", cells=[], age=0))["why"], "no_round")
        self.assertEqual((await b.ask("join", invite=self.invite))["why"], "bad_invite")
        self.assertEqual(self.store.all("SELECT * FROM votes"), [])
        while list(a.players) != ["A"]:
            await a.until(lambda m: "players" in m)

    async def test_leave_away_and_delete(self):
        a, b = await self.hub("A"), await self.hub("B")
        await b.ask("away")
        await self.off(a, "B")
        self.assertEqual((await b.ask("history", key="x"))["why"], "no_round")
        await b.ask("leave", round=self.round)
        await b.until(lambda m: m["t"] == "account" and not m["rounds"])
        await b.ask("join", invite=self.invite)
        await b.ask("enter", round=self.round, lang="de")
        await a.ask("box", key="x", title="X", cells=[[0, 0, await a.thing(1), 1]], age=0)
        await a.ask("delete", round=self.round)
        await b.until(lambda m: m["t"] == "closed")
        for table in ("rounds", "members", "things", "boxes", "history", "votes"):
            self.assertEqual(self.store.all(f"SELECT * FROM {table}"), [], table)
        self.assertEqual(self.server.rooms, {})

    async def test_overview_shows_who_is_online(self):
        a = await self.hub("A", enter=False)                        # nur in den Einstellungen, in keiner Runde

        def on():
            return [p["name"] for p in a.account["rounds"][0]["players"] if p["on"]]
        b = await self.hub("B")
        await a.until(lambda m: on() == ["B"])
        await b.ws.close()
        await a.until(lambda m: not on())

    async def test_limit_of_own_rounds(self):
        a = await self.hub("A", enter=False)
        for n in (2, 3):
            self.assertEqual((await a.ask("create", name=str(n), game="enshrouded"))["t"], "ok")
        self.assertEqual((await a.ask("create", name="4", game="enshrouded"))["why"], "limit")
        with self.store:
            self.store.db.execute("UPDATE persons SET rounds = 4 WHERE id = ?", (a.person,))
        last = await a.ask("create", name="4", game="enshrouded")
        self.assertEqual((await a.ask("create", name="5", game="enshrouded"))["why"], "limit")
        await a.ask("delete", round=last["round"])
        self.assertEqual((await a.ask("create", name="5", game="enshrouded"))["t"], "ok")
        b = await self.hub("B")                                     # mitspielen zählt nicht
        self.assertEqual((await b.ask("create", name="1", game="enshrouded"))["t"], "ok")

    async def test_full_server_takes_nothing_new_and_deleting_helps(self):
        a = await self.hub("A")
        await a.ask("box", key="x", title="X", cells=[], age=9000)
        with self.store:
            for i in range(1, 101):
                self.store.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, ?, ?, ?)", (self.round, i, os.urandom(k.MAX_ICON), 0))
        with mock.patch.object(k, "MAX_DB", 500_000), mock.patch.object(k, "RESERVE", 4):
            self.assertEqual((await a.ask("create", name="X", game="enshrouded"))["why"], "full")
            self.assertEqual((await a.ask("thing", icon=icon(1), seen=10 ** 6))["why"], "full")
            self.assertEqual((await a.ask("box", key="y", title="Y", cells=[], age=0))["why"], "full")
            self.assertEqual((await a.ask("box", key="x", title="X", cells=[], age=0))["t"], "ok")        # was es schon gibt, bleibt aktuell
            with self.assertRaises(k.Refused):
                self.store.sign_in("123456", "Neu", secrets.token_urlsafe(24))
            with mock.patch.object(k, "RESERVE", 1):                # aber auch das hat ein Ende
                self.assertEqual((await a.ask("box", key="x", title="X", cells=[[0, 0, 1, 1]], age=0))["why"], "full")
                self.assertEqual((await a.ask("vote", thing=1, name="Twigs"))["why"], "full")
                self.assertEqual((await a.ask("drop", key="x", age=0))["t"], "ok")
            await a.ask("delete", round=self.round)
            self.assertEqual((await a.ask("create", name="X", game="enshrouded"))["t"], "ok")

    async def test_blocked_by_command(self):
        a, b = await self.hub("A"), await self.hub("B")
        with contextlib.closing(k.Store(self.path)) as other, other:                # wie der Befehl: eine zweite Verbindung zur Datei
            other.db.execute("UPDATE persons SET blocked = 1 WHERE id = ?", (b.person,))
        self.server.look()
        with self.assertRaises(ConnectionClosed):
            await b.until(lambda m: False)
        await self.off(a, "B")
        self.assertEqual(await self.why(await self.hello(b.key)), "blocked")
        with self.assertRaises(k.Refused):
            self.store.sign_in(discord("B"), "B", secrets.token_urlsafe(24))
        c = await self.hub("C")
        with contextlib.closing(k.Store(self.path)) as other, other:
            other.db.execute("UPDATE persons SET blocked = 1 WHERE id = ?", (c.person,))
        self.assertEqual((await c.ask("box", key="x", title="X", cells=[], age=0))["why"], "blocked")      # auch ohne look()

    async def test_round_deleted_by_command(self):
        a = await self.hub("A")
        with contextlib.closing(k.Store(self.path)) as other, other:
            other.remove(self.round)
        with mock.patch.object(k, "GONE_S", 0.01):
            watch = asyncio.create_task(self.server.watch())
            await a.until(lambda m: m["t"] == "closed")
            await a.until(lambda m: m["t"] == "account" and not m["rounds"])
            with mock.patch.object(self.server, "look", side_effect=ZeroDivisionError), self.assertLogs("koop", "ERROR"):
                await asyncio.sleep(0.05)
            self.assertFalse(watch.done())                          # ein Fehler beendet das Nachsehen nicht
            watch.cancel()

    async def test_forget_me(self):
        a, b = await self.hub("A"), await self.hub("B")
        t = await b.thing(1)
        await b.ask("box", key="x", title="X", cells=[[0, 0, t, 1]], age=9000)
        await b.ask("box", key="x", title="X", cells=[[0, 0, t, 2]], age=0)
        await b.ask("vote", thing=t, name="Twigs")
        await a.ask("history", key="x")
        self.assertNotIn('"B"', json.dumps([a.boxes, a.things]))    # der Name steht nur in players
        own = await b.ask("create", name="Eigene", game="enshrouded")
        self.assertEqual((await b.ask("forget_me"))["t"], "ok")
        self.assertEqual(await self.why(await self.hello(b.key)), "denied")
        self.assertEqual([p["name"] for p in self.store.all("SELECT * FROM persons")], ["A"])
        self.assertIsNone(self.store.one("SELECT 1 FROM rounds WHERE id = ?", own["round"]))
        await a.until(lambda m: "players" in m and len(m["players"]) == 1)
        self.assertEqual(len(self.store.all("SELECT * FROM boxes")), 1)             # die Kiste gehört der Runde

    async def test_kicked_while_still_catching_up(self):
        a = await self.hub("A")
        for n in range(3):
            await a.thing(n)
        b, real = await self.hub("B", enter=False), k.Store.since
        await b.ask("join", invite=self.invite)

        def slow(store, rnd, rev, last):
            for part in real(store, rnd, rev, last):
                yield part
                if b.person in store.in_round(rnd):
                    store.out(rnd, b.person)
                    store.add_box(rnd, {"id": a.person}, {"key": "x", "title": "GEHEIM", "cells": [], "age": 0})
        got = []
        with mock.patch.object(k.Store, "since", slow):
            await self.entering(b)
            await b.until(lambda m: got.append(m["t"]) or m["t"] == "error")
        self.assertEqual((b.boxes, got[-1], b.person in self.server.rooms[self.round].values()), ({}, "error", False))

    async def test_new_name_reaches_everybody(self):
        a, b, c = await self.hub("A"), await self.hub("B"), await self.hub("C", enter=False)
        self.store.sign_in(discord("B"), "Neuer Name", secrets.token_urlsafe(24))
        self.server.changed(self.store.near(b.person))
        await a.until(lambda m: "Neuer Name" in a.players)
        await b.until(lambda m: m["t"] == "account" and m["name"] == "Neuer Name")
        self.assertEqual((self.store.near(b.person), self.store.near(c.person)), ({a.person, b.person}, {c.person}))

    async def test_many_renames_cost_little(self):
        a, b = await self.hub("A"), await self.hub("B")
        with mock.patch.object(k, "TELL_S", 0.2), mock.patch.object(self.server, "account", wraps=self.server.account) as account:
            for n in range(100):
                await a.ask("rename", round=self.round, name=str(n))
            await b.until(lambda m: m["t"] == "account" and m["rounds"][0]["name"] == "99")
            self.assertLess(account.call_count, 20)
            count = account.call_count
            await b.ask("join", invite=self.invite)                 # war schon drin: ändert nichts
            await asyncio.sleep(0.3)
            self.assertEqual(account.call_count, count)

    async def test_account_news_respect_the_limit_for_slow_hubs(self):
        a = await self.hub("A")
        ws = next(iter(self.server.who))
        a.ws.transport.pause_reading()
        self.addCleanup(a.ws.transport.abort)
        with mock.patch.object(k, "MAX_BEHIND", 100_000):
            for _ in range(20000):
                self.server.give([ws], {"t": "account", "x": "x" * 5000})
                if ws.transport.is_closing():
                    break
        self.assertTrue(ws.transport.is_closing())
        await self.gone(ws)
        a.ws.transport.abort()                                      # sonst wartet das Schließen auf ihn

    async def test_speed_limit_counts_all_connections_of_a_person(self):
        with mock.patch.object(k, "BURST", 6), mock.patch.object(k, "PER_S", 0):
            a = await self.hub("A")                                 # hineingehen zählt mit
            for _ in range(5):
                await a.ask("history", key="x")
            b = await self.hub("A", enter=False)                    # neu verbinden hilft nicht
            await b.ws.send(json.dumps({"t": "history", "key": "x"}))
            self.assertEqual(await self.why(b), "too_fast")
        self.server.look()
        self.assertEqual(len(self.server.left), 1)
        with mock.patch.object(k, "PER_S", 10 ** 9):                # wieder aufgefüllt
            await asyncio.sleep(0.02)
            self.server.look()
        self.assertEqual(self.server.left, {})

    async def test_sign_out(self):
        a, old, b = await self.hub("A", enter=False), await self.hub("A"), await self.hub("B")
        self.assertEqual(old.account["devices"], 3)                 # eins stammt vom Anlegen der Runde
        self.assertEqual((await a.ask("logout_others"))["t"], "ok")
        await self.off(b, "A")
        self.assertEqual(await self.why(await self.hello(old.key)), "denied")
        await a.until(lambda m: m["t"] == "account" and m["devices"] == 1)
        self.assertEqual((await a.ask("logout"))["t"], "ok")
        self.assertEqual(await self.why(await self.hello(a.key)), "denied")
        self.assertEqual(len((await self.hub("A", enter=False)).account["rounds"]), 1)       # die Person und ihre Runden bleiben

    async def test_operator_changes_reach_everybody(self):
        a = await self.hub("A", enter=False)                        # in keiner Runde
        with contextlib.closing(k.Store(self.path)) as other, other:
            other.db.execute("UPDATE persons SET rounds = 7 WHERE id = ?", (a.person,))
        self.server.look()
        await a.until(lambda m: m["t"] == "account" and m["limit"] == 7)

    async def test_old_devices_drop_out(self):
        with mock.patch.object(k, "MAX_DEVICES", 2):
            keys = [secrets.token_urlsafe(24) for _ in range(3)]
            for key in keys:
                self.store.signed_in(self.store.sign_in(discord("Z"), "Z", key))
        with self.assertRaises(k.Refused):
            self.store.device(keys[0])
        self.assertEqual({self.store.device(key)["name"] for key in keys[1:]}, {"Z"})


class FakeDiscord(http.server.BaseHTTPRequestHandler):
    """Prüft, was der Server schickt, wie die Doku von Discord es verlangt."""
    def do_POST(self):
        q = dict(urllib.parse.parse_qsl(self.rfile.read(int(self.headers["Content-Length"])).decode()))
        s = self.server
        s.seen.append((self.path, q))
        if self.path == "/token":
            challenge = base64.urlsafe_b64encode(hashlib.sha256(q["code_verifier"].encode()).digest()).rstrip(b"=").decode()
            ok = q["client_secret"] == "app-geheim" and q["client_id"] == "4711" and q["code"] == "gut" and challenge == s.challenge and q["redirect_uri"] == s.redirect
            return self.out(200 if ok else 400, s.token if ok else {"error": "invalid_grant"})
        self.out(200, {})

    def do_GET(self):
        self.out(200 if self.headers["Authorization"] == "Bearer tok" else 401, self.server.me)

    def out(self, status, data):
        raw = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *_):
        pass


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None


class SignIn(Base):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        self.fake = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeDiscord)
        self.fake.seen, self.fake.token, self.fake.me = [], {"access_token": "tok"}, {"id": "80351110224678912", "username": "mika_1", "global_name": "Mika"}
        threading.Thread(target=self.fake.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(self.fake.server_close)
        self.addCleanup(self.fake.shutdown)
        to = f"http://127.0.0.1:{self.fake.server_port}"
        for p in (mock.patch.multiple(d, TOKEN=to + "/token", REVOKE=to + "/revoke", ME=to + "/me"),):
            p.start()
            self.addCleanup(p.stop)
        self.url = f"http://127.0.0.1:{self.port}"
        self.fake.redirect = self.url + "/login/discord"
        self.server.logins = d.Logins(self.url, "4711", "app-geheim", self.store.sign_in)

    async def get(self, url, cookie="", lang="de-DE,de;q=0.9"):
        """-> (Status, Kopfzeilen, Seite)"""
        def go():
            req = urllib.request.Request(url, headers={"Accept-Language": lang, **({"Cookie": cookie} if cookie else {})})
            try:
                with urllib.request.build_opener(NoRedirect).open(req, timeout=5) as r:
                    return r.status, r.headers, r.read().decode()
            except urllib.error.HTTPError as e:
                with e:
                    return e.code, e.headers, e.read().decode()
        return await asyncio.to_thread(go)

    async def begin(self, key=None):
        h = Hub(await self.dial())
        h.key = key or secrets.token_urlsafe(24)
        await h.ws.send(json.dumps({"t": "login", "v": 1, "key": h.key}))
        h.login = await h.until(lambda m: m["t"] == "login")
        return h

    async def browser(self, h):
        """Erste Seite öffnen -> (Cookie, Adresse, zu der Discord danach zurückschickt)"""
        status, head, body = await self.get(h.login["url"])
        self.assertEqual(status, 200)
        self.assertIn(f"<b>{h.login['code']}</b>", body)
        to = body.split('href="')[1].split('"')[0].replace("&amp;", "&")
        q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(to).query))
        self.assertTrue(to.startswith("https://discord.com/oauth2/authorize?"))
        self.assertEqual((q["scope"], q["code_challenge_method"], q["redirect_uri"], q["client_id"], q["response_type"]), ("identify", "S256", self.fake.redirect, "4711", "code"))
        self.fake.challenge = q["code_challenge"]
        self.assertIn("HttpOnly", head["Set-Cookie"])
        self.assertIn("default-src 'none'", head["Content-Security-Policy"])
        return head["Set-Cookie"].split(";")[0], f"{self.fake.redirect}?state={q['state']}&iss=https%3A%2F%2Fdiscord.com"

    async def test_sign_in(self):
        with self.assertLogs("koop", "INFO") as logs:
            k.log.info("damit assertLogs etwas hat")
            h = await self.begin()
            cookie, back = await self.browser(h)
            status, _, body = await self.get(back + "&code=gut", cookie)
            self.assertEqual(status, 200, body)
            self.assertIn("Angemeldet als Mika", body)
            await h.until(lambda m: m["t"] == "account")
        self.assertEqual((h.account["name"], h.account["rounds"], h.account["limit"]), ("Mika", [], 3))
        self.assertEqual((await h.ask("join", invite=self.invite))["t"], "ok")      # dieselbe Verbindung geht gleich weiter
        self.assertEqual([p for p, _ in self.fake.seen], ["/token", "/revoke"])
        raw = b"".join(Path(p).read_bytes() for p in (self.path, self.path + "-wal") if os.path.exists(p))
        for s in (h.key, "app-geheim", "mika_1"):
            self.assertNotIn(s.encode(), raw)
            self.assertNotIn(s, str(logs.output))
        self.assertEqual((await self.get(back + "&code=gut", cookie))[0], 410)       # jeder Rückweg nur einmal
        again = await self.hello(h.key)
        await again.until(lambda m: m["t"] == "account")

    async def test_second_pc_and_new_name_are_the_same_person(self):
        persons = []
        for name in ("Mika", "Mika\u202e\n <b>"):
            self.fake.me["global_name"] = name
            h = await self.begin()
            cookie, back = await self.browser(h)
            body = (await self.get(back + "&code=gut", cookie))[2]
            await h.until(lambda m: m["t"] == "account")
            persons.append(h.account["person"])
        self.assertEqual((persons[0], h.account["name"]), (persons[1], "Mika <b>"))
        self.assertIn("Mika &lt;b&gt;", body)

    async def test_a_link_from_somebody_else_does_not_work(self):
        h = await self.begin()
        cookie, back = await self.browser(h)                        # der Angreifer war selbst auf der ersten Seite und verschickt nur den Weg zu Discord
        for c in ("", "koop_login=falsch", "koop_login=ä", "koop_login="):
            self.assertEqual((await self.get(back + "&code=gut", urllib.parse.quote(c, safe="=") if c else ""))[0], 410)
        self.assertEqual((await self.get(h.login["url"]))[0], 410)  # und ein zweiter Browser kommt nicht dazu
        self.assertEqual(self.fake.seen, [])
        self.assertEqual((await self.get(back.replace("discord.com", "evil.example") + "&code=gut", cookie))[0], 410)
        self.assertEqual((await self.get(back + "&code=gut", cookie))[0], 200)       # beim Richtigen geht es noch

    async def test_what_can_go_wrong(self):
        with self.assertLogs("koop", "WARNING"):
            for code, me, token, why in (("&error=access_denied", None, None, "login_no"), ("&code=falsch", None, None, "login_down"), ("&code=gut", {"id": "../1"}, None, "login_down"),
                                         ("&code=gut", {}, None, "login_down"), ("&code=gut", None, {}, "login_down")):
                with self.subTest(code=code, me=me, token=token):
                    with mock.patch.object(self.fake, "me", self.fake.me if me is None else me), mock.patch.object(self.fake, "token", self.fake.token if token is None else token):
                        h = await self.begin()
                        cookie, back = await self.browser(h)
                        await self.get(back + code, cookie)
                        self.assertEqual(await self.why(h), why)
        with mock.patch.object(k, "MAX_PERSONS", 1):
            h = await self.begin()
            cookie, back = await self.browser(h)
            self.assertIn("full", (await self.get(back + "&code=gut", cookie, "en"))[2])
            self.assertEqual(await self.why(h), "login_full")
        self.assertEqual([p["name"] for p in self.store.all("SELECT * FROM persons")], ["A"])

    async def test_logins_end(self):
        with mock.patch.object(d, "LOGIN_S", 0.2):
            h = await self.begin()
            self.assertEqual(await self.why(h), "login_late")
        self.assertEqual((await self.get(h.login["url"]))[0], 410)
        h = await self.begin()
        await h.ws.close()
        async with asyncio.timeout(3):
            while self.server.logins.open:                          # Hub weg: Der Link gilt nicht mehr
                await asyncio.sleep(0.01)
        with mock.patch.object(d, "MAX_OPEN", 2):
            many = [await self.begin() for _ in range(4)]
            self.assertEqual(len(self.server.logins.open), 2)
            self.assertEqual(await self.why(many[0]), "login_late")

    async def test_one_address_cannot_push_the_others_out(self):
        def start(addr):
            return self.server.logins.start("x" * 32, addr)
        mine = start("192.0.2.1")[0]
        for _ in range(d.MAX_STARTS):
            self.assertIsNotNone(start("192.0.2.9"))
        self.assertIsNone(start("192.0.2.9"))
        self.assertEqual((mine.done.cancelled(), len(self.server.logins.open)), (False, 1 + d.MAX_EACH))
        with mock.patch.object(d, "LOGIN_S", 0):
            self.assertIsNotNone(start("192.0.2.9"))                # nach einer Weile wieder
            self.server.look()
        self.assertEqual(self.server.logins.starts, {})             # und die Adressen sind vergessen
        with mock.patch.object(d, "MAX_ADDR", 3):
            for n in range(9):
                start(str(n))
        self.assertEqual(list(self.server.logins.starts), ["6", "7", "8"])

    async def test_address(self):
        for said, want in ((None, "127.0.0.1"), ("203.0.113.5", "203.0.113.5"), ("1.2.3.4, 203.0.113.5", "203.0.113.5"), ("::ffff:203.0.113.5", "203.0.113.5"),
                           ("2001:db8:1:2:3::4", "2001:db8:1:2::/64"), ("quatsch", "?")):
            def go(said=said):
                req = urllib.request.Request(self.url + "/ip", headers={"X-Forwarded-For": said} if said else {})
                with urllib.request.urlopen(req, timeout=5) as r:
                    return r.read().decode().strip()
            self.assertEqual(await asyncio.to_thread(go), want)

    async def test_strangers_cannot_fill_the_memory(self):
        ws = await self.dial(compression="deflate")
        self.assertEqual(ws.protocol.extensions, [])                # der Server packt nichts aus
        for first in ({"t": "hello", "v": 1, "key": "x" * 40}, {"t": "login", "v": 1, "key": secrets.token_urlsafe(24)}):
            with self.subTest(first=first["t"]), mock.patch.object(k, "DENY_S", 1), self.assertNoLogs("koop", "ERROR"):
                ws = await self.dial(compression=None)
                there = max(self.listening.connections, key=lambda c: c.remote_address[1] == ws.local_address[1])
                await ws.send(json.dumps(first))
                ws.transport.write(b"\x81\x80\x00\x00\x00\x00" * 40000)      # leere Nachrichten, alle in einem Paket
                async with asyncio.timeout(3):                      # der Handler selbst darf noch in seiner Bremse stecken
                    while not there.transport.is_closing():
                        await asyncio.sleep(0.01)
                self.assertLess(len(there.recv_messages.frames), 5)

    async def test_pings_without_reading_are_cut_off(self):
        for known in (False, True):
            with self.subTest(known=known), mock.patch.object(k, "MAX_BEHIND", 500_000):
                h = await self.hub("A", enter=False) if known else await self.begin()
                there = max(self.listening.connections, key=lambda c: c.remote_address[1] == h.ws.local_address[1])
                h.ws.transport.pause_reading()
                self.addCleanup(h.ws.transport.abort)
                most = 0
                async with asyncio.timeout(20):
                    while not there.transport.is_closing():
                        if not h.ws.transport.is_closing():
                            h.ws.transport.write((b"\x89\xfd" + bytes(4) + bytes(125)) * 2000)
                        await asyncio.sleep(0)
                        most = max(most, there.transport.get_write_buffer_size())
                self.assertLess(most, 1_500_000)
                h.ws.transport.abort()

    async def test_a_hub_may_send_ahead(self):
        a = await self.hub("A")
        for n in range(100):
            await a.ws.send(json.dumps({"t": "history", "key": "x", "ref": 1000 + n}))
        await a.until(lambda m: m.get("ref") == 1099)

    async def test_backlog_does_not_stay_forever(self):
        """Hub hört auf zu lesen und meldet sich nie wieder: Die Verbindung geht trotzdem zu, auch ohne Runde."""
        with mock.patch.object(k, "SEND_S", 0.3):
            h = await self.hub("A", enter=False)
            there = next(iter(self.server.who))
            h.ws.transport.pause_reading()
            self.addCleanup(h.ws.transport.abort)
            while there.transport.get_write_buffer_size() < 500_000:      # mehr, als die Leitung selbst puffert
                h.ws.transport.write((b"\x89\xfd" + bytes(4) + bytes(125)) * 500)
                await asyncio.sleep(0)
            await self.gone(there)
            h.ws.transport.abort()                                  # sonst wartet das Schließen auf ihn
        with mock.patch.multiple(k, SMALL=1000, MAX_BUFFERS=1000):                 # und vorher zählt sie bei der Summe mit
            h = await self.hub("A", enter=False)
            there = next(iter(self.server.who))
            real = there.transport
            there.transport = mock.Mock(wraps=real, get_write_buffer_size=lambda: 5000)
            self.assertTrue(there.behind(there))                    # gleich beim Empfangen, nicht erst alle paar Sekunden
            self.server.look()
            there.transport.abort.assert_called_once()
            there.transport = real

    async def test_all_backlogs_together_have_a_limit(self):
        await self.hub("A"), await self.hub("B")
        sizes = {ws: n for ws, n in zip(self.server.who, (k.SMALL + 1, 1000), strict=True)}
        for ws, n in sizes.items():
            ws.transport = mock.Mock(wraps=ws.transport, get_write_buffer_size=lambda n=n: n)
        self.assertEqual([self.server.behind(ws) for ws in sizes], [False, False])
        with mock.patch.object(k, "MAX_BUFFERS", k.SMALL):
            self.assertEqual([self.server.behind(ws) for ws in sizes], [True, False])
        for ws in sizes:
            ws.transport = ws.transport._mock_wraps

    async def test_https_cookie(self):
        self.server.logins = d.Logins("https://koop.example", "4711", "app-geheim", self.store.sign_in)
        h = await self.begin()
        head = (await self.get(self.url + "/login?" + h.login["url"].split("?")[1]))[1]
        self.assertRegex(head["Set-Cookie"], r"^__Host-koop_login=[\w-]+; Path=/; Max-Age=600; HttpOnly; SameSite=Lax; Secure$")

    async def test_slow_discord_blocks_nobody(self):
        real, wait = d.ask, threading.Event()
        self.addCleanup(wait.set)

        def slow(*a, **kw):
            wait.wait(5)
            return real(*a, **kw)
        h = await self.begin()
        cookie, back = await self.browser(h)
        with mock.patch.object(d, "ask", slow):
            page = asyncio.create_task(self.get(back + "&code=gut", cookie))
            await asyncio.sleep(0.05)
            at = time.monotonic()
            await self.hub("A")
            self.assertLess(time.monotonic() - at, 1)
            self.assertFalse(page.done())
            wait.set()
            self.assertEqual((await page)[0], 200)

    async def test_without_discord(self):
        self.server.logins = d.Logins(self.url, "", "", self.store.sign_in)
        h = Hub(await self.dial())
        await h.ws.send(json.dumps({"t": "login", "v": 1, "key": secrets.token_urlsafe(24)}))
        self.assertEqual(await self.why(h), "no_login")
        self.assertEqual([(await self.get(self.url + p))[0] for p in ("/login", "/", "/koop.db")], [404, 404, 404])


class Commands(unittest.TestCase):
    def run_it(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = k.command(["--db", self.path, *args])
        return code, out.getvalue()

    def test_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.path = os.path.join(tmp, "k.db")
            with contextlib.closing(k.Store(self.path)) as store:
                me = store.sign_in("80351110224678912", "Mika", secrets.token_urlsafe(24))
                with store:
                    rnd = store.create(me, {"name": "Unsere Welt", "game": "enshrouded"})[0]["round"]
                    store.add_box(rnd, me, {"key": "x", "title": "STORAGE 1", "cells": [], "age": 0})
                    thing = store.add_thing(rnd, me, {"icon": icon(1), "seen": 0})[0]["id"]
                    store.add_vote(rnd, {**me, "lang": "de"}, {"thing": thing, "name": "Zweige"})
                limit = lambda: store.limit(me["id"])  # noqa: E731
                who = str(me["id"])
                self.assertIn(f"{who}  Mika  Discord 80351110224678912  Runden 1/3, 1 Dinge", self.run_it("personen")[1])
                self.assertRegex(self.run_it("runden")[1], rf"{rnd}  Unsere Welt \(enshrouded\)  1 Kisten, 1 Dinge.*Spieler: {who} Mika")
                shown = self.run_it("zeig", rnd)[1]
                self.assertIn("STORAGE 1", shown)
                self.assertIn("Zweige", shown)
                self.assertEqual((self.run_it("grenze", who, "10")[0], limit()), (0, 10))
                self.assertEqual((self.run_it("grenze", "standard", "5")[0], limit()), (0, 10))
                self.assertEqual((self.run_it("grenze", who, "standard")[0], limit()), (0, 5))
                self.assertEqual((self.run_it("grenze", who, "0")[0], limit()), (0, 0))
                for bad in (("grenze", who, "-1"), ("grenze", who, "viele"), ("grenze", "standard", "standard"), ("grenze", "x", "1"), ("grenze", "99", "1"),
                            ("sperren", "99"), ("abmelden", "99"), ("vergessen", "99"), ("zeig", "x"), ("runde-weg", "x")):
                    self.assertEqual(self.run_it(*bad)[0], 1, bad)
                self.run_it("sperren", who)
                self.assertIn("GESPERRT", self.run_it("personen")[1])
                self.run_it("entsperren", who)
                self.assertNotIn("GESPERRT", self.run_it("personen")[1])
                self.assertEqual((self.run_it("abmelden", who)[0], store.all("SELECT * FROM devices")), (0, []))
                self.assertEqual(self.run_it("vergessen", who)[0], 0)
                self.assertEqual((store.all("SELECT * FROM persons"), store.all("SELECT * FROM rounds")), ([], []))


if __name__ == "__main__":
    unittest.main()
