"""Kisten (bridge/chests.py, bridge/storage.py): Raster und Mengen aus gezeichneten Bildern, Wiedererkennen, Zusammenzählen."""
import asyncio
import json
import random
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

from bridge import chests as c
from bridge import mapfollow, storage

LIBS = mapfollow.libs()


def panel(title, cells, own=False, hidden=False):
    return {"title": title, "own": own, "hidden": hidden, "cells": {(i % 8, i // 8): v for i, v in enumerate(cells) if v}}


class Chests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.keep = mock.Mock(store=self.dir)
        self.s = storage.Storage(self.keep)
        self.now = 0

    def see(self, *panels, tip=None, close=True):
        self.now += 1
        out = self.s.take("spiel", list(panels), tip, self.now)
        if close:
            self.s.open = None
        return out

    def named(self, **names):
        self.s.load("spiel")["things"] = [{"id": i, "name": n} for n, i in names.items()]

    def boxes(self):
        return [(b["title"], sum(x["n"] for x in b["items"])) for b in self.s.view("spiel")["boxes"]]

    def test_same_chest_is_not_counted_twice(self):
        self.named(Stein=1, Holz=2)
        bag = panel("Rucksack", [(2, 5)], own=True)
        self.assertTrue(self.see(bag, panel("Kiste", [(1, 60), (2, 10)])))
        self.assertFalse(self.see(bag, panel("Kiste", [(1, 60), (2, 10)])))
        v = self.s.view("spiel")
        self.assertEqual([(i["name"], i["n"]) for i in v["all"]], [("Holz", 15), ("Stein", 60)])
        self.assertEqual([b["own"] for b in v["boxes"]], [True, False])
        self.assertEqual(self.s.stored("spiel"), {"stein": 60, "holz": 10})       # ohne Rucksack

    def test_two_chests_with_the_same_name(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        one, two = [(1, 60), (2, 10)], [(3, 4), (4, 8), (5, 1)]
        for _ in range(2):
            self.see(bag, panel("Kiste", one))
            self.see(bag, panel("Kiste", two))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Kiste", 70), ("Kiste", 13)])

    def test_change_while_open_and_reopened(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(1, 60), (2, 10)]), close=False)
        self.see(bag, panel("Kiste", [(7, 3)]), close=False)                       # alles getauscht, solange sie offen ist
        self.see(bag, panel("Kiste", [(7, 3)]))
        self.see(bag, panel("Kiste", [(7, 3)]))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Kiste", 3)])

    def test_renamed_chest_stays_the_same(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        self.see(bag, panel("Kiste", inside), close=False)
        self.see(bag, panel("Schmi", inside), close=False)                         # mitten im Tippen
        self.assertEqual(self.boxes()[1], ("Kiste", 71))
        self.see(bag, panel("Schmiede", inside), close=False)
        self.see(bag, panel("Schmiede", inside))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Schmiede", 71)])
        self.see(bag, panel("Schmiede", [(5, 5)]))                                 # eigener Name: auch mit ganz anderem Inhalt dieselbe
        self.see(bag, panel("Kiste", [(6, 2)]))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Kiste", 2), ("Schmiede", 5)])

    def test_covered_slots_keep_what_was_there(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(1, 60), (2, 10), (3, 5)]), close=False)
        self.see(bag, panel("Kiste", [(1, 60)], hidden=True), close=False)
        self.assertEqual(self.boxes()[1], ("Kiste", 75))
        self.see(bag, panel("Kiste", [(1, None), (2, 10), (3, 5)]))                # Menge nicht lesbar: die alte gilt
        self.assertEqual(self.boxes()[1], ("Kiste", 75))

    def test_name_from_the_hint_window(self):
        self.s.load("spiel")["things"] = [{"id": 1, "name": ""}]
        bag = panel("Rucksack", [(1, 7)], own=True)
        self.see(bag, tip=(0, (0, 0), "Stein"))
        self.assertEqual(self.s.view("spiel")["all"][0]["name"], "Stein")
        self.see(bag, tip=(0, (0, 0), "Stcin"))                                    # verlesen: einmal zählt nicht
        self.assertEqual(self.s.view("spiel")["all"][0]["name"], "Stein")
        self.see(bag, tip=(0, (0, 0), "Kiesel"))
        self.see(bag, tip=(0, (0, 0), "Kiesel"))
        self.assertEqual(self.s.view("spiel")["all"][0]["name"], "Kiesel")

    def test_drop_save_and_broken_file(self):
        self.see(panel("Rucksack", [(1, 7)], own=True), panel("Kiste", [(2, 3)]))
        self.s.save("spiel")
        again = storage.Storage(self.keep)
        self.assertEqual(again.view("spiel"), self.s.view("spiel"))
        self.assertTrue(again.drop("spiel", 2))
        self.assertFalse(again.drop("spiel", 2))
        self.assertEqual(len(storage.Storage(self.keep).view("spiel")["boxes"]), 1)
        for bad in ("{", "[]", json.dumps({"things": [], "boxes": [{"id": 1}], "plain": []})):
            (self.dir / "spiel/kisten.json").write_text(bad, encoding="utf-8")
            with self.assertLogs("kisten", "ERROR"):
                self.assertEqual(storage.Storage(self.keep).view("spiel"), {"all": [], "boxes": []})
            for f in self.dir.glob("spiel/kisten-kaputt-*"):
                f.unlink()

    def test_only_survival_games_are_watched(self):
        b = self.keep.bridge
        b.game, b.mapfollow.installed.return_value = "spiel", True
        self.keep.kind.return_value = "rpg"
        self.assertIsNone(self.s.active())
        self.keep.kind.return_value = "survival"
        self.assertEqual(self.s.active(), "spiel")
        b.mapfollow.installed.return_value = False
        self.assertIsNone(self.s.active())


class Amounts(unittest.TestCase):
    def test_needs_repetition_and_the_right_length(self):
        found = [(None, 1), (None, 3), (None, 2), (None, 2)]
        def z(i, t):
            return {"t": t, "x": 0.1, "y": (30 + i * 64) / 400, "w": 0.1, "h": 40 / 400}
        page = ([z(0, "222"), z(1, "ioo ioo ioo"), z(2, "00 00 00"), z(3, "41")], 400, 64)
        self.assertEqual(c.amounts(found, [page]), [2, 100, None, None])           # 00: die 1 fehlt, 41: nur einmal gelesen

    def test_first_row_empty(self):
        """Plätze zählen von der Ecke des Fensters aus."""
        def z(t, x):
            return {"t": t, "x": x, "y": 100, "w": 200, "h": 20}
        bag = {"x": 1000, "y": 200, "step": 94, "cells": {(0, 0)}, "filled": {(0, 0)}}
        box = {"x": 2094, "y": 294, "step": 94, "cells": {(0, 0)}, "filled": {(0, 0)}}
        c.headed([bag, box], [z("BACKPACK", 1229), z("STORAGE CHEST", 2229)])
        self.assertEqual((bag["off"], box["off"], box["cols"]), ((0, 0), (1, 1), 8))

    def test_headings(self):
        def z(t, x, y=100, h=20):
            return {"t": t, "x": x, "y": y, "w": 200, "h": h}
        bag, box = ({"x": x, "y": 200, "step": 94, "cells": {(0, 0)}, "filled": {(0, 0)}} for x in (1000, 2000))
        lines = [z("BACKPACK", 1230), z("STORAGE CHEST", 2230)]
        self.assertEqual(c.headed([bag, box], lines), [("BACKPACK", bag), ("STORAGE CHEST", box)])
        self.assertEqual(c.headed([bag], lines), [("BACKPACK", bag), ("STORAGE CHEST", None)])    # leere Kiste
        self.assertEqual(c.headed([box], lines[1:]), [])                           # ohne Rucksack: Händler oder Menü
        self.assertEqual(c.headed([bag], [z("WORLD", 1050), z("BACKPACK", 1500)]), [])            # Reiterleiste eines Menüs


@unittest.skipUnless(LIBS, "OpenCV fehlt")
class Picture(unittest.TestCase):
    """Zwei gezeichnete Raster vor unruhigem Hintergrund."""

    def draw(self, bags, w=2560, h=1440, tip=None):
        cv, np = LIBS
        img = np.random.default_rng(1).integers(40, 90, (h // 8, w // 8, 3), np.uint8)
        img = cv.resize(img, (w, h), interpolation=cv.INTER_CUBIC)
        for x0, things in bags:
            cv.rectangle(img, (x0 - 40, 60), (x0 + 800, 1200), (45, 43, 40), -1)
            for i, (kind, n) in enumerate(things):
                x, y = x0 + i % 8 * 94, 160 + i // 8 * 94
                cv.rectangle(img, (x, y), (x + 90, y + 90), (110, 108, 105), -1)
                rnd = random.Random(kind)
                for _ in range(9):
                    a = [rnd.randint(26, 62) for _ in range(4)]
                    cv.line(img, (x + a[0], y + a[1]), (x + a[2], y + a[3]), [rnd.choice((0, 40, 200, 250)) for _ in range(3)], 4)
                cv.rectangle(img, (x, y), (x + 90, y + 90), (170, 180, 170), 2)
                if n > 1:
                    (tw, _), _ = cv.getTextSize(str(n), cv.FONT_HERSHEY_SIMPLEX, 0.6, 2)
                    cv.putText(img, str(n), (x + 82 - tw, y + 80), cv.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2, cv.LINE_AA)
        if tip:
            cv.rectangle(img, tip[:2], tip[2:], (15, 15, 15), -1)
        return img

    def test_grids_icons_and_windows(self):
        cv, np = LIBS
        bag, box = [(k, k + 1) for k in range(10)], [(3, 1), (20, 5), (7, 12)]
        img = self.draw([(300, bag), (1300, box)])
        grids, over = c.scan(cv, np, img)
        self.assertEqual(sorted(len(g["filled"]) for g in grids), [3, 10])
        self.assertEqual(over, [])
        grids.sort(key=lambda g: g["x"])
        icons = [[c.icon(cv, img, g["x"] + q[0] * g["step"], g["y"] + q[1] * g["step"], g["side"]) for q in sorted(g["filled"], key=lambda q: (q[1], q[0]))] for g in grids]
        d = c.distances(cv, np, icons[1], icons[0])
        self.assertEqual((int(d[0].argmin()), int(d[2].argmin())), (3, 7))
        self.assertLess(max(d[0].min(), d[2].min()), c.SAME)
        self.assertGreater(d[1].min(), c.SAME)
        grids, over = c.scan(cv, np, self.draw([(300, bag), (1300, box)], tip=(500, 230, 1100, 600)))
        self.assertEqual(len(over), 1)
        g = min(grids, key=lambda g: g["x"])
        self.assertTrue(c.covered(g, (3, 1), over))
        self.assertFalse(c.covered(g, (0, 0), over))

    def test_name_from_the_hint_window(self):
        """Der Name gehört zu dem Feld, neben dem das Fenster liegt."""
        cv, np = LIBS
        img = self.draw([(300, [(k, 1) for k in range(8)])], tip=(300 + 3 * 94 - 2, 230, 1100, 600))
        cv.rectangle(img, (300 + 2 * 94, 160), (300 + 2 * 94 + 90, 250), (255, 255, 255), 3)
        with tempfile.TemporaryDirectory() as tmp:
            pic, name = c.hint(cv, np, img, lambda files: [[{"t": "Stein", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1}]], Path(tmp))
            self.assertEqual((name, list(Path(tmp).iterdir())), ("Stein", []))
        g = c.scan(cv, np, self.draw([(300, [(k, 1) for k in range(8)])]))[0][0]
        all_ = [c.icon(cv, self.draw([(300, [(k, 1) for k in range(8)])]), g["x"] + k * g["step"], g["y"], g["side"]) for k in range(8)]
        self.assertEqual(int(c.distances(cv, np, [pic], all_).argmin()), 2)

    def test_game_world_has_no_grid(self):
        cv, np = LIBS
        self.assertEqual(c.scan(cv, np, self.draw([]))[0], [])
        self.assertEqual(c.lattices(np, [(10, 10, 90), (400, 90, 40)]), [])        # zwei verschieden große: endet trotzdem

    def test_watching_reads_only_what_changed(self):
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            keep.bridge.mapfollow._is_game = lambda gid, exe: True
            s, cam, reads, clock = storage.Storage(keep), mock.Mock(), [], [0.0]

            def ocr(files):                                   # Überschriften über den beiden Rastern, Mengen liest hier niemand
                reads.append([f.name for f in files])
                self.assertTrue(all(f.is_file() for f in files))
                return [[{"t": t, "x": x / 2560, "y": 0.4, "w": 0.08, "h": 0.15} for t, x in (("Rucksack", 560), ("Kiste", 1560))]] + [[]] * (len(files) - 1)
            s.read = ocr

            def look(img):
                cam.grab.return_value = cv.cvtColor(img, cv.COLOR_BGR2BGRA)
                clock[0] += 0.3
                s.watch("spiel")
                return bool(s.digest())
            one = self.draw([(300, [(k, 1) for k in range(5)]), (1300, [(8, 1), (9, 1)])])
            two = self.draw([(300, [(k, 1) for k in range(4)]), (1300, [(8, 1), (9, 1), (4, 1)])])
            with mock.patch.object(storage, "foreground", lambda: ("spiel.exe", (0, 0, 9, 9))), \
                    mock.patch.object(storage, "Grabber", lambda np: cam), mock.patch.object(storage.time, "monotonic", lambda: clock[0]):
                self.assertEqual([look(one) for _ in range(5)], [False, True, False, False, False])
                self.assertEqual([look(two) for _ in range(3)], [False, True, False])
                self.assertEqual(len(reads), 2)
                look(self.draw([])), look(self.draw([]))
                self.assertIsNone(s.before)
                self.assertFalse(any(look(two) for _ in range(3)))                  # wieder geöffnet: nichts Neues
                # Verschoben, während noch gelesen wird: Das überholte Bild zählt nicht, das letzte vor dem Schließen schon
                three = self.draw([(300, [(k, 1) for k in range(3)]), (1300, [(8, 1), (9, 1), (4, 1), (30, 1)])])
                normal = s.read
                look(two)

                def late(files):
                    s.read = normal
                    cam.grab.return_value = cv.cvtColor(two, cv.COLOR_BGR2BGRA)
                    for _ in range(2):
                        clock[0] += 0.3
                        s.watch("spiel")
                    for _ in range(2):
                        cam.grab.return_value = cv.cvtColor(self.draw([]), cv.COLOR_BGR2BGRA)
                        s.watch("spiel")
                    return normal(files)
                s.read = late
                self.assertFalse(look(three) or look(three))
                self.assertEqual(len(s.frames), 1)
                self.assertFalse(s.digest())
                self.assertNotIn(30, [t["id"] for t in s.load("spiel")["things"]])
            v = s.view("spiel")
            self.assertEqual([(b["title"], len(b["items"])) for b in v["boxes"]], [("Rucksack", 4), ("Kiste", 3)])
            self.assertEqual(len(v["all"]), 7)
            self.assertEqual(sorted(f.name for f in Path(tmp, "spiel").iterdir()), sorted(["kisten.json"] + [f"kiste-{i}.jpg" for i in range(1, 8)]))


class Loop(unittest.IsolatedAsyncioTestCase):
    async def test_errors_do_not_end_the_watch(self):
        keep = mock.Mock(store=Path("."))
        keep.tell, keep.bridge.game = mock.AsyncMock(), "spiel"
        s = storage.Storage(keep)
        s.active = lambda: "spiel"
        s.data["spiel"] = {"things": [], "boxes": [], "plain": []}
        looks, reads, real = iter([OSError("gesperrt")]), iter([RuntimeError("Texterkennung"), "spiel"]), asyncio.sleep

        def watch(gid):
            s.frames.append("Bild")
            if e := next(looks, None):
                raise e

        def digest():
            s.frames.clear()
            v = next(reads, None)
            if isinstance(v, Exception):
                raise v
            return v
        s.watch, s.digest = watch, digest
        with mock.patch.object(storage, "asyncio", types.SimpleNamespace(get_running_loop=asyncio.get_running_loop, ensure_future=asyncio.ensure_future,
                                                                         sleep=lambda t: real(0.001))), self.assertLogs("kisten", "INFO") as logs:
            t = asyncio.ensure_future(s.run())
            await real(0.3)
            t.cancel()
        self.assertEqual([r.levelname for r in logs.records], ["ERROR", "ERROR", "INFO"])
        keep.tell.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
