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

    def test_stored_title_gets_the_right_letter(self):
        """Gespeichert ist die alte Lesung mit Haken und Text: Es bleibt dieselbe Quest, nur der Name wird richtig."""
        liste = [{"id": 1, "title": "KRIEGEREURE", "by": "", "group": "", "text": "Ein Text.", "done": True, "listed": True}]
        trip = quests.start()
        quests.merge(liste, {"list": [{"title": "KRIEGEREHRE", "by": "", "group": ""}], "open": None, "seq": [(0, False)], "low": 0, "step": 0}, 5, trip=trip)
        self.assertEqual(quests.finish(liste, trip), (0, []))
        self.assertEqual([(q["title"], q["done"], q["text"]) for q in liste], [("KRIEGEREHRE", True, "Ein Text.")])


if __name__ == "__main__":
    unittest.main()
