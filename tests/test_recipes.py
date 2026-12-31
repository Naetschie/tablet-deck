"""Rezept vom Bildschirm (bridge/recipes.py) und die Suche nach Fundorten im Hub (bridge/keep.py)."""
import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import ai_hints, keep as k, recipes
from tests.test_keep import Base
from tests.test_quests import Ask, z

# So liest Windows die Werkbank in Enshrouded (Bild von der Steam-Seite, 1920x1080), links daneben der Rucksack
SCREEN = [z("MAGIC CHESTS", 0.052, 0.015, 0.242, 0.084), z("ECTOPLASM PRESS", 0.052, 0.015, 0.647, 0.107), z("Purified Slime", 0.118, 0.025, 0.534, 0.112),
          z("480", 0.161, 0.012, 0.095, 0.015), z("Working...", 0.223, 0.021, 0.534, 0.059), z("0:10", 0.257, 0.014, 0.826, 0.025),
          z("Charcoal", 0.332, 0.018, 0.570, 0.050), z("22/3", 0.345, 0.020, 0.890, 0.029), z("Crafted at the Charcoal Kiln", 0.359, 0.020, 0.571, 0.129),
          z("Salt", 0.392, 0.018, 0.570, 0.021), z("6 / 10", 0.405, 0.020, 0.882, 0.036), z("Mined in Springlands Shroud", 0.418, 0.021, 0.570, 0.136),
          z("Toxic Slime", 0.451, 0.018, 0.570, 0.062), z("O/3", 0.464, 0.020, 0.896, 0.023), z("Mined in Hollow Halls", 0.478, 0.017, 0.570, 0.100),
          z("SHIFT F", 0.870, 0.010, 0.211, 0.041)]


class Parse(unittest.TestCase):
    def test_real_workbench(self):
        self.assertEqual(recipes.parse(SCREEN), {"title": "Purified Slime", "parts": [
            {"name": "Charcoal", "from": "Crafted at the Charcoal Kiln", "have": 22, "need": 3},
            {"name": "Salt", "from": "Mined in Springlands Shroud", "have": 6, "need": 10},
            {"name": "Toxic Slime", "from": "Mined in Hollow Halls", "have": 0, "need": 3}]})

    def test_names_in_the_same_line_and_a_health_bar(self):
        r = recipes.parse([z("120/120", 0.9, 0.03, 0.3), z("Leben", 0.9, 0.03, 0.2, 0.05), z("Holz 1.204/20", 0.3, 0.02, 0.6), z("Stein 3 / 5", 0.33, 0.02, 0.6)])
        self.assertEqual([(p["name"], p["have"], p["need"]) for p in r["parts"]], [("Holz", 1204, 20), ("Stein", 3, 5)])
        r = recipes.parse([z("2/4 Seil", 0.3, 0.02), z("(0/1) Eisen", 0.33, 0.02)])
        self.assertEqual([(p["name"], p["have"], p["need"]) for p in r["parts"]], [("Seil", 2, 4), ("Eisen", 0, 1)])

    def test_tight_list_takes_the_name_on_the_same_level(self):
        rows = [r for i, n in enumerate(("Holz", "Stein", "Lehm")) for r in (z(n, 0.3 + i * 0.025, 0.02, 0.5, 0.05), z(f"{i}/9", 0.3 + i * 0.025, 0.02, 0.7, 0.03))]
        self.assertEqual([(p["name"], p["from"], p["have"]) for p in recipes.parse(rows)["parts"]], [("Holz", "", 0), ("Stein", "", 1), ("Lehm", "", 2)])

    def test_nothing(self):
        for lines in ([], [z("Seite 1/0", 0, 0.1)], [z("Banditen besiegt 0/1", 0.1, 0.02)], [z("Titel", 0, 0.05), z("Speicherstand 12/2026", 0.1, 0.02)],
                      [z("Titel", 0, 0.05), z("Gewicht 12,5/50", 0.1, 0.02)], [z("3/10", 0.5, 0.02, 0.5)], [z("Das Banditenlager", 0.1, 0.03)]):
            self.assertIsNone(recipes.parse(lines))

    def test_stock_updates_older_recipes(self):
        d = {"recipes": [], "stock": []}
        recipes.merge(d, recipes.parse(SCREEN), 1)
        recipes.merge(d, {"title": "Glas", "parts": [{"name": "Salt", "from": "", "have": 44, "need": 2}]}, 2)
        recipes.merge(d, dict(recipes.parse(SCREEN), title="Purified SIime"), 3)       # Lesefehler: dasselbe Rezept
        self.assertEqual([(r["title"], [(p["name"], p["have"]) for p in r["parts"]]) for r in recipes.view(d)],
                         [("Purified SIime", [("Charcoal", 22), ("Salt", 6), ("Toxic Slime", 0)]), ("Glas", [("Salt", 6)])])
        self.assertEqual([s["n"] for s in d["stock"] if s["name"] == "Salt"], [6])

    def test_similar_materials_keep_their_own_stock(self):
        d = {"recipes": [], "stock": []}
        for now in (1, 2):
            recipes.merge(d, {"title": "Kiste", "parts": [{"name": n, "from": "", "have": h, "need": 5} for n, h in (("Ironwood", 9), ("Ironwool", 0))]}, now)
            self.assertEqual([(p["name"], p["have"]) for p in recipes.view(d)[0]["parts"]], [("Ironwood", 9), ("Ironwool", 0)])
        self.assertEqual((len(d["recipes"]), len(d["stock"])), (1, 2))

    def test_similar_material_in_another_recipe(self):
        d = {"recipes": [], "stock": []}
        recipes.merge(d, {"title": "Bogen", "parts": [{"name": "Ironwood", "from": "", "have": 9, "need": 5}]}, 1)
        recipes.merge(d, {"title": "Mantel", "parts": [{"name": "Ironwool", "from": "", "have": 0, "need": 5}]}, 2)
        self.assertEqual([r["parts"][0]["have"] for r in recipes.view(d)], [0, 9])

    def test_done_recipes_make_room_first(self):
        d = {"recipes": [{"id": i, "title": f"R{i}", "ts": i, "parts": [], "done": i == 7} for i in range(recipes.MAX_RECIPES)], "stock": []}
        recipes.merge(d, recipes.parse(SCREEN), 99)
        self.assertEqual((len(d["recipes"]), [i for i in range(9) if i not in {r["id"] for r in d["recipes"]}]), (recipes.MAX_RECIPES, [7]))

    def test_large_amount_and_single_line_in_a_frame(self):
        self.assertEqual(recipes.counted("Holz 0/2000"), ("Holz", 0, 2000))
        one = [z("Holz 3/10", 0.1, 0.02)]
        self.assertIsNone(recipes.parse(one))
        self.assertEqual(recipes.parse(one, True)["parts"][0]["need"], 10)

    def test_single_line_does_not_stop_the_thorough_reading(self):
        one, all3 = [z("Holz 3/10", 0.1, 0.02)], [z(f"{n} 3/10", y, 0.02) for n, y in (("Holz", 0.1), ("Stein", 0.2), ("Harz", 0.3))]
        for best, framed, names in ((all3, True, ["Holz", "Stein", "Harz"]), ([], True, ["Holz"]), ([], False, None)):
            me = SimpleNamespace(read_fast=lambda path: one, read_best=lambda path, b=best: b)
            r = k.Keep.see_recipe(me, "x.png", framed)
            self.assertEqual(r and [p["name"] for p in r["parts"]], names)

    def test_health_bar_next_to_a_single_material(self):
        bar = [z("Leben", 0.9, 0.03, 0.2, 0.05), z("120/120", 0.9, 0.03, 0.3)]
        self.assertEqual([p["name"] for p in recipes.parse(bar + SCREEN[:9])["parts"]], ["Charcoal"])


class Where(Ask):
    def test_only_known_categories(self):
        from types import SimpleNamespace as NS
        c = self.client(NS(stop_reason="tool_use", content=[self.found(), NS(type="tool_use", name="report_place", input={
            "text": "Im Steinbruch.", "categories": ["Salt Mine", "Erfunden"], "sources": ["https://wiki.example/quest"]})]))
        part = {"name": "Salz", "from": "Abgebaut"}
        r = ai_hints.where(".", "Spiel", part, ["Chest", "Salt Mine"], "de", client=c)
        self.assertEqual(r, {"text": "Im Steinbruch.", "cats": ["Salt Mine"], "src": ["https://wiki.example/quest"]})
        c = self.client(NS(stop_reason="tool_use", content=[NS(type="tool_use", name="report_place", input={"text": "x", "categories": [], "sources": []})]))
        with self.assertRaises(ai_hints.Nothing):
            ai_hints.where(".", "Spiel", part, [], "de", client=c)

    def test_english_names_without_web_search(self):
        from types import SimpleNamespace as NS
        c = self.client(NS(stop_reason="tool_use", content=[NS(type="tool_use", name="report_names", input={"materials": [
            {"nr": 1, "english": "Salt", "from": "Mined"}, {"nr": 7, "english": "X", "from": ""}, {"nr": 1, "english": " ", "from": ""}]})]))
        self.assertEqual(ai_hints.english(".", "Spiel", [{"name": "Salz", "from": "Abgebaut"}], client=c), {"Salz": ["Salt", "Mined"]})
        self.assertEqual([t["name"] for t in c.calls[0]["tools"]], ["report_names"])


class Hub(Base):
    async def asyncSetUp(self):
        self.keep.subs.add(self.ws)
        self.ctl = []

        async def ctl(msg, dev=None):
            self.ctl.append(msg)
        self.keep.bridge.ctl_keep = ctl

    async def read(self, lines, **more):
        self.keep.read_fast = self.keep.read_best = lambda path: lines
        await self.send("keep_recipe", **more)
        job = self.jobs[-1]
        Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(job["out"]).write_bytes(b"png")
        await self.keep.event({"ev": "shot", "ref": job["ref"], "file": Path(job["out"]).name, "size": [9, 9], "share": job["share"]})
        await self.keep.scans["recipe"]
        self.assertFalse(Path(job["out"]).exists())
        return self.ws.sent[-1]["why"]

    async def test_opened_chest_is_kept(self):
        d = self.keep.chests.load("spiel")
        d["boxes"] += [{"id": 1, "title": "Dinge", "own": False, "ts": 1, "cells": []}, *({"id": i, "title": "Truhe", "own": False, "ts": i, "loot": True, "cells": [[0, 0, i, 5]]} for i in (2, 3))]
        await self.send("keep_chest_own", id=2, same=None)
        self.assertEqual([b["id"] for b in d["boxes"] if not b.get("loot")], [1, 2])
        await self.send("keep_chest_own", id=3, same="unsinn")
        self.assertTrue(d["boxes"][2]["loot"])                     # falsche Angabe: nichts ändern
        await self.send("keep_chest_own", id=3, same=1)
        self.assertEqual([(b["id"], b["cells"]) for b in d["boxes"]], [(1, [[0, 0, 3, 5]]), (2, [[0, 0, 2, 5]])])

    async def test_other_character(self):
        d = self.keep.chests.load("spiel")
        d["boxes"] += [{"id": 1, "title": "Dinge", "own": True, "ts": 1, "cells": []}, {"id": 2, "title": "Lager", "own": False, "ts": 1, "cells": []}]
        k = self.keep.load("spiel")
        k["stock"] = [{"name": "Holz", "n": 3, "ts": 1}]
        self.keep.save("spiel", k)
        await self.send("keep_chest_clear")
        self.assertEqual((self.keep.chests.load("spiel")["boxes"], self.keep.load("spiel")["stock"]), ([], []))

    async def test_other_character_clears_the_quests(self):
        def quests():
            return len(self.keep.load("spiel")["quests"])
        d = self.keep.load("spiel")
        d["quests"] = [{"id": i, "title": "Holz", "by": "", "group": "", "text": "", "done": bool(i), "at": None} for i in range(2)]
        self.keep.save("spiel", d)
        self.keep.quest_reads["spiel"] = asyncio.get_running_loop().create_future()      # liest gerade
        await self.send("keep_quests_clear")
        self.assertEqual((quests(), self.ws.sent[-1]["why"]), (2, "read_busy"))
        self.keep.quest_reads["anderes"] = self.keep.quest_reads.pop("spiel")            # das Einlesen eines anderen Spiels stört nicht
        await self.send("keep_quests_clear")
        self.assertEqual(quests(), 0)

    async def test_read_find_and_ask(self):
        self.assertEqual(await self.read([]), "recipe_none")
        self.assertEqual(await self.read(SCREEN), "recipe")
        self.assertEqual((self.jobs[-1]["cmd"], self.jobs[-1]["share"]), ("shot", [0, 0, 1, 1]))
        m = self.keep.msg()
        self.assertEqual((m["recipes"][0]["title"], len(m["stock"]), m["rframed"], m["quests"]), ("Purified Slime", 3, False, []))
        dev = self.keep.bridge.device_of(self.ws)
        self.keep.boxes[self.ws] = dev
        await self.send("keep_find", name="Gibt es nicht")
        self.assertEqual([c for c in self.ctl if c["t"] == "map_find"], [])
        await self.send("keep_find", name="Toxic Slime")
        self.assertEqual(self.ctl[-1]["find"], {"name": "Toxic Slime", "names": ["Toxic Slime"], "from": ["Mined in Hollow Halls"], "cats": []})
        url = "https://mapgenie.io/spiel/maps/a"
        await self.keep.found(dev, {"url": url, "name": "Salt", "n": 4})                             # ältere Antwort
        await self.keep.found(dev, {"url": url[:-1] + "b", "name": "Toxic Slime", "n": 7})           # Karte eines anderen Spiels
        await self.keep.found(dev, {"url": url, "name": "Toxic Slime", "n": 0, "cats": ["Hollow \n Halls", 5, "x" * 99]})
        self.assertEqual(self.ws.sent[-1], {"t": "keep_found", "name": "Toxic Slime", "n": 0})
        self.keep.ask_names = mock.Mock(return_value={"Toxic Slime": ["Giftschleim", "Hallen"], "Salt": ["Salz", ""]})
        await self.send("keep_where", name="Toxic Slime")                  # erst die Namen, für das ganze Rezept auf einmal
        await self.send("keep_where", name="Salt")                         # wartet auf dieselbe Antwort
        await self.keep.asking["spiel", "Toxic Slime"]
        self.assertEqual((self.keep.ask_names.call_count, self.keep.asking), (1, {}))
        self.assertEqual([p["name"] for p in self.keep.ask_names.call_args.args[2]], ["Charcoal", "Salt", "Toxic Slime"])
        self.assertEqual((self.ctl[-1]["find"]["names"], self.ctl[-1]["find"]["from"]), (["Toxic Slime", "Giftschleim"], ["Mined in Hollow Halls", "Hallen"]))
        self.assertEqual([p["english"] for p in self.keep.msg()["recipes"][0]["parts"]], ["Charcoal", "Salz", "Giftschleim"])
        self.keep.ask_where = mock.Mock(return_value={"text": "In den Hallen.", "cats": ["Hollow Halls"], "src": ["https://wiki.example/x"]})
        await self.send("keep_where", name="Toxic Slime")
        await self.keep.asking["spiel", "Toxic Slime"]
        self.assertEqual(self.keep.ask_where.call_args.args[3], ["Hollow Halls"])
        self.assertEqual(self.ctl[-1]["find"]["cats"], ["Hollow Halls"])   # sucht gleich noch einmal
        await self.send("keep_where", name="Toxic Slime")                  # gespeichert, kostet nicht noch einmal
        self.assertEqual(self.keep.ask_where.call_count, 1)
        self.assertEqual(self.keep.msg()["recipes"][0]["parts"][2]["where"], {"text": "In den Hallen.", "src": ["wiki.example"]})
        self.keep.ask_where = mock.Mock(side_effect=ai_hints.Nothing())
        await self.send("keep_where", name="Salt")
        await self.keep.asking["spiel", "Salt"]
        await self.send("keep_where", name="Salt")                         # nichts gefunden: auch das ist bezahlt
        self.assertEqual((self.keep.ask_where.call_count, self.keep.msg()["recipes"][0]["parts"][1]["where"]), (1, {"text": "", "src": []}))
        clear = {"t": "map_find", "game": "spiel", "find": None}
        with mock.patch.object(self.keep, "start"):
            await self.send("keep_sub")                                    # Seite neu geladen oder anderes Spiel
        self.assertEqual((self.keep.finds[dev], self.keep.finding), (clear, {}))
        await self.send("keep_find", name="Salt")
        await self.keep.gone(self.ws)                                      # Karte wieder wie vorher
        self.assertEqual(self.keep.finds[dev], clear)

    async def test_kind_of_game(self):
        for name, kind in (("Enshrouded", "survival"), ("ARK: Survival Ascended", "survival"), ("Project Zomboid", "survival"), ("Valheim", "survival"),
                           ("Tainted Grail: The Fall of Avalon", "rpg"), ("Gothic 1 Remake", "rpg"), ("Dark Souls", "rpg"), ("Noahs Ark", "rpg")):
            self.bridge.profiles.summary = lambda g, name=name: {"name": name, "panels": []}
            self.assertEqual(self.keep.msg()["kind"], kind, name)
        for kind in ("survival", "quatsch", None):                         # selbst gewählt gilt vor der Vorgabe
            await self.send("keep_kind", kind=kind)
            self.assertEqual((self.keep.msg()["kind"], self.keep.load("spiel")["kind"]), ("survival", "survival"))
        await self.send("keep_kind", kind="rpg")
        self.assertEqual(self.ws.sent[-1]["kind"] if self.ws in self.keep.subs else self.keep.msg()["kind"], "rpg")

    async def test_done_and_undo(self):
        await self.read(SCREEN)
        rid = self.keep.msg()["recipes"][0]["id"]
        await self.send("keep_done", kind="recipe", id=rid, on=True)
        self.assertEqual(self.keep.msg()["recipes"], [])
        await self.send("keep_done", kind="recipe", id=rid, on=False)
        self.assertEqual(len(self.keep.msg()["recipes"]), 1)
        self.assertEqual(json.loads(json.dumps(self.keep.msg()["stock"]))[0]["name"], "Charcoal")


if __name__ == "__main__":
    unittest.main()
