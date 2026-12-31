"""Spielart über Steam (bridge/steamkind.py): Regel, Namensvergleich, Ablage, Rangfolge in Keep.kind(), Schalter. Ohne Netz."""
import asyncio
import io
import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import keep as k
from bridge import steamkind as s

try:
    import bridge.__main__ as hub
except (ImportError, AttributeError):       # nicht Windows
    hub = None

# Die stärksten Tags bei Steam am 31.12.2026
TAGS = {
    "Frostpunk": ("strategy", ["City Builder", "Survival", "Resource Management", "Strategy", "Post-apocalyptic", "Colony Sim"]),
    "RimWorld": ("strategy", ["Colony Sim", "Base Building", "Survival", "Strategy", "Sandbox", "Management"]),
    "Space Haven": ("strategy", ["Colony Sim", "Base Building", "Space", "Survival", "Strategy", "Management"]),
    "Anno 117": ("strategy", ["Strategy", "City Builder", "Simulation", "Sandbox", "Economy", "RTS"]),
    "Enshrouded": ("survival", ["Open World", "Survival", "Base Building", "Multiplayer", "Online Co-Op", "Crafting"]),
    "Soulmask": ("survival", ["Open World Survival Craft", "Survival", "Base Building", "Open World", "Crafting", "PvE"]),
    "No Man's Sky": ("survival", ["Open World", "Space", "Open World Survival Craft", "Exploration", "Sci-fi", "Survival"]),
    "Gothic 1 Remake": ("rpg", ["RPG", "Adventure", "Exploration", "Action", "Third Person", "Dark Fantasy"]),
    "Factorio": ("rpg", ["Automation", "Base Building", "Resource Management", "Sandbox", "Crafting", "Strategy"]),
}
NAMES = sorted({t for _, tags in TAGS.values() for t in tags})


class Steam:
    """Antworten wie von Steam: shop {Name: App-ID}, tags {App-ID: [Tags]}."""
    def __init__(self, shop=None, tags=None):
        self.shop, self.tags, self.asked, self.fail = shop or {}, tags or {}, [], None

    def __call__(self, url, params=None):
        self.asked.append((url, params))
        if self.fail:
            raise self.fail
        if url == s.SEARCH:
            return {"items": [{"type": t, "name": n, "id": i} for n, i in self.shop.items() for t, i in (("sub", i + 1000), ("app", i))]}
        if url == s.TAGS:
            return [{"tagid": n, "name": t} for n, t in enumerate(NAMES)]
        appid = json.loads(params["input_json"])["ids"][0]["appid"]
        if appid not in self.tags:
            return {"response": {"store_items": [{"appid": appid, "success": 42}]}}
        tags = [{"tagid": NAMES.index(t), "weight": 1000 - n} for n, t in enumerate(self.tags[appid])]
        return {"response": {"store_items": [{"appid": appid, "success": 1, "tags": tags[::-1]}]}}      # Reihenfolge zählt nicht, nur das Gewicht


class Rule(unittest.TestCase):
    def test_real_tags(self):
        for name, (kind, tags) in TAGS.items():
            self.assertEqual(s.rule(tags), kind, name)

    def test_borders(self):
        a = ["A", "B", "C", "D"]
        for tags, kind in ((a + ["Survival"], "survival"), (a + ["E", "Survival"], "rpg"), (a + ["Strategy"], "strategy"), (a + ["E", "Strategy"], "rpg"),
                           (a + ["City Builder"], "strategy"), (a * 4 + ["Open World Survival Craft"], "survival"),
                           (["Colony Sim", "Open World Survival Craft"], "strategy"), (["Survival Horror", "Grand Strategy"], "rpg"), ([], "rpg")):
            self.assertEqual(s.rule(tags), kind, tags)


class Lookup(unittest.TestCase):
    def test_only_the_same_name(self):
        get = Steam({"Minecraft Dungeons II": 1, "Minecraft Legends": 2})
        self.assertIsNone(s.search("Minecraft", get))
        for mine, theirs in (("Cities: Skylines II - PC Edition", "Cities: Skylines II"), ("ANNO 1800™", "Anno 1800"), ("Conan Exiles", "Conan Exiles Enhanced"),
                             ("Baldurs Gate 3", "Baldur's Gate 3"), ("Pokemon", "Pokémon"), ("Remastered", "Remastered")):
            self.assertEqual(s.search(mine, Steam({theirs + " Soundtrack": 1, theirs: 7})), 7, mine)
        self.assertIsNone(s.search("Frostpunk", Steam({"Frostpunk 2": 1})))

    def test_short_name_is_searched_too(self):
        get = Steam()
        s.search("Cities: Skylines II - PC Edition", get)
        self.assertEqual([p["term"] for _, p in get.asked], ["Cities: Skylines II - PC Edition", "Cities: Skylines II"])
        get = Steam()
        self.assertIsNone(s.search("™", get))              # nichts zum Vergleichen
        self.assertEqual(get.asked, [])

    def test_strongest_tag_first_and_unknown_tags_keep_their_place(self):
        names = dict(enumerate(NAMES))
        get = Steam(tags={5: TAGS["Frostpunk"][1]})
        self.assertEqual(s.tags_of(5, names, get), TAGS["Frostpunk"][1])
        n = NAMES.index("City Builder")
        del names[n]
        self.assertEqual(s.tags_of(5, names, get)[0], f"#{n}")
        self.assertEqual(s.tags_of(6, names, get), [])      # kennt Steam nicht

    def test_renamed_tag_is_an_error(self):
        with self.assertRaises(ValueError):
            s.tag_names(lambda url: [{"tagid": 1, "name": "Strategy"}])


class Kinds(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir, self.now, self.cfg = Path(tmp.name), 0.0, {}
        self.games = {"frost": {"name": "Frostpunk", "steam": 5}, "craft": {"name": "Enshrouded", "steam": None}, "weg": {"name": "Nur bei Epic", "steam": None},
                      "valheim": {"name": "Valheim", "steam": 9}}
        self.steam = Steam({"Enshrouded": 6}, {5: TAGS["Frostpunk"][1], 6: TAGS["Enshrouded"][1], 9: TAGS["Gothic 1 Remake"][1]})
        self.bridge = SimpleNamespace(cfg=self.cfg, profiles=SimpleNamespace(game=self.games.get, summary=lambda g: {"name": self.games[g]["name"] if g in self.games else g, "panels": []}))
        self.kinds = self.make()

    def make(self):
        return s.SteamKinds(self.bridge, self.dir / "spielarten.json", self.steam, 0, lambda: self.now)

    async def ask(self, gid):
        self.kinds.of(gid)
        await self.kinds.step()
        return self.kinds.of(gid)

    async def test_asked_once_and_kept(self):
        self.assertIsNone(self.kinds.of("frost"))
        self.assertEqual(self.steam.asked, [])              # of() wartet nie auf das Netz
        self.kinds.of("frost")
        self.assertEqual(self.kinds.queue, ["frost"])
        for gid, kind in (("frost", "strategy"), ("craft", "survival"), ("weg", None)):
            self.assertEqual(await self.ask(gid), kind)
        n = len(self.steam.asked)
        self.kinds = self.make()                            # Neustart
        self.assertEqual([self.kinds.of(g) for g in ("frost", "craft", "weg")], ["strategy", "survival", None])
        self.assertEqual((self.kinds.queue, len(self.steam.asked)), ([], n))
        self.assertEqual(json.loads((self.dir / "spielarten.json").read_text(encoding="utf-8"))["frost"]["tags"], TAGS["Frostpunk"][1])

    async def test_name_is_only_sent_without_a_steam_number(self):
        await self.ask("frost")
        self.assertNotIn(s.SEARCH, [u for u, _ in self.steam.asked])
        self.assertNotIn("Frostpunk", json.dumps(self.steam.asked))
        await self.ask("craft")
        self.assertIn(s.SEARCH, [u for u, _ in self.steam.asked])

    async def test_new_steam_number_is_asked_again(self):
        await self.ask("weg")
        self.games["weg"]["steam"] = 6                      # jetzt über Steam installiert
        self.assertEqual(await self.ask("weg"), "survival")

    async def test_error_is_not_kept_and_rests(self):
        self.steam.fail = OSError()
        self.kinds.of("craft")
        self.assertIsNone(await self.ask("frost"))
        self.assertEqual((self.kinds.queue, len(self.steam.asked), (self.dir / "spielarten.json").exists()), ([], 1, False))
        self.steam.fail, self.now = None, s.RETRY_S - 1
        self.assertIsNone(await self.ask("frost"))
        self.now = s.RETRY_S
        self.assertEqual(await self.ask("frost"), "strategy")
        self.steam.fail = OSError()
        await self.ask("craft")
        self.steam.fail = None
        self.kinds.retry()                                  # am Schalter: sofort wieder
        self.assertEqual(await self.ask("craft"), "survival")

    async def test_web_page_instead_of_an_answer_rests_like_no_network(self):
        self.kinds.get = lambda url, params=None: s.fetch(url, params, lambda *a, **k: io.BytesIO(b"<html>Anmelden</html>"))
        self.kinds.of("craft")
        await self.ask("frost")
        self.assertEqual((self.kinds.queue, self.kinds.quiet, self.kinds.bad), ([], s.RETRY_S, {}))

    async def test_strange_answer_only_rests_this_game(self):
        good = self.steam
        self.kinds.get = lambda url, params=None: {"response": {}} if url == s.ITEMS else good(url, params)
        self.kinds.of("craft")
        self.kinds.of("frost")
        await self.kinds.step()
        self.assertEqual((self.kinds.queue, self.kinds.data), (["frost"], {}))      # leer ist nicht „hat keine Tags“
        self.kinds.get = good
        self.assertEqual(await self.ask("frost"), "strategy")
        self.assertIsNone(await self.ask("craft"))
        self.now = s.BAD_S
        self.assertEqual(await self.ask("craft"), "survival")

    async def test_broken_or_locked_file(self):
        p = self.dir / "spielarten.json"
        for text in ("{kaputt", "[]", '{"frost": 5, "craft": {"kind": "quatsch"}, "weg": {"appid": 1}}'):
            p.write_text(text, encoding="utf-8")
            self.assertEqual(self.make().data, {}, text)
        with mock.patch.object(s.os, "replace", side_effect=PermissionError):
            self.assertEqual(await self.ask("frost"), "strategy")      # gilt trotzdem bis zum Neustart

    async def test_off_sends_nothing(self):
        await self.ask("frost")
        n = len(self.steam.asked)
        self.kinds.of("craft")
        for value in (False, "nein"):
            self.cfg["steam_kinds"] = value
            self.assertIsNone(await self.ask("craft"))
            self.assertIsNone(self.kinds.of("frost"))
        self.assertEqual((len(self.steam.asked), self.kinds.queue), (n, []))
        del self.cfg["steam_kinds"]
        self.assertEqual((self.kinds.of("frost"), await self.ask("craft")), ("strategy", "survival"))

    async def test_run_works_off_the_queue_and_reports(self):
        done, seen = asyncio.Event(), []

        async def changed(gid):
            seen.append(gid)
            if len(seen) == 2:
                done.set()
            raise OSError                                   # darf die Schleife nicht beenden
        self.kinds.on_change = changed
        task = asyncio.ensure_future(self.kinds.run())
        self.kinds.of("frost")
        self.kinds.of("craft")
        await asyncio.wait_for(done.wait(), 5)
        task.cancel()
        self.assertEqual((seen, self.kinds.queue), (["frost", "craft"], []))

    async def test_order_in_keep(self):
        """Eigene Wahl > Steam > Namensliste > Rollenspiel."""
        keep = k.Keep(self.bridge, self.dir)
        keep.steam = self.kinds
        self.assertEqual([keep.kind(g) for g in ("valheim", "craft", "weg", "unbekannt", k.FREE)], ["survival", "survival", "rpg", "rpg", "rpg"])
        self.assertEqual(self.kinds.queue, ["valheim", "craft", "weg"])
        while self.kinds.queue:
            await self.kinds.step()
        self.assertEqual(keep.kind("valheim"), "rpg")       # hier sagt Steam etwas anderes als die Liste
        self.assertEqual(keep.kind("craft"), "survival")
        await self.ask("frost")
        self.assertEqual((keep.kind("frost"), self.kinds.of("frost")), ("rpg", "strategy"))      # Aufbau: vorerst wie Rollenspiel
        d = keep.load("craft")
        d["kind"] = "rpg"
        keep.save("craft", d)
        self.assertEqual(keep.kind("craft"), "rpg")
        d = keep.load("frost")
        d["kind"] = "survival"
        keep.save("frost", d)
        self.assertEqual(keep.kind("frost"), "survival")
        self.cfg["steam_kinds"] = False
        self.assertEqual(keep.kind("valheim"), "survival")

    async def test_chosen_kind_asks_nothing(self):
        keep = k.Keep(self.bridge, self.dir)
        keep.save("frost", dict(keep.load("frost"), kind="rpg"))
        keep.kind("frost")
        self.assertEqual(keep.steam.queue, [])


@unittest.skipUnless(hub, "nur Windows")
class Switch(unittest.IsolatedAsyncioTestCase):
    async def test_saved_and_shown(self):
        cfg = {}
        b = SimpleNamespace(dashboards=SimpleNamespace(save_setting=lambda key, v: cfg.pop(key, None) if v is None else cfg.update({key: v})),
                            keep=SimpleNamespace(refresh=mock.AsyncMock(), steam=mock.Mock()))
        await hub.Bridge.set_steam_kinds(b, False)
        self.assertEqual(cfg, {"steam_kinds": False})
        await hub.Bridge.set_steam_kinds(b, True)
        self.assertEqual(b.keep.steam.retry.call_count, 2)
        self.assertEqual((cfg, b.keep.refresh.await_count), ({}, 2))
        with self.assertRaises(ValueError):
            await hub.Bridge.set_steam_kinds(b, None)


if __name__ == "__main__":
    unittest.main()
