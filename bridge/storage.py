"""Was liegt in welcher Kiste? Der Hub schaut zu, wenn im Spiel eine Kiste offen ist (bridge/chests.py liest das Bild), und führt
je Spiel eine Liste: gemerkt/<spiel>/kisten.json, die Symbole daneben als kiste-<nr>.jpg.

{"things": [{"id", "name", "alt"}], "boxes": [{"id", "title", "own": Rucksack, "ts", "cells": [[Spalte, Zeile, Ding, Menge oder None]]}],
 "plain": [Überschriften, die mehrere Kisten tragen], "next": nächste Nummer für ein Ding}

Ein Spiel verrät nicht, welche Kiste offen ist. Wiedererkannt wird sie am Inhalt, denn der ändert sich nur, während sie offen ist. Der
Name darf wechseln; hat eine Kiste einen eigenen, zählt er mehr als der Inhalt. Bilder bleiben im Arbeitsspeicher, für die
Texterkennung liegen sie kurz im Ordner des Spiels und werden sofort gelöscht."""
import asyncio
import json
import logging
import os
import re
import threading
import time
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from . import chests, ocr
from .mapfollow import Grabber, foreground
from .quests import key

log = logging.getLogger("kisten")
LOOK_S = 0.5, 0.3               # Abstand der Blicke: nichts offen, Kiste offen
GATE_H = 360                    # so klein ist das Bild, in dem nach einem Raster gesucht wird
SEE_H = 720                     # und das, an dem eine Änderung auffällt
RESTLESS_S = 1.5                # kommt das Bild so lange nicht zur Ruhe, wird trotzdem gelesen
MAX_THINGS = 600
MAX_BOXES = 200
ICON = re.compile(r"kiste-\d{1,6}\.jpg")


def alike(now, was, hidden):
    """Wie gut passt der gelesene Inhalt zu einer bekannten Kiste, 0 bis 1? Halb zählt, was darin ist, halb, ob es noch am selben Platz liegt."""
    if not now or not was:
        return float(not now and not was)
    a, b = {c[2] for c in now}, {c[2] for c in was}
    there = {(c[0], c[1]): c for c in was}
    same = sum((o := there.get((c[0], c[1]))) is not None and o[2] == c[2] and (o[3] == c[3] or None in (o[3], c[3])) for c in now)
    if hidden:                                   # ein Teil ist verdeckt
        return (len(a & b) / len(a) + same / len(now)) / 2
    return (len(a & b) / len(a | b) + same / max(len(now), len(was))) / 2


def which(boxes, plain, title, cells, hidden):
    """Bekannte Kiste zu diesem Inhalt oder None."""
    named = [b for b in boxes if key(b["title"]) == key(title)]
    best = max(named, key=lambda b: alike(cells, b["cells"], hidden), default=None)
    if best and alike(cells, best["cells"], hidden) >= 0.5:
        return best
    if len(named) == 1 and plain and key(title) not in plain:      # eigener Name: Der Inhalt darf ganz anders sein
        return best
    other = max((b for b in boxes if b not in named), key=lambda b: alike(cells, b["cells"], hidden), default=None)
    return other if other and len(cells) >= 3 and alike(cells, other["cells"], hidden) >= 0.75 else None


class Storage:
    def __init__(self, keep):
        self.keep, self.bridge = keep, keep.bridge
        self.eye, self.pool = ThreadPoolExecutor(1, "kistenblick"), ThreadPoolExecutor(1, "kisten")      # zuschauen, lesen
        self.lock = threading.RLock()            # gelesen wird in einem eigenen Thread
        self.data, self.pics = {}, {}            # Spiel -> Liste; Spiel -> {Ding: Symbol}
        self.visit = 0                           # zählt, wie oft etwas offen war
        self.frames = deque(maxlen=6)            # noch nicht gelesene Bilder (Spiel, visit, Bild), das neueste hinten
        self.slots = None                        # (Spiel, visit, Höhe des Bildes, [(x, y, Schritt)]): alle Plätze, sobald einmal gelesen ist
        self.hints = []                          # (Spiel, Symbol, Name): Namen aus überholten Bildern
        self.open = None                         # {"visit", "ids": {Nr. des Fensters: Kiste}, "titles": {Kiste: zuletzt gelesene Überschrift}}
        self.last = self.before = None           # Bild beim letzten Lesen, beim letzten Blick
        self.rects = set()                       # Lage der Raster beim letzten Blick
        self.since, self.missed = 0, 0
        self.read = lambda files: ocr.run(files, [None] * len(files), 30)

    # -------- Ablage
    def folder(self, gid):
        return self.keep.store / gid

    def load(self, gid):
        if gid in self.data:
            return self.data[gid]
        p, d = self.folder(gid) / "kisten.json", {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            [(t["id"] + 0, t["name"] + "") for t in d["things"]]
            [(b["id"] + b["ts"], b["title"] + "", [(c + r + t, n is None or n + 0) for c, r, t, n in b["cells"]]) for b in d["boxes"]]
            [t + "" for t in d["plain"]]
        except FileNotFoundError:
            d = {}
        except (OSError, ValueError, TypeError, KeyError) as e:
            bad = p.with_name(time.strftime("kisten-kaputt-%Y%m%d-%H%M%S.json"))
            os.replace(p, bad)
            log.error("Kisten von %s nicht lesbar (%s), beiseitegelegt: %s", gid, e.__class__.__name__, bad.name)
            d = {}
        self.data[gid] = {"things": d.get("things", []), "boxes": d.get("boxes", []), "plain": d.get("plain", []),
                          "next": max([d.get("next", 1)] + [t["id"] + 1 for t in d.get("things", [])])}
        return self.data[gid]

    def save(self, gid):
        p = self.folder(gid) / "kisten.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(self.data[gid], ensure_ascii=False))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)

    def view(self, gid):
        """Fürs Tablet: {"all": alles zusammengezählt, "boxes": je Kiste}. Gleiche Namen zählen zusammen, Unbenanntes steht hinten."""
        with self.lock:
            d = json.loads(json.dumps(self.load(gid)))
        names = {t["id"]: t["name"] for t in d["things"]}

        def items(cells):
            out = {}
            for _, _, t, n in cells:
                name = names.get(t, "")
                i = out.setdefault(key(name) or t, {"name": name, "img": f"kiste-{t}.jpg", "n": 0, "more": False})
                i["n"] += n or 0
                i["more"] = i["more"] or n is None       # eine Menge war nicht zu lesen
            return sorted(out.values(), key=lambda i: (not i["name"], i["name"].casefold(), i["img"]))
        boxes = sorted(d["boxes"], key=lambda b: (not b.get("own"), b["title"].casefold(), b["id"]))
        return {"all": items([c for b in boxes for c in b["cells"]]),
                "boxes": [{"id": b["id"], "title": b["title"], "own": bool(b.get("own")), "ts": b["ts"], "items": items(b["cells"])} for b in boxes]}

    def stored(self, gid):
        """{Name eines Materials ohne Leer- und Sonderzeichen: Menge in allen Kisten}, ohne den Rucksack: Den zählen Rezepte im Spiel selbst mit."""
        out = {}
        with self.lock:
            d = self.load(gid)
            names = {t["id"]: key(t["name"]) for t in d["things"] if t["name"]}
            for b in d["boxes"]:
                for _, _, t, n in b["cells"] if not b.get("own") else ():
                    if t in names:
                        out[names[t]] = out.get(names[t], 0) + (n or 0)
        return out

    def drop(self, gid, box):
        """Kiste aus der Liste nehmen (im Spiel abgebaut). Öffnet man sie doch wieder, ist sie neu."""
        with self.lock:
            d = self.load(gid)
            left = [b for b in d["boxes"] if b["id"] != box]
            if len(left) == len(d["boxes"]):
                return False
            d["boxes"], self.open, self.last = left, None, None
            self.save(gid)
            return True

    # -------- Gelesenes eintragen
    def known(self, cv, np, gid):
        if gid not in self.pics:
            self.pics[gid] = {}
            for t in self.load(gid)["things"]:
                f = self.folder(gid) / f"kiste-{t['id']}.jpg"
                pic = cv.imdecode(np.frombuffer(f.read_bytes(), np.uint8), cv.IMREAD_COLOR) if f.is_file() else None
                if pic is not None and pic.shape[:2] == (chests.SIDE, chests.SIDE):
                    self.pics[gid][t["id"]] = pic
        return self.pics[gid]

    def things(self, cv, np, gid, icons):
        """Symbole -> Nummern der Dinge, neue werden angelegt."""
        d, known = self.load(gid), self.known(cv, np, gid)
        out, ids = [], list(known)
        dist = chests.distances(cv, np, icons, [known[i] for i in ids])
        new = []
        for n, pic in enumerate(icons):
            best = int(dist[n].argmin()) if ids else -1
            if best >= 0 and dist[n][best] < chests.SAME:
                out.append(ids[best])
                continue
            again = chests.distances(cv, np, [pic], [known[i] for i in new])[0] if new else []
            if len(again) and again.min() < chests.SAME:
                out.append(new[int(again.argmin())])
                continue
            if len(d["things"]) >= MAX_THINGS:
                out.append(None)
                continue
            i, d["next"] = d["next"], d["next"] + 1              # nie doppelt vergeben: Das Tablet merkt sich die Bilder
            f = self.folder(gid) / f"kiste-{i}.jpg"
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(cv.imencode(".jpg", pic, [cv.IMWRITE_JPEG_QUALITY, 92])[1].tobytes())
            known[i] = pic
            d["things"].append({"id": i, "name": ""})
            new.append(i)
            out.append(i)
        return out

    def name(self, gid, thing, name):
        """Name aus dem Hinweisfenster. Ein anderer als der bekannte gilt erst, wenn er zweimal nacheinander kam."""
        t = next((t for t in self.load(gid)["things"] if t["id"] == thing), None)
        if not t or t["name"] == name:
            return bool(t and t.pop("alt", None))
        if t["name"] and t.get("alt") != name:
            t["alt"] = name
        else:
            t["name"] = name
            t.pop("alt", None)
        return True

    def prune(self, gid):
        """Dinge ohne Namen, die nirgends liegen, vergessen: Oft war es nur ein Bild mitten im Verschieben."""
        d = self.load(gid)
        used = {c[2] for b in d["boxes"] for c in b["cells"]}
        for t in [t for t in d["things"] if not t["name"] and t["id"] not in used]:
            d["things"].remove(t)
            self.pics.get(gid, {}).pop(t["id"], None)
            (self.folder(gid) / f"kiste-{t['id']}.jpg").unlink(missing_ok=True)

    def take(self, gid, panels, tip, now, visit=0):
        """Gelesene Fenster eintragen. panels: [{"title", "own", "hidden", "cells": {(Spalte, Zeile): (Ding, Menge)}}] -> hat sich etwas geändert?"""
        d = self.load(gid)
        was = json.dumps(d)
        if not self.open or self.open["visit"] != (gid, visit):
            self.open = {"visit": (gid, visit), "ids": {}, "titles": {}}
        for n, p in enumerate(panels):
            cells = [[c, r, t, a] for (c, r), (t, a) in sorted(p["cells"].items(), key=lambda e: (e[0][1], e[0][0])) if t is not None]
            box = next((b for b in d["boxes"] if b["id"] == self.open["ids"].get(n)), None)
            if p["own"]:
                box = box or next((b for b in d["boxes"] if b.get("own")), None)
            elif not box:
                taken = set(self.open["ids"].values())
                box = which([b for b in d["boxes"] if not b.get("own") and b["id"] not in taken], d["plain"], p["title"], cells, p["hidden"])
            if not box:
                if len(d["boxes"]) >= MAX_BOXES:
                    continue
                if not p["own"] and key(p["title"]) not in d["plain"] and any(key(b["title"]) == key(p["title"]) for b in d["boxes"]):
                    d["plain"].append(key(p["title"]))           # so heißt jede Kiste
                box = {"id": max((b["id"] for b in d["boxes"]), default=0) + 1, "title": p["title"], "own": p["own"], "ts": now, "cells": []}
                d["boxes"].append(box)
            self.open["ids"][n] = box["id"]
            if p["title"] != box["title"]:
                if self.open["titles"].get(box["id"]) == p["title"]:     # zweimal gleich gelesen: umbenannt
                    if not p["own"] and key(box["title"]) not in d["plain"] and key(box["title"]) != key(p["title"]):
                        d["plain"].append(key(box["title"]))
                    box["title"] = p["title"]
                self.open["titles"][box["id"]] = p["title"]
            else:
                self.open["titles"].pop(box["id"], None)
            old = {(c[0], c[1]): c for c in box["cells"]}
            for c in cells:                      # Menge nicht lesbar: Die alte gilt, wenn dort noch dasselbe liegt
                if c[3] is None and (o := old.get((c[0], c[1]))) and o[2] == c[2]:
                    c[3] = o[3]
            if p["hidden"]:
                cells += [c for at, c in old.items() if at not in p["cells"]]
            if cells != box["cells"]:
                box["cells"] = cells
            if json.dumps(d) != was:
                box["ts"] = now
        if tip:
            at = panels[tip[0]]["cells"].get(tip[1])
            if at and at[0] is not None:
                self.name(gid, at[0], tip[2])
        return json.dumps(d) != was

    # -------- Zuschauen
    def active(self):
        """Laufendes Spiel, dessen Kisten gelesen werden: Überlebensspiele, oder wo es schon welche gibt."""
        gid = self.bridge.game
        return gid if gid and self.bridge.mapfollow.installed() and (self.keep.kind(gid) == "survival" or self.load(gid)["boxes"]) else None

    def closed(self):
        """Nichts mehr offen. Was noch zu lesen ist, wird fertig gelesen."""
        if self.before is not None:
            self.visit += 1
        self.last = self.before = None

    def look(self, gid, cam):
        """Ein Blick auf das Spielfenster (blockierend): Steht dort etwas Neues, liegt es danach in self.frames."""
        cv, np = self.bridge.mapfollow.libs
        win = foreground()
        if not win or not self.bridge.mapfollow._is_game(gid, win[0]):
            return self.closed()
        view = cam.grab(win[1])
        high, wide = view.shape[:2]

        def small(h):
            f = min(1.0, h / high)
            return cv.cvtColor(cv.resize(view, (round(wide * f), round(high * f)), interpolation=cv.INTER_AREA), cv.COLOR_BGRA2GRAY)
        grids = chests.lattices(np, chests.squares(cv, np, small(GATE_H)))
        if sum(len(g["cells"]) for g in grids) < 2:
            self.missed += 1
            if self.missed > 1:
                self.closed()
            return
        self.missed = 0
        now, before, seen = time.monotonic(), self.before, small(SEE_H)
        f = seen.shape[0] / GATE_H
        rects = set()                            # nur das Innere der Felder: Der Rahmen des gewählten pulsiert, daneben flackert vielleicht ein Feuer
        for g in (g for g in grids if g["y"] < 0.7 * GATE_H):
            cols, rows = zip(*g["cells"])
            rects |= {tuple(max(0, round(f * v)) for v in (x - 0.36 * g["step"], y - 0.36 * g["step"], x + 0.36 * g["step"], y + 0.36 * g["step"]))
                      for x in (g["x"] + c * g["step"] for c in range(max(cols) + 1)) for y in (g["y"] + r * g["step"] for r in range(max(rows) + 1))}
        if self.slots and self.slots[:2] == (gid, self.visit):       # im kleinen Bild fehlen oft ganze Reihen
            f = seen.shape[0] / self.slots[2]
            rects = {tuple(max(0, round(f * v)) for v in (x - 0.36 * d, y - 0.36 * d, x + 0.36 * d, y + 0.36 * d)) for x, y, d in self.slots[3]}
        where, self.rects = rects | self.rects, rects        # auch dort, wo eben noch etwas lag
        self.before = seen

        def differs(a):
            return a is None or a.shape != seen.shape or any(
                int((cv.absdiff(a[t:b, l:r], seen[t:b, l:r]) > 30).sum()) >= 4 for l, t, r, b in where)
        if not differs(self.last):
            self.since = 0
            return
        self.since = self.since or now
        if differs(before) and now - self.since < RESTLESS_S:
            return                               # blendet noch ein, oder es wird gerade etwas verschoben
        self.last, self.since = seen, 0
        self.frames.append((gid, self.visit, cv.cvtColor(view, cv.COLOR_BGRA2BGR)))

    def number(self, cv, np, gid, got):
        """Symbole in gelesenen Fenstern durch die Nummern der Dinge ersetzen."""
        flat = [(p, q) for p in got["panels"] for q in p["cells"]]
        ids = dict(zip([(id(p), q) for p, q in flat], self.things(cv, np, gid, [p["cells"][q][0] for p, q in flat])))
        for p in got["panels"]:
            p["cells"] = {q: (ids[id(p), q], c[1]) for q, c in p["cells"].items()}

    def watch(self, gid):
        cam = Grabber(self.bridge.mapfollow.libs[1])
        try:
            self.look(gid, cam)
        finally:
            cam.close()

    def digest(self):
        """Das neueste Bild lesen und eintragen (blockierend) -> Spiel, wenn sich etwas geändert hat."""
        todo = []
        while self.frames:
            todo.append(self.frames.popleft())
        if not todo:
            return None
        cv, np = self.bridge.mapfollow.libs
        for n, (gid, visit, img) in enumerate(todo[:-1]):        # wer schnell über die Dinge fährt, soll trotzdem alle Namen bekommen
            self.folder(gid).mkdir(parents=True, exist_ok=True)
            if (gid, visit) != todo[n + 1][:2]:                  # das letzte Bild, bevor zu war: zählt ganz
                self.frames.extendleft(reversed(todo[n + 1:]))
                todo = todo[:n + 1]
                break
            if found := chests.hint(cv, np, img, self.read, self.folder(gid)):
                self.hints.append((gid, *found))
        gid, visit, img = todo[-1]
        self.folder(gid).mkdir(parents=True, exist_ok=True)
        got = chests.read(cv, np, img, self.read, self.folder(gid))
        if not got:
            return None
        self.slots = gid, visit, img.shape[0], got["slots"]
        if any(f[:2] == (gid, visit) for f in self.frames):      # inzwischen wieder etwas verschoben: Dieses Bild ist überholt
            if got["tip"]:
                n, q, name = got["tip"]
                self.hints.append((gid, got["panels"][n]["cells"][q][0], name))
            return None
        with self.lock:
            self.number(cv, np, gid, got)
            changed = self.take(gid, got["panels"], got["tip"], int(time.time() * 1000), visit)
            known, hints, self.hints = self.known(cv, np, gid), [h for h in self.hints if h[0] == gid], []
            dist = chests.distances(cv, np, [h[1] for h in hints], list(known.values()))
            for d, (_, _, name) in zip(dist, hints):
                if len(d) and d.min() < chests.SAME:
                    changed = self.name(gid, list(known)[int(d.argmin())], name) or changed
            self.prune(gid)
            if changed:
                self.save(gid)
        return gid if changed else None

    async def reading(self):
        gid = await asyncio.get_running_loop().run_in_executor(self.pool, self.digest)
        if gid:
            d = self.data[gid]
            log.info("Kisten %s: %d Kisten, %d Dinge, %d ohne Namen", gid, sum(not b.get("own") for b in d["boxes"]), len(d["things"]), sum(not t["name"] for t in d["things"]))
            await self.keep.tell(self.keep.msg())

    async def run(self):
        loop, bad, gid, checked, job = asyncio.get_running_loop(), 0, None, float("-inf"), None
        while True:
            try:
                if time.monotonic() - checked > 2:
                    gid, checked = self.active(), time.monotonic()
                if gid and not self.bridge.mapfollow.libs and not await self.bridge.mapfollow.work(self.bridge.mapfollow._libs):
                    gid = None
                if gid and gid == self.bridge.game:
                    await loop.run_in_executor(self.eye, self.watch, gid)
                if job and job.done():
                    job, done = None, job
                    done.result()
                if self.frames and not job:
                    job = asyncio.ensure_future(self.reading())
                bad = 0
            except Exception as e:  # noqa: BLE001 - z. B. Bildschirm gesperrt, Texterkennung hängt
                bad += 1
                if bad in (1, 20):
                    log.error("Kisten: %s: %s", e.__class__.__name__, e)
                self.last = None
                await asyncio.sleep(min(60, 2 * bad))
            await asyncio.sleep(LOOK_S[self.before is not None] if gid else 2)
