"""Prüfstand für die Erkennung (scripts/pruefstand.py): Zeitstrahl und Vergleich mit dem Soll."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
spec = importlib.util.spec_from_file_location("pruefstand", ROOT / "scripts" / "pruefstand.py")
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)

try:
    from bridge import snip
    from PIL import Image
except (ImportError, AttributeError):       # nicht Windows
    snip = None


class Bench(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "a"
        self.dir.mkdir()
        for t in (0, 100, 1000):
            (self.dir / f"{t}.jpg").write_bytes(b"")
        p.write(self.dir / "meta.json", {"art": "quests", "spiel": "g", "ende": 1300})

    def test_timeline(self):
        film = p.Film(self.dir)
        self.assertEqual([film.at(t) for t in (0, 99, 100, 999, 5000)], [0, 0, 100, 100, 1000])
        self.assertEqual(film.ticks(0, 300), [0, 100, 400, 700, 1000, 1300])
        self.assertEqual(film.ticks(200, 300), [400, 700, 1000, 1300])

    def test_quests(self):
        a, b = ({"title": t, "group": "Main", "text": "☐ Geh hin"} for t in "AB")
        self.assertEqual(p.compare("quests", [a, b], [b, a]), (1.0, []))
        rate, notes = p.compare("quests", [a, b], [a, {"title": "Ü", "group": "", "text": ""}])
        self.assertEqual((rate, notes), (1 / 3, ["fehlt: B", "zu viel: Ü"]))
        rate, notes = p.compare("quests", [a], [dict(a, group="Side", text="☐ Geh her")])
        self.assertTrue(1 / 3 < rate < 2 / 3 and len(notes) == 2, (rate, notes))
        self.assertEqual(p.compare("quests", [], [])[0], 1.0)

    def test_chests(self):
        def box(*things):
            return {"kiste": "Kiste", "dinge": [list(t) for t in things]}
        want = [box(("Holz", 5), ("Stein", 2))]
        self.assertEqual(p.compare("kisten", want, [box(("Stein", 2), ("Holz", 5))]), (1.0, []))
        self.assertEqual(p.compare("kisten", want, want * 2), (0.5, ["zu viel: Kiste", "zu viel: Kiste / Holz 5", "zu viel: Kiste / Stein 2"]))
        self.assertEqual(p.compare("kisten", [box(("?", 99), ("?", 3))], [box(("?", 3))])[1], ["fehlt: Kiste / ? 99"])
        rate, notes = p.compare("kisten", want, [box(("Holz", 6), ("Stein", 2))])
        self.assertEqual((rate, notes), (0.5, ["fehlt: Kiste / Holz 5", "zu viel: Kiste / Holz 6"]))

    def test_map(self):
        a = {"karte": "a", "x": 1.0, "y": 1.0, "dir": 355, "breite": 1.0}
        self.assertEqual(p.compare("karte", [a, None], [dict(a, x=1.003, dir=5), None]), (1.0, []))
        for other in (dict(a, x=1.02), dict(a, dir=30), dict(a, dir=None), dict(a, karte="b"), None):
            self.assertEqual(p.compare("karte", [a, None], [other, None])[0], 0.5, other)
        self.assertEqual(p.compare("karte", [None], [a])[0], 0.0)

    def test_key_presses_like_the_hub(self):
        film = p.Film(self.dir)
        film.meta.update(tasten=[1000, 1500, 5000, 9000, 20000], weg=[[9500, 12000]])
        out = p.bursts(film)
        self.assertEqual([(shut, press) for _, shut, press in out], [(True, 1000), (False, 5000), (False, 9000), (False, 20000)])      # 1500 schließt nur
        self.assertTrue(out[0][0][-1] < 0.5 and out[1][0][-1] > 1.3 and out[2][0][-1] < 0.5, out)

    def test_recording_goes_on_while_reading(self):
        looks = []
        show = p.Show(p.Film(self.dir), 0, 60, lambda: looks.append(show.now))
        self.assertEqual(show.slow(lambda x: x + 1, 0.5)(1), 2)
        self.assertEqual((looks, show.clock()), ([100, 250, 310, 370, 430, 490], 0.5))
        while show.next():
            pass
        self.assertEqual((looks[6], looks[-1]), (550, 1270))

    def test_empty_or_failed_never_counts_as_good(self):
        with mock.patch.object(p, "STORE", self.dir.parent), mock.patch.dict(p.PLAY, quests=lambda film, tmp: []):
            self.assertEqual(p.play("a")[1:4], (None, None, ["nichts erkannt"]))
            self.assertRaises(SystemExit, p.accept, "a")
            with mock.patch.dict(p.PLAY, quests=mock.Mock(side_effect=SystemExit("weg"))):
                self.assertEqual(p.play("a")[1:3], (0.0, 1.0))
            self.assertFalse((self.dir / "ist.json").exists())

    @unittest.skipUnless(snip, "nur Windows")
    def test_quests_through_the_real_code(self):
        """Liste, gescrollte Liste, Tagebuch zu; zuletzt ein anderes Fenster. Je Bild eine Graustufe, statt Texterkennung nachgeschlagen."""
        rows = {200: ("Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"), 100: ("Zweite Aufgabe", "Dritte Aufgabe", "Vierte Aufgabe"), 20: (), 250: ("Falsches Fenster", "Dritte Aufgabe")}
        for t, grey in ((0, 200), (2000, 100), (6000, 20), (9000, 250)):
            Image.new("RGB", (1000, 600), (grey,) * 3).save(self.dir / f"{t}.jpg", quality=95)
        for t in (100, 1000):
            (self.dir / f"{t}.jpg").unlink()
        p.write(self.dir / "meta.json", {"art": "quests", "spiel": "g", "share": [0, 0, 0.9, 1], "start": 0, "ende": 12000, "weg": [[9000, 12000]]})

        def read(paths):
            out = []
            for path in paths:
                grey = Image.open(path).convert("L").getpixel((5, 5))
                out.append([{"t": t, "x": 0.1, "y": 0.1 + i / 10, "w": 0.3, "h": 0.03} for i, t in enumerate(rows[min(rows, key=lambda g: abs(g - grey))])])
            return out
        with tempfile.TemporaryDirectory() as tmp, mock.patch("bridge.ocr.read_text", read):
            got = p.play_quests(p.Film(self.dir), Path(tmp))
            self.assertFalse(list(Path(tmp).glob("g/lesen-*")))
        self.assertEqual([q["title"] for q in got], ["Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe", "Vierte Aufgabe"])

    def test_worse_than_accepted(self):
        q = [{"title": "A", "group": "", "text": ""}]
        with mock.patch.object(p, "STORE", self.dir.parent), mock.patch.dict(p.PLAY, quests=lambda film, tmp: got):
            got = q
            self.assertIsNone(p.play("a")[1])                                      # noch kein Soll
            p.accept("a")
            self.assertEqual(p.play("a")[1:4], (1.0, 1.0, []))
            p.write(self.dir / "soll.json", q + [{"title": "B", "group": "", "text": ""}])       # von Hand ergänzt
            self.assertEqual(p.play("a")[1:3], (0.5, 1.0))
            p.accept("a")                                                          # bekannte Lücke: Soll bleibt, Quote gilt
            self.assertEqual(p.play("a")[1:3], (0.5, 0.5))
            self.assertEqual(len(json.loads((self.dir / "soll.json").read_text(encoding="utf-8"))), 2)


if __name__ == "__main__":
    unittest.main()
