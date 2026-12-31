"""Koop-Server: gleicht Kisten zwischen den Hubs einer Spielrunde ab. Läuft für sich, ohne den Hub (server/README.md).

Der Server versteht nichts vom Spiel: Er speichert, vergibt Nummern und verteilt. Symbole vergleicht der Hub, Namen zählt der Hub aus.
Eine Runde = ein Spiel und eine Welt. Angelegt wird sie nur auf dem Server selbst (python koop_server.py neu ...), nie über das Netz.

Nachrichten sind JSON mit "t". Jede Änderung einer Runde bekommt die nächste Nummer "rev"; nach einer Unterbrechung holt ein Hub alles ab "since".
Hub -> Server
  hello  v, round, key, name, lang (zwei Buchstaben), since und epoch vom letzten Mal, dazu secret (Beitritt, aus der Einladung) oder player (danach).
         key denkt sich der Hub aus und speichert ihn, bevor er beitritt: Geht die Antwort verloren, tritt er mit demselben noch einmal bei
  thing  icon (JPEG, Base64), seen: höchste rev eines Dings, die der Hub kennt. Kennt er nicht alle, kommt "stale": erst vergleichen, dann noch einmal
  same   a, b: zwei Dinge sind dasselbe
  box    key, title, cells [[Spalte, Zeile, Ding, Menge oder null]], age: Alter der Lesung in ms (die Uhren der PCs gehen verschieden)
  drop   key, age: Kiste gibt es nicht mehr
  vote   thing, name, hand: So heißt das Ding in der Sprache des Spielers; hand = von Hand bestätigt
  history key: frühere Stände einer Kiste
Server -> Hub
  welcome, state (things, boxes, votes, players; mehrere hintereinander), ready, ok, old, stale, history, error
  ready nennt rev und epoch. Der Hub speichert beide nur zusammen und erst dann: Reißt der Abgleich vorher ab, beginnt er sonst mitten im neuen Stand.
  welcome mit full: Der Hub verwirft seinen Stand der Runde und bekommt alles neu, auch die Nummern der Dinge können andere sein.
  Stimmen zählen nur, wenn der Spieler in players steht und dort dieselbe Sprache hat.
  Schließt der Server mit 4001, hat sich derselbe Spieler woanders angemeldet: nicht von selbst neu verbinden.
"ref" aus einer Nachricht steht in der Antwort darauf."""
import argparse
import asyncio
import base64
import binascii
import contextlib
import hashlib
import hmac
import json
import logging
import os
import re
import secrets
import signal
import sqlite3
import time
from http import HTTPStatus

from websockets.asyncio.server import broadcast, serve
from websockets.exceptions import ConnectionClosed

log = logging.getLogger("koop")
PROTO = 1
MAX_MSG = 64 * 1024
MAX_ICON = 10 * 1024
MAX_THINGS, MAX_BOXES, MAX_CELLS, MAX_PLAYERS = 1500, 200, 400, 16
MAX_WAITING = 50                # Verbindungen, die sich noch nicht vorgestellt haben. Wird es enger, fliegt die älteste
MAX_BEHIND = 4 * 1024 * 1024    # so viele Bytes darf ein Hub mit dem Abholen zurückliegen, dann wird er getrennt
HISTORY = 10                    # frühere Stände je Kiste
HELLO_S = 5                     # so schnell muss sich ein Hub vorstellen
DENY_S = 1                      # Bremse nach einem falschen Schlüssel
BURST, PER_S = 2500, 10         # Nachrichten: so viele auf einmal (erster Abgleich), so viele je Sekunde kommen dazu
MAX_AGE = 30 * 24 * 3600 * 1000
GONE_S = 5                      # so oft wird nachgesehen, ob ein Spieler entfernt wurde
CLOSE_S = 3
SEND_S = 60                     # so lange darf ein Hub eine Nachricht liegen lassen
REPLACED = 4001
KEY = re.compile(r"[\w-]{32,80}", re.A)
LANG = re.compile(r"[a-z]{2}")
THINGS_AT_ONCE, BOXES_AT_ONCE, VOTES_AT_ONCE = 40, 20, 500      # je Nachricht, damit sie unter 1 MB bleibt

SCHEMA = """
CREATE TABLE IF NOT EXISTS rounds (id TEXT PRIMARY KEY, name TEXT NOT NULL, game TEXT NOT NULL, secret TEXT NOT NULL, rev INTEGER NOT NULL DEFAULT 0,
  evicted INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS players (id INTEGER PRIMARY KEY AUTOINCREMENT, round TEXT NOT NULL, name TEXT NOT NULL, lang TEXT NOT NULL, key TEXT NOT NULL,
  seen INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS things (round TEXT, id INTEGER, icon BLOB NOT NULL, same INTEGER, rev INTEGER NOT NULL, PRIMARY KEY (round, id));
CREATE TABLE IF NOT EXISTS boxes (round TEXT, key TEXT, title TEXT NOT NULL, cells TEXT NOT NULL, ts INTEGER NOT NULL, by TEXT NOT NULL,
  gone INTEGER NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (round, key));
CREATE TABLE IF NOT EXISTS history (n INTEGER PRIMARY KEY AUTOINCREMENT, round TEXT, key TEXT, title TEXT, cells TEXT, ts INTEGER, by TEXT, gone INTEGER);
CREATE INDEX IF NOT EXISTS history_box ON history (round, key, n);
CREATE TABLE IF NOT EXISTS votes (round TEXT, thing INTEGER, player INTEGER, lang TEXT, name TEXT NOT NULL, hand INTEGER NOT NULL, rev INTEGER NOT NULL,
  PRIMARY KEY (round, thing, player));
"""


class Refused(Exception):
    """Nachricht abgelehnt, der Text ist ein Kurzwort für den Hub."""


class Gone(Exception):
    """Der Hub holt nichts mehr ab, die Verbindung ist abgebrochen."""


async def send(ws, msg):
    """Wartet, bis der Hub abholt. Ohne Frist hinge eine tote Verbindung hier für immer: Auch der Ping der Bibliothek käme nicht mehr durch."""
    try:
        async with asyncio.timeout(SEND_S):
            await ws.send(json.dumps(msg))
    except TimeoutError:
        ws.transport.abort()
        raise Gone from None


async def shut(ws, code, why):
    """close() wartet erst, bis der Sendepuffer leer ist, und das ohne Frist."""
    try:
        async with asyncio.timeout(CLOSE_S):
            await ws.close(code, why)
    except TimeoutError:
        ws.transport.abort()


def digest(secret):
    # Zufällige Schlüssel mit 192 Bit: Eine einfache Prüfsumme genügt, sie lassen sich nicht erraten
    return hashlib.sha256(secret.encode()).hexdigest()


def now():
    return int(time.time() * 1000)


def text(msg, field, limit, empty=False):
    v = msg.get(field)
    if not isinstance(v, str) or not (v.strip() or empty) or len(v) > limit or not v.isprintable():       # nicht druckbar: auch halbe Zeichen (\ud800)
        raise Refused("bad_" + field)
    return v.strip()


def number(v, low, high, what):
    if type(v) is not int or not low <= v <= high:          # bool ist auch int
        raise Refused("bad_" + what)
    return v


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.close = self.db.close
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")          # die Befehle unten laufen neben dem Server
        self.db.executescript(SCHEMA)

    def one(self, sql, *args):
        return self.db.execute(sql, args).fetchone()

    def all(self, sql, *args):
        return self.db.execute(sql, args).fetchall()

    def bump(self, rnd):
        return self.one("UPDATE rounds SET rev = rev + 1 WHERE id = ? RETURNING rev", rnd)["rev"]

    def __enter__(self):
        self.db.execute("BEGIN IMMEDIATE")
        return self

    def __exit__(self, kind, *_):
        try:
            if not kind:
                self.db.execute("COMMIT")
        finally:
            if self.db.in_transaction:           # auch nach gescheitertem COMMIT (Platte voll), sonst ginge danach nichts mehr
                self.db.execute("ROLLBACK")

    # -------- Verwalten
    def create(self, name, game):
        rnd, secret = secrets.token_hex(6), secrets.token_urlsafe(24)
        self.db.execute("INSERT INTO rounds (id, name, game, secret) VALUES (?, ?, ?, ?)", (rnd, name, game, digest(secret)))
        return rnd, secret

    def invite(self, rnd):
        """Neue Einladung, die alte gilt nicht mehr. Wer schon dabei ist, bleibt es."""
        secret = secrets.token_urlsafe(24)
        return secret if self.db.execute("UPDATE rounds SET secret = ? WHERE id = ?", (digest(secret), rnd)).rowcount else None

    def remove(self, player):
        with self:
            p = self.one("SELECT round FROM players WHERE id = ?", player)
            if p:
                self.db.execute("DELETE FROM players WHERE id = ?", (player,))
                self.db.execute("DELETE FROM votes WHERE player = ?", (player,))
                self.bump(p["round"])
        return bool(p)

    # -------- Spieler
    def login(self, msg):
        """-> (Runde, Spieler)"""
        rnd = self.one("SELECT * FROM rounds WHERE id = ?", text(msg, "round", 40))
        name, lang, key = text(msg, "name", 24), text(msg, "lang", 2), text(msg, "key", 80)
        if not LANG.fullmatch(lang):
            raise Refused("bad_lang")
        if not KEY.fullmatch(key):
            raise Refused("bad_key")
        with self:
            if "secret" in msg:
                if not hmac.compare_digest(digest(text(msg, "secret", 80)), rnd["secret"] if rnd else ""):
                    raise Refused("denied")
                p = self.one("SELECT * FROM players WHERE round = ? AND key = ?", rnd["id"], digest(key))       # die Antwort auf den ersten Beitritt ging verloren
            else:
                p = self.one("SELECT * FROM players WHERE id = ? AND round = ?", number(msg.get("player"), 1, 2 ** 53, "player"), rnd["id"] if rnd else "")
                if not hmac.compare_digest(digest(key), p["key"] if p else ""):
                    raise Refused("denied")
            others = [q["name"].casefold() for q in self.all("SELECT * FROM players WHERE round = ? AND id != ?", rnd["id"], p["id"] if p else 0)]
            if name.casefold() in others:
                raise Refused("name_taken")
            if p:
                self.db.execute("UPDATE players SET name = ?, lang = ?, seen = ? WHERE id = ?", (name, lang, now(), p["id"]))
                if p["lang"] != lang:            # eine Stimme je Ding: So bleibt ihre Zahl begrenzt
                    self.db.execute("DELETE FROM votes WHERE player = ?", (p["id"],))
                pid = p["id"]
            elif len(others) >= MAX_PLAYERS:
                raise Refused("full")
            else:
                pid = self.db.execute("INSERT INTO players (round, name, lang, key, seen) VALUES (?, ?, ?, ?, ?)", (rnd["id"], name, lang, digest(key), now())).lastrowid
            return rnd, self.one("SELECT * FROM players WHERE id = ?", pid)

    # -------- Stand
    @staticmethod
    def thing(r):
        return {"id": r["id"], "rev": r["rev"], "icon": base64.b64encode(r["icon"]).decode(), **({"same": r["same"]} if r["same"] else {})}

    @staticmethod
    def box(r):
        return {"key": r["key"], "title": r["title"], "cells": json.loads(r["cells"]), "age": max(0, now() - r["ts"]), "by": r["by"], "gone": bool(r["gone"])}

    @staticmethod
    def vote(r):
        return {"thing": r["thing"], "player": r["player"], "lang": r["lang"], "name": r["name"], "hand": bool(r["hand"])}

    def since(self, rnd, rev, last):
        """Alles nach rev bis last als Nachrichtenteile, immer nur ein Teil im Speicher. Jede Änderung hat ihre eigene rev."""
        for table, shape, size in (("things", self.thing, THINGS_AT_ONCE), ("boxes", self.box, BOXES_AT_ONCE), ("votes", self.vote, VOTES_AT_ONCE)):
            at = rev
            while rows := self.all(f"SELECT * FROM {table} WHERE round = ? AND rev > ? AND rev <= ? ORDER BY rev LIMIT ?", rnd, at, last, size):
                at = rows[-1]["rev"]
                yield {table: [shape(r) for r in rows]}

    # -------- Änderungen, je -> (Antwort, was alle erfahren oder None)
    def add_thing(self, rnd, player, msg):
        icon = msg.get("icon")
        if not isinstance(icon, str) or len(icon) > MAX_ICON * 4 // 3 + 4:
            raise Refused("bad_icon")
        try:
            raw = base64.b64decode(icon, validate=True)
        except (binascii.Error, ValueError):
            raise Refused("bad_icon") from None
        if not raw.startswith(b"\xff\xd8\xff") or not raw.endswith(b"\xff\xd9"):
            raise Refused("bad_icon")
        seen = number(msg.get("seen"), 0, 2 ** 53, "seen")
        last = self.one("SELECT COALESCE(MAX(rev), 0) rev, COALESCE(MAX(id), 0) id, COUNT(*) n FROM things WHERE round = ?", rnd)
        if last["rev"] > seen:                   # ein anderer Hub war schneller, vielleicht mit demselben Ding
            return {"t": "stale", "things": [self.thing(r) for r in self.all(
                "SELECT * FROM things WHERE round = ? AND rev > ? ORDER BY rev LIMIT ?", rnd, seen, THINGS_AT_ONCE)]}, None
        if last["n"] >= MAX_THINGS:
            raise Refused("too_many")
        self.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, ?, ?, ?)", (rnd, last["id"] + 1, raw, self.bump(rnd)))
        row = self.thing(self.one("SELECT * FROM things WHERE round = ? AND id = ?", rnd, last["id"] + 1))
        return {"t": "ok", "id": row["id"]}, {"things": [row]}

    def root(self, rnd, thing):
        """Das Ding, für das dieses steht. Verweise zeigen immer auf eine kleinere Nummer, ein Kreis ist nicht möglich."""
        while True:
            r = self.one("SELECT id, same FROM things WHERE round = ? AND id = ?", rnd, thing)
            if not r:
                raise Refused("bad_thing")
            if not r["same"]:
                return r["id"]
            thing = r["same"]

    def add_same(self, rnd, player, msg):
        a, b = sorted(self.root(rnd, number(msg.get(k), 1, 2 ** 53, "thing")) for k in ("a", "b"))
        if a == b:
            return {"t": "ok"}, None
        self.db.execute("UPDATE things SET same = ?, rev = ? WHERE round = ? AND id = ?", (a, self.bump(rnd), rnd, b))
        return {"t": "ok"}, {"things": [self.thing(self.one("SELECT * FROM things WHERE round = ? AND id = ?", rnd, b))]}

    def add_box(self, rnd, player, msg, gone=False):
        key, ts = text(msg, "key", 80), now() - number(msg.get("age"), 0, MAX_AGE, "age")
        was = self.one("SELECT * FROM boxes WHERE round = ? AND key = ?", rnd, key)
        if gone:
            if not was:
                raise Refused("bad_key")
            title, cells = was["title"], []
        else:
            title, cells = text(msg, "title", 80), msg.get("cells")
            if not isinstance(cells, list) or len(cells) > MAX_CELLS or not all(isinstance(c, list) and len(c) == 4 for c in cells):
                raise Refused("bad_cells")
            for c, r, t, n in cells:
                number(c, 0, 99, "cells"), number(r, 0, 99, "cells"), number(t, 1, 2 ** 53, "cells")
                n is None or number(n, 0, 10 ** 9, "cells")
            if len({(c[0], c[1]) for c in cells}) < len(cells):
                raise Refused("bad_cells")
            known = {r["id"] for r in self.all("SELECT id FROM things WHERE round = ?", rnd)}
            if not {c[2] for c in cells} <= known:
                raise Refused("bad_thing")
        if was and was["ts"] > ts:               # jemand hat später hineingesehen
            return {"t": "old"}, None
        if not was and self.one("SELECT COUNT(*) n FROM boxes WHERE round = ?", rnd)["n"] >= MAX_BOXES:
            # Platz machen, aber nur auf Kosten einer, die es ohnehin nicht mehr gibt
            old = self.one("SELECT key FROM boxes WHERE round = ? AND gone = 1 ORDER BY ts LIMIT 1", rnd)
            if not old:
                raise Refused("too_many")
            for table in ("boxes", "history"):
                self.db.execute(f"DELETE FROM {table} WHERE round = ? AND key = ?", (rnd, old["key"]))
            self.db.execute("UPDATE rounds SET evicted = ? WHERE id = ?", (self.bump(rnd), rnd))     # wer die Löschung verpasst hat, bekommt alles neu
        cells = json.dumps(sorted(cells, key=lambda c: (c[1], c[0])), separators=(",", ":"))
        if was and (was["cells"] != cells or was["gone"] != gone):
            self.db.execute("INSERT INTO history (round, key, title, cells, ts, by, gone) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (rnd, key, was["title"], was["cells"], was["ts"], was["by"], was["gone"]))
            self.db.execute("DELETE FROM history WHERE round = ? AND key = ? AND n NOT IN (SELECT n FROM history WHERE round = ? AND key = ? ORDER BY n DESC LIMIT ?)",
                            (rnd, key, rnd, key, HISTORY))
        self.db.execute("INSERT OR REPLACE INTO boxes (round, key, title, cells, ts, by, gone, rev) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (rnd, key, title, cells, ts, player["name"], int(gone), self.bump(rnd)))
        return {"t": "ok"}, {"boxes": [self.box(self.one("SELECT * FROM boxes WHERE round = ? AND key = ?", rnd, key))]}

    def add_drop(self, rnd, player, msg):
        return self.add_box(rnd, player, msg, gone=True)

    def add_vote(self, rnd, player, msg):
        thing, name, hand = number(msg.get("thing"), 1, 2 ** 53, "thing"), text(msg, "name", 80), msg.get("hand") is True
        if not self.one("SELECT 1 FROM things WHERE round = ? AND id = ?", rnd, thing):
            raise Refused("bad_thing")
        at = rnd, thing, player["id"]
        was = self.one("SELECT * FROM votes WHERE round = ? AND thing = ? AND player = ?", *at)
        if was and was["name"] == name and was["hand"] == hand:
            return {"t": "ok"}, None
        if was and was["hand"] and not hand:     # Gelesenes ersetzt nichts, was der Spieler selbst bestätigt hat
            return {"t": "old"}, None
        self.db.execute("INSERT OR REPLACE INTO votes (round, thing, player, lang, name, hand, rev) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (*at, player["lang"], name, int(hand), self.bump(rnd)))
        return {"t": "ok"}, {"votes": [self.vote(self.one("SELECT * FROM votes WHERE round = ? AND thing = ? AND player = ?", *at))]}

    def get_history(self, rnd, player, msg):
        rows = self.all("SELECT * FROM history WHERE round = ? AND key = ? ORDER BY n DESC", rnd, text(msg, "key", 80))
        return {"t": "history", "boxes": [self.box(r) for r in rows]}, None


class Server:
    DO = {"thing": Store.add_thing, "same": Store.add_same, "box": Store.add_box, "drop": Store.add_drop, "vote": Store.add_vote, "history": Store.get_history}

    def __init__(self, store):
        self.store, self.rooms = store, {}       # Runde -> {Verbindung: Nummer des Spielers}
        self.live = {}                           # Nummer des Spielers -> seine Verbindung, schon während des ersten Abgleichs
        self.waiting = {}                        # noch nicht angemeldet, älteste zuerst
        self.told = {}                           # Runde -> Nummern der Spieler, die alle zuletzt erfahren haben
        self.epoch = secrets.token_hex(4)        # je Start neu: Nach dem Zurückspielen einer Sicherung passen die rev der Hubs sonst scheinbar noch
        self.closing = set()

    def players(self, rnd):
        here = set(self.rooms.get(rnd, {}).values())
        return [{"id": p["id"], "name": p["name"], "lang": p["lang"], "on": p["id"] in here, "age": max(0, now() - p["seen"])}
                for p in self.store.all("SELECT * FROM players WHERE round = ? ORDER BY id", rnd)]

    def rev(self, rnd):
        return self.store.one("SELECT rev FROM rounds WHERE id = ?", rnd)["rev"]

    def tell(self, rnd, part, rev=None):
        """An alle in der Runde, ohne auf langsame zu warten. Wer zu weit zurückliegt, wird getrennt und holt es beim nächsten Verbinden nach."""
        room = self.rooms.get(rnd, {})
        for ws in [w for w in room if w.transport.get_write_buffer_size() > MAX_BEHIND]:
            ws.transport.abort()
        broadcast(room, json.dumps({"t": "state", "rev": self.rev(rnd) if rev is None else rev, **part}))

    def tell_players(self, rnd):
        there = self.players(rnd)
        self.told[rnd] = {p["id"] for p in there}
        self.tell(rnd, {"players": there})

    def close(self, ws, code, why):
        task = asyncio.create_task(shut(ws, code, why))
        self.closing.add(task)
        task.add_done_callback(self.closing.discard)

    async def handle(self, ws):
        while len(self.waiting) >= MAX_WAITING:
            old = next(iter(self.waiting))
            del self.waiting[old]
            old.transport.abort()
        self.waiting[ws] = True
        rnd = player = None
        try:
            try:
                msg = self.parse(await asyncio.wait_for(ws.recv(), HELLO_S))
                if msg.get("t") != "hello":
                    raise Refused("hello_first")
                if msg.get("v") != PROTO:
                    raise Refused("version")
                since = number(msg.get("since", 0), 0, 2 ** 53, "since")
                rnd, player = self.store.login(msg)
            except Refused as e:
                if str(e) == "denied":
                    await asyncio.sleep(DENY_S)
                await send(ws, {"t": "error", "why": str(e), "v": PROTO})
                await shut(ws, 1008, str(e))
                return
            except TimeoutError:
                await shut(ws, 1008, "hello_first")
                return
            self.waiting.pop(ws, None)
            if old := self.live.get(player["id"]):
                self.close(old, REPLACED, "replaced")
            self.live[player["id"]] = ws
            if not await self.catch_up(ws, rnd, player, since if msg.get("epoch") == self.epoch else 0):
                return
            log.info("Runde %s: Spieler %d da (%d verbunden)", rnd["id"], player["id"], len(self.rooms[rnd["id"]]))
            await self.serve(ws, rnd["id"], player)
        except (ConnectionClosed, Gone):
            pass
        except Exception:                        # noqa: BLE001 - die Bibliothek meldet hier nichts mehr, siehe command()
            log.exception("Verbindung abgebrochen")
            await shut(ws, 1011, "error")
        finally:
            self.waiting.pop(ws, None)
            if player is not None:
                self.leave(ws, rnd["id"], player["id"])

    def leave(self, ws, rnd, player):
        if self.live.get(player) is ws:
            del self.live[player]
        if self.rooms.get(rnd, {}).pop(ws, None):
            try:
                self.store.db.execute("UPDATE players SET seen = ? WHERE id = ?", (now(), player))
                self.tell_players(rnd)
            except sqlite3.Error as e:
                log.error("Runde %s: Abmelden nicht gespeichert: %s", rnd, e)
            log.info("Runde %s: Spieler %d weg", rnd, player)
        if not self.rooms.get(rnd):
            self.rooms.pop(rnd, None)

    async def catch_up(self, ws, rnd, player, since):
        """Verpasstes schicken, so schnell der Hub es abholt. Was währenddessen dazukommt, folgt hinterher. -> dabei?"""
        rid, now_rev = rnd["id"], self.rev(rnd["id"])
        full = since == 0 or since > now_rev or since < rnd["evicted"]
        at = 0 if full else since
        await send(ws, {"t": "welcome", "v": PROTO, "round": rnd["name"], "game": rnd["game"], "player": player["id"], "full": full})
        while (last := self.rev(rid)) != at:
            for part in self.store.since(rid, at, last):
                await send(ws, {"t": "state", "rev": 0, **part})     # erst "ready" bestätigt den Stand: Reißt es vorher ab, kommt alles noch einmal
            at = last
        # Ab hier ohne await: Zwischen dem letzten Blick auf rev und dem Eintrag in den Raum darf nichts dazwischenkommen
        if self.live.get(player["id"]) is not ws:                    # inzwischen woanders angemeldet
            return False
        if self.store.one("SELECT evicted FROM rounds WHERE id = ?", rid)["evicted"] > now_rev:
            await shut(ws, 1012, "again")        # eine schon geschickte Kiste ist spurlos weg: Beim nächsten Versuch kommt alles neu
            return False
        broadcast([ws], json.dumps({"t": "ready", "rev": at, "epoch": self.epoch}))
        self.rooms.setdefault(rid, {})[ws] = player["id"]
        self.tell_players(rid)
        return True

    @staticmethod
    def parse(raw):
        try:
            msg = json.loads(raw) if isinstance(raw, str) else None
        except (ValueError, RecursionError):
            msg = None
        if not isinstance(msg, dict):
            raise Refused("bad_message")
        return msg

    async def serve(self, ws, rnd, player):
        left, at = BURST, time.monotonic()
        async for raw in ws:
            if self.live.get(player["id"]) is not ws:                # ersetzt: Was noch im Eingang lag, zählt nicht mehr
                await shut(ws, REPLACED, "replaced")                 # selbst, sonst schließt die Bibliothek mit 1000, und der Hub verbindet neu
                return
            left, at = min(BURST, left + (time.monotonic() - at) * PER_S), time.monotonic()
            left -= 1
            if left < 0:
                await send(ws, {"t": "error", "why": "too_fast"})
                await shut(ws, 1008, "too_fast")
                return
            ref = None
            try:
                msg = self.parse(raw)
                ref = msg.get("ref") if type(msg.get("ref")) is int else None
                do = self.DO.get(msg["t"]) if isinstance(msg.get("t"), str) else None
                if not do:
                    raise Refused("bad_message")
                with self.store:
                    if not self.store.one("SELECT 1 FROM players WHERE id = ?", player["id"]):
                        raise Refused("denied")
                    answer, news = do(self.store, rnd, player, msg)
                    rev = self.store.one("SELECT rev FROM rounds WHERE id = ?", rnd)["rev"]
            except Refused as e:
                answer, news = {"t": "error", "why": str(e)}, None
            except sqlite3.Error as e:           # Platte voll, Datei gesperrt: Der Hub versucht es später noch einmal
                log.error("Runde %s: Speichern gescheitert: %s", rnd, e)
                answer, news = {"t": "error", "why": "storage"}, None
            if news:
                self.tell(rnd, news, rev)
            await send(ws, {**answer, **({"ref": ref} if ref is not None else {})})

    async def watch(self):
        """Entfernte Spieler trennen."""
        while True:
            await asyncio.sleep(GONE_S)
            for rnd, room in list(self.rooms.items()):
                try:
                    there = {p["id"] for p in self.store.all("SELECT id FROM players WHERE round = ?", rnd)}
                    if there != self.told.get(rnd):
                        self.tell_players(rnd)
                except sqlite3.Error as e:
                    log.error("Runde %s nicht lesbar: %s", rnd, e)
                    continue
                for ws in [w for w, p in room.items() if p not in there]:
                    self.close(ws, 1008, "denied")


def health(ws, request):
    if request.path == "/health":
        return ws.respond(HTTPStatus.OK, "ok\n")


def listen(store, host, port):
    server = Server(store)
    # Ein Browser schickt immer Origin, ein Hub nie: Fremde Webseiten kommen so gar nicht erst herein
    return server, serve(server.handle, host, port, max_size=MAX_MSG, origins=[None], process_request=health, server_header=None,
                         open_timeout=HELLO_S, close_timeout=CLOSE_S)


async def main(path, port):
    server, listening = listen(Store(path), "", port)
    stop = asyncio.Event()
    for s in (signal.SIGTERM, signal.SIGINT):
        try:
            asyncio.get_running_loop().add_signal_handler(s, stop.set)
        except NotImplementedError:              # Windows
            pass
    socket = await listening
    watch = asyncio.create_task(server.watch())
    log.info("Koop-Server hört auf Port %d (Protokoll %d)", port, PROTO)
    await stop.wait()
    watch.cancel()
    await end(socket)


async def end(socket):
    """Beenden, ohne auf Hubs zu warten, die nichts mehr abholen. Docker gibt dafür zehn Sekunden."""
    socket.close()
    done = asyncio.ensure_future(socket.wait_closed())
    if not (await asyncio.wait([done], timeout=CLOSE_S + 1))[0]:
        for ws in list(socket.all_connections):
            ws.transport.abort()
        await asyncio.wait([done], timeout=CLOSE_S)


def command(argv=None):
    p = argparse.ArgumentParser(description="Koop-Server für Tablet Deck. Ohne Befehl läuft der Server.")
    p.add_argument("--db", default=os.environ.get("KOOP_DB") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "koop.db"))
    sub = p.add_subparsers(dest="cmd")
    new = sub.add_parser("neu", help="Runde anlegen, zeigt die Einladung")
    new.add_argument("name")
    new.add_argument("--spiel", required=True, help="Kennung des Spiels im Hub, z. B. enshrouded")
    sub.add_parser("liste", help="Runden und Spieler zeigen")
    sub.add_parser("einladung", help="neue Einladung, die alte gilt nicht mehr").add_argument("runde")
    sub.add_parser("raus", help="Spieler entfernen").add_argument("spieler", type=int)
    a = p.parse_args(argv)
    if not a.cmd:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
        logging.getLogger("websockets").setLevel(logging.CRITICAL)       # sonst ein Traceback je Portscan
        asyncio.run(main(a.db, int(os.environ.get("KOOP_PORT", "8770"))))
        return 0
    with contextlib.closing(Store(a.db)) as store:
        return manage(store, a, os.environ.get("KOOP_URL", "ws://localhost:8770").rstrip("/"))


def manage(store, a, url):
    if a.cmd == "neu":
        rnd, secret = store.create(a.name, a.spiel)
        print(f"Runde {rnd} angelegt. Einladung (geheim, nur an Mitspieler):\n{url}/#{rnd}.{secret}")
    elif a.cmd == "einladung":
        secret = store.invite(a.runde)
        print(f"{url}/#{a.runde}.{secret}" if secret else "Diese Runde gibt es nicht.")
        return 0 if secret else 1
    elif a.cmd == "raus":
        there = store.remove(a.spieler)
        print("Entfernt. Die Einladung gilt weiter, bei Bedarf mit „einladung“ erneuern." if there else "Diesen Spieler gibt es nicht.")
        return 0 if there else 1
    else:
        for r in store.all("SELECT * FROM rounds"):
            n = store.one("SELECT (SELECT COUNT(*) FROM boxes WHERE round = ?1 AND gone = 0) b, (SELECT COUNT(*) FROM things WHERE round = ?1) t", r["id"])
            print(f"{r['id']}  {r['name']} ({r['game']}): {n['b']} Kisten, {n['t']} Dinge")
            for q in store.all("SELECT * FROM players WHERE round = ? ORDER BY id", r["id"]):
                print(f"    {q['id']}  {q['name']} ({q['lang']}), zuletzt {time.strftime('%d.%m.%Y %H:%M', time.localtime(q['seen'] / 1000))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(command())
