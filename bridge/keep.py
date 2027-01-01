"""Gemerktes je Spiel: Bildausschnitte, Notizen und ein Timer. Ausgelöst am Tablet (web/merken/), Rahmen und Text am
PC (bridge/snip.py, eigener Prozess).

Ablage: gemerkt/<spiel>/ mit <zeit>.jpg und liste.json, dazu zuletzt.txt (zuletzt gelaufenes Spiel), spielarten.json (bridge/steamkind.py) und
entwurf-*.json (Notiz, die nicht gespeichert werden konnte: wird nachgeholt). liste.json:
{"share": letzter Rahmen, "items": [{"id", "files": [...], "done", "at", "n", "title"}], "notes": [{"id", "text", "ts", "done", "at", "n"}],
 "marks": [{"id", "label", "at", "color"}], "hide": [ausgeblendete Marken],
 "qshare": Rahmen um das Tagebuch, "qlow": unterste Zeile darin, "quests": [{"id", "title", "by", "group", "text", "done", "at", "n", "hints", "src", "shown", "asked", "named"}],
 "rshares": Bereiche mit einem Rezept {"bag": Rahmen, "bench": Rahmen} (leer = ganzer Bildschirm), "rsure": Dieses Spiel schreibt eine feste Zeile über seine Rezepte, "recipes": [{"id", "title", "ts", "own", "parts": [{"name", "from", "need"}], "done"}],
 "stock": [{"name", "n", "ts"}], "english": {Material: [englischer Name, Herkunft]}, "where": {Material: {"text", "cats", "src"}}}
"at" = Stelle auf der Map-Genie-Karte: von selbst, wenn die Karte im Spiel kurz vorher offen war (bridge/mapfollow.py),
sonst per Tipp auf die Karte. Marken sind eigene Punkte auf der Karte, z. B. „Eisen“.
"n" = feste Nummer auf der Karte, solange der Eintrag offen ist.
"title" = erste Zeile des Bildes laut Texterkennung (bridge/ocr.py), "" wenn dort nichts zu lesen war.
Quests liest bridge/quests.py aus einem Bild des Tagebuchs, das danach gelöscht wird. "hints" sind drei Hinweise der KI
(bridge/ai_hints.py); ans Tablet gehen nur die ersten "shown". "asked" = Tagebuchtext, zu dem sie gehören, "none" = Text, zu dem sich nichts fand.
Rezepte liest bridge/recipes.py; der Bestand ist die zuletzt gelesene Menge je Material. Die Karte im Panel ist die
Karten-Kachel des Launchers; die Seite meldet nur, wo Platz für sie ist (keep_map_box -> panel_map).
Alles bleibt am PC; es sehen nur gekoppelte Tablets per USB, im WLAN, solange es am PC nicht ausgeschaltet ist (Bridge.game_view).
"""
import asyncio
import json
import logging
import math
import os
import re
import sys
import time
import zlib
from pathlib import Path

from PIL import Image

from . import ai_hints, craft, i18n, ocr, pcview, quests, reader, recipes, saves, themes
from .fields import Layouts
from .mapfollow import libs, parse_url
from .steamkind import SteamKinds
from .storage import ICON, Storage

log = logging.getLogger("merken")
ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "gemerkt"
MAX_TEXT = 4000
MAX_SHARED = 2000               # so viel einer Notiz bekommen Mitspieler (server/koop_server.py)
MAX_PAGES = 40                  # Seiten je Eintrag
FREE = "allgemein"              # Ablage, solange noch nie ein Spiel lief
PLACE_S = 15 * 60               # so alt darf die Stelle auf der Karte höchstens sein
TIMER_MAX = 600                 # Minuten
FILE = re.compile(r"\d{8}-\d{6}(-\d+)?\.jpg")
SURVIVAL = re.compile(r"^ark\b|\b(?:survival|enshrouded|project zomboid|valheim|palworld|conan exiles|7 days to die|green hell|subnautica|grounded|v rising|dayz"
                      r"|raft|the forest|sons of the forest|the long dark|icarus|nightingale|soulmask|once human|core keeper)\b", re.I)
HOLD = 3                        # so viele Sekunden nach einer unlesbaren Liste muss wieder eine passen, sonst war das Tagebuch zu
READ_WAIT = 30                  # so viele Sekunden ohne Lebenszeichen vom Fenster-Prozess beim Mitlesen
KINDS = {"item": "items", "note": "notes", "mark": "marks", "quest": "quests", "recipe": "recipes"}
SCREEN = {"keep_shot", "keep_frame", "keep_quests", "keep_recipe", "keep_macro"}      # braucht das Spiel vorn am PC
MAX_LABEL = 40
WHOLE = [0, 0, 1, 1]            # ganzer Bildschirm
AREAS = "bag", "bench"          # Bereiche für Rezepte: im Inventar, an der Werkbank
MAX_MARKS = 500                 # je Spiel


def made(name):
    """Zeit eines Bildes aus seinem Namen in Millisekunden (für die gemeinsame Liste mit den Notizen)."""
    try:
        return int(time.mktime(time.strptime(name[:15], "%Y%m%d-%H%M%S"))) * 1000 + int(Path(name).stem[16:19] or 0)
    except (ValueError, OverflowError):
        return 0


def stamp(text):
    return zlib.crc32(text.encode("utf-8", "replace"))


def save_draft(store, ref, text):
    """Text einer Notiz sichern, wenn die Liste nicht geschrieben werden kann (auch aus bridge/snip.py)."""
    p = Path(store) / f"entwurf-{time.time_ns()}.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"ref": ref, "text": text}, ensure_ascii=False), encoding="utf-8")


class Keep:
    def __init__(self, bridge, store=STORE):
        self.bridge, self.store = bridge, Path(store)
        self.subs = set()
        self.layouts = Layouts(self.store)       # Felder der Übersicht je Spiel und Gerät
        self.views = {}          # Gerät -> dort von Hand gewähltes Spiel (bridge/choice.py), gilt bis zum nächsten Spielstart
        self.proc = self.listener = None
        self.lock = asyncio.Lock()
        self.timer = None        # (Ende monotonic, Task)
        self.boxes = {}          # ws der Seite -> Gerät, solange dort die Karte im Panel liegt
        self.maps_at = {}        # Gerät -> letzte Meldung dazu, für einen später verbundenen Launcher
        self.unread = {}         # (Spiel, Bild) -> Fehlversuche, nach dreien ist bis zum Neustart Schluss
        self.unnamed = set()     # Spiele, deren Bilder noch einen Titel brauchen
        self.naming = None       # laufende Texterkennung (Task)
        self.read = ocr.read     # None = auf diesem PC nicht verfügbar
        self.read_best = lambda path: ocr.read_text([path])[0]
        # Quests: genauer und langsamer, beim Einlesen wartet niemand darauf
        self.read_first, self.read_all = lambda path: reader.read_text([path])[0], reader.read_text
        self.read_fast = lambda path: ocr.read([path])[0]
        self.ask = ai_hints.ask
        self.ask_where, self.ask_names = ai_hints.where, ai_hints.english
        self.trip = None         # jüngstes Einlesen von Quests: weitere Bilder beim Scrollen {"files", "over", "wake", ...}
        self.quest_reads = {}   # Spiel -> letztes Einlesen von Quests (Task)
        self.scans = {}          # laufendes oder letztes Einlesen je Art: "quests", "recipe" (Task)
        self.reads = set()                       # alle Lese-Tasks, auch überholte, die noch alte Bilder lesen
        self.asking = {}         # (Spiel, Quest oder Material) -> laufende Frage an die KI (Task)
        self.finding = {}        # Gerät -> (Spiel, Material), dessen Fundorte die Karte gerade allein zeigt
        self.finds = {}          # Gerät -> letzte Nachricht dazu, für einen später verbundenen Launcher
        self.cats = {}           # Spiel -> Kategorien seiner Karte (vom Tablet gemeldet)
        self.saving = None       # laufende Sicherung eines Spielstands (Task)
        self.chests = Storage(self)      # Inhalt der Kisten, vom Hub selbst mitgelesen
        self.steam = SteamKinds(bridge, self.store / "spielarten.json")      # Art der Spiele laut Steam
        for f in self.store.glob("*/lesen-*.png"):      # beim Einlesen beendet
            f.unlink(missing_ok=True)

    def played(self, gid):
        """Spiel gestartet: Es gilt an allen Tablets, und ohne laufendes Spiel zeigt das Panel später dessen Gemerktes."""
        self.views.clear()
        try:
            self.store.mkdir(parents=True, exist_ok=True)
            (self.store / "zuletzt.txt").write_text(gid, encoding="utf-8")
        except OSError as e:
            log.warning("Zuletzt gespieltes Spiel nicht gespeichert: %s", e)

    def last(self):
        """Zuletzt gelaufenes Spiel, das es noch gibt, oder None."""
        try:
            gid = (self.store / "zuletzt.txt").read_text(encoding="utf-8").strip()
        except (OSError, ValueError):
            return None
        return gid if re.fullmatch(r"[a-z0-9-]{1,80}", gid) and self.bridge.profiles.game(gid) else None

    def gid(self, dev=False):
        """Spiel, das dieses Gerät zeigt: das dort gewählte, sonst das laufende, sonst das zuletzt gespielte. Ohne dev zählt keine Wahl."""
        view = self.views.get(dev)
        return view if view and self.bridge.profiles.known(view) else self.bridge.game or self.last() or FREE

    def looking(self, dev):
        """Gewähltes Spiel, wenn gerade ein anderes läuft: nur ansehen, nichts einlesen, keine Tasten. Sonst None."""
        gid = self.gid(dev)
        return gid if self.bridge.game and gid != self.bridge.game else None

    # -------- Ablage
    def load(self, gid):
        p, d = self.store / gid / "liste.json", {}
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            for i in d.get("items", []):
                i["id"], [FILE.fullmatch(f) for f in i["files"]]
            for n in d.get("notes", []):
                n["id"], n["text"] + "", n["ts"] + 0
            for m in d.get("marks", []):
                m["id"], m["label"] + "", m["at"]["url"] + "", m["at"]["lng"] + 0, m["at"]["lat"] + 0
            [h + "" for h in d.get("hide", [])]
            for q in d.get("quests", []):
                q["id"] + 0, [q[k] + "" for k in ("title", "by", "group", "text")]
            for r in d.get("recipes", []):
                r["id"] + r["ts"], r["title"] + "", [(p["name"] + p["from"], p["need"] + 0) for p in r["parts"]]
            for s in d.get("stock", []):
                s["name"] + "", s["n"] + s["ts"]
            for w in d.get("where", {}).values():
                w["text"] + "", [x + "" for x in w["cats"] + w["src"]]
            [(a + "", b + "") for a, b in d.get("english", {}).values()]
        except FileNotFoundError:
            pass
        except (ValueError, TypeError, KeyError, AttributeError) as e:    # nie überschreiben: Notizen lassen sich so noch retten
            bad = p.with_name(time.strftime("liste-kaputt-%Y%m%d-%H%M%S.json"))
            os.replace(p, bad)
            log.error("Gemerktes von %s nicht lesbar (%s), beiseitegelegt: %s", gid, e, bad.name)
            d = {}
        have = {f.name for f in (self.store / gid).glob("*.jpg") if FILE.fullmatch(f.name)}
        items = [dict(i, files=[f for f in i["files"] if f in have]) for i in d.get("items", [])]
        items = [i for i in items if i["files"]]
        known = {f for i in items for f in i["files"]}
        items += [{"id": f[:-4], "files": [f], "done": False} for f in sorted(have - known)]    # Bild ohne Eintrag
        d = {"share": d.get("share"), "items": items, "notes": list(d.get("notes", [])),
             "marks": list(d.get("marks", [])), "hide": list(d.get("hide", [])),
             "qshare": d.get("qshare"), "qlow": d.get("qlow") or 0, "quests": list(d.get("quests", [])),
             "rshares": {k: s for k, s in (d.get("rshares") or {"bag": d.get("rshare")}).items() if k in AREAS and s}, "rsure": d.get("rsure") is True, "recipes": list(d.get("recipes", [])), "stock": list(d.get("stock", [])), "where": dict(d.get("where", {})),
             "english": dict(d.get("english", {})), "kind": d.get("kind") if d.get("kind") in ("rpg", "survival") else None}
        for q in d["quests"]:                    # vor dem 29.12.2026 gelesen: Kästchen stehen als „Ü“ im Text
            q["text"] = quests.states(quests.unmark(q["text"]))
        self.number(d)
        self.paint(d)
        return d

    def save(self, gid, data):
        p = self.store / gid / "liste.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=1))
            f.flush()
            os.fsync(f.fileno())                 # nach einem Stromausfall gilt die alte oder die neue Liste, nie eine leere
        os.replace(tmp, p)
        if self.chests.share:
            self.chests.share.edited(gid, {(kind[0], x["id"]): self.shareable(kind, x) for kind in ("marks", "notes") for x in data[kind] if not x.get("done")})

    @staticmethod
    def shareable(kind, x):
        """Was Mitspieler von einer Marke oder Notiz bekommen -> {"label", "text", "map", "lng", "lat"}, None ohne Ort oder Text"""
        def clean(s):                           # nur Druckbares nimmt der Server an: Tab und geschütztes Leerzeichen werden Leerzeichen
            return "".join(c if c.isprintable() or c == "\n" else " " if c.isspace() else "" for c in s)
        k = parse_url(x["at"]["url"]) if x.get("at") else None
        label, words = clean(x["label"]).strip() if kind == "marks" else "", clean(x["text"])[:MAX_SHARED] if kind == "notes" else ""
        return {"label": label, "text": words, "map": f"/{k[0]}/maps/{k[1]}", "lng": x["at"]["lng"], "lat": x["at"]["lat"]} if k and (label or words.strip()) else None

    def friends(self, gid):
        """Geteilte Stellen, die nicht in der eigenen Liste stehen, soweit es ihre Karte hier gibt -> mit "at\""""
        d = self.load(gid)
        here = {f"{kind[0]}{x['id']}" for kind in ("marks", "notes") for x in d[kind] if not x.get("done")}
        maps = {f"/{k[0]}/maps/{k[1]}": url for k, url in self.maps(gid).items()}
        return [{**p, "at": {"url": maps[p["map"]], "lng": p["lng"], "lat": p["lat"]}} for p in (self.chests.share.places(gid) if self.chests.share else []) if p["map"] in maps and p["own"] not in here]

    def image(self, path):
        """HTTP-Pfad /gemerkt/<spiel>/<datei> -> Bilddaten oder None."""
        if m := re.fullmatch(r"/gemerkt/([a-z0-9-]+)/(map|bag)-(\d{1,15})\.jpg", path):     # Standbild zum Anlernen, nur im Speicher
            return (self.bridge.mapfollow if m.group(2) == "map" else self.chests).lessons.still(m.group(1), int(m.group(3)))
        if self.chests.share and (m := re.fullmatch(r"/gemerkt/([a-z0-9-]+)/(runde-[0-9a-f]{16}\.jpg)", path)):
            return self.chests.share.image(m.group(1), m.group(2))
        m = re.fullmatch(r"/gemerkt/([a-z0-9-]+)/((?:kiste-)?[0-9-]+\.jpg)", path)
        f = self.store / m.group(1) / m.group(2) if m and (FILE.fullmatch(m.group(2)) or ICON.fullmatch(m.group(2))) else None
        return f.read_bytes() if f and f.is_file() else None

    def kind(self, gid, d=None):
        """Art des Spiels: vom Nutzer gewählt, sonst laut Steam (steamkind.py), sonst am Namen erkannt. Aufbau/Strategie steht nur in
        spielarten.json, das Panel sieht dort aus wie beim Rollenspiel."""
        if chosen := (d or self.load(gid))["kind"]:
            return chosen
        if gid == FREE:
            return "rpg"
        if steam := self.steam.of(gid):
            return "survival" if steam == "survival" else "rpg"
        return "survival" if SURVIVAL.search(self.bridge.profiles.summary(gid)["name"]) else "rpg"

    def msg(self, dev=False):
        """Stand für ein Gerät: sein Spiel, sein Layout."""
        gid = self.gid(dev)
        return {**self.stand(gid), **self.fit(gid, dev)}

    def stand(self, gid):
        d = self.load(gid)
        s = self.bridge.profiles.summary(gid) if gid != FREE else {"name": "", "panels": []}
        left = max(0, round(self.timer[0] - time.monotonic())) if self.timer else None
        here = self.bridge.mapfollow.here(gid)

        def shared(kind, x):
            return {"shared": True} if self.chests.share and self.chests.share.pinned(gid, kind, x["id"]) else {}

        def more(x):
            if x.get("done"):
                return {k: v for k, v in x.items() if k != "n"}
            if x.get("at"):
                x = dict(x, near=self.bridge.mapfollow.near(x["at"]) if here else None)
            return x
        return {"t": "keep", "game": gid, "name": s["name"], "keys": bool(s["panels"]), "left": left,
                "map": bool(self.maps(gid)), "here": here, "kind": self.kind(gid, d), "learn": self.bridge.mapfollow.teachable(gid), "relearn": self.bridge.mapfollow.again(gid),
                "learnbag": self.chests.teachable(gid),
                "items": [more(dict(i, ms=made(i["files"][0]))) for i in sorted(d["items"], key=lambda i: i["id"], reverse=True)],
                "notes": [{**more(n), **shared("n", n)} for n in sorted(d["notes"], key=lambda n: -n["ts"])],
                "marks": [{**{k: m[k] for k in ("id", "label", "color")}, **shared("m", m)} for m in d["marks"]],
                "friends": [{**{k: p[k] for k in ("id", "who", "mine", "label", "text", "ts")}, "near": self.bridge.mapfollow.near(p["at"]) if here else None} for p in self.friends(gid)], "hide": d["hide"],
                "quests": [self.shown(gid, more(q)) for q in d["quests"]], "framed": bool(d["qshare"]),
                "recipes": self.shown_recipes(gid, d), "stock": sorted(d["stock"], key=lambda s: s["name"].casefold()), "rframed": bool(d["rshares"]), "rareas": sorted(d["rshares"]),
                "chests": self.chests.view(gid) if self.bridge.mapfollow.installed() else None,
                "koop": self.chests.share.info(gid) if self.chests.share else None,
                "macros": self.bridge.macro_store.buttons(gid),
                "save": {"last": self.bridge.saves.last(gid)} if self.bridge.saves.source(gid) else None}

    def fit(self, gid, dev):
        """Was je Gerät anders ist: das Layout, und am Fenster am PC (pcview.py) weder Karte noch Tasten und Makros. Die Karte legt am Tablet
        die App über die Seite, der Browser kann das nicht; dort öffnet ein Knopf sie in einem eigenen Tab."""
        out = self.layouts.of(gid, dev)
        if dev == pcview.DEV:
            out.update(pc=True, map=False, maplink=next(iter(self.maps(gid).values()), None), keys=False, macros={"game": [], "all": []})
        return out

    def facts(self, gid):
        """Für den Editor: Welche Bausteine gibt es bei diesem Spiel? Gleiche Regeln wie facts() in web/merken/merken.js."""
        d = self.load(gid)
        kind, view = self.kind(gid, d), self.chests.view(gid) if self.bridge.mapfollow.installed() else None
        boxes = view["boxes"] if view else []
        koop = self.chests.share.info(gid) if self.chests.share else None
        return {"kind": kind, "map": bool(self.maps(gid)), "chests": view is not None and (kind == "survival" or bool(boxes) or bool(koop)),
                "bags": bool(koop and koop["active"] and ("bags" in koop["can"] or koop["bags"])),
                "crafts": kind == "survival" or any(not r.get("done") for r in d["recipes"]),
                "boxes": [{"id": b["id"], "title": b["title"]} for b in boxes if not b["own"] and b["id"] > 0]}        # nur in der Runde: nicht fürs Layout

    def sized(self, dev, size):
        """Die Seite meldet ihre Fläche: Danach richten sich Vorschau und erlaubte Größen im Editor."""
        if dev and isinstance(size, list) and len(size) == 2 and all(type(v) is int and 200 <= v <= 10000 for v in size):
            self.bridge.devices.set_size(dev, size)

    def shown(self, gid, q):
        """Quest fürs Tablet: Noch nicht freigegebene Hinweise bleiben am PC."""
        n = q["shown"] if isinstance(q.get("shown"), int) else 0
        return {**{k: v for k, v in q.items() if k not in ("hints", "src", "shown", "asked", "none", "named")}, "hints": q.get("hints", [])[:n],
                "src": sorted({ai_hints.host(u) for u in q.get("src", [])}) if n else [], "asking": (gid, q["id"]) in self.asking,
                "stale": bool(n) and self.news(q, "asked")}

    def shown_recipes(self, gid, d):
        stored, mine = self.chests.stored(gid), self.chests.mine(gid)
        out = recipes.view(d, {k: n for k, (n, *_) in mine.items()})
        for p, own in ((p, r.get("own")) for r in out for p in r["parts"]):
            w = d["where"].get(p["name"])
            p["where"] = {"text": w["text"], "src": sorted({ai_hints.host(u) for u in w["src"]})} if w else None
            en = d["english"].get(p["name"])
            p["english"] = en[0] if en else None
            p["asking"] = (gid, p["name"]) in self.asking
            p["chest"] = stored.get(quests.key(p["name"]), "")
            if own and mine.get(quests.key(p["name"]), (0, [], False))[2]:
                p["more"] = True                 # eine Menge war nicht zu lesen: mindestens so viele
            if own and p["chest"]:               # hier zählt der Hub selbst: dann auch sagen, wo es liegt
                at = mine[quests.key(p["name"])][1]
                p["chest"] += f" ({', '.join(at[:2])}{' …' if len(at) > 2 else ''})"
        return out

    @staticmethod
    def news(q, was):
        """Steht im Tagebuch mehr als bei der letzten Frage an die KI?"""
        return quests.news(q[was] if isinstance(q.get(was), str) else "", q["text"])

    # -------- Orte: Nummern und Marken auf der Karte
    def maps(self, gid):
        """{(spiel, karte): url} der Map-Genie-Karten eines Spiels."""
        g = self.bridge.profiles.game(gid) if gid != FREE else None
        return {k: m["url"] for m in (g or {}).get("maps", []) if (k := parse_url(m["url"]))}

    @staticmethod
    def number(d):
        """Offene Einträge mit Ort bekommen eine Nummer und behalten sie, auch wenn andere erledigt sind. Erledigte merken sich
        ihre: Zurückgeholt bekommen sie sie wieder, falls sie noch frei ist."""
        used, new = set(), []
        for ms, x in sorted([(made(i["files"][0]), i) for i in d["items"]] + [(n["id"], n) for n in d["notes"] + d["quests"]], key=lambda e: e[0]):
            if x.get("at") and x.get("done"):
                continue
            n = x.pop("n", None)
            if not x.get("at"):
                continue
            if isinstance(n, int) and n > 0 and n not in used:
                x["n"] = n
                used.add(n)
            else:
                new.append(x)
        for x in new:
            x["n"] = max(used, default=0) + 1
            used.add(x["n"])

    @staticmethod
    def paint(d):
        """Jeder Markenname hat eine feste Farbe, solange es Marken mit ihm gibt."""
        by = {}
        for m in d["marks"]:
            if m.get("color") in themes.MARKS:
                by.setdefault(m["label"], m["color"])
        for m in d["marks"]:
            if m["label"] not in by:
                used = list(by.values())
                by[m["label"]] = min(themes.MARKS, key=used.count)       # die erste freie, sonst die seltenste
            m["color"] = by[m["label"]]

    def pins(self, dev=False, gid=None):
        """Nummern und Marken für die Karte im Launcher. Der Text der Notizen geht nicht mit: Die Kartenseite ist fremd."""
        gid, out = gid or self.gid(dev), []
        d = self.load(gid)

        def add(key, at, **more):
            k = parse_url(at["url"])
            if k:
                out.append({"id": key, "path": f"/{k[0]}/maps/{k[1]}", "lng": at["lng"], "lat": at["lat"], **more})
        for m in d["marks"]:
            if m["label"] not in d["hide"]:
                add("m%s" % m["id"], m["at"], label=m["label"], color=m["color"])
        for kind, key in (("items", "p%s"), ("notes", "n%s"), ("quests", "q%s")):
            for x in d[kind]:
                if x.get("n") and not x.get("done"):
                    add(key % x["id"], x["at"], n=x["n"])
        for p in self.friends(gid):              # Name des Mitspielers und Text bleiben hier
            add("f" + p["id"], p["at"], label=p["label"] or i18n.tr("Notiz"), color=next((m["color"] for m in d["marks"] if m["label"] == p["label"]), themes.MARKS[zlib.crc32(p["label"].encode()) % len(themes.MARKS)]))
        return {"t": "map_pins", "game": gid, "pins": out}

    def spot(self, gid, at):
        """Angetippte Stelle prüfen -> {url, lng, lat} oder None. Die Zahlen kommen von der fremden Kartenseite."""
        if not isinstance(at, dict):
            return None
        url, v = self.maps(gid).get(parse_url(at.get("url"))), [at.get("lng"), at.get("lat")]
        if not url or not all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in v):
            return None
        return {"url": url, "lng": round(v[0], 7), "lat": round(v[1], 7)} if abs(v[0]) <= 360 and abs(v[1]) < 90 else None

    async def picked(self, dev, msg):
        """Launcher: Auf der Karte im Panel wurde eine Marke oder eine Stelle angetippt."""
        gid, key = self.gid(dev), msg.get("id")
        if isinstance(key, str) and key in {p["id"] for p in self.pins(dev)["pins"]}:
            out = {"t": "keep_pick", "key": key}
        elif at := self.spot(gid, msg):
            out = {"t": "keep_spot", "game": gid, "at": at}
        else:
            return
        for ws in [w for w, d in self.boxes.items() if d == dev]:
            try:
                await ws.send(json.dumps(out))
            except Exception:  # noqa: BLE001 - Seite gerade getrennt: gone() räumt auf, der Launcher bleibt verbunden
                pass

    async def moved(self):
        """Neue eigene Position: „In der Nähe“ stimmt nicht mehr."""
        if self.subs:
            await self.refresh()

    async def box(self, ws, msg):
        """Platz für die Karte auf der Seite (Anteile der Seite) oder keiner. pop: Popup der Seite, dort spart der Launcher die Karte aus.
        mark: Der Launcher zeigt auf der Karte den Knopf, mit dem man sein Zeichen neu zeigt."""
        b, pop = (v if isinstance(v, list) and len(v) == 4 and all(
            isinstance(n, (int, float)) and not isinstance(n, bool) and 0 <= n <= 1 for n in v) else None
            for v in (msg.get("box"), msg.get("pop")))
        dev = self.bridge.device_of(ws)
        if b:
            self.boxes[ws] = dev
        else:
            self.boxes.pop(ws, None)
        self.maps_at[dev] = {"t": "panel_map", "game": self.gid(dev), "box": b, "pop": pop, "set": msg.get("set") is True, "mark": msg.get("mark") is True}
        await self.bridge.ctl_keep(self.maps_at[dev], dev)

    async def store_changed(self):
        await self.refresh()
        await self.send_pins()

    async def send_pins(self):
        """Nummern und Marken an die Launcher, jedem die des Spiels, dessen Karte er zeigt."""
        if not self.views:
            return await self.bridge.ctl_keep(self.pins())
        for dev in set(self.bridge.ctl_device.values()):
            await self.bridge.ctl_keep(self.pins(gid=self.bridge.map_game(dev)), dev)

    # -------- Nachrichten der Tablet-Seite
    async def on_message(self, ws, msg):
        dev = self.bridge.device_of(ws)
        t, gid, nid = msg["t"], self.gid(dev), msg.get("id")
        only = {"only": True} if dev == pcview.DEV else {}       # nie das vordere Fenster, das wäre die Übersicht selbst
        if t in SCREEN and msg.get("stop") is not True and self.looking(dev):      # vorn ist ein anderes Spiel
            await ws.send(json.dumps({"t": "keep_info", "why": "look"}))
        elif t in SCREEN and msg.get("stop") is not True and dev == pcview.DEV and not (self.bridge.game and self.bridge.stats.target):
            await ws.send(json.dumps({"t": "keep_info", "why": "nogame"}))       # vorn ist nach dem Klick dieses Fenster selbst
        elif t == "keep_sub":
            self.subs.add(ws)
            self.sized(dev, msg.get("size"))
            self.drafts()
            await ws.send(json.dumps(self.msg(dev)))
            await self.send_pins()
            await self.find(dev, gid, None)      # neue Seite oder anderes Spiel: nichts ist angetippt
            self.name_later(gid)                 # Bilder von früher
            async with self.lock:                # Fenster schon bereit, bevor der erste Tipp kommt
                await self.start()
        elif t in ("keep_shot", "keep_frame", "keep_note"):
            if t == "keep_note":
                self.drafts()                    # sonst schreibt man auf einem veralteten Stand weiter
            d = self.load(gid)
            job = {"cmd": t[5:], "share": d["share"], "ref": {"gid": gid}, "store": str(self.store)}
            if t == "keep_note":
                note = next((n for n in d["notes"] if n["id"] == nid), None)
                if note:
                    job["text"], job["ref"]["id"], job["ref"]["was"] = note["text"], nid, stamp(note["text"])
                elif "mark" in msg:              # eigener Name für eine Marke
                    at = self.spot(gid, msg["mark"])
                    if not at:
                        return
                    job["ref"]["mark"], job["title"], job["max"] = at, "Name der Markierung", MAX_LABEL
                else:
                    job["ref"]["at"] = self.place(gid)
            else:
                now = time.time()
                job["out"] = str(self.store / gid / (time.strftime("%Y%m%d-%H%M%S", time.localtime(now))
                                                     + f"-{int(now * 1000) % 1000:03d}.jpg"))
                item = next((i for i in d["items"] if i["id"] == nid), None)
                if item and len(item["files"]) < MAX_PAGES:
                    job["ref"]["id"] = nid       # weitere Seite
                else:
                    job["ref"]["at"] = self.place(gid)
            await self.order({**job, **only})
        elif t == "keep_quests":                 # Tagebuch einlesen; das Bild ist nur Mittel zum Zweck
            if msg.get("stop") is True:
                await self.order({"cmd": "stop"})
                if not self.trip or self.trip["over"]:       # längst fertig, die Seite hat es nicht mitbekommen
                    busy = self.scans.get("quests")
                    await self.tell({"t": "keep_info", "why": "quests_rest" if busy and not busy.done() else "quests"}, gid)
                return
            d = self.load(gid)
            await self.order({"cmd": "frame" if msg.get("frame") is True else "shot", "share": d["qshare"], "store": str(self.store), "watch": True,
                              "ref": {"gid": gid, "read": "quests", "id": nid}, "out": str(self.store / gid / f"lesen-{time.time_ns()}.png"),
                              "done": "Liest die Quests …", **only})
        elif t == "keep_recipe":                 # immer der ganze Bildschirm, die Bereiche schneidet see_recipe() heraus. Das Bild wird gelöscht
            frame, area = msg.get("frame") is True, msg.get("area") if msg.get("area") in AREAS else AREAS[0]
            await self.order({"cmd": "frame" if frame else "shot", "share": self.load(gid)["rshares"].get(area) if frame else WHOLE,
                              "store": str(self.store), "ref": {"gid": gid, "read": "recipe", **({"area": area} if frame else {})},
                              "out": str(self.store / gid / f"lesen-{time.time_ns()}.png"), "done": None, **only})      # ohne Einblendung, das steht schon am Gerät
        elif t == "keep_chest" and isinstance(nid, int):       # Kiste gibt es im Spiel nicht mehr
            if self.chests.drop(gid, nid):
                await self.store_changed()
        elif t == "keep_chest_clear":            # andere Figur im selben Spiel
            self.chests.clear(gid)
            d = self.load(gid)
            if d["stock"]:                       # der Bestand aus den Rezepten war ihrer
                d["stock"] = []
                self.save(gid, d)
            await self.store_changed()
        elif t == "keep_chest_own" and isinstance(nid, int):   # nur geöffnete Kiste behalten, eigener Typ: Ein älterer Hub würde sie sonst löschen
            self.chests.adopt(gid, nid, msg.get("same"))
            await self.store_changed()           # auch wenn es sie nicht mehr gibt: Dann verschwindet sie am Tablet
        elif t == "keep_share" and msg.get("kind") in ("mark", "note") and self.chests.share:       # mit der Runde teilen oder nicht mehr
            kind = KINDS[msg["kind"]]
            x = next((x for x in self.load(gid)[kind] if x["id"] == nid and not x.get("done")), None)
            if x and (at := self.shareable(kind, x)):
                self.chests.share.pin(gid, kind[0], nid, at if msg.get("on") is True else None)
            await self.store_changed()
        elif t == "keep_thing" and isinstance(nid, int) and isinstance(msg.get("name"), str) and (name := " ".join(msg["name"].split())[:80]):      # Name berichtigt
            if not (self.chests.rename(gid, nid, name) if nid > 0 else self.chests.share and await self.chests.share.rename(gid, -nid, name)):
                await ws.send(json.dumps({"t": "keep_info", "why": "round" if nid < 0 else "gone"}))
            await self.store_changed()
        elif t.startswith("keep_round") and self.chests.share:   # gemeinsame Kisten (share.py)
            out = await self.chests.share.command(gid, t, msg)
            if isinstance(out, dict):
                return await ws.send(json.dumps(out))
            if not out:
                await ws.send(json.dumps({"t": "keep_info", "why": "round"}))
            await self.store_changed()
        elif t == "keep_quests_clear":           # andere Figur im selben Spiel
            busy = self.quest_reads.get(gid)
            if busy and not busy.done():         # das eben Gelesene käme gleich wieder
                return await ws.send(json.dumps({"t": "keep_info", "why": "read_busy"}))
            d = self.load(gid)
            if d["quests"]:
                d["quests"] = []
                self.save(gid, d)
            await self.store_changed()
        elif t == "keep_learn":                  # auf einem Standbild zeigen: eigenes Zeichen auf der Karte ("map") oder Überschrift des Rucksacks ("bag")
            learn = self.chests.teach if msg.get("what") == "bag" else self.bridge.mapfollow.learn
            await ws.send(json.dumps(await learn(gid, msg)))
        elif t == "keep_find":
            await self.find(dev, gid, msg.get("name"))
        elif t == "keep_where":
            await self.where(gid, msg.get("name"))
        elif t == "keep_hint":
            await self.hint(gid, nid, msg.get("again") is True)
        elif t in ("keep_done", "keep_del") and msg.get("kind") in list(KINDS):
            self.change(gid, KINDS[msg["kind"]], nid, t == "keep_del", msg.get("on") is True)
            await self.store_changed()
        elif t == "keep_map_box":
            await self.box(ws, msg)
        elif t == "keep_map":
            await self.show(ws, gid, nid)
        elif t == "keep_mark" and (at := self.spot(gid, msg.get("at"))) and isinstance(msg.get("label"), str):
            if self.add_mark(gid, at, msg["label"]):
                await self.store_changed()
            else:
                await ws.send(json.dumps({"t": "keep_info", "why": "marks_full"}))
        elif t == "keep_place" and msg.get("kind") in ("item", "note", "quest") and (at := self.spot(gid, msg.get("at"))):
            d = self.load(gid)
            x = next((x for x in d[KINDS[msg["kind"]]] if x["id"] == nid), None)
            if x:
                x["at"] = at
                self.save(gid, d)
                await self.store_changed()
        elif t == "keep_hide" and isinstance(msg.get("label"), str):
            d = self.load(gid)
            d["hide"] = [h for h in d["hide"] if h != msg["label"]]
            if msg.get("on") is True and any(m["label"] == msg["label"] for m in d["marks"]):
                d["hide"].append(msg["label"])
            self.save(gid, d)
            await self.store_changed()
        elif t == "keep_kind" and msg.get("kind") in ("rpg", "survival"):      # Art des Spiels: was das Panel zeigt
            d = self.load(gid)
            d["kind"] = msg["kind"]
            self.save(gid, d)
            await self.store_changed()
        elif t == "keep_size":
            self.sized(dev, msg.get("size"))
        elif t == "keep_layout":                 # einen Reiter am Tablet umgestellt, gilt nur dort. Ohne Layout und Größe = wieder wie am PC
            try:
                self.layouts.swap(gid, dev, msg.get("tab"), {k: msg[k] for k in ("layout", "zoom") if msg.get(k) is not None} or None)
            except (ValueError, OSError) as e:
                log.warning("Layout vom Tablet verworfen: %s", e.__class__.__name__ if isinstance(e, OSError) else e)
                await ws.send(json.dumps({"t": "keep_info", "why": "error"}))
                return
            await self.refresh()
            await self.bridge.fields_changed(gid)
        elif t == "keep_layout_edit":
            opened = self.bridge.open_editor("layout", "" if gid == FREE else gid)
            await ws.send(json.dumps({"t": "keep_info", "why": "layout" if opened else "layout_hint"}))
        elif t == "keep_timer":
            self.set_timer(msg.get("min"))
            await self.refresh()
        elif t == "keep_macro" and isinstance(nid, str):      # vom Tablet kommt nur die Kennung, nie Schritte
            m = self.bridge.macro_store.find(nid, gid)
            if m:
                self.bridge.start_macro("makro/" + m["id"], m["macro"], ws, m["id"])
        elif t == "keep_macro_stop":
            self.bridge.cancel_macros(owner=ws)
        elif t == "keep_macro_edit":
            opened = self.bridge.open_editor("macros", "" if gid == FREE else gid)
            await ws.send(json.dumps({"t": "keep_info", "why": "edit" if opened else "edit_hint"}))
        elif t == "keep_backup" and self.bridge.saves.source(gid) and not (self.saving and not self.saving.done()):
            self.saving = asyncio.ensure_future(self.backup(gid))    # nicht warten: die Seite schickt weiter Pings

    async def backup(self, gid):
        await self.tell({"t": "keep_info", "why": "save_run"}, gid)
        try:
            await asyncio.get_running_loop().run_in_executor(None, self.bridge.saves.backup, gid)
            why = "saved"
        except saves.Failed as e:
            why = "save_" + e.args[0]
        except Exception as e:  # noqa: BLE001
            log.error("Sichern %s: %s", gid, e.__class__.__name__)
            why = "save_error"
        await self.refresh()
        await self.tell({"t": "keep_info", "why": why}, gid)

    def change(self, gid, kind, nid, delete, on):
        """Eintrag abhaken/zurückholen oder löschen. Gelöscht wird nur Erledigtes; Marken lassen sich nur löschen."""
        d = self.load(gid)
        x = next((x for x in d[kind] if x["id"] == nid), None)
        if not x or (not delete if kind == "marks" else delete and not x.get("done")):
            return
        share = self.chests.share if kind in ("marks", "notes") else None
        if delete:
            d[kind].remove(x)
        else:
            x["done"] = on
        if share and (delete or on):             # für die anderen verschwindet es auch
            if (rid := share.unpin(gid, kind[0], nid)) and not delete:
                x["shared"] = rid
        elif share and (rid := x.pop("shared", None)) and (r := share.active(gid)) and r.dir.name == rid and (at := self.shareable(kind, x)):       # „Erledigt“ zurückgenommen, und es ist noch dieselbe Runde
            share.pin(gid, kind[0], nid, at)
        if not delete:
            x.pop("gone", None)                  # von Hand entschieden, das nächste Einlesen ändert daran nichts
            if not on and any(o is not x and not o.get("done") and o.get("n") == x.get("n") for o in d["items"] + d["notes"] + d["quests"]):
                x.pop("n", None)                 # inzwischen neu vergeben
        self.save(gid, d)
        if delete:
            for f in x.get("files", []):
                (self.store / gid / f).unlink(missing_ok=True)

    async def gone(self, ws):
        """Seite weg: Die Karte darf nicht über einer anderen Seite liegen bleiben."""
        self.subs.discard(ws)
        dev = self.boxes.pop(ws, False)
        if dev is not False and dev not in self.boxes.values():     # neu geladen: die neue Seite war schneller
            self.maps_at.pop(dev, None)
            if dev in self.finding:
                await self.find(dev, self.gid(dev), None)
            await self.bridge.ctl_keep({"t": "panel_map", "game": self.gid(dev), "box": None}, dev)

    async def tell(self, msg, gid=None):
        """Nachricht an die Seiten, gid: nur an die, die dieses Spiel zeigen."""
        for ws in list(self.subs):
            if gid is None or self.gid(self.bridge.device_of(ws)) == gid:
                await self.say(ws, json.dumps(msg))

    async def refresh(self):
        """Neuer Stand für alle Seiten, jede bekommt ihr Spiel."""
        out = {}
        for ws in list(self.subs):
            dev = self.bridge.device_of(ws)
            if (gid := self.gid(dev)) not in out:
                out[gid] = self.stand(gid)
            await self.say(ws, json.dumps({**out[gid], **self.fit(gid, dev)}))

    async def say(self, ws, data):
        try:
            await ws.send(data)
        except Exception:  # noqa: BLE001 - gerade getrennt
            self.subs.discard(ws)

    # -------- Karte
    def place(self, gid):
        """Stelle der Figur, wenn die Karte im Spiel kurz vorher offen war, sonst None."""
        last = self.bridge.mapfollow.last
        if not last or last[1]["game"] != gid or time.monotonic() - last[0] > PLACE_S:
            return None
        return {k: last[1][k] for k in ("url", "lng", "lat", "view") if k in last[1]}     # view: nur der Ausschnitt ist bekannt

    async def show(self, ws, gid, nid):
        """Karte im Panel desselben Geräts an die Stelle eines Eintrags setzen."""
        d = self.load(gid)
        at = next((x.get("at") for kind in KINDS.values() for x in d[kind] if x["id"] == nid), None) or next(
            (p["at"] for p in self.friends(gid) if p["id"] == nid), None)
        if at:
            await self.bridge.ctl_keep({"t": "map_go", "game": gid, **{k: at[k] for k in ("url", "lng", "lat")}},
                                      self.bridge.device_of(ws))

    # -------- Timer: läuft im Hub weiter, wenn das Tablet etwas anderes zeigt
    def set_timer(self, minutes):
        if self.timer:
            self.timer[1].cancel()
            self.timer = None
        if isinstance(minutes, int) and not isinstance(minutes, bool) and 0 < minutes <= TIMER_MAX:
            self.timer = time.monotonic() + minutes * 60, asyncio.ensure_future(self.ring(minutes * 60))

    async def ring(self, seconds):
        await asyncio.sleep(seconds)
        self.timer = None
        await self.refresh()
        await self.tell({"t": "keep_info", "why": "timer"})
        await self.order({"cmd": "timer"})

    # -------- Fenster am PC
    async def start(self):
        if not self.proc or self.proc.returncode is not None:
            self.proc = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "bridge.snip", cwd=ROOT, stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL, limit=1 << 20)
            self.listener = asyncio.ensure_future(self.listen(self.proc))

    async def close(self):
        """Hub endet: dem Fenster-Prozess Zeit geben, eine angefangene Notiz zu sichern."""
        if self.proc and self.proc.returncode is None:
            self.listener.cancel()
            self.proc.stdin.close()
            try:
                await asyncio.wait_for(self.proc.wait(), 2)
            except asyncio.TimeoutError:
                log.warning("Merken: Fenster-Prozess endet nicht")

    async def order(self, job):
        async with self.lock:
            await self.start()
            self.proc.stdin.write((json.dumps(dict(job, lang=i18n.lang(), exe=self.bridge.stats.target if self.bridge.game else None)) + "\n").encode())
            await self.proc.stdin.drain()

    async def listen(self, proc):
        try:
            while line := await proc.stdout.readline():
                try:
                    await self.event(json.loads(line))
                except Exception as e:  # noqa: BLE001 - z. B. Platte voll
                    log.error("Merken: %s: %s", e.__class__.__name__, e)
                    await self.tell({"t": "keep_info", "why": "error"})
        except ValueError as e:                  # Zeile zu lang: neu starten statt taub weiterlaufen
            log.error("Merken: %s", e)
            proc.kill()
        log.warning("Merken: Fenster-Prozess beendet (%s), startet beim nächsten Tipp neu", await proc.wait())
        await self.tell({"t": "keep_info", "why": "error"})

    async def event(self, ev):
        kind, ref = ev["ev"], ev.get("ref") or {}
        if kind == "open":
            log.info("Fenster offen: %s, Tastatur %s, %s ms", ev["what"], "ja" if ev["focus"] else "NEIN", ev["ms"])
            await self.tell({"t": "keep_info", "why": "recipe_frame" if ref.get("area") else ev["what"]}, ref.get("gid"))
        elif kind == "error":
            log.warning("Merken: %s", ev["why"])
            await self.tell({"t": "keep_info", "why": "game_back" if ev["why"] == "game_back" else "error"}, ref.get("gid"))
        elif kind == "shot" and ref.get("read"):
            runs = {k: t for k, t in self.scans.items() if not t.done()}
            if not (self.trip and not self.trip["over"] or "recipe" in runs):      # sind nur noch alte Bilder zu lesen, geht es schon weiter
                job = {"ref": ref, "files": [], "over": False, "wake": asyncio.Event()} if ref["read"] == "quests" else None
                self.trip = job or self.trip
                self.scans[ref["read"]] = run = asyncio.ensure_future(self.scan(ref, ev, job, runs.get("quests") if job else None))
                if job:
                    self.quest_reads[ref["gid"]] = run
                self.reads.add(run)
                run.add_done_callback(self.reads.discard)
            else:
                (self.store / ref["gid"] / ev["file"]).unlink(missing_ok=True)
                await self.order({"cmd": "stop"})
                await self.tell({"t": "keep_info", "why": "read_busy"}, ref["gid"])
        elif kind in ("look", "looked"):
            mine = self.trip and self.trip["ref"] == ref and not self.trip["over"]
            if mine and kind == "look":
                self.trip["n"] = self.trip.get("n", 0) + 1
                self.trip["files"].append((self.store / ref["gid"] / ev["file"], ev.get("part") == "page", time.monotonic(), self.trip["n"]))
            elif kind == "look":
                (self.store / ref["gid"] / ev["file"]).unlink(missing_ok=True)
            elif mine:
                self.trip["over"] = True
                await self.tell({"t": "keep_info", "why": "quests_rest", "n": self.trip.get("seen", 0)}, ref["gid"])
            if mine:
                self.trip["wake"].set()
        elif kind in ("shot", "note", "cancel"):
            why = ""
            if kind == "shot":
                self.add_shot(ref, ev)
            elif kind == "note":
                try:
                    why = "" if self.add_note(ref, ev["text"]) else "marks_full"
                except OSError:
                    save_draft(self.store, ref, ev["text"])
                    raise
            await self.tell({"t": "keep_info", "why": why}, ref["gid"])
            await self.store_changed()
            if kind == "shot":
                self.name_later(ref["gid"])

    def add_shot(self, ref, ev):
        gid, name = ref["gid"], ev["file"]
        d = self.load(gid)                       # das neue Bild steht hier schon als eigener Eintrag
        d["share"] = ev["share"]
        new = next(i for i in d["items"] if i["files"] == [name])
        item = next((i for i in d["items"] if i["id"] == ref.get("id")), None)
        if item:
            d["items"].remove(new)
            item["files"].append(name)
        elif ref.get("at"):
            new["at"] = ref["at"]
        self.save(gid, d)
        log.info("Bild gemerkt: %s, %dx%d", gid, *ev["size"])

    def name_later(self, gid):
        """Titel für neue Bilder lesen, ohne darauf zu warten."""
        if not self.read:
            return
        self.unnamed.add(gid)
        if not (self.naming and not self.naming.done()):
            self.naming = asyncio.ensure_future(self.name_all())

    async def name_all(self):
        try:
            while self.unnamed:
                await self.name_items(self.unnamed.pop())
        except ocr.Unavailable as e:
            log.warning("Texterkennung nicht verfügbar (%s): Bilder bleiben ohne Titel", e)
            self.read = None
        except (ocr.Failed, OSError) as e:       # beim nächsten Bild oder Öffnen der Seite noch einmal
            log.warning("Titel nicht gelesen: %s: %s", e.__class__.__name__, e)

    async def name_items(self, gid):
        failed = set()                           # nicht lesbar: ohne Titel lassen, in diesem Lauf nicht noch einmal
        while todo := {i["id"]: i["files"][0] for i in self.load(gid)["items"] if "title" not in i and i["id"] not in failed
                       and self.unread.get((gid, i["id"]), 0) < 3}:
            some = dict(list(todo.items())[:10])
            pages = await asyncio.get_running_loop().run_in_executor(
                None, self.read, [self.store / gid / f for f in some.values()])
            titles = {x: ocr.title(p) for x, p in zip(some, pages) if p is not None}
            for x in some.keys() - titles.keys():
                failed.add(x)
                self.unread[gid, x] = self.unread.get((gid, x), 0) + 1
            d = self.load(gid)
            for i in d["items"]:
                if i["id"] in titles:
                    i.setdefault("title", titles[i["id"]])
            self.save(gid, d)
            await self.refresh()

    # -------- Quests und Rezepte vom Bildschirm lesen
    async def scan(self, ref, ev, job=None, before=None):
        """Bild lesen, auswerten, löschen. job: Einlesen von Quests, before: das davor, dessen Bilder zuerst an der Reihe sind."""
        gid, path, recipe = ref["gid"], self.store / ref["gid"] / ev["file"], ref["read"] == "recipe"
        trip = quests.start()
        await self.tell({"t": "keep_info", "why": ref["read"] + "_run"}, gid)
        out = {"t": "keep_info", "why": "error"}
        try:
            if before:
                await asyncio.wait([before])
            if recipe:
                d = self.load(gid)
                see = self.see_recipe, path, bool(ref.get("area")), list(d["rshares"].values()), ev.get("mouse"), d["rsure"]
            else:
                see = self.see_quests, path
            weak = reader.weak
            found = await asyncio.get_running_loop().run_in_executor(None, *see)
            out.update(self.take_recipe(gid, found, ev["share"], ref.get("area")) if recipe else self.take_quests(gid, found, ev["share"], ref.get("id"), trip))
            if not recipe:
                if found["list"]:
                    await self.read_on(gid, trip, job)
                out.update(self.end_quests(gid, trip) if trip["pics"] else {}, lost=job.get("lost", 0), weak=reader.weak > weak)
        except ocr.Unavailable:
            out["why"] = "read_off"
        except (ocr.Failed, OSError, ValueError) as e:
            log.warning("Nicht gelesen (%s): %s: %s", ref["read"], e.__class__.__name__, e)
        finally:
            path.unlink(missing_ok=True)
            newest = recipe or self.trip is job
            if not recipe:
                await self.stop_trip(job)
        if before and not before.cancelled():
            if before.exception():
                log.error("Einlesen abgebrochen", exc_info=before.exception())
            out = self.add_up(gid, {"why": "error"} if before.exception() else before.result(), out)
        await self.store_changed()
        if newest:                                           # sonst zeigt das Tablet schon das nächste Einlesen, das meldet dieses mit
            await self.tell(out, gid)
        return out

    def add_up(self, gid, first, last):
        """Zwei Einlesen hintereinander, gemeldet wird einmal: Was beim ersten neu war, fehlte oder schiefging, darf nicht untergehen."""
        both = first, last
        bad = [o for o in both if o["why"] in ("error", "read_off")]
        if not any(o["why"] == "quests" for o in both):
            return (bad or [o for o in both if o["why"] == "quests_lost"] or [last])[-1]
        done = {q["id"] for q in self.load(gid)["quests"] if q["done"]}      # stand sie beim zweiten Mal wieder da, ist sie es nicht mehr
        return {"t": "keep_info", "why": "quests", "new": sum(o.get("new", 0) for o in both), "changed": sum(o.get("changed", 0) for o in both),
                "gone": [i for o in both for i in o.get("gone", []) if i in done], "weak": any(o.get("weak") for o in both),
                "untitled": any(o["why"] == "quests_lost" or o.get("untitled") for o in both),
                "lost": sum(o.get("lost", 0) for o in both) + len(bad)}       # nichts davon gelesen: mindestens ein Bild

    async def stop_reading(self):
        """Hub endet, solange das Tablet noch zuhört: Was gerade gelesen wird, fehlt danach."""
        runs = [t for t in self.reads if not t.done()]
        if not runs:
            return
        log.warning("Hub endet mitten im Lesen, %d Durchgänge abgebrochen", len(runs))
        if self.trip:
            self.trip["over"] = True                         # sonst startet der Fenster-Prozess noch einmal
        reader.stop()
        for t in runs:
            t.cancel()
        await asyncio.wait(runs, timeout=2)
        await self.tell({"t": "keep_info", "why": "read_stopped"})

    async def read_on(self, gid, trip, job):
        """Der Spieler scrollt durch die Liste: neue Bilder lesen, bis das Fenster am PC aufhört oder das Tagebuch zu ist."""
        strange, held = 0, []
        lists = [(-1, 0, True)]                              # (Nummer, Zeitpunkt, passt): Lesungen der Liste, das erste Bild passte
        while True:
            if strange >= 3:                                 # Tagebuch zu: nur noch die Texte, die davor aufgenommen wurden
                end = lists[-strange][0]
                for f, *_ in [x for x in job["files"] if not x[1] or x[3] > end]:
                    f.unlink(missing_ok=True)
                job["files"] = [x for x in job["files"] if x[1] and x[3] < end]
                if not job["files"]:
                    return
            await self.store_changed()
            job["seen"] = len(trip["seen"])
            if self.trip is job:
                await self.tell({"t": "keep_info", "why": "quests_rest" if job["over"] else "quests_more", "n": job["seen"]}, gid)
            while not job["files"]:
                if job["over"]:
                    return
                job["wake"].clear()
                try:
                    await asyncio.wait_for(job["wake"].wait(), READ_WAIT)
                except asyncio.TimeoutError:                 # Fenster-Prozess weg
                    return
            if trip.get("inside"):                           # der Text steht im Rahmen: Daneben ist nur das Spiel, das kostet je Bild über 1 s
                for f, *_ in [x for x in job["files"] if x[1]]:
                    f.unlink(missing_ok=True)
                job["files"] = [x for x in job["files"] if not x[1]]
                if not job["files"]:
                    continue
            # Listen zuerst: Steht der Text im Rahmen, sind die großen Bilder daneben überflüssig
            files = ([x for x in job["files"] if not x[1]] or job["files"])[:4]
            job["files"] = [x for x in job["files"] if x not in files]
            try:
                pages = await asyncio.get_running_loop().run_in_executor(None, self.read_all, [f for f, *_ in files])
            except (ocr.Failed, OSError) as e:               # das bisher Gelesene bleibt gültig
                log.warning("Beim Mitlesen übersprungen: %d Bilder (%s)", len(files), e.__class__.__name__)
                job["lost"] = job.get("lost", 0) + len(files)
                continue
            finally:
                for f, *_ in files:
                    f.unlink(missing_ok=True)
            job["lost"] = job.get("lost", 0) + pages.count(None)
            d = self.load(gid)                               # bis save() kein await: Sonst ginge verloren, was am Tablet dazwischen abgehakt wird
            texts, inside = [], False
            for lines, (_, page, at, nr) in zip(pages, files):
                if page:
                    held.append((lines or [], at, nr))
                    continue
                found = quests.parse(lines or [])
                if quests.belongs(d["quests"], found, trip):
                    known = list(d["quests"])
                    quests.merge(d["quests"], found, int(time.time() * 1000), trip=trip)
                    if found["open"] and not trip.get("texts") and not trip.get("inside") and any(
                            quests.same(q["title"], found["open"]["title"]) for q in known):       # nicht irgendein Hinweistext im Rahmen
                        trip["inside"] = inside = True
                    strange = 0
                    lists.append((nr, at, True))
                else:
                    strange += 1
                    lists.append((nr, at, False))
            waiting = []
            for lines, at, nr in held:                       # nur, solange das Tagebuch offen war, als das Bild entstand
                before, after = [x for x in lists if x[0] < nr], next((x for x in lists if x[0] > nr), None)
                if before[-1][2]:
                    texts.append(lines)
                elif before[-2][2]:                          # eine einzelne unlesbare Liste: warten, ob gleich wieder eine passt
                    if not after:
                        waiting.append((lines, at, nr))
                    elif after[2] and after[1] - at <= HOLD:
                        texts.append(lines)
            held = waiting
            for lines in texts:                              # erst nach den Listen: Daraus sind die Namen bekannt
                opened = quests.detail(lines, d["quests"])
                trip["texts"] = trip.get("texts", 0) + bool(opened)
                if opened:
                    trip["changed"] += quests.merge(d["quests"], {"list": [], "open": opened}, int(time.time() * 1000))[1]
            self.save(gid, d)
            if inside and not job["over"]:
                await self.order({"cmd": "inside", "ref": job["ref"]})

    async def stop_trip(self, job):
        if self.trip is job:
            self.trip = None
        for f, *_ in job["files"]:
            f.unlink(missing_ok=True)
        if not job["over"]:
            await self.order({"cmd": "stop"})

    def see_quests(self, path):
        return quests.parse(self.read_first(path) or [])

    def see_recipe(self, path, framed, areas=(), mouse=None, sure=False):
        """framed: Das Bild ist nur der eben gezogene Bereich. Sonst zuerst die gemerkten Bereiche, sie zog der Nutzer, weil es ohne nicht ging. Es gilt der,
        in dem mehr steht; daneben zählt dann nur noch, was sicher ein Rezept ist. Ebenso (sure) in einem Spiel mit fester Zeile über dem
        Rezept: Fehlt sie, ist keins offen, und „200/200“ ist die Gesundheit."""
        if framed or not areas:
            return self.read_recipe(path, framed, mouse, sure and not framed)    # was der Nutzer eben selbst zeigt, gilt auch ohne die Zeile
        found = []
        for i, share in enumerate(areas):
            cut = path.with_name(f"{path.stem}-{i}.png")
            try:
                with Image.open(path) as im:
                    im.crop(tuple(round(v * im.size[k % 2]) for k, v in enumerate(share))).save(cut, compress_level=1)
                found.append(self.read_recipe(cut, True))
            finally:
                cut.unlink(missing_ok=True)
        found = [f for f in found if f and (f.get("sure") or not sure)]          # im falschen Bereich stehen vielleicht nur Gesundheit und Gewicht
        return max(found, key=lambda f: (bool(f.get("sure")), len(f["parts"])), default=None) or self.read_recipe(path, False, mouse, True)

    def read_recipe(self, path, framed, mouse=None, strict=False):
        """Ein Durchgang reicht meist und ist beim ganzen Bildschirm viermal so schnell."""
        fast = self.read_fast(path) or []         # eine einzelne Zeile gilt erst, wenn auch gründliches Lesen nicht mehr findet
        found = self.needed(path, fast, mouse) or recipes.parse(fast, False, mouse, strict)
        if found:
            return found
        best = self.read_best(path) or []
        return self.needed(path, best, mouse) or recipes.parse(best, framed, mouse, strict) or (recipes.parse(fast, True, mouse) if framed else None)

    def needed(self, path, lines, mouse):
        """Rezept ohne „vorhanden/nötig“, die Mengen stehen auf den Symbolen. Ohne OpenCV bleiben sie offen."""
        z, found = recipes.required(lines, mouse)
        if found and (lib := libs()):
            cv, np = lib
            img = cv.imdecode(np.fromfile(path, np.uint8), cv.IMREAD_COLOR)
            names = craft.listed(lines)[1]
            need = dict(zip(names, craft.needs(cv, np, img, z, names, self.read, path.parent)))
            for p, n in zip(found["parts"], dict.fromkeys(names)):
                p["need"] = need[n]
        return found

    def take_quests(self, gid, found, share, picked, trip):
        d, page = self.load(gid), found["open"]
        trip["low"] = d["qlow"] if share == d["qshare"] else 0
        d["qshare"] = share
        quests.merge(d["quests"], found, int(time.time() * 1000), picked, trip)
        self.save(gid, d)
        lost = page and not page["title"] and not quests.home(d["quests"], page, picked)
        return {"why": "quests_lost" if lost else "quests" if found["list"] or page else "quests_none"}

    def end_quests(self, gid, trip):
        d = self.load(gid)
        new, gone = quests.finish(d["quests"], trip)
        d["qlow"] = trip["low"]
        self.save(gid, d)
        log.info("Quests eingelesen: %s, %d Bilder der Liste, %d Texte, %d gesehen, %d neu, %d geändert, %d nicht mehr da",
                 gid, trip["pics"], trip.get("texts", 0), len(trip["seen"]), new, trip["changed"], len(gone))
        return {"new": new, "changed": trip["changed"], "gone": gone}

    def take_recipe(self, gid, found, share, area=None):
        d = self.load(gid)
        if area:
            d["rshares"][area] = share
        if found:
            # Selbst gezeigt und ohne die feste Zeile gelesen: Dann schreibt das Spiel sie nicht immer, etwa in einer anderen Sprache
            d["rsure"] = bool(found.get("sure")) or d["rsure"] and not area
            recipes.merge(d, found, int(time.time() * 1000))
        self.save(gid, d)
        log.info("Rezept eingelesen: %s, %d Materialien", gid, len(found["parts"]) if found else 0)
        return {"why": "recipe" if found else "recipe_none"}

    async def find(self, dev, gid, name):
        """Karte im Panel: nur die Fundorte eines Materials zeigen (name=None: wieder alles)."""
        d = self.load(gid)
        p = next((p for r in d["recipes"] for p in r["parts"] if p["name"] == name), None)
        if p:
            self.finding[dev] = gid, name
            w, en = d["where"].get(name), d["english"].get(name)
            out = {"name": name, "names": [name] + en[:1] if en else [name], "from": [p["from"]] + en[1:] if en else [p["from"]],
                   "cats": w["cats"] if w else []}
        elif name is None:
            self.finding.pop(dev, None)
            out = None
        else:
            return
        self.finds[dev] = {"t": "map_find", "game": gid, "find": out}
        await self.bridge.ctl_keep(self.finds[dev], dev)

    async def found(self, dev, msg):
        """Launcher: so viele Stellen zeigt die Karte. Alles daran kommt von der fremden Kartenseite."""
        gid, name = self.finding.get(dev, (None, None))
        n, cats = msg.get("n"), msg.get("cats")
        if name is None or name != msg.get("name") or not isinstance(n, int) or isinstance(n, bool) \
                or parse_url(msg.get("url")) not in self.maps(gid):       # Antwort einer anderen Karte
            return
        if isinstance(cats, list):
            self.cats[gid] = [c for c in (" ".join(c.split()) for c in cats if isinstance(c, str)) if 0 < len(c) <= 60][:200]
        for ws in [w for w, d in self.boxes.items() if d == dev]:
            try:
                await ws.send(json.dumps({"t": "keep_found", "name": name, "n": max(0, n)}))
            except Exception:  # noqa: BLE001 - Seite gerade getrennt
                pass

    async def where(self, gid, name):
        """Material, das die Karte nicht kennt: erst die englischen Namen des ganzen Rezepts holen (die Karte ist englisch), hilft das
        nicht, beim nächsten Tipp im Netz suchen lassen, woher es kommt."""
        d = self.load(gid)
        r = next((r for r in reversed(d["recipes"]) if any(p["name"] == name for p in r["parts"])), None)
        p = next((p for p in r["parts"] if p["name"] == name), None) if r else None
        if not p or gid == FREE or name in d["where"] or (gid, name) in self.asking:
            return
        if not self.free():
            return await self.tell({"t": "keep_info", "why": "hint_busy"}, gid)
        names = [] if name in d["english"] or not self.maps(gid) else [
            q for q in r["parts"] if q["name"] not in d["english"] and (gid, q["name"]) not in self.asking]
        task = asyncio.ensure_future(self.ask_place(gid, dict(p), names))
        for q in names or [p]:                   # eine Frage für alle: ein zweites Material wartet auf dieselbe Antwort
            self.asking[gid, q["name"]] = task
        await self.refresh()

    def free(self):
        """Höchstens drei Fragen an die KI gleichzeitig."""
        return len({id(t) for t in self.asking.values()}) < 3

    async def ask_place(self, gid, part, names):
        """names: Materialien des Rezepts, deren englische Namen noch fehlen."""
        name, why = part["name"], "hint_error"
        try:
            game = self.bridge.profiles.summary(gid)["name"]
            loop = asyncio.get_running_loop()
            if names:
                try:
                    r = await loop.run_in_executor(None, self.ask_names, ROOT, game, names)
                except ai_hints.Nothing:
                    r = {}
                d = self.load(gid)
                d["english"].update({**{p["name"]: [p["name"], ""] for p in names}, **r})
            else:
                try:
                    r = await loop.run_in_executor(None, self.ask_where, ROOT, game, part, self.cats.get(gid, []), i18n.lang())
                except ai_hints.Nothing:         # auch das merken, sonst kostet jeder Tipp eine neue Suche
                    r = {"text": "", "cats": [], "src": []}
                d = self.load(gid)
                d["where"][name] = r
            self.save(gid, d)
            why = ""
        except ai_hints.NoKey:
            why = "hint_key"
        except Exception as e:  # noqa: BLE001 - wie bei ask_hints
            log.warning("KI-Fundort: %s", e if type(e) is ValueError else e.__class__.__name__)
        finally:
            for p in names or [part]:
                self.asking.pop((gid, p["name"]), None)
        await self.refresh()
        await self.tell({"t": "keep_info", "why": why}, gid)
        for tab, now in list(self.finding.items()):               # noch einmal suchen, jetzt mit mehr Wissen
            if not why and self.finding.get(tab) == now and now[0] == gid and now[1] in [p["name"] for p in names or [part]]:
                await self.find(tab, gid, now[1])

    async def hint(self, gid, nid, again=False):
        """Nächste Stufe zeigen; beim ersten Mal und nach neuem Text im Tagebuch (again) die KI fragen."""
        d = self.load(gid)
        q = next((q for q in d["quests"] if q["id"] == nid), None)
        if not q or (gid, nid) in self.asking:
            return
        if gid == FREE or (again or not q.get("hints")) and "none" in q and not self.news(q, "none"):      # schon bezahlt und nichts gefunden
            await self.tell({"t": "keep_info", "why": "hint_none"}, gid)
        elif q.get("hints") and not (again and self.news(q, "asked")):
            q["shown"] = min(len(q["hints"]), q.get("shown", 0) + 1)
            self.save(gid, d)
            await self.refresh()
        elif self.free():
            self.asking[gid, nid] = asyncio.ensure_future(self.ask_hints(gid, nid, dict(q)))
            await self.refresh()
        else:
            await self.tell({"t": "keep_info", "why": "hint_busy"}, gid)

    async def ask_hints(self, gid, nid, quest):
        why = "hint_error"
        try:
            game = self.bridge.profiles.summary(gid)["name"]
            r = await asyncio.get_running_loop().run_in_executor(None, self.ask, ROOT, game, quest, i18n.lang())
            d = self.load(gid)
            q = next((q for q in d["quests"] if q["id"] == nid), None)
            if q:
                q.update(hints=r["hints"], src=r["src"], shown=1, asked=quest["text"], title=r["title"] or q["title"], named=bool(r["title"]) or q.get("named", False))
                self.save(gid, d)
            why = "hint"
        except ai_hints.NoKey:
            why = "hint_key"
        except ai_hints.Nothing:
            why, d = "hint_none", self.load(gid)
            for q in d["quests"]:
                if q["id"] == nid:
                    q["none"] = quest["text"]
                    self.save(gid, d)
        except Exception as e:  # noqa: BLE001 - Netz, Guthaben, Schlüssel ungültig; Freitext kann Schlüsselteile spiegeln
            log.warning("KI-Hinweis: %s", e if type(e) is ValueError else e.__class__.__name__)
        finally:
            self.asking.pop((gid, nid), None)
        await self.refresh()
        await self.tell({"t": "keep_info", "why": why}, gid)

    def drafts(self):
        """Notizen nachholen, die beim Speichern oder beim Ende des Hubs liegen geblieben sind."""
        for p in sorted(self.store.glob("entwurf-*.json")):
            taken = p.with_suffix(".tmp")        # erst umbenennen: So wird er nie zweimal übernommen
            try:
                os.replace(p, taken)
                d = json.loads(taken.read_text(encoding="utf-8"))
                self.add_note(d["ref"], d["text"], draft=True)
            except Exception as e:  # noqa: BLE001 - Datei bleibt liegen
                log.warning("Entwurf %s nicht übernommen: %s", p.name, e.__class__.__name__)
                if taken.exists():
                    os.replace(taken, p)
                continue
            try:
                taken.unlink()
            except OSError:
                pass

    def add_mark(self, gid, at, label):
        """-> False, wenn das Spiel schon MAX_MARKS Marken hat."""
        label = " ".join(label.split())[:MAX_LABEL]
        d = self.load(gid)
        if len(d["marks"]) >= MAX_MARKS:
            return False
        if not label:
            return True
        nid = max([int(time.time() * 1000)] + [m["id"] + 1 for m in d["marks"]])
        d["marks"].append({"id": nid, "label": label, "at": at})
        self.paint(d)
        d["hide"] = [h for h in d["hide"] if h != label]      # sonst verschwände die neue Marke sofort
        self.save(gid, d)
        return True

    def add_note(self, ref, text, draft=False):
        """draft: ändert die Notiz nur, wenn sie noch den Stand von damals hat, sonst entsteht eine eigene.
        -> False, wenn eine Marke nicht mehr ging (MAX_MARKS)."""
        text = text.strip()
        if not text:
            return True
        if ref.get("mark"):
            return self.add_mark(ref["gid"], ref["mark"], text)
        d, now = self.load(ref["gid"]), time.time()
        old = next((n for n in d["notes"] if n["id"] == ref.get("id")), None)
        if old and (not draft or stamp(old["text"]) == ref.get("was")):
            old["text"], text = text[:MAX_TEXT], text[MAX_TEXT:]
        while text:                              # überlanger Entwurf: mehrere Notizen, nichts geht verloren
            nid = max([int(now * 1000)] + [n["id"] + 1 for n in d["notes"]])
            d["notes"].append({"id": nid, "text": text[:MAX_TEXT], "ts": int(now), "done": False,
                               **({"at": ref["at"]} if ref.get("at") else {})})
            text = text[MAX_TEXT:]
        self.save(ref["gid"], d)
        log.info("Notiz gespeichert: %s", ref["gid"])
        return True
