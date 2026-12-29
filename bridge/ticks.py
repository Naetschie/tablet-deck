"""Kästchen, Häkchen und Aufzählungszeichen vor einer Zeile im Bild erkennen. Die Texterkennung lässt sie meist weg oder liest einen Buchstaben.

Jedes Spiel malt sie anders, deshalb zählt nur die Form: hohl = offen, Kästchen mit etwas darin oder Häkchen = erledigt,
ausgefüllt = Aufzählungspunkt, der nichts über den Stand sagt. Im Zweifel nichts."""
OPEN, DONE, POINT = "☐", "☑", "•"
SIDE = 64                       # höher muss eine Zeile dafür nicht aufgelöst sein


def look(gray, lines, marked):
    """Jeder Zeile (Lage in Anteilen von gray) ihr Zeichen als "mark" geben. marked(Text): Hat die Texterkennung das Zeichen mitgelesen?"""
    for z in lines or []:
        if sum(c.isalpha() for c in z["t"]) >= 3 and (m := (z.get("box") or marked(z["t"])) and symbol(gray, z, True) or symbol(gray, z, False)):
            z["mark"] = m
            if "rest" in z:
                z["rest"]["mark"] = m
    return lines


def symbol(gray, z, inside):
    """Zeichen vor der Zeile -> OPEN, DONE, POINT oder "". inside: Die Zeile beginnt mit dem Zeichen, sonst steht es links davon."""
    high, mid, left = z["h"] * gray.height, (z["y"] + z["h"] / 2) * gray.height, z["x"] * gray.width
    if high < 8:
        return ""
    x0, x1 = (left - 0.6 * high, left + 3 * high) if inside else (left - 3.5 * high, left - 0.05 * high)
    x0, y0, y1 = max(0, round(x0)), max(0, round(mid - 1.1 * high)), min(gray.height, round(mid + 1.1 * high))
    x1 = min(gray.width, round(x1))
    if x1 - x0 < 0.3 * high or y1 - y0 < high:
        return ""
    line = gray.crop((round(left), round(z["y"] * gray.height), min(gray.width, round(left + min(z["w"] * gray.width, 12 * high))), round((z["y"] + z["h"]) * gray.height)))
    tones = sorted(line.tobytes())
    paper = tones[len(tones) // 2]               # Schrift bedeckt weniger als die Hälfte
    ink = max(tones[-1 - len(tones) // 50] - paper, paper - tones[len(tones) // 50])
    if ink < 25:
        return ""
    cut = gray.crop((x0, y0, x1, y1))
    if high > SIDE:
        cut = cut.resize((max(1, round(cut.width * SIDE / high)), max(1, round(cut.height * SIDE / high))))
        high = SIDE
    dark = [abs(v - paper) > 0.35 * ink for v in cut.tobytes()]
    w, h = cut.size
    parts = [p for p in blobs(dark, w, h) if max(p[2] - p[0], p[3] - p[1]) >= 0.12 * high]
    parts = [p for p in parts if p[1] > 0 and p[3] < h and (p[0] > 0 or x0 == 0)]      # am Rand abgeschnitten: gehört zu etwas anderem
    if not parts:
        return ""
    parts.sort(key=lambda p: p[0] if inside else -p[2])
    group = parts[:1]
    for p in parts[1:]:                          # Häkchen und Kästchen können getrennt sein
        if min(p[2], max(g[2] for g in group)) - max(p[0], min(g[0] for g in group)) > -0.12 * high:
            group.append(p)
    rest = [p for p in parts if p not in group]
    a, b, c, d = min(p[0] for p in group), min(p[1] for p in group), max(p[2] for p in group), max(p[3] for p in group)
    wide, tall = c - a, d - b
    if not (0.2 * high <= wide <= 2 * high and 0.2 * high <= tall <= 2 * high and 0.5 <= wide / tall <= 2) or abs((b + d) / 2 - h / 2) > 0.6 * high:
        return ""
    if inside and (not rest or min(p[0] for p in rest) - c < 0.25 * high) or not inside and (len(rest) > 2 or w - c < 0.15 * high):
        return ""                                # Buchstabe im Text, oder links stehen noch mehr Wörter
    return shape([[(i, j) in cells for i in range(a, c)] for cells in [set().union(*(p[4] for p in group))] for j in range(b, d)])


def blobs(dark, w, h, corners=True):
    """Zusammenhängende Flecken -> [(links, oben, rechts, unten, Punkte)]. corners: auch über Eck verbunden"""
    out, seen = [], bytearray(w * h)
    for start in range(w * h):
        if not dark[start] or seen[start]:
            continue
        seen[start], todo, cells = 1, [start], set()
        while todo:
            n = todo.pop()
            x, y = n % w, n // w
            cells.add((x, y))
            for j in range(max(0, y - 1), min(h, y + 2)):
                for i in range(max(0, x - 1), min(w, x + 2)):
                    if dark[k := j * w + i] and not seen[k] and (corners or i == x or j == y):
                        seen[k] = 1
                        todo.append(k)
        xs, ys = [c[0] for c in cells], [c[1] for c in cells]
        out.append((min(xs), min(ys), max(xs) + 1, max(ys) + 1, cells))
    return out


def shape(rows):
    """Form eines freigestellten Zeichens -> OPEN, DONE, POINT oder "" """
    h, w = len(rows), len(rows[0])
    cols = [list(c) for c in zip(*rows)]
    ink = sum(map(sum, rows))
    span = [sum(len(r) - r[::-1].index(True) - r.index(True) for r in lines if any(r)) for lines in (rows, cols)]
    if ink >= 0.88 * max(span):                  # ohne Löcher und Buchten: Punkt, Raute, Quadrat
        return POINT
    air = blobs([not v for r in [[False] * (w + 2)] + [[False] + r + [False] for r in rows] + [[False] * (w + 2)] for v in r], w + 2, h + 2, False)
    holes = [p for p in air if (0, 0) not in p[4]]
    area = max((len(p[4]) for p in holes), default=0)
    middle = [v for r in rows[int(h * 0.36):max(int(h * 0.64), int(h * 0.36) + 1)] for v in r[int(w * 0.36):max(int(w * 0.64), int(w * 0.36) + 1)]]
    if area >= 0.18 * w * h and sum(middle) <= 0.04 * len(middle) and sum(len(p[4]) for p in holes) < 1.15 * area:
        return OPEN
    long = [run(r) >= 0.55 * w for r in rows], [run(c) >= 0.55 * h for c in cols]
    if holes and all(any(s[:len(s) // 2]) and any(s[-(len(s) // 2):]) for s in long):      # vier gerade Seiten und etwas darin
        return DONE
    low = [i for i, v in enumerate(rows[-1]) if v]
    foot = sum(low) / len(low) / w if low else 0
    arms = any(rows[j][i] for j in range(h // 2) for i in range(w - max(1, w // 5), w)), any(rows[j][i] for j in range(int(h * 0.75)) for i in range(max(1, w // 5)))
    valley = any(any(r[int(w * 0.35):int(w * 0.6)]) for r in rows[:h // 4])      # oben offen
    if not holes and 0.15 <= foot <= 0.65 and all(arms) and not valley and ink < 0.55 * w * h and len(low) < 0.5 * w and w >= 0.7 * h:
        return DONE                              # Häkchen ohne Kästchen
    return ""


def run(line):
    """Längstes zusammenhängendes Stück."""
    best = n = 0
    for v in line:
        n = n + 1 if v else 0
        best = max(best, n)
    return best
