"""Was liegt in welcher Kiste? Der Hub schaut zu, wenn im Spiel eine Kiste offen ist (bridge/chests.py liest das Bild), und führt
je Spiel eine Liste: gemerkt/<spiel>/kisten.json, die Symbole daneben als kiste-<nr>.jpg.

{"things": [{"id", "name", "alt"}], "boxes": [{"id", "title", "own": Rucksack, "ts", "cells": [[Spalte, Zeile, Ding, Menge oder None]]}],
 "next": nächste Nummer für ein Ding, "frames": Maße der Fenster, "taught": [vom Nutzer gezeigte Überschriften des Rucksacks]}
Eigen ist eine Kiste mit # im Namen ("mark"), oder die der Spieler am Tablet behalten hat. Alle anderen sind nur "loot", irgendwo geöffnet:
Sie zählen nirgends mit und werden am Ende des Spiels vergessen. Kisten von früher haben kein "loot" und bleiben.
Eine umbenannte Kiste hat dazu "was" (frühere Überschriften) und "fixed" (der Nutzer gab ihr diesen Namen); "maybe" ist eine erst einmal gelesene neue.

Ein Spiel verrät nicht, welche Kiste offen ist. Mit # im Namen entscheidet nur der Name (called): Andere Spieler räumen um, am Inhalt ist sie dann nicht
mehr zu erkennen. Heißen zwei so, hat die Liste trotzdem nur eine; kommt der vorige Inhalt ("prev") wieder, sagt das Tablet es ("twice").
Ohne # wird sie am Inhalt wiedererkannt. Der Name darf wechseln; hat der Hub gesehen, wie sie ihn bekam, zählt er mehr als der Inhalt. Im Zweifel ist
es eine neue Kiste: Eine doppelte sieht man und kann sie löschen, eine überschriebene fehlt still. Bilder bleiben im Arbeitsspeicher, für die
Texterkennung liegen sie kurz im Ordner des Spiels und werden sofort gelöscht."""
import asyncio
import json
import logging
import os
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from . import chests, ocr
from .lessons import Lessons
from .mapfollow import Grabber, foreground
from .quests import alike as similar, key

log = logging.getLogger("kisten")
LOOK_S = 0.5, 0.15              # Abstand der Blicke: nichts offen, Kiste offen
# So wird im kleinen Bild nach einem Raster gesucht: (Höhe, Ränder). Gemessen am Inventar in Enshrouded ohne Kiste, wo der erste Blick nichts findet:
# der zweite sieht leere Felder (1 bis 36 Dinge), der dritte einen vollen Rucksack. Für Kisten ist der erste am besten. Der zweite sieht sie auch abgedunkelt
# hinter dem Fenster zum Umbenennen, halb verdeckt: Was nur er sieht, zählt deshalb nur, wenn es der Rucksack ohne Kiste ist (pale)
GATES = (360, chests.PLAIN), (360, chests.FAINT), (600, chests.PLAIN)
SEE_H = 720                     # und das, an dem eine Änderung auffällt
BACK_S = 1.5                    # so lange bleibt das Bild nach dem Fensterwechsel vielleicht schwarz
RESTLESS_S = 1.5                # kommt das Bild so lange nicht zur Ruhe, wird trotzdem gelesen
AGAIN_S = 0.5                   # so lange muss etwas stehen, das vor Kurzem schon gelesen wurde: Es flackert vielleicht nur
SAME_BOX = 0.8                  # gleiche Überschrift: so gut muss der Inhalt passen (0,5 = dieselben Dinge, aber andere Mengen)
JUST_S = 30                     # so lange nach dem Schließen gilt eine Kiste als eben noch offen
DOUBTS = 3                      # so oft wird je Öffnen wegen einer neuen Überschrift noch einmal gelesen
FRAMES, RAW, AT_ONCE = 50, 4, 6    # so viele Bilder dürfen warten, so viele davon unkomprimiert (bis 22 MB, sonst 2), so viele auf einmal gelesen
PAUSE_S = 2                     # nach einem Fehler beim Lesen, je Fehler länger
MAX_THINGS = 600
TAUGHT = 5                      # so viele gezeigte Überschriften des Rucksacks je Spiel, in Conan heißt er wie die Figur
MAX_BOXES = 200
MAX_LOOT = 12                   # so viele nur geöffnete Kisten bleiben stehen
LOOT_S = 12 * 3600              # und nach einem Neustart des Hubs höchstens so lange
MISREAD_S = 5                   # so lange danach gilt ein # als vorhin übersehen, nicht als neu
MARK = re.compile(r"\s*[#＃]+\s*")      # im Namen einer Kiste: Das ist meine
ICON = re.compile(r"kiste-\d{1,6}\.jpg")


def alike(now, was, hidden=()):
    """Wie gut passt der gelesene Inhalt zu einer bekannten Kiste, 0 bis 1? Halb zählt, was darin ist, halb, ob es noch am selben Platz liegt.
    Verdeckte Plätze bleiben außen vor."""
    was = [c for c in was if (c[0], c[1]) not in hidden]
    if not now or not was:
        return float(not now and not was)
    a, b = {c[2] for c in now}, {c[2] for c in was}
    there = {(c[0], c[1]): c for c in was}
    same = sum((o := there.get((c[0], c[1]))) is not None and o[2] == c[2] and (o[3] == c[3] or None in (o[3], c[3])) for c in now)
    return (len(a & b) / len(a | b) + same / max(len(now), len(was))) / 2


def altered(cv, a, b):
    """Sieht dieser Ausschnitt anders aus? Ganz neben dem Bild ist er leer, damit kann OpenCV nichts anfangen."""
    return a.size > 0 and int((cv.absdiff(a, b) > 30).sum()) >= 4


def bare(name):
    """Name zum Vergleichen mit einem Rezept: Einem Admin zeigt Conan dahinter die Nummer des Dinges („Wood 10011“)."""
    return key(re.sub(r"(?<=\D)\s\d{4,6}$", "", name))


def shape(title):
    """Überschrift zum Vergleichen: Was die Texterkennung gern verwechselt, gilt als gleich."""
    return key(title).translate(str.maketrans("1l0", "iio"))


def measured(frames):
    """Brauchbare Maße der Fenster aus der Datei, siehe chests.laid()."""
    def good(f):
        return isinstance(f, dict) and all(isinstance(v := f.get(k), (int, float)) and not isinstance(v, bool) and 0 <= v <= 40
                                           for k in ("top", "half", "rows")) and isinstance(f["rows"], int)
    frames = frames if isinstance(frames, dict) else {}
    box = [f for f in frames["box"] if good(f)] if isinstance(frames.get("box"), list) else []
    return {**({"own": frames["own"]} if good(frames.get("own")) else {}), **({"box": box} if box else {})}


def cut(a, b):
    """Ist eine der Überschriften nur ein abgeschnittener Teil der anderen („rage Chest“)? Ganze Wörter dazu heißt umbenannt („Kiste Holz“)."""
    x, y = shape(a), shape(b)
    v, w = ({shape(t) for t in s.split()} for s in (a, b))
    return (x in y or y in x) and not (v <= w or w <= v) and re.findall(r"\d", a) == re.findall(r"\d", b)


def which(boxes, title, cells, hidden=(), last=None, mark=False):
    """Bekannte Kiste zu diesem Inhalt oder None. last: Nummer der Kiste, die gerade eben noch offen war. mark: Steht ein # im Namen?"""
    def fits(b):
        return alike(cells, b["cells"], hidden)
    named = [b for b in boxes if shape(b["title"]) == shape(title)]
    if mark and not cells:                       # leer passt zu jeder leeren, das beweist nichts
        named = [b for b in named if not b.get("loot")] or named
    best = max(named, key=lambda b: (fits(b) >= SAME_BOX, mark and not b.get("loot"), fits(b), not b.get("loot")), default=None)
    if best and fits(best) >= SAME_BOX:
        return best
    some = mark and [b for b in named if not b.get("loot")] or named               # mit #: Eine fremde gleichen Namens stört nicht
    if len(some) == 1 and some[0].get("fixed") and (mark or not some[0].get("mark")) and (fits(some[0]) > 0 or not cells and some[0]["id"] == last):
        # eigener Name: Der Inhalt darf deutlich anders sein. Eine leere Kiste passt nur, wenn sie eben noch offen war.
        return some[0]
    if mark and (just := next((b for b in boxes if b["id"] == last and b.get("loot") and b not in named), None)) and cells and fits(just) >= SAME_BOX:
        return just                              # eben noch ohne # offen: Sie hat das # gerade bekommen
    # Umbenannt? Der Inhalt muss genau stimmen. Hieß die Kiste früher schon so, gibt es zwei, und die andere trug den Namen zuerst.
    # Wenige verschiedene Dinge beweisen nichts, außer die Kiste war eben noch offen: Zum Umbenennen schließen manche Spiele sie kurz.
    # Waren es doch zwei, bekommt die andere beim nächsten Öffnen wieder ihren eigenen Eintrag.
    return next((b for b in boxes if b not in named and shape(title) not in b.get("was", []) and fits(b) >= 0.99
                 and (len({c[2] for c in cells}) >= 3 or b["id"] == last)), None)


def called(boxes, title, cells, hidden=()):
    """Eigene Kiste mit # und diesem Namen oder None, und ob genau dieser Inhalt unter einem anderen Namen steht: Dann ist der Name vielleicht verlesen."""
    mine = [b for b in boxes if b.get("mark") and not b.get("loot")]
    named = [b for b in mine if shape(b["title"]) == shape(title)]
    best = max(named, key=lambda b: (alike(cells, b["cells"], hidden), b["ts"]), default=None)      # mehrere nur aus alten Listen
    return best, bool(best) and alike(cells, best["cells"], hidden) < SAME_BOX and len({c[2] for c in cells}) >= 3 and any(
        alike(cells, b["cells"], hidden) >= 0.99 for b in mine if b not in named)


def twin(other, box):
    """Ist "other" dieselbe Kiste wie die eben ganz gelesene "box", nur versehentlich noch einmal angelegt? Gleiche Stapel am Anfang
    beweisen nichts: Entweder war dort, wo "box" mehr enthält, in "other" noch nie etwas zu sehen ("half": diese Plätze), oder alles stimmt bis auf eine verlesene Menge."""
    if other.get("own") or not other.get("loot") and (shape(other["title"]) != shape(box["title"]) or bool(other.get("mark")) != bool(box.get("mark"))):
        return False
    kinds, there = len({c[2] for c in other["cells"]}), {(c[0], c[1]): c for c in box["cells"]}
    pairs = [(o, there.get((o[0], o[1]))) for o in other["cells"]]
    if any(not c or c[2] != o[2] for o, c in pairs):
        return False
    wrong = sum(c[3] != o[3] for o, c in pairs if None not in (c[3], o[3]))
    unseen = {tuple(q) for q in other.get("half", ())}
    return kinds >= 3 and not wrong and bool(unseen) and set(there) - {(o[0], o[1]) for o, _ in pairs} <= unseen or kinds >= 5 and wrong <= 1 and len(pairs) == len(there)


def relative(loot, boxes):
    """Eigene Kiste, die das nach größerem Umräumen sein könnte, oder None. Eine mit # nur bei gleichem Namen: Dann wurde das # vielleicht nicht gelesen."""
    mine, best = {c[2] for c in loot["cells"]}, (0, None)
    for b in boxes:
        his = {c[2] for c in b["cells"]}
        both = len(mine & his)
        if both and not b.get("own") and not b.get("loot") and b["ts"] <= loot["ts"] and (
                shape(b["title"]) == shape(loot["title"]) or not b.get("mark") and both >= 3 and both >= 0.5 * len(mine | his)):
            best = max(best, (both / len(mine | his), b), key=lambda e: e[0])
    return best[1]


class Storage:
    def __init__(self, keep):
        self.keep, self.bridge = keep, keep.bridge
        self.eye, self.pool = ThreadPoolExecutor(1, "kistenblick"), ThreadPoolExecutor(1, "kisten")      # zuschauen, lesen
        self.share = None                        # Runde mit Freunden (share.py): Ihre Kisten kommen nur in der Anzeige dazu
        self.lock = threading.RLock()            # gelesen wird in einem eigenen Thread
        self.data, self.pics = {}, {}            # Spiel -> Liste; Spiel -> {Ding: Symbol}
        self.began = {}                          # wann das jeweils aufging
        self.away = None                         # [Spiel, wann aufgegangen, seit wann danach nichts zu sehen ist]: war offen, als ein anderes Fenster davorkam
        self.visit = 0                           # zählt, wie oft etwas offen war
        self.frames, self.gate = [], threading.Lock()      # noch nicht gelesene Bilder (Spiel, visit, Bild), das neueste hinten
        self.lost = 0                            # so viele Bilder passten nicht mehr dazu oder waren nicht zu lesen, das Tablet meldet es
        self.failed = False                      # das letzte Lesen ist gescheitert
        self.told = None                         # beim laufenden Lesen schon eingetragen: Namen (dann: letztes Symbol bekannt?, sonst sein Name) oder "all"
        self.spare = None                        # überholtes Bild wie in frames, falls das neuere unlesbar ist
        self.blind = None                        # (Spiel, Besuch): Felder offen, aber kein Rucksack erkannt, steht schon im Log
        self.base = None                         # (Spiel, visit, kleines Bild, Hinweisfenster darin): zuletzt ganz gelesen und eingetragen
        self.unsaved = False
        self.other = None                        # zuletzt übergangenes Menü, das nur so ähnlich heißt wie der Rucksack
        self.loop = None
        self.cam = None                          # nur im Thread „kistenblick“
        self.slots = None                        # (Spiel, visit, Höhe des Bildes, [(x, y, Schritt)], [(x, y)]): alles, was sich ändern kann, und nur die Plätze, sobald einmal gelesen ist
        self.hints = []                          # (Spiel, Symbol, Name): Namen aus überholten Bildern
        self.open = None                         # {"visit", "ids": {Nr. des Fensters: Kiste}, "last": ids vom vorigen Öffnen, "doubts": wie oft unsicher, "at": Zeit,
                                                 # "loose": Fenster, deren Kiste nur an einem Teil des Inhalts erkannt ist, "fresh": {neue Kiste: seit wann},
                                                 # "heard": {Fenster: Name einer anderen bekannten Kiste, erst einmal gelesen}}
        self.last = self.before = None           # Bild beim letzten Lesen, beim letzten Blick
        self.rects = set()                       # Lage der Raster beim letzten Blick
        self.since, self.missed = 0, 0
        self.way = GATES[0]                      # so war zuletzt etwas zu sehen
        self.scene, self.stood, self.turns = None, 0, 0     # solange nichts offen ist: letztes kleines Bild, so viele Blicke steht es schon still, Zahl der Blicke
        self.pale = set()                        # visits, die nur mit feinen Rändern aufgefallen sind
        self.past, self.done, self.still = [], [], 0      # Bilder der letzten Blicke, zuletzt gelesene, seit wann sich nichts mehr bewegt
        self.sizes = {}                          # (Spiel, Rucksack?, Maße eines Fensters) -> so oft gelesen, siehe whole()
        self.turn = {}                           # Spiel -> so oft geleert: Was vorher aufgenommen wurde, gehört zur vorigen Figur
        self.lessons = Lessons("bag")            # Überschrift des Rucksacks zeigen, wenn er nicht zu erkennen ist
        self.held = None                         # wie in frames: sah vor Kurzem schon so aus und wird nur gelesen, wenn es dabei bleibt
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
            [t + "" for b in d["boxes"] for t in b.get("was", [])]
            for b in d["boxes"]:                 # nur ein Hinweis fürs Zusammenlegen: Ein anderes Format darf die Liste nicht kosten
                if not isinstance(b.get("half"), list) or not all(isinstance(q, list) for q in b["half"]):
                    b.pop("half", None)
                if not isinstance(b.get("prev"), list) or not all(isinstance(q, list) and len(q) == 4 for q in b["prev"]):
                    b.pop("prev", None)
        except FileNotFoundError:
            d = {}
        except (ValueError, TypeError, KeyError, AttributeError) as e:      # OSError nicht: Gesperrt ist nicht kaputt
            bad = p.with_name(time.strftime("kisten-kaputt-%Y%m%d-%H%M%S.json"))
            os.replace(p, bad)
            log.error("Kisten von %s nicht lesbar (%s), beiseitegelegt: %s", gid, e.__class__.__name__, bad.name)
            d = {}
        icons = [int(f.stem[6:]) for f in self.folder(gid).glob("kiste-*.jpg") if ICON.fullmatch(f.name)]        # auch die einer kaputten Liste
        new = 1000 * (time.time() - LOOT_S)
        self.data[gid] = {"things": d.get("things", []), "boxes": [b for b in d.get("boxes", []) if not b.get("loot") or b["ts"] > new],
                          "next": max([d.get("next", 1)] + [i + 1 for i in icons + [t["id"] for t in d.get("things", [])]]),
                          **({"frames": f} if (f := measured(d.get("frames"))) else {}),
                          **({"taught": t} if isinstance(t := d.get("taught"), list) and t and all(isinstance(x, str) for x in t) else {})}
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

    def calm(self, gid):
        """Wie load(), für die Anzeige: Ist die Datei gerade gesperrt, fehlt nur der Inhalt."""
        try:
            return self.load(gid)
        except OSError as e:
            log.warning("Kisten von %s gerade nicht lesbar: %s", gid, e.__class__.__name__)
            return {"things": [], "boxes": [], "next": 1}

    def together(self, gid):
        """Kopie der Liste, zusammen mit der eingeschalteten Runde."""
        d = json.loads(json.dumps(self.calm(gid)))
        return self.share.merge(gid, d) if self.share else d

    def view(self, gid):
        """Fürs Tablet: {"all": alles zusammengezählt, "boxes": je Kiste, "loot": nur geöffnete, neueste zuerst}. Gleiche Namen zählen zusammen, Unbenanntes steht hinten."""
        with self.lock:
            d = self.together(gid)
        names, pics, unsure, lang = ({t["id"]: t.get(k) for t in d["things"]} for k in ("name", "pic", "unsure", "lang"))

        def items(cells):
            out = {}
            for _, _, t, n in cells:
                name = names.get(t, "")
                i = out.setdefault(key(name) or t, {"key": key(name) or str(t), "name": name, "img": pics.get(t) or f"kiste-{t}.jpg", "n": 0, "more": False, "things": {}})
                i["things"][t] = pics.get(t) or f"kiste-{t}.jpg"                   # derselbe Name an zwei Symbolen: vielleicht ist einer falsch
                i |= {**({"unsure": True} if unsure.get(t) else {}), **({"lang": lang[t]} if lang.get(t) else {})}
                i["n"] += n or 0
                i["more"] = i["more"] or n is None       # eine Menge war nicht zu lesen
            return sorted(out.values(), key=lambda i: (not i["name"], i["name"].casefold(), i["img"]))


        def shown(b):
            return {"id": b["id"], "title": b["title"], "own": bool(b.get("own")), "ts": b["ts"], "items": items(b["cells"]), **({"twice": True} if b["id"] in twice else {}),
                    **({"by": b["who"], "shared": True} if "who" in b else {}), **({"all": True} if b.get("all") else {}), **({"taught": True} if b.get("own") and chests.similar(b["title"], d.get("taught", [])) else {})}
        marked = [b for b in d["boxes"] if b.get("mark") and not b.get("loot")]
        twice = {b["id"] for b in marked if b.get("twice") or any(o is not b and shape(o["title"]) == shape(b["title"]) for o in marked)}
        loot = sorted((b for b in d["boxes"] if b.get("loot")), key=lambda b: (-b["ts"], -b["id"]))
        boxes = sorted((b for b in d["boxes"] if not b.get("loot")), key=lambda b: (not b.get("own"), b["title"].casefold(), b["id"]))
        return {"all": items([c for b in boxes for c in b["cells"]]),
                "boxes": [shown(b) for b in boxes],
                "loot": [{**shown(b), "like": (o := relative(b, boxes)) and {"id": o["id"], "title": o["title"]}} for b in loot]}

    def mine(self, gid):
        """{key(Name): (Menge im Rucksack und in allen Kisten, [Überschriften der Kisten], eine Menge war nicht zu lesen)} für Rezepte, in denen das Spiel nicht sagt, was da ist."""
        out = {}
        with self.lock:
            d = self.together(gid)
            names = {t["id"]: bare(t["name"]) for t in d["things"] if t["name"]}
            for b in d["boxes"]:
                for _, _, t, n in b["cells"] if not b.get("loot") else ():
                    if t in names:
                        was, at, more = out.get(names[t], (0, [], False))
                        out[names[t]] = was + (n or 0), at + [b["title"]] if not b.get("own") and b["title"] not in at else at, more or n is None
        return out

    def stored(self, gid):
        """{Name eines Materials ohne Leer- und Sonderzeichen: Menge in allen Kisten als Text, "5+" = mindestens}, ohne den Rucksack: Den zählen
        Rezepte im Spiel selbst mit."""
        out = {}
        with self.lock:
            d = self.together(gid)
            names = {t["id"]: bare(t["name"]) for t in d["things"] if t["name"]}
            for b in d["boxes"]:
                for _, _, t, n in b["cells"] if not b.get("own") and not b.get("loot") else ():
                    if t in names:
                        was, more = out.get(names[t], (0, False))
                        out[names[t]] = was + (n or 0), more or n is None
        return {t: (str(n) if n else "?" if more else "0") + ("+" if n and more else "") for t, (n, more) in out.items()}

    def drop(self, gid, box):
        """Kiste aus der Liste nehmen (im Spiel abgebaut). Öffnet man sie doch wieder, ist sie neu. Beim Rucksack: das falsche Fenster gezeigt, also
        auch die Überschrift vergessen."""
        with self.lock:
            d = self.calm(gid)
            left = [b for b in d["boxes"] if b["id"] != box]
            if len(left) == len(d["boxes"]):
                return bool(self.share and self.share.dropped(gid, box=box))         # vielleicht gibt es sie nur in der Runde
            if self.share and (own := next((b for b in d["boxes"] if b["id"] == box), None)):
                if self.share.dropped(gid, own) == "theirs":
                    return True                  # zu sehen war die der Runde. Die eigene mit demselben Namen steht in einer anderen Welt und bleibt
            if own := next((b["title"] for b in d["boxes"] if b["id"] == box and b.get("own")), None):
                d["taught"] = [t for t in d.get("taught", []) if not chests.similar(own, [t])]
                d["frames"] = {k: f for k, f in d.get("frames", {}).items() if k != "own"}       # und seine Maße
                self.sizes = {k: n for k, n in self.sizes.items() if k[:2] != (gid, True)}
                self.turn[gid] = self.turn.get(gid, 0) + 1       # was gerade noch gelesen wird, brächte beides zurück
            d["boxes"], self.open, self.last, self.base = left, None, None, None
            self.save(gid)
            return True

    def clear(self, gid):
        """Andere Figur im selben Spiel: alle Kisten und den Rucksack vergessen. Namen der Dinge, ihre Bilder und gezeigte Überschriften bleiben."""
        with self.lock:
            d = self.calm(gid)
            if self.data.get(gid) is not d:      # Datei gerade gesperrt
                return
            self.turn[gid] = self.turn.get(gid, 0) + 1
            self.held = None
            self.lessons.drop(gid)
            d.pop("frames", None)                # stellt sich von selbst wieder ein, und so ist ein Lesefehler darin wegzubekommen
            self.sizes = {k: n for k, n in self.sizes.items() if k[0] != gid}
            with self.gate:                      # was noch zu lesen wäre, gehört zur vorigen Figur
                self.frames = [f for f in self.frames if f[0] != gid]
            self.hints = [h for h in self.hints if h[0] != gid]
            if self.spare and self.spare[0] == gid:
                self.spare = None
            if self.share:
                self.share.bag_gone(gid)
            d["boxes"], self.open, self.last, self.base = [], None, None, None      # steht gerade eine offen, wird sie neu gelesen
            self.save(gid)

    def adopt(self, gid, box, same=None):
        """Eine nur geöffnete Kiste behalten. same: Sie ist diese eigene, nur mit neuem Inhalt."""
        with self.lock:
            d = self.calm(gid)
            b = next((b for b in d["boxes"] if b["id"] == box and b.get("loot")), None)
            mine = next((b for b in d["boxes"] if b["id"] == same and not b.get("loot") and not b.get("own")), None)
            if not b or same is not None and not mine:
                return False
            if mine:
                mine["cells"], mine["ts"] = b["cells"], b["ts"]
                mine.pop("half", None)
                if b.get("half"):
                    mine["half"] = b["half"]
                if (old := shape(mine["title"])) != shape(b["title"]):       # im Spiel umbenannt
                    mine["was"] = [t for t in mine.get("was", []) if t not in (old, shape(b["title"]))][-9:] + [old]
                    mine["title"] = b["title"]
                    mine.pop("fixed", None)
                    mine.pop("maybe", None)
                d["boxes"].remove(b)
                if self.open:                    # steht vielleicht noch offen
                    self.open["ids"] = {n: same if i == box else i for n, i in self.open["ids"].items()}
            else:
                del b["loot"]
            self.save(gid)
            return True

    def forget(self, gid):
        """Das Spiel ist aus: Was nur unterwegs offen war, interessiert nicht mehr."""
        with self.lock:
            asked = self.teachable(gid)
            self.lessons.drop(gid)
            d = self.calm(gid)
            left = [b for b in d["boxes"] if not b.get("loot")]
            if len(left) == len(d["boxes"]):
                return asked
            d["boxes"] = left
            if self.open and self.open["visit"][0] == gid:       # sonst läuft schon das nächste Spiel
                self.open = self.last = self.base = None
            self.prune(gid)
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
        if not t or t["name"] == name or t.get("hand") in (True, self.lang()):          # am Tablet berichtigt, für diese Sprache
            return bool(t and t.pop("alt", None))
        if t["name"] and t.get("alt") != name:
            t["alt"] = name
        else:
            t["name"] = name
            t.pop("alt", None)
            t.pop("hand", None)
        return True

    def lang(self):
        """Sprache im Spiel"""
        return self.share.lang() if self.share else True

    def rename(self, gid, thing, name):
        """Am Tablet berichtigt: Gilt, auch wenn das Spiel danach etwas anderes zu lesen gibt."""
        with self.lock:
            t = next((t for t in self.load(gid)["things"] if t["id"] == thing), None)
            if t:
                t |= {"name": name, "hand": self.lang()}
                t.pop("alt", None)
                self.save(gid)
        if t and self.share:
            self.share.poke()
        return bool(t)

    def prune(self, gid):
        """Dinge ohne Namen, die nirgends liegen, vergessen: Oft war es nur ein Bild mitten im Verschieben."""
        d = self.load(gid)
        used = {c[2] for b in d["boxes"] for c in b["cells"]}
        for t in [t for t in d["things"] if not t["name"] and t["id"] not in used]:
            d["things"].remove(t)
            self.pics.get(gid, {}).pop(t["id"], None)
            (self.folder(gid) / f"kiste-{t['id']}.jpg").unlink(missing_ok=True)

    def take(self, gid, panels, tip, now, visit=0):
        """Gelesene Fenster eintragen. "hidden": verdeckte Plätze, True = Inhalt nicht zu bestimmen. panels: [{"title", "own", "hidden", "cells": {(Spalte, Zeile): (Ding, Menge)}}] -> hat sich etwas geändert, auch nur fürs Tauschen?"""
        d = self.load(gid)
        was = json.dumps(d)
        mine, bag = (next((x["title"] for x in xs if x.get("own")), "") for xs in (d["boxes"], panels))
        if chests.OWN.fullmatch(mine.strip()) and not chests.OWN.fullmatch(bag.strip()) and similar(shape(mine), shape(bag)) < 0.8:
            if self.other != bag:                # „Backpack Extension“: das Ausrüstungsmenü, nicht der Rucksack
                self.other = bag
                log.info("Kisten %s: „%s“ ist nicht der Rucksack „%s“, Fenster übergangen", gid, bag, mine)
            return False
        if not self.open or self.open["visit"] != (gid, visit):
            just = self.open and self.open["visit"][0] == gid and now - self.open["at"] < 1000 * JUST_S
            self.open = {"visit": (gid, visit), "ids": {}, "last": self.open["ids"] if just else {}, "doubts": 0, "loose": set(), "fresh": {}, "heard": {}}
        self.open["at"], doubt, first = now, False, False
        for n, p in enumerate(panels):
            if p["hidden"] is True:              # nicht zu sagen, was darin liegt
                continue
            mark = not p["own"] and bool(MARK.search(p["title"]))
            if mark:
                p = {**p, "title": MARK.sub(" ", p["title"]).strip()}
            cells = [[c, r, t, a] for (c, r), (t, a) in sorted(p["cells"].items(), key=lambda e: (e[0][1], e[0][0])) if t is not None]
            box = next((b for b in d["boxes"] if b["id"] == self.open["ids"].get(n)), None)
            heard = self.open["heard"].pop(n, None) == shape(p["title"])           # zweimal nacheinander so gelesen
            if p["own"]:
                box = box or next((b for b in d["boxes"] if b.get("own")), None)
            elif box and mark and box.get("mark") and shape(box["title"]) != shape(p["title"]):
                other = next((b for b in d["boxes"] if b.get("mark") and shape(b["title"]) == shape(p["title"]) and b["id"] not in self.open["ids"].values()), None)
                if alike(cells, box["cells"], p["hidden"]) < SAME_BOX and (other or not cut(box["title"], p["title"])):
                    self.open["ids"].pop(n)      # Name und Inhalt anders: das Schließen ging unter
                    box = None
                elif other and not heard:        # so heißt schon eine andere: verlesen?
                    self.open["heard"][n], doubt = shape(p["title"]), True
                    continue
                elif other:                      # sie ist es, und eine eben erst angelegte hatte nur einen verlesenen Namen
                    if now - self.open["fresh"].get(box["id"], float("-inf")) < 1000 * MISREAD_S:
                        d["boxes"].remove(box)
                    self.open["ids"][n], box = other["id"], other
            elif box and not (mark and box.get("mark")) and max(similar(shape(p["title"]), shape(t)) for t in (box["title"], box.get("maybe", ""))) < 0.6 and alike(cells, box["cells"], p["hidden"]) < 0.99:
                self.open["ids"].pop(n)          # Name (nicht nur verlesen) und Inhalt auf einmal anders: eine andere Kiste, das Schließen ging unter
                box = None
            elif box and not mark and n in self.open["loose"] and not p["hidden"] and alike(cells, box["cells"]) < SAME_BOX:
                self.open["ids"].pop(n)          # jetzt ist alles zu sehen, und es passt nicht
                box = None
            if not p["hidden"]:
                self.open["loose"].discard(n)
            if box and mark and box.get("loot") and shape(box["title"]) == shape(p["title"]) and any(
                    b.get("mark") and shape(b["title"]) == shape(p["title"]) and b["id"] not in self.open["ids"].values() for b in d["boxes"]):
                d["boxes"].remove(box)           # das # wurde vorhin übersehen, oder sie bekam es gerade: Der Name entscheidet
                box = None
            if not box and not cells and p["hidden"]:
                continue                         # alles, was etwas verraten könnte, ist verdeckt
            if not box and not p["own"]:
                taken = set(self.open["ids"].values())
                free = [b for b in d["boxes"] if not b.get("own") and b["id"] not in taken]
                box, elsewhere = called(free, p["title"], cells, p["hidden"]) if mark else (None, False)
                if elsewhere and not heard:      # erst noch einmal lesen, sonst überschreibt ein verlesener Name eine andere Kiste
                    self.open["heard"][n], doubt = shape(p["title"]), True
                    continue
                box = box or which(free, p["title"], cells, p["hidden"], self.open["last"].get(n), mark)
                if box and mark and box.get("mark") and shape(box["title"]) == shape(p["title"]) and not p["hidden"] and len({c[2] for c in cells}) >= 3 and (
                        alike(cells, box["cells"]) < 0.5):
                    if alike(cells, box.get("prev", [])) >= SAME_BOX:
                        box["twice"] = True      # der vorige Inhalt ist zurück: Es sind zwei Kisten
                    box["prev"] = box["cells"]
                if box and mark and box.get("mark") and len({c[2] for c in cells}) >= 3:       # vorhin ohne # gelesen: Das war sie
                    d["boxes"][:] = [b for b in d["boxes"] if not b.get("loot") or b["id"] in taken or shape(b["title"]) != shape(p["title"]) or
                                     alike(cells, b["cells"], p["hidden"]) < SAME_BOX]
                if box and p["hidden"]:
                    self.open["loose"].add(n)
            if not box:
                if len(d["boxes"]) >= MAX_BOXES:
                    continue
                box = {"id": max((b["id"] for b in d["boxes"]), default=0) + 1, "title": p["title"], "own": p["own"], "ts": now, "cells": [], **({} if p["own"] or mark else {"loot": True}),
                       **({"half": sorted(map(list, p["hidden"]))} if p["hidden"] else {})}        # Plätze, die noch nie zu sehen waren
                d["boxes"].append(box)
                self.open["fresh"][box["id"]] = now
                if mark:
                    doubt = doubt or any(b.get("mark") and b is not box and similar(shape(b["title"]), shape(box["title"])) >= 0.8 for b in d["boxes"])      # nur verlesen?
                    self.settled(d, box, cells)
                if box.get("loot"):
                    doubt = doubt or any(b.get("mark") and shape(b["title"]) == shape(box["title"]) for b in d["boxes"])      # das # übersehen?
            seen = json.dumps(box)
            if mark:
                box["mark"] = True
                box.pop("loot", None)
            if box.get("loot") and self.open["ids"].get(n) != box["id"]:
                box["ts"] = now                  # „zuletzt geöffnet“, auch wenn sich nichts geändert hat
            other = bool(self.share and mark and self.share.foreign(gid, box, cells, self.open["ids"].get(n) == box["id"]))      # die vorige Lesung ist überholt oder stammt aus einer anderen Welt
            if half := box.pop("half", None):
                if half := [q for q in half if tuple(q) in p["hidden"]]:
                    box["half"] = half
            self.open["ids"][n] = box["id"]
            before, new = shape(box["title"]), shape(p["title"])
            if before == new:
                box.pop("maybe", None)
            elif shape(box.get("maybe", "")) != new:
                box["maybe"], doubt = p["title"], True           # einmal gelesen: vielleicht verlesen
            else:
                past = box.get("was", [])
                # Ein ähnlicher Name war vielleicht nur verlesen, dann heißt so womöglich jede neue Kiste
                box["fixed"] = not p["own"] and new not in past and similar(before, new) < 0.6 and len({c[2] for c in cells}) >= 3 and not any(
                    new in (shape(b["title"]), *b.get("was", [])) for b in d["boxes"] if b is not box)
                if not cut(box["title"], p["title"]):
                    box["was"] = [t for t in past if t not in (before, new)][-9:] + [before]
                box["title"] = p["title"]
                box.pop("maybe")
                if mark:
                    self.settled(d, box, cells)
            old = {(c[0], c[1]): c for c in box["cells"]}
            if other and p["hidden"]:            # was jetzt darunter liegt, war noch nicht zu sehen: Das Alte bleibt in der eigenen Liste, geteilt wird erst danach
                box["half"] = sorted(map(list, p["hidden"]))
            for c in cells:                      # Menge nicht lesbar: Die alte gilt, wenn dort noch dasselbe liegt
                if not other and c[3] is None and (o := old.get((c[0], c[1]))) and o[2] == c[2]:
                    c[3] = o[3]
                if self.share and mark and c[3] is None:         # auch beim ersten Blick in die Kiste eines Freunds
                    c[3] = self.share.count(gid, p["title"], c)
            if p["hidden"]:
                cells += [c for at, c in old.items() if at not in p["cells"] and at in p["hidden"]]
            if cells != box["cells"]:
                box["cells"] = cells
            if json.dumps(box) != seen:
                box["ts"] = now
            if self.share and box.get("own") and not box.get("half"):
                first = self.share.bagged(gid, now, not p["hidden"]) or first
            if self.share and mark and not box.get("half") and (not p["hidden"] or box["ts"] == now):
                self.share.looked(gid, box["title"], now)        # auch ohne Änderung: Für die Runde zählt, wer zuletzt hineinsah
            if not p["own"] and not box.get("loot") and not p["hidden"]:
                double = [b for b in d["boxes"] if b is not box and b["id"] not in self.open["ids"].values() and twin(b, box)]
                if any(b.get("fixed") for b in double):
                    box["fixed"] = True
                d["boxes"][:] = [b for b in d["boxes"] if b not in double]
        loot = sorted((b for b in d["boxes"] if b.get("loot") and b["id"] not in self.open["ids"].values()), key=lambda b: (b["ts"], b["id"]))
        extra = {b["id"] for b in loot[:max(0, len(loot) + len({b["id"] for b in d["boxes"] if b.get("loot")} & set(self.open["ids"].values())) - MAX_LOOT)]}
        d["boxes"][:] = [b for b in d["boxes"] if b["id"] not in extra]
        if doubt and self.open["doubts"] < DOUBTS:       # gleich noch einmal lesen
            self.open["doubts"] += 1
            self.last = self.base = None
        if tip:
            at = panels[tip[0]]["cells"].get(tip[1])
            if at and at[0] is not None:
                self.name(gid, at[0], tip[2])
        return json.dumps(d) != was or first

    @staticmethod
    def settled(d, box, cells):
        """Diese Kiste hat jetzt ihren eigenen Namen: Wo ihr Inhalt der andere von zweien war, ist nichts mehr doppelt."""
        for b in d["boxes"]:
            if b is box or "prev" in b and cells and alike(cells, b["prev"]) >= SAME_BOX:
                b.pop("prev", None)
                b.pop("twice", None)

    # -------- Zuschauen
    def active(self):
        """Laufendes Spiel, dessen Kisten gelesen werden: Überlebensspiele, oder wo es schon welche gibt."""
        gid = self.bridge.game
        return gid if gid and self.bridge.mapfollow.installed() and (self.keep.kind(gid) == "survival" or self.load(gid)["boxes"]) else None

    def closed(self):
        """Nichts mehr offen. Was noch zu lesen ist, wird fertig gelesen."""
        if self.before is not None:
            self.visit += 1
            self.scene = None                    # geht dasselbe Menü gleich wieder auf, ist es für extra() neu
        self.last = self.before = None
        self.past, self.still = [], 0
        if self.held:                            # schnell noch zurückgeräumt und geschlossen: Das ist der letzte Stand
            self.push(self.held)
            self.held = None

    def look(self, gid, cam):
        """Ein Blick auf das Spielfenster (blockierend): Steht dort etwas Neues, liegt es danach in self.frames."""
        cv, np = self.bridge.mapfollow.libs
        win = foreground()
        if not win or not self.bridge.mapfollow._is_game(gid, win[0]):
            if self.before is not None:          # nur ein anderes Fenster davor, etwa um am PC die Runde einzuschalten
                self.away = [gid, self.began.get(self.visit), None]
            return self.closed()
        view = cam.grab(win[1])
        high, wide = view.shape[:2]

        def small(h):
            f = min(1.0, h / high)
            return cv.cvtColor(cv.resize(view, (round(wide * f), round(high * f)), interpolation=cv.INTER_AREA), cv.COLOR_BGRA2GRAY)
        pics = {GATES[0][0]: small(GATES[0][0])}
        if self.before is not None:              # zuerst so, wie es zu sehen war
            ways = [w for w in (self.way, *GATES) if w[1] is chests.PLAIN or self.visit in self.pale]
        else:
            ways = GATES[:1] + self.extra(cv, np, pics[GATES[0][0]])
        for way in ways:
            if way[0] not in pics:
                pics[way[0]] = small(way[0])
            pic = pics[way[0]]
            if grids := self.fields(cv, np, pic, way[1]):
                self.way = way
                break
        else:
            self.missed += 1
            if self.missed > 1:
                self.closed()
            if self.away and self.away[2] is None:
                self.away[2] = time.monotonic()
            elif self.away and time.monotonic() - self.away[2] > BACK_S:
                self.away = None
            return
        self.missed = 0
        if self.before is None:                  # eben aufgegangen
            self.pale = {v for v in self.pale if v > self.visit - 50} | ({self.visit} if way[1] is chests.FAINT else set())
            away, self.away = self.away, None
            self.began = {**{v: t for v, t in self.began.items() if v > self.visit - 50}, self.visit: away[1] if away and away[0] == gid and away[1] else int(time.time() * 1000)}
        now, before, seen = time.monotonic(), self.before, small(SEE_H)
        f = seen.shape[0] / pic.shape[0]
        rects = set()                            # nur das Innere der Felder: Der Rahmen des gewählten pulsiert, daneben flackert vielleicht ein Feuer
        for g in grids:
            cols, rows = zip(*g["cells"])
            rects |= {tuple(max(0, round(f * v)) for v in (x - 0.36 * g["step"], y - 0.36 * g["step"], x + 0.36 * g["step"], y + 0.36 * g["step"]))
                      for x in (g["x"] + c * g["step"] for c in range(max(cols) + 1)) for y in (g["y"] + r * g["step"] for r in range(max(rows) + 1))}
        if self.slots and self.slots[:2] == (gid, self.visit):       # im kleinen Bild fehlen oft ganze Reihen
            f = seen.shape[0] / self.slots[2]
            rects = {tuple(max(0, round(f * v)) for v in (x - 0.36 * d, y - 0.36 * d, x + 0.36 * d, y + 0.36 * d)) for x, y, d in self.slots[3]}
        where, self.rects = rects | self.rects, rects        # auch dort, wo eben noch etwas lag
        self.before = seen
        past, self.past = self.past, [*self.past[-3:], seen]

        def differs(a):
            return a is None or a.shape != seen.shape or any(
                altered(cv, a[t:b, l:r], seen[t:b, l:r]) for l, t, r, b in where)
        if quiet := not differs(before):
            self.still = self.still or now
        else:
            self.still = 0
        if not differs(self.last):
            self.since, self.held = 0, None
            return
        self.since = self.since or now
        # Das Namensschild in Conan verschwindet immer wieder für ein, zwei Bilder: Ruhig ist auch, was kurz vorher schon einmal genauso aussah
        if not quiet and all(differs(a) for a in past) and now - self.since < RESTLESS_S:
            return                               # blendet noch ein, oder es wird gerade etwas verschoben
        if self.last is None:                    # soll neu gelesen werden
            self.done = []
        if any(not differs(a) for a in self.done) and not (self.still and now - self.still >= AGAIN_S) and now - self.since < RESTLESS_S:
            self.held = gid, self.visit, cv.cvtColor(view, cv.COLOR_BGRA2BGR)
            return
        self.last, self.since, self.done, self.held = seen, 0, [*self.done[-3:], seen], None
        img = cv.cvtColor(view, cv.COLOR_BGRA2BGR)
        if len(self.frames) >= RAW:              # der Spieler zeigt schneller auf die Dinge, als sie zu lesen sind
            img = cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 97])[1]
        self.push((gid, self.visit, img))

    def extra(self, cv, np, pic):
        """Nichts offen: Welche Blicke lohnen sich außer dem ersten? Ein Menü steht still, die Spielwelt fast nie. Ohne das liefen sie beim Spielen ständig mit."""
        was, self.scene = self.scene, pic[::2, ::2]
        still = was is not None and was.shape == self.scene.shape and np.mean(cv.absdiff(was, self.scene) > 12) < 0.02       # gemessen: Menü 0, Spielwelt meist über 0,05
        self.stood, self.turns = self.stood + 1 if still else 0, self.turns + 1
        if self.stood in (1, 3):                 # eben zur Ruhe gekommen; der zweite Versuch, falls da noch etwas einblendete
            return GATES[1:]
        return () if self.turns % 8 else (GATES[1 + self.turns // 8 % 2],)         # falls sich hinter dem Menü doch etwas bewegt

    def pace(self):
        """Abstand zum nächsten Blick. Was nur die zusätzlichen sehen und kein Rucksack ist, etwa das Quest-Buch, braucht keinen dichten."""
        blind = self.blind                       # enter() läuft nebenher und löscht es
        idle = self.before is None or self.way is not GATES[0] and blind and blind[1] == self.visit
        return LOOK_S[not idle]

    @staticmethod
    def fields(cv, np, pic, limits):
        """Raster im kleinen Bild, [] = da ist nichts offen. Ganz unten liegt die Schnellleiste, die bleibt immer stehen."""
        grids = [g for g in chests.lattices(np, chests.squares(cv, np, pic, limits)) if g["y"] < 0.7 * pic.shape[0]]
        return grids if sum(len(g["cells"]) for g in grids) >= 2 else []

    def dimmed(self, cv, np, img):
        """Fallen die Felder in diesem Bild nur mit feinen Rändern auf?"""
        gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        return not any(self.fields(cv, np, cv.resize(gray, None, fx=(f := min(1.0, h / gray.shape[0])), fy=f, interpolation=cv.INTER_AREA), limits) for h, limits in GATES if limits is chests.PLAIN)

    def shaded(self, cv, np, visit, got, img):
        """Steht das Gelesene nur abgedunkelt hinter einer Frage? Dann zählt nichts davon, auch kein Platz und kein Name. Das gilt je Bild:
        Auch wenn die Kiste im selben Besuch schon richtig zu sehen war, kann das nächste Bild wieder abgedunkelt sein."""
        return bool(got) and not got["tab"] and visit in self.pale and self.dimmed(cv, np, img)

    def push(self, frame):
        with self.gate:
            self.frames.append(frame)
            if len(self.frames) > FRAMES:        # das letzte Bild jeder Kiste muss bleiben
                last = {f[:2]: n for n, f in enumerate(self.frames)}
                del self.frames[next((n for n, f in enumerate(self.frames) if last[f[:2]] != n), 0)]
                self.lost += 1

    def pull(self):
        """Die nächsten wartenden Bilder der ältesten Kiste."""
        with self.gate:
            todo = [f for f in self.frames[:AT_ONCE] if f[:2] == self.frames[0][:2]]
            self.frames = self.frames[len(todo):]
        return todo

    def number(self, cv, np, gid, got):
        """Symbole in gelesenen Fenstern durch die Nummern der Dinge ersetzen."""
        flat = [(p, q) for p in got["panels"] for q in p["cells"]]
        ids = dict(zip([(id(p), q) for p, q in flat], self.things(cv, np, gid, [p["cells"][q][0] for p, q in flat])))
        for p in got["panels"]:
            p["cells"] = {q: (ids[id(p), q], c[1]) for q, c in p["cells"].items()}

    def watch(self, gid):
        self.cam = self.cam or Grabber(self.bridge.mapfollow.libs[1])
        try:
            self.look(gid, self.cam)
        except Exception:
            self.rest()
            raise

    def rest(self):
        """Es gibt nichts zu sehen: Bildspeicher freigeben."""
        self.closed()
        cam, self.cam = self.cam, None
        if cam:
            cam.close()

    def waiting(self, gid, visit):
        with self.gate:
            return any(f[:2] == (gid, visit) for f in self.frames)

    def moved(self, cv, np, img, over):
        """Liegt seit dem letzten vollständigen Lesen irgendwo etwas anderes? Was das Hinweisfenster verdeckt, zählt nicht."""
        now, was = self.see(cv, img), self.base[2]

        def under(x, y, h, windows):
            return any(x + h > a and x - h < c and y + h > b and y - h < e for a, b, c, e in windows)
        f = now.shape[0] / self.slots[2]
        for x, y, d in self.slots[3]:
            if under(x, y, 0.5 * d, over):
                continue
            if under(x, y, 0.5 * d, self.base[3]):               # war beim Lesen verdeckt
                return True
            l, t, r, b = (max(0, round(f * v)) for v in (x - 0.36 * d, y - 0.36 * d, x + 0.36 * d, y + 0.36 * d))
            if altered(cv, now[t:b, l:r], was[t:b, l:r]):
                return True
        return False

    @staticmethod
    def see(cv, img):
        f = min(1.0, SEE_H / img.shape[0])
        return cv.cvtColor(cv.resize(img, (round(img.shape[1] * f), round(img.shape[0] * f)), interpolation=cv.INTER_AREA), cv.COLOR_BGR2GRAY)

    def learn(self, cv, np, gid, found):
        """Gelesene Namen [(Symbol, Name)] eintragen -> (hat sich etwas geändert, ist das letzte Symbol bekannt, was zu keinem Ding passt)."""
        known, changed, hit, rest = self.known(cv, np, gid), False, False, []
        for d, (pic, name) in zip(chests.distances(cv, np, [f[0] for f in found], list(known.values())), found):
            hit = bool(len(d) and d.min() < chests.SAME)
            if hit:
                changed = self.name(gid, list(known)[int(d.argmin())], name) or changed
            else:
                rest.append((pic, name))
        return changed, hit, rest

    def digest(self):
        """Die wartenden Bilder einer Kiste lesen und eintragen (blockierend) -> Spiel, wenn sich etwas geändert hat. Erst die Namen aus den
        Hinweisfenstern, das geht schnell: Niemand soll im Spiel lange auf etwas zeigen müssen."""
        todo = self.pull()
        if not todo:
            return None
        self.told, turn = None, self.turn.get(todo[0][0], 0)
        try:
            gid = self.enter(todo, turn)
        except Exception:                        # einmal noch versuchen, dann aufgeben und es sagen
            if self.turn.get(todo[0][0], 0) != turn:
                raise                            # inzwischen geleert
            if self.told == "all":               # nur das Speichern ging schief, das holt unsaved nach
                self.failed = False
                raise
            if self.failed:
                self.lost += len(todo)
            else:
                with self.gate:                  # schon eingetragene Namen zählen nicht noch einmal, sonst bestätigte sich ein Lesefehler selbst
                    self.frames = [f if self.told is None else (*f[:3], self.told) for f in todo] + self.frames
            self.failed = not self.failed
            raise
        self.failed = False
        return gid

    def whole(self, cv, np, gid, img, folder, turn=0):
        """chests.read() mit dem, was von diesem Spiel schon bekannt ist: Name des Rucksacks und Maße der Fenster."""
        with self.lock:
            d = self.load(gid)
            own, frames = next((b["title"] for b in d["boxes"] if b.get("own")), ""), dict(d.get("frames", {}))
            taught = list(d.get("taught", []))
        got = chests.read(cv, np, img, self.read, folder, own, frames, taught)
        with self.lock:
            if got and self.turn.get(gid, 0) == turn:            # inzwischen geleert: Die alten Maße kämen sonst zurück
                self.measure(gid, d, frames, got.get("frames", {}))
        return got

    def measure(self, gid, d, frames, new):
        """Gelesene Maße der Fenster in d übernehmen. frames: Kopie der bisherigen."""
        for own_, f in [(True, f) for f in [new.get("own")] if f] + [(False, f) for f in new.get("box", [])]:
            mark = gid, own_, f["half"], round(f["top"]), f["rows"]
            self.sizes[mark] = self.sizes.get(mark, 0) + 1
            if self.sizes[mark] < 2:             # erst, was zweimal so gelesen wurde: Ein Lesefehler bliebe sonst für immer
                continue
            # Volle Reihen am Rand sind nicht zu sehen: Es zählt die höchste erste und die längste Seite, die je da war, Kisten je Breite für sich
            was = frames.get("own") if own_ else next((b for b in frames.get("box", []) if b["half"] == f["half"]), None)
            best = {"top": min(f["top"], was["top"]), "half": max(f["half"], was["half"]), "rows": max(f["rows"], was["rows"])} if was else f
            if own_:
                frames["own"] = best
            else:
                frames["box"] = [b for b in frames.get("box", []) if b["half"] != f["half"]] + [best]
        if frames != d.get("frames", {}):
            d["frames"], self.unsaved = frames, True

    def enter(self, todo, turn=0):
        cv, np = self.bridge.mapfollow.libs
        news = [len(f) < 4 for f in todo]        # sonst steht dahinter self.told vom ersten Versuch
        hit, tail = next((f[3] for f in todo if len(f) > 3), (False, []))
        if news[-1]:                             # inzwischen kam ein neueres Bild dazu
            self.hints += [(todo[0][0], *f) for f in tail]
            hit, tail = False, []
        todo = [(*f[:2], cv.imdecode(f[2], cv.IMREAD_COLOR) if f[2].ndim < 3 else f[2]) for f in todo]
        gid, visit, img = todo[-1]
        folder = self.folder(gid)
        folder.mkdir(parents=True, exist_ok=True)
        slots = self.slots[3] if self.slots and self.slots[:2] == (gid, visit) else None
        area, changed = None, False
        if slots:
            xs, ys, d = [s[0] for s in slots], [s[1] for s in slots], slots[0][2]        # das Fenster steht ein Stück über
            area = max(0, int(min(xs) - 3 * d)), max(0, int(min(ys) - 1.5 * d)), int(max(xs) + 10 * d), int(max(ys) + 8 * d)
        pics = [f[2] for f, new in zip(todo if slots else todo[:-1], news) if new]        # noch nie gelesen: Das letzte Bild wird gleich ganz gelesen
        found, over, last = chests.hints(cv, np, pics, self.read, folder, area, self.slots[4] if slots else ()) if pics else ([], [], False)
        if slots and found:
            with self.lock:
                changed, known, found = self.learn(cv, np, gid, found)
                if last and news[-1]:
                    hit, tail = known, [] if known else [found.pop()]
                self.told, self.hints = (hit, tail), self.hints + [(gid, *f) for f in found]
                found = []
                if changed:
                    was, self.unsaved = self.unsaved, True
                    self.save(gid)
                    self.unsaved = was
            if changed and self.loop:            # gleich zeigen, das ganze Fenster zu lesen dauert länger
                asyncio.run_coroutine_threadsafe(self.tell(), self.loop)
                changed = False
        if self.waiting(gid, visit):             # schon wieder etwas anderes zu sehen: Dieses Bild ist überholt, sein Hinweisfenster nicht
            found += tail if slots else chests.hints(cv, np, [img], self.read, folder)[0]
            self.spare = gid, visit, img
            self.hints += [(gid, *f) for f in found]
            return gid if changed else None
        # Zeigt ein Fenster etwas, das so nicht zu lesen war, hilft vielleicht das gründliche Lesen
        if slots and not tail and (hit or not over) and self.base and self.base[:2] == (gid, visit) and not self.moved(cv, np, img, over):
            self.spare = None
            return gid if changed else None
        for _, _, img in reversed(todo[-3:]):    # das letzte lesbare
            if got := self.whole(cv, np, gid, img, folder, turn):
                break
        dim = self.shaded(cv, np, visit, got, img)
        if dim:
            self.base = None                     # danach ganz lesen: Vielleicht heißt die Kiste jetzt anders, an den Plätzen ist das nicht zu sehen
        if got and not dim:
            self.slots = gid, visit, img.shape[0], got["slots"], got["places"]
            if got["tip"] and not hit:           # sonst zählte dasselbe Bild zweimal
                found.append((got["tipped"], got["tip"][2]))
                if img is todo[-1][2]:           # derselbe Hinweis wie tail
                    tail = []
        found += tail
        if self.waiting(gid, visit):
            self.spare = gid, visit, img
            self.hints += [(gid, *f) for f in found]
            return gid if changed else None
        if not got and self.spare and self.spare[:2] == (gid, visit):        # das letzte Bild ist unlesbar: das davor
            img = self.spare[2]
            got = self.whole(cv, np, gid, img, folder, turn)
            dim = self.shaded(cv, np, visit, got, img)
        self.spare = None
        if dim:
            self.hints += [(gid, *f) for f in found]
            return gid if changed else None
        if not got:
            if self.blind != (gid, visit):       # sonst ist aus dem Log nicht zu sehen, warum eine Kiste fehlt
                self.blind = gid, visit
                log.info("Kisten %s: Fenster mit Feldern offen, aber kein Rucksack erkannt", gid)
            self.hints += [(gid, *f) for f in found]
            return gid if self.missed_bag(cv, np, gid, img, turn) or changed else None
        self.blind = None                        # erst das Quest-Buch, dann im selben Menü der Rucksack: wieder dicht hinsehen
        self.lessons.drop(gid)
        with self.lock:
            if self.turn.get(gid, 0) != turn:    # „Alle leeren“, während gelesen wurde
                return gid if changed else None
            self.base = gid, visit, self.see(cv, img), got["over"]
            self.number(cv, np, gid, got)
            now = int(time.time() * 1000)
            fresh = self.take(gid, got["panels"], None, self.share.when(gid, self.began.get(visit, now), now) if self.share else now, visit)
            found, self.hints = found + [h[1:] for h in self.hints if h[0] == gid], []
            fresh = self.learn(cv, np, gid, found)[0] or fresh
            self.prune(gid)
            if fresh or self.unsaved:
                self.unsaved, self.told = True, "all"            # bleibt so, wenn das Speichern scheitert
                self.save(gid)
                self.unsaved = False
        return gid if changed or fresh else None

    # -------- Anlernen: Der Nutzer zeigt die Überschrift, aber nur, solange der Rucksack nicht von selbst erkannt wird
    def missed_bag(self, cv, np, gid, img, turn):
        """Felder zu sehen, aber kein Rucksack: Bild dafür merken -> wird es jetzt neu angeboten?"""
        was = self.teachable(gid)
        if any(b.get("own") for b in self.load(gid)["boxes"]) or not any(len(g["cells"]) >= 4 and g["y"] < 0.7 * img.shape[0] for g in chests.scan(cv, np, img)[0]):
            return False
        jpg = cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 95])[1].tobytes()
        with self.lock:
            if self.turn.get(gid, 0) == turn:
                self.lessons.miss(gid, jpg, [img.shape[1], img.shape[0]])
        return was != self.teachable(gid)

    def teachable(self, gid):
        return gid in self.lessons.lost

    async def teach(self, gid, msg):
        """Nachricht der Seite -> Antwort, siehe Lessons.answer."""
        def work(fn, *args):
            return asyncio.get_running_loop().run_in_executor(self.pool, fn, *args)

        async def find(x, at):
            def look():
                cv, np = self.bridge.mapfollow.libs
                self.folder(gid).mkdir(parents=True, exist_ok=True)
                return chests.point(cv, np, cv.imdecode(np.frombuffer(x["jpg"], np.uint8), cv.IMREAD_COLOR), at, self.read, self.folder(gid), self.load(gid).get("frames"))
            w, h = x["size"]
            return [(title, {"mark": [float(v) for v in (a / w, b / h, c / w, d / h)], "title": title}) for title, (a, b, c, d) in await work(look)]

        def keep(title):
            with self.lock:
                d = self.load(gid)
                was = d.get("taught", [])
                d["taught"] = [title, *(t for t in was if t != title)][:TAUGHT]
                try:
                    self.save(gid)
                except OSError:
                    d["taught"] = was
                    raise
                self.last = self.base = None     # steht es noch offen, wird es gleich gelesen
            log.info("Kisten %s: Überschrift des Rucksacks angelernt", gid)
        out = await self.lessons.answer(gid, msg, self.teachable(gid), find, lambda x, title: work(keep, title))
        if out.get("why") == "learned":
            await self.tell()
        return out

    async def reading(self):
        gid = await asyncio.get_running_loop().run_in_executor(self.pool, self.digest)
        if gid:
            d = self.data[gid]
            log.info("Kisten %s: %d Kisten, %d Dinge, %d ohne Namen", gid, sum(not b.get("own") for b in d["boxes"]), len(d["things"]), sum(not t["name"] for t in d["things"]))
            await self.tell()

    async def tell(self):
        if self.share:
            self.share.poke()
        await self.keep.refresh()

    async def run(self):
        loop, bad, gid, checked, job = asyncio.get_running_loop(), 0, None, float("-inf"), None
        self.loop = loop
        gone = set()                             # beendete Spiele, deren letzte Bilder noch zu lesen sind
        said = float("-inf")                     # wann das Tablet zuletzt von verlorenen Bildern erfuhr
        lost, again = 0, float("-inf")           # nacheinander gescheiterte Lesungen, wann die nächste beginnen darf
        while True:
            try:
                if time.monotonic() - checked > 2:
                    was, gid, checked = gid, self.active(), time.monotonic()
                    if was and was != gid:
                        await loop.run_in_executor(self.eye, self.rest)
                        gone.add(was)
                if gid and not self.bridge.mapfollow.libs and not await self.bridge.mapfollow.work(self.bridge.mapfollow._libs):
                    gid = None
                if gid and gid == self.bridge.game:
                    await loop.run_in_executor(self.eye, self.watch, gid)
                if job and job.done():
                    job, done = None, job
                    e = done.exception()
                    if isinstance(e, ocr.Unavailable):
                        log.error("Kisten: Windows hat keine Texterkennung, der Hub liest keine Kisten")
                        await loop.run_in_executor(self.eye, self.rest)
                        return
                    lost = lost + 1 if e else 0
                    if e:
                        again, self.last = time.monotonic() + min(60, PAUSE_S * lost), None
                    if lost in (1, 20):
                        log.error("Kisten lesen: %s: %s", e.__class__.__name__, e)
                if self.lost and time.monotonic() - said > 30:
                    log.warning("Kisten: %d Bilder nicht gelesen (kein Platz mehr oder Lesen gescheitert)", self.lost)
                    self.lost, said = 0, time.monotonic()
                    await self.keep.tell({"t": "keep_info", "why": "chest_lost"}, self.bridge.game)
                if self.frames and not job and time.monotonic() >= again:
                    job = asyncio.ensure_future(self.reading())
                gone.discard(self.bridge.game)
                while gone and not self.frames and not job:
                    if await loop.run_in_executor(self.pool, self.forget, gone.pop()):
                        await self.tell()
                bad = 0
            except Exception as e:  # noqa: BLE001 - z. B. Bildschirm gesperrt, Texterkennung hängt
                bad += 1
                if bad in (1, 20):
                    log.error("Kisten: %s: %s", e.__class__.__name__, e)
                self.last = None
                await asyncio.sleep(min(60, 2 * bad))
            await asyncio.sleep(self.pace() if gid else 2)
