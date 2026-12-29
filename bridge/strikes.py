"""Durchgestrichene Zeilen: Windows liest sie gar nicht. Deshalb den Strich im Bild finden, entfernen und erst dann lesen."""
import re

from PIL import Image, ImageChops

THICK = 7                       # so viele Pixel darf ein Strich dick sein
SHORT = 40                      # und so lang muss er mindestens sein


def find(gray):
    """Striche mitten durch Schrift -> [(links, oben, rechts, unten)] in Pixeln"""
    w, h = gray.size
    if w < 2 * SHORT or h < 4 * THICK:
        return []
    up, down = ImageChops.offset(gray, 0, THICK), ImageChops.offset(gray, 0, -THICK)
    out = []
    for light in (True, False):                  # heller oder dunkler als darüber und darunter
        thin = ImageChops.darker(*(ImageChops.subtract(gray, o) if light else ImageChops.subtract(o, gray) for o in (up, down))).point(lambda v: 255 * (v > 25))
        share = thin.resize((1, h), Image.BOX).tobytes()
        rows, pixels, open_ = thin.tobytes(), gray.tobytes(), []
        for y in range(THICK, h - THICK):
            if share[y] * w < SHORT * 100:
                continue
            for m in re.finditer(rb"\xff(?:\x00{0,30}\xff){%d,}" % (SHORT // 2), rows[y * w:(y + 1) * w]):       # Buchstaben, die er kreuzt, lassen Lücken
                a, b = m.span()
                if b - a < SHORT or not solid(pixels, w, y, a, b, light):
                    continue
                same = next((s for s in open_ if s[3] == y and min(b, s[2]) - max(a, s[0]) > 0.5 * min(b - a, s[2] - s[0])), None)
                if same:
                    same[0], same[2], same[3] = min(a, same[0]), max(b, same[2]), y + 1
                else:
                    open_.append([a, y, b, y + 1])
        out += [tuple(s) for s in open_ if s[3] - s[1] <= THICK and crossed(pixels, w, h, s, light)]
    return out


def solid(pixels, w, y, a, b, light):
    """Ohne Unterbrechung Tinte, nicht nur viele Querstriche von Buchstaben nebeneinander"""
    line = sorted(pixels[y * w + a:y * w + b], reverse=not light)
    near = sorted(pixels[(y - THICK) * w + a:(y - THICK) * w + b] + pixels[(y + THICK) * w + a:(y + THICK) * w + b], reverse=not light)
    paper, ink = near[len(near) // 7], line[-1 - len(line) // 5]
    side = 1 if light else -1                    # auf der anderen Seite vom Papier zählt nicht: Lücke zwischen den Querstrichen großer Buchstaben
    return side * (ink - paper) > 25 and side * (line[len(line) // 50] - paper) > 0.6 * abs(ink - paper)


def crossed(pixels, w, h, s, light):
    """Laufen darüber und darunter Buchstaben weiter? Ein Unterstrich oder Rahmen hat Schrift nur auf einer Seite."""
    a, top, b, bottom = s
    for y in (top - 3, bottom + 2):
        row = pixels[y * w + a:y * w + b]
        order = sorted(row, reverse=not light)
        paper, ink = order[len(order) // 7], order[-1 - len(order) // 50]
        if abs(ink - paper) < 25:
            return False
        dark = [abs(v - paper) > 0.5 * abs(ink - paper) for v in row]
        if sum(p != q for p, q in zip(dark, dark[1:])) < max(8, (b - a) // 30) or not 0.08 < sum(dark) / len(dark) < 0.75:
            return False
    return True


def erase(im, found):
    """Striche durch einen Verlauf zwischen den Zeilen darüber und darunter ersetzen: Senkrechte Teile der Buchstaben schließen sich wieder."""
    im = im.copy()
    for a, top, b, bottom in found:
        a, b, top, bottom = max(0, a - 2), min(im.width, b + 2), top - 1, bottom + 1
        ends = Image.new(im.mode, (b - a, 2))
        ends.paste(im.crop((a, top - 1, b, top)), (0, 0))
        ends.paste(im.crop((a, bottom, b, bottom + 1)), (0, 1))
        im.paste(ends.resize((b - a, bottom - top), Image.BILINEAR), (a, top))
    return im


def mark(lines, found, size):
    """Zeilen, durch deren Mitte ein Strich geht, bekommen "struck"."""
    for z in lines or []:
        x, y, r, b = z["x"] * size[0], z["y"] * size[1], (z["x"] + z["w"]) * size[0], (z["y"] + z["h"]) * size[1]
        if sum(max(0, min(r, s[2]) - max(x, s[0])) for s in found if y + 0.2 * (b - y) < (s[1] + s[3]) / 2 < b - 0.1 * (b - y)) > 0.6 * (r - x):
            z["struck"] = True
            if "rest" in z:
                z["rest"]["struck"] = True
    return lines
