import unittest

from PIL import Image, ImageDraw

from bridge import glyphs, quests

H, W, S = 28, 16, 4                              # Höhe und Breite eines Buchstabens, Strichstärke


def draw(text, wrong, ink=230, paper=20, touch=False):
    """Zierschrift malen: Der Querstrich des H sitzt tief wie in Gothic. -> (Bild, gelesene Zeile)"""
    im = Image.new("L", (len(text) * (W + 6) + 60, H + 24), paper)
    d, x = ImageDraw.Draw(im), 20
    for c in text:
        bars = {"H": [(0, 0, S, H), (W - S, 0, W, H), (0, 17, W, 21)], "U": [(0, 0, S, H), (W - S, 0, W, H), (0, H - S, W, H)],
                "E": [(0, 0, S, H), (0, 0, W, S), (0, 12, W, 16), (0, H - S, W, H)], "I": [(6, 0, 10, H)],
                "N": [(0, 0, S, H), (W - S, 0, W, H), (0, 0, W, S)]}.get(c, [])
        for a, b, e, f in bars:
            d.rectangle((x + a, 12 + b, x + e - 1, 12 + f - 1), fill=ink)
        x += (W + (0 if touch else 4)) if c != " " else 18
    w, h = im.size
    return im, {"t": wrong, "x": 18 / w, "y": 11 / h, "w": (x - 20) / w, "h": (H + 2) / h}


class Glyphs(unittest.TestCase):
    def read(self, text, wrong, **kw):
        im, z = draw(text, wrong, **kw)
        return glyphs.look(im, [z])[0]["t"]

    def test_h_read_as_u(self):
        for colors in ({}, {"ink": 20, "paper": 230}):
            self.assertEqual(self.read("EHE UND HUNE", "EUE UND UUNE", **colors), "EHE UND HUNE")       # D ist nicht gemalt: Nur dieses Wort bleibt ungeprüft
            self.assertEqual(self.read("NEHEN HUNE", "NEUEN UUNE", **colors), "NEHEN HUNE")
            self.assertEqual(self.read("NEUE HUNNEN", "NEUE UUNNEN", **colors), "NEUE HUNNEN")

    def test_small_caps(self):
        """Kapitälchen: Der erste Buchstabe ist größer als die anderen."""
        small, _ = draw("INE", "INE")
        big, z = draw("H", "U")
        big, small = big.resize((big.width * 5 // 4, big.height * 5 // 4)), small.crop((18, 0, small.width - 20, small.height))
        im = Image.new("L", (big.width + small.width, big.height), 20)
        im.paste(big, (0, 0))
        foot = (12 + H) * 5 // 4
        im.paste(small, (20 * 5 // 4 + W * 5 // 4 + 4, foot - 12 - H))
        z = {"t": "UINE", "x": 20 / im.width, "y": 12 / im.height, "w": 90 / im.width, "h": 40 / im.height}
        self.assertEqual(glyphs.look(im, [z])[0]["t"], "HINE")

    def test_in_doubt_nothing_changes(self):
        self.assertEqual(self.read("NEHEN", "NEUEN", touch=True), "NEUEN")       # Buchstaben berühren sich
        self.assertEqual(self.read("NEHEN", "Neuen"), "Neuen")                   # Fließtext
        self.assertEqual(self.read("HE", "UE"), "UE")                            # zu kurz
        im, z = draw("NEHEN", "NEUEN")
        self.assertEqual(glyphs.look(im, [dict(z, struck=True)])[0]["t"], "NEUEN")
        self.assertEqual(glyphs.look(im, [dict(z, w=0.0, h=0.0)])[0]["t"], "NEUEN")
        self.assertIsNone(glyphs.look(im, None))

    def test_rest_without_the_first_word(self):
        im, z = draw("EIN NEHEN", "EIN NEUEN")
        z["rest"] = dict(z, t="NEUEN", x=z["x"] + 0.3)
        out = glyphs.look(im, [z])[0]
        self.assertEqual((out["t"], out["rest"]["t"]), ("EIN NEHEN", "NEHEN"))

    def test_line_below_the_letters(self):
        """Eine gestrichelte Linie dicht unter der Schrift macht aus dem Bogen des U keinen Querstrich."""
        for gap in (1, 2, 3):
            im, z = draw("NEUEN HUNNE", "NEUEN UUNNE")
            for x in range(0, im.width, 9):
                ImageDraw.Draw(im).rectangle((x, 12 + H + gap, x + 4, 12 + H + gap + 1), fill=230)
            z["h"] += 6 / im.height
            self.assertIn(glyphs.look(im, [z])[0]["t"], ("NEUEN HUNNE", "NEUEN UUNNE"))

    @staticmethod
    def again(liste, *pictures):
        trip = quests.start()
        for names in pictures:
            quests.merge(liste, {"list": [{"title": t, "by": "", "group": ""} for t in names], "open": None, "seq": [(i, i > 0) for i in range(len(names))],
                                 "low": 0, "step": 0}, 5, trip=trip)
        return quests.finish(liste, trip)

    def test_stored_title_gets_the_right_letter(self):
        """Gespeichert ist die alte Lesung mit Haken und Text: Es bleibt dieselbe Quest, nur der Name wird richtig."""
        for old, new in (("KRIEGEREURE", "KRIEGEREHRE"), ("UUNDE", "HUNDE"), ("DIE UÖULE", "DIE HÖHLE")):
            liste = [{"id": i, "title": t, "by": "", "group": "", "text": "Ein Text.", "done": False, "listed": True} for i, t in enumerate(("WOLF", old, "ALTE MINE"))]
            page = ("WOLF", new, "ALTE MINE")
            self.assertEqual(self.again(liste, page, page), (0, []))
            self.assertEqual([(q["title"], q["done"], q["text"]) for q in liste], [(t, False, "Ein Text.") for t in page])
            self.assertEqual(self.again(liste, ("WOLF", old, "ALTE MINE")), (0, []))         # einmal wieder schlechter gelesen
            self.assertEqual([q["title"] for q in liste], list(page))

    def test_one_wrong_reading_changes_no_title(self):
        for named, pictures in ((False, 1), (True, 3)):
            liste = [{"id": 1, "title": "DIE DUNKLEN RUINEN", "by": "", "group": "", "text": "Ein Text.", "done": False, "listed": True, "named": named}]
            self.again(liste, *[("DIE DUNKLEN RHINEN",)] * pictures)
            self.assertEqual([q["title"] for q in liste], ["DIE DUNKLEN RUINEN"])


if __name__ == "__main__":
    unittest.main()
