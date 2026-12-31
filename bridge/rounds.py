"""Stand einer Koop-Runde auf diesem PC, ohne Netz: ablegen, Symbole zuordnen, für die Anzeige mit der eigenen Liste zusammenlegen.

Liegt in gemerkt/<spiel>/runde/<runde>/: stand.json und die Symbole, benannt nach ihrem Inhalt. kisten.json fasst hier niemand an: Ein Fehler im Abgleich
kann die eigene Liste nicht beschädigen, und Runde verlassen heißt nur, den Ordner zu löschen.

Dem Server traut der Hub nicht: Felder und Längen werden geprüft, Symbole neu gespeichert, Dateinamen vergibt der Hub selbst.
stand.json: {"rev", "epoch", "things": {Nummer: {"pic", "same"}}, "boxes": {Schlüssel: {"title", "cells", "ts", "by", "gone"}}, "votes": {Nummer: {Person: {"lang", "name", "hand"}}},
 "map": {eigenes Ding: Ding der Runde}}. "same" zeigt immer auf eine kleinere Nummer. Zeiten in ms nach der Uhr dieses PCs; der Server schickt nur, wie alt etwas ist.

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
MAX_VOTES = 64                  # je Ding, auch von früheren Mitspielern
MAX_ICON = 10 * 1024
SLACK_MS = 2000                 # so viel jünger wirkt eine Lesung durch den Weg über den Server: Die eigene käme sonst als neuere zurück
ROUND = re.compile(r"[\w-]{1,40}", re.A)
PIC = re.compile(r"runde-[0-9a-f]{16}\.jpg")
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


class Round:
    def __init__(self, folder, clock=time.time):
        self.dir, self.clock, self.lock = folder, clock, threading.RLock()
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
        except FileNotFoundError:
            pass
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:       # kein Verlust: Der Server hat alles
            log.warning("Koop: Stand der Runde nicht lesbar (%s), er wird neu geholt", e.__class__.__name__)
            self.clear()

    def clear(self):
        self.rev, self.epoch, self.things, self.boxes, self.votes, self.map = 0, None, {}, {}, {}, {}
        self.new = None                         # laufender Abgleich: things, boxes, votes, full
        self.pics.clear()

    @locked
    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "stand.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps({k: getattr(self, k) for k in ("rev", "epoch", "things", "boxes", "votes", "map")}, ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.dir / "stand.json")

    @locked
    def delete(self):
        self.clear()
        shutil.rmtree(self.dir, ignore_errors=True)

    # -------- vom Server
    @locked
    def welcome(self, full):
        """Beginnt der Abgleich von vorn, können die Nummern der Dinge andere sein."""
        self.new = SimpleNamespace(full=full, things={}, boxes={}, votes={}) if full else SimpleNamespace(
            full=full, things=dict(self.things), boxes=dict(self.boxes), votes={i: dict(v) for i, v in self.votes.items()})

    @locked
    def ready(self, rev, epoch):
        """Alles da -> True. Erst jetzt gilt und liegt auf der Platte, was seit welcome kam."""
        if not self.new or not number(rev, 0, 2 ** 53) or not isinstance(epoch, (str, int)):
            return False
        new, self.new = self.new, None
        self.rev, self.epoch, self.things, self.boxes, self.votes = rev, epoch, new.things, new.boxes, new.votes
        if new.full:
            self.map = {}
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
            good = {(c[0], c[1]): c for c in cells[:MAX_CELLS] if isinstance(c, list) and len(c) == 4 and number(c[0], 0, 99) and number(c[1], 0, 99) and number(c[2], 1, 2 ** 53)
                    and (c[3] is None or number(c[3], 0, 10 ** 9))}
            to.boxes[k] = {"title": text(b.get("title"), 80), "cells": list(good.values()), "ts": self.now() - b["age"], "by": b.get("by") if number(b.get("by"), 1, 2 ** 53) else 0,
                           "gone": b.get("gone") is True}
        for v in m["votes"] if isinstance(m.get("votes"), list) else []:
            if not isinstance(v, dict) or not number(i := v.get("thing"), 1, 2 ** 53) or not number(who := v.get("player"), 1, 2 ** 53) or not (name := text(v.get("name"), 80)):
                continue
            if i in to.votes or len(to.votes) < MAX_THINGS:
                there = to.votes.setdefault(i, {})
                if who in there or len(there) < MAX_VOTES:
                    there[who] = {"lang": text(v.get("lang"), 2), "name": name, "hand": v.get("hand") is True}
        if not self.new and number(m.get("rev"), self.rev, 2 ** 53):
            self.rev = m["rev"]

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
        return [i for i in left if i not in self.map], [(ids[a], heads[b]) for a, b in ask if ids[a] not in self.map]

    @locked
    def learn(self, own, thing):
        """Hochgeladen oder am Tablet bestätigt: Dieses eigene Ding ist jenes der Runde."""
        self.map[own] = thing

    @locked
    def name(self, thing, lang, players=None):
        """Name nach Stimmen -> (Name, unsicher?, Sprache, falls es ihn nur in einer anderen gibt). players: {Person: Sprache}; wer nicht mehr mitspielt oder
        inzwischen in einer anderen Sprache spielt, zählt nicht."""
        thing, by = self.root(thing), {}
        for t in sorted(self.votes):                    # nach dem Zusammenlegen hat jemand vielleicht zwei Stimmen: von Hand vor gelesen, dann die ältere Nummer
            if t in self.things and self.root(t) == thing:
                for p, v in self.votes[t].items():
                    if (players is None or players.get(p) == v["lang"]) and (p not in by or v["hand"] and not by[p]["hand"]):
                        by[p] = v
        votes = list(by.values())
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
        groups.sort(key=lambda g: -len(g[1]))
        names = groups[0][1]
        return max(sorted(set(names)), key=names.count), len(groups) > 1 and len(groups[1][1]) == len(names), None if here else use[0]["lang"]

    # -------- Anzeige
    @locked
    def merged(self, d, lang, players=None):
        """Eigene Liste d (Kopie) und Runde zusammen, im selben Format. Je Name gilt die neueste Lesung, die eigene also sofort. Kisten ohne #, unterwegs geöffnete
        und der Rucksack bleiben, wie sie sind. Was es nur in der Runde gibt, hat negative Nummern; Dinge bringen ihr Bild als "pic" mit."""
        back, names = {}, {t["id"]: t["name"] for t in d["things"]}
        for a, b in self.map.items():
            if a in names:
                back.setdefault(self.root(b), a)
        extra, mine = {}, {}

        def here(thing):
            thing = self.root(thing)
            if thing in back:
                return back[thing]
            extra[-thing] = thing
            return -thing
        for b in d["boxes"]:                            # zwei eigene mit demselben Namen („twice“) sind für die Runde eine
            if b.get("mark") and not b.get("loot") and not b.get("own"):
                mine.setdefault(shape(b["title"]), []).append(b)
        for k, b in self.boxes.items():
            own = max(mine.get(k, []), key=lambda x: x["ts"], default=None)
            if own and own["ts"] >= b["ts"] - SLACK_MS:
                continue
            if b["gone"]:
                d["boxes"] = [x for x in d["boxes"] if x not in mine.get(k, [])]
                continue
            new = {(c, r): (back.get(self.root(t), -self.root(t)), n) for c, r, t, n in b["cells"] if t in self.things}
            if own and {(c, r): (t, n) for c, r, t, n in own["cells"]} == new:       # nichts Neues, nur später angesehen
                own.update(ts=b["ts"], by=b["by"])
                continue
            d["boxes"] = [x for x in d["boxes"] if x not in mine.get(k, [])]
            d["boxes"].append({"id": own["id"] if own else -1 - zlib.crc32(k.encode()), "title": own["title"] if own else b["title"], "ts": b["ts"], "mark": True, "by": b["by"],
                               "cells": [[c, r, here(t), n] for c, r, t, n in b["cells"] if t in self.things], "round": k})
        for new, thing in extra.items():
            name, unsure, other = self.name(thing, lang, players)
            d["things"].append({"id": new, "name": name, "pic": self.things[thing]["pic"], **({"unsure": True} if unsure else {}), **({"lang": other} if other else {})})
        for t in d["things"]:                           # eigenes Ding ohne Namen: den der Runde, aber nie einen anderen darüber
            if not t["name"] and t["id"] in self.map:
                t["name"], _, other = self.name(self.map[t["id"]], lang, players)
                if other:
                    t["lang"] = other
        return d
