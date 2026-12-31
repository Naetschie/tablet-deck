"""Rezept aus einem Bild vom Bildschirm: Materialien mit „vorhanden/nötig“ (z. B. „8/3“) aus den Zeilen der Texterkennung.

Ohne Wissen über ein bestimmtes Spiel. Voraussetzung: Das Spiel zeigt beide Zahlen als Text und den Namen daneben, so wie
Enshrouded, oder darüber. Aus den gelesenen Mengen entsteht nebenbei der Bestand, Kisten werden dafür nicht gelesen.
Zeigt das Spiel nur, was nötig ist (craft.py), kommt das Vorhandene aus Rucksack und Kisten ("own" am Rezept, siehe view()).

Welche Zahlen zum Rezept gehören, sagt der Reihe nach: eine Zeile „Required Ingredients:“ darüber, der Name, auf dem im Spiel die Maus steht (er
steht noch einmal als Überschrift über dem Rezept), die Maus im Rezept selbst, sonst die größte Gruppe.
"""
import re

from . import craft
from .ocr import MAX_TITLE, letters
from .quests import clean, key, same

MAX_RECIPES = 30                # je Spiel, das älteste fällt heraus
MAX_PARTS = 24
MAX_STOCK = 300
NUMBER = r"\d{1,3}(?:[.,'’ ]\d{3})+|\d+|[oO]"      # 1.204, aber nicht 12,5
MAX_NEED = 99_999
COUNT = rf"[(\[]?\s*({NUMBER})\s*/\s*({NUMBER})\s*[)\]]?"


def number(text):
    return int(re.sub(r"\D", "", re.sub("[oO]", "0", text))[:9])


def counted(text):
    """Zeile mit „vorhanden/nötig“ -> (Name in derselben Zeile oder "", vorhanden, nötig) oder None."""
    text = text.strip()
    m = re.fullmatch(COUNT, text)
    if m:
        name, have, need = "", *m.groups()
    elif m := re.fullmatch(rf"(.*\D)\s+{COUNT}", text):
        name, have, need = m.groups()
    elif m := re.fullmatch(rf"{COUNT}\s+(\D.*)", text):
        have, need, name = m.groups()
    else:
        return None
    have, need = number(have), number(need)
    if not 0 < need <= MAX_NEED or 1 <= have <= 12 and 2020 <= need <= 2040 or name and letters(name) < 3:      # 12/2026 ist ein Datum
        return None
    return clean(name), have, need


HEAD = re.compile(r"\s*Required Ingredients\s*[:;.]?\s*", re.I)       # Conan Exiles, Baumenü; bisher nur englisch gesehen
FAR = 20                                                         # höchstens so viele Zeilenhöhen steht die Überschrift darüber, weiter oben sind Reiter
TIP = re.compile(r"^\s*[^\W\d]+\s*:\s*|\s+\d{4,6}\s*$")               # Conan: „Recipe: Stone Hatchet 51011“, die Nummer sieht nur ein Admin


def middle(z):
    return z["y"] + z["h"] / 2


def beside(z, words):
    """Name links neben einer Menge -> (Zeile, Zeile darunter oder None) oder None. Die Zeile darunter sagt oft, woher es kommt."""
    over = [w for w in words if abs(w["x"] - z["x"]) < 0.004 and 0 < z["y"] - w["y"] < 1.8 * max(z["h"], w["h"])]
    if over:                                     # bündig direkt darüber
        return max(over, key=lambda w: w["y"]), None
    near = [w for w in words if w["x"] + w["w"] <= z["x"] + 0.01 and z["x"] - w["x"] < 0.5
            and abs(middle(w) - middle(z)) <= 1.7 * max(z["h"], w["h"])]
    if not near:
        return None
    level = [w for w in near if abs(middle(w) - middle(z)) < 0.5 * z["h"]]
    x = max(w["x"] for w in level or near)       # auf gleicher Höhe, sonst die Spalte direkt neben der Menge
    near = sorted((w for w in near if abs(w["x"] - x) < 0.02), key=middle)
    level = [w for w in level if w in near]
    above = [w for w in near if middle(w) < middle(z)]
    name = level[0] if level else above[-1] if above else near[0]
    return name, next((w for w in near if middle(w) > middle(name)), None)


def pointed(lines, mouse):
    """Überschrift des Dinges, auf dem die Maus steht: Sein Name steht dicht an der Maus und noch einmal woanders -> Zeile oder None"""
    if not mouse:
        return None
    mx, my = mouse

    def off(z):                                  # Abstand der Maus vom Rand der Zeile, in Zeilenhöhen. Waagerecht zählt ein Bild etwa doppelt
        return max(z["x"] - mx, mx - z["x"] - z["w"], 0) * 2 / z["h"], max(z["y"] - my, my - z["y"] - z["h"], 0) / z["h"]
    for z in sorted((z for z in lines if max(off(z)) < 3), key=lambda z: sum(off(z))):
        name = clean(TIP.sub("", z["t"]))
        twins = [w for w in lines if w is not z and max(off(w)) >= 1 and letters(name) >= 3 and same(clean(w["t"]), name)]
        if twins:
            return max(twins, key=lambda w: w["h"])
    return None


def capital(lines, z):
    """Überschrift in Großbuchstaben über der Zeile z, die unterste in derselben Spalte -> Zeile oder None"""
    over = [w for w in lines if w["y"] + w["h"] <= z["y"] + 0.002 and letters(w["t"]) >= 3 and sum(map(str.isupper, w["t"])) >= 0.7 * letters(w["t"])
            and w["x"] < z["x"] + z["w"] and w["x"] + w["w"] > z["x"] - 0.03 and z["y"] - w["y"] < FAR * z["h"]]
    return max(over, key=lambda w: w["y"], default=None)


def required(lines, mouse=None):
    """Rezept, das nur Namen nennt -> (Zeile dazu, {"title", "parts" mit "have": None, "need": 0}) oder (None, None). Die Mengen liest craft.needs()."""
    z, names = craft.listed(lines)
    if not z:
        return None, None
    title = capital(lines, z) or pointed([w for w in lines if w["y"] < z["y"]], mouse)
    names = [n[:MAX_TITLE] for n in dict.fromkeys(names)]
    return z, {"title": clean(title["t"]).upper()[:MAX_TITLE] if title else "", "own": True, "sure": True, "parts": [{"name": n, "from": "", "have": None, "need": 0} for n in names]}


def around(rows, mouse):
    """Liegt die Maus in der Fläche dieser Zeilen, mit etwas Rand?"""
    x, y, h = min(r["at"]["x"] for r in rows), min(r["at"]["y"] for r in rows), max(r["at"]["h"] for r in rows)
    return x - 2 * h <= mouse[0] <= max(r["end"] for r in rows) + 2 * h and y - 3 * h <= mouse[1] <= max(r["at"]["y"] + r["at"]["h"] for r in rows) + 3 * h


def parse(lines, framed=False, mouse=None, strict=False):
    """framed: eigener Rahmen um das Rezept, dann zählt auch eine einzelne Zeile ohne Überschrift. mouse: Stelle der Maus im Bild.
    strict: nur, was sicher ein Rezept ist, also mit einem der Hinweise von oben.
    -> {"title", "parts": [{"name", "from", "have", "need"}], "sure": eine feste Zeile des Spiels steht darüber} oder None"""
    words = [dict(z, t=t) for z in lines if not counted(z["t"]) and letters(t := clean(z["t"])) >= 3]
    rows = []
    for z in sorted(lines, key=lambda z: (z["y"], z["x"])):
        c = counted(z["t"])
        if not c:
            continue
        hit = (dict(z, t=c[0]), None) if c[0] else beside(z, words)
        if hit:
            rows.append({"at": hit[0], "end": z["x"] + z["w"], "from": hit[1], "have": c[1], "need": c[2]})
    mark = next((z for z in lines if HEAD.fullmatch(z["t"])), None)
    head = capital(lines, mark) if mark else pointed(lines, mouse)
    if head and not mark and any(key(head["t"]) == key(r["at"]["t"]) for r in rows):
        head = None                              # die Maus steht auf einem Material, nicht auf dem Rezept
    if at := mark or head:                       # nur was darunter in derselben Spalte steht
        under = [r for r in rows if r["at"]["y"] > at["y"] and at["x"] - 0.1 < r["at"]["x"] < at["x"] + at["w"] + 0.05]
        if mark or under:
            rows = under
        else:
            head = None
    if not rows:
        return None
    # Lebensbalken und andere Anzeigen stehen für sich, die Materialien unter- oder nebeneinander
    groups = [[r for r in rows if abs(r["at"][k] - o["at"][k]) < 0.02] for o in rows for k in "xy"]
    hit = [] if mark or head or not mouse else [g for g in groups if len(g) > 1 and around(g, mouse)]
    if strict and not (mark or head or hit):
        return None
    best = max(hit or groups, key=len)
    rows = best if len(best) > 1 else [r for r in rows if r["from"]] or rows
    names = [r["at"]["t"] for r in rows]
    parts, seen = [], set()
    for r in rows[:MAX_PARTS]:
        name, source = r["at"]["t"][:MAX_TITLE], r["from"]["t"] if r["from"] else ""
        if name not in seen:
            seen.add(name)
            parts.append({"name": name, "from": "" if source in names else source[:MAX_TITLE * 2], "have": r["have"], "need": r["need"]})
    top, left, right = min(r["at"]["y"] for r in rows), min(r["at"]["x"] for r in rows) - 0.1, max(r["end"] for r in rows)
    heads = [w for w in words if w["y"] + w["h"] <= top + 0.005 and w["x"] >= left and w["x"] + w["w"] <= right + 0.05]
    if not (framed or mark or head) and len(rows) == 1 and not rows[0]["from"] and not heads:      # eine einzelne Zahl irgendwo am Rand
        return None
    if mark:
        heads = []                               # ohne Überschrift in Großbuchstaben lieber keine als „Required Ingredients“
    title = clean(head["t"].upper() if mark else head["t"]) if head else max(heads, key=lambda w: w["h"])["t"] if heads else ""
    return {"title": title[:MAX_TITLE], "parts": parts, **({"sure": True} if mark else {})}


def merge(d, found, now):
    """Gelesenes Rezept eintragen, Bestand fortschreiben. d: Ablage des Spiels (recipes, stock)."""
    title = found["title"] or " + ".join(p["name"] for p in found["parts"])[:MAX_TITLE]
    def twin(r):                                 # ähnlicher Titel gilt nur mit denselben Materialien als Lesefehler
        return same(r["title"], title) and len(r["parts"]) == len(found["parts"]) and all(
            same(a["name"], b["name"]) for a, b in zip(r["parts"], found["parts"]))
    old = next((r for r in d["recipes"] if key(r["title"]) == key(title)), None) or next((r for r in d["recipes"] if twin(r)), None)
    if old:                                      # eine diesmal nicht lesbare Menge ist nicht vergessen
        was = {key(p["name"]): p["need"] for p in old["parts"]}
        found = dict(found, parts=[dict(p, need=p["need"] or was.get(key(p["name"]), 0)) for p in found["parts"]])
    d["recipes"] = [r for r in d["recipes"] if r is not old]
    d["recipes"].append({"id": old["id"] if old else max([now] + [r["id"] + 1 for r in d["recipes"]]), "title": title, "ts": now, **({"own": True} if found.get("own") else {}),
                         "parts": [{k: p[k] for k in ("name", "from", "need")} for p in found["parts"]]})
    while len(d["recipes"]) > MAX_RECIPES:       # Erledigte zuerst, sie warten nur noch auf „Rückgängig“
        d["recipes"].remove(next((r for r in d["recipes"] if r.get("done")), d["recipes"][0]))
    names = {key(p["name"]) for r in d["recipes"] for p in r["parts"]}
    for p in found["parts"] if not found.get("own") else ():
        # Unscharf nur, was in keinem Rezept steht: „Ironwood“ und „Ironwool“ sind zwei Materialien
        s = next((s for s in d["stock"] if key(s["name"]) == key(p["name"])), None) or next(
            (s for s in d["stock"] if key(s["name"]) not in names and same(s["name"], p["name"])), None)
        if s:
            d["stock"].remove(s)
        d["stock"].append({"name": p["name"], "n": p["have"], "ts": now})
    d["stock"] = d["stock"][-MAX_STOCK:]


def view(d, mine=None):
    """Rezepte mit dem zuletzt gelesenen Bestand, neueste zuerst. So stimmen auch ältere Rezepte mit demselben Material. mine: {key(Name): Menge in
    Rucksack und Kisten} für Spiele, die nur zeigen, was nötig ist. "need" 0 = Menge war nicht zu lesen."""
    exact = {key(s["name"]): s["n"] for s in d["stock"]}

    def have(name):
        n = exact.get(key(name))
        return n if n is not None else next((s["n"] for s in d["stock"] if same(s["name"], name)), 0)
    return [{"id": r["id"], "title": r["title"], "ts": r["ts"], **({"own": True} if r.get("own") else {}),
             "parts": [dict(p, have=(mine or {}).get(key(p["name"]), 0) if r.get("own") else have(p["name"])) for p in r["parts"]]}
            for r in reversed(d["recipes"]) if not r.get("done")]
