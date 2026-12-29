"""Durchgestrichene Zeilen im Bild."""
import unittest

from PIL import Image, ImageDraw, ImageFont

from bridge import strikes


def page(size, paper, ink, line=None):
    """Drei Zeilen, die mittlere mit einem Strich in Höhe line (Anteil der Schriftgröße) -> (Bild, Lage der Zeilen)"""
    im, font = Image.new("L", (size * 20, size * 7), paper), ImageFont.load_default(size)
    d, rows = ImageDraw.Draw(im), []
    for i, text in enumerate(("Betritt den alten Turm", "Sprich mit dem Mann am Tor", "Hole das Buch zum Hafen")):
        x, y, r, b = d.textbbox((size, size * (1 + 2 * i)), text, font=font)
        d.text((size, size * (1 + 2 * i)), text, fill=ink, font=font)
        rows.append({"t": text, "x": x / im.width, "y": y / im.height, "w": (r - x) / im.width, "h": (b - y) / im.height})
        if i == 1 and line is not None:
            d.line((x, y + line * (b - y), r, y + line * (b - y)), fill=ink, width=max(1, size // 14))
    return im, rows


class Strikes(unittest.TestCase):
    def test_only_through_the_middle(self):
        for size in (20, 30, 44):
            for paper, ink in ((20, 190), (235, 40)):
                im, rows = page(size, paper, ink, 0.55)
                found = strikes.find(im)
                self.assertEqual(len(found), 1, (size, paper))
                self.assertEqual([z.get("struck") for z in strikes.mark(rows, found, im.size)], [None, True, None])
                self.assertEqual(strikes.find(strikes.erase(im, found)), [])
                for line in (None, 1.15, -0.2):                                    # gar nicht, unterstrichen, Linie darüber
                    self.assertEqual(strikes.find(page(size, paper, ink, line)[0]), [], (size, paper, line))

    def test_gap_between_the_bars_of_capitals(self):
        """Querstriche oben und unten an vielen Großbuchstaben: Die Lücke dazwischen ist kein dunkler Strich auf hellem Papier."""
        im = Image.new("L", (400, 80), 104)
        d = ImageDraw.Draw(im)
        for x in range(60, 330, 14):
            for y in (30, 44):                                                     # geglättet, also halbhell
                d.rectangle((x, y, x + 5, y + 2), fill=170)
            d.rectangle((x, 33, x + 3, 43), fill=250)
        self.assertEqual(strikes.find(im), [])

    def test_nothing_readable(self):
        self.assertEqual(strikes.find(Image.new("L", (30, 10))), [])
        self.assertIsNone(strikes.mark(None, [], (9, 9)))


if __name__ == "__main__":
    unittest.main()
