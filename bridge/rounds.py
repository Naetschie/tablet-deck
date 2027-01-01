"""Stand einer Koop-Runde auf diesem PC, ohne Netz: ablegen, Symbole zuordnen, für die Anzeige mit der eigenen Liste zusammenlegen.

Liegt in gemerkt/<spiel>/runde/<runde>/: stand.json und die Symbole, benannt nach ihrem Inhalt. kisten.json fasst hier niemand an: Ein Fehler im Abgleich
kann die eigene Liste nicht beschädigen, und Runde verlassen heißt nur, den Ordner zu löschen.

Dem Server traut der Hub nicht: Felder und Längen werden geprüft, Symbole neu gespeichert, Dateinamen vergibt der Hub selbst.
stand.json: {"rev", "epoch", "things": {Nummer: {"pic", "same"}}, "boxes": {Schlüssel: {"title", "cells", "ts", "by", "gone"}}, "votes": {Nummer: {Person: {"lang", "name", "hand"}}},
 "map": {eigenes Ding: Ding der Runde}, "top": höchste rev eines Dings, "start": seit wann eingeschaltet, "sent": {Schlüssel: Zeit der gesendeten Lesung},
 "drops": {Schlüssel: wann aus der Liste genommen}, "given": {Schlüssel: Zeit der Lesung, die zur Runde gehört: dort gelesen oder ausdrücklich dazugegeben}, "asks": [[Ding, vielleicht dasselbe]], "me": eigene Person, "home": siehe unten,
 "still": nicht mehr nach Kisten von früher fragen, "looked": {Schlüssel: wann zuletzt hineingesehen}, "lang": Sprache der eigenen Stimmen}. "same" zeigt immer auf eine kleinere Nummer. Zeiten in ms nach der Uhr dieses PCs; der Server schickt nur, wie alt etwas ist.

Ein Abgleich (welcome bis ready) wird daneben gesammelt und gilt erst, wenn er vollständig ist: Reißt er ab, bleibt der alte Stand. Netz und Kisten laufen in
verschiedenen Threads, darum hält jede Methode die Sperre der Runde. Wer auch storage.lock braucht, nimmt die zuerst."""
import base64
import binascii
import functools
import hashlib
import json
import logging
import os
import re
import secrets
import shutil
import threading
import time
import zlib
from types import SimpleNamespace

from . import chests
from .quests import alike as similar, key as plain
from .storage import shape

log = logging.getLogger("koop")
SURE = 0.1                      # gemessen am 31.12.2026 an drei PCs: darunter 296 Paare, keines falsch
MAYBE = 0.2                     # dazwischen 19 Paare, 2 falsch: nachfragen
MAX_THINGS, MAX_BOXES, MAX_CELLS, MAX_PLAYERS = 1500, 200, 400, 16      # wie der Server
MAX_PINS, MAX_BAGS, MAX_NOTE = 600, 64, 2000
MAP = re.compile(r"/[a-z0-9-]{1,80}/maps/[a-z0-9-]{1,80}")
MAX_VOTES = 64                  # je Ding, auch von früheren Mitspielern
MAX_ICON = 10 * 1024
FULL = "too_many", "full"       # abgelehnt, weil dort kein Platz ist
SURE_MS = 600_000               # so lange gilt „Ja, dieselbe Welt“ für eine Kiste, die er noch einmal öffnen soll
RETRY_MS = 600_000              # Abgelehntes nach so langer Zeit noch einmal versuchen
SLACK_MS = 2000                 # so viel jünger wirkt eine Lesung durch den Weg über den Server: Die eigene käme sonst als neuere zurück
ROUND = re.compile(r"[\w-]{1,40}", re.A)
PIC = re.compile(r"runde-[0-9a-f]{16}\.jpg")
BAG_MS = 300_000                # so oft erfahren die anderen höchstens, dass er noch stimmt
LEVEL = re.compile(r"\s+[IVX]{1,5}$")           # Stufe am Ende: Zauber jeder Stufe haben dasselbe Symbol


def number(v, low, high):
    return type(v) is int and low <= v <= high


def text(v, size):
    """Nur Druckbares: Ein halbes Zeichen ließe sich später nicht speichern."""
    return "".join(c for c in v[:size] if c.isprintable()) if isinstance(v, str) else ""


def pairs(np, dist):
    """Abstände (eigene, der Runde) -> ({eigene Zeile: Spalte}, [(Zeile, Spalte)] zum Nachfragen). Nur, wer sich gegenseitig am nächsten ist."""
    if not dist.size:
        return {}, []
    row, col = dist.argmin(1), dist.argmin(0)
    near = [(i, int(j), dist[i][j]) for i, j in enumerate(row) if col[j] == i]
    return {i: j for i, j, d in near if d < SURE}, [(i, j) for i, j, d in near if SURE <= d < MAYBE]


def is_icon(raw):
    """JPEG mit den Maßen eines Symbols? Liest nur den Kopf, Abschnitt für Abschnitt: Ausgepackt kann eine kleine Datei Gigabytes groß sein."""
    at, sizes = 2, []
    if raw[:2] != b"\xff\xd8" or len(raw) > MAX_ICON:
        return False
    while at + 4 <= len(raw) and raw[at] == 0xff:
        kind, size = raw[at + 1], int.from_bytes(raw[at + 2:at + 4], "big")
        if kind == 0xda:                        # ab hier das Bild selbst
            return sizes == [(chests.SIDE, chests.SIDE)] and raw.count(b"\xff\xc0", at) + raw.count(b"\xff\xc2", at) == 0
        if 0xc0 <= kind <= 0xcf and kind not in (0xc4, 0xc8, 0xcc):
            sizes.append((int.from_bytes(raw[at + 5:at + 7], "big"), int.from_bytes(raw[at + 7:at + 9], "big")))
        elif not (kind in (0xc4, 0xdb, 0xdd, 0xfe) or 0xe0 <= kind <= 0xef) or size < 2:
            return False
        at += 2 + size
    return False


def locked(f):
    @functools.wraps(f)
    def run(self, *a, **kw):
        with self.lock:
            return f(self, *a, **kw)
    return run


KEPT = "rev", "epoch", "things", "boxes", "votes", "map", "top", "start", "sent", "drops", "given", "asks", "me", "still", "looked", "lang", "home", "heard", "pins", "bags", "tag", "todo", "bag", "bag_sent", "bag_out", "bag_void", "can"


def number_of(key):
    """Nummer einer Kiste, die es nur in der Runde gibt: negativ, die eigenen zählen ab 1"""
    return -1 - zlib.crc32(key.encode())


def place(p):
    """Stelle auf der Karte, nur was stimmt -> {"by", "label", "text", "map", "lng", "lat", "ts"} oder None"""
    at, words = [p.get("lng"), p.get("lat")], p.get("text")
    if not isinstance(p.get("map"), str) or not MAP.fullmatch(p["map"]) or not all(type(v) in (int, float) and abs(v) <= 360 for v in at) or not number(p.get("ts"), 0, 2 ** 53):
        return None
    return {"by": p["by"] if number(p.get("by"), 1, 2 ** 53) else 0, "label": text(p.get("label"), 80), "text": words[:MAX_NOTE] if isinstance(words, str) else "", "map": p["map"],
            "lng": at[0], "lat": at[1], "ts": p["ts"]}


def sound(cells):
    """Inhalt vom Server, nur was stimmt"""
    return list({(c[0], c[1]): c for c in cells[:MAX_CELLS] if isinstance(c, list) and len(c) == 4 and number(c[0], 0, 99) and number(c[1], 0, 99) and number(c[2], 1, 2 ** 53)
                 and (c[3] is None or number(c[3], 0, 10 ** 9))}.values())


class Round:
    def __init__(self, folder, clock=time.time):
        self.dir, self.clock, self.lock = folder, clock, threading.RLock()
        self.saved = None                       # was in stand.json steht
        self.pics = {}                          # Name der Datei -> Symbol, nur zum Vergleichen
        self.clear()
        try:
            d = json.loads((folder / "stand.json").read_text(encoding="utf-8"))
            self.rev, self.epoch = d["rev"] + 0, d["epoch"]
            self.things = {int(i): {"pic": PIC.fullmatch(t["pic"])[0], "same": s if number(s := t.get("same"), 1, int(i) - 1) else None} for i, t in d["things"].items()}
            self.boxes = {k: {"title": b["title"] + "", "cells": [[c + 0, r + 0, t + 0, n] for c, r, t, n in b["cells"]], "ts": b["ts"] + 0, "by": b["by"], "gone": b["gone"] is True}
                          for k, b in d["boxes"].items()}
            self.votes = {int(i): {int(p): {"lang": v["lang"] + "", "name": v["name"] + "", "hand": v["hand"] is True} for p, v in vs.items()} for i, vs in d["votes"].items()}
            self.map = {int(a): int(b) for a, b in d["map"].items()}
            self.me, self.still = d.get("me", 0) + 0, d.get("still") is True
            self.top, self.start = d.get("top", 0) + 0, d.get("start") and d["start"] + 0
            self.home = (d.get("home") or self.start or 0) + 0
            self.sent, self.drops, self.looked, self.given = ({k: v + 0 for k, v in d.get(n, {}).items()} for n in ("sent", "drops", "looked", "given"))
            self.lang, self.heard = d.get("lang"), d.get("heard", 0) + 0
            self.asks = [[a + 0, b + 0] for a, b in d.get("asks", [])]
            if "pins" in d:
                self.pins = {k: q for k, p in d["pins"].items() if (q := place(p))}
                self.bags = {int(p): {"cells": sound(b["cells"]), "ts": b["ts"] + 0} for p, b in d["bags"].items()}
                self.tag, self.todo = d["tag"] + "", {k: q for k, p in d["todo"].items() if (q := p and place(p) and {**place(p), "new": p.get("new") is True}) or p is None}
                self.bag, self.bag_sent, self.bag_out, self.bag_void, self.can = d["bag"] is True, d["bag_sent"] + 0, d["bag_out"] is True, d["bag_void"] is True, [*map(str, d["can"])]
            else:                               # Stand einer älteren Version: Pins und Rucksäcke überging sie, also alles noch einmal holen
                self.rev = 0
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:       # kein Verlust: Der Server hat alles
            log.warning("Koop: Stand der Runde nicht lesbar (%s), er wird neu geholt", e.__class__.__name__)
            self.clear()

    def clear(self):
        self.rev, self.epoch, self.things, self.boxes, self.votes, self.map = 0, None, {}, {}, {}, {}
        self.top, self.start, self.sent, self.drops, self.given, self.asks = 0, None, {}, {}, {}, []
        self.still, self.looked, self.lang = False, {}, None
        self.pins, self.bags = {}, {}           # Stellen auf der Karte: Schlüssel -> siehe place(); Rucksäcke: Person -> {"cells", "ts"}
        self.tag, self.todo = secrets.token_hex(4), {}      # Anfang der eigenen Schlüssel auf diesem PC; noch zu melden: Schlüssel -> Stelle, None = weg
        self.bag, self.bag_sent, self.bag_seen = False, 0, 0        # zeigt er den anderen seinen Rucksack? Welche Lesung haben sie? Wann war er zuletzt offen?
        self.bag_full, self.bag_out, self.bag_void = 0, False, False      # Wann war er zuletzt ganz zu sehen? Haben die anderen vielleicht einen? Soll der weg, obwohl er ihn zeigt?
        self.voids = 0                          # so oft war er zu vergessen: Was davor eingesammelt wurde, geht nicht mehr hinaus
        self.can = []                           # was der Server über Kisten hinaus kann, soweit bekannt
        self.heard = 0                          # bis wann der Stand sicher der des Servers war
        self.home = 0                           # wann zuletzt sicher in der Welt der Runde: eingeschaltet, als nichts mehr offen war, oder eine Kiste gelesen, die zu der eines anderen passt
        self.refused, self.nothing = {}, {}     # vom Server abgelehnt: Schlüssel -> (Zeit der Lesung, warum, wann); eigenes Ding -> (warum, wann)
        self.edits, self.last = 0, None         # zählt Änderungen an Dingen und map; letzter Vergleich
        self.me, self.odd, self.hold, self.sure = 0, {}, False, {}       # eigene Person; passen nicht zur Runde: Schlüssel -> Zeit der Lesung; angehalten; vom Nutzer bestätigt: Schlüssel -> wann
        self.new = None                         # laufender Abgleich: things, boxes, votes, top, full
        self.pics.clear()

    @locked
    def save(self):
        data = json.dumps({k: getattr(self, k) for k in KEPT}, ensure_ascii=False)
        if data == self.saved and (self.dir / "stand.json").is_file():
            return
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "stand.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(data)
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.dir / "stand.json")
        self.saved = data

    @locked
    def delete(self):
        self.clear()
        shutil.rmtree(self.dir, ignore_errors=True)

    # -------- vom Server
    @locked
    def welcome(self, full):
        """Beginnt der Abgleich von vorn, können die Nummern der Dinge andere sein."""
        self.new = SimpleNamespace(full=full, things={}, boxes={}, votes={}, pins={}, bags={}, top=0) if full else SimpleNamespace(
            full=full, things=dict(self.things), boxes=dict(self.boxes), votes={i: dict(v) for i, v in self.votes.items()}, pins=dict(self.pins), bags=dict(self.bags), top=self.top)

    @locked
    def ready(self, rev, epoch):
        """Alles da -> True. Erst jetzt gilt und liegt auf der Platte, was seit welcome kam."""
        if not self.new or not number(rev, 0, 2 ** 53) or not isinstance(epoch, (str, int)):
            return False
        new, self.new = self.new, None
        if epoch != self.epoch:                 # der Server fing neu an oder bekam eine Sicherung zurück: Ihm fehlt vielleicht, was er schon hatte
            self.sent, self.bag_sent, self.bag_out = {}, 0, True       # den zurückgezogenen zur Sicherheit noch einmal abmelden
        self.pins, self.bags = new.pins, new.bags
        self.rev, self.epoch, self.things, self.boxes, self.votes, self.top = rev, epoch, new.things, new.boxes, new.votes, new.top
        if new.full:
            self.map, self.asks = {}, []
        self.edits += 1
        self.heard = self.now()
        self.save()
        used = {t["pic"] for t in self.things.values()}
        for f in self.dir.glob("runde-*.jpg"):
            if f.name not in used:
                f.unlink(missing_ok=True)
        self.pics = {n: p for n, p in self.pics.items() if n in used}
        return True

    @locked
    def state(self, cv, np, m):
        """Ein Teil des Stands. Was nicht stimmt, fehlt danach nur. Kisten und Stimmen dürfen Dinge nennen, die noch kommen: Wird während des Abgleichs
        eines geändert, schickt der Server es erst danach."""
        to = self.new or self
        for t in m["things"] if isinstance(m.get("things"), list) else []:
            if isinstance(t, dict):                 # auch wenn wir es gleich ablehnen: Sonst hielte der Server uns für veraltet und nähme nie etwas an
                to.top = max(to.top, t["rev"] if number(t.get("rev"), 0, 2 ** 53) else 0)
                self.edits += 1
            if isinstance(t, dict) and number(t.get("id"), 1, 2 ** 53) and (t["id"] in to.things or len(to.things) < MAX_THINGS) and (pic := self.icon(cv, np, t.get("icon"))):
                same = t.get("same")
                to.things[t["id"]] = {"pic": pic, "same": same if number(same, 1, t["id"] - 1) else None}      # nur auf Kleinere: kein Kreis
        for b in m["boxes"] if isinstance(m.get("boxes"), list) else []:
            k = text(b.get("key"), 80) if isinstance(b, dict) else ""
            cells = b.get("cells") if k else None
            if not isinstance(cells, list) or not number(b.get("age"), 0, 2 ** 53):
                continue
            if k not in to.boxes and len(to.boxes) >= MAX_BOXES:       # der Server hat dafür eine gelöschte vergessen, ohne es zu sagen
                old = min((q for q, x in to.boxes.items() if x["gone"]), key=lambda q: to.boxes[q]["ts"], default=None)
                if old is None:
                    continue
                del to.boxes[old]
            if b.get("gone") is True:               # Platz für eine, die vorhin nicht mehr hineinpasste
                self.refused = {q: v for q, v in self.refused.items() if v[1] != "too_many"}
            to.boxes[k] = {"title": text(b.get("title"), 80), "cells": sound(cells), "ts": self.now() - b["age"], "by": b.get("by") if number(b.get("by"), 1, 2 ** 53) else 0,
                           "gone": b.get("gone") is True}
        for v in m["votes"] if isinstance(m.get("votes"), list) else []:
            if not isinstance(v, dict) or not number(i := v.get("thing"), 1, 2 ** 53) or not number(who := v.get("player"), 1, 2 ** 53) or not (name := text(v.get("name"), 80)):
                continue
            if i in to.votes or len(to.votes) < MAX_THINGS:
                there = to.votes.setdefault(i, {})
                if who in there or len(there) < MAX_VOTES:
                    there[who] = {"lang": text(v.get("lang"), 2), "name": name, "hand": v.get("hand") is True}
        for p in m["pins"] if isinstance(m.get("pins"), list) else []:
            if isinstance(p, dict) and (k := text(p.get("key"), 40)):
                if p.get("gone") is True:
                    to.pins.pop(k, None)
                    if (p := self.todo.get(k)) and not p["new"]:
                        del self.todo[k]        # die Rundenleitung nahm sie weg, bevor die Änderung hinausging
                elif (k in to.pins or len(to.pins) < MAX_PINS) and number(p.get("age"), 0, 2 ** 53) and (q := place({**p, "ts": self.now() - p["age"]})):
                    to.pins[k] = q
        for b in m["bags"] if isinstance(m.get("bags"), list) else []:
            if isinstance(b, dict) and number(who := b.get("by"), 1, 2 ** 53):
                if isinstance(b.get("cells"), list) and number(b.get("age"), 0, 2 ** 53) and (who in to.bags or len(to.bags) < MAX_BAGS):
                    to.bags[who] = {"cells": sound(b["cells"]), "ts": self.now() - b["age"]}
                elif b.get("cells") is None:
                    to.bags.pop(who, None)
        if not self.new and number(m.get("rev"), self.rev, 2 ** 53):
            self.rev, self.heard = m["rev"], self.now()

    @locked
    def lost(self):
        """Verbindung weg: Bis eben stimmte der Stand."""
        self.heard = self.now()
        self.save()

    def icon(self, cv, np, data):
        """Neu gespeichert statt übernommen: Was sonst noch in der Datei stünde, kommt nicht auf die Platte -> Dateiname oder None"""
        try:
            raw = base64.b64decode(data, validate=True) if isinstance(data, str) and len(data) < 2 * MAX_ICON else b""
        except (binascii.Error, ValueError):
            return None
        if not is_icon(raw):
            return None
        name = f"runde-{hashlib.sha256(raw).hexdigest()[:16]}.jpg"
        if name not in self.pics:
            pic = self.decode(cv, np, raw)
            if pic is None or len(self.pics) >= 2 * MAX_THINGS:
                return None
            self.pics[name] = pic
        if not (self.dir / name).is_file():
            self.dir.mkdir(parents=True, exist_ok=True)
            tmp = self.dir / "symbol.tmp"
            tmp.write_bytes(cv.imencode(".jpg", self.pics[name], [cv.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())
            os.replace(tmp, self.dir / name)
        return name

    @staticmethod
    def decode(cv, np, raw):
        try:
            pic = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
        except cv.error:
            return None
        return pic if pic is not None and pic.shape[:2] == (chests.SIDE, chests.SIDE) else None

    def now(self):
        return round(1000 * self.clock())

    # -------- Dinge
    def root(self, thing):
        while (t := self.things.get(thing)) and t["same"] in self.things:
            thing = t["same"]
        return thing

    @locked
    def match(self, cv, np, own):
        """own: {eigenes Ding: Symbol}. Merkt sich in map, was dasselbe ist -> ([neue Dinge], [(eigenes, der Runde) zum Nachfragen, zählt vorerst als neu]).
        None, wenn hier Symbole der Runde fehlen: Dann erst neu abgleichen (rev ist 0), sonst käme alles doppelt in die Runde."""
        self.map = {a: b for a, b in self.map.items() if a in own and b in self.things}
        left = [i for i in own if i not in self.map]
        if not left:
            return [], []
        if self.last and self.last[0] == (self.edits, set(own)):       # rechnet bei großen Listen fast eine Sekunde
            return self.last[1]
        for name in {t["pic"] for t in self.things.values()} - set(self.pics):
            f = self.dir / name
            try:
                pic = self.decode(cv, np, f.read_bytes())
            except OSError:
                pic = None
            if pic is None:
                log.warning("Koop: Ein Symbol der Runde fehlt, sie wird neu geholt")
                f.unlink(missing_ok=True)
                self.rev, self.epoch = 0, None
                return None
            self.pics[name] = pic
        ids, theirs = list(own), list(self.things)
        dist = chests.distances(cv, np, [own[i] for i in ids], [self.pics[self.things[i]["pic"]] for i in theirs])
        roots = [self.root(i) for i in theirs]                      # zusammengelegt wurde gerade, was verschieden aussieht: Das ähnlichste zählt
        heads = sorted(set(roots))
        dist = np.stack([dist[:, [n for n, r in enumerate(roots) if r == h]].min(1) for h in heads], 1) if heads else dist
        sure, ask = pairs(np, dist)
        self.map.update({ids[a]: heads[b] for a, b in sure.items() if ids[a] not in self.map})
        out = [i for i in left if i not in self.map], [(ids[a], heads[b]) for a, b in ask if ids[a] not in self.map]
        self.last = (self.edits, set(own)), out
        return out

    @locked
    def unchanged(self, known):
        """Höchste rev der Dinge, solange es nur die in known gibt, sonst None"""
        return self.top if known.issuperset(self.things) else None

    @locked
    def learn(self, own, thing, like=None):
        """Hochgeladen: Dieses eigene Ding ist jenes der Runde. like: eines, das fast so aussieht, das fragt der Hub noch."""
        self.map[own] = thing
        self.edits += 1
        if like and [thing, like] not in self.asks:
            self.asks = [*self.asks, [thing, like]][-50:]

    # -------- Senden
    @locked
    def switch(self, on):
        """Eingeschaltet oder aus. Nur was dazwischen gelesen wird, geht hinaus."""
        if on != bool(self.start):
            if not on and (self.odd or self.hold):  # „Nein, ich spiele allein“, oder er antwortete gar nicht
                self.forget()
                self.bag_void = self.bag_out
            # Liegt von vorher noch etwas, das der Server nicht hat, ist offen, aus welcher Welt es stammt
            if on and not any(at > self.home and self.sent.get(k) != at for k, at in self.given.items()) and not any(at > self.home for at in self.drops.values()):
                self.home = self.now()
            self.start, self.odd, self.hold, self.sure = self.now() if on else None, {}, False, {}
            if self.dir.is_dir() or on:
                self.save()

    def forget(self):
        """Passte etwas nicht, ist von allem Ungesendeten seit home offen, aus welcher Welt es stammt: Es bleibt hier. Was die Antwort klärt, ist nur, wo er jetzt ist."""
        self.drops = {k: at for k, at in self.drops.items() if at <= self.home}
        self.given = {k: at for k, at in self.given.items() if at <= self.home or self.sent.get(k) == at}

    @staticmethod
    def mine(b):
        return b.get("mark") and not b.get("loot") and not b.get("own") and not b.get("half") and bool(shape(b["title"]))

    def seen(self, b):
        """Wann zuletzt hineingesehen: ts ändert sich nur mit dem Inhalt."""
        return max(b["ts"], self.looked.get(shape(b["title"]), 0))

    @locked
    def look(self, title, at):
        """Hineingesehen. Gleich gespeichert: Ohne Netz läuft sonst nichts, was das täte."""
        if self.start:
            self.looked[shape(title)] = at
            if at >= self.start:
                self.given[shape(title)] = at
            self.save()

    def belongs(self, own):
        """Stammt diese Lesung aus der Welt der Runde? Ja, wenn die Runde dabei eingeschaltet war, sie schon dort ist oder der Spieler genau sie dazugab.
        Auf den Namen allein ist kein Verlass: „Holz“ heißt auch die Kiste in der Solo-Welt. Danach richten sich Senden, Anzeige und Löschen."""
        k, at = shape(own["title"]), self.seen(own)
        return bool(self.start and at >= self.start or self.given.get(k) == at)

    @locked
    def foreign(self, own, cells, same=False):
        """Füllt diese vorige eigene Lesung keinen verdeckten Platz? cells: was jetzt zu sehen ist; same: Die Kiste ist seither offen. Vielleicht stammt sie aus einer anderen Welt (dann stimmt auch sonst
        nichts überein), oder ein Freund sah später hinein."""
        k, seen = shape(own["title"]), {c[2] for c in own["cells"] if [c[0], c[1]] not in own.get("half", [])}      # half: dort steht nur noch, was davor war
        return bool(self.start and (self.hold or k in self.odd or not same and own["cells"] and not seen & {c[2] for c in cells} or not self.belongs(own) or k in self.boxes and not self.newer(own, k)))

    @locked
    def count(self, title, cell):
        """Menge an diesem Platz nach dem Stand der Runde, wenn dort dasselbe Ding liegt"""
        b, thing = self.boxes.get(shape(title)), self.map.get(cell[2])
        return next((n for c, r, t, n in b["cells"] if [c, r] == cell[:2] and self.root(t) == self.root(thing)), None) if b and thing else None

    def newer(self, own, k):
        """Gilt die eigene Lesung noch (oder das Löschen von eben), oder die der Runde?"""
        b = self.boxes[k]
        late = b["ts"] - (SLACK_MS if b["by"] == self.me else 0)
        return self.seen(own) >= late if own and self.belongs(own) else self.drops.get(k, 0) >= late

    def reaches(self, own):
        """Nimmt man diese eigene Kiste aus der Liste, verschwindet sie dann bei allen? -> "theirs": Zu sehen ist die der Runde, die eigene steht in einer anderen Welt;
        "both"; oder None: bleibt hier. In der falschen Welt (hold, odd) gilt das eigene Löschen nicht der Runde."""
        k = shape(own["title"])
        if not self.start or not self.mine(own):
            return None
        if k in self.boxes and not self.boxes[k]["gone"] and not self.newer(own, k):
            return "both" if self.belongs(own) else "theirs"
        return "both" if self.belongs(own) and not self.hold and k not in self.odd else None

    @locked
    def unsent(self, boxes):
        """Eigene Kisten, von denen die Runde diese Lesung noch nicht hat, je Name die neueste, mit "at" = wann gelesen."""
        out = {}
        for b in sorted(filter(self.mine, boxes), key=self.seen):
            out[shape(b["title"])] = {**b, "at": self.seen(b)}
        self.looked, self.given = ({k: v for k, v in d.items() if k in out} for d in (self.looked, self.given))
        self.refused = {k: v for k, v in self.refused.items() if k in out and self.now() - v[2] < RETRY_MS}
        self.nothing = {t: v for t, v in self.nothing.items() if self.now() - v[1] < RETRY_MS}
        out = {k: b for k, b in out.items() if self.start and self.refused.get(k, (0,))[0] != b["at"] and b["at"] != self.sent.get(k) and self.belongs(b) and b["at"] > self.drops.get(k, 0)}
        # Eine unpassende bleibt zurück, bis er sie noch einmal öffnet: Was er später liest, sagt nur, wo er dann ist
        half = {shape(b["title"]) for b in boxes if b.get("half")} - set(out)       # wieder offen, aber noch nicht ganz zu sehen: Die Frage bleibt
        self.odd = {k: at for k, at in self.odd.items() if k in half or k in out and out[k]["at"] == at and (k not in self.boxes or self.newer(out[k], k))}
        for k, b in sorted(out.items(), key=lambda e: e[1]["at"]):
            theirs = {self.root(c[2]) for c in self.boxes[k]["cells"]} if k in self.boxes and not self.boxes[k]["gone"] else set()
            ours = {self.root(self.map[c[2]]) if c[2] in self.map else -c[2] for c in b["cells"]}
            if k in self.odd or k in self.sure and b["at"] < self.sure[k] + SURE_MS or len(theirs) < 3 or len(ours) < 3 or not self.newer(b, k):
                continue                        # sagt nichts darüber, ob es dieselbe Welt ist
            # Holz allein liegt in jeder Welt. Und nur, was ein anderer las, beweist etwas: Eine eigene Kiste aus der Solo-Welt passt immer zu sich selbst
            if self.boxes[k]["by"] != self.me and 2 * len(theirs & ours) >= min(len(theirs), len(ours)):
                if not self.odd and not self.hold:
                    self.home = max(self.home, b["at"])
            elif not theirs & ours:
                self.odd[k] = b["at"]
        if len(self.odd) >= 2 and not self.hold:
            self.hold = True
            log.info("Koop: Zwei Kisten passen nicht zur Runde, es wird nichts gesendet, bis der Nutzer die Welt bestätigt")
        return [] if self.hold else [b for k, b in out.items() if k not in self.odd]

    @locked
    def drop(self, own=None, box=None):
        """Kiste aus der Liste genommen -> gilt das auch für die Runde? own: die eigene, box: negative Nummer einer, die es nur in der Runde gibt."""
        if own:
            how, key = self.reaches(own), shape(own["title"])
            if not how:
                return None
        else:
            key = next((k for k in self.boxes if number_of(k) == box), None)
            if not key:
                return None
            how = "theirs"
        self.drops[key] = self.now()
        self.given.pop(key, None)
        self.odd.pop(key, None)
        self.save()
        return how

    @locked
    def speaks(self, lang):
        """Andere Sprache: Der Server vergisst die eigenen Stimmen, ohne es zu sagen."""
        if self.lang != lang:
            for there in self.votes.values():
                there.pop(self.me, None)
            self.lang = lang

    @locked
    def give(self, read):
        """read: {Schlüssel: Zeit der Lesung}"""
        self.given.update(read)
        self.save()

    @locked
    def full(self):
        """Hat etwas von uns dort keinen Platz mehr?"""
        return any(w in FULL for w in [v[1] for v in self.refused.values()] + [v[0] for t, v in self.nothing.items() if t not in self.map])

    @locked
    def strange(self):
        """Überschriften der Kisten, die nicht zur Runde passen"""
        return sorted(self.boxes[k]["title"] for k in self.odd if k in self.boxes)

    @locked
    def rest(self):
        self.still = True
        self.save()

    @locked
    def doubts(self, lang, players=None):
        """Fast gleiche Symbole, nach denen noch zu fragen ist, das erste Paar -> [{"a", "b", "pics", "names"}]"""
        self.asks = [p for p in self.asks if all(i in self.things for i in p) and self.root(p[0]) != self.root(p[1])]
        votes = self.ballots(players) if self.asks else None
        return [{"a": a, "b": b, "pics": [self.things[i]["pic"] for i in (a, b)], "names": [self.name(i, lang, players, votes)[0] for i in (a, b)]} for a, b in self.asks[:1]]

    @locked
    def asked(self, a, b):
        """Wurde das gefragt?"""
        return [a, b] in self.asks

    @locked
    def settle(self, a, b):
        self.asks = [p for p in self.asks if p != [a, b]]
        self.save()

    @locked
    def trust(self):
        """„Ja, dieselbe Welt“: Was er ab jetzt öffnet, zählt, auch die unpassenden. Von vorhin bleibt es offen, vielleicht kam er eben erst zurück."""
        self.forget()
        self.sure |= dict.fromkeys(self.odd, self.now())
        self.odd, self.hold, self.start, self.home = {}, False, self.now(), self.now()
        self.save()

    def ballots(self, players=None):
        """({Ding: {Person: Stimme}}, {(Sprache, Name): {Dinge, die so heißen}}). players: {Person: Sprache}; wer nicht mehr mitspielt oder inzwischen in einer anderen Sprache spielt, zählt nicht."""
        out = {}
        for t in sorted(self.votes):                    # nach dem Zusammenlegen hat jemand vielleicht zwei Stimmen: von Hand vor gelesen, dann die ältere Nummer
            by = out.setdefault(self.root(t), {}) if t in self.things else {}
            for p, v in self.votes[t].items():
                if (players is None or players.get(p) == v["lang"]) and (p not in by or v["hand"] and not by[p]["hand"]):
                    by[p] = v
        at = {}
        for t, by in out.items():
            hand = {v["lang"] for v in by.values() if v["hand"]}
            for v in by.values():
                if v["lang"] in hand and not v["hand"]:
                    continue                    # überstimmt: Der Name gehört nicht mehr zu diesem Symbol
                at.setdefault((v["lang"], plain(v["name"])), set()).add(t)
        return out, at

    @locked
    def name(self, thing, lang, players=None, ballots=None):
        """Name nach Stimmen -> (Name, unsicher?, Sprache, falls es ihn nur in einer anderen gibt). ballots: schon gezählt, für viele Dinge nacheinander."""
        ballots, at = ballots or self.ballots(players)
        votes = ballots.get(self.root(thing), {})
        mine, votes = votes.get(self.me), list(votes.values())
        if mine and mine["hand"] and mine["lang"] == lang:          # selbst berichtigt: gilt hier, auch wenn andere es anders sehen
            return mine["name"], any(v["hand"] and v["lang"] == lang and plain(v["name"]) != plain(mine["name"]) for v in votes), None
        here = [v for v in votes if v["lang"] == lang]
        if not (use := here or votes):
            return "", False, None
        if not here:
            use = [v for v in votes if v["lang"] == min(w["lang"] for w in votes)]
        if hand := [v for v in use if v["hand"]]:       # am Tablet bestätigt schlägt gelesen
            use = hand
        groups = []                                     # fast gleiche Schreibweisen (Lesefehler) zählen zusammen
        for n in sorted(v["name"] for v in use):
            bare = plain(LEVEL.sub("", n))
            g = next((g for g in groups if similar(g[0], bare) >= 0.85), None)
            g[1].append(n) if g else groups.append((bare, [n]))
        # Derselbe Name an zwei Symbolen: An einem ist er vermutlich falsch, gelesen zählt er nur halb
        weight = {id(g): sum(1 if hand or len(at[use[0]["lang"], plain(n)]) < 2 else .5 for n in g[1]) for g in groups}
        groups.sort(key=lambda g: -weight[id(g)])
        names, top = groups[0][1], weight[id(groups[0])]
        return max(sorted(set(names)), key=names.count), top < 1 or len(groups) > 1 and weight[id(groups[1])] == top, None if here else use[0]["lang"]

    # -------- Anzeige
    @locked
    def items(self, cells, lang, players=None):
        """Inhalt eines Stands, der nicht in der Liste steht -> [{"key", "name", "img", "n", "more"}]"""
        out, votes = {}, self.ballots(players)
        for _, _, t, n in cells:
            if (t := self.root(t)) in self.things:
                name = self.name(t, lang, players, votes)[0]
                i = out.setdefault(plain(name) or t, {"key": plain(name) or str(-t), "name": name, "img": self.things[t]["pic"], "n": 0, "more": False})
                i["n"] += n or 0
                i["more"] = i["more"] or n is None
        return sorted(out.values(), key=lambda i: (not i["name"], i["name"].casefold(), i["img"]))

    @locked
    def goods(self, cells, lang, players=None, own=None):
        """Inhalt je Ding der Runde, damit ein Lesefehler im Namen nicht zwei Sorten daraus macht -> {Kennung: {"name", "img", "n", "more", "stack"}}.
        own: eigene Liste {Ding: (Name, Bild)}, wenn die Nummern von dort sind. Was die Runde davon nicht kennt, hat "=" und den Namen als Kennung."""
        out, votes = {}, self.ballots(players)
        for _, _, t, n in cells:
            mine, t = own and own.get(t, ("", "")), t if own is None else self.map.get(t)
            t = self.root(t) if t else None
            if t in self.things:
                key, name, img = str(t), self.name(t, lang, players, votes)[0] or (mine[0] if mine else ""), self.things[t]["pic"]
            elif mine and plain(mine[0]):
                key, name, img = "=" + plain(mine[0]), *mine
            else:
                continue
            i = out.setdefault(key, {"name": name, "img": img, "n": 0, "more": False, "stack": False})
            i["n"], i["more"], i["stack"] = i["n"] + (n or 0), i["more"] or n is None, i["stack"] or (n or 0) > 1
        return {k: i for k, i in out.items() if i["name"]}      # ohne Namen wüsste keiner, was gemeint ist

    # -------- Stellen auf der Karte und Rucksäcke
    @locked
    def pinned(self, key):
        return self.todo[key] is not None if key in self.todo else key in self.pins

    @locked
    def pin(self, key, at):
        """Teilen, ändern oder (None) nicht mehr teilen. Gesendet wird es, sobald die Runde erreichbar ist."""
        if at := at and place({"ts": self.now(), **at}):        # eine ungültige nähme auch der Server nicht an, sie gilt als nicht geteilt
            was = self.todo.get(key)
            self.todo[key] = {**at, "new": was["new"] if was else not self.pinned(key)}
        elif self.pinned(key):
            self.todo[key] = None
        self.save()

    @locked
    def places(self):
        """Was alle sehen: {Schlüssel: Stelle}"""
        return {k: p for k, p in self.pins.items() if self.pinned(k)}

    @locked
    def stay(self, people):
        """Wer nicht mehr dabei ist, zeigt auch nichts mehr. Nimmt ihn der Betreiber heraus, sagt es der Server nur so."""
        gone = [k for k, p in self.pins.items() if p["by"] not in people], [p for p in self.bags if p not in people]
        if self.me in people and any(gone):
            self.pins = {k: p for k, p in self.pins.items() if k not in gone[0]}
            self.bags = {p: b for p, b in self.bags.items() if p not in gone[1]}
            self.save()

    @locked
    def void(self):
        """Falsches Fenster oder eine andere Figur: Auch bei den anderen soll er weg."""
        self.voids, self.bag_full = self.voids + 1, 0
        if self.bag_out:
            self.bag_void = True
            self.save()

    @locked
    def bag_off(self):
        """Haben die anderen vielleicht einen Rucksack, den sie nicht (mehr) sehen sollen? Auch, solange die Welt in Frage steht."""
        return self.bag_out and (not self.bag or self.bag_void or bool(self.start and (self.hold or self.odd)))

    @locked
    def show_bag(self, on):
        self.bag = on
        self.save()

    def bag_known(self):
        """War der Rucksack seit dem Einschalten einmal ganz zu sehen? Sonst liegt darin vielleicht noch etwas aus einer anderen Welt."""
        start = self.start                           # der Lese-Thread fragt auch, während die Runde vielleicht gerade ausgeht
        return bool(start and self.bag_full >= start)

    @locked
    def own_bag(self, boxes):
        """Eigener Rucksack, wenn die anderen diese Lesung noch nicht haben -> mit "at" oder None. Nur aus der Welt der Runde, und nie, solange die Welt in Frage steht.
        Erst wenn er seit dem Einschalten ganz zu sehen war: Unter einem verdeckten Platz liegt sonst noch, was er woanders dabei hatte."""
        b = next((b for b in boxes if b.get("own") and not b.get("loot") and not b.get("half")), None)
        at = max(b["ts"], self.bag_seen) if b else 0
        if not b or not self.bag or not self.start or self.hold or self.odd or self.bag_void or not self.bag_known() or at <= self.bag_sent:
            return None
        return {**b, "at": at, "voids": self.voids} if b["ts"] > self.bag_sent or at - self.bag_sent > BAG_MS else None

    @locked
    def key(self, box, own):
        """Schlüssel der Kiste mit dieser Nummer am Tablet. own: Überschrift, wenn es eine eigene ist"""
        return next((k for k in self.boxes if (k == shape(own) if own else number_of(k) == box)), None)

    @locked
    def removed(self, since):
        """Zuletzt für alle entfernte Kisten, neueste zuerst -> [{"id", "title", "by", "ts"}]"""
        out = [{"id": number_of(k), "title": b["title"], "by": b["by"], "ts": b["ts"]} for k, b in self.boxes.items() if b["gone"] and b["ts"] > since]
        return sorted(out, key=lambda b: -b["ts"])

    @locked
    def merged(self, d, lang, players=None):
        """Eigene Liste d (Kopie) und Runde zusammen, im selben Format. Je Name gilt die neueste Lesung, die eigene also sofort. Kisten ohne #, unterwegs geöffnete
        und der Rucksack bleiben, wie sie sind. Was es nur in der Runde gibt, hat negative Nummern; Dinge bringen ihr Bild als "pic" mit."""
        back, names = {}, {t["id"]: t["name"] for t in d["things"]}
        for a, b in self.map.items():
            if a in names:
                back.setdefault(self.root(b), a)
        votes = self.ballots(players)
        extra, mine, all_ = {}, {}, set()             # all_: verschwinden beim Entfernen für alle

        def here(thing):
            thing = self.root(thing)
            if thing in back:
                return back[thing]
            extra[-thing] = thing
            return -thing
        for b in d["boxes"]:                            # zwei eigene mit demselben Namen („twice“) sind für die Runde eine
            if b.get("mark") and not b.get("loot") and not b.get("own"):
                mine.setdefault(shape(b["title"]), []).append(b)
                if self.reaches(b) and shape(b["title"]) in {**self.boxes, **self.sent}:
                    all_.add(b["id"])
        for k, b in self.boxes.items():
            own = max(mine.get(k, []), key=self.seen, default=None)
            half = bool(own and own.get("half"))        # noch nicht ganz gesehen: Darunter steht vielleicht Altes aus einer anderen Welt
            if half and not b["gone"] and self.newer(None, k) and own["ts"] <= self.drops[k]:      # eben entfernt, der Server weiß es noch nicht
                d["boxes"] = [x for x in d["boxes"] if x not in mine.get(k, [])]
                continue
            if self.newer(own, k) and (b["gone"] or not half) or b["gone"] and own and not self.belongs(own):
                continue
            if b["gone"]:
                d["boxes"] = [x for x in d["boxes"] if x not in mine.get(k, [])]
                continue
            new = {(c, r): (back.get(self.root(t), -self.root(t)), n) for c, r, t, n in b["cells"] if t in self.things}
            if own and {(c, r): (t, n) for c, r, t, n in own["cells"]} == new:       # nichts Neues, nur später angesehen
                own.update(ts=b["ts"], by=b["by"])
                continue
            d["boxes"] = [x for x in d["boxes"] if x not in mine.get(k, [])]
            d["boxes"].append({"id": own["id"] if own and not half else number_of(k), "title": own["title"] if own else b["title"], "ts": b["ts"], "mark": True, "by": b["by"],
                               "cells": [[c, r, here(t), n] for c, r, t, n in b["cells"] if t in self.things], "round": k})
        for b in d["boxes"]:
            if b["id"] in all_ or b["id"] < 0:
                b["all"] = True
        for new, thing in extra.items():
            name, unsure, other = self.name(thing, lang, players, votes)
            d["things"].append({"id": new, "name": name, "pic": self.things[thing]["pic"], **({"unsure": True} if unsure else {}), **({"lang": other} if other else {})})
        for t in d["things"]:                           # eigenes Ding: ohne Namen den der Runde
            if not t["name"] and t["id"] in self.map:
                t["name"], unsure, other = self.name(self.map[t["id"]], lang, players, votes)
                t |= {**({"unsure": True} if unsure else {}), **({"lang": other} if other else {})}
            elif t["name"] and t.get("hand") not in (True, lang) and t["id"] in self.map:
                thing = self.map[t["id"]]
                name, unsure, _ = self.name(thing, lang, players, votes)
                if unsure:
                    t["unsure"] = True                  # Gleichstand: Jeder behält seinen eigenen
                elif any(v["hand"] and v["lang"] == lang for v in votes[0].get(self.root(thing), {}).values()) and plain(LEVEL.sub("", name)) != plain(LEVEL.sub("", t["name"])):
                    t["name"] = name                    # ein Mitspieler hat ihn berichtigt, hier ist er nur gelesen. Die Stufe bleibt die eigene
        return d
