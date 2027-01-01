"""Koop-Server: gleicht Kisten zwischen den Hubs einer Spielrunde ab. Läuft für sich, ohne den Hub (server/README.md).

Der Server versteht nichts vom Spiel: Er speichert, vergibt Nummern und verteilt. Symbole vergleicht der Hub, Namen zählt der Hub aus.
Person = ein Discord-Konto (discord_login.py), mit einem oder mehreren Geräten. Ein Gerät ist ein Hub mit eigenem Schlüssel.
Runde = ein Spiel und eine Welt. Wer sie anlegt, leitet sie; hinein kommt man nur mit Einladung.

Nachrichten sind JSON mit "t"; "ref" aus einer Nachricht steht in der Antwort darauf.
Anmelden, als erste Nachricht
  login   v, key: neues Gerät. key denkt sich der Hub aus und speichert ihn vorher. Antwort login mit url (im Browser öffnen) und code (im Hub anzeigen),
          nach dem Anmelden account. Geht das verloren: hello mit demselben key versuchen
  hello   v, key: bekanntes Gerät. Antwort account oder error denied
          Bis account und nach enter bis ready nichts weiter schicken, sonst nie mehr als 100 Nachrichten ohne Antwort
  account name, person, devices (Zahl der Geräte), limit, own (eigene Runden), rounds [{id, name, game, lead, players}]. Kommt von selbst wieder, wenn sich daran etwas ändert
Runden verwalten
  create  name, game -> ok mit round und invite. Die Einladung kennt danach nur noch der Hub, der Server speichert eine Prüfsumme
  join    invite; leave round; und nur für die Leitung: rename round, name; invite round (die alte gilt nicht mehr); kick round, person (die Einladung
          gilt danach auch nicht mehr); delete round
  logout, logout_others  dieses Gerät oder alle anderen abmelden
  forget_me  Person, Geräte, Stimmen und eigene Runden löschen
Problem melden
  report  n, last, data (Base64), ab n 1 auch report: ein Paket in Teilen, der Reihe nach -> ok mit report (Nummer). Nur der Betreiber kann es lesen
Mitspielen, je Verbindung in höchstens einer Runde
  enter   round, lang (zwei Buchstaben), since und epoch vom letzten Mal -> welcome, state (things, boxes, votes, pins, bags, players; mehrere hintereinander), ready.
          welcome nennt in can, was dieser Server über Kisten hinaus kann ("pins", "bags"). Ein älterer nennt nichts
          Jede Änderung einer Runde bekommt die nächste Nummer rev, nach einer Unterbrechung kommt alles ab since.
          ready nennt rev und epoch. Der Hub speichert beide nur zusammen und erst dann: Reißt der Abgleich vorher ab, beginnt er sonst mitten im neuen Stand.
          welcome mit full: Der Hub verwirft seinen Stand der Runde und bekommt alles neu, auch die Nummern der Dinge können andere sein
  away    Runde verlassen, ohne auszutreten. closed (vom Server): Runde gelöscht oder entfernt worden
  thing   icon (JPEG, Base64), seen: höchste rev eines Dings, die der Hub kennt. Kennt er nicht alle, kommt "stale": erst vergleichen, dann noch einmal
  same    a, b: zwei Dinge sind dasselbe
  box     key, title, cells [[Spalte, Zeile, Ding, Menge oder null]], age: Alter der Lesung in ms (die Uhren der PCs gehen verschieden).
          Zurück kommt außerdem by: Nummer der Person. Ihr Name steht in players, fehlt sie dort, war es ein früherer Mitspieler
  drop    key, age: Kiste gibt es nicht mehr
  vote    thing, name, hand: So heißt das Ding in der Sprache des Spielers; hand = von Hand bestätigt.
          Stimmen zählen nur, wenn der Spieler in players steht und dort dieselbe Sprache hat
  history key: frühere Stände einer Kiste
  pin     key (vom Hub vergeben), label, text (Notiz, darf fehlen), map (/spiel/maps/karte), lng, lat: Stelle auf der Karte. Ändern darf sie nur, wer sie setzte
  unpin   key: weg. Darf auch, wer die Runde leitet
  bag     cells wie bei box, age: eigener Rucksack, je Person einer. cells null: nicht mehr zeigen
Schließt der Server mit 4001, hat sich dasselbe Gerät noch einmal verbunden: nicht von selbst neu verbinden."""
import argparse
import asyncio
import base64
import binascii
import contextlib
import hashlib
import hmac
import ipaddress
import json
import logging
import os
import re
import secrets
import signal
import sqlite3
import sys
import time
from http import HTTPStatus

from websockets.asyncio.server import ServerConnection, broadcast, serve
from websockets.datastructures import Headers
from websockets.exceptions import ConnectionClosed
from websockets.http11 import Response

import discord_login

log = logging.getLogger("koop")
PROTO = 1
MAX_MSG = 32 * 1024             # Die größte echte Nachricht ist ein Symbol mit rund 14 KB
MAX_ICON = 10 * 1024
MAX_PINS, MAX_NOTE = 300, 2000  # Stellen je Runde, Zeichen einer Notiz dazu
MAX_THINGS, MAX_BOXES, MAX_CELLS, MAX_PLAYERS = 1500, 200, 400, 16
MAX_ROUNDS = 3                  # eigene Runden je Person, solange der Betreiber nichts anderes einstellt (Befehl grenze)
MAX_JOINED, MAX_DEVICES = 50, 10                # je Person
MAX_HERE = 3                    # Geräte einer Person gleichzeitig verbunden, damit wenige Konten nicht alle Plätze belegen
MAX_PERSONS, MAX_LIVE = 5000, 200               # Personen insgesamt, verbundene Hubs
MAX_DB = 2 * 1024 ** 3          # Bytes. Danach gibt es keine neuen Runden, Kisten, Dinge und Personen mehr
RESERVE = 1.25                  # bis zum so Vielfachen davon bleiben vorhandene Kisten aktuell
MAX_WAITING = 50                # Verbindungen, die sich noch nicht vorgestellt haben. Wird es enger, fliegt die älteste
MAX_BEHIND = 4 * 1024 * 1024    # so viele Bytes darf ein Hub mit dem Abholen zurückliegen, dann wird er getrennt
MAX_REPORTS, MAX_A_DAY, MAX_MINE = 200, 5, 20   # Meldungen insgesamt, je Person am Tag und je Person, solange sie hier liegen
MAX_PARTS, MAX_PART = 80, 21000                 # eine Meldung: höchstens so viele Teile mit so vielen Bytes
REPORT_DAYS = 30                # danach werden sie gelöscht
HISTORY = 10                    # frühere Stände je Kiste
HELLO_S = 5                     # so schnell muss sich ein Hub vorstellen
DENY_S = 1                      # Bremse nach einem falschen Schlüssel
BURST, PER_S = 2500, 10         # Nachrichten: so viele auf einmal (erster Abgleich), so viele je Sekunde kommen dazu
MAX_AGE = 30 * 24 * 3600 * 1000
GONE_S = 5                      # so oft wird nachgesehen, ob ein Spieler entfernt wurde
CLOSE_S = 3
MAX_BUFFERS = 64 * 1024 * 1024  # alle Rückstände zusammen. Darüber fliegen die, die mehr als SMALL zurückliegen
SMALL = 256 * 1024
MAX_UNREAD = 200                # so viele Nachrichten darf ein Hub vorausschicken, ohne auf Antworten zu warten; vor dem Anmelden MAX_EARLY
MAX_EARLY = 4
TELL_S = 1                      # Änderungen an Runden und Mitspielern so lange sammeln
SEND_S = 60                     # so lange darf ein Hub eine Nachricht liegen lassen
REPLACED = 4001
HTTP_S = 25                     # so lange darf der Rückweg von Discord dauern, mit allen Anfragen dorthin
GAME = re.compile(r"[a-z0-9][a-z0-9-]{0,59}")
KEY = re.compile(r"[\w-]{32,80}", re.A)
LANG = re.compile(r"[a-z]{2}")
MAP = re.compile(r"/[a-z0-9-]{1,80}/maps/[a-z0-9-]{1,80}")
PIN = re.compile(r"[\w-]{8,40}", re.A)
THINGS_AT_ONCE, BOXES_AT_ONCE, VOTES_AT_ONCE = 40, 20, 500      # je Nachricht, damit sie unter 1 MB bleibt

SCHEMA = """
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS persons (id INTEGER PRIMARY KEY AUTOINCREMENT, discord TEXT NOT NULL UNIQUE, name TEXT NOT NULL, rounds INTEGER,
  blocked INTEGER NOT NULL DEFAULT 0, created INTEGER NOT NULL, seen INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS devices (id INTEGER PRIMARY KEY AUTOINCREMENT, person INTEGER NOT NULL, key TEXT NOT NULL UNIQUE, seen INTEGER NOT NULL);
CREATE INDEX IF NOT EXISTS devices_person ON devices (person);
CREATE TABLE IF NOT EXISTS rounds (id TEXT PRIMARY KEY, name TEXT NOT NULL, game TEXT NOT NULL, lead INTEGER NOT NULL, secret TEXT NOT NULL,
  created INTEGER NOT NULL, rev INTEGER NOT NULL DEFAULT 0, evicted INTEGER NOT NULL DEFAULT 0);
CREATE INDEX IF NOT EXISTS rounds_lead ON rounds (lead);
CREATE TABLE IF NOT EXISTS members (round TEXT, person INTEGER, lang TEXT NOT NULL, seen INTEGER NOT NULL, PRIMARY KEY (round, person));
CREATE INDEX IF NOT EXISTS members_person ON members (person);
CREATE TABLE IF NOT EXISTS things (round TEXT, id INTEGER, icon BLOB NOT NULL, same INTEGER, rev INTEGER NOT NULL, PRIMARY KEY (round, id));
CREATE TABLE IF NOT EXISTS boxes (round TEXT, key TEXT, title TEXT NOT NULL, cells TEXT NOT NULL, ts INTEGER NOT NULL, by INTEGER NOT NULL,
  gone INTEGER NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (round, key));
CREATE TABLE IF NOT EXISTS history (n INTEGER PRIMARY KEY AUTOINCREMENT, round TEXT, key TEXT, title TEXT, cells TEXT, ts INTEGER, by INTEGER, gone INTEGER);
CREATE INDEX IF NOT EXISTS history_box ON history (round, key, n);
CREATE TABLE IF NOT EXISTS votes (round TEXT, thing INTEGER, player INTEGER, lang TEXT, name TEXT NOT NULL, hand INTEGER NOT NULL, rev INTEGER NOT NULL,
  PRIMARY KEY (round, thing, player));
CREATE TABLE IF NOT EXISTS pins (round TEXT, key TEXT, person INTEGER NOT NULL, label TEXT NOT NULL, text TEXT NOT NULL, map TEXT NOT NULL, lng REAL NOT NULL, lat REAL NOT NULL,
  ts INTEGER NOT NULL, gone INTEGER NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (round, key));
CREATE TABLE IF NOT EXISTS bags (round TEXT, person INTEGER, cells TEXT, ts INTEGER NOT NULL, rev INTEGER NOT NULL, PRIMARY KEY (round, person));
CREATE TABLE IF NOT EXISTS reports (id INTEGER PRIMARY KEY AUTOINCREMENT, person INTEGER NOT NULL, created INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS report_parts (report INTEGER, n INTEGER, data BLOB NOT NULL, PRIMARY KEY (report, n));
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


class Conn(ServerConnection):
    """Zwei Grenzen, die der Bibliothek fehlen: Viele winzige Nachrichten aus einem Paket landen dort alle im Speicher, und Antworten auf Pings
    stauen sich ohne Ende, wenn die Gegenseite nicht liest."""
    behind = None                                # Server.behind, sobald angemeldet
    stuck = None                                 # läuft, solange die Gegenseite nichts abholt

    def pause_writing(self):
        super().pause_writing()
        self.stuck = asyncio.get_running_loop().call_later(SEND_S, self.transport.abort)      # der Ping der Bibliothek hängt dann selbst fest

    def resume_writing(self):
        super().resume_writing()
        self.stuck.cancel()

    def data_received(self, data):
        super().data_received(data)
        unread = getattr(self, "recv_messages", None)
        late = self.behind(self) if self.behind else self.transport.get_write_buffer_size() > SMALL
        if late or unread and len(unread.frames) > (MAX_UNREAD if self.behind else MAX_EARLY):
            while unread and len(unread.frames) > 1:                 # sonst liegt alles da, bis der Handler fertig ist. Auf eine wartet vielleicht gerade jemand
                unread.frames.queue.pop()
            self.transport.abort()


class Store:
    def __init__(self, path):
        self.db = sqlite3.connect(path, isolation_level=None, timeout=5)
        self.close = self.db.close
        self.news = []                           # (Runde, was sich dort nebenbei geändert hat): Der Server sagt es den Verbundenen
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")          # die Befehle unten laufen neben dem Server
        self.db.execute("PRAGMA synchronous=NORMAL")        # bei Stromausfall fehlt höchstens das Letzte, die Datei bleibt heil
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

    # -------- Personen und Geräte
    def room_left(self, spare=1):
        """spare: Reserve, damit bei vollem Speicher wenigstens das Vorhandene aktuell bleibt."""
        used = self.one("PRAGMA page_count")[0] - self.one("PRAGMA freelist_count")[0]       # Gelöschtes bleibt in der Datei, wird aber wieder benutzt
        if used * self.one("PRAGMA page_size")[0] > MAX_DB * spare:
            raise Refused("full")

    def default(self):
        r = self.one("SELECT value FROM settings WHERE name = 'rounds'")
        return r["value"] if r else MAX_ROUNDS

    def sign_in(self, discord, name, key):
        """Discord sagt, wer es ist: Person und Gerät eintragen -> wie device()"""
        with self:
            p = self.one("SELECT * FROM persons WHERE discord = ?", discord)
            if p and p["blocked"]:
                raise Refused("blocked")
            if p:
                pid = p["id"]
                self.db.execute("UPDATE persons SET name = ?, seen = ? WHERE id = ?", (name, now(), pid))
            else:
                self.room_left()
                if self.one("SELECT COUNT(*) n FROM persons")["n"] >= MAX_PERSONS:
                    raise Refused("full")
                pid = self.db.execute("INSERT INTO persons (discord, name, created, seen) VALUES (?, ?, ?, ?)", (discord, name, now(), now())).lastrowid
            self.db.execute("DELETE FROM devices WHERE key = ?", (digest(key),))             # derselbe Hub, jetzt mit einem anderen Konto
            self.db.execute("INSERT INTO devices (person, key, seen) VALUES (?, ?, ?)", (pid, digest(key), now()))
        return self.device(key)

    def signed_in(self, me):
        """Das neue Gerät darf bleiben: Erst jetzt weicht das am längsten nicht gesehene."""
        with self:
            self.db.execute("DELETE FROM devices WHERE person = ? AND id NOT IN (SELECT id FROM devices WHERE person = ? ORDER BY seen DESC, id DESC LIMIT ?)", (me["id"], me["id"], MAX_DEVICES))

    def not_signed_in(self, me):
        with self:
            self.db.execute("DELETE FROM devices WHERE id = ?", (me["device"],))

    def device(self, key):
        d = self.one("SELECT d.id device, p.* FROM devices d JOIN persons p ON p.id = d.person WHERE d.key = ?", digest(key))
        if not d:
            raise Refused("denied")
        if d["blocked"]:
            raise Refused("blocked")
        with self:
            self.db.execute("UPDATE devices SET seen = ? WHERE id = ?", (now(), d["device"]))
            self.db.execute("UPDATE persons SET seen = ? WHERE id = ?", (now(), d["id"]))
        return {"id": d["id"], "name": d["name"], "device": d["device"], "lang": ""}

    def allowed(self, me):
        """Gilt das Gerät noch? Der Betreiber sperrt mit einem Befehl, während die Verbindung steht."""
        d = self.one("SELECT p.blocked FROM devices d JOIN persons p ON p.id = d.person WHERE d.id = ?", me["device"])
        if not d or d["blocked"]:
            raise Refused("blocked" if d else "denied")

    def limit(self, person):
        p = self.one("SELECT rounds FROM persons WHERE id = ?", person)
        return self.default() if not p or p["rounds"] is None else p["rounds"]

    def in_round(self, rnd):
        return {m["person"] for m in self.all("SELECT person FROM members WHERE round = ?", rnd)}

    def near(self, person):
        """Die Person und alle, die mit ihr in einer Runde sind."""
        return {person} | {m["person"] for m in self.all("SELECT DISTINCT person FROM members WHERE round IN (SELECT round FROM members WHERE person = ?)", person)}

    # -------- Runden verwalten, je -> (Antwort, wen es betrifft)
    def mine(self, me, msg, lead=True):
        """Runde, in der die Person ist (lead: die sie leitet)."""
        r = self.one("SELECT r.* FROM rounds r JOIN members m ON m.round = r.id AND m.person = ? WHERE r.id = ?", me["id"], text(msg, "round", 40))
        if not r:
            raise Refused("no_round")
        if lead and r["lead"] != me["id"]:
            raise Refused("not_lead")
        return r["id"]

    def new_invite(self, rnd):
        secret = secrets.token_urlsafe(24)
        self.db.execute("UPDATE rounds SET secret = ? WHERE id = ?", (digest(secret), rnd))
        return f"{rnd}.{secret}"

    def create(self, me, msg):
        name, game = text(msg, "name", 40), text(msg, "game", 60)
        if not GAME.fullmatch(game):
            raise Refused("bad_game")
        self.room_left()
        if self.one("SELECT COUNT(*) n FROM rounds WHERE lead = ?", me["id"])["n"] >= self.limit(me["id"]):
            raise Refused("limit")
        self.may_join(me)
        rnd = secrets.token_hex(8)
        self.db.execute("INSERT INTO rounds (id, name, game, lead, secret, created) VALUES (?, ?, ?, ?, '', ?)", (rnd, name, game, me["id"], now()))
        self.db.execute("INSERT INTO members (round, person, lang, seen) VALUES (?, ?, '', ?)", (rnd, me["id"], now()))
        log.info("Person %d legt Runde %s an (%s)", me["id"], rnd, game)
        return {"t": "ok", "round": rnd, "invite": self.new_invite(rnd)}, {me["id"]}

    def may_join(self, me):
        if self.one("SELECT COUNT(*) n FROM members WHERE person = ?", me["id"])["n"] >= MAX_JOINED:
            raise Refused("too_many")

    def join(self, me, msg):
        rnd, _, secret = text(msg, "invite", 120).partition(".")
        r = self.one("SELECT * FROM rounds WHERE id = ?", rnd)
        if not hmac.compare_digest(digest(secret), r["secret"] if r else ""):
            raise Refused("bad_invite")
        there = self.in_round(rnd)
        if me["id"] in there:
            return {"t": "ok", "round": rnd}, set()
        if len(there) >= MAX_PLAYERS:
            raise Refused("round_full")
        self.may_join(me)
        self.db.execute("INSERT INTO members (round, person, lang, seen) VALUES (?, ?, '', ?)", (rnd, me["id"], now()))
        return {"t": "ok", "round": rnd}, there | {me["id"]}

    def out(self, rnd, person):
        self.db.execute("DELETE FROM members WHERE round = ? AND person = ?", (rnd, person))
        self.db.execute("DELETE FROM votes WHERE round = ? AND player = ?", (rnd, person))
        pins = self.all("SELECT key FROM pins WHERE round = ? AND person = ? AND gone = 0", rnd, person)      # was er zeigte, geht mit ihm. Die Zeilen bleiben: Auch wer gerade fort ist, erfährt es
        pins = [self.unpinned(rnd, p["key"]) for p in pins]
        bags = [self.bagged(rnd, person, None, now())] if self.one("SELECT 1 FROM bags WHERE round = ? AND person = ? AND cells IS NOT NULL", rnd, person) else []
        if pins or bags:
            self.news.append((rnd, {"pins": pins, "bags": bags}))

    def leave(self, me, msg):
        rnd = self.mine(me, msg, lead=False)
        if self.one("SELECT lead FROM rounds WHERE id = ?", rnd)["lead"] == me["id"]:
            raise Refused("lead_stays")          # sonst gehört sie niemandem mehr: löschen
        there = self.in_round(rnd)
        self.out(rnd, me["id"])
        return {"t": "ok"}, there

    def rename(self, me, msg):
        rnd = self.mine(me, msg)
        self.db.execute("UPDATE rounds SET name = ? WHERE id = ?", (text(msg, "name", 40), rnd))
        return {"t": "ok"}, self.in_round(rnd)

    def invite(self, me, msg):
        return {"t": "ok", "invite": self.new_invite(self.mine(me, msg))}, set()

    def kick(self, me, msg):
        rnd, person = self.mine(me, msg), number(msg.get("person"), 1, 2 ** 53, "person")
        there = self.in_round(rnd)
        if person == me["id"] or person not in there:
            raise Refused("bad_person")
        self.out(rnd, person)
        return {"t": "ok", "invite": self.new_invite(rnd)}, there

    def remove(self, rnd):
        there = self.in_round(rnd)
        for table in ("things", "boxes", "history", "votes", "pins", "bags", "members"):
            self.db.execute(f"DELETE FROM {table} WHERE round = ?", (rnd,))
        self.db.execute("DELETE FROM rounds WHERE id = ?", (rnd,))
        return there

    def delete(self, me, msg):
        rnd = self.mine(me, msg)
        log.info("Person %d löscht Runde %s", me["id"], rnd)
        return {"t": "ok"}, self.remove(rnd)

    def logout(self, me, msg):
        self.db.execute("DELETE FROM devices WHERE id = ?", (me["device"],))
        return {"t": "ok"}, {me["id"]}

    def logout_others(self, me, msg):
        self.db.execute("DELETE FROM devices WHERE person = ? AND id != ?", (me["id"], me["device"]))
        return {"t": "ok"}, {me["id"]}

    def forget_me(self, me, msg):
        hit = self.forget(me["id"])
        log.info("Person %d hat sich gelöscht", me["id"])
        return {"t": "ok"}, hit

    def forget(self, person):
        hit = {person}
        for r in self.all("SELECT id FROM rounds WHERE lead = ?", person):
            hit |= self.remove(r["id"])
        for m in self.all("SELECT round FROM members WHERE person = ?", person):
            hit |= self.in_round(m["round"])
            self.out(m["round"], person)
        self.drop_reports("person = ?", person)
        self.db.execute("DELETE FROM devices WHERE person = ?", (person,))
        self.db.execute("DELETE FROM persons WHERE id = ?", (person,))
        return hit

    # -------- Problem melden
    def report(self, me, msg):
        """Der Inhalt bleibt für den Server ein Haufen Bytes, er sieht nie hinein."""
        n, data = number(msg.get("n"), 0, MAX_PARTS - 1, "part"), msg.get("data")
        if not isinstance(data, str) or len(data) > MAX_PART * 4 // 3 + 4:
            raise Refused("bad_data")
        try:
            data = base64.b64decode(data, validate=True)
        except (binascii.Error, ValueError):
            raise Refused("bad_data") from None
        if not data:
            raise Refused("bad_data")
        if n == 0:
            self.room_left()
            if self.one("SELECT COUNT(*) n FROM reports WHERE person = ? AND created > ?", me["id"], now() - 24 * 3600 * 1000)["n"] >= MAX_A_DAY:
                raise Refused("reports")
            if self.one("SELECT COUNT(*) n FROM reports WHERE person = ?", me["id"])["n"] >= MAX_MINE:
                raise Refused("reports_full")
            if self.one("SELECT COUNT(*) n FROM reports")["n"] >= MAX_REPORTS:
                raise Refused("full")
            rid = self.db.execute("INSERT INTO reports (person, created) VALUES (?, ?)", (me["id"], now())).lastrowid
        else:
            rid = number(msg.get("report"), 1, 2 ** 53, "report")
            if not self.one("SELECT 1 FROM reports WHERE id = ? AND person = ? AND done = 0", rid, me["id"]):
                raise Refused("bad_report")
            if self.one("SELECT COUNT(*) n FROM report_parts WHERE report = ?", rid)["n"] != n:
                raise Refused("bad_part")
        self.db.execute("INSERT INTO report_parts (report, n, data) VALUES (?, ?, ?)", (rid, n, data))
        if msg.get("last") is True:
            self.db.execute("UPDATE reports SET done = 1 WHERE id = ?", (rid,))
            log.info("Person %d meldet ein Problem, Nummer %d", me["id"], rid)
        return {"t": "ok", "report": rid}, None

    def drop_reports(self, where, *args):
        self.db.execute(f"DELETE FROM report_parts WHERE report IN (SELECT id FROM reports WHERE {where})", args)
        return self.db.execute(f"DELETE FROM reports WHERE {where}", args).rowcount

    def old_reports(self):
        """Nach REPORT_DAYS weg, abgebrochene nach einem Tag (so lange zählen sie für MAX_A_DAY)."""
        day = 24 * 3600 * 1000
        old = "created < ? OR done = 0 AND created < ?", now() - REPORT_DAYS * day, now() - day
        if self.one("SELECT 1 FROM reports WHERE " + old[0], *old[1:]):
            with self:
                self.drop_reports(*old)

    # -------- Stand
    @staticmethod
    def thing(r):
        return {"id": r["id"], "rev": r["rev"], "icon": base64.b64encode(r["icon"]).decode(), **({"same": r["same"]} if r["same"] else {})}

    def name(self, person):
        p = self.one("SELECT name FROM persons WHERE id = ?", person)
        return p["name"] if p else ""            # hat sich gelöscht

    @staticmethod
    def box(r):
        return {"key": r["key"], "title": r["title"], "cells": json.loads(r["cells"]), "age": max(0, now() - r["ts"]), "by": r["by"], "gone": bool(r["gone"])}

    @staticmethod
    def vote(r):
        return {"thing": r["thing"], "player": r["player"], "lang": r["lang"], "name": r["name"], "hand": bool(r["hand"])}

    @staticmethod
    def pin(r):
        return {"key": r["key"], "by": r["person"], "gone": bool(r["gone"]), "age": max(0, now() - r["ts"]), **({} if r["gone"] else {k: r[k] for k in ("label", "text", "map", "lng", "lat")})}

    @staticmethod
    def bag(r):
        return {"by": r["person"], "cells": json.loads(r["cells"]) if r["cells"] else None, "age": max(0, now() - r["ts"])}

    def since(self, rnd, rev, last):
        """Alles nach rev bis last als Nachrichtenteile, immer nur ein Teil im Speicher. Jede Änderung hat ihre eigene rev."""
        for table, shape, size in (("things", self.thing, THINGS_AT_ONCE), ("boxes", self.box, BOXES_AT_ONCE), ("votes", self.vote, VOTES_AT_ONCE),
                                   ("pins", self.pin, BOXES_AT_ONCE), ("bags", self.bag, BOXES_AT_ONCE)):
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
        self.room_left()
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

    def cells(self, rnd, msg):
        cells = msg.get("cells")
        if not isinstance(cells, list) or len(cells) > MAX_CELLS or not all(isinstance(c, list) and len(c) == 4 for c in cells):
            raise Refused("bad_cells")
        for c, r, t, n in cells:
            number(c, 0, 99, "cells"), number(r, 0, 99, "cells"), number(t, 1, 2 ** 53, "cells")
            n is None or number(n, 0, 10 ** 9, "cells")
        if len({(c[0], c[1]) for c in cells}) < len(cells):
            raise Refused("bad_cells")
        if not {c[2] for c in cells} <= {r["id"] for r in self.all("SELECT id FROM things WHERE round = ?", rnd)}:
            raise Refused("bad_thing")
        return cells

    @staticmethod
    def packed(cells):
        return json.dumps(sorted(cells, key=lambda c: (c[1], c[0])), separators=(",", ":"))

    def add_box(self, rnd, player, msg, gone=False):
        key, ts = text(msg, "key", 80), now() - number(msg.get("age"), 0, MAX_AGE, "age")
        was = self.one("SELECT * FROM boxes WHERE round = ? AND key = ?", rnd, key)
        if gone:
            if not was:
                raise Refused("bad_key")
            title, cells = was["title"], []
        else:
            title, cells = text(msg, "title", 80), self.cells(rnd, msg)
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
        cells = self.packed(cells)
        if not was:
            self.room_left()
        elif not gone:
            self.room_left(RESERVE)
        if was and (was["cells"] != cells or was["gone"] != gone):
            self.db.execute("INSERT INTO history (round, key, title, cells, ts, by, gone) VALUES (?, ?, ?, ?, ?, ?, ?)",
                            (rnd, key, was["title"], was["cells"], was["ts"], was["by"], was["gone"]))
            self.db.execute("DELETE FROM history WHERE round = ? AND key = ? AND n NOT IN (SELECT n FROM history WHERE round = ? AND key = ? ORDER BY n DESC LIMIT ?)",
                            (rnd, key, rnd, key, HISTORY))
        self.db.execute("INSERT OR REPLACE INTO boxes (round, key, title, cells, ts, by, gone, rev) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                        (rnd, key, title, cells, ts, player["id"], int(gone), self.bump(rnd)))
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
        if not was:
            self.room_left(RESERVE)
        self.db.execute("INSERT OR REPLACE INTO votes (round, thing, player, lang, name, hand, rev) VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (*at, player["lang"], name, int(hand), self.bump(rnd)))
        return {"t": "ok"}, {"votes": [self.vote(self.one("SELECT * FROM votes WHERE round = ? AND thing = ? AND player = ?", *at))]}

    def add_pin(self, rnd, player, msg):
        key, label, place = text(msg, "key", 40), text(msg, "label", 80, empty=True), text(msg, "map", 170)
        words, at = msg.get("text", ""), [msg.get("lng"), msg.get("lat")]
        if not PIN.fullmatch(key):
            raise Refused("bad_key")
        if not isinstance(words, str) or not (label or words.strip()) or len(words) > MAX_NOTE or not words.replace("\n", " ").isprintable():
            raise Refused("bad_text")
        if not MAP.fullmatch(place) or not all(type(v) in (int, float) and -360 <= v <= 360 for v in at):      # NaN und unendlich fallen auch heraus
            raise Refused("bad_map")
        was = self.one("SELECT * FROM pins WHERE round = ? AND key = ?", rnd, key)
        if was and was["person"] != player["id"]:
            raise Refused("not_yours")
        if was and was["gone"] and msg.get("new") is not True:      # nur geändert, und inzwischen nahm sie die Rundenleitung weg
            return {"t": "ok"}, None
        if was and not was["gone"] and (was["label"], was["text"], was["map"], was["lng"], was["lat"]) == (label, words, place, *at):
            return {"t": "ok"}, None
        if not was and self.one("SELECT COUNT(*) n FROM pins WHERE round = ?", rnd)["n"] >= MAX_PINS:
            old = self.one("SELECT key FROM pins WHERE round = ? AND gone = 1 ORDER BY ts LIMIT 1", rnd)
            if not old:
                raise Refused("too_many")
            self.db.execute("DELETE FROM pins WHERE round = ? AND key = ?", (rnd, old["key"]))
            self.db.execute("UPDATE rounds SET evicted = ? WHERE id = ?", (self.bump(rnd), rnd))     # wer die Löschung verpasst hat, bekommt alles neu
        self.room_left()
        self.db.execute("INSERT OR REPLACE INTO pins (round, key, person, label, text, map, lng, lat, ts, gone, rev) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 0, ?)",
                        (rnd, key, player["id"], label, words, place, *at, now(), self.bump(rnd)))
        return {"t": "ok"}, {"pins": [self.pin(self.one("SELECT * FROM pins WHERE round = ? AND key = ?", rnd, key))]}

    def add_unpin(self, rnd, player, msg):
        key = text(msg, "key", 40)
        was = self.one("SELECT p.*, r.lead FROM pins p JOIN rounds r ON r.id = p.round WHERE p.round = ? AND p.key = ?", rnd, key)
        if not was or was["gone"]:
            return {"t": "ok"}, None
        if player["id"] not in (was["person"], was["lead"]):
            raise Refused("not_yours")
        return {"t": "ok"}, {"pins": [self.unpinned(rnd, key)]}

    def unpinned(self, rnd, key):
        self.db.execute("UPDATE pins SET gone = 1, label = '', text = '', ts = ?, rev = ? WHERE round = ? AND key = ?", (now(), self.bump(rnd), rnd, key))
        return self.pin(self.one("SELECT * FROM pins WHERE round = ? AND key = ?", rnd, key))

    def bagged(self, rnd, person, cells, ts):
        self.db.execute("INSERT OR REPLACE INTO bags (round, person, cells, ts, rev) VALUES (?, ?, ?, ?, ?)", (rnd, person, cells, ts, self.bump(rnd)))
        return self.bag(self.one("SELECT * FROM bags WHERE round = ? AND person = ?", rnd, person))

    def add_bag(self, rnd, player, msg):
        was = self.one("SELECT * FROM bags WHERE round = ? AND person = ?", rnd, player["id"])
        if msg.get("cells") is None:
            if not was or was["cells"] is None:
                return {"t": "ok"}, None
            cells, ts = None, now()
        else:
            cells, ts = self.packed(self.cells(rnd, msg)), now() - number(msg.get("age"), 0, MAX_AGE, "age")
            if was and was["cells"] and was["ts"] > ts:
                return {"t": "old"}, None
            if not was:
                self.room_left()
            else:
                self.room_left(RESERVE)
        return {"t": "ok"}, {"bags": [self.bagged(rnd, player["id"], cells, ts)]}

    def get_history(self, rnd, player, msg):
        rows = self.all("SELECT * FROM history WHERE round = ? AND key = ? ORDER BY n DESC", rnd, text(msg, "key", 80))
        return {"t": "history", "boxes": [self.box(r) for r in rows]}, None


class Server:
    DO = {"thing": Store.add_thing, "same": Store.add_same, "box": Store.add_box, "drop": Store.add_drop, "vote": Store.add_vote, "history": Store.get_history,
          "pin": Store.add_pin, "unpin": Store.add_unpin, "bag": Store.add_bag}
    MANAGE = {"create": Store.create, "join": Store.join, "leave": Store.leave, "rename": Store.rename, "invite": Store.invite, "kick": Store.kick,
              "delete": Store.delete, "forget_me": Store.forget_me, "logout": Store.logout, "logout_others": Store.logout_others, "report": Store.report}

    def __init__(self, store, url="", client="", secret=""):
        self.store, self.rooms = store, {}       # Runde -> {Verbindung: Nummer der Person}
        self.live = {}                           # Gerät -> seine Verbindung
        self.who = {}                            # Verbindung -> {"id": Person, "name", "device", "lang", "room": Runde oder None}
        self.waiting = {}                        # noch nicht angemeldet, älteste zuerst
        self.news, self.timer = set(), None      # Personen, denen noch jemand ihren neuen Stand sagen muss
        self.left = {}                           # Person -> (so viele Nachrichten darf sie noch, seit wann): gilt über alle Geräte und Verbindungen
        self.version = store.one("PRAGMA data_version")[0]
        self.epoch = secrets.token_hex(4)        # je Start neu: Nach dem Zurückspielen einer Sicherung passen die rev der Hubs sonst scheinbar noch
        self.closing = set()
        self.logins = discord_login.Logins(url, client, secret, store.sign_in)

    def players(self, rnd):
        here = set(self.rooms.get(rnd, {}).values())
        return [{"id": p["id"], "name": p["name"], "lang": p["lang"], "on": p["id"] in here, "age": max(0, now() - p["seen"])}
                for p in self.store.all("SELECT p.id, p.name, m.lang, m.seen FROM members m JOIN persons p ON p.id = m.person WHERE m.round = ? ORDER BY p.id", rnd)]

    def account(self, me):
        rounds = self.store.all("SELECT r.* FROM rounds r JOIN members m ON m.round = r.id WHERE m.person = ? ORDER BY r.created, r.id", me["id"])
        devices = self.store.one("SELECT COUNT(*) n FROM devices WHERE person = ?", me["id"])["n"]
        return {"t": "account", "person": me["id"], "name": self.store.name(me["id"]), "devices": devices, "limit": self.store.limit(me["id"]), "own": sum(r["lead"] == me["id"] for r in rounds),
                "rounds": [{"id": r["id"], "name": r["name"], "game": r["game"], "lead": r["lead"] == me["id"], "players": self.players(r["id"])} for r in rounds]}

    def changed(self, persons):
        """Wer nicht mehr zu seiner Runde gehört, fliegt gleich aus ihr. Den neuen Stand gibt es gesammelt, höchstens einmal je TELL_S."""
        for ws, me in list(self.who.items()):
            if me["id"] in persons and me["room"] and me["id"] not in self.store.in_round(me["room"]):
                self.give([ws], {"t": "closed", "round": me["room"]})
                self.leave(ws, me)
        self.news |= persons
        if self.news and not self.timer:
            self.timer = asyncio.get_running_loop().call_later(TELL_S, self.tell_news)

    def tell_news(self):
        persons, self.news, self.timer = self.news, set(), None
        try:
            done, rooms = {}, set()
            for ws, me in list(self.who.items()):
                if me["id"] in persons:
                    if me["id"] not in done:
                        done[me["id"]] = self.account(me)
                    self.give([ws], done[me["id"]])
                    rooms.add(me["room"])
            for rnd in rooms - {None}:
                self.tell_players(rnd)
        except sqlite3.Error as e:
            log.error("Neuer Stand nicht lesbar: %s", e)

    def behind(self, ws):
        size = ws.transport.get_write_buffer_size()
        return size > MAX_BEHIND or size > SMALL and sum(w.transport.get_write_buffer_size() for w in self.who) > MAX_BUFFERS

    def give(self, hubs, msg):
        """Schicken, ohne auf langsame zu warten. Wer zu weit zurückliegt, wird getrennt und holt es beim nächsten Verbinden nach."""
        hubs = list(hubs)
        for ws in [w for w in hubs if self.behind(w)]:
            ws.transport.abort()
            hubs.remove(ws)
        broadcast(hubs, json.dumps(msg))

    def rev(self, rnd):
        return self.store.one("SELECT rev FROM rounds WHERE id = ?", rnd)["rev"]

    def tell(self, rnd, part, rev):
        """An alle in der Runde."""
        self.give(self.rooms.get(rnd, {}), {"t": "state", "round": rnd, "rev": rev, **part})

    def tell_players(self, rnd):
        if row := self.store.one("SELECT rev FROM rounds WHERE id = ?", rnd):       # sonst gerade gelöscht
            self.tell(rnd, {"players": self.players(rnd)}, row["rev"])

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
        me = None
        try:
            try:
                msg = self.parse(await asyncio.wait_for(ws.recv(), HELLO_S))
                if msg.get("t") not in ("hello", "login"):
                    raise Refused("hello_first")
                if msg.get("v") != PROTO:
                    raise Refused("version")
                if not KEY.fullmatch(key := text(msg, "key", 80)):
                    raise Refused("bad_key")
                found = await self.login(ws, key) if msg["t"] == "login" else self.store.device(key)
                try:
                    if len({m["device"] for m in self.who.values() if m["id"] == found["id"]} - {found["device"]}) >= MAX_HERE:
                        raise Refused("devices")
                    if len(self.live) >= MAX_LIVE and found["device"] not in self.live:
                        raise Refused("full")
                except Refused:
                    if msg["t"] == "login":      # sonst sammeln sich Geräte an, die es nicht gibt, und verdrängen echte
                        self.store.not_signed_in(found)
                    raise
                if msg["t"] == "login":          # neues Gerät, vielleicht neuer Name: Die anderen Hubs und die Mitspieler erfahren es
                    self.store.signed_in(found)
                    self.changed(self.store.near(found["id"]))
            except Refused as e:
                if str(e) == "denied":
                    await asyncio.sleep(DENY_S)
                await send(ws, {"t": "error", "why": str(e), "v": PROTO})
                await shut(ws, 1008, str(e))
                return
            except TimeoutError:
                await shut(ws, 1008, "hello_first")
                return
            except sqlite3.Error as e:
                log.error("Anmelden gescheitert: %s", e)
                await shut(ws, 1011, "storage")
                return
            self.waiting.pop(ws, None)
            if old := self.live.get(found["device"]):
                self.close(old, REPLACED, "replaced")
            me = {**found, "room": None}
            self.live[me["device"]], self.who[ws], ws.behind = ws, me, self.behind
            await send(ws, self.account(me))
            await self.serve(ws, me)
        except (ConnectionClosed, Gone):
            pass
        except Exception:                        # noqa: BLE001 - die Bibliothek meldet hier nichts mehr, siehe command()
            log.exception("Verbindung abgebrochen")
            await shut(ws, 1011, "error")
        finally:
            self.waiting.pop(ws, None)
            if me:
                if self.live.get(me["device"]) is ws:
                    del self.live[me["device"]]
                self.leave(ws, me)
                self.who.pop(ws, None)

    async def login(self, ws, key):
        """Neues Gerät: Adresse für den Browser schicken und warten, bis Discord Bescheid gibt -> wie Store.device()"""
        if not self.logins.ready:
            raise Refused("no_login")
        self.waiting.pop(ws, None)               # zählt jetzt zu den angefangenen Anmeldungen, die haben eine eigene Grenze
        one, url = self.logins.start(key, address(ws, ws.request)) or (None, None)
        if not one:
            raise Refused("too_fast")
        gone = asyncio.ensure_future(ws.wait_closed())
        try:
            await send(ws, {"t": "login", "url": url, "code": one.code, "seconds": discord_login.LOGIN_S})
            await asyncio.wait([one.done, gone], timeout=discord_login.LOGIN_S, return_when=asyncio.FIRST_COMPLETED)
            if one.done.cancelled() or not one.done.done():
                raise Refused("login_late")
            return one.done.result()
        except discord_login.Failed as e:
            raise Refused("login_" + str(e)) from None
        finally:
            gone.cancel()
            self.logins.drop(one)

    def leave(self, ws, me):
        """Aus dem Raum, die Person bleibt in der Runde."""
        rnd, me["room"] = me["room"], None
        if rnd and self.rooms.get(rnd, {}).pop(ws, None):
            try:
                self.store.db.execute("UPDATE members SET seen = ? WHERE round = ? AND person = ?", (now(), rnd, me["id"]))
                self.changed(self.store.in_round(rnd))
            except sqlite3.Error as e:
                log.error("Runde %s: Abmelden nicht gespeichert: %s", rnd, e)
        if rnd and not self.rooms.get(rnd):
            self.rooms.pop(rnd, None)

    async def enter(self, ws, me, msg):
        """In eine Runde gehen: Verpasstes schicken, so schnell der Hub es abholt. Was währenddessen dazukommt, folgt hinterher. -> Verbindung noch gut?"""
        lang, since = text(msg, "lang", 2), number(msg.get("since", 0), 0, 2 ** 53, "since")
        if not LANG.fullmatch(lang):
            raise Refused("bad_lang")
        self.leave(ws, me)
        with self.store as store:
            rid = store.mine(me, msg, lead=False)
            rnd = store.one("SELECT * FROM rounds WHERE id = ?", rid)
            if store.one("SELECT lang FROM members WHERE round = ? AND person = ?", rid, me["id"])["lang"] != lang:
                store.db.execute("DELETE FROM votes WHERE round = ? AND player = ?", (rid, me["id"]))       # eine Stimme je Ding: So bleibt ihre Zahl begrenzt
            store.db.execute("UPDATE members SET lang = ?, seen = ? WHERE round = ? AND person = ?", (lang, now(), rid, me["id"]))
        me["lang"], now_rev = lang, rnd["rev"]
        full = since == 0 or since > now_rev or since < rnd["evicted"] or msg.get("epoch") != self.epoch
        at = 0 if full else since
        await send(ws, {"t": "welcome", "round": rid, "full": full, "can": ["pins", "bags"]})
        while (last := self.store.one("SELECT rev FROM rounds WHERE id = ?", rid)) and last["rev"] != at:
            for part in self.store.since(rid, at, last["rev"]):
                if me["id"] not in self.store.in_round(rid):         # mittendrin entfernt: Wer langsam liest, bekäme sonst noch lange Neues
                    raise Refused("no_round")
                await send(ws, {"t": "state", "round": rid, "rev": 0, **part})       # erst "ready" bestätigt den Stand: Reißt es vorher ab, kommt alles noch einmal
            at = last["rev"]
        # Ab hier ohne await: Zwischen dem letzten Blick auf rev und dem Eintrag in den Raum darf nichts dazwischenkommen
        if self.live.get(me["device"]) is not ws:                    # inzwischen noch einmal verbunden
            await shut(ws, REPLACED, "replaced")
            return False
        if not last or me["id"] not in self.store.in_round(rid):     # inzwischen gelöscht oder entfernt
            raise Refused("no_round")
        if self.store.one("SELECT evicted FROM rounds WHERE id = ?", rid)["evicted"] > now_rev:
            await shut(ws, 1012, "again")        # eine schon geschickte Kiste ist spurlos weg: Beim nächsten Versuch kommt alles neu
            return False
        broadcast([ws], json.dumps({"t": "ready", "round": rid, "rev": at, "epoch": self.epoch}))
        self.rooms.setdefault(rid, {})[ws], me["room"] = me["id"], rid
        self.tell_players(rid)
        self.changed(self.store.in_round(rid))   # auch wer die Runde nur in der Übersicht sieht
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

    async def serve(self, ws, me):
        async for raw in ws:
            if self.live.get(me["device"]) is not ws:                # ersetzt: Was noch im Eingang lag, zählt nicht mehr
                await shut(ws, REPLACED, "replaced")                 # selbst, sonst schließt die Bibliothek mit 1000, und der Hub verbindet neu
                return
            left, at = self.left.get(me["id"], (BURST, 0))
            left = min(BURST, left + (time.monotonic() - at) * PER_S) - 1
            self.left[me["id"]] = max(left, 0), time.monotonic()
            if left < 0:
                await send(ws, {"t": "error", "why": "too_fast"})
                await shut(ws, 1008, "too_fast")
                return
            ref = news = hit = None
            try:
                msg = self.parse(raw)
                ref = msg.get("ref") if type(msg.get("ref")) is int else None
                kind, rnd = msg.get("t") if isinstance(msg.get("t"), str) else "", me["room"]
                self.store.allowed(me)
                if kind == "enter":
                    if not await self.enter(ws, me, msg):
                        return
                    answer = {"t": "ok"}
                elif kind == "away":
                    self.leave(ws, me)
                    answer = {"t": "ok"}
                elif kind in self.MANAGE:
                    self.store.news = []
                    with self.store:
                        answer, hit = self.MANAGE[kind](self.store, me, msg)
                    for at, part in self.store.news:
                        if self.rooms.get(at):
                            self.tell(at, part, self.rev(at))
                elif kind in self.DO:
                    with self.store:
                        if "round" in msg and (kind == "unpin" or kind == "bag" and msg.get("cells") is None):      # zurücknehmen geht auch von draußen
                            rnd = self.store.mine(me, msg, lead=False)
                        if not rnd or me["id"] not in self.store.in_round(rnd):
                            raise Refused("no_round")
                        answer, news = self.DO[kind](self.store, rnd, me, msg)
                        rev = self.rev(rnd)
                else:
                    raise Refused("bad_message")
            except Refused as e:
                answer = {"t": "error", "why": str(e)}
                if str(e) == "bad_invite":
                    await asyncio.sleep(DENY_S)
            except sqlite3.Error as e:           # Platte voll, Datei gesperrt: Der Hub versucht es später noch einmal
                log.error("Speichern gescheitert: %s", e)
                answer = {"t": "error", "why": "storage"}
            if news:
                self.tell(rnd, news, rev)
            if hit:
                self.changed(hit)
            if kind == "logout_others":
                self.look()
            await send(ws, {**answer, **({"ref": ref} if ref is not None else {})})
            if answer.get("why") in ("denied", "blocked") or kind in ("forget_me", "logout") and answer["t"] == "ok":
                await shut(ws, 1008, "denied")
                return

    async def watch(self):
        """Was der Betreiber mit einem Befehl ändert, kommt so auch bei den Verbundenen an."""
        while True:
            await asyncio.sleep(GONE_S)
            try:
                self.look()
            except Exception:                    # noqa: BLE001 - sonst wirkt bis zum nächsten Start keine Sperre mehr
                log.exception("Nachsehen gescheitert")

    def look(self):
        for ws, me in list(self.who.items()):
            try:
                self.store.allowed(me)
            except Refused as e:
                self.close(ws, 1008, str(e))
        version = self.store.one("PRAGMA data_version")[0]           # ändert sich nur, wenn jemand anderes schreibt, also ein Befehl
        if version != self.version:
            self.version = version
            self.changed({me["id"] for me in self.who.values()})
        size = {ws: ws.transport.get_write_buffer_size() for ws in self.who}
        if sum(size.values()) > MAX_BUFFERS:     # auch wer gerade nichts bekommt, belegt Speicher
            for ws in [w for w, n in size.items() if n > SMALL]:
                ws.transport.abort()
        self.logins.tidy()
        self.store.old_reports()
        for person, (left, at) in list(self.left.items()):           # wieder aufgefüllt: vergessen
            if left + (time.monotonic() - at) * PER_S >= BURST:
                del self.left[person]


HEAD = [("Cache-Control", "no-store"), ("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; base-uri 'none'; frame-ancestors 'none'"),
        ("Referrer-Policy", "no-referrer"), ("X-Content-Type-Options", "nosniff"), ("X-Robots-Tag", "noindex"), ("Content-Type", "text/html; charset=utf-8")]


def address(ws, request):
    """Woher jemand kommt, nur für die Bremse beim Anmelden: nie speichern, nie ins Log. Der letzte Eintrag stammt vom eigenen Proxy."""
    said = ",".join(request.headers.get_all("X-Forwarded-For")).rpartition(",")[2].strip()
    try:
        ip = ipaddress.ip_address(said or ws.remote_address[0])
    except ValueError:
        return "?"
    ip = getattr(ip, "ipv4_mapped", None) or ip
    return str(ip if ip.version == 4 else ipaddress.ip_network((ip, 64), strict=False))        # bei IPv6 hat jeder Anschluss ein ganzes Netz


def listen(store, host, port, url="", client="", secret=""):
    server = Server(store, url, client, secret)

    async def web(ws, request):
        """Alles, was kein Hub ist. None: weiter als WebSocket."""
        path = request.path.partition("?")[0]
        if path == "/health":
            return ws.respond(HTTPStatus.OK, "ok\n")
        if path == "/ip":                        # zum Prüfen des Proxys: zeigt jedem nur seine eigene
            return ws.respond(HTTPStatus.OK, address(ws, request) + "\n")
        if path in ("/login", "/login/discord") and server.logins.ready:
            status, head, body = await server.logins.page(request.path, request.headers)
            body = body.encode()
            return Response(status, HTTPStatus(status).phrase, Headers([*HEAD, *head, ("Content-Length", str(len(body))), ("Connection", "close")]), body)
        if "Upgrade" not in request.headers:
            return ws.respond(HTTPStatus.NOT_FOUND, "Tablet Deck\n")
    # Ohne Kompression: Sonst werden aus einem kleinen Paket Hunderte große Nachrichten im Speicher, auch ohne Anmeldung
    # Ein Browser schickt beim WebSocket immer Origin, ein Hub nie: Fremde Webseiten kommen so gar nicht erst herein
    return server, serve(server.handle, host, port, max_size=MAX_MSG, max_queue=16, compression=None, create_connection=Conn, origins=[None], process_request=web, server_header=None,
                         open_timeout=HTTP_S, close_timeout=CLOSE_S)


async def main(path, port):
    env = os.environ.get
    url = env("KOOP_URL", "").rstrip("/")
    server, listening = listen(Store(path), "", port, url, env("KOOP_DISCORD_ID", ""), env("KOOP_DISCORD_SECRET", ""))
    if not server.logins.ready:
        log.warning("KOOP_DISCORD_ID und KOOP_DISCORD_SECRET fehlen: Neue Geräte können sich nicht anmelden")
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
    sub.add_parser("personen", help="alle Personen mit Runden und Datenmenge")
    sub.add_parser("runden", help="alle Runden mit Mitspielern")
    sub.add_parser("zeig", help="Kisten und Namen einer Runde ansehen").add_argument("runde")
    limit = sub.add_parser("grenze", help="eigene Runden je Person: grenze standard 3, grenze 17 10, grenze 17 standard")
    limit.add_argument("wer")
    limit.add_argument("zahl")
    for name, what in (("sperren", "Person sperren, trennt sie nach wenigen Sekunden"), ("entsperren", "Sperre aufheben"), ("abmelden", "alle Geräte einer Person abmelden"),
                       ("vergessen", "Person mit allen eigenen Runden löschen")):
        sub.add_parser(name, help=what).add_argument("person", type=int)
    sub.add_parser("meldungen", help="gemeldete Probleme auflisten")
    for name, what in (("meldung", "Meldung als ZIP ausgeben, umleiten in eine Datei"), ("meldung-weg", "Meldung löschen")):
        sub.add_parser(name, help=what).add_argument("nummer", type=int)
    sub.add_parser("runde-weg", help="Runde löschen").add_argument("runde")
    a = p.parse_args(argv)
    if not a.cmd:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
        logging.getLogger("websockets").setLevel(logging.CRITICAL)       # sonst ein Traceback je Portscan
        asyncio.run(main(a.db, int(os.environ.get("KOOP_PORT", "8770"))))
        return 0
    with contextlib.closing(Store(a.db)) as store:
        with store:
            return manage(store, a)


def manage(store, a):
    def day(ms):
        return time.strftime("%d.%m.%Y %H:%M", time.localtime(ms / 1000))

    def size(where, *args):
        n = store.one(f"SELECT COUNT(*) n, COALESCE(SUM(LENGTH(icon)), 0) b FROM things WHERE {where}", *args)
        more = sum(store.one(f"SELECT COALESCE(SUM(LENGTH(cells)), 0) b FROM {table} WHERE {where}", *args)["b"] for table in ("boxes", "history"))
        more += store.one(f"SELECT COALESCE(SUM(LENGTH(text)), 0) b FROM pins WHERE {where}", *args)["b"]
        return f"{n['n']} Dinge, {(n['b'] + more) / 1e6:.1f} MB"
    if a.cmd == "personen":
        print(f"Standard: {store.default()} eigene Runden je Person")
        for q in store.all("SELECT * FROM persons ORDER BY id"):
            own = [r["id"] for r in store.all("SELECT id FROM rounds WHERE lead = ?", q["id"])]
            print(f"{q['id']}  {q['name']}  Discord {q['discord']}  Runden {len(own)}/{store.limit(q['id'])}, {size('round IN (SELECT id FROM rounds WHERE lead = ?)', q['id'])}, "
                  f"zuletzt {day(q['seen'])}{'  GESPERRT' if q['blocked'] else ''}")
        return 0
    if a.cmd == "runden":
        for r in store.all("SELECT * FROM rounds ORDER BY created"):
            who = store.all("SELECT p.id, p.name FROM members m JOIN persons p ON p.id = m.person WHERE m.round = ? ORDER BY p.id", r["id"])
            boxes = store.one("SELECT COUNT(*) n FROM boxes WHERE round = ? AND gone = 0", r["id"])["n"]
            print(f"{r['id']}  {r['name']} ({r['game']})  {boxes} Kisten, {size('round = ?', r['id'])}  Leitung {r['lead']}  Spieler: {', '.join(str(w['id']) + ' ' + w['name'] for w in who)}")
        return 0
    if a.cmd == "meldungen":
        for q in store.all("SELECT r.*, COALESCE(SUM(LENGTH(p.data)), 0) b FROM reports r LEFT JOIN report_parts p ON p.report = r.id GROUP BY r.id ORDER BY r.id"):
            print(f"{q['id']}  {day(q['created'])}  Person {q['person']} {store.name(q['person']) or '?'}  {q['b'] / 1e3:.0f} KB{'' if q['done'] else '  UNVOLLSTÄNDIG'}")
        return 0
    if a.cmd in ("meldung", "meldung-weg"):
        if not store.one("SELECT 1 FROM reports WHERE id = ?", a.nummer):
            print("Diese Meldung gibt es nicht.", file=sys.stderr)
            return 1
        if a.cmd == "meldung":
            for part in store.all("SELECT data FROM report_parts WHERE report = ? ORDER BY n", a.nummer):
                sys.stdout.buffer.write(part["data"])
            return 0
        store.drop_reports("id = ?", a.nummer)
        print("Gelöscht.")
        return 0
    if a.cmd in ("zeig", "runde-weg"):
        if not store.one("SELECT 1 FROM rounds WHERE id = ?", a.runde):
            print("Diese Runde gibt es nicht.")
            return 1
        if a.cmd == "runde-weg":
            store.remove(a.runde)
            print("Gelöscht.")
            return 0
        for b in store.all("SELECT * FROM boxes WHERE round = ? ORDER BY title", a.runde):
            print(f"Kiste {b['title']}  von {store.name(b['by']) or '?'}, {day(b['ts'])}, {len(json.loads(b['cells']))} Felder{'  entfernt' if b['gone'] else ''}")
        print("Namen: " + ", ".join(v["name"] for v in store.all("SELECT DISTINCT name FROM votes WHERE round = ? ORDER BY name", a.runde)))
        return 0
    if a.cmd == "grenze":
        n = None if a.zahl == "standard" else int(a.zahl) if a.zahl.isdecimal() and int(a.zahl) <= 1000 else -1
        if n == -1 or a.wer == "standard" and n is None or a.wer != "standard" and not a.wer.isdecimal():
            print("So: grenze standard 3, grenze <Person> 10 oder grenze <Person> standard")
            return 1
        if a.wer == "standard":
            store.db.execute("INSERT OR REPLACE INTO settings (name, value) VALUES ('rounds', ?)", (n,))
            done = 1
        else:
            done = store.db.execute("UPDATE persons SET rounds = ? WHERE id = ?", (n, int(a.wer))).rowcount
    elif a.cmd == "abmelden":
        done = bool(store.one("SELECT 1 FROM persons WHERE id = ?", a.person))
        store.db.execute("DELETE FROM devices WHERE person = ?", (a.person,))
    elif a.cmd == "vergessen":
        done = bool(store.one("SELECT 1 FROM persons WHERE id = ?", a.person))
        store.forget(a.person)
    else:
        done = store.db.execute("UPDATE persons SET blocked = ? WHERE id = ?", (int(a.cmd == "sperren"), a.person)).rowcount
    print("Erledigt." if done else "Diese Person gibt es nicht.")
    return 0 if done else 1


if __name__ == "__main__":
    raise SystemExit(command())
