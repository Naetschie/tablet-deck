"""Questliste aus einem Bild des Tagebuchs: Zeilen der Texterkennung (bridge/ocr.py) deuten und mit der bisherigen Liste
zusammenführen. Ohne Wissen über ein bestimmtes Spiel: Es zählen nur Schriftgröße, Zeilenlänge und Lage.

Zwei Arten von Seiten: Übersicht (große Zeile = Quest, kleine darunter = Auftraggeber oder Ort) und geöffnete Quest
(Überschrift, darunter langer Text). Stehen beide nebeneinander, werden beide genutzt.
"""
import difflib
import re

from .ocr import MAX_TITLE, letters

MAX_QUESTS = 300                # je Spiel
MAX_BODY = 4000
LONG = 26                       # so viele Buchstaben hat eine Zeile Fließtext mindestens
SAME = 0.82                     # so ähnlich sind zwei Lesungen desselben Titels
SAME_WORD = 0.75                # und jedes einzelne Wort darin: „erster“ und „letzter“ sind kein Lesefehler
SAME_TEXT = 0.9                 # darunter steht im Tagebuch etwas Neues


def clean(text):
    """Lesefehler, die in jedem Spiel gleich aussehen: Zeichen von Symbolen am Rand, Punkte statt Leerzeichen."""
    text = re.sub(r"(?<=[^\W\d_]{2})\.(?=[^\W\d_]{2})", " ", text)
    return " ".join(re.sub(r"^[^\w\"„“'‚(]+|[\s—–_|•·<>@*#=~-]+$", "", text).split())


def columns(lines):
    """Zeilen nach Spalten trennen: Zwischen zwei Spalten bleibt ein Streifen frei."""
    out, right = [], None
    for z in sorted(lines, key=lambda z: z["x"]):
        if right is None or z["x"] > right + 0.015:
            out.append([])
            right = 0
        out[-1].append(z)
        right = max(right, z["x"] + z["w"])
    return [sorted(c, key=lambda z: z["y"]) for c in out]


def parse(lines):
    """-> {"list": [{"title", "by", "group"}], "open": {"title", "by", "text"} oder None}"""
    rows = sorted((dict(z, t=t) for z in lines if letters(t := clean(z["t"])) >= 3), key=lambda z: z["y"])
    cols = columns(rows)
    for n in (1, 2):                             # eine Überschrift über beiden Spalten verbindet sie sonst zu einer
        if len(cols) == 1 and len(rows) > n + 2 and all(letters(z["t"]) < LONG for z in rows[:n]):
            split = columns(rows[n:])
            cols = split if len(split) > 1 else cols
    text = [c for c in cols if sum(letters(z["t"]) >= LONG for z in c) >= 2]
    rest = [c for c in cols if c not in text]
    page = max(text, key=lambda c: sum(letters(z["t"]) for z in c), default=None)
    names = max(rest, key=len, default=[])
    if page and len(names) < 2:                  # neben einer geöffneten Quest ist eine einzelne Zeile keine Liste
        names = []
    return {"list": overview(names), "open": opened(page) if page else None}


def size(z):
    """Schriftgröße aus der Höhe der Zeile: „Lager“ reicht unter die Grundlinie, „LEE“ nicht,
    und die Punkte auf „Ä“ ragen über alles hinaus."""
    up, down = re.search(r"[A-ZÄÖÜbdfhkltßäöü\d]", z["t"]), re.search(r"[gjpqy]", z["t"])
    return z["h"] / ((1 if up and down else 0.78 if up or down else 0.55) * (1.2 if re.search("[ÄÖÜ]", z["t"]) else 1))


def overview(lines):
    if not lines:
        return []
    def entry(z, by="", group=""):
        return {"title": z["t"][:MAX_TITLE * 2], "by": by[:MAX_TITLE], "group": group[:MAX_TITLE]}
    hs = sorted(size(z) for z in lines)
    small = hs[len(hs) // 5]
    big = [h for h in hs if h >= 1.3 * small]
    if not big:                                  # alles gleich groß: jede Zeile ist eine Quest
        return [entry(z) for z in lines]
    edge, out, group = (small + big[len(big) // 2]) / 2, [], ""
    tall = [size(z) >= edge for z in lines]
    if tall.count(False) > 2 * tall.count(True):       # wenige große Zeilen sind Überschriften, die kleinen die Quests
        for z, t in zip(lines, tall):
            if t:
                group = z["t"]
            else:
                out.append(entry(z, group=group))
        return out
    for i, z in enumerate(lines):
        if not tall[i]:
            continue
        if i + 1 < len(lines) and tall[i + 1]:   # große Zeile ohne kleine darunter: Überschrift einer Gruppe
            group = z["t"]
        elif i + 1 < len(lines):
            out.append(entry(z, lines[i + 1]["t"], group))
        elif out:                                # ganz unten, die kleine Zeile ist abgeschnitten
            out.append(entry(z, group=group))
    return out


def opened(lines):
    first = next(i for i, z in enumerate(lines) if letters(z["t"]) >= LONG)
    usual = sorted(z["h"] for z in lines[first:])[(len(lines) - first) // 2]
    head = lines[:first]
    top = max(range(len(head)), key=lambda i: head[i]["h"], default=None)
    if top is None and lines[0]["h"] >= 1.25 * usual:      # sehr lange Überschrift
        top, first, head = 0, 1, lines[:1]
    body, pitch = [], sorted(b["y"] - a["y"] for a, b in zip(lines[first:], lines[first + 1:]))
    step = pitch[(len(pitch) - 1) // 2] if pitch else 1
    for i, z in enumerate(lines[first:], first):
        body.append(z["t"] if not body else ("\n\n" if z["y"] - lines[i - 1]["y"] > 1.35 * step else " ") + z["t"])
    return {"title": head[top]["t"][:MAX_TITLE * 2] if head else "",
            "by": " · ".join(z["t"] for z in head[top + 1:])[:MAX_TITLE] if head else "",
            "text": "".join(body)[:MAX_BODY]}


def key(title):
    return re.sub(r"[\W_]", "", title.casefold())


def alike(a, b):
    return difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()


def same(a, b):
    """Zwei Lesungen desselben Titels? Lieber eine Quest doppelt als zwei verschiedene in einer."""
    if key(a) == key(b):
        return True
    if any(re.findall(p, a) != re.findall(p, b) for p in (r"\d+", r"\b[IVX]+\b")):     # „Lieferung 1“ und „Lieferung 2“, „Prüfung I“ und „II“
        return False
    x, y = ([w for w in map(key, t.split()) if w] for t in (a, b))
    if len(x) == len(y) and any(alike(v, w) < SAME_WORD for v, w in zip(x, y)):
        return False
    return alike(key(a), key(b)) >= (SAME if len(x) == len(y) else SAME_TEXT)


def news(old, new):
    """Steht im neuen Text etwas anderes, nicht nur ein Lesefehler?"""
    return alike(old.split(), new.split()) < SAME_TEXT


def extend(old, new, top):
    """Zweite Lesung eines langen Textes, der im Spiel weitergeblättert wurde, an die erste anschließen -> Text oder None,
    wenn keiner den anderen fortsetzt oder enthält. top: Die neue Lesung zeigt den Anfang (ihre Überschrift war zu sehen)."""
    a, b = (list(re.finditer(r"\S+", t)) for t in (old, new))
    hits = [m for m in difflib.SequenceMatcher(None, [w[0] for w in a], [w[0] for w in b], autojunk=False).get_matching_blocks() if m.size >= 3]
    if not hits:
        return None
    m, n = hits[0], hits[-1]
    # Eine gemeinsame Floskel mitten im Text reicht nicht: Die Überschneidung liegt an den Enden und ist fast lückenlos
    total, span = sum(h.size for h in hits), max(n.a + n.size - m.a, n.b + n.size - m.b)
    if total < 6 or total < 0.6 * span or min(m.a, m.b) > 3 or min(len(a) - n.a - n.size, len(b) - n.b - n.size) > 3:
        return None
    head = old[:a[m.a].start()] if not top and m.b <= 3 and m.a > m.b else new[:b[m.b].start()]
    i, j = n.a + n.size, n.b + n.size
    more = len(b) - j <= 3 and len(a) - i > len(b) - j
    tail = old[a[i - 1].end():] if more else new[b[j - 1].end():]
    text = (head + new[b[m.b].start():b[j - 1].end()] + tail)[:MAX_BODY]
    return old if text.split() == old.split() else text          # gleiche Wörter: die Absätze von vorher behalten


def home(quests, page, picked=None):
    """Quest, zu der ein gelesener Text ohne Überschrift gehört: Er schließt an ihren an, oder sie ist angetippt und noch leer."""
    first = sorted(quests, key=lambda q: q["id"] != picked)
    return next((q for q in first if q["text"] and extend(q["text"], page["text"], False) is not None), None) \
        or next((q for q in first[:1] if q["id"] == picked and not q["text"]), None)


def merge(quests, found, now, picked=None):
    """Gelesenes in die Liste eintragen -> (neue, geänderte). picked: am Tablet angetippte Quest, falls das Bild keinen Titel hat."""
    new, changed, used = 0, 0, []

    def find(title):                             # zwei Zeilen derselben Übersicht sind nie dieselbe Quest
        hits = [q for q in quests if same(q["title"], title) and (key(q["title"]) == key(title) or q["id"] not in used)]
        return max(hits, key=lambda q: alike(key(q["title"]), key(title)), default=None)

    def add(**q):
        nonlocal new
        if len(quests) < MAX_QUESTS:
            quests.append({"id": max([now] + [o["id"] + 1 for o in quests]), "by": "", "group": "", "text": "", "done": False, **q})
            new += 1
    for f in found["list"]:
        q = find(f["title"])
        if not q:
            add(**f)
            q = quests[-1]
        else:
            q["by"], q["group"] = f["by"] or q["by"], f["group"] or q["group"]
        used.append(q["id"])
    used = []
    page = found["open"]
    if page:
        q = find(page["title"]) if page["title"] else home(quests, page, picked)
        if q:
            text = extend(q["text"], page["text"], bool(page["title"])) or page["text"]
            changed += q["text"] != text
            q["text"], q["by"] = text, q["by"] or page["by"]
            q["title"] = page["title"] or q["title"]       # groß und frei stehend: besser zu lesen als in der Liste
        elif page["title"]:
            add(**page)
    return new, changed
