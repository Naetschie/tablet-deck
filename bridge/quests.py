"""Questliste aus einem Bild des Tagebuchs: Zeilen der Texterkennung (bridge/ocr.py) deuten und mit der bisherigen Liste
zusammenführen. Ohne Wissen über ein bestimmtes Spiel: Es zählen nur Schriftgröße, Zeilenlänge und Lage.

Zwei Arten von Seiten: Übersicht (große Zeile = Quest, kleine darunter = Auftraggeber oder Ort) und geöffnete Quest
(Überschrift, darunter langer Text). Stehen beide nebeneinander, werden beide genutzt.

Eine lange Übersicht kommt als mehrere Bilder, während der Spieler scrollt (start, merge je Bild, finish).
"""
import difflib
import re

from .ocr import LONG, MAX_TITLE, letters, score
from .ticks import DONE, FAILED, OPEN, POINT

MAX_QUESTS = 300                # je Spiel
MAX_BODY = 4000
SAME = 0.82                     # so ähnlich sind zwei Lesungen desselben Titels
SAME_WORD = 0.75                # und jedes einzelne Wort darin: „erster“ und „letzter“ sind kein Lesefehler
SAME_TEXT = 0.9                 # darunter steht im Tagebuch etwas Neues


# Buchstaben, die groß und klein gleich aussehen, mitten im Wort groß gelesen: „WOUId“ ist „would“. Nur mit einem I für das l oder einem großen
# hinter einem kleinen Buchstaben, sonst ist es eine Abkürzung („SUVs“, „CSUler“, „XIIIth“)
LOOKALIKE = re.compile(r"\b(?![IVX]{2,}[a-z]|[A-Z]+s\b)(?=(?:[COSUVWXZI][a-zäöüß]*){3,}\b)(?=[A-Z]+I[a-zäöüß]|\w*[a-zäöüß][A-Z])([COSUVWXZ])((?:[COSUVWXZI]|[a-zäöüß])+)")


def clean(text):
    """Lesefehler, die in jedem Spiel gleich aussehen: Zeichen von Symbolen am Rand, Punkte statt Leerzeichen."""
    text = re.sub(r"(?<=[^\W\d_]{2})\.(?=[^\W\d_]{2})", " ", text)
    text = re.sub(r"(?<=[^\W\d_])(['’]) (?=(?:s|ve|re|ll)\b)", r"\1", text)             # „Alchemist' s“
    text = LOOKALIKE.sub(lambda m: (m[1].lower() if re.search(r"[^\W_],? $", text[:m.start()]) else m[1]) + m[2].replace("I", "l").lower(), text)
    return " ".join(re.sub(r"^[^\w\"„“'‚(]+|[\s—–_|•·<>@*#=~-]+$", "", text).split())


# Kästchen zum Abhaken und Aufzählungszeichen, als Buchstabe oder Klammer gelesen („Ü Ich soll“, „C] Ich soll“). A, I, O, E, Y sind auch Wörter,
# ein Gedankenstrich beginnt wörtliche Rede
MARK = re.compile(r"^(?:(?![AIOEYÀÈÉ] )[^\W\d_]|[^\w\s\"„“”'‚‘’(«»–—…☐☑☒•]|\w?[\[\](){}|]\W?) +(?=[\"„“'‚(«]?[A-ZÄÖÜÀ-Þ])", re.M)


# Irgendeine Zwischenüberschrift über Aufgaben, auch ohne Aussage zum Stand: „Optional Objectives“
HEADING = re.compile(r"\W*(?:[^\W\d_]+ ){0,2}(?:objectives|tasks|goals|aufgaben|ziele)\W*", re.I)


# Schaltflächen unter dem Text einer Quest, davor vielleicht das Symbol ihrer Taste
BUTTONS = re.compile(r"(?:\W*(?:(?:\w|(?-i:[A-ZÄÖÜ\d]{2,6})|tab|esc|enter|space|shift|strg|ctrl|alt|leer(?:taste)?) )?(?:(?:start|stop) tracking|(?:un)?track quest|show on map|view referenced lore|(?:nicht mehr )?verfolgen|(?:auf|in) (?:der )?karte (?:an)?zeigen))+\W*", re.I)
# Haken hinter einer Aufgabe, auch als „s/“ gelesen
TICKED = re.compile(r"(?<=\w) (?:[✓✔√]|[sv]/)$")


def heading(text):
    """Überschrift einer Gruppe ohne Pfeil und Symbol davor und ohne die Zahl ihrer Quests: „V ! SIDE QUESTS -6“."""
    text = re.sub(r"^v (?=[A-ZÄÖÜ])", "", text)                  # Pfeil
    text = re.sub(r"^(?=(?:\w )*[^\w\s\"„“(])(?:(?:(?![AIO] )[^\W\d_]|[^\w\s\"„“(]+) )+(?=[^\W\d_]{2})", "", text)      # „V Rising“ bleibt
    return re.sub(r"(?<=[^\W\d_]{4}) [—–-]\d{1,3}$", "", text)


def unmark(text):
    return MARK.sub("", text)


# Zeichen, die die Texterkennung selbst liefert. ☐, ☑ und • stehen nur vor einer Zeile, wenn der Hub sie gesetzt hat.
SIGNS = {**dict.fromkeys("□◇○", OPEN), **dict.fromkeys("✓✔", DONE), **dict.fromkeys("■▪◦●◆✗", POINT)}
RAW = str.maketrans("☐☑☒•", "□✓✗▪")
# Zwischenüberschrift, die über den Stand der Aufgaben darunter etwas sagt. Nur als ganze Zeile: „Erledigte Aufgaben: 1 von 3“ ist keine.
TASKS = r" (?:quest ?)?(?:objectives?|tasks?|goals?|aufgaben?|ziele?)\W*"
STATES = (DONE, re.compile(r"\W*(?:completed|finished|abgeschlossene|erledigte|erfüllte)" + TASKS, re.I)), \
    (OPEN, re.compile(r"\W*(?:active|current|open|remaining|aktive|aktuelle|offene)" + TASKS, re.I)), \
    (FAILED, re.compile(r"\W*(?:failed|gescheiterte|fehlgeschlagene)" + TASKS, re.I))


def bare(text):
    """Text ohne die Zeichen vor den Aufgaben: So wird verglichen, ob er derselbe ist."""
    return re.sub(rf"^[{OPEN}{DONE}{FAILED}{POINT}] ", "", text, flags=re.M)


def stated(line):
    """Stand der Aufgaben unter dieser Zwischenüberschrift, sonst "" """
    return next((s for s, words in STATES if words.fullmatch(bare(line))), "")


def states(text):
    """Ein Punkt vor einer Aufgabe sagt nichts über ihren Stand, dann gilt die Zwischenüberschrift, bei „gescheitert“ immer. Jede Zeile ohne Zeichen beendet sie."""
    out, state = [], ""
    for line in text.split("\n"):
        if head := stated(line):
            state, line = head, bare(line)
        elif line == bare(line):
            state = state if not line else ""
        elif state and (line[0] == POINT or state == FAILED):
            line = f"{state} {bare(line)}"
        out.append(line)
    return "\n".join(out)


def signs(text, *readings):
    """Die Zeichen vor den Aufgaben wieder einsetzen, die der neuesten Lesung zuerst, ein Punkt nur, wenn keine mehr weiß. Ähnlich genügt nur, wenn die Zeile dort keine andere ist:
    „Sammle 3 Felle“ bekommt nie das Häkchen von „Sammle 5 Felle“."""
    lines, out = text.split("\n"), []
    here = {key(z) for z in lines}
    known = [[(bare(z), z[0] if z != bare(z) else "") for z in r.split("\n")] for r in readings]
    for line in lines:
        k, sign = key(line), ""
        for old in known if len(k) >= 3 else ():
            found = {s for t, s in old if key(t) == k} or {s for t, s in old if key(t) not in here and [o for o in lines if close(t, o)] == [line]}
            if len(found) == 1 and sign in ("", POINT):
                sign = found.pop() or sign
        out.append(f"{sign} {line}" if sign else line)
    return "\n".join(out)


def close(a, b):
    """Dieselbe Aufgabe mit Lesefehler oder am Ende noch nicht ganz zu sehen?"""
    x, y = sorted((key(a), key(b)), key=len)
    if re.findall(r"\d+|\b[IVX]+\b", a) != re.findall(r"\d+|\b[IVX]+\b", b) or len(x) < 0.75 * len(y):
        return False
    return same(a, b) or len(x) >= 12 and y.startswith(x)


def prose(z):
    """Eine Zeile Fließtext -> (Text mit dem Zeichen davor, stand ein Kästchen davor?). Anders als bei Titeln bleiben Gedankenstrich und Auslassungspunkte am Anfang stehen,
    außer bei Zierstrichen um eine Zwischenüberschrift."""
    raw, n = TICKED.subn("", z["raw"].strip())
    raw = raw.translate(RAW)
    line = unmark(raw)
    mark = raw[:len(raw) - len(line)]            # „|“, „-“ oder „.“ davor ist eher ein Fleck oder Rand als ein Kästchen
    text, lead = unmark(clean(line)), re.match(r"(?:[—–…]|\.{3}) ?(?=[\w\"„“'‚(])", line)
    if lead and not text.isupper() and not re.search(r"[—–]$", line):
        text = lead[0] + text
    sign = DONE if n or z.get("struck") else z.get("mark") or next((SIGNS[c] for c in mark if c in SIGNS), "") or (POINT if re.search(r"[^\W\d_]|[\[\](){}]", mark) else "")
    return f"{sign} {text}" if sign else text, bool(sign)


def columns(lines):
    """Zeilen nach Spalten trennen: Zwischen zwei Spalten bleibt ein Streifen frei."""
    out, right = [], None
    for z in sorted(lines, key=lambda z: z["x"]):
        if right is None or z["x"] > right + 0.015:
            out.append([])
            right = 0
        out[-1].append(z)
        right = max(right, z["x"] + z["w"])
    for a, b in list(zip(out, out[1:])):         # kurze Zwischenüberschriften links vor den eingerückten Quests sind keine Spalte
        if len(a) < len(b) and b[0]["x"] - a[0]["x"] < 0.15 and all(letters(z["t"]) < LONG for z in a + b) \
                and not any(z["y"] < o["y"] + o["h"] and o["y"] < z["y"] + z["h"] for z in a for o in b):
            b[:0] = a
            out = [c for c in out if c is not a]
    return [sorted(c, key=lambda z: z["y"]) for c in out]


def level(a, b):
    """Stehen zwei Zeilen auf gleicher Höhe nebeneinander?"""
    return min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"]) > 0.5 * min(a["h"], b["h"])


def untabbed(lines):
    """Ohne die Reiter des Menüs („INVENTAR  QUESTS  GLOSSAR“): Ganz oben stehen drei oder mehr etwa gleich große Wörter auf einer Linie mit Abstand
    nebeneinander, darunter nirgends. Reiter stehen frei, Kacheln und Spalten fluchten mit dem, was darunter steht."""
    def pieces(z):
        row = sorted((o for o in words if level(o, z)), key=lambda o: o["x"])
        return 1 + sum(b["x"] - a["x"] - a["w"] > 0.04 for a, b in zip(row, row[1:]))
    words = [z for z in lines if letters(z["t"]) >= 2]
    first = min(words, key=lambda z: z["y"], default=None)
    if not first or pieces(first) < 3 or any(pieces(z) > 2 for z in words if not level(z, first)):
        return lines
    tabs, below = [z for z in words if level(z, first)], [z for z in words if not level(z, first)]
    usual = sorted(map(size, tabs))[(len(tabs) - 1) // 2]
    foot = sorted(z["y"] + z["h"] for z in tabs)[len(tabs) // 2]
    equal = [abs(size(z) - usual) <= 0.25 * usual or size(z) < 1.6 * usual and abs(z["y"] + z["h"] - foot) <= 0.1 * usual for z in tabs]
    if sum(equal) < 3 or sum(any(abs(z["x"] - o["x"]) < 0.01 for o in below) for z in tabs) > 1:
        return lines
    return [z for z in lines if not level(z, first) and z["y"] > first["y"]]


def garbled(text):
    """Halb verdeckte Zeile am Rand: „et.a.ncl..-aahv achen..—.E.r“, aber nicht „S.H.I.E.L.D.“"""
    text = re.sub(r"\b(?:[^\W\d_]\.){3,}", "", text)
    return len(re.findall(r"[^\W\d_][.—–-]+(?=[^\W\d_])", text)) >= 5


def parse(lines):
    """-> {"list": [{"title", "by", "group"}], "open": {"title", "by", "text"} oder None, "seq": Übersicht von oben nach unten,
    je Zeile (Nummer der Quest oder Überschrift, folgt lückenlos auf die davor), "low": Unterkante der letzten Zeile, "step": Abstand}"""
    rows = sorted((dict(z, t=t, raw=z["t"]) for z in untabbed(lines) if letters(t := clean(z["t"])) >= 3 and not garbled(t)), key=lambda z: z["y"])
    cols = columns(rows)
    for n in (1, 2):                             # eine Überschrift über beiden Spalten verbindet sie sonst zu einer
        if len(cols) == 1 and len(rows) > n + 2 and all(letters(z["t"]) < LONG for z in rows[:n]):
            split = columns(rows[n:])
            cols = split if len(split) > 1 else cols
    # Kurz, aber unter dem Titel steht „OBJECTIVE“ mit Text darunter oder einem ganzen Satz darüber
    text = [c for c in cols if (n := sum(letters(z["t"]) >= LONG for z in c)) >= 2 or n and any(
        label(z["t"]) and any(letters(o["t"]) >= LONG and (j > i or re.search(r"(?<!\.)[.!?]$", o["t"].rstrip())) for j, o in enumerate(c) if j) for i, z in enumerate(c) if i)]
    if not text:                                 # nur ein Satz, aber die Überschrift darüber steht auch in der Liste daneben
        text = [c for c in cols if any(letters(z["t"]) >= LONG for z in c[1:3]) and letters(c[0]["t"]) < LONG
                and any(same(c[0]["t"], z["t"]) for o in cols if o is not c for z in o)]
    rest = [c for c in cols if c not in text]
    page = max(text, key=lambda c: sum(letters(z["t"]) for z in c), default=None)
    names = max(rest, key=len, default=[])
    if page and len(names) < 2:                  # neben einer geöffneten Quest ist eine einzelne Zeile keine Liste
        names = []
    page = opened(page) if page else None
    return {**overview(names, page["title"] if page else ""), "open": page}


def size(z):
    """Schriftgröße aus der Höhe der Zeile: „Lager“ reicht unter die Grundlinie, „LEE“ nicht,
    und die Punkte auf „Ä“ ragen über alles hinaus."""
    up, down = re.search(r"[A-ZÄÖÜbdfhkltßäöü\d]", z["t"]), re.search(r"[gjpqy]", z["t"])
    return z["h"] / ((1 if up and down else 0.78 if up or down else 0.55) * (1.2 if re.search("[ÄÖÜ]", z["t"]) else 1))


def column(lines):
    """Linker Rand, an dem die meisten Zeilen beginnen -> (x, Zahl der Zeilen)"""
    return max(((z["x"], sum(abs(o["x"] - z["x"]) < 0.008 for o in lines)) for z in lines), key=lambda c: c[1], default=(0, 0))


def aligned(lines):
    """Beginnt erst das zweite Wort dort, wo alle anderen Zeilen anfangen, ist das erste ein falsch gelesenes Symbol."""
    x, n = column(lines)
    return [z["rest"] if n >= 3 and z["x"] < x - 0.015 and abs(z.get("rest", z)["x"] - x) < 0.008 else z for z in lines]


def whole(lines):
    """Stücke derselben Zeile zusammensetzen: Leuchtet sie gerade auf, liest Windows sie in Teilen („BES“, „I EN VON KHORINIS“)."""
    out = []
    for z in lines:
        o = out[-1] if out else None
        if o and min(o["y"] + o["h"], z["y"] + z["h"]) - max(o["y"], z["y"]) > 0.6 * min(o["h"], z["h"]):
            a, b = sorted((o, z), key=lambda k: k["x"])
            if 0 <= b["x"] - a["x"] - a["w"] < 1.2 * max(a["h"], b["h"]):          # weiter weg steht ein „NEU“ oder eine Entfernung
                y = min(a["y"], b["y"])
                out[-1] = {**a, "t": f"{a['t']} {b['t']}", "y": y, "w": b["x"] + b["w"] - a["x"], "h": max(a["y"] + a["h"], b["y"] + b["h"]) - y}
                continue
        out.append(z)
    return out


# Gruppe oder Reiter mit dem, was fertig ist
FINISHED = re.compile(r"(?:completed|finished|closed|abgeschlossene?|erledigte?|beendete?)(?: (?:quests?|aufgaben|missionen))?", re.I)


# Zwischenüberschrift dem Wort nach, auch wenn sie aussieht wie eine Quest
SECTION = re.compile(r"(?:(?:main|side|optional|active|current|available|completed|finished|failed|daily|weekly|story|world|faction|guild|companion|misc|"
                     r"miscellaneous|aktive|aktuelle|offene|verfügbare|abgeschlossene|erledigte|fehlgeschlagene|gescheiterte|tägliche|optionale|sonstige|"
                     r"tracked|missed|verpasste|primary|secondary|inactive|verfolgte|laufende|inaktive|beendete) )?"
                     r"(?:quests|missions|tasks|(?:haupt|neben)?(?:quests|aufträge|aufgaben|missionen))|(?:main|side) (?:quest|mission)|"
                     r"(?:haupt|neben)(?:quest|mission)|main|side|active|aktiv|"
                     r"(?:new|other|neue|weitere) quests", re.I)        # „Neue Aufgaben“ kann auch eine Quest sein


# Überschrift mit der Zahl ihrer Quests, vielleicht auch ihrem Stand: „MAIN QUESTS — 4 (Inactive)“. Eine Null liest Windows oft als o
COUNT = re.compile(r"(.*?[^\W\d_]{2})(?:\W*\((\d{1,3})\)|:? ?[—–-]? ?(?:(\d{1,3})|([\doOIl]{1,3}) ?\([^()]{3,20}\)))")
EVERY = re.compile(r"(?:all|alle)(?: (?:quests|missions|tasks|aufgaben|missionen|aufträge))?", re.I)        # Filter über der Liste, keine Gruppe
TRACKED = re.compile(r"(?:tracked|verfolgte) (?:quest|mission|aufgabe)", re.I)
# Hinweis in einer leeren Gruppe
NONE = re.compile(r"(?:you )?(?:currently )?(?:don.?t|do not) have any .*(?:quests|missions|tasks)\W*|no (?:(?:active|current|open|available|unfinished|completed|finished|failed|missed|tracked|inactive|optional|daily|side|main) )*(?:quests|missions|tasks)"
                  r"(?: available| found| yet)?\W*|(?:(?:du hast|es gibt|aktuell|derzeit|zurzeit|momentan|gerade) )*keine (?:(?:aktiven?|offenen?|laufenden?|verfügbaren?|"
                  r"aktuellen?|unerledigten?|abgeschlossenen?|neuen?|weiteren?|erledigten?|beendeten?|verfolgten?|verpassten?|fehlgeschlagenen?|"
                  r"gescheiterten?|inaktiven?|täglichen?|optionalen?) )*(?:(?:haupt|neben)?(?:quests|aufgaben|missionen|aufträge))"
                  r"(?: vorhanden| verfügbar)?\W*", re.I)


def counted(text):
    """(Überschrift ohne Symbole davor, Zahl ihrer Quests) oder None. Zahl und bekanntes Wort zusammen: Das ist keine Quest."""
    m = COUNT.fullmatch(text)
    words = m[1].split() if m else []
    for n in range(min(4, len(words))):          # davor stehen Pfeil und Symbol, als kurze Wörter gelesen
        name = " ".join(words[n:])
        if (SECTION.fullmatch(name) or FINISHED.fullmatch(name)) and not re.search(r"(?:quest|mission)$", name, re.I):
            return name, int((m[2] or m[3] or m[4]).translate(str.maketrans("oOIl", "0011")))
        if letters(words[n]) > 2:
            return None
    return None


def rows_of(lines):
    """Wie roles(), aber mit sicheren Überschriften: Trägt eine die Zahl ihrer Quests, gelten daneben auch die übrigen bekannten Wörter."""
    sure = [counted(z["t"]) for z in lines]
    if not any(sure):
        kinds = roles(lines)
        return givers(lines, lone(lines, ["" if NONE.fullmatch(z["t"]) else k for z, k in zip(lines, kinds)]))
    heads = [s or (section(z) or TRACKED.fullmatch(heading(z["t"]))) and (heading(z["t"]), None) for s, z in zip(sure, lines)]
    empty, kinds = False, []
    for z, head in zip(lines, heads):            # unter „— 0“ steht höchstens ein Hinweis, bis zur nächsten Zeile mit einer Zahl
        empty = head[1] == 0 if head else empty and not COUNT.fullmatch(z["t"])
        kinds.append("head" if head else "" if empty or NONE.fullmatch(z["t"]) else None)
    rest = [z for z, k in zip(lines, kinds) if k is None]
    found = iter(givers(rest, roles(rest)))
    return [next(found) if k is None else k for k in kinds]


def like_title(z, titles):
    """Steht die Zeile am selben Rand und in derselben Größe wie die Titel der Quests?"""
    left, tall = column(titles)[0], sorted(map(size, titles))[len(titles) // 2]
    return abs(z["x"] - left) < 0.008 and 0.8 < size(z) / tall < 1.2


def lone(lines, kinds):
    """Hat nur eine Quest keinen Auftraggeber, sieht sie aus wie eine Überschrift. Echte sind größer oder stehen woanders."""
    titles = [z for z, k in zip(lines, kinds) if k == "quest"]
    heads = [z for z, k in zip(lines, kinds) if k == "head"]
    if len(titles) < 3 or len(heads) < 2:
        return kinds
    plain = [like_title(z, titles) and not any(p.fullmatch(heading(z["t"])) for p in (SECTION, FINISHED)) for z in lines]
    if all(p for p, k in zip(plain, kinds) if k == "head"):         # hier sehen alle Überschriften so aus
        return kinds
    return ["quest" if k == "head" and p else k for k, p in zip(kinds, plain)]


def givers(lines, kinds):
    """Hat nur eine Quest ihren Auftraggeber darunter, sieht er aus wie eine Quest: Er steht aber viel dichter und ist kleiner."""
    rows = [z for z, k in zip(lines, kinds) if k == "quest"]
    tall = sorted(map(size, rows))[-1 - len(rows) // 4] if rows else 0
    titles = [z["y"] for z in rows if size(z) >= 0.9 * tall]
    gaps = sorted(b - a for a, b in zip(titles, titles[1:]))
    if len(gaps) < 2:
        return kinds
    pitch = gaps[len(gaps) // 2]                 # von Titel zu Titel
    return kinds[:1] + ["by" if k == n == "quest" and b["y"] - a["y"] < 0.5 * pitch and (size(b) < 0.9 * size(a) or a["t"].isupper() and not b["t"].isupper()) else n
                        for a, b, k, n in zip(lines, lines[1:], kinds, kinds[1:])]


def named(text):
    """Name einer Gruppe ohne Symbole, Zahl und Stand."""
    return (counted(text) or (heading(text),))[0]


def section(z):
    return bool(SECTION.fullmatch(heading(z["t"])) or FINISHED.fullmatch(heading(z["t"])))


def centred(lines, title):
    """Rechtsbündige Liste neben der geöffneten Quest title, in der nur die Zeile in der Mitte größer ist: Die Größe sagt dort nichts.
    Auftraggeber stehen dicht unter ihrer Quest oder sind alle kleiner als die Titel."""
    rows = [z for z in lines if not section(z)]
    if len(rows) < 2 or not title or not any(same(z["t"], title) for z in rows):
        return False
    ends, sizes = [z["x"] + z["w"] for z in rows], sorted(map(size, rows))
    if max(ends) - min(ends) >= 0.008 or max(z["x"] for z in rows) - min(z["x"] for z in rows) <= 0.01 or sizes[-2] >= 1.15 * sizes[0]:
        return False
    return sizes[-1] < 1.3 * sizes[0] or all(b["y"] + b["h"] / 2 - a["y"] - a["h"] / 2 >= 1.7 * sizes[-1] for a, b in zip(rows, rows[1:]) if sizes[-1] in (size(a), size(b)))


def greyed(views):
    """Erledigte Quests stehen ausgegraut am Ende derselben Liste -> {id: erledigt?}, nur soweit es sicher ist.
    views: je Bild [(id, angewählt?, Helligkeit)]. Die angewählte Zeile ist heller als sonst, auch wenn sie erledigt ist. Sicher ist es deshalb erst bei einer,
    die angewählt dunkler ist als andere und sonst weniger als halb so hell. So dunkel sind dann auch die übrigen Erledigten."""
    picked, plain = set(), {}
    for view in views:
        for i, chosen, ink in view:
            top = max((o for j, _, o in view if j != i), default=0)
            if chosen and ink < 0.75 * top:
                picked.add(i)
            elif not chosen:
                plain.setdefault(i, []).append((ink, ink < 0.5 * top))
    usual = {i: sorted(ink for ink, _ in seen)[len(seen) // 2] for i, seen in plain.items()}
    level = max((usual[i] for i in picked if i in plain and all(low for _, low in plain[i])), default=0)
    out = {i: ink <= 1.25 * level for i, ink in usual.items() if level and not 1.25 * level < ink < 1.6 * level}
    known = [[out[i] for i, _, _ in view if i in out] for view in views]
    return out if all(k == sorted(k) for k in known) else {}


def nested(lines):
    """Steht in der Liste auch eine Quest mit ihren Aufgaben? -> (Zeile ihres Titels, Zeile nach der letzten Aufgabe) oder None. Die Aufgaben haben ein Zeichen davor,
    stehen lückenlos an einem anderen Rand als die übrigen Quests, und die haben keins."""
    marks = [i for i, z in enumerate(lines) if z.get("mark")]
    if not marks:
        return None
    def beside(z):
        return abs(z["x"] - lines[marks[0]]["x"]) < 0.012
    top, end = marks[0], marks[0] + 1
    while top and beside(lines[top - 1]):        # nicht jedes Zeichen ist zu erkennen
        top -= 1
    while end < len(lines) and beside(lines[end]):
        end += 1
    rest = lines[:max(0, top - 1)] + lines[end:]
    left, n = column(rest)
    if not top or any(abs(lines[i]["x"] - left) >= 0.008 for i in marks if i >= end) or n < 2 or any(abs(z["x"] - left) < 0.008 for z in lines[top - 1:end]):
        return None
    return top - 1, end


def overview(lines, title=""):
    lines = [z for z in whole(aligned(lines)) if not EVERY.fullmatch(heading(z["t"]))]
    usual = sorted(size(z) for z in lines)[len(lines) // 2] if lines else 0
    if len(lines) > 3 and lines[0]["y"] < 0.01 and size(lines[0]) < 0.75 * usual:      # oben angeschnitten
        lines = lines[1:]
    lines = uncut(uncut(lines, 1), -1)
    even, box, tasks = centred(lines, title), nested(lines), ""
    if box and not even:
        tasks = "\n".join(f"{z.get('mark') or POINT} {z['t']}" for z in lines[box[0] + 1:box[1]])
        lines = lines[:box[0] + 1] + lines[box[1]:]
        kinds = rows_of(lines[:box[0]] + lines[box[0] + 1:])
        kinds.insert(box[0], "quest")
    else:
        kinds = ["head" if section(z) else "quest" for z in lines] if even else rows_of(lines)
    out, seq, marks, group = [], [], [], ""
    for i, (z, kind) in enumerate(zip(lines, kinds)):
        if kind == "head":
            group = named(z["t"])[:MAX_TITLE]
        elif kind == "quest":
            by = lines[i + 1]["t"] if kinds[i + 1:i + 2] == ["by"] else ""
            out.append({"title": z["t"][:MAX_TITLE * 2], "by": by[:MAX_TITLE], "group": group})
            if tasks and i == box[0]:
                out[-1]["tasks"] = tasks
        else:
            continue
        seq.append(group if kind == "head" else len(out) - 1)
        marks.append(z["y"] + z["h"] / 2)
    # Ist eine Zeile nicht lesbar, bleibt eine Lücke: Dann weiß niemand, was dort steht
    steps = sorted(b - a for a, b, s, t in zip(marks, marks[1:], seq, seq[1:]) if isinstance(s, int) and isinstance(t, int))
    step = steps[(len(steps) - 1) // 2] if len(steps) > 1 else 0
    titles = [z for z, k in zip(lines, kinds) if k == "quest"]
    return {"list": out, "inks": [(same(z["t"], title), z.get("ink") or 0) for z in titles] if even else [], "unsure": {named(z["t"])[:MAX_TITLE] for z, k in zip(lines, kinds) if k == "head" and titles and like_title(z, titles)},
            "seq": [(s, i > 0 and m - marks[i - 1] <= 1.5 * step) for i, (s, m) in enumerate(zip(seq, marks))],
            "low": marks[-1] if marks else 0, "step": step,
            "left": sorted(z["x"] + z["w"] * even for z, k in zip(lines, kinds) if k == "quest")[len(out) // 2] if out else 0}


def uncut(lines, step):
    """Beim Scrollen schneidet das Spiel die erste und letzte Zeile ab, auch mitten im Bild. Sie ist dann niedriger als alle anderen und nicht zu
    lesen, manchmal in mehreren Stücken nebeneinander. step: 1 = oben, -1 = unten."""
    def level(edge):
        return [z for z in lines if min(z["y"] + z["h"], edge["y"] + edge["h"]) - max(z["y"], edge["y"]) > 0.5 * min(z["h"], edge["h"])]
    if not lines:
        return lines
    edge, far = level(lines[0]), level(lines[-1])
    if step == -1:
        edge, far = far, edge
    whole = [z for z in lines if z not in edge and z not in far]                # die am anderen Ende kann auch angeschnitten sein
    if len(whole) < 2 or min(z["x"] for z in edge) < min(z["x"] for z in whole) - 0.008:       # eine Überschrift über eingerückten Quests
        return lines
    low = [min(z["h"] for z in whole), min(map(size, whole))]      # beides: „Ring“ in Kapitälchen hat keine Unterlänge und wirkt dadurch kleiner
    return lines if any(z["h"] >= 0.85 * low[0] or size(z) >= 0.85 * low[1] for z in edge) else [z for z in lines if z not in edge]


def roles(lines):
    """Was jede Zeile der Übersicht ist: "head" (Überschrift einer Gruppe), "quest", "by" (Zeile zur Quest darüber) oder ""."""
    if not lines:
        return []
    hs = sorted(size(z) for z in lines)
    small = hs[len(hs) // 5]
    big = [h for h in hs if h >= 1.3 * small]
    edge = column(lines)[0] - 0.02               # etwa gleich groß, aber weiter links: Überschriften über eingerückten Quests
    left = [z["x"] < edge for z in lines]
    if 0 < sum(left) < len(lines) / 2 and not any(a and b for a, b in zip(left, left[1:])):
        mid = [sorted(size(z) for z, l in zip(lines, left) if l == side)[sum(l == side for l in left) // 2] for side in (True, False)]
        if mid[0] < 1.45 * mid[1]:
            return ["head" if l else "quest" for l in left]
    if not big:                                  # alles gleich groß: jede Zeile ist eine Quest
        return ["quest"] * len(lines)
    edge = (small + big[len(big) // 2]) / 2
    tall = [size(z) >= edge for z in lines]
    if tall.count(False) > 2 * tall.count(True):       # wenige große Zeilen sind Überschriften, die kleinen die Quests
        return ["head" if t else "quest" for t in tall]
    out = []
    for i, t in enumerate(tall):
        if not t:
            out.append("by" if i and tall[i - 1] else "")
        elif i + 1 < len(lines):                 # große Zeile ohne kleine darunter: Überschrift einer Gruppe
            out.append("head" if tall[i + 1] else "quest")
        else:                                    # ganz unten, die kleine Zeile ist abgeschnitten
            out.append("quest" if "quest" in out else "")
    return out


def wrapped(before, z, left, wide):
    """Zweite Zeile einer durchgestrichenen Aufgabe: ohne eigenes Zeichen, die darüber reicht bis fast an den Rand."""
    return bool(before and before.get("struck") and z.get("struck") and not z.get("mark")
                and before["x"] + before["w"] - left >= 0.6 * wide and z["y"] - before["y"] <= 1.8 * max(size(before), size(z)))


LABEL = re.compile(r"(?:current |quest )?(?:objectives?|tasks?|goals?|rewards?|requirements?|locations?|description|details)|"
                   r"(?:aktuelle )?(?:aufgaben?|ziele?|belohnung(?:en)?|voraussetzung(?:en)?|orte?|beschreibung)", re.I)


def label(text):
    """Beschriftung über einem Abschnitt. Nur bekannte Wörter: „DIEGO“ oder „OLD CAMP“ unter dem Titel ist der Auftraggeber."""
    return text[:1].isupper() and bool(LABEL.fullmatch(text.strip(" :")) or LABEL.fullmatch(text.strip(":").replace(" ", "")))        # auch gesperrt: „OBJ ECTIVES“


def opened(lines):
    end = next((i for i in range(max(2, len(lines) - 5), len(lines)) if BUTTONS.fullmatch(lines[i]["t"])
                and all(BUTTONS.fullmatch(z["t"]) or len(z["t"]) <= 6 for z in lines[i:])), len(lines))       # dazwischen steht vielleicht noch eine Taste
    while 2 < end < len(lines) and len(lines[end - 1]["t"]) <= 6 and abs(lines[end - 1]["y"] - lines[end]["y"]) < lines[end]["h"]:       # oder davor
        end -= 1
    lines = lines[:end]
    first = next(i for i, z in enumerate(lines) if letters(z["t"]) >= LONG)
    usual = sorted(z["h"] for z in lines[first:])[(len(lines) - first) // 2]
    head = lines[:first]
    top = max(range(len(head)), key=lambda i: head[i]["h"], default=None)
    if top is None and lines[0]["h"] >= 1.25 * usual:      # sehr lange Überschrift
        top, first, head = 0, 1, lines[:1]
    if top is not None:                          # eine Beschriftung wie „OBJECTIVE“ gehört schon zum Text, nicht zum Auftraggeber
        first = next((i for i in range(top + 1, first) if label(lines[i]["t"])), first)
        head = lines[:first]
    # Beschriftung ohne Text darunter, etwa über Bildern: „REWARDS“, dann „OBJECTIVE“
    lines = lines[:first] + [z for z, after in zip(lines[first:], lines[first + 1:] + [None]) if not (
        after and label(z["t"]) and label(after["t"]) and after["y"] - z["y"] > 2.5 * z["h"])]
    body, pitch = [], sorted(b["y"] - a["y"] for a, b in zip(lines[first:], lines[first + 1:]))
    step = pitch[(len(pitch) - 1) // 2] if pitch else 1
    left = min(z["x"] for z in lines[first:])
    wide = max(z["x"] + z["w"] for z in lines[first:]) - left
    after = False                                # stand darüber eine Zwischenüberschrift?
    for i, z in enumerate(lines[first:], first):
        text, box = prose(z)
        if label(text) and LABEL.fullmatch(text.replace(" ", "")):
            text = text.replace(" ", "")
        last = lines[i - 1] if i > first else None
        if wrapped(last, z, left, wide):
            text, box = bare(text), False
        elif last and last.get("struck"):        # darunter geht es nicht durchgestrichen weiter
            after = True
        alone = bool(stated(text)) or label(text) or letters(text) < LONG and text.isupper() and not (body and body[-1].isupper())
        # Das nächste Wort hätte noch gut in die Zeile gepasst: Der Umbruch ist gewollt
        ended = re.match(r"[A-ZÄÖÜ][^\W\d_]{3,}: \w+(?: \w+)?$", text) or last and last["w"] + z["w"] * len(z["t"].split()[0]) / len(z["t"]) < 0.7 * wide
        apart = "\n\n" if z["y"] - lines[i - 1]["y"] > 1.35 * step else "\n" if box or alone or after or ended else " "      # eigene Zeile
        body.append(apart + text if body else text)
        after = alone
    return {"title": head[top]["t"][:MAX_TITLE * 2] if head else "",
            "by": " · ".join(z["t"] for z in head[top + 1:])[:MAX_TITLE] if head else "",
            "text": states("".join(body))[:MAX_BODY]}


def detail(lines, quests):
    """Neben der Liste zeigen viele Spiele die angewählte Quest: Überschrift wie in der Liste, darunter ihr Text -> wie "open" oder None"""
    rows = sorted((dict(z, t=t, raw=z["t"]) for z in (z["rest"] if z.get("box") else z for z in lines)
                   if letters(t := clean(z["t"])) >= 3 and not garbled(t)), key=lambda z: z["y"])
    top = next((i for i, z in enumerate(rows) if any(same(q["title"], z["t"]) for q in quests)), None)
    if top is None:
        return None
    head = rows[top]
    body = [z for z in rows[top + 1:] if -0.03 < z["x"] - head["x"] < 0.2 and z["y"] > head["y"] + 0.5 * head["h"]]
    wide, out = max((z["x"] + z["w"] for z in body), default=0) - head["x"], ""
    for before, z in zip([None] + body, body):
        text, box = prose(z)
        if wrapped(before, z, head["x"], wide):
            text, box = bare(text), False
        elif before and before.get("struck"):
            box = True
        if not before:                           # Zeile mit Angaben zur Quest: „Haupt | Ort | Kapitel“
            text = re.sub(r" [I|l/\\] ", " · ", text)
        gap = z["y"] - before["y"] if before else 0
        goes_on = before and not box and not (HEADING.fullmatch(text) and text[:1].isupper() and text[-1] != ".") and gap <= 1.8 * max(size(before), size(z)) and before["x"] + before["w"] - head["x"] >= 0.6 * wide
        out += (" " if goes_on else "\n" if out else "") + text
    return {"title": head["t"][:MAX_TITLE * 2], "by": "", "text": states(out)[:MAX_BODY], "beside": True} if letters(out) >= 8 else None


def key(title):
    return re.sub(r"[\W_]", "", title.casefold())


def alike(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def h_or_u(a, b):
    """Unterscheiden sich zwei Titel nur darin, ob ein H als U gelesen wurde?"""
    a, b = key(a), key(b)
    return a != b and a.replace("h", "u") == b.replace("h", "u")


def numbered(a, b):
    """Dieselben Zahlen? „Lieferung 1“ und „Lieferung 2“, „Prüfung I“ und „Prüfung II“ sind zwei Quests."""
    return all(re.findall(p, a) == re.findall(p, b) for p in (r"\d+", r"\b[IVX]+\b"))


def same(a, b):
    """Zwei Lesungen desselben Titels? Lieber eine Quest doppelt als zwei verschiedene in einer."""
    if key(a) == key(b) or h_or_u(a, b):
        return True
    if not numbered(a, b):
        return False
    x, y = ([w for w in map(key, t.split()) if w] for t in (a, b))
    if len(x) == len(y) and any(alike(v, w) < SAME_WORD for v, w in zip(x, y)):
        return False
    return alike(key(a), key(b)) >= (SAME if len(x) == len(y) else SAME_TEXT)


def cut_front(a, b):
    """Ist der eine Titel der andere, nur vorn mit einem Symbol davor oder davon verdeckt?"""
    a, b = sorted((key(a), key(b)), key=len)
    return len(a) >= 8 and b.endswith(a) and len(b) - len(a) <= 5


def misread(old, new):
    """Derselbe Text, nur einzelne Buchstaben anders gelesen?"""
    a, b = key(old), key(new)
    if re.findall(r"\d+", old) != re.findall(r"\d+", new) or alike(a, b) < 0.92:
        return False
    return all(max(i1 - i0, j1 - j0) <= 2 for op, i0, i1, j0, j1 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes() if op != "equal")


def clean_score(text):
    """Wie score, ein Leerzeichen vor dem Apostroph („King 's“) zählt nicht als weiteres Wort."""
    return score(re.sub(r" (?=['’]\w)", "", text))


def tidier(old, new):
    """Gleich gut gelesen: nur überzählige Leerzeichen weg („King 's“) oder Umbrüche dazu. So kippt der Text nie hin und her."""
    def gaps(text):                              # {Zeichen davor: Zahl der Umbrüche}
        out, n = {}, 0
        for part in re.split(r"(\s+)", text.strip()):
            if part.isspace():
                out[n] = part.count("\n")
            n += len("".join(part.split()))
        return out
    a, b = gaps(old), gaps(new)
    return "".join(old.split()) == "".join(new.split()) and set(b) <= set(a) and all(b.get(n, 0) >= breaks for n, breaks in a.items() if breaks)


def grown(old, page):
    """Text einer Quest nach einer weiteren Lesung."""
    if not old:
        return page["text"]
    new = rescued(old, page["text"])
    return states(signs(longer(bare(unmark(old)), dict(page, text=bare(new))), new, old))


def rescued(old, new):
    """Durchgestrichen fehlt dem „e“ der Querbalken („dom Wächtor“): Stand die Aufgabe vorher schon da, gelten ihre alten Wörter. Nur, wenn sonst
    jeder Buchstabe gleich ist: „northern beacon“ darf nie zu „southern beacon“ werden."""
    fold = lambda t: key(t).translate(str.maketrans("cosg", "eeee"))
    before, lines = {key(z): z for z in bare(unmark(old)).split("\n")}, new.split("\n")
    here = {key(bare(z)) for z in lines}
    for i, line in enumerate(lines):
        if line[:2] == DONE + " " and key(bare(line)) not in before:
            like = [z for k, z in before.items() if k not in here and fold(z) == fold(line)]
            if len(like) == 1:
                lines[i] = f"{DONE} {like[0]}"
    return "\n".join(lines)


def cleaner(old, new):
    """Zweimal derselbe Text: die sauberere Lesung"""
    gain = clean_score(new) - clean_score(old)
    return new if gain > 0 or gain == 0 and tidier(old, new) else old


def longer(old, page):
    new, top = page["text"], bool(page["title"])
    if misread(old, new):
        return cleaner(old, new)
    if page.get("beside"):                       # die Überschrift bleibt dort stehen, auch wenn der Text darunter gescrollt ist
        top = alike(old[:40], new[:40]) > 0.8
    (lead, _, below), (first, _, rest) = old.partition("\n\n"), new.partition("\n\n")
    if top and below and rest and alike(key(lead), key(first)) > SAME_TEXT and (joined := extend(below, rest, False, 14)):
        text = f"{lead}\n\n{joined}"[:MAX_BODY]  # Titel und Kurztext bleiben stehen, nur der Text darunter scrollt
        return cleaner(old, text) if misread(old, text) else text
    text = extend(old, new, top)
    if text is None:                             # neuer Text, außer es ist nur ein Bruchstück
        text = old if page.get("beside") and len(new) < 0.5 * len(old) else new
    return text


def news(old, new):
    """Steht im neuen Text etwas anderes, nicht nur ein Lesefehler?"""
    return alike(bare(old).split(), bare(new).split()) < SAME_TEXT


def extend(old, new, top, cut=3):
    """Zweite Lesung eines langen Textes, der im Spiel weitergeblättert wurde, an die erste anschließen -> Text oder None,
    wenn keiner den anderen fortsetzt oder enthält. top: Die neue Lesung zeigt den Anfang (ihre Überschrift war zu sehen).
    cut: So viele Wörter vorn dürfen unlesbar sein, bei einer oben angeschnittenen Zeile sind es mehr."""
    a, b = (list(re.finditer(r"\S+", t)) for t in (old, new))
    hits = [m for m in difflib.SequenceMatcher(None, [w[0] for w in a], [w[0] for w in b], autojunk=False).get_matching_blocks() if m.size >= 3]
    if not hits:
        return None
    m, n = hits[0], hits[-1]
    # Eine gemeinsame Floskel mitten im Text reicht nicht: Die Überschneidung liegt an den Enden und ist fast lückenlos
    total, span = sum(h.size for h in hits), max(n.a + n.size - m.a, n.b + n.size - m.b)
    if total < 6 or total < 0.6 * span or min(m.a, m.b) > (cut if m.a > m.b else 3) or min(len(a) - n.a - n.size, len(b) - n.b - n.size) > 3:
        return None
    if m.a > 3 and m.b > 3 and re.fullmatch(r"[„\"»]?[A-ZÄÖÜ].*[.!?…][“\"«]?\s*", new[:b[m.b].start()], re.S):       # ein ganzer Satz ist keine angeschnittene Zeile
        return None
    head = old[:a[m.a].start()] if not top and m.b <= cut and m.a > m.b else new[:b[m.b].start()]
    i, j = n.a + n.size, n.b + n.size
    more = len(b) - j <= 3 and len(a) - i > len(b) - j
    tail = old[a[i - 1].end():] if more else new[b[j - 1].end():]
    text = (head + new[b[m.b].start():b[j - 1].end()] + tail)[:MAX_BODY]
    return old if text.split() == old.split() else text          # gleiche Wörter: die Absätze von vorher behalten


def home(quests, page, picked=None):
    """Quest, zu der ein gelesener Text ohne Überschrift gehört: Er schließt an ihren an, oder sie ist angetippt und noch leer."""
    first = sorted(quests, key=lambda q: q["id"] != picked)
    return next((q for q in first if q["text"] and extend(bare(q["text"]), bare(page["text"]), False) is not None), None) \
        or next((q for q in first[:1] if q["id"] == picked and not q["text"]), None)


def start():
    """Ein Einlesen aus mehreren Bildern: was dabei schon zu sehen war."""
    return {"pics": 0, "seen": {}, "names": {}, "new": set(), "views": [], "missing": set(), "changed": 0, "low": 0, "form": None, "heads": {}, "open": set(), "inks": []}


def belongs(quests, found, trip):
    """Zeigt ein weiteres Bild noch dasselbe Tagebuch? Ist es zu, liegt im Rahmen das Spiel mit seinen Anzeigen."""
    if any(same(q["title"], f["title"]) for q in quests if q["id"] in trip["seen"] for f in found["list"]):
        return True
    form = trip["form"]                          # weit gescrollt oder anderer Reiter, aber Zeilenabstand und Einrückung sind gleich
    if form and found["step"] and len(found["list"]) >= 4 and abs(found["left"] - form[0]) < 0.01 and abs(found["step"] / form[1] - 1) < 0.08:
        return True
    page = found["open"]
    return bool(page and page["title"] and not found["list"] and any(same(q["title"], page["title"]) for q in quests))


def settle(quests, found, trip):
    """Überschriften mit dem abgleichen, was schon bekannt ist. Eine bekannte Quest bleibt eine, auch wenn die Zeile darunter
    diesmal fehlt und sie wie eine Überschrift aussieht. Ist sie erst bei diesem Einlesen dazugekommen, entscheidet die Mehrheit der Bilder."""
    votes = trip["heads"]                        # je Zeile: so viel öfter Überschrift als Quest
    for s, vote in [(key(s), 1) for s, _ in found.get("seq", []) if isinstance(s, str) and s not in found.get("unsure", ())] + [(key(f["title"]), -1) for f in found["list"]]:
        votes[s] = votes.get(s, 0) + vote
    quests[:] = [q for q in quests if q["id"] not in trip["new"] or q["text"] or q["by"] or q["done"]
                 or votes.get(key(q["title"]), 0) <= 0]
    groups = {q["group"] for q in quests} - {""}
    names = {s: next((g for g in groups if same(g, s)), s) for s, _ in found.get("seq", []) if isinstance(s, str)}
    if names:
        found = {**found, "list": [dict(f, group=names.get(f["group"], f["group"])) for f in found["list"]],
                 "seq": [(names.get(s, s), j) for s, j in found["seq"]]}
    titles = [q["title"] for q in quests if (q.get("listed") or q["by"] or q.get("done")) and q["title"] not in groups]
    heads = [s for s, _ in found.get("seq", []) if isinstance(s, str)]
    known = {s: s for s in heads if any(same(t, s) for t in titles)}
    # Der Mauszeiger macht eine Zeile größer und schlechter lesbar: Sieht die Überschrift fast so aus wie eine Quest, die hier fehlt, ist sie es
    for t in titles:
        if not any(same(t, s) for s in heads + [f["title"] for f in found["list"]]):
            known.update({s: t for s in heads if s not in known and numbered(s, t) and len(key(t)) >= 8 and alike(key(s), key(t)) >= 0.85})
    if not known:
        return found
    out, seq, group = [], [], ""
    for s, joined in found["seq"]:
        if isinstance(s, str) and s not in known:
            group = s
            seq.append((s, joined))
            continue
        out.append({"title": known[s], "by": "", "group": group} if isinstance(s, str) else dict(found["list"][s], group=group))
        seq.append((len(out) - 1, joined))
    return {**found, "list": out, "seq": seq}


def merge(quests, found, now, picked=None, trip=None):
    """Gelesenes in die Liste eintragen -> (neue, geänderte). picked: am Tablet angetippte Quest, falls das Bild keinen Titel hat."""
    new, changed, used = 0, 0, []
    trip = start() if trip is None else trip
    trip["pics"] += 1
    found = settle(quests, found, trip)
    groups = {q["group"] for q in quests}

    def find(title):                             # zwei Zeilen derselben Übersicht sind nie dieselbe Quest
        hits = [q for q in quests if (same(q["title"], title) or cut_front(q["title"], title)) and (key(q["title"]) == key(title) or q["id"] not in used)]
        return max(hits, key=lambda q: alike(key(q["title"]), key(title)), default=None)

    def add(at=None, **q):
        nonlocal new
        if len(quests) >= MAX_QUESTS:
            return None
        q = {"id": max([now] + [o["id"] + 1 for o in quests]), "by": "", "group": "", "text": "", "done": False, **q}
        quests.insert(len(quests) if at is None else at, q)
        trip["new"].add(q["id"])
        new += 1
        return q
    heads = {key(s) for s, _ in found.get("seq", []) if isinstance(s, str)}
    quests[:] = [q for q in quests if key(q["title"]) not in heads or q.get("listed") and q["title"] not in groups or q["by"] or q.get("done")
                 or q["text"] or q.get("at") or q.get("hints")]          # Überschrift, früher als Quest gelesen
    rows = []
    for f, below in zip(found["list"], [f["title"] for f in found["list"][1:]] + [""]):
        q, closed = find(f["title"]), bool(FINISHED.fullmatch(f["group"]))
        if q and closed and q["id"] in trip["open"]:       # wiederholbar: Sie steht auch noch offen im Tagebuch
            rows.append(q)
            continue
        if not q:                                # an die Stelle, an der sie im Tagebuch steht
            q = add(quests.index(rows[-1]) + 1 if rows else None, title=f["title"], by=f["by"], group=f["group"] or (rows[-1]["group"] if rows else ""))
            if not q:
                break
        else:
            old = "" if found.get("inks") and below and same(q["by"], below) else q["by"]        # die Quest darunter war kein Auftraggeber
            by = "" if any(o is not q and o.get("listed") and same(o["title"], f["by"]) for o in quests) else f["by"]        # Bild ohne die geöffnete Quest
            q["by"], q["group"] = by or old, f["group"] or q["group"]
        q["listed"] = True
        if f.get("tasks") and (q.get("inner") or not q["text"]):       # ihre Aufgaben stehen gleich in der Liste
            q["text"], q["inner"] = grown(q["text"], {"title": f["title"], "text": f["tasks"]}), True
        if closed:                               # steht unter „Abgeschlossen“: einmal abhaken, danach gilt, was der Spieler daraus macht
            if not q.get("closed") and not q["done"]:
                q["done"] = q["gone"] = True
            q["closed"] = True
        elif not FINISHED.fullmatch(q["group"]):
            q.pop("closed", None)
            if not q.get("grey") and q.pop("gone", None):              # doch noch da
                q["done"] = False
        if f["group"] and not closed:
            trip["open"].add(q["id"])
        rows.append(q)
        used.append(q["id"])
        trip["seen"][q["id"]] = trip["seen"].get(q["id"], 0) + 1
        trip["names"].setdefault(q["id"], []).append(f["title"])
    inks = found.get("inks") or []
    if rows and len(rows) == len(inks) and all(ink for _, ink in inks):
        trip["inks"].append([(q["id"], *ink) for q, ink in zip(rows, inks)])
    if rows:
        trip["views"].append([(rows[s]["id"] if isinstance(s, int) else None, joined) for s, joined in found.get("seq", [])
                              if isinstance(s, str) or s < len(rows)])
        trip["form"] = trip["form"] or (found["left"], found["step"]) if found.get("step") else trip["form"]
        trip["missing"].update(missing(quests, rows, found, trip["low"], groups))
        trip["low"] = max(trip["low"], found.get("low", 0))
        slots = sorted(quests.index(q) for q in rows)      # Reihenfolge wie im Tagebuch
        if len(set(slots)) == len(rows):
            for i, q in zip(slots, rows):
                quests[i] = q
    used = []
    page = found["open"]
    if page:
        q = find(page["title"]) if page["title"] else home(quests, page, picked)
        twins = [o for o in quests if o is not q and o["id"] in trip["new"] and letters(page["text"]) >= LONG
                 and (not page["title"] or numbered(o["title"], page["title"])) and alike(bare(o["text"]), bare(page["text"])) > 0.92]
        if q and q.pop("inner", None):
            q["text"] = ""
        if page["title"] and not q and twins:    # derselbe Text, nur die Überschrift war unlesbar
            q, page = twins[0], dict(page, title="")
        elif q and q.get("listed"):              # davor stand die unlesbare Überschrift als eigene Quest da
            quests[:] = [o for o in quests if o not in twins or o.get("listed")]
        if q:
            text = grown(q["text"], page)
            changed += q["text"] != text
            if label(q["by"].split(" · ")[0]):   # früher als Auftraggeber gelesen: „REWARDS · OBJECTIVE“
                q["by"] = ""
            q["text"], q["by"] = text, q["by"] or (page["by"] if key(page["by"]) != key(q["group"]) else "")
            if not q.get("named") or not same(q["title"], page["title"]):      # mit den Tipps kam die richtige Schreibweise
                q["title"] = page["title"] or q["title"]       # groß und frei stehend: besser zu lesen als in der Liste
        elif page["title"]:
            add(**page)
    trip["changed"] += changed
    return new, changed


def missing(quests, rows, found, low, groups):
    """Bekannte Quests, die in diesem Bild fehlen, obwohl ihre Nachbarn lückenlos untereinander stehen -> ids.
    low: So weit unten stand bei diesem Rahmen schon einmal eine Zeile. Weit darüber ist freier Platz das Ende der Liste.
    groups: Überschriften, die schon vor diesem Bild bekannt waren. Im Zweifel fehlt nichts: Abhaken kann der Spieler selbst."""
    at, out = {q["id"]: i for i, q in enumerate(quests)}, set()
    places = [at[q["id"]] for q in rows]
    if any(a >= b for a, b in zip(places, places[1:])):      # umsortiert: Die alte Reihenfolge sagt nichts mehr
        return out
    last = head = None                           # letzte Quest darüber, Überschrift darüber
    for s, joined in found.get("seq", []):
        if not joined:
            last = head = None
        if isinstance(s, str):
            if last and s in groups:
                out |= {q["id"] for q in quests[at[last["id"]] + 1:] if q["group"] == last["group"]}
            head = s
            continue
        if s >= len(rows):
            break
        q = rows[s]
        if FINISHED.fullmatch(found["list"][s]["group"] or q["group"]):       # was unter „Abgeschlossen“ fehlt, ist einfach noch offen
            last = head = None
            continue
        if last:
            out |= {o["id"] for o in quests[at[last["id"]] + 1:at[q["id"]]]}
        elif head in groups:
            out |= {o["id"] for o in quests[:at[q["id"]]] if o["group"] == q["group"]}
        last, head = q, None
    if last and found["step"] and found["low"] + 2.2 * found["step"] <= low:
        out |= {q["id"] for q in quests[at[last["id"]] + 1:] if q["group"] == last["group"]}
    return out


def finish(quests, trip):
    """Alle Bilder gelesen -> (neue, ids der Quests, die nicht mehr im Tagebuch stehen). Die gelten als erledigt."""
    seen, junk = trip["seen"], set()
    # Am Rand der Liste sind Zeilen angeschnitten und falsch gelesen: Dann zeigt ein anderes Bild an derselben Stelle etwas anderes
    for view in trip["views"]:
        for i, near, step in ((view[0][0], view[1:2], 1), (view[-1][0], view[-2:-1], -1)) if len(view) > 1 else ():
            linked = view[1][1] if step == 1 else view[-1][1]
            if i in trip["new"] and seen.get(i) == 1 and linked and near[0][0] and any(
                    a not in (None, i) and joined and b == near[0][0] for v in trip["views"]
                    for (a, b, joined) in ((x[0], y[0], y[1]) if step == 1 else (y[0], x[0], y[1]) for x, y in zip(v, v[1:]))):
                junk.add(i)
    # Dazwischen leuchtet eine Zeile gerade auf. Nur wenn sonst zwischen denselben Nachbarn eine bestätigte Quest steht: Eine neue schiebt sich dazwischen
    rows = {(x[0], y[0], z[0]) for v in trip["views"] for x, y, z in zip(v, v[1:], v[2:]) if y[1] and z[1] and (x[0] or z[0])}
    junk |= {i for up, i, down in rows if i in trip["new"] and seen.get(i) == 1 and any(
        (up, down) == (u, d) and o not in (None, i) and (seen.get(o, 0) > 1 or o not in trip["new"]) for u, o, d in rows)}
    # Selten und nie zusammen mit einer fast gleichen Quest zu sehen, die ständig da ist: dieselbe, unter dem Mauszeiger verlesen
    sights = [{i for i, _ in v} for v in trip["views"]]
    for q in quests:
        if q["id"] in trip["new"] and any(
                seen.get(o["id"], 0) >= 4 * seen.get(q["id"], 1) and numbered(o["title"], q["title"])
                and len(key(q["title"])) >= 8 and alike(key(o["title"]), key(q["title"])) >= 0.85 and not any({o["id"], q["id"]} <= v for v in sights) for o in quests):
            junk.add(q["id"])
    quests[:] = [q for q in quests if q["id"] not in junk or q["text"]]
    top = {key(q["title"]) for q in quests if trip["heads"].get(key(q["title"]), 0) < 0}
    for q in quests:                             # die vermeintliche Überschrift war in den meisten Bildern eine Quest
        if q["group"] and key(q["group"]) in top:
            q["group"] = ""
    grey = greyed(trip["inks"])
    for q in quests:
        if grey.get(q["id"]):                    # ausgegraut: einmal abhaken, danach gilt, was der Spieler daraus macht
            if not q.get("grey") and not q["done"]:
                q["done"] = q["gone"] = True
            q["grey"] = True
        elif q["id"] in grey and q.pop("grey", None) and q.pop("gone", None):
            q["done"] = False
    # Was schon abgeschlossen war, bevor es je offen in der Liste stand, interessiert niemanden mehr
    quests[:] = [q for q in quests if q["id"] not in trip["new"] or not (FINISHED.fullmatch(q["group"]) or FINISHED.fullmatch(q["by"])
                                                                 or grey.get(q["id"]))]
    for q in quests:                             # mehrmals gelesen: Die häufigste Fassung stimmt am ehesten
        names = trip["names"].get(q["id"], [])
        best = max(names, key=names.count, default="")
        whole = max((n for n in names if cut_front(n, q["title"]) and not re.match(r"\W|\d", n)), key=len, default="")
        if q["text"] or q.get("named"):          # über dem Text stand der Titel frei, das ist die beste Lesung
            words = [{key(w) for w in t.split()} for t in (q["title"], best, q["text"])]
            if names.count(best) > 1 and not q.get("named") and h_or_u(q["title"], best) and key(best).count("h") > key(q["title"]).count("h"):
                q["title"] = best
            elif names.count(best) > 1 and not q.get("named") and same(best, q["title"]) and (words[1] - words[0]) & words[2] and not (words[0] - words[1]) & words[2]:
                q["title"] = best                # außer der Text schreibt den Namen so wie die Liste: „Gormander's“ statt „Gormanderrs“
            continue
        if names.count(best) > max(1, names.count(q["title"])):
            q["title"] = best
        elif len(whole) > len(q["title"]):       # vorn verdeckt gelesen
            q["title"] = whole
    gone = [q for q in quests if q["id"] in trip["missing"] and q["id"] not in seen and q.get("listed") and not q["done"]]
    for q in gone:
        q["done"] = q["gone"] = True
    return len(trip["new"] & {q["id"] for q in quests}), [q["id"] for q in gone]
