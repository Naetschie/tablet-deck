"""Am Bild nachsehen, was der Text allein nicht sagt: wie kräftig eine Zeile gedruckt ist („ink“) und ob ein gelesenes U ein H ist.

In mancher Zierschrift sitzt der Querstrich des H so tief, dass Windows jedes H als U liest („KRIEGEREURE“). Das U ist unten in der Mitte
geschlossen, das H offen. Geprüft wird nur, wo jeder Buchstabe eines großgeschriebenen Wortes für sich steht; im Zweifel bleibt das U.
"""
import re

TALL = 14                                        # Pixel, darunter ist die Form nicht zu erkennen


def look(gray, lines):
    """gray: Bild in Graustufen, lines: gelesene Zeilen mit Lage in Anteilen -> dieselben Zeilen, verbessert"""
    for z in lines or []:
        z["ink"] = strength(gray, z)
        if z.get("struck") or not any(suspect(w) for w in z["t"].split()):
            continue
        new = mend(gray, z)
        if new != z["t"]:
            if (rest := z.get("rest")) and z["t"].endswith(rest["t"]):
                rest["t"] = new[len(new) - len(rest["t"]):]
            z["t"] = new
    return lines


def strength(gray, z):
    """Abstand zwischen Schrift und Hintergrund, 0 bis 255: Ausgegrautes hat weniger."""
    w, h = gray.size
    x, y = max(0, int(z["x"] * w)), max(0, int(z["y"] * h))
    box = (x, y, min(w, int((z["x"] + z["w"]) * w)), min(h, int((z["y"] + z["h"]) * h)))
    if box[2] <= x or box[3] <= y:
        return 0
    tones = sorted(gray.crop(box).tobytes())
    paper = tones[len(tones) // 2]               # Schrift bedeckt weniger als die Hälfte
    return max(tones[-1 - len(tones) // 50] - paper, paper - tones[len(tones) // 50])


def suspect(word):
    letters = re.sub(r"[\W\d_]", "", word)
    return "U" in letters and len(letters) >= 3 and letters == letters.upper()


def mend(gray, z):
    w, h = gray.size
    pad = 0.15 * z["h"] * h
    box = (max(0, int(z["x"] * w - pad)), max(0, int(z["y"] * h - pad)), min(w, int((z["x"] + z["w"]) * w + pad)), min(h, int((z["y"] + z["h"]) * h + pad)))
    if box[3] - box[1] < TALL or box[2] - box[0] < TALL:
        return z["t"]
    ink = Ink(gray.crop(box))
    words, shapes = z["t"].split(), ink.words(len(z["t"].split()))
    if len(shapes) != len(words):
        return z["t"]
    out = []
    for word, glyphs in zip(words, shapes):
        if suspect(word) and len(glyphs) == len(word):       # sonst berühren sich Buchstaben: Dann ist unklar, welcher welcher ist
            spans = [ink.span(*g) for g in glyphs]
            tall = sorted(b - a for a, b in spans)[len(spans) // 2]
            word = "".join("H" if c == "U" and 0.9 * tall <= s[1] - s[0] <= (1.1 if i else 1.4) * tall and ink.open(*g, *s) else c       # vorn: Kapitälchen
                           for i, (c, g, s) in enumerate(zip(word, glyphs, spans)))
        out.append(word)
    return " ".join(out) if " ".join(words) == z["t"] else z["t"]


class Ink:
    """Schrift eines Zeilenbildes: je Spalte die Höhen, an denen Farbe ist"""

    def __init__(self, im):
        self.w, self.h = im.size
        hist, total = im.histogram(), im.width * im.height
        cut = split(hist, total)
        dark = sum(hist[:cut + 1]) < total / 2   # die Schrift ist immer der kleinere Teil
        data = im.tobytes()
        self.on = [[(data[y * self.w + x] <= cut) == dark for y in range(self.h)] for x in range(self.w)]

    def words(self, n):
        """Buchstaben als Spalten (von, bis), an den n - 1 breitesten Lücken in Wörter geteilt"""
        runs, start = [], None
        for x, col in enumerate(self.on + [[]]):
            if sum(col) >= 2 and start is None:
                start = x
            elif sum(col) < 2 and start is not None:
                runs.append((start, x))
                start = None
        if len(runs) < n:
            return []
        gaps = sorted(range(1, len(runs)), key=lambda i: runs[i][0] - runs[i - 1][1])[len(runs) - n:]
        cuts = [0, *sorted(gaps), len(runs)]
        return [runs[a:b] for a, b in zip(cuts, cuts[1:])]

    def span(self, a, b):
        """Ober- und Unterkante des Buchstabens: der höchste zusammenhängende Block, ohne Linien und Sprenkel darunter"""
        best, start = (0, 0), None
        for y in range(self.h + 1):
            full = y < self.h and sum(c[y] for c in self.on[a:b]) >= 2
            if full and start is None:
                start = y
            elif not full and start is not None:
                best, start = max(best, (start, y), key=lambda s: s[1] - s[0]), None
        return best

    def open(self, a, b, top, low):
        """Ist der Buchstabe oben und unten in der Mitte offen, dazwischen aber verbunden, und stehen links und rechts zwei Beine?"""
        cols, tall = self.on[a:b], low - top
        if tall < TALL * 0.6 or b - a < 5:
            return False
        mid = cols[int(0.38 * len(cols)):int(0.62 * len(cols)) + 1]
        full = [sum(c[y] for c in mid) / len(mid) for y in range(top, low)]
        edge, side = max(2, round(0.12 * tall)), max(2, int(0.35 * len(cols)))
        legs = all(any(c[y] for c in half) for half in (cols[:side], cols[-side:]) for y in [*range(top, top + edge), *range(low - edge, low)])
        return legs and max(full[:edge]) < 0.35 and max(full[-edge:]) < 0.35 and max(full[edge:-edge]) > 0.65


def split(hist, total):
    """Grenze zwischen Schrift und Hintergrund (Otsu)"""
    best, cut, below, low, whole = -1.0, 127, 0, 0, sum(i * n for i, n in enumerate(hist))
    for i, n in enumerate(hist[:-1]):
        below, low = below + n, low + i * n
        if 0 < below < total:
            gap = below * (total - below) * (low / below - (whole - low) / (total - below)) ** 2
            if gap > best:
                best, cut = gap, i
    return cut
