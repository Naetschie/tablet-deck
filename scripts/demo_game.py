"""Erfundenes Spiel für die Bilder der Spiel-Ansicht (scripts/screenshots.py): Liste, Rezepte, Kisten, Karte, Symbole und eine Runde mit Freunden.
Alles ist hier ausgedacht und selbst gezeichnet: Bilder aus echten Spielen gehören nie ins Repo."""
import io
import math
import random
import time

from PIL import Image, ImageDraw, ImageFilter

from bridge import trade

GAME = "demo-spiel"
NOW = int(time.time() * 1000)
S = 4                               # gezeichnet wird vierfach, dann verkleinert


def poly(d, pts, fill, line="#1b1f24"):
    d.polygon([(x * S, y * S) for x, y in pts], fill=fill)
    d.line([(x * S, y * S) for x, y in pts + pts[:1]], fill=line, width=2 * S, joint="curve")


def oval(d, box, fill, line="#1b1f24"):
    d.ellipse([v * S for v in box], fill=fill, outline=line, width=2 * S)


def logs(d, c="#8a5a33"):
    for x, y in ((20, 44), (40, 44), (30, 26)):
        oval(d, (x, y, x + 28, y + 28), c)
        oval(d, (x + 8, y + 8, x + 20, y + 20), "#d7a873")


def stones(d, c="#8d949c"):
    poly(d, [(16, 66), (22, 44), (42, 38), (54, 52), (50, 70)], c)
    poly(d, [(44, 70), (50, 46), (66, 42), (80, 58), (76, 72)], "#737b84")


def ingot(d, c="#c8743c"):
    poly(d, [(14, 66), (26, 44), (70, 44), (82, 66)], c)
    poly(d, [(26, 44), (32, 34), (64, 34), (70, 44)], "#f0a56b")


def iron(d):
    ingot(d, "#9aa4b0")
    poly(d, [(26, 44), (32, 34), (64, 34), (70, 44)], "#d3dae2")


def herb(d, c="#4f9d57"):
    d.line([(48 * S, 80 * S), (48 * S, 36 * S)], fill="#2e6a38", width=4 * S)
    for x, y, m in ((48, 66, 1), (48, 66, -1), (48, 50, 1), (48, 50, -1)):
        poly(d, [(x, y), (x + 14 * m, y - 16), (x + 30 * m, y - 18), (x + 20 * m, y - 2)], c)
    poly(d, [(48, 40), (40, 26), (48, 12), (56, 26)], c)


def berries(d):
    for x, y in ((26, 44), (46, 48), (36, 28), (54, 30)):
        oval(d, (x, y, x + 22, y + 22), "#7a4fb5")
        oval(d, (x + 5, y + 4, x + 11, y + 10), "#c3a5ea", "#c3a5ea")


def potion(d, c="#d2495a"):
    poly(d, [(40, 16), (56, 16), (56, 36), (72, 62), (64, 80), (32, 80), (24, 62), (40, 36)], "#c9dbe4")
    poly(d, [(32, 52), (64, 52), (70, 64), (62, 76), (34, 76), (26, 64)], c, c)
    poly(d, [(38, 10), (58, 10), (58, 18), (38, 18)], "#8a5a33")


def crystal(d, c="#46c1cf"):
    poly(d, [(30, 70), (22, 40), (38, 16), (52, 38), (48, 72)], c)
    poly(d, [(48, 72), (54, 44), (66, 34), (76, 52), (66, 72)], "#8fe3ea")


def rope(d):
    for i in range(4):
        d.ellipse([(16 + i * 4) * S, (24 + i * 7) * S, (80 - i * 4) * S, (58 + i * 7) * S], outline="#d3b071" if i % 2 else "#a98343", width=7 * S)


def cloth(d):
    poly(d, [(16, 34), (60, 22), (80, 36), (80, 62), (36, 76), (16, 60)], "#c9bfa4")
    poly(d, [(16, 34), (36, 48), (80, 36), (60, 22)], "#e6dec7")


def coins(d):
    for i in range(4):
        oval(d, (24, 56 - i * 11, 72, 78 - i * 11), "#e2b33c")


def arrows(d):
    for i in range(3):
        d.line([((24 + i * 12) * S, 78 * S), ((44 + i * 12) * S, 24 * S)], fill="#b98a57", width=3 * S)
        poly(d, [(40 + i * 12, 28), (47 + i * 12, 14), (51 + i * 12, 31)], "#cfd6dd")


# Symbol, deutscher und englischer Name, Menge in Rucksack, Vorratskiste, Werkstatt
THINGS = [(logs, "Holz", "Wood", 12, 180, 46), (stones, "Stein", "Stone", 0, 240, 0), (iron, "Eisen", "Iron", 3, 0, 28),
          (ingot, "Kupfer", "Copper", 0, 0, 17), (herb, "Heilkraut", "Healing herb", 9, 34, 0), (berries, "Beeren", "Berries", 21, 12, 0),
          (potion, "Heiltrank", "Healing potion", 4, 6, 0), (crystal, "Kristall", "Crystal", 0, 0, 11), (rope, "Seil", "Rope", 2, 0, 8),
          (cloth, "Leinen", "Linen", 0, 35, 0), (coins, "Münzen", "Coins", 137, 0, 0), (arrows, "Pfeile", "Arrows", 60, 90, 0)]


def icon(i):
    im = Image.new("RGB", (96 * S, 96 * S), "#2b323a")
    d = ImageDraw.Draw(im)
    THINGS[i][0](d)
    out = io.BytesIO()
    im.resize((96, 96), Image.Resampling.LANCZOS).save(out, "JPEG", quality=92)
    return out.getvalue()


def noise(rng, w, h, cells):
    """Weiche Zufallsfläche, 0 bis 255."""
    n = cells * h // w + 3
    im = Image.new("L", (cells + 3, n))
    im.putdata([rng.randrange(256) for _ in range((cells + 3) * n)])
    return im.resize((w, h), Image.Resampling.BICUBIC)


def world(font, pins):
    """Karte mit Wasser, Wald, Bergen und Höhenlinien. pins: [(x, y, Farbe, Text oder Nummer)]"""
    w, h, rng = 980, 800, random.Random(12)
    height = Image.blend(noise(rng, w, h, 5), noise(rng, w, h, 14), 0.3).filter(ImageFilter.GaussianBlur(6))
    steps = [(96, "#2f5d73"), (106, "#c7b98a"), (134, "#7f9a5c"), (160, "#64834c"), (184, "#8b8463"), (256, "#b1a891")]
    table = [next(c for top, c in steps if v < top) for v in range(256)]
    rgb = [tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) for c in table]
    im = Image.merge("RGB", [height.point([c[k] for c in rgb]) for k in range(3)])
    lines = height.point([v // 9 * 27 % 256 for v in range(256)]).filter(ImageFilter.FIND_EDGES).point(lambda v: 60 if v > 12 else 0)
    im.paste(Image.new("RGB", (w, h), "#2a2a20"), (0, 0), lines)
    d = ImageDraw.Draw(im)
    pix = height.load()
    for _ in range(900):                                # Bäume, wo Wald ist
        x, y = rng.randrange(w), rng.randrange(h)
        if 136 < pix[x, y] < 158:
            d.polygon([(x, y - 9), (x - 5, y + 3), (x + 5, y + 3)], fill="#46643a")
    path = [(x, 430 + 70 * math.sin(x / 150) + 25 * math.sin(x / 47)) for x in range(0, w + 10, 10)]
    for a, b in zip(path[::2], path[1::2]):
        d.line([a, b], fill="#efe3bd", width=4)
    for x, y, color, text in pins:
        if isinstance(text, int):                       # Nummer aus der Liste
            d.rounded_rectangle((x - 17, y - 17, x + 17, y + 17), 17, fill="#ffffff", outline="#101418", width=3)
            d.text((x, y), str(text), "#101418", font(18, 700), anchor="mm")
        elif text:                                      # eigene Marke
            d.ellipse((x - 9, y - 9, x + 9, y + 9), fill=color, outline="#ffffff", width=3)
            d.text((x, y + 21), text, "#ffffff", font(15, 600), anchor="mm", stroke_width=2, stroke_fill="#101418")
        else:                                           # eigene Position mit Blickrichtung, wie mapfollow.js
            d.polygon([(x + 21, y - 36), (x + 23, y - 13), (x + 1, y - 26)], fill="#ff2bd6", outline="#ffffff", width=3)
            d.ellipse((x - 18, y - 18, x + 18, y + 18), fill="#ff2bd6", outline="#ffffff", width=4)
            d.ellipse((x - 6, y - 6, x + 6, y + 6), fill="#ffffff")
    out = io.BytesIO()
    im.save(out, "JPEG", quality=92)
    return out.getvalue()


def files(lang, font):
    """Bilder unter /gemerkt/, wie sie sonst der Hub liefert."""
    ore, camp = ("Erz", "Lager") if lang == "de" else ("Ore", "Camp")
    pins = [(250, 330, "", 1), (520, 200, "", 2), (120, 590, "#ff9f43", ore), (420, 610, "#ff9f43", ore), (610, 420, "#4fc3f7", camp), (225, 470, "", "")]
    out = {f"kiste-{i}.jpg": icon(i) for i in range(len(THINGS))}
    out["karte.jpg"] = world(font, pins)
    tower, traps = ("Turm", "Fallen") if lang == "de" else ("Tower", "Traps")
    out["karte-runde.jpg"] = world(font, pins[:-1] + [(195, 160, "#b388ff", tower), (190, 680, "#ff6b6b", traps), (330, 60, "#ffd54f", "Notiz" if lang == "de" else "Note"), pins[-1]])
    return out


def state(lang):
    de = lang == "de"

    def item(i, n):
        name = THINGS[i][1 if de else 2]
        return {"key": str(i), "name": name, "img": f"kiste-{i}.jpg", "n": n, "more": False}

    def items(cols):
        return sorted((item(i, n) for i, t in enumerate(THINGS) if (n := sum(t[c] for c in cols))), key=lambda x: x["name"].casefold())

    def quest(num, title, text, group, **more):
        return dict({"id": num, "title": title, "text": text, "group": group, "ts": num, "hints": [], "src": [], "asking": False, "stale": False}, **more)
    names = [t[1 if de else 2] for t in THINGS]
    main, side = ("Haupt", "Neben") if de else ("Main", "Side")
    quests = [quest(1, "Der alte Leuchtturm" if de else "The old lighthouse", "☑ Sprich mit der Wärterin\n☐ Finde den Schlüssel" if de else
                    "☑ Talk to the keeper\n☐ Find the key", main, n=1, at={"url": "", "lng": 0, "lat": 0}),
              quest(2, "Spuren im Moor" if de else "Tracks in the marsh", "☐ Folge den Spuren" if de else "☐ Follow the tracks", main, n=2, at={"url": "", "lng": 0, "lat": 0}),
              quest(3, "Vorräte für den Winter" if de else "Supplies for winter", "☐ 20 Leinen" if de else "☐ 20 linen", side),
              quest(4, "Die verlorene Karte" if de else "The lost map", "☐ Frag im Wirtshaus" if de else "☐ Ask at the inn", side)]

    def part(i, have, need, source, chest=""):
        return {"name": names[i], "from": source, "have": have, "need": need, "chest": chest, "english": THINGS[i][2], "where": None, "asking": False}
    wood, mine, shore, smith = ("Bäume fällen", "Bergwerk", "Am Ufer", "Schmelzofen") if de else ("Fell trees", "Mine", "At the shore", "Smelter")
    recipes = [{"id": 1, "title": "Werkbank Stufe 2" if de else "Workbench level 2", "ts": NOW, "parts": [part(0, 12, 20, wood, "226"), part(2, 3, 8, smith, "28"), part(8, 2, 2, shore)]},
               {"id": 2, "title": "Großer Heiltrank" if de else "Large healing potion", "ts": NOW, "parts": [part(4, 9, 5, shore, "34"), part(7, 0, 1, mine, "11"), part(5, 21, 10, wood, "12")]}]
    box = [("Rucksack", "Backpack"), ("Vorratskiste", "Storage chest"), ("Werkstatt", "Workshop")]
    return {"t": "keep", "game": GAME, "name": "Beispielspiel" if de else "Sample game", "keys": False, "left": None, "map": True, "here": None, "kind": "survival",
            "items": [], "notes": [], "hide": [], "quests": quests, "framed": True, "recipes": recipes, "rframed": True,
            "marks": [{"id": i, "label": label, "color": color} for i, (label, color) in enumerate(
                [("Erz" if de else "Ore", "#ff9f43")] * 2 + [("Lager" if de else "Camp", "#4fc3f7")])],
            "stock": sorted(({"name": names[i], "n": THINGS[i][3], "ts": NOW} for i in (0, 2, 4, 5, 7, 8)), key=lambda s: s["name"].casefold()),
            "chests": {"all": items((3, 4, 5)), "boxes": [{"id": i + 1, "title": b[0 if de else 1], "own": not i, "ts": NOW, "items": items((3 + i,))} for i, b in enumerate(box)],
                       "loot": [{"id": 9, "title": "Alte Truhe" if de else "Old chest", "own": False, "ts": NOW - 240000, "items": items((3,))[2:5], "like": None}]},
            "macros": {"game": [], "all": []}, "save": None}


PLAYERS = {1: "", 2: "Mika", 3: "Nora"}     # ausgedachte Mitspieler, 1 = man selbst
PICKED = [0, 2, 11]                         # was im Bild verteilt wird
BAGS = {2: {0: 40, 4: 2, 5: 6, 10: 20, 11: 15}, 3: {2: 14, 4: 1, 6: 3, 8: 5, 11: 30}}


def coop(lang):
    """Dasselbe Spiel in einer Runde mit Freunden -> (Stand, {Anfrage der Seite: Antwort des Hubs})"""
    de, s, minute = lang == "de", state(lang), 60_000

    def item(i, n):
        return {"key": str(i), "name": THINGS[i][1 if de else 2], "img": f"kiste-{i}.jpg", "n": n, "more": False, "things": {str(i): f"kiste-{i}.jpg"}}

    def items(cells):
        return sorted((item(i, n) for i, n in cells.items()), key=lambda x: x["name"].casefold())
    _, store, work = s["chests"]["boxes"]
    store.update(all=True, by=PLAYERS[2], ts=NOW - 4 * minute)
    work.update(all=True, by="", ts=NOW - 55 * minute)
    s["chests"]["loot"] = []
    bags = [{"id": f"bag:{p}", "title": PLAYERS[p], "ts": NOW - p * minute, "items": items(b)} for p, b in BAGS.items()]
    s["koop"] = {"rounds": [{"id": "r1", "name": "Unsere Insel" if de else "Our island"}], "active": "r1", "state": "on", "hold": False, "odd": [], "full": False, "offer": [], "still": True,
                 "asks": [], "heard": NOW, "gone": [{"id": "alt", "title": "# " + ("Zelt" if de else "Tent"), "ts": NOW - 26 * 60 * minute, "by": PLAYERS[3]}],
                 "can": ["pins", "bags"], "lead": True, "bag": True, "bags": bags, "with": [PLAYERS[2], PLAYERS[3]]}
    s["notes"] = [{"id": NOW - 90 * minute, "text": "Hinter dem Wasserfall ist eine Höhle" if de else "There is a cave behind the waterfall", "ts": NOW - 90 * minute, "n": 3, "at": {"url": "", "lng": 0, "lat": 0}, "shared": True}]
    s["friends"] = [{"id": "a", "who": PLAYERS[2], "mine": False, "label": "Turm" if de else "Tower", "text": "", "ts": NOW - 12 * minute, "near": None},
                    {"id": "b", "who": PLAYERS[3], "mine": False, "label": "", "text": "Hier wachsen viele Beeren" if de else "Lots of berries grow here", "ts": NOW - 34 * minute, "near": None},
                    {"id": "c", "who": PLAYERS[3], "mine": False, "label": "Fallen" if de else "Traps", "text": "", "ts": NOW - 50 * minute, "near": None}]
    past = [{"state": str(n), "ts": NOW - ago * minute, "by": PLAYERS[p], "items": items(c)} for n, (ago, p, c) in enumerate(
        ((38, 3, {0: 95, 1: 240, 4: 34, 9: 35}), (190, 1, {0: 60, 1: 110, 5: 12, 9: 20}), (1500, 2, {0: 20, 1: 64})))]
    have = [{i: t[3] for i, t in enumerate(THINGS) if t[3]}, *BAGS.values()]
    picked, every = PICKED, sorted({i for b in have for i in b if i not in (4, 5, 8)}, key=lambda i: THINGS[i][1 if de else 2].casefold())
    steps = [{"a": a + 1, "b": b + 1, "give": [item(t, n) for t, n in f.items() if n > 0], "take": [item(t, -n) for t, n in f.items() if n < 0]} for a, b, f in trade.plan(have, picked)]
    return s, {"keep_round_past": {"t": "keep_past", "id": 2, "round": "r1", "title": store["title"], "past": past},
               "keep_round_trade": {"t": "keep_trade", "round": "r1", "most": [8, 12], "people": [{"id": p, "name": n, "ts": NOW - p * minute, "old": False} for p, n in PLAYERS.items()], "who": [1, 2, 3],
                                    "things": [{**item(i, sum(b.get(i, 0) for b in have)), "key": i} for i in every], "picked": picked, "steps": steps}}
