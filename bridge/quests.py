"""Questliste aus einem Bild des Tagebuchs: Zeilen der Texterkennung (bridge/ocr.py) deuten und mit der bisherigen Liste
zusammenführen. Ohne Wissen über ein bestimmtes Spiel: Es zählen nur Schriftgröße, Zeilenlänge und Lage.

Zwei Arten von Seiten: Übersicht (große Zeile = Quest, kleine darunter = Auftraggeber oder Ort) und geöffnete Quest
(Überschrift, darunter langer Text). Stehen beide nebeneinander, werden beide genutzt.

Eine lange Übersicht kommt als mehrere Bilder, während der Spieler scrollt (start, merge je Bild, finish).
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
    for a, b in list(zip(out, out[1:])):         # kurze Zwischenüberschriften links vor den eingerückten Quests sind keine Spalte
        if len(a) < len(b) and b[0]["x"] - a[0]["x"] < 0.15 and all(letters(z["t"]) < LONG for z in a + b) \
                and not any(z["y"] < o["y"] + o["h"] and o["y"] < z["y"] + z["h"] for z in a for o in b):
            b[:0] = a
            out = [c for c in out if c is not a]
    return [sorted(c, key=lambda z: z["y"]) for c in out]


def parse(lines):
    """-> {"list": [{"title", "by", "group"}], "open": {"title", "by", "text"} oder None, "seq": Übersicht von oben nach unten,
    je Zeile (Nummer der Quest oder Überschrift, folgt lückenlos auf die davor), "low": Unterkante der letzten Zeile, "step": Abstand}"""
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
    return {**overview(names), "open": opened(page) if page else None}


def size(z):
    """Schriftgröße aus der Höhe der Zeile: „Lager“ reicht unter die Grundlinie, „LEE“ nicht,
    und die Punkte auf „Ä“ ragen über alles hinaus."""
    up, down = re.search(r"[A-ZÄÖÜbdfhkltßäöü\d]", z["t"]), re.search(r"[gjpqy]", z["t"])
    return z["h"] / ((1 if up and down else 0.78 if up or down else 0.55) * (1.2 if re.search("[ÄÖÜ]", z["t"]) else 1))


def aligned(lines):
    """Beginnt erst das zweite Wort dort, wo alle anderen Zeilen anfangen, ist das erste ein falsch gelesenes Symbol."""
    near = lambda x: sum(abs(z["x"] - x) < 0.008 for z in lines)
    column = max((z["x"] for z in lines), key=near, default=0)
    return [dict(z, t=z["t"].split(None, 1)[1], x=z["x2"], w=z["w"] - z["x2"] + z["x"])
            if near(column) >= 3 and z["x"] < column - 0.015 and abs(z.get("x2", 0) - column) < 0.008 and " " in z["t"] else z for z in lines]


def overview(lines):
    lines = aligned(lines)
    kinds = roles(lines)
    out, seq, marks, group = [], [], [], ""
    for i, (z, kind) in enumerate(zip(lines, kinds)):
        if kind == "head":
            group = z["t"][:MAX_TITLE]
        elif kind == "quest":
            by = lines[i + 1]["t"] if kinds[i + 1:i + 2] == ["by"] else ""
            out.append({"title": z["t"][:MAX_TITLE * 2], "by": by[:MAX_TITLE], "group": group})
        else:
            continue
        seq.append(group if kind == "head" else len(out) - 1)
        marks.append(z["y"] + z["h"] / 2)
    # Ist eine Zeile nicht lesbar, bleibt eine Lücke: Dann weiß niemand, was dort steht
    steps = sorted(b - a for a, b, s, t in zip(marks, marks[1:], seq, seq[1:]) if isinstance(s, int) and isinstance(t, int))
    step = steps[(len(steps) - 1) // 2] if len(steps) > 1 else 0
    return {"list": out, "seq": [(s, i > 0 and m - marks[i - 1] <= 1.5 * step) for i, (s, m) in enumerate(zip(seq, marks))],
            "low": marks[-1] if marks else 0, "step": step}


def roles(lines):
    """Was jede Zeile der Übersicht ist: "head" (Überschrift einer Gruppe), "quest", "by" (Zeile zur Quest darüber) oder ""."""
    if not lines:
        return []
    hs = sorted(size(z) for z in lines)
    small = hs[len(hs) // 5]
    big = [h for h in hs if h >= 1.3 * small]
    if not big:                                  # alles gleich groß: jede Zeile ist eine Quest, weiter links stehen Überschriften
        xs = sorted(z["x"] for z in lines)
        gap, edge = max(((b - a, (a + b) / 2) for a, b in zip(xs, xs[1:])), default=(0, 0))
        left = [gap > 0.02 and z["x"] < edge for z in lines]
        heads = 0 < sum(left) < len(lines) / 2 and not left[-1] and not any(a and b for a, b in zip(left, left[1:]))
        return ["head" if heads and l else "quest" for l in left]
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


def start():
    """Ein Einlesen aus mehreren Bildern: was dabei schon zu sehen war."""
    return {"pics": 0, "seen": {}, "names": {}, "new": set(), "edge": {}, "missing": set(), "changed": 0, "low": 0}


def merge(quests, found, now, picked=None, trip=None):
    """Gelesenes in die Liste eintragen -> (neue, geänderte). picked: am Tablet angetippte Quest, falls das Bild keinen Titel hat."""
    new, changed, used = 0, 0, []
    trip = start() if trip is None else trip
    trip["pics"] += 1

    def find(title):                             # zwei Zeilen derselben Übersicht sind nie dieselbe Quest
        hits = [q for q in quests if same(q["title"], title) and (key(q["title"]) == key(title) or q["id"] not in used)]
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
    quests[:] = [q for q in quests if key(q["title"]) not in heads or q["text"] or q.get("at") or q.get("hints")]    # früher als Quest gelesen
    rows = []
    for f in found["list"]:
        q = find(f["title"])
        if not q:                                # an die Stelle, an der sie im Tagebuch steht
            q = add(quests.index(rows[-1]) + 1 if rows else None, **dict(f, group=f["group"] or (rows[-1]["group"] if rows else "")))
            if not q:
                break
        else:
            q["by"], q["group"] = f["by"] or q["by"], f["group"] or q["group"]
        q["listed"] = True
        if q.pop("gone", None):                  # doch noch da
            q["done"] = False
        rows.append(q)
        used.append(q["id"])
        trip["seen"][q["id"]] = trip["seen"].get(q["id"], 0) + 1
        trip["names"].setdefault(q["id"], []).append(f["title"])
    if rows:
        ends = rows[-1:] if trip["pics"] == 1 or found.get("seq") and isinstance(found["seq"][0][0], str) else [rows[0], rows[-1]]
        trip["edge"].update({q["id"]: trip["pics"] for q in ends})       # mit Überschrift darüber ist die erste Zeile nicht angeschnitten
        trip["missing"].update(missing(quests, rows, found, trip["low"]))
        trip["low"] = max(trip["low"], found.get("low", 0))
        slots = sorted(quests.index(q) for q in rows)      # Reihenfolge wie im Tagebuch
        if len(set(slots)) == len(rows):
            for i, q in zip(slots, rows):
                quests[i] = q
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
    trip["changed"] += changed
    return new, changed


def missing(quests, rows, found, low):
    """Bekannte Quests, die in diesem Bild fehlen, obwohl ihre Nachbarn lückenlos untereinander stehen -> ids.
    low: So weit unten stand bei diesem Rahmen schon einmal eine Zeile. Darüber ist freier Platz das Ende der Liste."""
    at, out = {q["id"]: i for i, q in enumerate(quests)}, set()
    last = head = None                           # letzte Quest darüber, Überschrift darüber
    for s, joined in found.get("seq", []):
        if not joined:
            last = head = None
        if isinstance(s, str):
            if last:
                out |= {q["id"] for q in quests[at[last["id"]] + 1:] if q["group"] == last["group"]}
            head = s
            continue
        if s >= len(rows):
            break
        q = rows[s]
        if last:
            out |= {o["id"] for o in quests[at[last["id"]] + 1:at[q["id"]]]}
        elif head is not None:
            out |= {o["id"] for o in quests[:at[q["id"]]] if o["group"] == q["group"]}
        last, head = q, None
    if last and found["step"] and found["low"] + 1.15 * found["step"] <= low:
        out |= {q["id"] for q in quests[at[last["id"]] + 1:] if q["group"] == last["group"]}
    return out


def finish(quests, trip):
    """Alle Bilder gelesen -> (neue, ids der Quests, die nicht mehr im Tagebuch stehen). Die gelten als erledigt."""
    seen, edge = trip["seen"], trip["edge"]
    # Am Rand der Liste sind Zeilen angeschnitten und falsch gelesen. Echte tauchen beim Scrollen noch einmal ganz auf.
    junk = {i for i in trip["new"] if seen.get(i) == 1 and edge.get(i, trip["pics"]) < trip["pics"]}
    quests[:] = [q for q in quests if q["id"] not in junk or q["text"]]
    for q in quests:                             # mehrmals gelesen: Die häufigste Fassung stimmt am ehesten
        names = trip["names"].get(q["id"], [])
        best = max(names, key=names.count, default="")
        if names.count(best) > max(1, names.count(q["title"])) and not q["text"]:
            q["title"] = best
    gone = [q for q in quests if q["id"] in trip["missing"] and q["id"] not in seen and q.get("listed") and not q["done"]]
    for q in gone:
        q["done"] = q["gone"] = True
    return len(trip["new"] & {q["id"] for q in quests}), [q["id"] for q in gone]
