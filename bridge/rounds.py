"""Stand einer Koop-Runde auf diesem PC, ohne Netz: ablegen, Symbole zuordnen, für die Anzeige mit der eigenen Liste zusammenlegen.

Liegt in gemerkt/<spiel>/runde/<runde>/: stand.json und die Symbole, benannt nach ihrem Inhalt. kisten.json fasst hier niemand an: Ein Fehler im Abgleich
kann die eigene Liste nicht beschädigen, und Runde verlassen heißt nur, den Ordner zu löschen.

Dem Server traut der Hub nicht: Felder und Längen werden geprüft, Symbole neu gespeichert, Dateinamen vergibt der Hub selbst.
stand.json: {"rev", "epoch", "things": {Nummer: {"pic", "same"}}, "boxes": {Schlüssel: {"title", "cells", "ts", "by", "gone"}}, "votes": {Nummer: {Person: {"lang", "name", "hand"}}},
 "map": {eigenes Ding: Ding der Runde}}. Zeiten in ms nach der Uhr dieses PCs; der Server schickt nur, wie alt etwas ist."""
import base64
import binascii
import hashlib
import json
import logging
import os
import re
import shutil
import time
import zlib

from . import chests
from .quests import alike as similar, key as plain
from .storage import shape

log = logging.getLogger("koop")
SURE = 0.1                      # gemessen am 31.12.2026 an drei PCs: darunter 296 Paare, keines falsch
MAYBE = 0.2                     # dazwischen 19 Paare, 2 falsch: nachfragen
MAX_THINGS, MAX_BOXES, MAX_CELLS, MAX_PLAYERS = 1500, 200, 400, 16      # wie der Server
MAX_ICON = 10 * 1024
ROUND = re.compile(r"[\w-]{1,40}", re.A)
PIC = re.compile(r"runde-[0-9a-f]{16}\.jpg")
LEVEL = re.compile(r"\s+[IVX]{1,5}$")           # Stufe am Ende: Zauber jeder Stufe haben dasselbe Symbol


def number(v, low, high):
    return type(v) is int and low <= v <= high


def text(v, size):
    return v[:size] if isinstance(v, str) else ""


def pairs(np, dist):
    """Abstände (eigene, der Runde) -> ({eigene Zeile: Spalte}, [(Zeile, Spalte)] zum Nachfragen). Nur, wer sich gegenseitig am nächsten ist."""
    if not dist.size:
        return {}, []
    row, col = dist.argmin(1), dist.argmin(0)
    near = [(i, int(j), dist[i][j]) for i, j in enumerate(row) if col[j] == i]
    return {i: j for i, j, d in near if d < SURE}, [(i, j) for i, j, d in near if SURE <= d < MAYBE]


class Round:
    def __init__(self, folder, clock=time.time):
        self.dir, self.clock = folder, clock
        self.pics = {}                          # Name der Datei -> Symbol, nur zum Vergleichen
        self.clear()
        try:
            d = json.loads((folder / "stand.json").read_text(encoding="utf-8"))
            self.rev, self.epoch = d["rev"] + 0, d["epoch"]
            self.things = {int(i): {"pic": t["pic"] + "", "same": t.get("same")} for i, t in d["things"].items()}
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

    def save(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        tmp = self.dir / "stand.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps({k: getattr(self, k) for k in ("rev", "epoch", "things", "boxes", "votes", "map")}, ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.dir / "stand.json")

    def delete(self):
        self.clear()
        shutil.rmtree(self.dir, ignore_errors=True)

    # -------- vom Server
    def welcome(self, full):
        """Beginnt der Abgleich von vorn, können die Nummern der Dinge andere sein. Auf der Platte bleibt der alte Stand, bis der neue ganz da ist."""
        if full:
            self.clear()

    def ready(self, rev, epoch):
        if not number(rev, 0, 2 ** 53) or not isinstance(epoch, (str, int)):
            return
        self.rev, self.epoch = rev, epoch
        self.save()
        used = {t["pic"] for t in self.things.values()}
        for f in self.dir.glob("runde-*.jpg"):
            if f.name not in used:
                f.unlink(missing_ok=True)

    def state(self, cv, np, m):
        """Ein Teil des Stands. Was nicht stimmt, fehlt danach nur."""
        for t in m["things"] if isinstance(m.get("things"), list) else []:
            if isinstance(t, dict) and number(t.get("id"), 1, 2 ** 53) and (t["id"] in self.things or len(self.things) < MAX_THINGS):
                same = t.get("same")
                if pic := self.icon(cv, np, t.get("icon")):
                    self.things[t["id"]] = {"pic": pic, "same": same if number(same, 1, t["id"] - 1) else None}      # nur auf Kleinere: kein Kreis
        for b in m["boxes"] if isinstance(m.get("boxes"), list) else []:
            k = text(b.get("key"), 80) if isinstance(b, dict) else ""
            cells = b.get("cells") if k else None
            if not isinstance(cells, list) or not number(b.get("age"), 0, 2 ** 53) or k not in self.boxes and len(self.boxes) >= MAX_BOXES:
                continue
            good = [c for c in cells[:MAX_CELLS] if isinstance(c, list) and len(c) == 4 and number(c[0], 0, 99) and number(c[1], 0, 99) and number(c[2], 1, 2 ** 53) and c[2] in self.things
                    and (c[3] is None or number(c[3], 0, 10 ** 9))]
            self.boxes[k] = {"title": text(b.get("title"), 80), "cells": good, "ts": self.now() - b["age"], "by": b.get("by") if number(b.get("by"), 1, 2 ** 53) else 0, "gone": b.get("gone") is True}
        for v in m["votes"] if isinstance(m.get("votes"), list) else []:
            if isinstance(v, dict) and v.get("thing") in self.things and number(v.get("player"), 1, 2 ** 53) and text(v.get("name"), 80):
                self.votes.setdefault(v["thing"], {})[v["player"]] = {"lang": text(v.get("lang"), 2), "name": text(v["name"], 80), "hand": v.get("hand") is True}

    def icon(self, cv, np, data):
        """Neu gespeichert statt übernommen: Was sonst noch in der Datei stünde, kommt nicht auf die Platte -> Dateiname oder None"""
        try:
            raw = base64.b64decode(data, validate=True) if isinstance(data, str) and len(data) < 2 * MAX_ICON else b""
        except (binascii.Error, ValueError):
            return None
        # Maße aus dem Kopf lesen, bevor OpenCV auspackt: Ein kleines JPEG kann riesig sein
        size = re.search(rb"\xff[\xc0-\xc2]..\x08(..)(..)", raw, re.S) if raw[:3] == b"\xff\xd8\xff" else None
        if not size or {int.from_bytes(s, "big") for s in size.groups()} != {chests.SIDE}:
            return None
        name = f"runde-{hashlib.sha256(raw).hexdigest()[:16]}.jpg"
        if name not in self.pics:
            pic = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_COLOR)
            if pic is None or pic.shape[:2] != (chests.SIDE, chests.SIDE):
                return None
            self.pics[name] = pic
            self.dir.mkdir(parents=True, exist_ok=True)
            if not (self.dir / name).is_file():
                (self.dir / name).write_bytes(cv.imencode(".jpg", pic, [cv.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())
        return name

    def now(self):
        return round(1000 * self.clock())

    # -------- Dinge
    def root(self, thing):
        while (t := self.things.get(thing)) and t["same"] in self.things:
            thing = t["same"]
        return thing

    def match(self, cv, np, own):
        """own: {eigenes Ding: Symbol}. Merkt sich in map, was dasselbe ist -> ([neue Dinge], [(eigenes, der Runde) zum Nachfragen, zählt vorerst als neu])"""
        self.map = {a: b for a, b in self.map.items() if a in own and b in self.things}
        left = [i for i in own if i not in self.map]
        if not left:
            return [], []
        for t in self.things.values():
            if t["pic"] not in self.pics:
                f = self.dir / t["pic"]
                pic = cv.imdecode(np.frombuffer(f.read_bytes(), np.uint8), cv.IMREAD_COLOR) if f.is_file() else None
                if pic is not None:
                    self.pics[t["pic"]] = pic
        ids, theirs = list(own), [i for i, t in self.things.items() if not t["same"] and t["pic"] in self.pics]
        sure, ask = pairs(np, chests.distances(cv, np, [own[i] for i in ids], [self.pics[self.things[i]["pic"]] for i in theirs]))
        self.map.update({ids[a]: theirs[b] for a, b in sure.items() if ids[a] not in self.map})
        return [i for i in left if i not in self.map], [(ids[a], theirs[b]) for a, b in ask if ids[a] not in self.map]

    def name(self, thing, lang, players=None):
        """Name nach Stimmen -> (Name, unsicher?, Sprache, falls es ihn nur in einer anderen gibt). players: Wer nicht mehr mitspielt, zählt nicht."""
        thing = self.root(thing)
        votes = [v for t, vs in self.votes.items() if self.root(t) == thing for p, v in vs.items() if players is None or p in players]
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
    def merged(self, d, lang, players=None):
        """Eigene Liste d (Kopie) und Runde zusammen, im selben Format. Je Name gilt die neueste Lesung, die eigene also sofort. Kisten ohne #, unterwegs geöffnete
        und der Rucksack bleiben, wie sie sind. Was es nur in der Runde gibt, hat negative Nummern; Dinge bringen ihr Bild als "pic" mit."""
        back, names = {}, {t["id"]: t["name"] for t in d["things"]}
        for a, b in self.map.items():
            if a in names:
                back.setdefault(self.root(b), a)
        extra, out = {}, []

        def here(thing):
            thing = self.root(thing)
            if thing in back:
                return back[thing]
            extra[-thing] = thing
            return -thing
        mine = {shape(b["title"]): b for b in d["boxes"] if b.get("mark") and not b.get("loot") and not b.get("own")}
        for k, b in self.boxes.items():
            own = mine.get(k)
            if own and own["ts"] >= b["ts"]:
                continue
            if own:
                out.append(own["id"])                   # ersetzt oder von jemandem aus der Liste genommen
            if not b["gone"]:
                d["boxes"].append({"id": own["id"] if own else -1 - zlib.crc32(k.encode()), "title": own["title"] if own else b["title"], "ts": b["ts"], "mark": True, "by": b["by"],
                                   "cells": [[c, r, here(t), n] for c, r, t, n in b["cells"]], "round": k})
        d["boxes"] = [b for b in d["boxes"] if b["id"] not in out or "round" in b]
        for new, thing in extra.items():
            name, unsure, other = self.name(thing, lang, players)
            d["things"].append({"id": new, "name": name, "pic": self.things[thing]["pic"], **({"unsure": True} if unsure else {}), **({"lang": other} if other else {})})
        for t in d["things"]:                           # eigenes Ding ohne Namen: den der Runde, aber nie einen anderen darüber
            if not t["name"] and t["id"] in self.map:
                t["name"], _, other = self.name(self.map[t["id"]], lang, players)
                if other:
                    t["lang"] = other
        return d
