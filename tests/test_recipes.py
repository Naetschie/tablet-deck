"""Rezept vom Bildschirm (bridge/recipes.py) und die Suche nach Fundorten im Hub (bridge/keep.py)."""
import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import ai_hints, chests, craft, keep as k, mapfollow, recipes, snip
from tests.test_keep import Base
from tests.test_quests import Ask, z

# So liest Windows die Werkbank in Enshrouded (Bild von der Steam-Seite, 1920x1080), links daneben der Rucksack
SCREEN = [z("MAGIC CHESTS", 0.052, 0.015, 0.242, 0.084), z("ECTOPLASM PRESS", 0.052, 0.015, 0.647, 0.107), z("Purified Slime", 0.118, 0.025, 0.534, 0.112),
          z("480", 0.161, 0.012, 0.095, 0.015), z("Working...", 0.223, 0.021, 0.534, 0.059), z("0:10", 0.257, 0.014, 0.826, 0.025),
          z("Charcoal", 0.332, 0.018, 0.570, 0.050), z("22/3", 0.345, 0.020, 0.890, 0.029), z("Crafted at the Charcoal Kiln", 0.359, 0.020, 0.571, 0.129),
          z("Salt", 0.392, 0.018, 0.570, 0.021), z("6 / 10", 0.405, 0.020, 0.882, 0.036), z("Mined in Springlands Shroud", 0.418, 0.021, 0.570, 0.136),
          z("Toxic Slime", 0.451, 0.018, 0.570, 0.062), z("O/3", 0.464, 0.020, 0.896, 0.023), z("Mined in Hollow Halls", 0.478, 0.017, 0.570, 0.100),
          z("SHIFT F", 0.870, 0.010, 0.211, 0.041)]


LIBS = mapfollow.libs()
# Werkbank in Conan Exiles (Aufnahme vom 31.12.2026, 5120x1440): Die Maus steht auf „Yellow Lotus Potion“, gewählt ist ein anderes Rezept
BENCH = [z("CRAFTING", 0.030, 0.016, 0.681, 0.027), z("Recipe: Yellow Lotus Potion 53101", 0.380, 0.019, 0.660, 0.080),
         z("BREATH OF DAGON", 0.421, 0.015, 0.622, 0.053), z("A potion that gives the ability to", 0.449, 0.020, 0.623, 0.121),
         z("Weight: 1.75", 0.537, 0.019, 0.732, 0.034), z("Consumable", 0.572, 0.015, 0.623, 0.030),
         z("Items Required: Fish Gill Potion, Alchemical", 0.652, 0.0194, 0.651, 0.101), z("Base, Black Lotus Powder,", 0.675, 0.019, 0.689, 0.059),
         z("Scales of Dagon", 0.698, 0.019, 0.689, 0.035), z("CRAFT", 0.735, 0.013, 0.690, 0.020), z("200/200", 0.100, 0.017, 0.480, 0.030), z("Head", 0.100, 0.017, 0.400, 0.020)]
# Baumenü (Hammer) in Conan Exiles: Die Menge steht unter dem Namen
BUILD = [z("DECORATIONS", 0.204, 0.017, 0.532, 0.043), z("SEARCH", 0.204, 0.017, 0.586, 0.023), z("Search...", 0.267, 0.015, 0.575, 0.019),
         z("PRESERVATION Box", 0.307, 0.016, 0.599, 0.056), z("Required Ingredients:", 0.349, 0.019, 0.600, 0.052), z("Lights", 0.400, 0.019, 0.425, 0.020),
         z("Hardened Steel Bar", 0.384, 0.015, 0.579, 0.044), z("0/20", 0.410, 0.019, 0.579, 0.011),
         z("Insulated Wood", 0.440, 0.015, 0.579, 0.036), z("3/2", 0.466, 0.019, 0.579, 0.008), z("Though salting and drying are common", 0.500, 0.019, 0.565, 0.097)]
# Conan ohne offenes Rezept: Gesundheit und Erfahrung im Inventar
BARS = [z("JOURNEY", 0.030, 0.017, 0.510, 0.030), z("No SORTING", 0.170, 0.019, 0.355, 0.040), z("200/200", 0.170, 0.019, 0.490, 0.030),
        z("Level 9 (82% 8,055/9,800)", 0.700, 0.019, 0.355, 0.080)]


class Conan(unittest.TestCase):
    def test_names_only(self):
        at, r = recipes.required(BENCH)
        self.assertEqual((r["title"], [p["name"] for p in r["parts"]], at["t"][:14]),
                         ("BREATH OF DAGON", ["Fish Gill Potion", "Alchemical Base", "Black Lotus Powder", "Scales of Dagon"], "Items Required"))
        self.assertEqual(recipes.required(BUILD), (None, None))

    def test_amount_below_the_name(self):
        r = recipes.parse(BUILD)
        self.assertEqual((r["title"], [(p["name"], p["have"], p["need"]) for p in r["parts"]]),
                         ("PRESERVATION BOX", [("Hardened Steel Bar", 0, 20), ("Insulated Wood", 3, 2)]))

    def test_health_is_no_recipe_where_a_fixed_line_is_known(self):
        self.assertEqual(recipes.parse(BARS)["title"], "JOURNEY")          # ohne Vorwissen nicht zu unterscheiden
        self.assertIsNone(recipes.parse(BARS, strict=True))
        self.assertTrue(recipes.parse(BUILD, strict=True)["sure"])

    def test_have_comes_from_bag_and_chests(self):
        d = {"recipes": [], "stock": []}
        r = recipes.required(BENCH)[1]
        for p, n in zip(r["parts"], (1, 2, 0, 1)):
            p["need"] = n
        recipes.merge(d, r, 1)
        self.assertEqual(d["stock"], [])
        self.assertEqual([(p["have"], p["need"]) for p in recipes.view(d, {"alchemicalbase": 7})[0]["parts"]], [(0, 1), (7, 2), (0, 0), (0, 1)])
        again = dict(r, parts=[dict(p, need=n) for p, n in zip(r["parts"], (0, 3, 5, 0))])
        recipes.merge(d, again, 2)                   # nicht lesbar heißt nicht vergessen
        self.assertEqual([[p["need"] for p in x["parts"]] for x in d["recipes"]], [[1, 3, 5, 1]])


class Mouse(unittest.TestCase):
    # zwei Rezepte nebeneinander, das rechte hat mehr Zeilen
    TWO = [z(t, y, 0.02, x, 0.08) for x, title, parts in ((0.2, "Bogen", ("Holz", "Seil")), (0.6, "Zaun", ("Harz", "Lehm", "Stein"))) for t, y in
           [(title, 0.1), *((p, 0.2 + 0.05 * i) for i, p in enumerate(parts))]] + [z(f"{i}/9", 0.2 + 0.05 * i, 0.02, x + 0.12, 0.03) for x, n in ((0.2, 2), (0.6, 3)) for i in range(n)]

    def names(self, lines, mouse):
        return [p["name"] for p in recipes.parse(lines, mouse=mouse)["parts"]]

    def test_inside_the_recipe(self):
        self.assertEqual(self.names(self.TWO, None), ["Harz", "Lehm", "Stein"])
        self.assertEqual(self.names(self.TWO, [0.3, 0.22]), ["Holz", "Seil"])
        self.assertEqual(self.names(self.TWO, [0.9, 0.9]), ["Harz", "Lehm", "Stein"])

    def test_name_under_the_mouse_is_the_title(self):
        tip = self.TWO + [z("Rezept: Bogen", 0.8, 0.02, 0.41, 0.1)]
        self.assertEqual(recipes.pointed(tip, [0.4, 0.79])["y"], 0.1)
        self.assertEqual(self.names(tip, [0.4, 0.79]), ["Holz", "Seil"])
        self.assertIsNone(recipes.pointed(tip, [0.4, 0.5]))
        self.assertEqual(self.names(self.TWO + [z("Seil", 0.8, 0.02, 0.41, 0.1)], [0.4, 0.79]), ["Harz", "Lehm", "Stein"])      # nur ein Material
        self.assertIsNone(recipes.pointed(self.TWO + [z("Rezept: Speer", 0.8, 0.02, 0.41, 0.1)], [0.4, 0.79]))

    def test_last_resting_place_in_the_game(self):
        s = snip.Snip.__new__(snip.Snip)
        at, front = [150, 60], [7]

        def cursor(ref):
            ref._obj.x, ref._obj.y = at
            return 1

        def rect(hwnd, ref):
            r = ref._obj
            r.left, r.top, r.right, r.bottom = (100, 10, 300, 110) if hwnd == 7 else (800, 0, 1000, 100)
            return 1
        s.u = SimpleNamespace(GetCursorPos=cursor, GetForegroundWindow=lambda: front[0], GetWindowRect=rect)
        s.mouse, s.rest, s.over, s.game, s.box = (0, None, None), {}, True, 7, (100, 10, 300, 110)
        with mock.patch.object(snip.time, "monotonic", side_effect=[1, 2, 3, 3.1, 4, 5, 6, 7]):
            s.watch_mouse()
            self.assertEqual(s.rest, {})             # erst ein Blick
            s.watch_mouse()
            self.assertEqual(s.pointer(), [0.25, 0.5])
            at[:] = 299, 60                          # auf dem Weg hinaus
            s.watch_mouse()
            s.watch_mouse()                          # zu früh
            at[:] = 900, 60                          # wartet über dem Knopf im Fenster am PC, erst ist das Spiel noch vorn, dann dieses
            s.watch_mouse()
            s.watch_mouse()
            front[0] = 8
            s.watch_mouse()
            s.watch_mouse()
        self.assertEqual((s.pointer(), s.rest), ([0.25, 0.5], {7: (150, 60), 8: (900, 60)}))
        at[:], s.over = [120, 20], False             # der Knopf liegt über dem Spiel: Dort zeigt die Maus nicht auf ein Rezept
        self.assertEqual(s.pointer(), [0.25, 0.5])
        s.game = 9                                   # ruhte in einem anderen Fenster
        self.assertIsNone(s.pointer())


@unittest.skipUnless(LIBS, "OpenCV fehlt")
class Icons(unittest.TestCase):
    def picture(self, border, side=96, n=3, x=200, y=600):
        cv, np = LIBS
        img = np.zeros((800, 900, 3), np.uint8)
        for i in range(n):
            a, b = round(x + 1 + i * 1.043 * side), y - 8 - side
            if border[i]:                            # dazwischen bleiben ein paar Bildpunkte frei
                cv.rectangle(img, (a + 2, b + 2), (a + side - 3, b + side - 3), (45, 45, 45), 1)
            cv.circle(img, (a + side // 2, b + side // 2), side // 4, (60, 90, 120), -1)
        return img, {"x": x / 900, "y": y / 800, "w": 400 / 900, "h": 28 / 800, "t": "Items Required: A, B, C"}

    def test_places_with_and_without_border(self):
        for border in ((1, 1, 1), (0, 1, 0), (0, 0, 0)):
            got = craft.slots(*LIBS, *self.picture(border), 3)
            self.assertEqual(len(got), 3, border)
            for i, (x, y, s) in enumerate(got):
                self.assertTrue(abs(x - 249 - i * 100) < 6 and abs(y - 544) < 6 and abs(s - 96) < 5, (border, i, x, y, s))
        self.assertEqual(craft.slots(*LIBS, *self.picture((1, 1, 1)), 2), [])       # mehr Symbole als Namen
        self.assertEqual(craft.slots(*LIBS, *self.picture((0, 0, 0)), 5), [])

    def test_amounts(self):
        img, line = self.picture((1, 1, 1))
        pic = LIBS[1].full((13, 21), 255, "uint8")

        def read(files):                             # je Blick eine Zeile „10 10 10“, die 0 zerfiel beim ersten in zwei Teile
            return [[{"t": "10 10 10", "x": 0.1, "y": (30 + 32 * zoom * i + 4) / (64 * zoom + 60), "w": 0.1, "h": 0.02} for i in range(2)] for _, zoom, _ in chests.SHEETS]
        with mock.patch.object(chests, "digits", side_effect=[None, (pic, 3), "?", None, (pic, 2), None]), mock.patch.object(chests, "recognize", side_effect=lambda cv, pics, ocr, folder: ocr(pics)):
            self.assertEqual(craft.needs(*LIBS, img, line, ["A", "B", "C"], read, Path(".")), [1, 10, 0])
        self.assertEqual(craft.needs(*LIBS, img, dict(line, h=12 / 800), ["A", "B", "C"], read, Path(".")), [0, 0, 0])        # 720 Bildzeilen
        self.assertEqual(craft.needs(*LIBS, img * 0, line, ["A", "B", "C"], read, Path(".")), [0, 0, 0])       # Symbole noch nicht gezeichnet


    def test_two_readers_at_once_do_not_mix(self):
        import tempfile
        import threading
        both, got = threading.Barrier(2, timeout=5), {}
        with tempfile.TemporaryDirectory() as t:
            def read(n):
                def ocr(files):
                    both.wait()                      # beide haben geschrieben
                    seen = [int(LIBS[0].imread(str(f))[0, 0, 0]) for f in files]
                    both.wait()
                    return seen
                got[n] = chests.recognize(LIBS[0], [LIBS[1].full((9, 9, 3), n, "uint8")], ocr, Path(t))
            jobs = [threading.Thread(target=read, args=(n,)) for n in (11, 99)]
            [j.start() for j in jobs]
            [j.join() for j in jobs]
            self.assertEqual((got, list(Path(t).iterdir())), ({11: [11], 99: [99]}, []))

    def test_two_looks(self):
        for a, b, n in ((None, None, 1), (None, 5, 5), (5, None, 5), (0, 5, 5), (None, 0, 0), (0, 0, 0), (5, 5, 5), (1, 10, 0)):
            self.assertEqual(craft.agree(a, b), n, (a, b))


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
            me = k.Keep.__new__(k.Keep)
            me.read_fast, me.read_best = lambda path: one, lambda path, b=best: b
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

    async def test_areas(self):
        from PIL import Image
        self.assertEqual(await self.read(BUILD), "recipe")
        self.assertEqual(await self.read(BARS), "recipe_none")             # dieses Spiel schreibt eine Zeile über seine Rezepte
        await self.send("keep_recipe", frame=True, area="bench")
        self.assertEqual((self.jobs[-1]["cmd"], self.jobs[-1]["share"], self.jobs[-1]["ref"]["area"]), ("frame", None, "bench"))
        await self.keep.event({"ev": "open", "ref": self.jobs[-1]["ref"], "what": "frame", "focus": True, "ms": 1})
        self.assertEqual(self.ws.sent[-1]["why"], "recipe_frame")
        for area, share in (("bench", [0.5, 0, 1, 1]), ("bag", [0, 0, 0.5, 0.5])):
            self.keep.take_recipe("spiel", None, share, area)
        self.assertEqual((self.keep.msg()["rareas"], self.keep.msg()["rframed"]), (["bag", "bench"], True))
        seen = []

        def read(path):
            with Image.open(path) as im:
                seen.append(im.size)
            return {(50, 50): [z("Holz 1/2", 0.1, 0.02)], (50, 100): [z("Holz 1/2", 0.1, 0.02), z("Harz 1/2", 0.2, 0.02)]}.get(seen[-1], BARS if seen[-1] == (100, 100) else [])
        self.keep.read_fast = self.keep.read_best = read
        pic = self.keep.store / "spiel" / "lesen-1.png"
        Image.new("RGB", (100, 100)).save(pic)
        d = self.keep.load("spiel")
        got = self.keep.see_recipe(pic, False, list(d["rshares"].values()))
        self.assertEqual([p["name"] for p in got["parts"]], ["Holz", "Harz"])                 # der Bereich, in dem mehr steht
        self.assertIsNone(self.keep.see_recipe(pic, False, [[0, 0, 0.3, 0.3]]))               # nichts darin: daneben zählt nur Sicheres
        self.assertIsNone(self.keep.see_recipe(pic, False, [[0, 0, 0.5, 0.5]], None, True))   # feste Zeile bekannt: hier fehlt sie
        with mock.patch.object(self.keep, "read_fast", return_value=[]), mock.patch.object(self.keep, "read_best", return_value=[z("Holz 1/2", 0.1, 0.02), z("Harz 1/2", 0.2, 0.02)]):
            self.assertIsNone(self.keep.see_recipe(pic, False, (), None, True))
            self.assertEqual(len(self.keep.see_recipe(pic, True, (), None, True)["parts"]), 2)      # selbst gezeigt: gilt trotzdem
        three = [z(f"{n} 1/2", y, 0.02) for n, y in (("A-Teil", 0.1), ("B-Teil", 0.2), ("C-Teil", 0.3))]
        self.keep.read_fast = self.keep.read_best = lambda path: BUILD if path.stem.endswith("-0") else three
        self.assertEqual(self.keep.see_recipe(pic, False, list(d["rshares"].values()))["title"], "PRESERVATION BOX")         # sicher geht vor mehr
        self.assertEqual(sorted(p.name for p in pic.parent.glob("lesen-*")), ["lesen-1.png"])
        self.assertTrue(self.keep.load("spiel")["rsure"])
        self.keep.take_recipe("spiel", {"title": "Bogen", "parts": [{"name": "Holz", "from": "", "have": 1, "need": 2}]}, [0, 0, 1, 1], "bag")
        self.assertFalse(self.keep.load("spiel")["rsure"])                 # selbst gezeigt, ohne die Zeile

    async def test_old_frame_stays(self):
        d = self.keep.load("spiel")
        self.keep.save("spiel", {**{k: v for k, v in d.items() if k != "rshares"}, "rshare": [0.1, 0.1, 0.5, 0.5]})
        self.assertEqual(self.keep.load("spiel")["rshares"], {"bag": [0.1, 0.1, 0.5, 0.5]})

    async def test_own_recipe_counts_bag_and_chests(self):
        d = self.keep.chests.load("spiel")
        d["things"] += [{"id": 1, "name": "Alchemical Base 14181", "alt": []}, {"id": 2, "name": "Fish Gill Potion", "alt": []}]
        d["boxes"] += [{"id": 1, "title": "Ich", "own": True, "ts": 1, "cells": [[0, 0, 1, 2]]}, {"id": 2, "title": "Lager", "own": False, "ts": 1, "cells": [[0, 0, 1, 5]]},
                       {"id": 3, "title": "Fremd", "own": False, "loot": True, "ts": 1, "cells": [[0, 0, 2, 9]]}]
        d["boxes"][1]["cells"].append([1, 0, 1, None])
        with mock.patch.object(k, "libs", return_value=None):
            self.assertEqual(await self.read(BENCH), "recipe")
        self.assertEqual([p.get("more") for p in self.keep.msg()["recipes"][0]["parts"]], [None, True, None, None])
        d["boxes"][1]["cells"].pop()
        parts = self.keep.msg()["recipes"][0]["parts"]
        self.assertEqual([(p["have"], p["need"], p["chest"]) for p in parts], [(0, 0, ""), (7, 0, "5 (Lager)"), (0, 0, ""), (0, 0, "")])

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
