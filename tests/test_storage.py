"""Kisten (bridge/chests.py, bridge/storage.py): Raster und Mengen aus gezeichneten Bildern, Wiedererkennen, Zusammenzählen."""
import asyncio
import json
import random
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

from bridge import chests as c
from bridge import mapfollow, rounds, share, storage

LIBS = mapfollow.libs()


def panel(title, cells, own=False, hidden=(), mark="# "):
    return {"title": title if own else mark + title, "own": own, "hidden": hidden, "cells": {(i % 8, i // 8): v for i, v in enumerate(cells) if v}}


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

    def every(self):
        """Wie boxes(), mit den Kisten ohne #: nach Namen, die ältere zuerst."""
        names = self.s.load("spiel")["boxes"]
        return [(b["title"], sum(c[3] or 0 for c in b["cells"])) for b in sorted(names, key=lambda b: (not b.get("own"), b["title"].casefold(), b["id"]))]

    def test_same_chest_is_not_counted_twice(self):
        self.named(Stein=1, Holz=2)
        bag = panel("Rucksack", [(2, 5)], own=True)
        self.assertTrue(self.see(bag, panel("Kiste", [(1, 60), (2, 10)])))
        self.assertFalse(self.see(bag, panel("Kiste", [(1, 60), (2, 10)])))
        v = self.s.view("spiel")
        self.assertEqual([(i["name"], i["n"]) for i in v["all"]], [("Holz", 15), ("Stein", 60)])
        self.assertEqual([b["own"] for b in v["boxes"]], [True, False])
        self.assertEqual(self.s.stored("spiel"), {"stein": "60", "holz": "10"})   # ohne Rucksack

    def loot(self):
        return [(b["title"], [i["n"] for i in b["items"]], b["like"] and b["like"]["title"]) for b in self.s.view("spiel")["loot"]]

    def test_chest_without_mark_is_only_loot(self):
        """Ohne # im Namen zählt sie nirgends mit, bis der Spieler sie behält."""
        self.named(Stein=1, Holz=2)
        bag = panel("Rucksack", [(2, 5)], own=True)
        self.see(bag, panel("Holzlager", [(1, 60)]))
        self.see(bag, panel("Truhe", [(1, 7), (2, 3)], mark=""))
        self.see(bag, panel("Truhe", [(1, 7), (2, 3)], mark=""))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 5), ("Holzlager", 60)], [("Truhe", [3, 7], None)]))
        self.assertEqual([(i["name"], i["n"]) for i in self.s.view("spiel")["all"]], [("Holz", 5), ("Stein", 60)])
        self.assertEqual(self.s.stored("spiel"), {"stein": "60"})
        box = self.s.view("spiel")["loot"][0]["id"]
        self.assertTrue(self.s.adopt("spiel", box))
        self.assertFalse(self.s.adopt("spiel", box))
        self.see(bag, panel("Truhe", [(1, 7), (2, 3)], mark=""), close=False)
        self.see(bag, panel("Truhe", [(1, 7), (2, 2)], mark=""))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 5), ("Holzlager", 60), ("Truhe", 9)], []))

    def test_mark_can_be_anywhere_and_comes_later(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        for title in ("#Erz", "# Erz", "Erz #", "Erz#", "E # rz"):
            self.s.load("spiel")["boxes"].clear()
            self.see(bag, panel(title, inside, mark=""))
            self.assertEqual((self.boxes()[1][0].replace(" ", ""), self.loot()), ("Erz", []), title)
        self.s.load("spiel")["boxes"].clear()
        self.see(bag, panel("Kiste", inside, mark=""), close=False)                # im Spiel umbenannt, solange sie offen ist
        self.assertEqual(len(self.loot()), 1)
        self.see(bag, panel("Erz", inside), close=False)
        self.see(bag, panel("Erz", inside))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Erz", 71)], []))

    def test_chests_from_before_stay(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.s.load("spiel")["boxes"].append({"id": 1, "title": "Dinge", "own": False, "ts": 0, "cells": [[0, 0, 1, 60], [1, 0, 2, 10], [2, 0, 3, 4]]})
        self.see(bag, panel("Dinge", [(1, 55), (2, 10), (3, 4)], mark=""))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Dinge", 69)], []))
        self.see(bag, panel("Dinge", [(1, 5), (4, 10), (3, 9)], mark=""))          # stark verändert: nachfragen
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Dinge", 69)], [("Dinge", [5, 9, 10], "Dinge")]))
        box = self.s.view("spiel")["loot"][0]
        self.assertFalse(self.s.adopt("spiel", box["id"], 99))
        self.assertTrue(self.s.adopt("spiel", box["id"], box["like"]["id"]))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Dinge", 24)], []))

    def test_adopted_while_still_open(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.s.load("spiel")["boxes"].append({"id": 1, "title": "Dinge", "own": False, "ts": 0, "cells": [[0, 0, 1, 60], [1, 0, 2, 10]]})
        self.see(bag, panel("Dinge", [(1, 5), (4, 10)], mark=""), close=False)
        self.assertTrue(self.s.adopt("spiel", self.s.view("spiel")["loot"][0]["id"], 1))
        self.see(bag, panel("Dinge", [(8, 8)], mark=""))                           # weiter umgeräumt
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Dinge", 8)], []))

    def test_loot_never_overwrites_a_marked_chest(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        self.see(bag, panel("Kiste", inside), close=False)
        self.see(bag, panel("Schatz", inside), close=False)
        self.see(bag, panel("Schatz", inside))
        self.see(bag, panel("Schatz", [(1, 2)], mark=""))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Schatz", 71)], [("Schatz", [2], "Schatz")]))

    def own_name(self):
        """Eine Kiste, die im Spiel „# Holz“ genannt wurde: Ihr Inhalt darf sich stark ändern."""
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        self.see(bag, panel("Kiste", inside), close=False)
        self.see(bag, panel("Holz", inside), close=False)
        self.see(bag, panel("Holz", inside))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Holz", 71)])
        return bag

    def test_mark_missed_at_first(self):
        bag, new = self.own_name(), [(1, 20), (4, 5), (5, 5)]
        self.s.last = "Bild"
        self.see(bag, panel("Holz", new, mark=""), close=False)
        self.assertIsNone(self.s.last)                                             # gleich noch einmal lesen
        self.see(bag, panel("Holz", new), close=False)
        self.see(bag, panel("Holz", new))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Holz", 30)], []))

    def test_mark_missed_for_a_whole_visit(self):
        bag, new = self.own_name(), [(1, 20), (4, 5), (5, 5)]
        self.see(bag, panel("Holz", new, mark=""))
        self.assertEqual((self.boxes()[1:], self.loot()), ([("Holz", 71)], [("Holz", [20, 5, 5], "Holz")]))
        self.assertTrue(self.s.adopt("spiel", self.s.view("spiel")["loot"][0]["id"], 2))
        self.see(bag, panel("Holz", new))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Holz", 30)], []))

    def test_second_chest_gets_the_same_marked_name(self):
        """Der Name entscheidet, auch wenn sie ihn gerade erst bekam: kein zweiter Eintrag."""
        other = [(1, 7), (7, 3), (8, 2)]
        for close in (False, True):                                                # offen umbenannt, oder das Spiel schließt sie dafür
            self.s.load("spiel")["boxes"].clear()
            self.s.open = None
            bag = self.own_name()
            self.see(bag, panel("Holz", other, mark=""), close=close)
            self.now += 10_000
            self.see(bag, panel("Holz", other), close=False)
            self.see(bag, panel("Holz", other))
            self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Holz", 12)], []), close)

    def test_marked_while_the_game_closes_the_chest(self):
        """Beim Umbenennen kurz zu, danach ist eine Menge unlesbar und ein Ding neu gelesen: trotzdem dieselbe."""
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(i, 5) for i in range(1, 15)]
        self.s.take("spiel", [bag, panel("Truhe", inside, mark="")], None, 1, 1)
        self.s.take("spiel", [bag, panel("Holz", [*inside[:-1], (14, None), (15, 1)])], None, 2, 2)
        self.assertEqual((len(self.boxes()), self.loot()), (2, []))
        self.s.take("spiel", [bag, panel("Truhe", [(i, 5) for i in range(20, 30)], mark="")], None, 3, 3)      # eine ganz andere bleibt stehen
        self.s.take("spiel", [bag, panel("Erz", inside[:5])], None, 4, 4)
        self.assertEqual((len(self.boxes()), len(self.loot())), (3, 1))

    def test_same_chest_listed_twice_becomes_one(self):
        """Gleichnamige Kisten: Ein halb verdeckter erster Blick legt eine zweite an. Sobald alles zu sehen ist, verschwindet sie."""
        bag, full = panel("Rucksack", [(9, 1)], own=True), [(i, 10 * i) for i in range(1, 13)]
        def start(*others):
            self.s.open = None
            self.s.load("spiel")["boxes"][:] = [{"id": 5 + i, "title": t, "own": False, "ts": i, "cells": [[c % 8, c // 8, *v] for c, v in enumerate(cells) if v], **more}
                                                for i, (t, cells, more) in enumerate(others)]
        mark, half = {"mark": True}, [None, None, *full[2:5]]
        part = {"mark": True, "half": [[c, r] for c in range(8) for r in range(3)]}
        start(("Lager", full, mark), ("Lager", [*full[:-1], (12, 7)], mark), ("Lager", half, part), ("Truhe", full, {"loot": True}))
        self.see(bag, panel("Lager", full))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Lager", 780)], []))
        for other in (("Lager", [(1, 10), (2, 21), (3, 30)], part),                # Menge anders
                      ("Lager", [(1, 10), (2, 20)], part),                         # zu wenig, um es zu wissen
                      ("Lager", full[:3], mark),                                   # ganz gelesen, nur dieselben Stapel am Anfang
                      ("Lager", [*full[:9], (10, 5), (11, 6), (12, 7)], mark),     # mehrere Mengen anders
                      ("Erz", full, mark), ("Lager", [], mark)):                   # anderer Name, leer
            start(("Lager", full, mark), other)
            self.see(bag, panel("Lager", full))
            self.assertEqual(len(self.boxes()), 3, other)
        start(("Lager", full, mark), ("Lager", half, part))
        self.see(bag, panel("Lager", full, hidden=[(7, 3)]))                       # noch nicht alles zu sehen
        self.assertEqual(len(self.boxes()), 3)

    def test_emptied_chest_beside_empty_loot(self):
        bag = self.own_name()
        self.see(bag, panel("Holz", [], mark=""))
        self.see(bag, panel("Holz", [(1, 60), (2, 10), (3, 1)]), close=False)
        self.s.take("spiel", [bag, panel("Holz", [])], None, self.now + 1, 1)       # gleich danach wieder geöffnet, inzwischen leer
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Holz", 0)], [("Holz", [], None)]))

    def test_time_belongs_to_the_chest_that_changed(self):
        bag = self.own_name()
        self.see(bag, panel("Holz", [(1, 20), (4, 5), (5, 5)], mark=""))
        was = self.s.load("spiel")["boxes"][1]["ts"]
        self.see(panel("Rucksack", [(9, 2)], own=True), panel("Holz", [(1, 60), (2, 10), (3, 1)]))      # nur der Rucksack ist anders
        self.assertEqual(self.s.load("spiel")["boxes"][1]["ts"], was)
        self.assertEqual(self.loot()[0][2], "Holz")

    def test_outdated_loot_is_not_offered(self):
        bag = self.own_name()
        self.see(bag, panel("Holz", [(1, 20), (4, 5), (5, 5)], mark=""))
        self.assertEqual(self.loot()[0][2], "Holz")
        self.see(bag, panel("Holz", [(1, 60), (2, 10), (3, 2)]))                   # die eigene ist neuer
        self.assertIsNone(self.loot()[0][2])

    def test_forgetting_leaves_the_next_game_alone(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Truhe", [(1, 1)], mark=""))
        self.s.data["anderes"] = {"things": [], "boxes": [], "next": 1}
        self.s.take("anderes", [bag, panel("Kiste", [(1, 1)])], None, 99)
        was = self.s.open
        self.assertTrue(self.s.forget("spiel"))
        self.assertIs(self.s.open, was)

    def test_loot_with_the_same_name_does_not_split_a_chest(self):
        bag = self.own_name()
        self.see(bag, panel("Holz", [(7, 1), (8, 1)], mark=""))
        self.see(bag, panel("Holz", [(1, 20), (4, 5), (5, 5)]))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Holz", 30)], [("Holz", [1, 1], None)]))

    def test_replaced_chest_takes_the_new_name(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.s.load("spiel")["boxes"].append({"id": 1, "title": "Holz", "own": False, "ts": 0, "cells": [[i, 0, i + 1, 5] for i in range(4)]})
        self.see(bag, panel("Bretter", [(1, 5), (2, 5), (3, 5), (6, 9)], mark=""))
        box = self.s.view("spiel")["loot"][0]
        self.assertEqual(box["like"], {"id": 1, "title": "Holz"})
        self.assertTrue(self.s.adopt("spiel", box["id"], 1))
        self.see(bag, panel("Bretter", [(1, 5), (2, 5), (3, 5), (6, 7)], mark=""))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Bretter", 22)], []))

    def test_reopened_loot_is_the_newest(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        for i in [*range(storage.MAX_LOOT), 0, storage.MAX_LOOT]:
            self.see(bag, panel(f"Truhe {chr(65 + i)}", [(20 + i, 1)], mark=""))
        self.assertEqual([t for t, _, _ in self.loot()][:3], ["Truhe M", "Truhe A", "Truhe L"])

    def test_loot_is_forgotten(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        for i in range(storage.MAX_LOOT + 3):
            self.see(bag, panel(f"Truhe {chr(65 + i)}", [(20 + i, 1)], mark=""))
        self.assertEqual([t for t, _, _ in self.loot()], [f"Truhe {chr(65 + i)}" for i in range(storage.MAX_LOOT + 2, 2, -1)])        # die neuesten, neueste zuerst
        self.see(bag, panel("Erz", [(1, 1)]))
        self.assertTrue(self.s.forget("spiel"))
        self.assertFalse(self.s.forget("spiel"))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Erz", 1)], []))
        again = storage.Storage(self.keep)                 # so steht es auch in der Datei
        self.assertEqual([b["title"] for b in again.load("spiel")["boxes"]], ["Rucksack", "Erz"])

    def test_old_loot_is_gone_after_a_restart(self):
        now = int(storage.time.time() * 1000)
        self.s.load("spiel")["boxes"] += [{"id": i, "title": t, "own": False, "loot": True, "ts": ts, "cells": []} for i, t, ts in ((1, "Alt", now - 13 * 3600_000), (2, "Neu", now - 1000))]
        self.s.save("spiel")
        self.assertEqual([b["title"] for b in storage.Storage(self.keep).load("spiel")["boxes"]], ["Neu"])

    def test_two_chests_with_the_same_name(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        one, two = [(1, 60), (2, 10)], [(3, 4), (4, 8), (5, 1)]
        for _ in range(2):
            self.see(bag, panel("Kiste", one, mark=""))
            self.see(bag, panel("Kiste", two, mark=""))
        self.assertEqual(self.every(), [("Rucksack", 1), ("Kiste", 70), ("Kiste", 13)])

    def test_name_with_mark_decides(self):
        """Andere Spieler räumen um: Mit # entscheidet nur der Name, der Inhalt darf ganz anders sein."""
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Waffen 1", [(1, 5), (2, 5), (3, 5)]))
        self.see(bag, panel("Waffen 2", [(4, 6), (5, 6), (6, 6)]))
        self.see(bag, panel("Waffen 1", [(7, 1), (8, 1), (10, 1), (11, 1)]))
        self.see(bag, panel("Waffen 2", []))
        self.see(bag, panel("Waffen 1", [(1, 2)]))
        self.see(bag, panel("Waffen 2", [(i, 1) for i in range(20, 30)]))
        self.assertEqual((self.boxes(), self.loot()), ([("Rucksack", 1), ("Waffen 1", 2), ("Waffen 2", 10)], []))
        self.see(bag, panel("Waffen 2", [(i, 1) for i in range(20, 30)]), close=False)       # das Schließen ging unter
        self.see(bag, panel("Waffen 3", [(1, 7), (2, 7), (3, 7)]), close=False)
        self.see(bag, panel("Waffen 1", [(5, 3)]))
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 3), ("Waffen 2", 10), ("Waffen 3", 21)])

    def test_misread_number_overwrites_nothing(self):
        bag, one, two = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)], [(4, 6), (5, 6), (6, 6)]
        self.see(bag, panel("Waffen 1", one))
        self.see(bag, panel("Waffen 7", two))
        self.s.last = "Bild"
        self.see(bag, panel("Waffen 7", one), close=False)                         # Inhalt von 1: verlesen?
        self.assertIsNone(self.s.last)                                             # gleich noch einmal lesen
        self.see(bag, panel("Waffen 1", one))
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 15), ("Waffen 7", 18)])
        self.see(bag, panel("Waffen 7", one), close=False)
        self.see(bag, panel("Waffen 7", one))                                      # zweimal so gelesen: Dann steht es da
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 15), ("Waffen 7", 15)])
        self.s.last = "Bild"
        self.see(bag, panel("Waffcn 7", two), close=False)                         # neu, aber fast wie eine bekannte
        self.assertIsNone(self.s.last)
        self.see(bag, panel("Waffen 7", two), close=False)
        self.see(bag, panel("Waffen 7", two))
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 15), ("Waffen 7", 18)])

    def test_contents_moved_to_another_chest(self):
        """Der Inhalt von 1 liegt jetzt in 2, und jemand schaut immer nur kurz hinein: Keine Kiste bekommt den Namen der anderen."""
        bag, one, two = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)], [(4, 6), (5, 6), (6, 6)]
        self.see(bag, panel("Waffen 1", one))
        self.see(bag, panel("Waffen 2", two))
        for _ in range(3):
            self.s.last = "Bild"
            self.see(bag, panel("Waffen 2", one))
            self.assertIsNone(self.s.last)
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 15), ("Waffen 2", 18)])
        self.see(bag, panel("Waffen 2", one), close=False)                         # lange genug offen
        self.see(bag, panel("Waffen 2", one))
        self.see(bag, panel("Waffen 1", []))
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 0), ("Waffen 2", 15)])

    def test_title_misread_while_open(self):
        bag, one = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)]
        self.see(bag, panel("Waffen 7", [(4, 6), (5, 6), (6, 6)]))
        for t in ("Waffen 1", "Waffen 7", "Waffen 1", "Waffen 7", "Waffen 1"):     # nie zweimal nacheinander verlesen
            self.see(bag, panel(t, one), close=False)
        self.assertEqual(self.boxes()[1:], [("Waffen 1", 15), ("Waffen 7", 18)])

    def test_two_chests_share_a_marked_name(self):
        """Der Hub kann sie nicht trennen, aber er merkt es: Der alte Inhalt ist wieder da."""
        bag, one, two = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)], [(4, 6), (5, 6), (6, 6)]
        def twice():
            return [b["title"] for b in self.s.view("spiel")["boxes"] if b.get("twice")]
        self.see(bag, panel("Holz", one))
        self.see(bag, panel("Holz", two))                                          # nur umgeräumt?
        self.assertEqual(twice(), [])
        self.see(bag, panel("Holz", one))
        self.assertEqual((self.boxes()[1:], twice()), ([("Holz", 15)], ["Holz"]))
        for _ in range(2):
            self.see(bag, panel("Holz 2", two), close=False)                       # die andere heißt jetzt anders
        self.assertEqual((self.boxes()[1:], twice()), ([("Holz", 15), ("Holz 2", 18)], []))

    def test_marked_chests_from_before_with_one_name(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.s.load("spiel")["boxes"] += [{"id": i, "title": "STORAGE", "own": False, "mark": True, "ts": i, "cells": [[c, 0, 10 * i + c, 5] for c in range(4)]} for i in (1, 2)]
        self.assertEqual([b.get("twice") for b in self.s.view("spiel")["boxes"]], [True, True])
        self.see(bag, panel("STORAGE", [(50, 1), (51, 1), (52, 1)]))               # keine dritte
        self.assertEqual(len(self.boxes()), 3)
        for _ in range(2):
            self.see(bag, panel("Erz", [(10 + c, 5) for c in range(4)]), close=False)       # umbenannt: am Inhalt erkannt
        self.assertEqual([t for t, _ in self.boxes()], ["Rucksack", "Erz", "STORAGE"])

    def test_change_while_open_and_reopened(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(1, 60), (2, 10)]), close=False)
        self.see(bag, panel("Kiste", [(7, 3)]), close=False)                       # alles getauscht, solange sie offen ist
        self.see(bag, panel("Kiste", [(7, 3)]))
        self.see(bag, panel("Kiste", [(7, 3)]))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Kiste", 3)])

    def test_renamed_chest_stays_the_same(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        self.see(bag, panel("Kiste", inside, mark=""), close=False)
        self.see(bag, panel("Schmi", inside, mark=""), close=False)                         # mitten im Tippen
        self.assertEqual(self.every()[1], ("Kiste", 71))
        self.see(bag, panel("Schmiede", inside, mark=""), close=False)
        self.see(bag, panel("Schmiede", inside, mark=""))
        self.assertEqual(self.every(), [("Rucksack", 1), ("Schmiede", 71)])
        self.see(bag, panel("Schmiede", [(1, 2), (5, 3)], mark=""))                         # eigener Name: auch mit deutlich anderem Inhalt dieselbe
        self.see(bag, panel("Schmiede", [(8, 4)], mark=""))                                 # gar nichts gleich: eine zweite
        self.see(bag, panel("Kiste", [(6, 2)], mark=""))
        self.assertEqual(self.every(), [("Rucksack", 1), ("Kiste", 2), ("Schmiede", 5), ("Schmiede", 4)])

    def test_renamed_while_the_game_closes_the_chest(self):
        """Manche Spiele schließen die Kiste für den Dialog: neue Überschrift beim nächsten Öffnen. Dann wird gleich noch einmal gelesen."""
        bag, visit = panel("Rucksack", [(9, 1)], own=True), 0
        for t, inside in (("Kiste", [(1, 60)]), ("Dinge", [(1, 60)]), ("Leer", [])):
            for title in dict.fromkeys(("Kiste", t)):
                visit += 1
                self.s.open = None if title == "Kiste" else self.s.open            # die andere stand woanders
                self.s.load("spiel")["boxes"][1:] = [] if title == "Kiste" else self.s.load("spiel")["boxes"][1:]
                self.s.last = self.s.base = "Bild"
                self.s.take("spiel", [bag, panel(title, inside)], None, visit, visit)
                if title != "Kiste":
                    self.assertIsNone(self.s.last)
                    self.s.take("spiel", [bag, panel(title, inside)], None, visit, visit)
            self.assertEqual([b[0] for b in self.boxes()], ["Rucksack", t])

    def test_title_misread_once(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10), (3, 1)]
        for t in ("Kiste", "Kjste", "Kiste", "Kjste", "Kiste"):
            self.see(bag, panel(t, inside))
        self.assertEqual(self.boxes(), [("Rucksack", 1), ("Kiste", 71)])

    def test_no_chest_overwrites_another(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Truhe", [(1, 50)], mark=""))
        self.see(bag, panel("Truhe", [(1, 20)], mark=""))                                   # dasselbe Ding am selben Platz, andere Menge
        self.see(bag, panel("Große Truhe", [(2, 5), (3, 5)], mark=""))
        self.see(bag, panel("Große Truhe", [(4, 5), (5, 5)], mark=""))
        self.see(bag, panel("Volle Truhe", [(1, 999)] * 8, mark=""))
        self.see(bag, panel("Volle Truhe", [(1, 999)] * 2, mark=""))
        self.assertEqual(self.every()[1:], [("Große Truhe", 10), ("Große Truhe", 10), ("Truhe", 50), ("Truhe", 20), ("Volle Truhe", 7992), ("Volle Truhe", 1998)])
        self.see(bag, panel("Stein C", [(6, 999), (6, 999), (6, 999), (6, 500)], mark=""))
        self.see(bag, panel("Stein D", [(6, 999), (6, 999), (6, 999), (6, 20)], mark=""))    # fast gleich gefüllt
        self.assertEqual([b[0] for b in self.every() if "Stein" in b[0]], ["Stein C", "Stein D"])

    def test_same_contents_different_names(self):
        bag, same = panel("Rucksack", [(9, 1)], own=True), [(6, 999), (6, 999), (6, 999)]
        for _ in range(3):
            for t in ("Stein A", "Stein B"):
                self.see(bag, panel(t, same), close=False)
                self.see(bag, panel(t, same))
        self.assertEqual(self.boxes()[1:], [("Stein A", 2997), ("Stein B", 2997)])

    def test_new_box_half_hidden_at_first(self):
        bag, all8 = panel("Rucksack", [(9, 1)], own=True), [(n, 5) for n in range(1, 9)]
        self.see(bag, panel("Kiste", all8[:4], hidden={(n, 0) for n in range(4, 8)}), close=False)
        self.see(bag, panel("Kiste", all8))
        self.assertEqual(self.boxes()[1:], [("Kiste", 40)])

    def test_second_chest_with_the_same_stacks_stays(self):
        bag, stacks = panel("Rucksack", [(9, 1)], own=True), [(1, 100), (2, 100), (3, 100)]
        self.see(bag, panel("Lager", stacks, mark=""))
        self.see(bag, panel("Lager", [*stacks, *((i, i) for i in range(4, 12))], mark=""))
        self.see(bag, panel("Lager", [*stacks, *((i, i) for i in range(4, 12))], mark=""))
        self.assertEqual(sorted(n for t, n in self.every() if t == "Lager"), [300, 360])

    def test_half_seen_chest_is_remembered_as_such(self):
        bag, full = panel("Rucksack", [(9, 1)], own=True), [(i, 10 * i) for i in range(1, 13)]
        self.see(bag, panel("Lager", full[:4], hidden=[(c, 0) for c in range(4, 8)]))
        box = self.s.data["spiel"]["boxes"][1]
        self.assertEqual(box["half"], [[4, 0], [5, 0], [6, 0], [7, 0]])
        self.see(bag, panel("Lager", full[:4], hidden=[(7, 0)]))           # nur was noch nie zu sehen war
        self.assertEqual(box["half"], [[7, 0]])
        self.see(bag, panel("Lager", full[:4]))
        self.assertNotIn("half", box)

    def test_empty_places_prove_another_chest(self):
        """Nur ein Platz war verdeckt, die übrigen waren leer: Eine vollere Kiste mit denselben Stapeln ist eine andere."""
        bag, stacks = panel("Rucksack", [(9, 1)], own=True), [(1, 100), (2, 100), (3, 100)]
        self.see(bag, panel("Lager", stacks, hidden=[(7, 3)], mark=""))
        for _ in range(2):
            self.see(bag, panel("Lager", [*stacks, *((i, i) for i in range(4, 13))], mark=""))
        self.assertEqual(sum(t == "Lager" for t, _ in self.every()), 2)

    def test_equipment_menu_is_not_the_backpack(self):
        """Enshrouded: Im Ausrüstungsmenü steht „Backpack Extension“ an einem Feld, das überschrieb den Rucksack."""
        bag = [(1, 5), (2, 3)]
        self.see(panel("BACKPACK", bag, own=True), panel("Holz", [(3, 1)]))
        for _ in range(3):
            self.assertFalse(self.see(panel("Backpack Extension", [(7, 1)], own=True), panel("Physical Armor", [], mark="")))
        self.assertEqual(self.boxes(), [("BACKPACK", 8), ("Holz", 1)])
        self.see(panel("BACKPACK.", [(1, 6)], own=True), panel("Holz", [(3, 1)]))        # verlesen ist es trotzdem der Rucksack
        self.assertEqual(self.boxes()[0][1], 6)
        for _ in range(2):
            self.see(panel("Rucksack", [(1, 7)], own=True), panel("Holz", [(3, 1)]))        # das Spiel wurde auf Deutsch gestellt
        self.assertEqual(self.boxes()[0], ("Rucksack", 7))

    def test_own_name_emptied(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(1, 5), (2, 5), (3, 5)]))
        for _ in range(2):
            self.see(bag, panel("Schmiede", [(1, 5), (2, 5), (3, 5)]))
        self.s.take("spiel", [bag, panel("Schmiede", [(1, 5), (2, 5), (3, 5)])], None, self.now, 1)
        self.s.take("spiel", [bag, panel("Schmiede", [])], None, self.now, 2)       # gleich wieder geöffnet
        self.assertEqual(self.boxes()[1:], [("Schmiede", 0)])

    def test_empty_box_never_clears_another_with_its_name(self):
        bag, full = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)]
        self.see(bag, panel("Kiste", full, mark=""))
        for _ in range(2):
            self.see(bag, panel("Holz", full, mark=""))
        for _ in range(2):
            self.see(bag, panel("Truhe", [(4, 1), (5, 1), (6, 1)], mark=""))                # inzwischen war eine andere offen
        self.see(bag, panel("Holz", [], mark=""))
        self.assertIn(("Holz", 15), self.every())

    def test_word_added_to_the_name(self):
        bag, same = panel("Rucksack", [(9, 1)], own=True), [(1, 5), (2, 5), (3, 5)]
        self.see(bag, panel("Kiste", same))
        for _ in range(2):
            self.see(bag, panel("Kiste Holz", same))
        for _ in range(2):
            self.see(bag, panel("Kiste", same))                                    # eine andere, gleich gefüllt
        self.assertEqual(self.boxes()[1:], [("Kiste", 15), ("Kiste Holz", 15)])

    def test_title_cut_off_at_first(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("rage Chest", [], mark=""), close=False)
        self.see(bag, panel("Storage Chest", [(1, 5)], mark=""), close=False)
        self.see(bag, panel("Storage Chest", [(1, 5)], mark=""))
        self.assertEqual(self.every()[1:], [("Storage Chest", 5)])
        self.see(bag, panel("Storage Chest", [(2, 7), (3, 7)], mark=""))                    # eine zweite, die auch so heißt
        self.assertEqual(self.every()[1:], [("Storage Chest", 5), ("Storage Chest", 14)])

    def test_renamed_back(self):
        bag, visit = panel("Rucksack", [(9, 1)], own=True), 0
        for t in ("Kiste", "Erz", "Kiste"):
            self.see(bag, panel(t, [(1, 5), (2, 5), (3, 5)]), close=False)
            self.see(bag, panel(t, [(1, 5), (2, 5), (3, 5)]), close=False)
        self.s.open = None
        self.see(bag, panel("Kiste", [(7, 1), (8, 1)], mark=""))                            # so heißt auch jede neue
        self.assertEqual(self.every()[1:], [("Kiste", 15), ("Kiste", 2)])

    def test_first_look_with_a_window_in_front(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(n, 5) for n in range(1, 7)], mark=""))
        self.see(bag, panel("Kiste", [(1, 5)], hidden={(7, 0)}, mark=""))
        self.assertEqual(self.every()[1:], [("Kiste", 30), ("Kiste", 5)])
        self.see(bag, panel("Kiste", [(1, 5), (2, 5), None, (4, 5), (5, 5), (6, 5)], hidden={(2, 0)}, mark=""))       # verdeckt: die erste
        self.assertEqual(self.every()[1:], [("Kiste", 30), ("Kiste", 5)])
        self.see(bag, panel("Kiste", [], hidden=True, mark=""))                             # nicht zu bestimmen: nichts geändert
        self.assertEqual(self.every()[1:], [("Kiste", 30), ("Kiste", 5)])
        self.see(bag, panel("Kiste", [(1, 5), (2, 5), (3, 5)], hidden={(3, 0), (4, 0), (5, 0)}, mark=""), close=False)
        self.see(bag, panel("Kiste", [(1, 5), (2, 5), (3, 5), (7, 1), (8, 1), (9, 1)], mark=""))                      # war doch eine andere
        self.assertEqual(self.every()[1:], [("Kiste", 30), ("Kiste", 5), ("Kiste", 18)])

    def test_change_of_chest_without_a_look_in_between(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Erz", [(1, 50), (2, 5)]), close=False)
        self.see(bag, panel("Holz", [(1, 50), (3, 4)]))
        self.assertEqual(self.boxes()[1:], [("Erz", 55), ("Holz", 54)])

    def test_similar_letters_are_the_same_name(self):
        bag, inside = panel("Rucksack", [(9, 1)], own=True), [(1, 60), (2, 10)]
        for t in ("TEST1", "TESTI", "TEST1"):
            self.see(bag, panel(t, inside))
        self.assertEqual(len(self.boxes()), 2)

    def test_visible_empty_slots_are_empty(self):
        self.see(panel("Rucksack", [(9, 1)], own=True), panel("Kiste", [(1, 60), (2, 10), (3, 5)]), close=False)
        self.see(panel("Rucksack", [(9, 1), (1, 60)], own=True, hidden={(5, 0)}), panel("Kiste", [None, (2, 10)], hidden={(2, 0)}))
        self.assertEqual(self.boxes(), [("Rucksack", 61), ("Kiste", 15)])

    def test_uncertain_amounts_are_marked(self):
        self.named(Stein=1, Holz=2)
        self.see(panel("Rucksack", [(9, 1)], own=True), panel("Kiste", [(1, 5), (1, None), (2, None)]))
        self.assertEqual(self.s.stored("spiel"), {"stein": "5+", "holz": "?"})

    def test_last_picture_of_every_chest_waits(self):
        for f in [("s", 1, 0), ("s", 1, 1)] + [("s", 2, n) for n in range(storage.FRAMES + 3)]:
            self.s.push(f)
        self.assertEqual(self.s.lost, 5)                                    # das Tablet sagt es
        self.assertEqual(self.s.pull(), [("s", 1, 1)])
        rest = []
        while got := self.s.pull():                                         # in Portionen, unkomprimiert sind sie groß
            self.assertLessEqual(len(got), storage.AT_ONCE)
            rest += [f[2] for f in got]
        self.assertEqual(rest, list(range(4, storage.FRAMES + 3)))

    def test_locked_file_is_not_set_aside(self):
        self.see(panel("Rucksack", [(1, 7)], own=True))
        self.s.save("spiel")
        again = storage.Storage(self.keep)
        with mock.patch.object(Path, "read_text", side_effect=PermissionError), self.assertLogs("kisten", "WARNING"):
            self.assertEqual(again.view("spiel"), {"all": [], "boxes": [], "loot": []})
        self.assertEqual(len(again.view("spiel")["boxes"]), 1)

    def test_covered_slots_keep_what_was_there(self):
        bag = panel("Rucksack", [(9, 1)], own=True)
        self.see(bag, panel("Kiste", [(1, 60), (2, 10), (3, 5)]), close=False)
        self.see(bag, panel("Kiste", [(1, 60)], hidden={(1, 0), (2, 0)}), close=False)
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

    def test_other_format_of_half(self):
        bag, full = panel("Rucksack", [(9, 1)], own=True), [(i, 10 * i) for i in range(1, 13)]
        self.see(bag, panel("Lager", full[:4], hidden=[(7, 0)]))
        d = self.s.data.pop("spiel")
        d["boxes"][1]["half"] = True
        (self.dir / "spiel").mkdir(exist_ok=True)
        (self.dir / "spiel/kisten.json").write_text(json.dumps(d), encoding="utf-8")
        self.see(bag, panel("Lager", full))
        self.see(bag, panel("Lager", full))
        self.assertEqual(sorted(n for t, n in self.boxes() if t == "Lager"), [780])
        for bad in (5, [5], [[0, 0, 1]]):
            self.s.save("spiel")
            d = self.s.data.pop("spiel")
            d["boxes"][1]["prev"] = bad
            (self.dir / "spiel/kisten.json").write_text(json.dumps(d), encoding="utf-8")
            self.see(bag, panel("Lager", [(20, 1), (21, 1), (22, 1)]))
            self.see(bag, panel("Lager", full))

    def test_drop_save_and_broken_file(self):
        self.see(panel("Rucksack", [(1, 7)], own=True), panel("Kiste", [(2, 3)]))
        self.s.save("spiel")
        again = storage.Storage(self.keep)
        self.assertEqual(again.view("spiel"), self.s.view("spiel"))
        self.assertTrue(again.drop("spiel", 2))
        self.assertFalse(again.drop("spiel", 2))
        self.assertEqual(len(storage.Storage(self.keep).view("spiel")["boxes"]), 1)
        # Andere Figur: Kisten und Rucksack weg, Dinge und Maße der Fenster bleiben
        d = again.load("spiel")
        d["frames"], things = {"own": {"top": 2.0, "half": 2.5, "rows": 5}, "box": [{"top": "x"}]}, json.dumps(d["things"])
        again.frames = [("spiel", 1, None), ("anderes", 1, None)]
        again.clear("spiel")
        new = storage.Storage(self.keep).load("spiel")
        self.assertEqual((new["boxes"], json.dumps(new["things"]), "frames" in new, len(again.frames)), ([], things, False, 1))
        for bad in ("{", "[]", json.dumps({"things": [], "boxes": [{"id": 1}]})):
            (self.dir / "spiel/kisten.json").write_text(bad, encoding="utf-8")
            with self.assertLogs("kisten", "ERROR"):
                self.assertEqual(storage.Storage(self.keep).view("spiel"), {"all": [], "boxes": [], "loot": []})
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

    def test_bag_below_the_limit(self):
        """Stand so im Log: Der Rucksack liegt tiefer, als Fenster reichen dürfen. Kein Absturz."""
        def z(t, x):
            return {"t": t, "x": x, "y": 480, "w": 100, "h": 20}
        def grid(x):
            return {"x": x, "y": 600, "step": 80, "cells": {(0, 0), (1, 0)}, "filled": set()}
        self.assertEqual(c.headed([grid(100), grid(900)], [z("BACKPACK", 150), z("# Holz", 950)], 500), [])

    def test_headings(self):
        def z(t, x, y=100, h=20):
            return {"t": t, "x": x, "y": y, "w": 200, "h": h}
        bag, box = ({"x": x, "y": 200, "step": 94, "cells": {(0, 0)}, "filled": {(0, 0)}} for x in (1000, 2000))
        lines = [z("BACKPACK", 1230), z("STORAGE CHEST", 2230)]
        self.assertEqual(c.headed([bag, box], lines), [("BACKPACK", bag, True), ("STORAGE CHEST", box, False)])
        self.assertEqual(c.headed([bag, box], [lines[0], z("TASCHE ERZ", 2230)])[1][2], False)     # heißt nur so
        empty = c.headed([bag], lines)[1]                                          # leere Kiste: die Plätze wie beim Rucksack
        self.assertEqual((empty[0], empty[2], round(empty[1]["x"], -1), empty[1]["y"], empty[1]["cells"]), ("STORAGE CHEST", False, 2000, 200, set()))
        near = dict(box, x=2188)                                                   # links leer: Der Rucksack ist trotzdem der Rucksack
        self.assertEqual([e[2] for e in c.headed([bag, near], [lines[0], z("TASCHE ERZ", 2230)])], [True, False])
        self.assertEqual(c.headed([box], lines[1:]), [])                           # ohne Rucksack: Händler oder Menü
        self.assertEqual(c.headed([bag], [z("WORLD", 1050), z("BACKPACK", 1500)]), [])            # Reiterleiste eines Menüs

    def test_backpack_named_only_by_the_lit_tab(self):
        """Enshrouded ohne Kiste: Über den Feldern steht nichts, der Rucksack ist ein Reiter ganz oben."""
        def z(t, x, glow=157, y=73, h=21):
            return {"t": t, "x": x, "y": y, "w": 110, "h": h, "glow": glow}
        def grids():
            bag = {"x": 1700, "y": 218, "step": 134, "cells": {(0, 0), (1, 0)}, "filled": {(0, 0), (1, 0), (0, 1)}}
            return [bag, {"x": 1566, "y": 1254, "step": 134, "cells": {(c, 0) for c in range(8)}, "filled": set()}]
        others = [z("SOCIAL", 1806), z("WORLD", 2008), z("JOURNAL", 2213), z("CHARACTER", 2939)]
        [(text, bag, own)] = c.tabbed(grids(), [*others, z("BACKPACK", 2683, 255)], 1008, "")
        self.assertEqual((text, own, bag["off"], bag["cols"]), ("BACKPACK", True, (1, 0), 8))                 # links leer: Spalten wie die Schnellleiste
        low = grids()
        low[0]["y"] += 134
        self.assertEqual(c.tabbed(low, [*others, z("BACKPACK", 2683, 255)], 1008, "")[0][1]["off"], (1, 1))      # oberste Reihe leer
        for lines in ([*others, z("BACKPACK", 2683)], [*others[:3], z("CHARACTER", 2939, 255), z("BACKPACK", 2683)],         # ein anderer Reiter ist gewählt
                      [*others[:2], z("BACKPACK", 2683, 255)], [*others, z("BACKPACK", 2683, 255, y=900)]):         # keine Leiste, oder sie steht darunter
            self.assertEqual(c.tabbed(grids(), lines, 1008, ""), [])
        self.assertEqual(c.tabbed([dict(g, bare=True) for g in grids()], [*others, z("BACKPACK", 2683, 255)], 1008, ""), [])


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

    def test_inventory_without_a_chest(self):
        """Wie Enshrouded: Den Rucksack nennt nur der gewählte Reiter, und im kleinsten Suchbild verschmelzen die Ränder der Felder (gemessen: 0 von 18 Bildern)."""
        cv, np = LIBS
        squares, blind = c.squares, [360]
        tabs = [("WORLD", 2008), ("JOURNAL", 2213), ("CRAFTING", 2428), ("BACKPACK", 2683), ("CHARACTER", 2939)]

        def menu(active, n=12, w=5120, free=0):
            img = np.full((1440, 5120, 3), 60, np.uint8)
            for i in range(n, n + free):                                # leer: nur ein blasser Rand
                x, y = 1502 + i % 8 * 134, 154 + i // 8 * 134
                cv.rectangle(img, (x, y), (x + 128, y + 128), (50, 50, 50), -1)
                cv.rectangle(img, (x, y), (x + 128, y + 128), (66, 68, 66), 3)
            for t, x in tabs:
                cv.putText(img, t, (x, 95), cv.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255) if t == active else (150, 150, 150), 3, cv.LINE_AA)
            for i in range(n):
                x, y, rnd = 1502 + i % 8 * 134, 154 + i // 8 * 134, random.Random(i)
                cv.rectangle(img, (x, y), (x + 128, y + 128), (45, 43, 40), -1)
                for _ in range(9):
                    a = [rnd.randint(30, 95) for _ in range(4)]
                    cv.line(img, (x + a[0], y + a[1]), (x + a[2], y + a[3]), [rnd.choice((0, 40, 200, 250)) for _ in range(3)], 5)
                cv.rectangle(img, (x, y), (x + 128, y + 128), (120, 130, 120), 3)
            return cv.cvtColor(img[:, (5120 - w) // 2:(5120 + w) // 2], cv.COLOR_BGR2BGRA)

        def ocr(files):
            high, w = cv.imdecode(np.frombuffer(files[0].read_bytes(), np.uint8), 0).shape
            return [[{"t": t, "x": (x - (5120 - w) / 2) / w, "y": 72 / high, "w": 150 / w, "h": 26 / high} for t, x in tabs]] + [[]] * (len(files) - 1)
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            keep.bridge.mapfollow._is_game = lambda gid, exe: True
            s, cam, clock = storage.Storage(keep), mock.Mock(), [0.0]
            s.read = ocr

            def look(img, n):
                cam.grab.return_value = img
                for _ in range(n):
                    clock[0] += 0.5
                    s.watch("spiel")
                    s.digest()
                return [(b["title"], b.get("own"), len(b["cells"])) for b in s.load("spiel")["boxes"]]
            with mock.patch.object(storage, "foreground", lambda: ("spiel.exe", (0, 0, 9, 9))), \
                    mock.patch.object(storage, "Grabber", lambda np: cam), mock.patch.object(storage.time, "monotonic", lambda: clock[0]), \
                    mock.patch.object(c, "squares", lambda cv, np, gray, limits=c.PLAIN: [] if gray.shape[0] in blind and limits is c.PLAIN else squares(cv, np, gray, limits)):
                self.assertEqual(look(menu("CHARACTER"), 5), [])
                self.assertEqual(look(np.zeros((1440, 5120, 4), np.uint8), 3), [])
                self.assertEqual(look(menu("BACKPACK"), 5), [("BACKPACK", True, 12)])
                self.assertIsNotNone(s.before)
                look(np.zeros((1440, 5120, 4), np.uint8), 3)
                self.assertIsNone(s.before)                             # zu
                self.assertEqual(look(menu("BACKPACK", 9), 5), [("BACKPACK", True, 9)])          # unterwegs verbraucht, ohne dass eine Kiste offen war
                look(np.zeros((1440, 5120, 4), np.uint8), 3)
                self.assertEqual(look(menu("BACKPACK", 9), 3), [("BACKPACK", True, 9)])
                s.stood = 3                                             # erst im zweiten Versuch bemerkt
                with mock.patch.object(storage, "foreground", lambda: None):                # kurz ein anderes Fenster davor
                    look(menu("BACKPACK", 9), 1)
                self.assertIsNone(s.before)
                self.assertEqual(look(menu("CHARACTER", 9), 3), [("BACKPACK", True, 9)])
                self.assertEqual((s.before is not None, s.pace()), (True, storage.LOOK_S[0]))           # sofort wieder bemerkt, aber kein Rucksack
                self.assertEqual(look(menu("BACKPACK", 7, free=33), 3), [("BACKPACK", True, 7)])
                self.assertEqual(s.pace(), storage.LOOK_S[1])
                look(np.zeros((1440, 5120, 4), np.uint8), 3)
                # Meldung eines Mitspielers: 3440 x 1440, nur vier Dinge in der obersten Reihe. Deren Ränder fallen auch bei 600 nicht auf, die der leeren Felder schon
                blind.append(600)
                self.assertEqual(look(menu("BACKPACK", 4, 3440, 36), 5), [("BACKPACK", True, 4)])
                self.assertEqual((s.way, s.before is not None), ((360, c.FAINT), True))
                look(np.zeros((1440, 3440, 4), np.uint8), 3)
                self.assertIsNone(s.before)

    def test_extra_looks_only_when_the_picture_rests(self):
        """Beim Spielen bewegt sich das Bild: Die zusätzlichen Blicke kosten dann fast nichts. Im Quest-Buch wird nicht so dicht hingesehen wie in einer Kiste."""
        cv, np = LIBS
        s, rng = storage.Storage(mock.Mock(store=Path("."))), np.random.default_rng(1)
        world = [rng.integers(0, 255, (360, 860), np.uint8) for _ in range(16)]
        self.assertEqual([len(s.extra(cv, np, p)) for p in world], [0, 0, 0, 0, 0, 0, 0, 1] * 2)
        cursor = world[0].copy()
        cursor[100:140, 100:140] = 255
        self.assertEqual([len(s.extra(cv, np, p)) for p in (world[0], cursor, world[0], world[0])], [0, 2, 0, 2])        # Menü offen, nur die Maus bewegt sich
        self.assertEqual(s.pace(), storage.LOOK_S[0])
        s.before, s.way = world[0], storage.GATES[2]
        self.assertEqual(s.pace(), storage.LOOK_S[1])
        s.blind = "spiel", s.visit
        self.assertEqual(s.pace(), storage.LOOK_S[0])
        s.way = storage.GATES[0]
        self.assertEqual(s.pace(), storage.LOOK_S[1])

    def test_dimmed_behind_a_dialog_is_closed(self):
        """Enshrouded, Kiste umbenennen: Beide Fenster stehen abgedunkelt hinter der Frage nach dem Namen, nur die feinen Ränder fallen auf. Davon zählt nichts."""
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            keep.bridge.mapfollow._is_game = lambda gid, exe: True
            s, cam, clock, read, name, dull, squares = storage.Storage(keep), mock.Mock(), [0.0], [], ["# Kiste"], [False], c.squares

            def ocr(files):
                read.append(len(files))
                return [[{"t": t, "x": x / 2560, "y": 0.4, "w": 0.08, "h": 0.15} for t, x in (("Rucksack", 560), (name[0], 1560))]] + [[]] * (len(files) - 1)
            s.read = ocr

            def look(img, n):
                cam.grab.return_value = cv.cvtColor(img, cv.COLOR_BGR2BGRA)
                for _ in range(n):
                    clock[0] += 0.5
                    s.watch("spiel")
                    s.digest()
                return [(b["title"], len(b["cells"])) for b in s.load("spiel")["boxes"]]
            img = self.draw([(300, [(k, 1) for k in range(5)]), (1300, [(k, 1) for k in range(8, 18)])])
            dark = cv.convertScaleAbs(img, alpha=0.5)
            cv.rectangle(dark, (1100, 240), (2300, 700), (60, 40, 40), -1)               # verdeckt die zweite Reihe der Kiste
            full = [("Rucksack", 5), ("Kiste", 10)]
            with mock.patch.object(c, "squares", lambda cv, np, gray, limits=c.PLAIN: [] if dull[0] and gray.shape[0] < 720 and limits is c.PLAIN else squares(cv, np, gray, limits)), \
                    mock.patch.object(storage, "foreground", lambda: ("spiel.exe", (0, 0, 9, 9))), \
                    mock.patch.object(storage, "Grabber", lambda np: cam), mock.patch.object(storage.time, "monotonic", lambda: clock[0]):
                self.assertEqual(look(img, 3), full)
                visit, name[0], dull[0] = s.visit, "# Holz", True
                self.assertEqual(look(dark, 6), full)
                self.assertEqual((s.visit, s.visit in s.pale, len(read)), (visit + 1, True, 2))                # einmal angesehen und verworfen
                self.assertEqual((s.slots[1], s.hints), (visit, []))                                            # auch keine Plätze und Namen daraus
                tip = {"tab": False, "slots": [], "places": [], "tip": (1, (0, 0), "Falsch"), "tipped": dark}
                with mock.patch.object(s, "whole", lambda *a: tip):
                    s.enter([("spiel", s.visit, dark)])
                self.assertEqual(s.hints, [])
                s.spare = "spiel", s.visit, dark                                        # das neueste Bild ist unlesbar, das davor zeigt die Kiste abgedunkelt
                s.enter([("spiel", s.visit, np.zeros_like(dark))])
                self.assertEqual([(b["title"], len(b["cells"])) for b in s.load("spiel")["boxes"]], full)
                dull[0] = False
                self.assertEqual(look(img, 3), [("Rucksack", 5), ("Holz", 10)])
                self.assertEqual(s.visit, visit + 1)
                name[0], dull[0] = "# Erz", True                                                  # im selben Besuch wieder die Frage davor
                self.assertEqual(look(dark, 3), [("Rucksack", 5), ("Holz", 10)])
                dull[0] = False
                self.assertEqual(look(img, 5), [("Rucksack", 5), ("Erz", 10)])          # Frage beantwortet: dieselbe Kiste heißt jetzt anders
                self.assertEqual(s.visit, visit + 1)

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
            for area in (None, (200, 60, 1500, 1100)):
                [(pic, name)], [over, *_], last = c.hints(cv, np, [img], lambda files: [[{"t": "Stein 11", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1}] for _ in files], Path(tmp), area)
                self.assertEqual((name, last, list(Path(tmp).iterdir())), ("Stein II", True, []))
                self.assertLess(abs(over[0] - 580) + abs(over[1] - 230), 8)
        g = c.scan(cv, np, self.draw([(300, [(k, 1) for k in range(8)])]))[0][0]
        all_ = [c.icon(cv, self.draw([(300, [(k, 1) for k in range(8)])]), g["x"] + k * g["step"], g["y"], g["side"]) for k in range(8)]
        self.assertEqual(int(c.distances(cv, np, [pic], all_).argmin()), 2)

    def bare(self, bags, sign=None, high=4):
        """Wie Conan: schwarze Fenster, nur leere Felder haben einen Rand. bags: (links, oben, {(Spalte, Zeile): Art}), sign: (links, oben) des Schilds."""
        cv, np = LIBS
        img = np.full((1440, 2560, 3), 40, np.uint8)
        for x0, y0, things in bags:
            cv.rectangle(img, (x0 - 40, y0 - 230), (x0 + 6 * 121 + 40, 1300), (6, 6, 6), -1)
            for c, r in ((c, r) for c in range(6) for r in range(high)):
                x, y = x0 + c * 121, y0 + r * 121
                if (c, r) not in things:
                    cv.rectangle(img, (x, y), (x + 117, y + 117), (75, 75, 75), 1)
                    continue
                rnd = random.Random(things[c, r])
                for _ in range(9):
                    a = [rnd.randint(30, 85) for _ in range(4)]
                    cv.line(img, (x + a[0], y + a[1]), (x + a[2], y + a[3]), [rnd.choice((0, 40, 200, 250)) for _ in range(3)], 5)
                if sign and x < sign[0] < x + 117 and y < sign[1] < y + 117:
                    cv.rectangle(img, (x, y), (x + 117, y + 117), (75, 75, 75), 1)
        if sign:
            x, y = sign
            cv.rectangle(img, (x, y), (x + 150, y + 60), (45, 43, 40), -1)
            cv.rectangle(img, (x, y), (x + 150, y + 60), (70, 110, 130), 1)
            cv.putText(img, "Stone", (x + 28, y + 40), cv.FONT_HERSHEY_SIMPLEX, 0.9, (240, 240, 240), 2, cv.LINE_AA)
        return img

    def heads(self, *heads):
        """Texterkennung: Überschriften (Text, Mitte) im ersten Bild, das Schild in den letzten beiden, keine Mengen."""
        def ocr(files):
            high = LIBS[0].imdecode(LIBS[1].frombuffer(files[0].read_bytes(), LIBS[1].uint8), 0).shape[0]         # der Streifen beginnt ganz oben
            top = [{"t": t, "x": x / 2560 - 0.04, "y": 110 / high, "w": 0.08, "h": 30 / high} for t, x in heads]
            sign = [{"t": "Stone", "x": 0.1, "y": 0.1, "w": 0.5, "h": 0.3}]
            return [sign] * 2 if len(files) == 2 else [top] + [[]] * (len(files) - 3) + [sign] * 2
        return ocr

    def test_only_empty_slots_have_a_border(self):
        """Conan: Der Rucksack heißt wie die Figur und ist das Fenster neben einer Kiste mit #; der Name steht auf einem kleinen Schild."""
        cv, np = LIBS
        bag, box = {(0, 0): 1, (1, 0): 2, (3, 0): 3, (5, 1): 4}, {(0, 0): 5, (1, 0): 6, (0, 1): 7}
        two = [(340, 300, bag), (1355, 336, box)]
        titles = ("Brunhild", 340 + 363), ("# Lager", 1355 + 363)
        with tempfile.TemporaryDirectory() as tmp:
            def read(img, *heads, **more):
                return c.read(cv, np, img, self.heads(*heads), Path(tmp), **more)
            got = read(self.bare(two), *titles)
            self.assertEqual([(p["title"], p["own"], set(p["cells"])) for p in got["panels"]], [("Brunhild", True, set(bag)), ("# Lager", False, set(box))])
            self.assertEqual([(round(2 * f["half"]), f["rows"]) for f in (got["frames"]["own"], *got["frames"]["box"])], [(5, 4)] * 2)
            got = read(self.bare(two, sign=(1355 + 121 + 70, 336 + 60)), *titles)
            self.assertEqual(got["tip"], (1, (1, 0), "Stone"))
            self.assertEqual(set(got["panels"][0]["cells"]), set(bag))
            got = read(self.bare(two, sign=(1355 + 121 + 45, 336 + 30)), *titles)      # das Schild verdeckt das Ding halb: Der Name zählt trotzdem
            self.assertEqual((got["tip"], (1, 0) in got["panels"][1]["cells"], got["tipped"].shape), ((1, (1, 0), "Stone"), False, (c.SIDE, c.SIDE, 3)))
            # Ohne Kiste mit # ist nicht zu sagen, welches der Rucksack ist, außer sein Name ist schon bekannt
            other = titles[0], ("Lager", 1355 + 363)
            self.assertIsNone(read(self.bare(two), *other))
            self.assertEqual([p["own"] for p in read(self.bare(two), *other, own="Brunhild")["panels"]], [True, False])
            # Eine volle erste Reihe hat keinen Rand: Wo sie liegt, ist vom letzten Mal bekannt
            full = {(k, 0): 10 + k for k in range(6)}
            got = read(self.bare([two[0], (1355, 336, {**full, (2, 1): 20})]), *titles, frames=got["frames"])
            self.assertEqual(set(got["panels"][1]["cells"]), {*full, (2, 1)})
            every = {(k, r): 10 + k + 6 * r for k in range(6) for r in range(4)}
            got = read(self.bare([two[0], (1355, 336, every)]), *titles, frames=got["frames"])
            self.assertEqual(set(got["panels"][1]["cells"]), set(every))
            # Ein Fenster ohne Raster (voll, Maße unbekannt) verhindert den Namen im anderen nicht
            got = read(self.bare([(340, 300, every), (1355, 336, box)], sign=(1355 + 121 + 70, 336 + 60)), *titles)
            self.assertTrue(got is None or got["tip"] == (1, (1, 0), "Stone"))

    def test_world_shines_through_the_slots(self):
        """Conan: Durch leere Felder scheint die Welt, das gewählte leuchtet, das unter der Maus ist etwas größer, und am Bildrand steht „FPS 60“."""
        cv, np = LIBS
        bag, box = {(0, 0): 1, (3, 0): 3, (5, 0): 4, (1, 1): 2}, {(0, 0): 5, (1, 0): 6, (0, 1): 7}

        def world(img, x0, y0, things):
            """Leichtes Flimmern in allen leeren Feldern: innen über 1,2."""
            for q, r in ((q, r) for q in range(6) for r in range(4) if (q, r) not in things):
                x, y = x0 + q * 121, y0 + r * 121
                cut = img[y + 2:y + 116, x + 2:x + 116]
                cut[:] = 6 + np.random.default_rng(q * 9 + r).integers(0, 6, (114, 114, 1), np.uint8)
        img = self.bare([(340, 300, bag), (1355, 336, box)])
        world(img, 340, 300, bag)
        world(img, 1355, 336, box)
        glow = img[300:417, 340:457]                                               # gewählt: leuchtender Rahmen, dahinter ein Verlauf
        glow[:60] = np.maximum(glow[:60], np.linspace(60, 6, 60, dtype=np.uint8)[:, None, None])
        cv.rectangle(img, (344, 304), (453, 413), (200, 250, 250), 3)
        cv.rectangle(img, (1355 + 121, 336 + 363), (1355 + 121 + 117, 336 + 363 + 117), (6, 6, 6), 2)       # unter der Maus: größer
        cv.rectangle(img, (1355 + 118, 336 + 360), (1355 + 121 + 120, 336 + 363 + 120), (75, 75, 75), 1)
        alone = ("Brunhild", 703), ("Brunhild", 1718), ("Herstellen", 2300)
        with tempfile.TemporaryDirectory() as tmp:
            for _ in range(2):
                got = c.read(cv, np, img, self.heads(("Brunhild", 703), ("# Lager", 1718), ("FPS 60", 2440)), Path(tmp),
                             frames={"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]})
                self.assertEqual([(p["title"], p["own"], set(p["cells"])) for p in got["panels"]], [("Brunhild", True, set(bag)), ("# Lager", False, set(box))])
            # Nur das Inventar: Der Name steht noch einmal über der Figur
            img = self.bare([(340, 300, bag)])
            world(img, 340, 300, bag)
            got = c.read(cv, np, img, self.heads(*alone), Path(tmp))
            self.assertEqual([(p["title"], set(p["cells"])) for p in got["panels"] if p["own"]], [("Brunhild", set(bag))])
            self.assertFalse(any(p["cells"] for p in got["panels"] if not p["own"]))
            self.assertIsNone(c.read(cv, np, img, self.heads(("Brunhild", 703), ("Herstellen", 2300)), Path(tmp)))

    def test_nearly_full_chest(self):
        """Drei leere Felder sind zu wenig für ein Raster, und vor hellem Hintergrund hat auch manches belegte Feld einen Umriss."""
        cv, np = LIBS
        bag, every = {(0, 0): 1, (3, 0): 3}, {(k, r): 10 + k + 6 * r for k in range(6) for r in range(4)}
        frames = {"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]}
        with tempfile.TemporaryDirectory() as tmp:
            for name, gone, rims in (("# Lager", {(1, 3), (2, 3), (3, 3)}, ()), ("Lager", {(1, 3), (2, 3), (3, 3)}, ()),
                                     ("# Lager", {(1, 0), (2, 0), (3, 0)}, ()), ("# Lager", set(), (1, 2, 3))):
                box = {q: v for q, v in every.items() if q not in gone}
                img = self.bare([(340, 300, bag), (1355, 336, box)])
                for k in rims:
                    cv.rectangle(img, (1355 + k * 121, 336), (1355 + k * 121 + 117, 336 + 117), (75, 75, 75), 1)
                got = c.read(cv, np, img, self.heads(("Brunhild", 703), (name, 1718)), Path(tmp), own="Brunhild", frames=frames)
                self.assertEqual([set(p["cells"]) for p in got["panels"]], [set(bag), set(box)], (name, gone, rims))

    def test_unreadable_chest_is_not_emptied(self):
        """Unter der Überschrift ist nichts oder nur ein Teil zu erkennen: Das heißt nicht, dass die Kiste leer ist."""
        cv, np = LIBS
        bag, every = {(0, 0): 1, (3, 0): 3}, {(k, r): 10 + k + 6 * r for k in range(6) for r in range(4)}
        frames = {"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]}
        def read(img, name="# Lager"):
            with tempfile.TemporaryDirectory() as tmp:
                got = c.read(cv, np, img, self.heads(("Brunhild", 703), (name, 1718)), Path(tmp), own="Brunhild", frames=frames)
            return {p["title"]: p for p in got["panels"]}.get(name)
        self.assertIsNone(read(self.bare([(340, 300, bag)])))               # nur die Überschrift
        full = self.bare([(340, 300, bag), (1355, 336, every)])
        light = full.copy()                                                 # helle Welt hinter der ganzen Kiste
        light[336:336 + 4 * 121, 1315:2121] = np.maximum(light[336:336 + 4 * 121, 1315:2121], 30)
        self.assertIsNone(read(light))
        part = full.copy()                                                  # nur hinter der letzten Reihe
        part[336 + 3 * 121 - 2:336 + 4 * 121, 1315:2121] = 30
        got = read(part)
        self.assertEqual((set(got["cells"]), got["hidden"]), ({q for q in every if q[1] < 3}, {(k, 3) for k in range(6)}))
        self.assertEqual(read(full)["hidden"], set())
        half = {q: v for q, v in every.items() if q[1] < 2}                 # unten leere Felder: Das Raster ist da, die Dinge darüber nicht zu lesen
        light = self.bare([(340, 300, bag), (1355, 336, half)])
        self.assertEqual((set(read(light)["cells"]), read(light)["hidden"]), (set(half), set()))
        light[336:336 + 2 * 121 - 3, 1315:2121] = np.maximum(light[336:336 + 2 * 121 - 3, 1315:2121], 30)
        self.assertEqual((read(light)["cells"], read(light)["hidden"]), ({}, set(half)))

    def test_full_rows_below_the_last_free_slot(self):
        cv, np = LIBS
        bag, every = {(0, 0): 1, (3, 0): 3}, {(k, r): 10 + k + 6 * r for k in range(6) for r in range(4)}
        frames = {"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]}
        def read(box, high=4, change=lambda img: None):
            img = self.bare([(340, 300, bag), (1355, 336, box)])
            change(img)
            if high < 4:                                                    # eine kleinere Kiste: darunter ist nichts
                img[336 + high * 121 - 2:336 + 4 * 121, 1315:2121] = 6
            with tempfile.TemporaryDirectory() as tmp:
                got = c.read(cv, np, img, self.heads(("Brunhild", 703), ("# Lager", 1718)), Path(tmp), own="Brunhild", frames=frames)
            return {p["title"]: p for p in got["panels"]}["# Lager"]
        for rows in ({2, 3}, {0, 1, 3}, {3}):
            box = {q: v for q, v in every.items() if q[1] in rows}
            self.assertEqual((set(read(box)["cells"]), read(box)["hidden"]), (set(box), set()), rows)
        box = {q: v for q, v in every.items() if q == (0, 0) or q[1] > 1}
        def dim(img):                                                       # helle Welt hinter den beiden vollen Reihen
            img[336 + 2 * 121 - 2:336 + 4 * 121, 1315:2121] = np.maximum(img[336 + 2 * 121 - 2:336 + 4 * 121, 1315:2121], 30)
        def cover(img):                                                     # von der letzten Reihe sind nur drei Dinge zu sehen
            img[336 + 3 * 121 - 2:336 + 4 * 121, 1315:1355 + 3 * 121 - 2] = 6
        got = read(box, change=dim)
        self.assertEqual((set(got["cells"]), got["hidden"]), ({(0, 0)}, {(k, r) for k in range(6) for r in (2, 3)}))
        got = read(box, change=cover)
        self.assertEqual((set(got["cells"]), got["hidden"]), ({q for q in box if q[1] < 3}, {(k, 3) for k in range(6)}))
        small = {(0, 0): 5, (2, 1): 6}
        self.assertEqual((set(read(small, 2)["cells"]), read(small, 2)["hidden"]), (set(small), set()))

    def test_fading_windows_are_skipped(self):
        """Beim Auf- und Zugehen scheint die Welt stark durch: Dann ist nicht zu erkennen, welche Felder leer sind."""
        cv, np = LIBS
        bag, box = {(0, 0): 1, (1, 0): 2, (3, 0): 3, (5, 1): 4}, {(0, 0): 5, (1, 0): 6, (0, 1): 7}
        img = self.bare([(340, 300, bag), (1355, 336, box)])
        frames = {"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]}
        plain = c.scan(cv, np, img)[0]
        for g in plain:
            g.pop("bare")
        with tempfile.TemporaryDirectory() as tmp:
            def read(frames):
                return c.read(cv, np, img, self.heads(("Brunhild", 703), ("# Lager", 1718), ("FPS 60", 2300)), Path(tmp), own="Brunhild", frames=frames)
            self.assertEqual([p["title"] for p in read(frames)["panels"]], ["Brunhild", "# Lager"])
            with mock.patch.object(c, "scan", lambda *a: ([dict(g) for g in plain], [])), mock.patch.object(c, "headed", return_value=[]) as headed:
                self.assertIsNone(read(frames))
                headed.assert_not_called()
                read({})                         # ohne bekannte Maße: ein Spiel wie Enshrouded, da ist das normal
                headed.assert_called_once()

    def test_other_window_with_one_free_slot(self):
        """Eine Werkbank neben dem Rucksack: 8 Felder mit Rand, eins davon leer."""
        cv, np = LIBS
        g = {"x": 399.0, "y": 359.0, "step": 121.0, "side": 114.0, "clear": 68.0, "bare": True, "free": 20, "cells": {(k, r) for k in range(6) for r in range(1, 4)}, "filled": set()}
        other = {"x": 1500.0, "y": 600.0, "step": 121.0, "side": 114.0, "clear": 68.0, "cells": {(k, r) for k in range(4) for r in range(2)}, "filled": set()}
        lines = [{"t": t, "x": x - 50, "y": 95.0, "w": 100.0, "h": 30.0} for t, x in (("Brunhild", 703), ("Werkbank", 1718))]
        frames = {"own": {"top": 1.9, "half": 2.5, "rows": 4}, "box": [{"top": 2.2, "half": 2.5, "rows": 4}]}
        for free, chest in ((0, False), (1, False), (8, True)):
            got = {t: o for t, o, _ in c.headed([dict(g), dict(other, free=free)], lines, 1000, "Brunhild", frames)}
            self.assertEqual(bool(got.get("Werkbank") and got["Werkbank"].get("bare")), chest, free)

    def test_grids_of_one_window_are_joined(self):
        cv, np = LIBS
        def grids(img, x0):
            """Raster im Bild, das des Fensters bei x0 in der Mitte geteilt."""
            gray = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
            out = c.lattices(np, c.squares(cv, np, gray))
            g = min(out, key=lambda g: abs(g["x"] - x0))
            low = {(q, r) for q, r in g["cells"] if r > 1}
            out.append({**g, "y": g["y"] + 2 * g["step"], "cells": {(q, r - 2) for q, r in low}})
            g["cells"] = g["cells"] - low
            return gray, out
        bag = {(0, 0): 1, (3, 0): 3, (1, 3): 4}
        gray, two = grids(self.bare([(340, 300, bag)]), 399)
        self.assertEqual((len(two), c.bare(cv, np, gray, two), len(two), two[0]["filled"]), (2, True, 1, set(bag)))
        gray, two = grids(self.bare([(340, 300, {})]), 399)          # alles leer: sagt nichts, und die Raster bleiben, wie sie waren
        was = [(g["x"], g["y"], set(g["cells"])) for g in two]
        self.assertFalse(c.bare(cv, np, gray, two))
        self.assertEqual([(g["x"], g["y"], set(g["cells"])) for g in two], was)

    def test_filled_slots_with_an_outline(self):
        """Vor hellem Hintergrund: 9 leere Felder und 5 von 15 belegten haben einen Rand."""
        cv, np = LIBS
        bag = {(k, r): 26 + k + 6 * r for k in range(6) for r in range(4) if (k, r) not in {(k, r) for k in (3, 4, 5) for r in (1, 2, 3)}}
        img = self.bare([(340, 300, bag)])
        for k in range(5):
            cv.rectangle(img, (340 + k * 121, 300), (340 + k * 121 + 117, 417), (75, 75, 75), 1)
        grids = c.scan(cv, np, img)[0]
        self.assertEqual([g["filled"] for g in grids if g.get("bare")], [set(bag)])

    def test_menu_bar_and_glowing_slot(self):
        """Inventar allein: Darüber steht die Reiterleiste mit „Inventory“, und das gewählte Feld leuchtet bis in die Ecken."""
        g = {"x": 1365.0, "y": 384.0, "step": 112.0, "side": 105.0, "clear": 68, "bare": True, "free": 20, "cells": {(k, r) for k in range(6) for r in range(5)}, "filled": {(1, 1)}}
        bar = [{"t": t, "x": x, "y": 30.0, "w": 150.0, "h": 25.0} for t, x in (("INVENTORY", 1620), ("KNOWLEDGE", 1911), ("ATTRIBUTES", 2224), ("STATS", 2479), ("MAP", 3237))]
        name = [{"t": "BRUNHILD", "x": x, "y": 147.0, "w": 80.0, "h": 22.0} for x in (1605.0, 2515.0)]
        self.assertEqual([(t, own) for t, _, own in c.headed([g], bar + name)][:1], [("BRUNHILD", True)])
        cv, np = LIBS
        gray = np.full((300, 300), 6, np.uint8)
        cv.rectangle(gray, (100, 100), (200, 200), 200, 12)
        for side in (105, 118):
            self.assertTrue(c.dark(np, gray, {"x": 150, "y": 150, "step": 121, "side": side}, (0, 0)), side)

    def test_number_behind_the_name(self):
        """Admins sehen in Conan eine Nummer unter dem Namen. Fehlt sie in einer Fassung, zählt der Name trotzdem."""
        def lines(*texts):
            return [{"t": t, "x": 0.1, "y": 0.3 * k, "w": 0.5, "h": 0.2} for k, t in enumerate(texts)]
        self.assertEqual(c.signed(lines("Twine", "14174"), lines("Twine")), "Twine 14174")
        self.assertEqual(c.signed(lines("Twine"), lines("Twine", "14174")), "Twine 14174")
        self.assertEqual(c.signed(lines("Twine", "14174"), lines("Twine", "14174")), "Twine 14174")
        self.assertEqual(c.signed(lines("Twine", "Rope"), lines("Twine")), "")

    def test_sizes_of_windows_are_kept_per_width(self):
        """Maße zählen erst, wenn sie zweimal so gelesen wurden, und eine breite Kiste verdirbt die schmale nicht."""
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            s, wide, slim = storage.Storage(keep), {"top": 1.7, "half": 2.5, "rows": 4}, {"top": 1.7, "half": 2.0, "rows": 4}
            for box in (wide, slim, wide, slim, {**slim, "rows": 6}, {**wide, "top": 0.7}):
                with mock.patch.object(c, "read", lambda *a, box=box: {"frames": {"own": wide, "box": [box]}}):
                    s.whole(None, None, "spiel", None, None)
            self.assertEqual(s.load("spiel")["frames"], {"own": wide, "box": [wide, slim]})
            s.save("spiel")
            self.assertEqual(storage.Storage(keep).load("spiel")["frames"], {"own": wide, "box": [wide, slim]})
        def grid():
            return {"x": 100.0, "y": 300.0, "step": 100.0, "side": 96.0, "clear": 68, "bare": True, "cells": {(0, 0), (4, 1)}, "filled": set()}
        head = {"t": "# Lager", "cx": 300.0, "cy": 130.0}
        for boxes, cols in (([wide, slim], 5), ([wide], 5), ([{**wide, "half": 3.0}], 7)):      # 6 Spalten passen hier nicht: Die Mitte läge zwischen zwei Feldern
            [(_, g, _)] = c.laid([head], {**grid(), "head": None}, [grid()], 1000, {"box": boxes})
            self.assertEqual(g["cols"], cols, boxes)

    def test_slots_with_a_border_are_not_bare(self):
        """Anderes Spiel: Jeder Platz hat einen Rand, die Kisten sind fast leer."""
        cv, np = LIBS
        img = self.bare([(340, 300, {(0, 0): 1, (1, 0): 2, (2, 0): 3}), (1355, 336, {(0, 0): 5})])
        for x, y in ((340, 300), (461, 300), (582, 300), (1355, 336)):
            cv.rectangle(img, (x, y), (x + 117, y + 117), (75, 75, 75), 1)
        self.assertFalse(any(g.get("bare") for g in c.scan(cv, np, img)[0]))

    def test_clearing_while_reading(self):
        """Was vor dem Leeren aufgenommen wurde, trägt die vorige Figur nicht wieder ein."""
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            s, ocr = storage.Storage(keep), self.heads(("Brunhild", 340 + 363), ("# Lager", 1355 + 363))
            img = self.bare([(340, 300, {(0, 0): 1}), (1355, 336, {(0, 0): 5})])

            def late(files):
                s.clear("spiel")
                s.read = ocr
                return ocr(files)
            s.read = late
            s.push(("spiel", 0, img))
            s.digest()
            self.assertEqual(s.load("spiel")["boxes"], [])
            s.data["spiel"]["frames"] = {"own": {"top": 9.0, "half": 8.0, "rows": 20}}           # falsch gelesen: Leeren räumt es weg, auch mitten im Lesen
            s.read = late
            s.push(("spiel", 0, img))
            s.digest()
            self.assertEqual((s.load("spiel").get("frames"), s.sizes), (None, {}))
            s.push(("spiel", 0, img))
            s.digest()
            self.assertEqual([b["title"] for b in s.load("spiel")["boxes"]], ["Brunhild", "Lager"])

    def test_backpack_is_shown_by_the_player(self):
        """Der Rucksack heißt wie die Figur und steht allein da: Ein Tipp auf die Überschrift genügt."""
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp), refresh=mock.AsyncMock())
            keep.bridge.mapfollow.libs = LIBS
            s, img = storage.Storage(keep), self.bare([(340, 300, {(0, 0): 1, (1, 0): 2, (3, 1): 3})])
            self.addCleanup(s.pool.shutdown)
            s.read = self.heads(("Brunhild", 340 + 363))

            def look():
                s.push(("spiel", 0, img))
                return s.digest()

            def ask(**msg):
                return asyncio.run(s.teach("spiel", msg))
            self.assertEqual((s.teachable("spiel"), ask()["why"]), (False, "gone"))
            self.assertEqual((look(), s.teachable("spiel"), s.load("spiel")["boxes"]), ("spiel", True, []))
            start = ask()
            self.assertEqual((start["what"], start["size"], s.lessons.still("spiel", start["id"])[:2]), ("bag", [2560, 1440], b"\xff\xd8"))
            s.read = lambda files: [[{"t": "Brunhild", "x": (340 + 363) / 2560 - 0.04, "y": 0.3, "w": 0.08, "h": 0.2}]]
            self.assertIsNone(ask(id=start["id"], at=[0.8, 0.1])["mark"])                 # daneben
            got = ask(id=start["id"], at=[(340 + 363) / 2560, 125 / 1440])
            self.assertEqual(got["title"], "Brunhild")
            self.assertTrue(got["mark"][0] * 2560 < 345 and got["mark"][2] * 2560 > 340 + 6 * 121 - 10 and got["mark"][3] * 1440 > 700)
            self.assertIsNone(ask(id=start["id"], at=[(340 + 363) / 2560, 125 / 1440], skip=1)["mark"])
            with mock.patch.object(s, "save", side_effect=OSError("voll")), self.assertLogs("lernen", "ERROR"):
                self.assertEqual(ask(id=start["id"], ok=got["nr"])["why"], "error")
            self.assertNotIn("Brunhild", s.load("spiel").get("taught", []))
            self.assertEqual(ask(id=start["id"], ok=got["nr"])["why"], "learned")
            s.read = self.heads(("Brunhild", 340 + 363))
            look()
            self.assertEqual([(b["title"], b.get("own"), len(b["cells"])) for b in s.load("spiel")["boxes"]], [("Brunhild", True, 3)])
            self.assertFalse(s.teachable("spiel"))
            s.clear("spiel")                         # andere Figur: Gezeigtes bleibt, auch nach einem Neustart
            s.data.clear()
            self.assertEqual(s.load("spiel")["taught"], ["Brunhild"])
            look()
            self.assertEqual((len(s.load("spiel")["boxes"]), s.teachable("spiel")), (1, False))
            bag = s.view("spiel")["boxes"][0]
            self.assertTrue(bag["own"] and bag["taught"])
            s.data["spiel"]["frames"] = {"own": {"top": 1.5, "half": 9.0, "rows": 20}, "box": []}
            s.drop("spiel", bag["id"])               # doch das falsche Fenster: „Entfernen“ vergisst auch die Überschrift
            look()
            self.assertEqual((s.load("spiel")["boxes"], s.load("spiel")["taught"], s.teachable("spiel")), ([], [], True))
            self.assertNotIn("own", s.load("spiel")["frames"])
            s.read = lambda files: [[{"t": "# Brunhild", "x": (340 + 363) / 2560 - 0.04, "y": 0.3, "w": 0.08, "h": 0.2}]]
            self.assertIsNone(ask(id=ask()["id"], at=[(340 + 363) / 2560, 125 / 1440])["mark"])         # mit # ist es eine Kiste
            self.assertEqual((s.forget("spiel"), s.teachable("spiel"), s.forget("spiel")), (True, False, False))       # Spiel aus
            self.assertEqual(asyncio.run(s.lessons.answer("spiel", {}, True, None, None))["why"], "gone")

    def test_places_outside_the_picture(self):
        """Am Rand gerechnete Plätze können ganz neben dem Bild liegen, das darf das Zuschauen nicht abbrechen."""
        cv, np = LIBS
        a, b = np.zeros((720, 900), np.uint8), np.full((720, 900), 200, np.uint8)
        self.assertFalse(storage.altered(cv, a[0:0, 5:9], b[0:0, 5:9]) or storage.altered(cv, a[5:9, 950:960], b[5:9, 950:960]))
        self.assertTrue(storage.altered(cv, a[5:9, 5:9], b[5:9, 5:9]))

    def test_shown_heading_in_other_games(self):
        """Felder mit Rand: Eine gezeigte Überschrift zählt wie „Backpack“, sonst bleibt es ein Menü."""
        z = lambda t, x: {"t": t, "x": x - 60, "y": 90, "w": 120, "h": 20}
        grid = {"x": 100, "y": 170, "step": 60, "side": 54, "cells": {(c_, r) for c_ in range(4) for r in range(3)}, "filled": {(0, 0)}, "clear": 40}
        self.assertEqual(c.headed([dict(grid)], [z("Satchel", 190)], 500), [])
        self.assertEqual([(t, own) for t, _, own in c.headed([dict(grid)], [z("Satchel", 190)], 500, taught=["Satchel"])], [("Satchel", True)])
        self.assertEqual(c.headed([dict(grid)], [z("Crafting", 190)], 500, taught=["Satchel"]), [])

    def test_flickering_sign_is_read(self):
        """Das Schild verschwindet immer wieder kurz: Es wird trotzdem gelesen, aber nicht bei jedem Flackern neu."""
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            keep.bridge.mapfollow._is_game = lambda gid, exe: True
            s, cam, clock = storage.Storage(keep), mock.Mock(), [0.0]
            two = [(340, 300, {(0, 0): 1}), (1355, 336, {(0, 0): 5, (1, 0): 6})]
            off, on, new = (cv.cvtColor(i, cv.COLOR_BGR2BGRA) for i in (self.bare(two), self.bare(two, sign=(1546, 396)), self.bare([(340, 300, {}), two[1]])))

            def look(*imgs):
                before = len(s.frames)
                for img in imgs:
                    cam.grab.return_value = img
                    clock[0] += 0.15
                    s.watch("spiel")
                return len(s.frames) - before
            with mock.patch.object(storage, "foreground", lambda: ("spiel.exe", (0, 0, 9, 9))), \
                    mock.patch.object(storage, "Grabber", lambda np: cam), mock.patch.object(storage.time, "monotonic", lambda: clock[0]):
                self.assertEqual(look(off, off, off), 1)
                s.read = self.heads(("Brunhild", 340 + 363), ("# Lager", 1355 + 363))
                s.digest()                                              # danach sind alle Plätze bekannt, im kleinen Bild fehlen ganze Reihen
                self.assertEqual(look(on, off, on), 1)
                self.assertEqual(look(*[off, on] * 8), 0)
                self.assertEqual(look(*[off] * 8), 1)                   # wirklich weg
                self.assertEqual(look(new, new), 1)
                self.assertEqual(look(off), 0)                          # zurückgeräumt und gleich geschlossen
                empty = np.zeros_like(off)
                self.assertEqual(look(empty, empty, empty), 1)

    def test_round_counts_what_was_opened_after_switching_on(self):
        """Vom Bild bis zum Senden: Schon offen beim Einschalten zählt noch nicht, jede danach geöffnete gleich beim ersten Mal, auch unverändert."""
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            keep.bridge.mapfollow._is_game = lambda gid, exe: True
            s, cam, clock, r = storage.Storage(keep), mock.Mock(), [0.0], rounds.Round(Path(tmp) / "runde")
            sh = s.share = mock.Mock(active=lambda gid: r)
            for f in ("when", "foreign", "looked"):
                setattr(sh, f, getattr(share.Share, f).__get__(sh))
            img = cv.cvtColor(self.bare([(340, 300, {(0, 0): 1}), (1355, 336, {(0, 0): 5, (1, 0): 6})]), cv.COLOR_BGR2BGRA)

            def look(i):
                time.sleep(0.005)
                for _ in range(3):
                    cam.grab.return_value = i
                    clock[0] += 0.3
                    s.watch("spiel")
                s.digest()
                return [b["title"] for b in r.unsent(s.load("spiel")["boxes"])]

            def switch(on):
                time.sleep(0.005)
                r.switch(on)
            s.read = self.heads(("Brunhild", 340 + 363), ("# Lager", 1355 + 363))
            with mock.patch.object(storage, "foreground", lambda: ("spiel.exe", (0, 0, 9, 9))), \
                    mock.patch.object(storage, "Grabber", lambda np: cam), mock.patch.object(storage.time, "monotonic", lambda: clock[0]):
                look(img)
                self.assertEqual([b["title"] for b in s.load("spiel")["boxes"] if b.get("mark")], ["Lager"])
                look(np.zeros_like(img))
                switch(True)
                self.assertEqual(look(img), ["Lager"])
                look(np.zeros_like(img))
                switch(False)
                r.given.clear()
                for _ in range(3):                                      # jetzt offen, erst danach eingeschaltet und gelesen
                    cam.grab.return_value = img
                    clock[0] += 0.3
                    s.watch("spiel")
                switch(True)
                s.digest()
                self.assertEqual(r.unsent(s.load("spiel")["boxes"]), [])
                look(np.zeros_like(img))
                switch(False)
                look(img)
                with mock.patch.object(storage, "foreground", lambda: ("explorer.exe", (0, 0, 9, 9))), \
                        mock.patch.object(keep.bridge.mapfollow, "_is_game", lambda gid, exe: False):
                    look(img)
                    switch(True)                                        # im Fenster am PC, die Kiste steht dahinter noch offen
                cam.grab.return_value = np.zeros_like(img)              # beim Zurückkommen kurz noch schwarz
                for _ in range(3):
                    clock[0] += 0.3
                    s.watch("spiel")
                self.assertEqual(look(img), [])
                look(np.zeros_like(img))
                self.assertEqual(look(img), ["Lager"])

    def test_name_is_shown_before_everything_is_read(self):
        """Wer auf etwas zeigt, soll nicht auf das ganze Fenster warten; bewegt sich sonst nichts, wird es gar nicht gelesen."""
        cv, np = LIBS
        with tempfile.TemporaryDirectory() as tmp:
            keep = mock.Mock(store=Path(tmp))
            keep.bridge.mapfollow.libs = LIBS
            s, reads = storage.Storage(keep), []

            def ocr(files):
                reads.append(len(files))
                if len(files) == 2:                        # das Hinweisfenster in zwei Fassungen
                    return [[{"t": "Stein", "x": 0.1, "y": 0.1, "w": 0.2, "h": 0.1}]] * 2
                return [[{"t": "Rucksack", "x": 560 / 2560, "y": 0.4, "w": 0.08, "h": 0.15}]] + [[]] * (len(files) - 1)
            s.read = ocr
            things = [(300, [(k, 2) for k in range(8)])]
            s.push(("spiel", 0, self.draw(things)))
            self.assertEqual(s.digest(), "spiel")
            img = self.draw(things, tip=(300 + 3 * 94 - 2, 230, 1100, 600))
            cv.rectangle(img, (300 + 2 * 94, 160), (300 + 2 * 94 + 90, 250), (255, 255, 255), 3)
            before = len(reads)
            s.push(("spiel", 0, cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 97])[1]))        # so wartet es, wenn viele anstehen
            self.assertEqual(s.digest(), "spiel")
            self.assertEqual(reads[before:], [2])
            names, [bag] = {t["id"]: t["name"] for t in s.load("spiel")["things"]}, s.load("spiel")["boxes"]
            self.assertEqual({(c, r): names[t] for c, r, t, _ in bag["cells"] if names[t]}, {(2, 0): "Stein"})

    def test_window_over_two_grids(self):
        cv, np = LIBS
        img = self.draw([(300, [(k, 1) for k in range(8)]), (1300, [(k, 1) for k in range(8)])], tip=(960, 130, 1900, 800))
        g = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        over = c.windows(cv, np, g, c.lattices(np, c.squares(cv, np, g)))[0]
        self.assertLess(max(abs(a - b) for a, b in zip(over, (960, 130, 1900, 800))), 6)

    def test_window_with_something_sticking_out(self):
        """Am Umriss hängt ein Stück vom Feld dahinter, und vom zweiten Raster ist nichts zu sehen."""
        cv, np = LIBS
        tip = 300 + 5 * 94 - 2, 158, 300 + 5 * 94 + 856, 860
        img = self.draw([(300, [(k, 1) for k in range(16)])], tip=tip)
        cv.rectangle(img, (tip[0], 122), (tip[0] + 400, 170), (15, 15, 15), -1)
        g = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        over = c.windows(cv, np, g, c.lattices(np, c.squares(cv, np, g)))
        self.assertLess(max(abs(a - b) for a, b in zip(over[0], tip)), 6, over)

    def world(self, img, x):
        """Rechts neben der Kiste beginnt die Spielwelt, fast so dunkel wie das Hinweisfenster."""
        cv, np = LIBS
        dark = np.random.default_rng(2).integers(8, 34, (img.shape[0] // 40, (img.shape[1] - x) // 40, 3), np.uint8)
        img[:, x:] = cv.resize(dark, (img.shape[1] - x, img.shape[0]), interpolation=cv.INTER_CUBIC)

    def hinted(self, tip, slot, clear=0.12, cells=16):
        """Durchscheinendes Fenster tip neben dem Feld slot, rechts davon die dunkle Spielwelt -> (Fenster, gelesene Namen)."""
        cv, np = LIBS
        img = self.draw([(300, [(k, 1) for k in range(cells)]), (1300, [(k + 30, 1) for k in range(cells)])])
        self.world(img, 2100)
        a, b, r, d = tip
        img[b:d, a:r] = (img[b:d, a:r] * clear + 13).astype(np.uint8)
        for y in (b + 290, b + 420):             # Trennlinien
            cv.line(img, (a + 44, y), (r - 40, y), (120, 120, 120), 3)
        x, y = 300 + slot[0] * 94 + (slot[0] > 7) * 248, 160 + slot[1] * 94
        cv.rectangle(img, (x + 5, y + 5), (x + 85, y + 85), (255, 255, 255), 11)
        places = [(q + 45 + 94 * c, 205 + 94 * r) for q in (300, 1300) for c in range(8) for r in range(3)]
        lines = [{"t": "Stein", "x": 0.05, "y": 0.05, "w": 0.2, "h": 0.05}]
        with tempfile.TemporaryDirectory() as tmp:
            found, over, _ = c.hints(cv, np, [img], lambda files: [lines for _ in files], Path(tmp), (0, 0, 2560, 1100), places)
        return over, [n for _, n in found]

    def test_dark_window_before_a_dark_world(self):
        """Enshrouded: Rechts und unten geht das Fenster in der Spielwelt unter, gemessen an 40 Bildern."""
        for name, tip, slot in (("ragt hinaus", (1300 + 6 * 94 - 2, 158, 2560, 700), (13, 0)), ("über beiden Kisten", (300 + 7 * 94 - 2, 158, 1820, 700), (6, 0)),
                                ("lang, unten abgeschnitten", (1300 + 2 * 94 - 2, 158, 2340, 1300), (9, 0)), ("fast alles verdeckt", (300 + 94 - 2, 158, 1160, 860), (0, 0))):
            with self.subTest(name):
                over, names = self.hinted(tip, slot)
                self.assertEqual(names, ["Stein"], over)
                self.assertLess(max(abs(over[0][0] - tip[0]), abs(over[0][1] - tip[1])), 8, over)

    def test_no_window_no_name(self):
        """Nur ein leuchtendes Feld am Rand vor der dunklen Welt ist kein Fenster."""
        cv, np = LIBS
        img = self.draw([(300, [(k, 1) for k in range(16)]), (1300, [(k + 30, 1) for k in range(16)])])
        self.world(img, 2100)
        cv.rectangle(img, (1300 + 7 * 94, 160), (1300 + 7 * 94 + 90, 250), (255, 255, 255), 5)
        g = cv.cvtColor(img, cv.COLOR_BGR2GRAY)
        self.assertEqual(c.windows(cv, np, g, c.lattices(np, c.squares(cv, np, g))), [])

    def test_the_upper_line_is_the_name(self):
        """Eine der beiden Fassungen verliert manchmal die ganze Titelzeile und nähme die nächste."""
        def page(*rows):                         # der Name ist größer geschrieben als der Rest
            return [{"t": t, "x": 0.1, "y": y, "w": 0.3, "h": 0.05 if y < 0.2 else 0.035} for t, y in rows]
        for name, below, misread in (("Axe", "Weapon", "Weapon"), ("Frost Arrow", "Ammunition", "Arnmunitlon")):
            a, b = page((below, 0.3), ("Common", 0.4)), page((name, 0.05), (misread, 0.3))
            self.assertEqual((c.named(a, b), c.named(b, a)), (name, name))
        whole, rest = page(("Entangle I", 0.05), ("LEVEL 5", 0.4), ("COMMON", 0.46)), page(("LEVEL 5", 0.4), ("COMMON", 0.46))
        self.assertEqual(c.named(rest, whole), "Entangle I")
        self.assertEqual(c.named(whole, rest), "Entangle I")
        self.assertEqual(c.named(page(("Ice Bolt 1", 0.05)), page(("Ice Bolt I", 0.05))), "Ice Bolt I")
        self.assertEqual(c.named(page(("Ice Bolt I", 0.05)), page(("Ice Bolt 1", 0.05))), "Ice Bolt I")
        self.assertEqual(c.named(page(("Lieferung 1", 0.05)), page(("Lieferung 1", 0.05))), "Lieferung 1")        # nicht jedes Spiel zählt römisch
        # Zeichensalat aus dem Bild des Dings steht auch weiter oben, ist aber keine verlorene Titelzeile
        a, b = page(("Weapon", 0.3)), page(("Flint Axe", 0.05), ("Weapon", 0.3))
        a[0]["h"], b[0]["h"], b[1]["h"] = 0.04, 0.042, 0.04                        # Schrift 1,35-mal so groß, aber ohne Unterlänge
        self.assertEqual(c.named(a, b), "Flint Axe")
        a, b = page(("Iron Bow", 0.3)), page(("Equipped", 0.05), ("Iron Bow", 0.3))
        a[0]["h"], b[0]["h"], b[1]["h"] = 0.039, 0.05, 0.039                       # gleich große Schrift, nur mit Unterlänge
        self.assertEqual(c.named(a, b), "")
        good, bad = page(("Stone Block", 0.12), ("Common", 0.3)), page(("Wer", 0.02), ("Stone Black", 0.12))
        bad[0].update(x=0.6, h=0.08)             # groß, aber mitten im Bild des Dings
        self.assertEqual((c.named(good, bad), c.named(bad, good)), ("", ""))
        good, bad = page(("Stone Block", 0.12), ("Common", 0.3)), page(("Wer", 0.02), ("Stone Black", 0.12))
        self.assertEqual((c.named(good, bad), c.named(bad, good)), ("", ""))       # lieber kein Name als ein falscher
        self.assertEqual(c.named(page(("Stone Block——", 0.05)), []), "Stone Block")

    def test_item_beside_an_empty_chosen_slot(self):
        cv, np = LIBS
        img = self.draw([(300, [(k, 1) for k in range(8)]), (1300, [(3, 1)])])
        img[254:345, 1300:1391] = img[160:251, 1300:1391]                          # das Ding eine Zeile tiefer
        cv.rectangle(img, (1300, 160), (1390, 250), (70, 68, 66), -1)
        cv.rectangle(img, (1300, 160), (1390, 250), (170, 180, 170), 2)
        gray, grid = cv.cvtColor(img, cv.COLOR_BGR2GRAY), {"x": 1345, "y": 205, "step": 94, "side": 91, "cells": {(0, 0)}}
        self.assertEqual(c.fill(cv, np, gray, grid), {(0, 1)})

    def test_faint_glow_counts_when_the_window_is_flush(self):
        grid = {"x": 50, "y": 50, "step": 100, "side": 90, "filled": {(k, r) for k in range(4) for r in range(3)}}

        def at(glow, window):
            with mock.patch.object(c, "looks", lambda cv, np, gray, x, y, side: (glow if (x, y) == (150, 150) else 50, 5)):
                hit = c.pointed(None, None, None, [window], [("", grid, False)])
            return hit and hit[1]
        self.assertEqual([at(g, (197, 105, 900, 700)) for g in (80, 70, 64)], [(1, 1), (1, 1), None])
        self.assertIsNone(at(70, (197, 135, 900, 700)))                            # schließt mit keinem Feld ab
        with mock.patch.object(c, "looks", lambda cv, np, gray, x, y, side: ({(150, 150): 70, (150, 250): 60}.get((x, y), 50), 5)):
            self.assertIsNone(c.pointed(None, None, None, [(197, 105, 900, 700)], [("", grid, False)]))        # daneben ist es fast so hell

    def test_name_with_the_picture_behind_it(self):
        def z(t):
            return [{"t": t, "x": 0.1, "y": 0.1, "w": 0.5, "h": 0.1}]
        self.assertEqual(c.named(z("Prayer of the Flame Sc PII"), z("Prayer of the Flame Scroll")), "Prayer of the Flame Scroll")
        self.assertEqual(c.named(z("Drachenschwert"), []), "Drachenschwert")       # farbige Schrift
        for a, b in (("Fireball", "Fireball III"), ("Fireball III", "Fireball")):    # die Zahl fehlt nur in einer Fassung
            self.assertEqual(c.named(z(a), z(b)), "Fireball III")
        self.assertEqual(c.named(z("Fireball II"), z("Fireball IV")), "Fireball II")
        for plain, clear in (("Drachenschwert", "Stufe"), ("Fireball III", "Fireball I"), ("Stones", "Ston"), ("Iron Sword", "Iron Ore")):
            self.assertEqual(c.named(z(plain), z(clear)), plain)
        self.assertEqual(c.named([], z("Stein")), "Stein")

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
                return [[{"t": t, "x": x / 2560, "y": 0.4, "w": 0.08, "h": 0.15} for t, x in (("Rucksack", 560), ("# Kiste", 1560))]] + [[]] * (len(files) - 1)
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


class Queue(unittest.TestCase):
    """Rückstau: Der Spieler zeigt schneller auf die Dinge, als sie zu lesen sind. Statt Bildern Zahlen."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        keep = mock.Mock(store=Path(tmp.name))
        keep.bridge.mapfollow.libs = mock.Mock(), mock.Mock()
        self.s, self.hinted, self.full = storage.Storage(keep), [], []

        def hints(_cv, _np, pics, *_):
            self.hinted += [p.nr for p in pics]
            return [(p.nr, f"Ding {p.nr}") for p in pics], [], True

        def read(_cv, _np, img, *_):
            self.full.append(img.nr)
        for name, new in (("hints", hints), ("read", read), ("scan", lambda *_: ([], []))):
            p = mock.patch.object(storage.chests, name, new)
            p.start()
            self.addCleanup(p.stop)

    def push(self, n):
        for i in range(n):
            self.s.push(("spiel", 1, mock.Mock(ndim=3, nr=i)))

    def test_every_hint_of_a_new_chest_is_read(self):
        for n in (1, 6, 7, 13, 50):
            self.push(n)
            while self.s.frames:
                self.s.digest()
            self.assertEqual(sorted(self.hinted + self.full[:1]), list(range(n)), n)
            self.assertEqual([h[2] for h in self.s.hints], [f"Ding {i}" for i in range(n - 1)], n)      # das letzte Bild wird ganz gelesen
            self.hinted.clear(), self.full.clear(), self.s.hints.clear()

    def test_repeated_reading_counts_a_name_once(self):
        """Erst ein zweites, gleiches Hinweisfenster ändert einen Namen: Derselbe Blick, wegen eines Fehlers wiederholt, ist keines."""
        self.s.slots, seen = ("spiel", 1, 9, [(1, 1, 1)], [(1, 1)]), []
        for known, tips in ((True, []), (False, ["Ding 1"])):
            self.hinted.clear(), seen.clear(), self.s.hints.clear()

            def learn(_cv, _np, _gid, found, known=known):
                seen.extend(n for _, n in found)
                return False, known, [] if known else list(found)
            self.push(2)
            with mock.patch.object(self.s, "learn", learn), mock.patch.object(storage.chests, "read", side_effect=OSError), self.assertRaises(OSError):
                self.s.digest()
            with mock.patch.object(self.s, "learn", learn), mock.patch.object(storage.chests, "read", return_value=None):
                self.s.digest()
            self.assertEqual((self.hinted, seen), ([0, 1], ["Ding 0", "Ding 1"]))
            self.assertEqual([h[2] for h in self.s.hints], [] if known else ["Ding 0", "Ding 1"])

    def test_name_survives_a_repeat_without_changes(self):
        self.s.slots, self.s.base = ("spiel", 1, 9, [(1, 1, 1)], [(1, 1)]), ("spiel", 1, None, [])
        self.push(1)
        with mock.patch.object(self.s, "learn", lambda _cv, _np, _gid, found: (False, False, list(found))), mock.patch.object(self.s, "moved", lambda *_: False):
            storage.chests.hints = lambda *_: ([("Bild", "Ding 0")], [(1, 1, 2, 2)], True)
            with mock.patch.object(storage.chests, "read", side_effect=OSError), self.assertRaises(OSError):
                self.s.digest()
            self.s.digest()
        self.assertEqual([h[2] for h in self.s.hints], ["Ding 0"])

    def test_name_is_kept_if_the_window_cannot_be_read(self):
        self.s.slots = ("spiel", 1, 9, [(1, 1, 1)], [(1, 1)])
        self.push(1)
        with mock.patch.object(self.s, "learn", lambda _cv, _np, _gid, found: (False, False, list(found))):
            self.s.digest()
        self.assertEqual([h[2] for h in self.s.hints], ["Ding 0"])

    def test_failed_reading_is_repeated_once_then_reported(self):
        self.push(8)
        with mock.patch.object(storage.chests, "hints", side_effect=OSError):
            for left, lost in ((8, 0), (2, 6)):
                with self.assertRaises(OSError):
                    self.s.digest()
                self.assertEqual((len(self.s.frames), self.s.lost), (left, lost))


class Loop(unittest.IsolatedAsyncioTestCase):
    async def test_errors_do_not_end_the_watch(self):
        keep = mock.Mock(store=Path("."))
        keep.refresh, keep.bridge.game = mock.AsyncMock(), "spiel"
        s = storage.Storage(keep)
        s.active = lambda: "spiel"
        s.data["spiel"] = {"things": [], "boxes": []}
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
        with mock.patch.object(storage, "PAUSE_S", 0.01), mock.patch.object(storage, "asyncio", types.SimpleNamespace(get_running_loop=asyncio.get_running_loop, ensure_future=asyncio.ensure_future,
                                                                         sleep=lambda t: real(0.001))), self.assertLogs("kisten", "INFO") as logs:
            t = asyncio.ensure_future(s.run())
            await real(0.3)
            t.cancel()
        self.assertEqual([r.levelname for r in logs.records], ["ERROR", "ERROR", "INFO"])
        keep.refresh.assert_awaited_once()

    async def test_lost_pictures_are_reported(self):
        keep = mock.Mock(store=Path("."))
        keep.tell, keep.bridge.game = mock.AsyncMock(), None
        s, real = storage.Storage(keep), asyncio.sleep
        s.active, s.lost = lambda: None, 3
        with self.assertLogs("kisten", "WARNING"):
            t = asyncio.ensure_future(s.run())
            await real(0.05)
            t.cancel()
        keep.tell.assert_awaited_once_with({"t": "keep_info", "why": "chest_lost"}, None)

    async def test_last_pictures_are_read_before_the_loot_is_forgotten(self):
        keep = mock.Mock(store=Path("."))
        keep.tell, keep.bridge.game = mock.AsyncMock(), "spiel"
        s, done, real = storage.Storage(keep), [], asyncio.sleep
        s.active, s.watch = lambda: keep.bridge.game, lambda gid: None
        s.digest = lambda: done.append(s.frames.pop())
        s.forget = lambda gid: done.append(gid)
        clock = iter(range(0, 10 ** 6, 3))
        with mock.patch.object(storage, "asyncio", types.SimpleNamespace(get_running_loop=asyncio.get_running_loop, ensure_future=asyncio.ensure_future, sleep=lambda t: real(0.001))), \
                mock.patch.object(storage, "time", mock.Mock(monotonic=lambda: next(clock))):
            t = asyncio.ensure_future(s.run())
            await real(0.05)
            self.assertEqual(done, [])
            s.frames = ["Bild 1", "Bild 2"]
            keep.bridge.game = None
            await real(0.2)
            t.cancel()
        self.assertEqual(done, ["Bild 2", "Bild 1", "spiel"])


if __name__ == "__main__":
    unittest.main()
