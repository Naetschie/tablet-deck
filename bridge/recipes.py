"""Rezept aus einem Bild vom Bildschirm: Materialien mit „vorhanden/nötig“ (z. B. „8/3“) aus den Zeilen der Texterkennung.

Ohne Wissen über ein bestimmtes Spiel. Voraussetzung: Das Spiel zeigt beide Zahlen als Text und den Namen daneben, so wie
Enshrouded. Aus den gelesenen Mengen entsteht nebenbei der Bestand, Kisten werden dafür nicht gelesen.
"""
import re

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


def middle(z):
    return z["y"] + z["h"] / 2


def beside(z, words):
    """Name links neben einer Menge -> (Zeile, Zeile darunter oder None) oder None. Die Zeile darunter sagt oft, woher es kommt."""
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


def parse(lines, framed=False):
    """framed: eigener Rahmen um das Rezept, dann zählt auch eine einzelne Zeile ohne Überschrift.
    -> {"title", "parts": [{"name", "from", "have", "need"}]} oder None"""
    words = [dict(z, t=t) for z in lines if not counted(z["t"]) and letters(t := clean(z["t"])) >= 3]
    rows = []
    for z in sorted(lines, key=lambda z: (z["y"], z["x"])):
        c = counted(z["t"])
        if not c:
            continue
        hit = (dict(z, t=c[0]), None) if c[0] else beside(z, words)
        if hit:
            rows.append({"at": hit[0], "end": z["x"] + z["w"], "from": hit[1], "have": c[1], "need": c[2]})
    if not rows:
        return None
    # Lebensbalken und andere Anzeigen stehen für sich, die Materialien unter- oder nebeneinander
    groups = [[r for r in rows if abs(r["at"][k] - o["at"][k]) < 0.02] for o in rows for k in "xy"]
    best = max(groups, key=len)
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
    if not framed and len(rows) == 1 and not rows[0]["from"] and not heads:      # eine einzelne Zahl irgendwo am Rand
        return None
    return {"title": max(heads, key=lambda w: w["h"])["t"][:MAX_TITLE] if heads else "", "parts": parts}


def merge(d, found, now):
    """Gelesenes Rezept eintragen, Bestand fortschreiben. d: Ablage des Spiels (recipes, stock)."""
    title = found["title"] or " + ".join(p["name"] for p in found["parts"])[:MAX_TITLE]
    def twin(r):                                 # ähnlicher Titel gilt nur mit denselben Materialien als Lesefehler
        return same(r["title"], title) and len(r["parts"]) == len(found["parts"]) and all(
            same(a["name"], b["name"]) for a, b in zip(r["parts"], found["parts"]))
    old = next((r for r in d["recipes"] if key(r["title"]) == key(title)), None) or next((r for r in d["recipes"] if twin(r)), None)
    d["recipes"] = [r for r in d["recipes"] if r is not old]
    d["recipes"].append({"id": old["id"] if old else max([now] + [r["id"] + 1 for r in d["recipes"]]), "title": title, "ts": now,
                         "parts": [{k: p[k] for k in ("name", "from", "need")} for p in found["parts"]]})
    while len(d["recipes"]) > MAX_RECIPES:       # Erledigte zuerst, sie warten nur noch auf „Rückgängig“
        d["recipes"].remove(next((r for r in d["recipes"] if r.get("done")), d["recipes"][0]))
    names = {key(p["name"]) for r in d["recipes"] for p in r["parts"]}
    for p in found["parts"]:
        # Unscharf nur, was in keinem Rezept steht: „Ironwood“ und „Ironwool“ sind zwei Materialien
        s = next((s for s in d["stock"] if key(s["name"]) == key(p["name"])), None) or next(
            (s for s in d["stock"] if key(s["name"]) not in names and same(s["name"], p["name"])), None)
        if s:
            d["stock"].remove(s)
        d["stock"].append({"name": p["name"], "n": p["have"], "ts": now})
    d["stock"] = d["stock"][-MAX_STOCK:]


def view(d):
    """Rezepte mit dem zuletzt gelesenen Bestand, neueste zuerst. So stimmen auch ältere Rezepte mit demselben Material."""
    exact = {key(s["name"]): s["n"] for s in d["stock"]}

    def have(name):
        n = exact.get(key(name))
        return n if n is not None else next((s["n"] for s in d["stock"] if same(s["name"], name)), 0)
    return [{"id": r["id"], "title": r["title"], "ts": r["ts"], "parts": [dict(p, have=have(p["name"])) for p in r["parts"]]}
            for r in reversed(d["recipes"]) if not r.get("done")]
