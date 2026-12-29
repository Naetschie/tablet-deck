"""Kästchen und Häkchen vor einer Zeile, gemalt wie in verschiedenen Spielen."""
import unittest

from PIL import Image, ImageDraw

from bridge import ticks


def square(d, x, y, s, c, k):
    d.rectangle((x, y, x + s, y + s), outline=c, width=k)


def tick(d, x, y, s, c, k):
    d.line((x + 0.1 * s, y + 0.5 * s, x + 0.4 * s, y + 0.85 * s, x + 0.95 * s, y + 0.1 * s), fill=c, width=k + 1)


def diamond(x, y, s):
    return (x + s / 2, y), (x + s, y + s / 2), (x + s / 2, y + s), (x, y + s / 2)


SHAPES = {
    "Kästchen": (ticks.OPEN, square),
    "Kreis": (ticks.OPEN, lambda d, x, y, s, c, k: d.ellipse((x, y, x + s, y + s), outline=c, width=k)),
    "Raute": (ticks.OPEN, lambda d, x, y, s, c, k: d.polygon(diamond(x, y, s), outline=c, width=k)),
    "Kästchen mit Häkchen": (ticks.DONE, lambda *a: (square(*a), tick(*a))),
    "Häkchen": (ticks.DONE, tick),
    "Kästchen mit Kreuz": (ticks.DONE, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.line((x, y, x + s, y + s), fill=c, width=k), d.line((x, y + s, x + s, y), fill=c, width=k))),
    "Häkchen ragt über den Rahmen": (ticks.DONE, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.line((x + 0.15 * s, y + 0.45 * s, x + 0.45 * s, y + 0.8 * s, x + 1.3 * s, y - 0.3 * s), fill=c, width=k + 1))),
    "V über den Rahmen": (ticks.DONE, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.line((x - 0.2 * s, y - 0.2 * s, x + s / 2, y + 0.9 * s, x + 1.25 * s, y - 0.2 * s), fill=c, width=k + 1))),
    **{f"Taste {n}": (ticks.POINT, lambda d, x, y, s, c, k, p=p: (square(d, x, y, s, c, k), *(d.line([(x + i * s, y + j * s) for i, j in q], fill=c, width=k + 1) for q in p)))
       for n, p in {"V": [((0.25, 0.22), (0.5, 0.78), (0.75, 0.22))], "M": [((0.25, 0.78), (0.25, 0.22), (0.5, 0.6), (0.75, 0.22), (0.75, 0.78))],
                    "Y": [((0.25, 0.22), (0.5, 0.5), (0.5, 0.78)), ((0.75, 0.22), (0.5, 0.5))]}.items()},
    "Taste E mit runden Ecken": (ticks.POINT, lambda d, x, y, s, c, k: (d.rounded_rectangle((x, y, x + s, y + s), 0.3 * s, outline=c, width=k + 1), *(d.line([(x + i * s, y + j * s) for i, j in q], fill=c, width=k)
                                                                        for q in (((0.7, 0.25), (0.35, 0.25), (0.35, 0.75), (0.7, 0.75)), ((0.35, 0.5), (0.65, 0.5)))))),
    "Häkchen mit runden Ecken": (ticks.DONE, lambda d, x, y, s, c, k: (d.rounded_rectangle((x, y, x + s, y + s), 0.25 * s, outline=c, width=k),
                                                                  d.line((x + 0.22 * s, y + 0.5 * s, x + 0.42 * s, y + 0.7 * s, x + 0.78 * s, y + 0.3 * s), fill=c, width=k + 1))),
    "dicker Ring": (ticks.OPEN, lambda d, x, y, s, c, k: d.ellipse((x, y, x + s, y + s), outline=c, width=round(0.2 * s))),
    "Punkt im Kästchen": (ticks.POINT, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.ellipse((x + 0.35 * s, y + 0.35 * s, x + 0.65 * s, y + 0.65 * s), fill=c))),
    "Plus im Kästchen": (ticks.POINT, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.line((x + s / 2, y + s / 5, x + s / 2, y + 0.8 * s), fill=c, width=k), d.line((x + s / 5, y + s / 2, x + 0.8 * s, y + s / 2), fill=c, width=k))),
    "Taste E": (ticks.POINT, lambda d, x, y, s, c, k: (square(d, x, y, s, c, k), d.line((x + 0.3 * s, y + 0.25 * s, x + 0.3 * s, y + 0.75 * s), fill=c, width=k),
                                                      *(d.line((x + 0.3 * s, y + q * s, x + 0.7 * s, y + q * s), fill=c, width=k) for q in (0.25, 0.5, 0.75)))),
    "Winkel nach unten": ("", lambda d, x, y, s, c, k: d.line((x, y + 0.2 * s, x + s / 2, y + 0.8 * s, x + s, y + 0.2 * s), fill=c, width=k + 1)),
    "Punkt": (ticks.POINT, lambda d, x, y, s, c, k: d.ellipse((x + s / 4, y + s / 4, x + 0.75 * s, y + 0.75 * s), fill=c)),
    "volle Raute": (ticks.POINT, lambda d, x, y, s, c, k: d.polygon(diamond(x, y, s), fill=c)),
    "nichts": ("", lambda *a: None),
    "Strich": ("", lambda d, x, y, s, c, k: d.line((x, y + s / 2, x + s, y + s / 2), fill=c, width=k)),
    "Pfeil": ("", lambda d, x, y, s, c, k: d.line((x + 0.2 * s, y, x + 0.8 * s, y + s / 2, x + 0.2 * s, y + s), fill=c, width=k + 1)),
}


class Ticks(unittest.TestCase):
    def test_shapes(self):
        for size in (18, 32, 80):
            for paper, text, sign in ((20, 150, 110), (235, 40, 60)):
                for name, (want, draw) in SHAPES.items():
                    im = Image.new("L", (size * 16, size * 4), paper)
                    d = ImageDraw.Draw(im)
                    draw(d, 2 * size, 1.6 * size, 0.8 * size, sign, max(1, size // 14))
                    for i in range(12):                                            # Buchstaben als Striche
                        d.rectangle((size * (3.4 + i), 1.6 * size, size * (3.6 + i), 2.4 * size), fill=text)
                    for x in (3.4, 2):                                             # Texterkennung lässt das Zeichen weg oder nimmt es mit
                        line = {"t": "Finde den Turm" if x > 2 else "U Finde den Turm", "x": x / 16, "y": 0.375, "w": (15.6 - x) / 16, "h": 0.25}
                        if x > 2 or want:
                            got = ticks.look(im, [dict(line)], lambda t: t[:2] == "U ")[0].get("mark", "")
                            self.assertEqual(got, want, (name, size, paper, x))

    def test_diamond_read_as_letter(self):
        """„◇ Begin“ liest Windows als „O Begin“. Ein echtes O ist rund und bleibt."""
        for size in (18, 32, 80):
            for name, want in (("Raute", ("Begin your life", ticks.OPEN)), ("volle Raute", ("Begin your life", ticks.POINT)), ("Kreis", ("O Begin your life", ""))):
                im = Image.new("L", (size * 16, size * 4), 20)
                d = ImageDraw.Draw(im)
                SHAPES[name][1](d, 2 * size, 1.6 * size, 0.7 * size, 150, max(1, size // 14))
                for i in range(12):
                    d.rectangle((size * (3.4 + i), 1.6 * size, size * (3.6 + i), 2.4 * size), fill=150)
                z = ticks.look(im, [{"t": "O Begin your life", "x": 2 / 16, "y": 0.375, "w": 13.6 / 16, "h": 0.25}], lambda t: False)[0]
                self.assertEqual((z["t"], z.get("mark", "")), want, (name, size))
                rest = {"t": "Begin your life", "x": 3.4 / 16, "y": 0.375, "w": 12.2 / 16, "h": 0.25}
                z = ticks.look(im, [{"t": "O Begin your life", "x": 2 / 16, "y": 0.375, "w": 13.6 / 16, "h": 0.25, "rest": rest}], lambda t: False)[0]
                self.assertEqual(z["rest"].get("mark", ""), want[1], (name, size))

    def test_nothing_readable(self):
        im = Image.new("L", (40, 20), 9)
        self.assertIsNone(ticks.look(im, None, bool))
        self.assertNotIn("mark", ticks.look(im, [{"t": "Text", "x": 0, "y": 0, "w": 1, "h": 1}], bool)[0])


if __name__ == "__main__":
    unittest.main()
