"""Rezepte ohne „vorhanden/nötig“: Conan Exiles schreibt nur „Items Required: Branch, Stone“ und die nötige Menge klein auf die Symbole darüber,
in derselben Reihenfolge. Ohne Zahl ist es 1 Stück. Hier wird die Zeile samt Umbruch gelesen und die Zahl auf jedem Symbol gesucht."""
import re

from . import chests
from .quests import clean

HEAD = re.compile(r"\s*Items Required\s*[:;.]\s*(.*)", re.I)      # bisher nur englisch gesehen
MAX_NAMES = 12
SIDE = 96                       # so groß sind die Symbole bei 1440 Zeilen
MIN_H = 14                      # niedriger ist die Zeile nur bei etwa 720 Bildzeilen: Die Zahlen sind dann nicht verlässlich zu lesen
BLANK = 5                       # so wenig streuen die Farben, wenn alle Felder noch leer sind (gemessen 2, sonst mindestens 8)
STEP = 1.043                    # Abstand der Symbole, gemessen an ihrer Seite


def listed(lines):
    """-> (Zeile „Items Required“, [Namen]) oder (None, [])"""
    for z in lines:
        m = HEAD.fullmatch(z["t"])
        if not m:
            continue
        text, last = m[1], z
        for w in sorted(lines, key=lambda w: w["y"]):        # umbrochen steht es eingerückt darunter, die Knöpfe haben mehr Abstand
            if 0.7 * z["h"] < w["y"] - last["y"] < 1.5 * z["h"] and z["x"] + 0.15 * z["w"] < w["x"] < z["x"] + 0.6 * z["w"]:
                text, last = text + " " + w["t"], w
        names = [n for n in (clean(n) for n in re.split(r"\s*[,;]\s*|\.\s+", text)) if n]
        if names:
            return z, names[:MAX_NAMES]
    return None, []


def slots(cv, np, img, z, n):
    """Die n Symbole über der Zeile z (Anteile des Bildes) -> [(Mitte x, Mitte y, Seite)] oder [], wenn sie nicht sicher zu finden sind. Sie beginnen
    bündig mit der Zeile und stehen dicht nebeneinander. Nur was fehlt, hat einen sichtbaren Rand, der Rest ergibt sich aus dem Abstand."""
    high, wide = img.shape[:2]
    x, y, h = z["x"] * wide, z["y"] * high, z["h"] * high
    x0, y0 = max(0, int(x - h)), max(0, int(y - 5 * h))
    cut = img[y0:int(y), x0:int(x + max(z["w"] * wide, 4 * h * n) + h)]
    if not cut.size:
        return []
    gray, found = cv.cvtColor(cut, cv.COLOR_BGR2GRAY), []
    for lo, hi in ((4, 12), (10, 30), (20, 60), (60, 150)):
        edges = cv.dilate(cv.Canny(gray, lo, hi), np.ones((3, 3), np.uint8))
        for c in cv.findContours(edges, cv.RETR_LIST, cv.CHAIN_APPROX_SIMPLE)[0]:
            a, b, w, t = cv.boundingRect(c)
            s, left = (w + t) / 2, a + x0 - x
            i = round(left / (STEP * s))
            if 2.4 * h < s < 4 * h and abs(w - t) <= 0.06 * s and cv.contourArea(c) > 0.8 * w * t and abs(left - i * STEP * s) < (0.03 + 0.01 * i) * s and i >= 0 \
                    and 0.1 * h < y - y0 - b - t < 0.6 * h:
                found.append((i, y0 + b + t / 2, s))
    if found:
        side = max((q[2] for q in found), key=lambda s: sum(abs(q[2] - s) < 0.02 * s for q in found))       # die häufigste Größe
        found = [q for q in found if abs(q[2] - side) < 0.04 * side]
        if max(q[0] for q in found) >= n:        # mehr Symbole als Namen: Dann gehört die Reihenfolge vielleicht nicht zusammen
            return []
        mid = sorted(q[1] for q in found)[len(found) // 2]
    elif n <= 4:                                 # alles vorhanden, kein Rand zu sehen: bis drei sind die Symbole groß, vier kleiner
        side = (3.47 if n <= 3 else 2.72) * h
        mid = y - 0.3 * h - side / 2
    else:
        return []
    return [(x + (i * STEP + 0.5) * side, mid, side) for i in range(n)]


def bright(cv, np, img, x, y, side):
    """Dasselbe Symbol vergrößert und aufgehellt -> (Bild, x, y, Seite) wie für chests.digits()"""
    r, k = side / 2 + 4, SIDE / side
    a, b = max(0, int(x - r)), max(0, int(y - r))
    cut = cv.resize(img[b:int(y + r), a:int(x + r)], None, fx=k, fy=k, interpolation=cv.INTER_CUBIC)
    return np.clip(cut * 1.6, 0, 255).astype(np.uint8), (x - a) * k, (y - b) * k, side * k


def agree(a, b):
    """Zwei Lesungen derselben Zahl, None = keine Zahl, 0 = nicht lesbar -> Menge, 0 = unklar"""
    if a is None and b is None:
        return 1
    return a or b or 0 if not a or not b or a == b else 0


def needs(cv, np, img, z, names, ocr, folder):
    """Nötige Menge je Name, 0 = nicht sicher zu lesen. ocr(Dateien) -> je Bild Zeilen. „Keine Zahl“ heißt „1 Stück“: Damit eine übersehene nicht dazu wird,
    zählen zwei Blicke, wie es ist und aufgehellt. Bei weniger als 1440 Zeilen ist die Schrift dünner und dunkler."""
    places = slots(cv, np, img, z, len(names))
    inner = [img[max(0, int(y - 0.4 * s)):int(y + 0.4 * s), max(0, int(x - 0.4 * s)):int(x + 0.4 * s)] for x, y, s in places]
    if z["h"] * img.shape[0] < MIN_H or not any(i.size and i.std() >= BLANK for i in inner):          # noch nicht gezeichnet: Leere Felder hießen sonst „1 Stück“
        return [0] * len(names)
    cuts = [chests.digits(cv, np, img, *q) for q in places] + [chests.digits(cv, np, *bright(cv, np, img, *q)) for q in places]
    found = [c for c in cuts if isinstance(c, tuple)]
    if found:
        sheets = [chests.sheet(cv, np, found, *s) for s in chests.SHEETS]
        read = chests.recognize(cv, [p for p, _ in sheets], ocr, folder)
        pages = [(lines, p.shape[0], row) for lines, (p, row) in zip(read, sheets)]
        # Eine dünne 0 zerfällt in zwei Hälften und zählt als zwei Ziffern: dann mit einer weniger, es muss sich trotzdem eindeutig wiederholen
        both = zip(chests.amounts(found, pages), chests.amounts([(p, max(1, n - 1)) for p, n in found], pages))
        got = iter([a or b or 0 for a, b in both])
    cuts = [None if c is None else 0 if c == "?" else next(got) for c in cuts]
    return [agree(a, b) for a, b in zip(cuts, cuts[len(places):])]
