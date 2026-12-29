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
        want = {"Kiste": {"Holz": 5, "Stein": 2}}
        self.assertEqual(p.compare("kisten", want, {"Kiste": {"Stein": 2, "Holz": 5}}), (1.0, []))
        rate, notes = p.compare("kisten", want, {"Kiste": {"Holz": 6, "Stein": 2}})
        self.assertEqual((rate, notes), (0.5, ["fehlt: Kiste / Holz 5", "zu viel: Kiste / Holz 6"]))

    def test_map(self):
        a = {"karte": "a", "x": 1.0, "y": 1.0, "dir": 355, "breite": 1.0}
        self.assertEqual(p.compare("karte", [a, None], [dict(a, x=1.003, dir=5), None]), (1.0, []))
        for other in (dict(a, x=1.02), dict(a, dir=30), dict(a, dir=None), dict(a, karte="b"), None):
            self.assertEqual(p.compare("karte", [a, None], [other, None])[0], 0.5, other)
        self.assertEqual(p.compare("karte", [None], [a])[0], 0.0)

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
