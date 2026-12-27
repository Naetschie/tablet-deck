"""Geschätzte Flugzeit aus eigenen Sprüngen (bridge/sctelemetry/pace.py)."""
import tempfile
import unittest
from pathlib import Path

from bridge.sctelemetry.pace import FILE, KEEP, SHIPS, Pace, fit, seconds


class PaceTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.p = Pace(self.root)

    def test_one_jump_only_similar_distances(self):
        self.p.add("A", 30e9, 90)
        f = self.p.get("A")
        self.assertAlmostEqual(seconds(f, 40), 120, delta=1)
        self.assertIsNone(seconds(f, 60))
        self.assertIsNone(seconds(f, 5))
        self.assertIsNone(self.p.get("B"))

    def test_run_up_and_speed(self):
        f = fit([(10, 50), (20, 80), (40, 140)])        # 20 s Anlauf, 3 s je Gm
        self.assertEqual(f[:2], (20.0, 3.0))
        self.assertEqual(seconds(f, 30), 110)

    def test_implausible_fit_falls_back(self):
        self.assertEqual(fit([(10, 100), (40, 90)])[0], 0.0)

    def test_other_drive_starts_over(self):
        self.p.add("A", 30e9, 90)
        self.p.add("A", 30e9, 95)
        self.assertEqual(len(self.p.ships["A"]), 2)
        self.p.add("A", 30e9, 50)
        self.assertEqual(self.p.ships["A"], [(30.0, 50)])

    def test_ignored(self):
        for args in ((None, 30e9, 90), ("A", None, 90), ("A", 1e8, 90), ("A", 30e9, 1), ("A", 30e9, 9999)):
            self.p.add(*args)
        self.assertEqual(self.p.ships, {})
        self.assertFalse((self.root / FILE).exists())

    def test_saved_and_limited(self):
        for i in range(KEEP + 3):
            self.p.add("A", 30e9, 90 + i)
        self.assertEqual(len(Pace(self.root).ships["A"]), KEEP)
        self.assertEqual(Pace(self.root).get("A"), self.p.get("A"))
        for i in range(SHIPS):
            self.p.add(f"S{i}", 30e9, 90)
        self.assertEqual(len(self.p.ships), SHIPS)
        self.assertIsNone(self.p.get("A"))

    def test_broken_file(self):
        for raw in ("", "[]", '{"A": 5}', '{"A": [[1]]}', '{"A": [["x", 1]]}', '{"A": []}'):
            (self.root / FILE).write_text(raw, encoding="utf-8")
            self.assertIsNone(Pace(self.root).get("A"), raw)


if __name__ == "__main__":
    unittest.main()
