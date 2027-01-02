"""Kisten und Rucksack aus einem Bild des Spielfensters: Felder, Mengen, Symbole.

Ohne Wissen über ein bestimmtes Spiel. Voraussetzung: Das Spiel zeigt den Inhalt als Raster gleich großer Quadrate, die Menge
als helle Zahl unten rechts im Feld und darüber eine Überschrift, so wie Enshrouded. Was ein Symbol bedeutet, steht nirgends:
Den Namen liest der Hub aus dem Fenster, das beim Draufzeigen erscheint. Bis dahin steht das Bild ohne Namen in der Liste.
Andersherum geht es auch („bare“, so wie Conan): Nur die leeren Felder haben einen klaren Rand, der Name steht auf einem kleinen Schild, dessen linke
obere Ecke im Feld unter der Maus liegt, und der Rucksack heißt wie die Figur. Er ist dann das Fenster neben der Kiste mit # im Namen.
Braucht OpenCV (wie bridge/mapfollow.py)."""
import re
import threading
import time
from difflib import SequenceMatcher

from .ocr import letters, title
from .quests import size

SIDE = 64                       # so groß wird ein Symbol gespeichert
SAME = 0.2                      # Abstand, bis zu dem zwei Symbole dasselbe Ding sind (gemessen: gleiche bis 0,07, verschiedene ab 0,35)
OWN = re.compile(r"\b(?:backpack|inventory|bag|rucksack|inventar|tasche|gepäck)\b", re.I)


HIDDEN = 3                      # so viele volle Reihen über der ersten mit einem leeren Feld, siehe bare()
MARK = re.compile(r"\s*[#＃]+\s*")      # im Namen einer Kiste: Das ist meine


PLAIN, FAINT = ((20, 60), (60, 150)), ((6, 18), (12, 36))       # so deutlich muss ein Rand sein. FAINT: auch der blasse um leere Felder


def squares(cv, np, gray, limits=PLAIN):
    """Quadratische Umrisse von 3 bis 14 % der Bildhöhe -> [(x, y, Seite)], je Stelle einer."""
    h, out, found = gray.shape[0], [], []
    for lo, hi in limits:
        edges = cv.dilate(cv.Canny(gray, lo, hi), np.ones((3, 3), np.uint8))
        for c in cv.findContours(edges, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, b = cv.boundingRect(c)
            if 0.03 * h < w < 0.14 * h and abs(w - b) <= 0.08 * w and cv.contourArea(c) > 0.8 * w * b:
                found.append((x, y, (w + b) / 2))
    for q in sorted(found, key=lambda q: -q[2]):
        if not any(abs(q[0] + q[2] / 2 - p[0] - p[2] / 2) < 0.3 * q[2] and abs(q[1] + q[2] / 2 - p[1] - p[2] / 2) < 0.3 * q[2] for p in out):
            out.append(q)
    return out


def lattices(np, found):
    """Quadrate zu Rastern ordnen -> [{"x", "y": Mitte des ersten Feldes, "step", "side", "cells": {(Spalte, Zeile)}}]. Ein Raster endet, wo die
    Abstände nicht mehr aufgehen oder mehr als zwei Zeilen fehlen: Darunter liegt meist die Schnellleiste."""
    out, alone, left = [], [], [(x + s / 2, y + s / 2, s) for x, y, s in found]
    while len(left) >= 2:
        size = sorted(q[2] for q in left)[len(left) // 2]        # eine vorhandene Größe: So wird left immer kürzer
        near = [q for q in left if abs(q[2] - size) <= 0.06 * size]
        gaps = [d for a in near for b in near if abs(a[1] - b[1]) < 0.06 * size and size < (d := b[0] - a[0]) < 1.35 * size] \
            + [d for a in near for b in near if abs(a[0] - b[0]) < 0.06 * size and size < (d := b[1] - a[1]) < 1.35 * size]
        left = [q for q in left if q not in near]
        if not gaps:
            continue
        step = float(np.median(gaps))
        while near:
            x0, y0, _ = min(near, key=lambda q: (q[0], q[1]))
            fits = [(q, round((q[0] - x0) / step), round((q[1] - y0) / step)) for q in near]
            fits = [(q, c, r) for q, c, r in fits if abs(q[0] - x0 - c * step) < 0.08 * size + 0.01 * abs(c) * size
                    and abs(q[1] - y0 - r * step) < 0.08 * size + 0.01 * abs(r) * size]
            rows, blocks = sorted({r for _, _, r in fits}), []
            for r in rows:
                if not blocks or r - blocks[-1][-1] > 2:
                    blocks.append([])
                blocks[-1].append(r)
            for block in blocks:
                part = [(q, c, r) for q, c, r in fits if r in block]
                if len(part) < 2:
                    alone.append((part[0][0], step))
                    continue
                c0, r0 = min(c for _, c, _ in part), block[0]
                out.append({"x": float(np.median([q[0] - (c - c0) * step for q, c, _ in part])),
                            "y": float(np.median([q[1] - (r - r0) * step for q, _, r in part])),
                            "step": step, "side": size, "cells": {(c - c0, r - r0) for _, c, r in part}})
            used = [q for q, _, _ in fits]
            near = [q for q in near if q not in used]
    # Nur ein Ding darin: zählt, wenn daneben ein richtiges Raster mit gleich großen Feldern und passenden Zeilen steht
    return out + [{"x": x, "y": y, "step": step, "side": size, "cells": {(0, 0)}} for (x, y, size), step in alone
                  if any(len(g["cells"]) > 3 and abs((d := (y - g["y"]) / step) - round(d)) < 0.1 and abs(d) < 8 and abs(g["step"] - step) < 0.03 * step for g in out)]


def looks(cv, np, gray, x, y, side):
    """Feld um (x, y) -> (wie deutlich der Rand ist, wie viel darin zu sehen ist)."""
    a, b, s = round(x - side / 2), round(y - side / 2), round(side)
    cut = gray[max(0, b - 4):b + s + 4, max(0, a - 4):a + s + 4].astype(np.int32)
    if min(cut.shape) < s:
        return 0.0, 0.0
    across, down = np.abs(np.diff(cut, axis=1)), np.abs(np.diff(cut, axis=0))
    rim = min(across[8:-8, :9].max(1).mean(), across[8:-8, -9:].max(1).mean(), down[:9, 8:-8].max(0).mean(), down[-9:, 8:-8].max(0).mean())
    k = s // 8 + 4
    return float(rim), float(across[k:-k, k:-k].mean())


def fill(cv, np, gray, grid):
    """Welche Felder des Rasters sind belegt? Auch solche, deren Umriss unterging, und am Rand anschließende -> {(Spalte, Zeile)}."""
    seen = {}

    def look(q):
        if q not in seen:
            seen[q] = looks(cv, np, gray, grid["x"] + q[0] * grid["step"], grid["y"] + q[1] * grid["step"], grid["side"])
        return seen[q]
    clear = grid["clear"] = sorted(look(q)[0] for q in grid["cells"])[(len(grid["cells"]) - 1) // 3]        # das gewählte Feld leuchtet, es ist kein Maß
    out = {q for q in grid["cells"] if look(q)[1] > 1.2}
    around = (1, 0), (-1, 0), (0, 1), (0, -1)
    wide, high = max(c for c, _ in grid["cells"]), max(r for _, r in grid["cells"])
    todo = [(c, r) for c in range(wide + 1) for r in range(high + 1)]
    todo += [(c + dc, r + dr) for c, r in grid["cells"] for dc, dr in around]        # auch neben leeren: Oft ist nur das gewählte zu erkennen
    done = set(grid["cells"])
    while todo:
        q = todo.pop()
        if q in done:
            continue
        done.add(q)
        rim, inner = look(q)
        inside = 0 <= q[0] <= wide and 0 <= q[1] <= high      # außerhalb liegt vielleicht schon die Spielwelt: Dort ist überall gleich viel los
        if rim > (0.35 if inside else 0.6) * clear and inner > 1.2 and (inside or q[1] >= 0 and rim > 3 * inner):      # darüber steht die Überschrift
            out.add(q)
            todo += [(q[0] + dc, q[1] + dr) for dc, dr in around]
    return out


def empty(cv, np, gray, g, q):
    """Leeres Feld in einem Spiel, in dem nur diese einen Rand haben? Durch das Feld scheint die Welt, deshalb zählt der Rand im Verhältnis dazu, was
    darin zu sehen ist: in Conan bei leeren ab 32, bei belegten höchstens 18. Das gewählte leuchtet (Rand 152, sonst 68), sein Rand zählt nur bis 70;
    der unter der Maus ist etwas größer, darum mehrere Größen."""
    for side in (g["side"], 0.87 * g["step"], 0.94 * g["step"], 0.98 * g["step"]):
        rim, inner = looks(cv, np, gray, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], side)
        if rim > 30 and inner < max(1.2, min(rim, 70) / 25):
            return True
    return False


def bare(cv, np, gray, grids):
    """Haben hier nur die leeren Felder einen Rand? Dann gilt in diesen Rastern als belegt, was ohne Rand dazwischen liegt -> ja/nein. Andere
    Fenster daneben (Herstellen, Ausrüstung) dürfen anders aussehen, sie bekommen kein "bare".
    "free": so viele Felder des Rasters sind leer. Nur bei ja ändert sich grids, sonst rechneten andere Spiele mit den zusammengelegten Rastern weiter."""
    given, grids, tops = grids, [dict(g) for g in grids], []
    for g in [g for g in grids if g["y"] < 0.7 * gray.shape[0]]:
        free = [q for q in g["cells"] if empty(cv, np, gray, g, q)]
        g["free"] = len(free)
        if len(g["cells"]) >= 4 and len(free) >= 0.5 * len(g["cells"]):           # vor hellem Hintergrund hat auch manches belegte einen Umriss
            rims = [max(looks(cv, np, gray, g["x"] + c * g["step"], g["y"] + r * g["step"], s)[0] for s in (g["side"], 0.94 * g["step"])) for c, r in free]
            g["bare"], g["clear"] = True, float(np.median(rims))
            tops.append(g)
    for g in [g for g in grids if tops and g["y"] < 0.7 * gray.shape[0]]:       # ein Fenster, zwei Raster: gleiche Größe, und die Felder liegen in einer Flucht
        for o in tops:
            c, r = (g["x"] - o["x"]) / o["step"], (g["y"] - o["y"]) / o["step"]
            if o is not g and abs(g["step"] - o["step"]) < 0.01 * o["step"] and max(abs(c - round(c)), abs(r - round(r))) < 0.08 and \
                    0 <= round(c) <= max(c for c, _ in o["cells"]) + 1 and abs(round(r)) <= max(r for _, r in o["cells"]) + 1:
                cells = o["cells"] | {(a + round(c), b + round(r)) for a, b in g["cells"]}
                up = min(b for _, b in cells)
                o["cells"], o["y"] = {(a, b - up) for a, b in cells}, o["y"] + up * o["step"]
                tops = [e for e in tops if e is not g]
                grids = [e for e in grids if e is not g]
                break
    for g in tops:
        wide, high = max(c for c, _ in g["cells"]), max(r for _, r in g["cells"])
        g["filled"] = {(c, r) for c in range(wide + 1) for r in range(high + 1) if stuff(cv, np, gray, g, (c, r))}
    # Belegtes ohne Rand muss es geben (sonst sagt es nichts, z. B. zwei leere Fenster), mit Rand nur wenige: das gewählte, das unter der Maus, unter dem Schild.
    # In anderen Spielen hat jeder Platz einen, und fast leere Kisten sähen sonst genauso aus
    rims = [max(looks(cv, np, gray, g["x"] + c * g["step"], g["y"] + r * g["step"], s * g["step"])[0] for s in (0.94, 0.98)) / g["clear"]
            for g in tops for c, r in g["filled"] if dark(np, gray, g, (c, r))]
    ok = any(v < 0.5 for v in rims) and sum(v >= 0.5 for v in rims) <= max(2, len(rims) / 3)
    if ok:
        given[:] = grids
    return ok


def dark(np, gray, g, q):
    """Ist es hinter dem Ding so dunkel wie im leeren Feld? Neben dem Fenster und auf Knöpfen nicht. Gemessen am Abstand der Felder, nicht an ihrer
    Größe: Die ist je Bild etwas anders, und weiter außen liegt der leuchtende Rahmen des gewählten."""
    x, y, k, n = g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], 0.33 * g["step"], max(2, round(0.05 * g["side"]))
    spots = [gray[max(0, int(y + b * k) - n):int(y + b * k) + n, max(0, int(x + a * k) - n):int(x + a * k) + n] for a in (-1, 1) for b in (-1, 1)]
    return sum(s.size > 0 and np.median(s) < 16 for s in spots) >= 2


def stuff(cv, np, gray, g, q):
    """Liegt auf diesem Platz etwas, obwohl kein Rand zu sehen ist?"""
    return looks(cv, np, gray, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"])[1] > 1.2 and not empty(cv, np, gray, g, q)


def label(cv, np, gray, grids):
    """Kleines Schild mit dem Namen des Dings unter der Maus -> [(links, oben, rechts, unten)], höchstens eins."""
    tops = [g for g in grids if g.get("bare")]
    step, best = tops[0]["step"], None
    x0, y0 = max(0, int(min(g["x"] for g in tops) - step)), max(0, int(min(g["y"] for g in tops) - step))
    cut = gray[y0:int(max(g["y"] + max(r for _, r in g["cells"]) * step for g in tops) + 2 * step),
               x0:int(max(g["x"] + max(c for c, _ in g["cells"]) * step for g in tops) + 4 * step)]
    for lo, hi in ((15, 45), (30, 90)):
        for c in cv.findContours(cv.dilate(cv.Canny(cut, lo, hi), np.ones((3, 3), np.uint8)), cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv.boundingRect(c)
            if not (0.3 * step < h < 1.2 * step and 0.4 * step < w < 3.5 * step) or cv.contourArea(c) < 0.85 * w * h:
                continue
            k, inner = round(0.05 * step), cut[y:y + h, x:x + w]
            inner = inner[k:-k, k:-k]
            square = abs(w - h) < 0.2 * w and any(abs(d - round(d)) < 0.2 and abs(e - round(e)) < 0.2 for g in tops for d, e in [
                ((x0 + x + w / 2 - g["x"]) / step, (y0 + y + h / 2 - g["y"]) / step)])        # ein Feld, z. B. das gewählte
            if not square and 20 < np.median(inner) < 90 and 0.01 < (inner > 170).mean() < 0.4 and (not best or w * h > best[2] * best[3]):
                best = x, y, w, h
    return [(x0 + best[0], y0 + best[1], x0 + best[0] + best[2], y0 + best[1] + best[3])] if best else []


def window(cv, np, gray, grids):
    """Ein Hinweisfenster mit klarem Rand rundherum, das auch über mehreren Rastern liegen darf -> [(links, oben, rechts, unten)]."""
    top = [g for g in grids if g["y"] < 0.7 * gray.shape[0]]
    if not top:
        return []
    step = top[0]["step"]
    x0, y0 = max(0, int(min(g["x"] for g in top) - 3 * step)), max(0, int(min(g["y"] for g in top) - 1.5 * step))
    cut = gray[y0:int(y0 + 11 * step), x0:int(max(g["x"] + max(c for c, _ in g["cells"]) * step for g in top) + 11 * step)]        # vom Raster daneben ist vielleicht nichts zu sehen
    around, best = float(np.median(cut)), None
    spots = [(g["x"] + c * step - x0, g["y"] + r * step - y0) for g in top for c, r in g["cells"]]
    for c in cv.findContours(cv.dilate(cv.Canny(cut, 30, 90), np.ones((3, 3), np.uint8)), cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv.boundingRect(c)
        if min(w, h) < 2.5 * step or cv.contourArea(c) < 0.6 * w * h:
            continue
        # Oft hängt am Umriss noch ein Stück vom Feld dahinter oder vom Bild im Fenster: auf das Rechteck stutzen
        mask = np.zeros((h, w), np.uint8)
        cv.drawContours(mask, [c], -1, 1, -1, offset=(-x, -y))
        rows, cols = np.flatnonzero(mask.mean(1) > 0.6), np.flatnonzero(mask.mean(0) > 0.6)
        if min(len(rows), len(cols)) < 2.5 * step:
            continue
        full = mask[rows[0]:rows[-1] + 1, cols[0]:cols[-1] + 1]
        x, y, h, w = x + int(cols[0]), y + int(rows[0]), *full.shape
        if full.mean() < 0.85 or sum(x < a < x + w and y < b < y + h for a, b in spots) > 1:        # Felder sind darin zu sehen: Es ist die Kiste selbst
            continue
        if (not best or w * h > best[2] * best[3]) \
                and abs(float(np.median(cut[y + 8:y + h - 8, x + 8:x + w - 8])) - around) > 20:       # gemessen: Fenster ab 22, die Felder selbst bis 18
            best = x, y, w, h
    return [(x0 + best[0], y0 + best[1], x0 + best[0] + best[2], y0 + best[1] + best[3])] if best else []


def straight(cv, np, gray, step):
    """Lange gerade Kanten, eine Seite deutlich dunkler -> {"left", "right", "top", "bottom": [(Lage, von, bis)]}, das Dunkle liegt innen."""
    g, k, out = cv.blur(gray, (3, 3)).astype(np.int16), max(2, round(0.05 * step)), {}
    for name, down, sign in (("left", True, 1), ("right", True, -1), ("top", False, 1), ("bottom", False, -1)):
        d = np.zeros(g.shape, np.int16)
        if down:
            d[:, k:-k] = sign * (g[:, :-2 * k] - g[:, 2 * k:])
        else:
            d[k:-k] = sign * (g[:-2 * k] - g[2 * k:])
        near, long = (np.ones((n, 1) if down else (1, n), np.uint8) for n in (round(0.2 * step), round(2.5 * step)))
        mask = cv.morphologyEx(cv.morphologyEx((d > 8).astype(np.uint8), cv.MORPH_CLOSE, near), cv.MORPH_OPEN, long)
        out[name] = [(x + w / 2, y, y + h) if down else (y + h / 2, x, x + w) for x, y, w, h, _ in cv.connectedComponentsWithStats(mask)[2][1:]
                     if (w if down else h) < 0.4 * step]
    return out


def beside(cv, np, gray, grids, places):
    """Dunkles Hinweisfenster direkt neben einem der Plätze [(x, y)], erkannt an einer Seite und der Unter- oder Oberkante -> [(links, oben, rechts, unten)].
    Die anderen Ränder gehen vor der Spielwelt oft unter."""
    tops = [g for g in grids if g["y"] < 0.7 * gray.shape[0]]
    if not tops or not places:
        return []
    step, side = tops[0]["step"], tops[0]["side"]
    xs, ys = [x for x, _ in places], [y for _, y in places]
    a, b = max(0, int(min(xs) - 10 * step)), max(0, int(min(ys) - 1.5 * step))
    f, best = 40 / step, None                    # klein genug, um schnell zu sein
    small = cv.resize(gray[b:int(max(ys) + 11 * step), a:int(max(xs) + 11 * step)], None, fx=f, fy=f, interpolation=cv.INTER_AREA)
    if min(small.shape) < 120:
        return []
    cells = [(g["x"] + c * step, g["y"] + r * step) for g in tops for c, r in g["cells"]]
    rims = [looks(cv, np, gray, *p, side)[0] for p in cells]
    bright = [p for p, rim in zip(cells, rims) if rim > 0.5 * sorted(rims)[3 * len(rims) // 4]]        # andere scheinen nur durch das Fenster
    lines = straight(cv, np, small, 40)
    for wall, sign in (("left", 1), ("right", -1)):
        for x, y0, y1 in lines[wall]:
            def reach(z, least=100, gap=12):     # beginnt an dieser Seite und reicht weit genug hinein -> wie weit
                near, far = (z[1], z[2]) if sign > 0 else (z[2], z[1])
                return far if sign * (near - x) <= gap and sign * (far - x) > least else None
            if not any(-0.2 * step < sign * (a + x / f - px) - side / 2 < 0.3 * step and y0 / f - 0.8 * step < py - b < y1 / f + 0.8 * step for px, py in places):
                continue
            # Die Unterkante genau auf Höhe des Endes darf auch erst ein Stück weiter innen zu sehen sein
            low = [r for z in lines["bottom"] if (d := abs(z[0] - y1)) < 12 and (r := reach(z, gap=100 if d < 5 else 12)) is not None]
            # Darüber geht die Seite oft in die Kante eines Feldes über, und Felder scheinen durch: Die Linie, die am weitesten reicht, ist die
            # Oberkante. Eine sehr lange Seite zählt auch mit einem kurzen Stück davon
            above = [(sign * r, z[0], z) for z in lines["top"] if y0 - 12 <= z[0] <= y1 - 60 and (r := reach(z, 60 if y1 - y0 > 180 else 100)) is not None]
            high = max((t for t in above if t[0] > max(above)[0] - 12), key=lambda t: t[1])[2] if above else None
            top = high[0] if high else y0
            inner = [(z, r) for z in lines["top"] + lines["bottom"] if top + 40 < z[0] < y1 and (r := reach(z, gap=40)) is not None]
            split = any(sign * ((z[1] if sign > 0 else z[2]) - x) > 4 for z, _ in inner)        # Trennlinie, die erst im Fenster beginnt
            if not low and not (high and (y1 >= small.shape[0] - 12 or y1 - y0 > 180 and split)):       # lange Fenster gehen unten aus dem Ausschnitt
                continue
            ends = low + ([reach(high, 0)] if high else []) + [r for _, r in inner]
            far = max(ends) if sign > 0 else min(ends)
            q = tuple(int(v) for v in (a + min(x, far) / f, b + top / f, a + max(x, far) / f, b + y1 / f))
            free = sum(q[0] < x1 < q[2] and q[1] < y2 < q[3] for x1, y2 in bright)
            size = (q[2] - q[0]) * (q[3] - q[1])
            if free < 2 and (not best or size > best[0]):        # mehr Felder darin: Es ist die Kiste selbst
                best = size, q
    return [snap(np, gray, best[1], step)] if best else []


def snap(np, gray, q, step):
    """Ränder am vollen Bild genau legen: dorthin, wo sich die Helligkeit auf der ganzen Länge am stärksten ändert."""
    out, n = list(q), round(0.12 * step)
    for i in (1, 3, 0, 2):
        lo, hi = (out[1], out[3]) if i % 2 == 0 else (out[0], out[2])
        pad = (hi - lo) // 8
        a, b = max(0, q[i] - n), q[i] + n
        strip = gray[lo + pad:hi - pad, a:b] if i % 2 == 0 else gray[a:b, lo + pad:hi - pad].T
        if min(strip.shape) > 2:
            line = np.median(strip, axis=0).astype(np.int32)
            jump = np.abs(line[2:] - line[:-2])
            if jump.max() >= 8:
                out[i] = a + 1 + int(np.median(np.flatnonzero(jump == jump.max())))
    return tuple(out)


def windows(cv, np, gray, grids, places=()):
    """Fenster, die über den Rastern liegen (Hinweis beim Draufzeigen) -> [(links, oben, rechts, unten)], soweit sie das Raster verdecken.
    Ohne klaren Rand rundherum wird je Raster nur dort gesucht: Außerhalb ist so ein Fenster oft durchscheinend."""
    places = places or [(g["x"] + c * g["step"], g["y"] + r * g["step"]) for g in grids if g["y"] < 0.7 * gray.shape[0]
                        for c in range(max(c for c, _ in g["cells"]) + 2) for r in range(max(r for _, r in g["cells"]) + 2)]
    found, whole = beside(cv, np, gray, grids, places), window(cv, np, gray, grids)
    if found and not any(max(abs(p - q) for p, q in zip(found[0], w)) < 0.5 * grids[0]["step"] for w in whole):
        return found                             # der Umriss zeigt etwas anderes: Er ist oft nur ein Teil des Fensters
    # seine Teile unten zeigen die Kanten genauer
    out, wide = [], max((c for g in grids for c, _ in g["cells"]), default=0)
    for g, wide in [(g, w) for w in (wide, 11) for g in grids]:             # wie breit das Raster ist, weiß hier noch niemand
        step = g["step"]
        if wide == 11 and (out or whole):
            break
        if g["y"] > 0.7 * gray.shape[0]:
            continue
        right = min([g["x"] + (wide + 0.6) * step] + [o["x"] - 0.6 * step for o in grids if o["x"] > g["x"] + 2 * step and abs(o["y"] - g["y"]) < 3 * step])
        x0, y0 = max(0, int(g["x"] - 0.6 * step)), max(0, int(g["y"] - 0.6 * step))
        cut = gray[y0:int(g["y"] + (max(r for _, r in g["cells"]) + 8) * step), x0:int(right)]
        high, long = cut.shape
        if min(high, long) < 1.5 * step:
            continue
        edges = cv.dilate(cv.Canny(cut, 30, 90), np.ones((3, 3), np.uint8))
        edges[:2] = edges[-2:] = edges[:, :2] = edges[:, -2:] = 255
        for c in cv.findContours(edges, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
            x, y, w, h = cv.boundingRect(c)
            if min(w, h) < 1.25 * step or cv.contourArea(c) < 0.85 * w * h or w > 0.97 * long and h > 0.97 * high:
                continue
            # Es muss sich an einer senkrechten und einer waagerechten Seite deutlich von dem abheben, was daneben liegt
            k, j = round(0.12 * step), slice(y + h // 8, y + h - h // 8)
            i = slice(x + w // 8, x + w - w // 8)

            def step_at(inside, outside):
                return 0 if min(inside.shape + outside.shape) < 1 else abs(float(np.median(inside)) - float(np.median(outside)))
            side = max(step_at(cut[j, x + 4:x + 4 + k], cut[j, max(0, x - 4 - k):max(0, x - 4)]) if x > k else 0,
                       step_at(cut[j, x + w - 4 - k:x + w - 4], cut[j, x + w + 4:x + w + 4 + k]) if x + w < long - k else 0)
            level = max(step_at(cut[y + 4:y + 4 + k, i], cut[max(0, y - 4 - k):max(0, y - 4), i]) if y > k else 0,
                        step_at(cut[y + h - 4 - k:y + h - 4, i], cut[y + h + 4:y + h + 4 + k, i]) if y + h < high - k else 0)
            # Am Rand des Ausschnitts geht es weiter, solange es dort genauso dunkel ist
            rows, a, b = slice(y0 + j.start, y0 + j.stop), x0 + x, x0 + x + w
            if x <= 4:
                tone = float(np.median(cut[j, x + 4:x + 4 + k]))
                while a > 3 and abs(float(np.median(gray[rows, a - 3:a])) - tone) < 14:
                    a -= 3
            if x + w >= long - 4:
                tone = float(np.median(cut[j, x + w - 4 - k:x + w - 4]))
                while b < gray.shape[1] - 3 and abs(float(np.median(gray[rows, b:b + 3])) - tone) < 14:
                    b += 3
            q = a, y0 + y, b, y0 + y + h
            free = sum(q[0] < o["x"] + a * o["step"] < q[2] and q[1] < o["y"] + b * o["step"] < q[3] for o in grids for a, b in o["cells"])
            if min(side, level) >= 15 and free < 2 and not any(abs(q[0] - o[0]) + abs(q[1] - o[1]) + abs(q[2] - o[2]) + abs(q[3] - o[3]) < step for o in out):
                out.append(q)
    for a, b, c, d in whole:
        parts = [(max(a, o[0]), max(b, o[1]), min(c, o[2]), min(d, o[3]), 0.6 * (o[2] - o[0]) * (o[3] - o[1])) for o in out]
        out = whole + [o[:4] for o in parts if o[2] > o[0] and (o[2] - o[0]) * (o[3] - o[1]) > o[4]]
    return out


def icon(cv, img, x, y, side):
    """Feld um die Mitte (x, y) als Bild von SIDE Punkten Kantenlänge."""
    a, b, s = round(x - side / 2), round(y - side / 2), round(side)
    cut = img[max(b, 0):b + s, max(a, 0):a + s]
    return cv.resize(cut, (SIDE, SIDE), interpolation=cv.INTER_AREA) if cut.shape[0] > s // 2 < cut.shape[1] else None


def vectors(cv, np, icons, shifts=((0, 0),)):
    """Symbole vergleichbar machen -> (Anzahl * Verschiebungen, Werte). Zahl unten rechts, Zeichen oben rechts und Rand zählen nicht, Helligkeit auch nicht."""
    m = np.zeros((SIDE, SIDE), bool)
    m[7:57, 7:57] = True
    m[38:, 26:] = m[:17, 44:] = False
    out = []
    for q in icons:
        q = cv.GaussianBlur(q, (3, 3), 0).astype(np.float32)
        for by in shifts:
            v = np.roll(q, by, (0, 1))[m]
            v = (v - v.mean(0)).ravel()
            out.append(v / max(1e-6, float(np.sqrt((v * v).sum()))))
    return np.array(out, np.float32).reshape(len(out), -1)


SHIFTS = [(dy, dx) for dy in (-1, 0, 1) for dx in (-1, 0, 1)]


def distances(cv, np, icons, known):
    """Wie verschieden Symbole sind: 0 = gleich -> (Anzahl icons, Anzahl known)."""
    if not icons or not known:
        return np.full((len(icons), len(known)), 2.0)
    d = 1 - vectors(cv, np, icons, SHIFTS) @ vectors(cv, np, known).T
    return d.reshape(len(icons), len(SHIFTS), len(known)).min(1)


def digits(cv, np, img, x, y, side):
    """Freigestellte Zahl unten rechts im Feld -> (Bild mit heller Schrift, Anzahl Ziffern), None ohne Zahl oder "?", wenn sie nicht sauber zu trennen ist."""
    s = side
    a, b = x - s / 2, y - s / 2
    cut = img[max(0, int(b + 0.55 * s)):int(b + 0.99 * s), max(0, int(a + 0.2 * s)):int(a + 0.99 * s)].astype(np.int32)
    if cut.size == 0:
        return None
    light = np.clip((cut.min(2) - 140) * 3, 0, 255).astype(np.uint8)
    high, wide = light.shape
    n, lab, st, _ = cv.connectedComponentsWithStats((light > 80).astype(np.uint8), connectivity=8)
    parts = [(st[i], i) for i in range(1, n) if 0.095 * s <= st[i][3] <= 0.27 * s and 0.03 * s <= st[i][2] <= 0.2 * s and st[i][4] >= 0.0022 * s * s
             and st[i][0] > 0 and st[i][1] > 0 and st[i][0] + st[i][2] < wide and st[i][1] + st[i][3] < high]
    box, keep = [], np.zeros_like(light)
    for q, i in sorted(parts, key=lambda p: -(p[0][0] + p[0][2])):
        if box and (box[-1][0] - q[0] - q[2] > 0.09 * s or abs(q[1] + q[3] / 2 - box[0][1] - box[0][3] / 2) > 0.09 * s):
            continue
        if not box and q[0] + q[2] < wide - 0.24 * s:
            continue
        box.append(q)
        keep[lab == i] = light[lab == i]
    if not box:
        # Etwas Helles, wo die letzte Ziffer stünde, aber zu groß oder am Rand: Vielleicht ist die Zahl mit dem Symbol verschmolzen
        near = [st[i] for i in range(1, n) if st[i][3] >= 0.095 * s and st[i][4] >= 0.0022 * s * s]
        zone = slice(round(0.17 * s), round(0.38 * s)), slice(wide - round(0.22 * s), wide - round(0.05 * s))
        return "?" if near and (light[zone] > 80).mean() > 0.35 else None
    # Klebt links noch etwas Helles an der Zahl, fehlt vielleicht eine Ziffer: lieber keine Menge als eine falsche
    left, top, low = min(q[0] for q in box), min(q[1] for q in box), max(q[1] + q[3] for q in box)
    if (light[top:low, max(0, left - round(0.075 * s)):left] > 150).sum() >= 0.0022 * s * s:
        return "?"
    return keep[min(q[1] for q in box):max(q[1] + q[3] for q in box), min(q[0] for q in box):max(q[0] + q[2] for q in box)], len(box)


SHEETS = (3, 2, 6), (3, 3, 6), (4, 4, 6), (6, 4, 6), (6, 3, 1)      # (so oft steht die Zahl nebeneinander, Vergrößerung, Abstand): Eine einzelne 4 liest Windows nur eng


def sheet(cv, np, found, times, zoom, gap=6):
    """Alle Zahlen untereinander auf ein weißes Blatt, jede mehrfach nebeneinander: Einzelne Ziffern übergeht Windows sonst."""
    row = 32 * zoom
    out = np.full((row * len(found) + 60, 1500), 255, np.uint8)
    for i, (g, _) in enumerate(found):
        f = zoom * min(1.0, 24 / g.shape[0], 58 / g.shape[1])
        g, x, y = cv.resize(g, None, fx=f, fy=f, interpolation=cv.INTER_CUBIC), 60, i * row + 30
        for _ in range(times):
            if x + g.shape[1] > 1490:
                break
            out[y:y + g.shape[0], x:x + g.shape[1]] = 255 - g
            x += g.shape[1] + gap * zoom
    return out, row


def amounts(found, pages):
    """Gelesene Blätter -> je Zahl die Menge oder None. found: wie von digits(), pages: [(Zeilen der Texterkennung, Höhe, Zeilenhöhe)].
    Es zählt nur, was so viele Ziffern hat wie das Bild und sich in der Zeile wiederholt."""
    votes = [{} for _ in found]
    for lines, high, row in pages:
        texts = [[] for _ in found]
        for z in sorted(lines or [], key=lambda z: z["x"]):
            i = int((z["y"] + z["h"] / 2) * high - 20) // row
            if 0 <= i < len(found):
                texts[i].append(z["t"])
        for i, t in enumerate(texts):
            t = re.sub(r"\D", "", re.sub("[oO]", "0", re.sub("[ilI|!]", "1", " ".join(t))))
            n = found[i][1]
            for k in range(0, len(t) - n + 1, n):
                votes[i][t[k:k + n]] = votes[i].get(t[k:k + n], 0) + 1
    out = []
    for v in votes:
        best = sorted(v.items(), key=lambda e: -e[1])[:2]
        out.append(int(best[0][0]) if best and best[0][0][0] != "0" and best[0][1] >= 2 and (len(best) < 2 or best[0][1] >= 2 * best[1][1]) else None)
    return out


def known(places):
    """Ein Raster mit nur einem Feld aus den schon bekannten Plätzen, damit die Maße stimmen."""
    gaps = sorted(q[0] - p[0] for p, q in zip(sorted(places, key=lambda p: (p[1], p[0])), sorted(places, key=lambda p: (p[1], p[0]))[1:]) if abs(p[1] - q[1]) < 2)
    if not gaps:
        return []
    step, (x, y) = gaps[len(gaps) // 2], min(places, key=lambda p: (p[1], p[0]))
    return [{"x": x, "y": y, "step": step, "side": 0.9 * step, "cells": {(0, 0)}}]


def scan(cv, np, img, places=()):
    """Raster in einem Bild (BGR) -> (Raster mit belegten Feldern, Fenster darüber). places: Mitten der Plätze, wenn schon bekannt."""
    gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
    grids = lattices(np, squares(cv, np, gray))
    if not grids and places:                     # ein großes Fenster lässt oft zu wenige Felder übrig
        grids = known(places)
    if bare(cv, np, gray, grids):
        over = label(cv, np, gray, grids)
        for g in grids:                          # was unter dem Schild liegt, ist nur dessen Schrift; das Feld unter der Maus schaut noch heraus
            g["filled"] = {q for q in g["filled"] if not covered(g, q, over)} if g.get("bare") else fill(cv, np, gray, g)
        return grids, over
    for g in grids:
        g.pop("bare", None)
    over = windows(cv, np, gray, grids, places)
    for g in grids:
        g["filled"] = fill(cv, np, gray, g)
    return grids, over


def covered(g, q, over):
    """Liegt ein Fenster über diesem Feld?"""
    x, y, h = g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], 0.5 * g["side"]
    return any(x + h > a + 2 and x - h < c - 2 and y + h > b + 2 and y - h < d - 2 for a, b, c, d in over)


def similar(title, names):
    """Heißt es (bis auf Lesefehler) wie eins davon?"""
    def plain(t):
        return re.sub(r"\W", "", t).casefold()
    return any(plain(n) and SequenceMatcher(None, plain(title), plain(n), autojunk=False).ratio() > 0.8 for n in names)


def mine(title, *own):
    """Ist das die Überschrift des Rucksacks? own: wie er in diesem Spiel zuletzt hieß und was der Nutzer als seine Überschrift gezeigt hat."""
    return bool(OWN.search(title)) or similar(title, own)


def laid(heads, bag, grids, limit, frames):
    """Wie headed(), wenn nur leere Felder einen Rand haben: Jedes Fenster hat seine eigene Höhe, und volle Reihen am Rand sind nicht zu sehen.
    Wo die erste Reihe und wie breit das Fenster ist, steht in frames ({"own": {"top", "half", "rows"}, "box": [je Breite eins]}, in Feldern ab der Überschrift)."""
    boxes = sorted(frames.get("box", []), key=lambda f: f["half"])
    found, step = [], bag["step"]
    for i, z in enumerate(heads):
        left, own = heads[i - 1]["cx"] if i else float("-inf"), z is bag["head"]
        g = max((g for g in grids if g.get("bare") and abs(g["step"] - step) < 0.06 * step and z["cy"] < g["y"] < limit
                 and left < g["x"] - 0.5 * step < z["cx"]), key=lambda g: g["x"], default=None)
        f = frames.get("own") if own else boxes[-1] if boxes else None
        if g:
            mid, top = (z["cx"] - g["x"]) / step, (g["y"] - z["cy"]) / step
            half = round(2 * max(max(c for c, _ in g["cells"]) - mid, mid)) / 2
            # Randspalten ohne leeres Feld sind nicht zu sehen: das nächstgrößere bekannte Fenster, dessen Spalten genau hier liegen
            f = next((f for f in ([frames["own"]] if own and "own" in frames else [] if own else boxes)
                      if f["half"] >= half - 0.1 and abs(f["half"] - mid - round(f["half"] - mid)) < 0.25), None)
            half = f["half"] if f else half
            up = round(top - f["top"]) if f and abs(top - f["top"] - round(top - f["top"])) < 0.2 else 0
            fits = abs(half - mid - round(half - mid)) < 0.25
            g["off"], g["cols"] = (round(half - mid) if fits else 0, max(0, up)), round(2 * half) + 1 if fits else 0
            g["rows"] = max(r for _, r in g["cells"]) + 1 + g["off"][1]
            if fits:
                g["frame"] = {"top": top - g["off"][1], "half": half, "rows": g["rows"]}
            if own and f:                        # es ist immer dasselbe Fenster, eine Kiste kann kleiner sein
                g["rows"] = max(g["rows"], f["rows"])
            elif f:
                g["deep"] = f["rows"]            # so tief war so ein Fenster schon: Darunter liegen vielleicht noch ganz volle Reihen, siehe read()
        elif f and (MARK.search(z["t"]) or not any(not o.get("bare") and o.get("free", 0) < len(o["cells"]) and len(o["cells"]) > 2 and left < o["x"] - 0.5 * step < z["cx"] and z["cy"] < o["y"] < limit for o in grids)):
            # (fast) kein leeres Feld: voll. Stehen darin andere Felder, ist es keine Kiste, außer sie heißt so
            g = {"x": z["cx"] - f["half"] * step, "y": z["cy"] + f["top"] * step, "step": step, "side": bag["side"], "clear": bag["clear"], "bare": True,
                 "cells": set(), "filled": set(), "off": (0, 0), "cols": round(2 * f["half"]) + 1, "rows": f["rows"]}
        found.append((z["t"], g, own))
    return found


def headed(grids, lines, limit=float("inf"), own="", frames=None, taught=()):
    """Raster und Überschriften -> [(Text, Raster oder None, ist der Rucksack)], nur wenn der Rucksack dabei ist: Sonst ist es ein Händler, ein Menü oder
    die Schnellleiste. lines: gelesene Zeilen mit "x", "y", "w", "h" in Punkten.
    Ein Raster ohne Felder ("cells" leer) ist wohl eine leere Kiste, None heißt, dass ihre Plätze nicht zu bestimmen sind."""
    out = []
    for g in grids:
        for z in lines:
            z = dict(z, cx=z["x"] + z["w"] / 2, cy=z["y"] + z["h"] / 2)
            if letters(z["t"]) >= 3 and 0.55 < (g["y"] - z["cy"]) / g["step"] < 2.4 + g.get("bare", 0) * HIDDEN and -0.5 < (z["cx"] - g["x"]) / g["step"] < 12:
                out.append((z["cx"] - g["x"], z, g))
    name, simple = own, any(g.get("bare") for g in grids)
    if simple:                                   # daneben stehen vielleicht Ausrüstung und Herstellen, darüber die Reiter des Menüs („Inventory“, „Map“ …)
        out = [e for e in out if e[2].get("bare") and sum(letters(z["t"]) >= 3 and abs(z["y"] + z["h"] / 2 - e[1]["cy"]) < 0.3 * e[2]["step"] for z in lines) < 5]
    own = sorted((e for e in out if mine(e[1]["t"], name, *taught)), key=lambda e: (not OWN.fullmatch(e[1]["t"].strip()), e[1]["cx"], e[0]))        # eine Kiste kann „Tasche Erz“ heißen
    if not own and simple:                       # der Rucksack heißt wie die Figur: das einzige Fenster neben einer Kiste mit #
        tags = [e for e in out if MARK.search(e[1]["t"])]
        own = [e for e in out if tags and not MARK.search(e[1]["t"]) and abs(e[1]["cy"] - tags[0][1]["cy"]) < 0.3 * e[2]["step"]
               and 0.6 < e[1]["h"] / tags[0][1]["h"] < 1.6 and -0.5 < e[0] / e[2]["step"]]
        own = [e for e in own if e[0] / e[2]["step"] < max(c for c, _ in e[2]["cells"]) + 0.5] or own       # nicht „FPS 60“ rechts daneben
        if not tags:                             # oder ohne Kiste: Derselbe Name steht mittig über den Feldern und noch einmal daneben, über der Figur
            own = [e for e in out if abs(e[0] / e[2]["step"] - max(c for c, _ in e[2]["cells"]) / 2) < 0.4
                   and sum(similar(z["t"], [e[1]["t"]]) and abs(z["y"] + z["h"] / 2 - e[1]["cy"]) < 0.3 * e[2]["step"] for z in lines) == 2]
        own = sorted(own, key=lambda e: e[0]) if len({e[1]["cx"] for e in own}) == 1 else []
    if not own:
        return []
    _, head, bag = own[0]
    heads = [z for z in ({**z, "cx": z["x"] + z["w"] / 2, "cy": z["y"] + z["h"] / 2} for z in lines)
             if letters(z["t"]) >= 3 and abs(z["cy"] - head["cy"]) < 0.3 * bag["step"] and 0.6 < z["h"] / head["h"] < 1.6]
    heads = sorted(heads, key=lambda z: z["cx"])
    if simple:
        bag["head"] = next(z for z in heads if z["cx"] == head["cx"])
        return laid(heads, bag, grids, limit, frames or {})
    down = [(g, (g["y"] - bag["y"]) / bag["step"]) for g in grids if abs(g["step"] - bag["step"]) < 0.06 * bag["step"] and g["y"] < limit]
    level = [g for g, d in down if abs(d - round(d)) < 0.12]       # auch eine Zeile tiefer: Die erste kann leer sein
    found = []
    for i, z in enumerate(heads):                # das Raster unter der Überschrift beginnt links von ihrer Mitte, aber nicht schon unter der vorigen
        left = heads[i - 1]["cx"] if i else float("-inf")
        g = max((g for g in level if left < g["x"] - 0.5 * g["step"] < z["cx"]), key=lambda g: g["x"], default=None)
        found.append((z["t"], g, g is bag))
    # Plätze zählen von der Ecke des Fensters aus, nicht vom ersten belegten Feld. Die Überschrift steht über der Mitte, das ergibt die Breite
    mids = [(z["cx"] - g["x"]) / g["step"] for z, (_, g, _) in zip(heads, found) if g]
    ends = [max(max(c for c, _ in g["cells"]) - m, m) for m, (_, g, _) in zip(mids, [e for e in found if e[1]])]
    half = max([(head["cx"] - bag["x"]) / bag["step"]] + ends)              # von der Mitte bis zum äußersten Feld
    half = round(2 * half) / 2
    for m, g in zip(mids, [g for _, g, _ in found if g]):
        left = half - m
        fits = abs(left - round(left)) < 0.2 and 1 <= 2 * half < 20
        g["off"] = round(left) if fits else 0, max(0, round((g["y"] - bag["y"]) / bag["step"]))
        g["cols"] = round(2 * half) + 1 if fits else 0
    for i, (z, (t, g, own)) in enumerate(zip(heads, found)):
        if not g and bag.get("cols"):            # kein Umriss gefunden: Die Plätze liegen so wie beim Rucksack
            found[i] = t, {"x": z["cx"] - half * bag["step"], "y": bag["y"] - bag["off"][1] * bag["step"], "step": bag["step"], "side": bag.get("side"),
                           "clear": bag.get("clear"), "cells": set(), "filled": set(), "off": (0, 0), "cols": bag["cols"]}, own
    # Hat der Rucksack kein Raster, ein anderes Wort daneben aber schon, ist es die Reiterleiste eines Menüs
    return found if any(own and mine(t, *taught) for t, _, own in found) else []


def glow(np, gray, z):
    """So hell ist diese Schrift, 0 bis 255."""
    x, y = max(0, int(z["x"])), max(0, int(z["y"]))
    box = gray[y:max(y, int(z["y"] + z["h"])), x:max(x, int(z["x"] + z["w"]))]
    return float(np.percentile(box, 95)) if box.size else 0.0


def tabbed(grids, lines, limit, *names):
    """Wie headed() für ein Menü, in dem über den Feldern nichts steht: Den Rucksack nennt nur der Reiter in der Leiste ganz oben, und der leuchtet.
    lines brauchen dafür "glow". Gemessen in Enshrouded: der gewählte 255, die anderen 156 bis 160."""
    for z in lines:
        if not mine(z["t"], *names) or letters(z["t"]) < 3:
            continue
        cy = z["y"] + z["h"] / 2
        bar = [o["glow"] for o in lines if o is not z and letters(o["t"]) >= 3 and abs(o["y"] + o["h"] / 2 - cy) < 0.5 * z["h"] and 0.6 < o["h"] / z["h"] < 1.6]
        near = [g for g in grids if not g.get("bare") and g["filled"] and g["y"] < limit and 0.55 < (g["y"] - cy) / g["step"] < 2.4]
        if len(bar) < 3 or z["glow"] < 1.25 * max(bar) or not near:
            continue
        bag = max(near, key=lambda g: len(g["filled"]))
        # Spalten wie die Schnellleiste darunter: Im Rucksack ist die äußerste vielleicht leer
        same = [(round((g["x"] - bag["x"]) / bag["step"]), g) for g in grids if abs(g["step"] - bag["step"]) < 0.06 * bag["step"]
                and abs((g["x"] - bag["x"]) / bag["step"] - round((g["x"] - bag["x"]) / bag["step"])) < 0.12]
        left = min(c for c, _ in same)
        above = max(0, round((bag["y"] - cy) / bag["step"]) - 1)            # die oberste Reihe ist leer: Sie beginnt einen Schritt unter den Reitern
        bag["off"], bag["cols"] = (-left, above), 1 + max(c + max(k for k, _ in g["cells"] | g["filled"]) for c, g in same) - left
        return [(z["t"], bag, True)]
    return []


def scattered(cv, np, gray, g, over, limit):
    """Belegte Plätze, die abseits der anderen liegen: jeden Platz des Fensters prüfen -> {(Spalte, Zeile)} in der Zählung des Rasters."""
    if not g["cols"]:
        return set()
    if g.get("bare"):
        every = {(c - g["off"][0], r - g["off"][1]) for c in range(g["cols"]) for r in range(g["rows"])}
        return {q for q in every - g["filled"] if g["y"] + q[1] * g["step"] < limit and not covered(g, q, over) and stuff(cv, np, gray, g, q) and dark(np, gray, g, q)}
    if not g["cells"]:                           # Lage nur aus der Überschrift geschätzt: ein paar Punkte daneben suchen
        x, tries = g["x"], []
        for k in (0, 1, -1, 2, -2, 3, -3, 4, -4):
            g["x"], g["cells"] = x + k * 0.03 * g["step"], {None}
            got = scattered(cv, np, gray, g, over, limit)
            tries.append((sum(looks(cv, np, gray, g["x"] + c * g["step"], g["y"] + r * g["step"], g["side"])[0] for c, r in got), -abs(k), g["x"], got))
        (_, _, g["x"], got), g["cells"] = max(tries, key=lambda t: t[:2]), set()
        return got
    out = set()
    for r in range(-g["off"][1], int((limit - g["y"]) / g["step"])):
        for q in ((c, r) for c in range(-g["off"][0], g["cols"] - g["off"][0])):
            if q in g["filled"] or covered(g, q, over):
                continue
            rim, inner = looks(cv, np, gray, g["x"] + q[0] * g["step"], g["y"] + r * g["step"], g["side"])
            if rim > 0.5 * g["clear"] and inner > 1.2 and rim > 2.5 * inner:
                out.add(q)
    return out


def pointed(cv, np, gray, over, panels):
    """Zu welchem Feld gehört das Fenster? Es liegt direkt daneben, und das Feld ist hervorgehoben -> (Nr. in panels, Feld, Fenster) oder None."""
    if any(g and g.get("bare") for _, g, _ in panels):        # die Ecke des Schilds liegt im Feld unter der Maus, und das hat einen Rahmen bekommen
        def off(g):                              # wie weit liegt die Ecke neben den Feldern? Breite und Höhe sind manchmal noch nicht ganz bekannt
            c, r = ((over[0][k] - g[a]) / g["step"] for k, a in ((0, "x"), (1, "y")))
            return max(-c, c - max((c for c, _ in g["cells"]), default=0), 0)
        for i, g in sorted(((i, g) for i, (_, g, _) in enumerate(panels) if over and g and g.get("bare")), key=lambda p: off(p[1]))[:1]:
            if over:
                c, r = ((over[0][k] - g[a]) / g["step"] for k, a in ((0, "x"), (1, "y")))
                q = round(c), round(r)
                rim = max(looks(cv, np, gray, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], s * g["step"])[0] for s in (0.94, 0.98, 1.01, 1.03))
                if max(abs(c - q[0]), abs(r - q[1])) < 0.48 and rim > 0.35 * g["clear"]:
                    return i, q, over[0]
        return None
    found = {}
    for a, b, c, d in sorted(over, key=lambda o: (o[2] - o[0]) * (o[3] - o[1])):        # das größte gewinnt, manche sind nur ein Stück davon
        for i, (_, g, _) in enumerate(panels):
            for q in g["filled"] if g else ():
                x, y, h = g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], 0.5 * g["side"]
                gap = max(a - x - h, x - h - c, b - y - h, y - h - d)
                if -0.2 * g["step"] < gap < 0.3 * g["step"]:
                    even = min(abs(x - h - a), abs(x + h - c), abs(y - h - b), abs(y + h - d)) / g["step"]        # schließt mit einer Kante des Fensters ab
                    found[i, q] = looks(cv, np, gray, x, y, g["side"])[0], min(even, found.get((i, q), (0, 9))[1]), (a, b, c, d)
    if not found:
        return None
    top = max(f[0] for f in found.values())
    usual = sorted(looks(cv, np, gray, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"])[0] for _, g, _ in panels if g for q in g["filled"])
    lit = sorted((even, k) for k, (rim, even, _) in found.items() if rim > 0.7 * top)       # neben dem Feld unter der Maus leuchtet manchmal noch ein gewähltes
    if top < 1.5 * usual[len(usual) // 2]:
        # Es leuchtet nur etwas. Das reicht, wenn es genau mit dem Fenster abschließt und daneben nichts ähnlich hell ist, sonst lieber kein Name
        # als der falsche. Gemessen: Feld unter der Maus ab 1,39, seltene Dinge haben von sich aus bis 1,31
        clear = [k for k, (rim, even, _) in found.items() if rim == top and even < 0.1 and sum(f[0] > 0.8 * top for f in found.values()) == 1]
        return (*clear[0], found[clear[0]][2]) if clear and top > 1.35 * usual[len(usual) // 2] else None
    return (*lit[0][1], found[lit[0][1]][2]) if len(lit) == 1 or lit[0][0] < 0.15 and lit[1][0] > 0.3 else None


def recognize(cv, pics, ocr, folder):
    """Bilder kurz ablegen und lesen lassen -> je Bild Zeilen."""
    run = f"{time.time_ns()}-{threading.get_ident()}"        # Kisten und Rezepte lesen gleichzeitig, jeder braucht eigene Dateien
    files = [folder / f"lesen-kiste-{run}-{i}.png" for i in range(len(pics))]
    try:
        for f, p in zip(files, pics):
            f.write_bytes(cv.imencode(".png", p, [cv.IMWRITE_PNG_COMPRESSION, 1])[1].tobytes())
        return ocr(files)
    finally:
        for f in files:
            f.unlink(missing_ok=True)


def spread(cv, window, img):
    """Hinweisfenster, etwas vergrößert: So las Windows alle Namen richtig, unvergrößert wurde aus „Twigs“ ein „Twios“."""
    a, b, c, d = window
    return cv.resize(img[b:d, a:c], None, fx=1.5, fy=1.5, interpolation=cv.INTER_CUBIC)


def bold(np, pic):
    """Nur die helle Schrift, schwarz auf weiß: Reicht das Bild des Dings bis in seinen Namen, wird aus „Scroll“ sonst „Sc PII“."""
    return 255 - np.clip((pic.astype(np.int32).min(2) - 140) * 3, 0, 255).astype(np.uint8)


def named(plain, clear):
    """Name aus beiden Fassungen des Fensters. Farbige Schrift fehlt in der hellen, dann gilt die andere."""
    (a, one), (b, two) = called(plain), called(clear)
    if a and b and abs(one["y"] - two["y"]) > 0.05:
        # Hat eine Fassung die Titelzeile verloren, kennt die andere auch die Zeile, die jene für den Titel hält, und der Name steht
        # größer geschrieben am selben Rand. Sonst ist es vielleicht Zeichensalat vom Bild: lieber kein Name als ein falscher
        name, up, low, lines = (a, one, two, plain) if one["y"] < two["y"] else (b, two, one, clear)
        known = any(SequenceMatcher(None, z["t"], low["t"], autojunk=False).ratio() > 0.6 for z in lines)
        more = sorted((up["h"] / low["h"], size(up) / size(low)))        # je nach Buchstaben stimmt das eine oder das andere besser
        return name if known and more[0] > 1.02 and more[1] > 1.15 and abs(up["x"] - low["x"]) < 0.03 else ""
    if a[:-1] == b[:-1] and {a[-1:], b[-1:]} == {"1", "I"}:     # eine einzelne römische Eins, von einer Fassung richtig gelesen
        return a[:-1] + "I"
    number = [re.findall(r" ([IVX]+)$", t) for t in (a, b)]
    if number[1] and not number[0] and b.startswith(a):      # nur in einer Fassung ist die Zahl zu lesen
        return b
    other = a.startswith(b) or number[0] != number[1] or SequenceMatcher(None, a, b, autojunk=False).ratio() < 0.8       # abgeschnitten oder eine andere Zeile
    return b if b and not (a and other) else a


def signed(plain, clear):
    """Name von einem kleinen Schild: Dort steht nichts anderes, manchmal in zwei Zeilen. Beide Fassungen müssen sich einig sein."""
    a, b = (" ".join(" ".join(z["t"] for z in sorted(lines or [], key=lambda z: z["y"])).split()) for lines in (plain, clear))
    for long, short in ((a, b), (b, a)):         # nur in einer Fassung steht noch die Nummer (Admins sehen sie)
        if letters(short) >= 2 and long.startswith(short + " ") and long[len(short) + 1:].isdigit():
            return long
    if letters(b) < 2 or letters(a) and SequenceMatcher(None, a.casefold(), b.casefold(), autojunk=False).ratio() < 0.8:
        return ""
    return b


def called(lines):
    """Name eines Dings aus den Zeilen des Hinweisfensters -> (Name, seine Zeile). Römische Zahlen am Ende liest Windows gern als 11 oder 111."""
    lines = [z for z in lines or [] if letters(z["t"]) >= 3]
    name = title(lines)
    line = next((z for z in lines if " ".join(z["t"].split())[:20] == name[:20]), None)
    return re.sub(r"(?<= )[1Il]{2,3}$", lambda m: "I" * len(m[0]), re.sub(r"[\s—–_-]+$", "", name)), line


def spots(cv, np, gray, grids, over, places):
    """Belegte Plätze als lauter einzelne Raster: Neben einem großen Fenster ist von der Kiste oft nur noch das Feld unter der Maus zu sehen."""
    step, side = grids[0]["step"], grids[0]["side"]
    one = [{"x": x, "y": y, "step": step, "side": side, "filled": {(0, 0)}} for x, y in places]
    return [g for g in one if not any(o[0] < g["x"] < o[2] and o[1] < g["y"] < o[3] for o in over) and looks(cv, np, gray, g["x"], g["y"], side)[1] > 1.2]


def hints(cv, np, imgs, ocr, folder, area=None, places=()):
    """Nur die Hinweisfenster mehrerer Bilder lesen, viel schneller als read(). area: (links, oben, rechts, unten), wo die Kisten stehen
    -> ([(Symbol, Name)], Fenster im letzten Bild, ist der letzte Name aus dem letzten Bild)."""
    icons, pics, over, pic, small = [], [], [], None, []
    for img in imgs:
        a, b, c, d = area or (0, 0, img.shape[1], img.shape[0])
        cut = img[b:d, a:c]
        here = [(x - a, y - b) for x, y in places]
        grids, over = scan(cv, np, cut, here)
        gray = cv.cvtColor(cut, cv.COLOR_BGR2GRAY)
        at = over and pointed(cv, np, gray, over, [("", g, False) for g in grids])
        if over and not at and here and not any(g.get("bare") for g in grids):
            grids = spots(cv, np, gray, grids, over, here)
            at = pointed(cv, np, gray, over, [("", g, False) for g in grids])
        pic = None
        if at:
            g, q = grids[at[0]], at[1]
            pic = icon(cv, cut, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"])
            if pic is not None:
                icons.append(pic)
                small.append(bool(g.get("bare")))
                pics.append(spread(cv, at[2], cut))
                pics.append(bold(np, pics[-1]))
        over = [(o[0] + a, o[1] + b, o[2] + a, o[3] + b) for o in over]
    texts = recognize(cv, pics, ocr, folder) if pics else []
    names = [(signed if s else named)(*p) for s, p in zip(small, zip(texts[::2], texts[1::2]))]
    return [(i, n) for i, n in zip(icons, names) if n], over, pic is not None and bool(names[-1])


def point(cv, np, img, at, ocr, folder, frames=None):
    """Der Nutzer tippt auf die Überschrift seines Rucksacks -> [(Text, (links, oben, rechts, unten) des Fensters)], die nächste zuerst."""
    grids, _ = scan(cv, np, img)
    high, wide = img.shape[:2]
    tops = [g for g in grids if g["y"] < 0.7 * high]
    if not tops:
        return []
    step = tops[0]["step"]
    y0, y1 = max(0, int(at[1] - step)), min(high, int(at[1] + step))
    page = recognize(cv, [img[y0:y1]], ocr, folder)[0] or []
    lines = [dict(z, x=z["x"] * wide, w=z["w"] * wide, y=y0 + z["y"] * (y1 - y0), h=z["h"] * (y1 - y0)) for z in page]

    def off(z):
        return max(z["x"] - at[0], at[0] - z["x"] - z["w"], 0) + max(z["y"] - at[1], at[1] - z["y"] - z["h"], 0)
    out = []
    for z in sorted((z for z in lines if off(z) < 0.5 * step and not MARK.search(z["t"])), key=off):      # mit # ist es eine Kiste
        panels = headed([dict(g) for g in grids], lines, 0.7 * high, "", frames, [z["t"]])
        g = next((g for t, g, own in panels if own and t == z["t"]), None)
        if g and g["cells"]:
            half, cols, rows = 0.5 * g["step"], max(c for c, _ in g["cells"]), max(r for _, r in g["cells"])
            out.append((" ".join(z["t"].split()), (min(g["x"] - half, z["x"]), z["y"], max(g["x"] + cols * g["step"] + half, z["x"] + z["w"]), g["y"] + rows * g["step"] + half)))
    return out


def read(cv, np, img, ocr, folder, own="", frames=None, taught=()):
    """Bild (BGR) lesen -> None ohne Rucksack oder {"panels": [{"title", "own", "cells": {(Spalte, Zeile): (Symbol, Menge)}, "hidden": ist etwas
    verdeckt}], "tip": (Nr., Feld, Name) oder None, "tipped": Symbol dazu}. Menge None = nicht lesbar, 1 = keine Zahl am Feld. ocr: Bilder -> Zeilen.
    own, frames: Name des Rucksacks und Maße der Fenster vom letzten Mal, siehe laid(); neue Maße stehen im Ergebnis. taught: gezeigte Überschriften."""
    grids, over = scan(cv, np, img)
    if not any(g["filled"] for g in grids):
        return None
    if (frames or {}).get("own") and not any(g.get("bare") for g in grids):
        return None                              # Maße gibt es nur aus Spielen ohne Rahmen um Belegtes: Das Fenster blendet gerade ein oder aus
    high, wide = img.shape[:2]
    tops = [g for g in grids if len(g["filled"]) > 0 and g["y"] < 0.7 * high]
    if not tops:
        return None
    y0, y1 = max(0, int(min(g["y"] - (2.4 + g.get("bare", 0) * HIDDEN) * g["step"] for g in tops))), int(max(g["y"] - 0.5 * g["step"] for g in tops))
    where = {id(g): n for n, g in enumerate(grids)}
    bad = set()

    def numbers(cells):
        """Zahlen an diesen Feldern freistellen -> ([(Feld, Zahl)], Blätter für die Texterkennung, [(Höhe, Zeilenhöhe)])."""
        nums = []
        for n, q in cells:
            g = grids[n]
            d = digits(cv, np, img, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"])
            if d == "?":
                bad.add((n, q))
            elif d:
                nums.append(((n, q), d))
        made = [sheet(cv, np, [d for _, d in nums], *how) for how in SHEETS] if nums else []
        return nums, [p for p, _ in made], [(p.shape[0], row) for p, row in made]

    def result(nums, pages, rows):
        return dict(zip([k for k, _ in nums], amounts([d for _, d in nums], [(p, h, row) for p, (h, row) in zip(pages, rows)])))
    nums, sheets, rows = numbers([(where[id(g)], q) for g in tops for q in sorted(g["filled"], key=lambda q: (q[1], q[0])) if not covered(g, q, over)])
    pics = [img[y0:y1], *sheets]
    if over:
        pics.append(spread(cv, max(over, key=lambda o: (o[2] - o[0]) * (o[3] - o[1])), img))
        pics.append(bold(np, pics[-1]))
    pages = recognize(cv, pics, ocr, folder)
    lines = [dict(z, x=z["x"] * wide, w=z["w"] * wide, y=y0 + z["y"] * (y1 - y0), h=z["h"] * (y1 - y0)) for z in pages[0] or []]
    panels = headed(grids, lines, 0.7 * high, own, frames, taught)
    if tab := not panels:
        shades = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        panels = tabbed(grids, [{**z, "glow": glow(np, shades, z)} for z in lines], 0.7 * high, own, *taught)
    if not panels:
        return None
    read = result(nums, pages[1:], rows)
    gray, more = cv.cvtColor(img, cv.COLOR_BGR2GRAY), []
    for _, g, _ in panels:                       # auch die ohne Umriss: Vielleicht liegt doch etwas darin
        if g and id(g) not in where:
            where[id(g)] = len(grids)
            grids.append(g)
    for text, g, own in list(panels):
        if not g:
            continue
        low = g["rows"] if g.get("bare") else 0
        if low < g.get("deep", 0):
            g["rows"] = g["deep"]
        extra = scattered(cv, np, gray, g, over, 0.7 * high)
        while low and low < g["rows"] and sum(r + g["off"][1] == low for _, r in extra) >= 0.7 * g["cols"]:
            low += 1                             # unter der letzten Reihe mit einem leeren Feld: gehört nur dazu, wenn sie voll ist
        if low:
            g["rows"], below = low, {q for q in extra if q[1] + g["off"][1] >= low}
            extra -= below
        if g.get("bare") and not own and g["cols"]:              # was weder Ding noch Rand hat, war nicht zu lesen: nicht als leer eintragen
            places = {(c - g["off"][0], r - g["off"][1]) for c in range(g["cols"]) for r in range(low)}
            seen = {q for q in places if q in extra or q in g["filled"] or empty(cv, np, gray, g, q)}
            under = {(c - g["off"][0], r - g["off"][1]) for c in range(g["cols"]) for r in range(low, g.get("deep", 0))}
            lost = {r for _, r in below}         # eine kleinere Kiste ist darunter dunkel und leer, sonst scheint dort die Welt durch oder etwas liegt davor
            g["unseen"] = places - seen | {q for q in under if q[1] in lost or not dark(np, gray, g, q)}
        if g.get("bare") and not own and not g["cells"]:         # sollte (fast) voll sein, zu sehen war kein Raster
            if sum((c, 0) in extra or covered(g, (c, 0), over) or (c, 0) in seen and bool(MARK.search(text)) for c in range(g["cols"])) < 0.7 * g["cols"]:
                panels = [e for e in panels if e[1] is not g]    # eine andere Schrift, z. B. „FPS 60“ am Bildrand, oder die Kiste ist nicht zu lesen
                continue
        g["filled"] = g["filled"] | extra
        more += [(where[id(g)], q) for q in sorted(extra)]
    nums, sheets, rows = numbers(more)
    if sheets:
        read.update(result(nums, recognize(cv, sheets, ocr, folder), rows))
    out, slots = [], []
    for text, g, own in panels:
        got, hidden = {}, set() if g else True   # ohne Raster ist nicht zu sagen, was darin liegt
        for q in g["filled"] if g else ():
            k = where[id(g)], q
            pic = None if covered(g, q, over) else icon(cv, img, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"])
            if pic is not None:
                got[q[0] + g["off"][0], q[1] + g["off"][1]] = pic, None if k in bad else read.get(k, 1)
        for r in range(-g["off"][1], max(int((0.7 * high - g["y"]) / g["step"]), 1 + max((r for _, r in g.get("unseen", ())), default=-1))) if g else ():       # alle Plätze des Fensters, auch leere
            row = range(-g["off"][0], g["cols"] - g["off"][0]) if g["cols"] else range(max((c for c, _ in g["filled"]), default=0) + 2)
            slots += [(g["x"] + c * g["step"], g["y"] + r * g["step"], g["step"]) for c in row]
            hidden |= {(c + g["off"][0], r + g["off"][1]) for c in row if covered(g, (c, r), over) or (c, r) in g.get("unseen", ())}
        out.append({"title": " ".join(text.split()), "own": own, "cells": got, "hidden": hidden})
    places = [s[:2] for s in slots]
    for z in lines:                              # auch die Überschriften: Umbenennen soll auffallen
        if any(g and z["t"] == t for t, g, _ in panels):
            d = grids[0]["step"]
            slots += [(z["x"] + z["w"] / 2 + k * 0.72 * d, z["y"] + z["h"] / 2, d) for k in (-2, -1, 0, 1, 2)]
    tip, pic, at = None, None, over and pointed(cv, np, gray, over, panels)
    name = (signed if panels[at[0]][1].get("bare") else named)(*pages[-2:]) if at else ""
    if name:
        g = panels[at[0]][1]
        pic = icon(cv, img, g["x"] + at[1][0] * g["step"], g["y"] + at[1][1] * g["step"], g["side"])        # auch wenn das Schild schon einen Teil verdeckt
        at = at[0], (at[1][0] + g["off"][0], at[1][1] + g["off"][1])
        counts = [int(m) for z in pages[-2] or [] for m in re.findall(r"[x×]\s*(\d+)\b", z["t"])]
        n = out[at[0]]["cells"].get(at[1], (None, None))[1]
        if pic is not None and (len(counts) != 1 or n is None or n == counts[0]):        # die Menge im Fenster muss zum Feld passen
            tip = (*at, name)
    return {"panels": out, "tip": tip, "tipped": pic if tip else None, "slots": slots, "places": places, "over": over, "tab": tab,
            "frames": {**{"own": g["frame"] for _, g, own in panels if own and g and "frame" in g},
                       "box": [g["frame"] for _, g, own in panels if not own and g and "frame" in g]}}
