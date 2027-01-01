"""Kisten einer Runde (bridge/share.py): zwei Hubs mit echter Kistenliste gegen den echten Koop-Server."""
import asyncio
import json
import time
import unittest
from unittest import mock

from bridge import share as S
from bridge import rounds, storage
from bridge.storage import shape
from tests import test_koop as tk

try:
    import cv2
    import numpy
except ImportError:
    cv2 = numpy = None

GAME = "enshrouded"


@unittest.skipUnless(cv2, "OpenCV fehlt")
class Sharing(tk.Hub):
    async def asyncSetUp(self):
        await super().asyncSetUp()
        p = mock.patch.multiple(S, TICK_S=0.05, AGAIN_S=0.05)
        p.start()
        self.addCleanup(p.stop)
        self.now = int(time.time() * 1000) - 600_000

    async def asyncTearDown(self):
        await super().asyncTearDown()
        await asyncio.get_running_loop().shutdown_default_executor()        # schreibt vielleicht noch

    def pic(self, n):
        return cv2.resize(numpy.random.default_rng(n).integers(0, 255, (8, 8, 3), numpy.uint8), (64, 64), interpolation=cv2.INTER_CUBIC)

    async def hub(self, name, on=True, order=(1, 2, 3, 4, 5, 6, 7, 8)):
        """Person mit Kistenliste. order: Welches Bild ihr Ding 1, 2, … hat, die Nummern sind auf jedem PC andere."""
        p = await self.person(name)
        keep = mock.Mock(store=p.root / "gemerkt", refresh=mock.AsyncMock())
        keep.bridge.mapfollow.libs, keep.bridge.game = (cv2, numpy), GAME
        p.keep, p.chests, p.order = keep, storage.Storage(keep), order
        keep.chests = p.chests
        p.chests.loop = asyncio.get_running_loop()
        folder = p.chests.folder(GAME)
        folder.mkdir(parents=True)
        for i, n in enumerate(order, 1):
            cv2.imwrite(str(folder / f"kiste-{i}.jpg"), self.pic(n), [cv2.IMWRITE_JPEG_QUALITY, 92])
        p.chests.load(GAME)["things"] = [{"id": i, "name": f"Ding {n}"} for i, n in enumerate(order, 1)]
        p.sharer = S.Share(p, keep)
        self.tasks.append(asyncio.create_task(p.sharer.run()))
        if self.round not in [r["id"] for r in p.account["rounds"]]:
            await p.ask("join", invite=self.invite)
            await p.until(lambda: any(r["id"] == self.round for r in p.account["rounds"]))
        if on:
            await self.switch(p)
        return p

    async def switch(self, p, on=True):
        await p.choose(GAME, self.round if on else None)
        if on:
            await p.until(lambda: p.sharer.at)

    def read(self, p, title, *things, at=None):
        """Kiste im Spiel geöffnet: things = Bilder darin, je 5 Stück."""
        cells = {(n, 0): (p.order.index(t) + 1, 5) for n, t in enumerate(things)}
        p.chests.take(GAME, [{"title": f"#{title}", "own": False, "hidden": set(), "cells": cells}], None, at or int(time.time() * 1000))
        p.chests.open = None
        p.chests.save(GAME)
        p.sharer.poke()

    @staticmethod
    def sees(p):
        return {b["title"]: sorted(i["name"] for i in b["items"]) for b in p.chests.view(GAME)["boxes"]}

    def named(self, p):
        """Wie sees(), aber erst, wenn alle Namen da sind."""
        out = self.sees(p)
        return {} if any("" in names for names in out.values()) else out

    async def quiet(self, *hubs):
        await asyncio.sleep(0.4)
        return [self.sees(p) for p in hubs]

    async def test_both_see_what_one_read(self):
        a, b = await self.hub("A"), await self.hub("B", order=(8, 7, 6, 5, 4, 3, 2, 1))
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: "Holz" in self.sees(b))
        await b.until(lambda: self.sees(b)["Holz"] == ["Ding 1", "Ding 2"])
        box = b.chests.view(GAME)["boxes"][0]
        self.assertEqual((box["by"], box["shared"], box["id"] < 0), ("A", True, True))
        self.read(b, "Holz", 1, 2, 3)
        await a.until(lambda: self.sees(a)["Holz"] == ["Ding 1", "Ding 2", "Ding 3"])
        self.assertEqual(len(a.chests.load(GAME)["boxes"][0]["cells"]), 2)                       # die eigene Liste bleibt
        await self.switch(a, False)
        self.assertEqual(self.sees(a), {"Holz": ["Ding 1", "Ding 2"]})

    async def test_unknown_thing_brings_name_and_picture(self):
        a, b = await self.hub("A"), await self.hub("B", order=(1, 2, 3))
        self.read(a, "Erz", 7)
        await b.until(lambda: self.sees(b).get("Erz") == ["Ding 7"])
        img = b.chests.view(GAME)["boxes"][0]["items"][0]["img"]
        self.assertRegex(img, r"^runde-[0-9a-f]{16}\.jpg$")
        self.assertTrue(b.sharer.image(GAME, img).startswith(b"\xff\xd8"))
        for bad in ("runde-0000000000000000.jpg", "../stand.json", "stand.json"):
            self.assertIsNone(b.sharer.image(GAME, bad))

    async def test_at_the_same_time_no_thing_twice(self):
        a, b = await self.hub("A"), await self.hub("B", order=(8, 7, 6, 5, 4, 3, 2, 1))
        self.read(a, "Links", 1, 2, 3, 4, 5)
        self.read(b, "Rechts", 5, 4, 3, 2, 1)
        await a.until(lambda: len(self.named(a)) == 2 and all(len(x) == 5 for x in self.sees(a).values()))
        await b.until(lambda: self.sees(b) == self.sees(a))
        self.assertEqual(self.store.one("SELECT COUNT(*) n FROM things")["n"], 5)

    async def test_older_boxes_stay_home_until_given(self):
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.read(a, "Solo", 1, at=self.now)
        self.read(a, "Alt", 2, at=self.now + 1)
        await self.switch(a)
        self.assertEqual(await self.quiet(b), [{}])
        self.assertEqual(a.sharer.info(GAME)["offer"], ["Alt", "Solo"])
        await a.sharer.command(GAME, "keep_round_give", {"round": self.round, "titles": ["Alt", "Fremd"]})
        await b.until(lambda: self.sees(b) == {"Alt": ["Ding 2"]})
        self.assertEqual(a.sharer.info(GAME)["offer"], ["Solo"])
        self.read(a, "Solo", 1)                                 # wieder geöffnet, gleicher Inhalt: gehört also zu dieser Welt
        await b.until(lambda: "Solo" in self.sees(b))

    async def test_switched_off_nothing_leaves(self):
        a, b = await self.hub("A"), await self.hub("B")
        await self.switch(a, False)
        self.read(a, "Solo", 1)
        self.assertEqual(await self.quiet(b), [{}])
        await self.switch(a)
        self.assertEqual(await self.quiet(b), [{}])

    async def test_wrong_world_stops_and_asks(self):
        a, b = await self.hub("A"), await self.hub("B")
        for title, things in (("Holz", (1, 2, 3)), ("Erz", (2, 3, 4))):
            self.read(a, title, *things)
        await b.until(lambda: len(self.named(b)) == 2)
        was = self.sees(a)
        self.read(b, "Holz", 6, 7, 8)
        self.assertEqual(await self.quiet(a), [was])
        with self.assertLogs("koop", "INFO"):
            self.read(b, "Erz", 5, 6, 7)
            self.read(b, "Neu", 5)
            await b.until(lambda: b.sharer.active(GAME).hold)
        self.assertEqual(await self.quiet(a), [was])
        await b.sharer.command(GAME, "keep_round_world", {"round": self.round})
        self.assertEqual((await self.quiet(a), b.sharer.info(GAME)["hold"], b.sharer.info(GAME)["offer"]), ([was], False, ["Neu"]))
        self.read(b, "Holz", 6, 7, 8)                             # erst, was er danach noch einmal öffnet
        self.read(b, "Erz", 5, 6, 7)
        self.read(b, "Neu", 5)
        await a.until(lambda: self.sees(a) == {"Holz": ["Ding 6", "Ding 7", "Ding 8"], "Erz": ["Ding 5", "Ding 6", "Ding 7"], "Neu": ["Ding 5"]})

    async def test_dropped_for_all(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        self.read(a, "Erz", 2)
        await b.until(lambda: len(self.named(b)) == 2)
        ids = {x["title"]: x["id"] for x in b.chests.view(GAME)["boxes"]}
        self.assertTrue(b.chests.drop(GAME, ids["Holz"]))        # gibt es bei B nur aus der Runde
        self.assertEqual(list(self.sees(b)), ["Erz"])
        await a.until(lambda: list(self.sees(a)) == ["Erz"])
        a.chests.drop(GAME, next(x["id"] for x in a.chests.view(GAME)["boxes"]))
        await b.until(lambda: not self.sees(b))
        self.assertFalse(b.chests.drop(GAME, -5))
        self.read(b, "Holz", 1)                                   # doch wieder da
        await a.until(lambda: list(self.sees(a)) == ["Holz"])

    async def test_offline_keeps_all_and_catches_up(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        await b.until(lambda: self.named(b))
        connect = mock.patch.object(tk.K, "connect", side_effect=OSError)
        connect.start()
        await a.ws.close()
        await a.until(lambda: not a.account)
        self.read(a, "Erz", 2)
        self.read(b, "Holz", 1, 3)
        self.assertEqual((await self.quiet(a, b)), [{"Holz": ["Ding 1"], "Erz": ["Ding 2"]}, {"Holz": ["Ding 1", "Ding 3"]}])
        connect.stop()
        await b.until(lambda: "Erz" in self.sees(b))
        await a.until(lambda: self.sees(a) == self.sees(b))

    async def test_after_a_restart_only_news_is_fetched(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        await b.until(lambda: self.named(b))
        await self.quiet()
        stand = json.loads((b.sharer.active(GAME).dir / "stand.json").read_text(encoding="utf-8"))
        again = S.Share(b, b.keep)
        self.assertEqual(self.sees(b), {"Holz": ["Ding 1"]})
        self.assertEqual((again.active(GAME).rev, again.active(GAME).start), (stand["rev"], stand["start"]))
        self.assertGreater(stand["rev"], 0)

    async def test_idle_writes_nothing(self):
        a = await self.hub("A")
        self.read(a, "Holz", 1)
        await self.quiet()
        with mock.patch.object(S.Round.save.__globals__["os"], "replace", side_effect=AssertionError):
            await self.quiet()
        self.assertIsNone(a.sharer.said)

    async def test_removing_from_another_world_stays_local(self):
        a, b = await self.hub("A"), await self.hub("B", on=False)
        own = lambda title: next(x["id"] for x in b.chests.load(GAME)["boxes"] if x["title"] == title)  # noqa: E731
        await self.switch(b)
        self.read(a, "Holz", 1, 2, 3)
        self.read(a, "Erz", 2, 3, 4)
        await b.until(lambda: len(b.sharer.active(GAME).boxes) == 2)
        self.read(b, "Holz", 6, 7, 8)
        self.read(b, "Erz", 5, 6, 7)
        await b.until(lambda: b.sharer.active(GAME).hold)
        b.chests.drop(GAME, own("Holz"))
        self.assertEqual(sorted((await self.quiet(a))[0]), ["Erz", "Holz"])
        b.sharer.active(GAME).trust()
        b.chests.drop(GAME, next(x["id"] for x in b.chests.view(GAME)["boxes"] if x["title"] == "Holz"))        # die der Runde, bewusst
        await a.until(lambda: "Holz" not in self.sees(a))

    async def test_one_refused_box_does_not_hold_up_the_rest(self):
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.read(a, "Uralt", 1, at=self.now - 40 * 86400_000)
        await self.switch(a)
        await a.sharer.command(GAME, "keep_round_give", {"round": self.round, "titles": ["Uralt"]})
        self.read(a, "", 1)                                       # heißt im Spiel nur „#“
        self.read(a, "Neu", 2)
        await b.until(lambda: sorted(self.sees(b)) == ["Neu", "Uralt"])
        with mock.patch.object(tk.k, "MAX_BOXES", 2):
            with self.assertLogs("koop", "WARNING"):
                self.read(a, "Zuviel", 3)
                await a.until(lambda: a.sharer.info(GAME)["full"])
            self.read(a, "Neu", 2, 3)
            await b.until(lambda: len(self.sees(b)["Neu"]) == 2)
            b.chests.drop(GAME, next(x["id"] for x in b.chests.view(GAME)["boxes"] if x["title"] == "Uralt"))
            await b.until(lambda: sorted(self.sees(b)) == ["Neu", "Zuviel"])

    async def test_a_strange_icon_on_the_server_does_not_stop_us(self):
        a, b = await self.hub("A"), await self.hub("B")
        small = cv2.imencode(".jpg", numpy.zeros((32, 32, 3), numpy.uint8))[1].tobytes()
        with self.store:
            self.store.db.execute("INSERT INTO things (round, id, icon, rev) VALUES (?, 1, ?, ?)", (self.round, small, self.store.bump(self.round)))
        self.read(a, "Holz", 1)
        await b.until(lambda: self.sees(b).get("Holz") == ["Ding 1"])

    async def test_off_counts_at_once(self):
        """Auch während gesendet wird und während der Abgleich nach einem Fehler wartet."""
        a, b = await self.hub("A"), await self.hub("B")
        ask = a.ask

        async def slow(t, *args, **kw):
            await asyncio.sleep(0.1 if t == "thing" else 0)
            return await ask(t, *args, **kw)
        with mock.patch.object(a, "ask", slow):
            self.read(a, "Holz", 1, 2, 3)
            await asyncio.sleep(0.15)
            await self.switch(a, False)
            self.read(a, "Solo", 4)
            self.assertEqual(await self.quiet(b), [{}])
        with mock.patch.object(S, "AGAIN_S", 60), mock.patch.object(a.sharer, "tidy", side_effect=ValueError("x")):
            await a.choose(GAME, self.round)
            await a.until(lambda: a.sharer.said == "x")
            await self.switch(a, False)
            self.read(a, "Solo", 5)
            await a.choose(GAME, self.round)
        await self.switch(a, False)
        await self.switch(a)
        await b.until(lambda: self.named(b))                       # das gehört in die Runde und kommt nach, „Solo“ nie
        self.assertEqual(await self.quiet(b), [{"Holz": ["Ding 1", "Ding 2", "Ding 3"]}])

    async def test_votes_come_back_after_a_backup_and_a_new_language(self):
        a = await self.hub("A")
        votes = lambda: [tuple(r) for r in self.store.all("SELECT lang, name FROM votes")]  # noqa: E731
        self.read(a, "Holz", 1)
        await a.until(lambda: votes() == [("de", "Ding 1")])
        await self.quiet()
        with self.store:
            for t in ("boxes", "votes", "things"):
                self.store.db.execute(f"DELETE FROM {t}")
        self.server.epoch = "neu"
        await a.ws.close()
        await a.until(lambda: votes() == [("de", "Ding 1")])
        for lang in ("en", "de"):
            a.cfg["koop"]["lang"] = lang
            await a.until(lambda: votes() == [(lang, "Ding 1")])  # noqa: B023

    async def test_full_disk_keeps_the_connection(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        await b.until(lambda: self.named(b))
        await self.quiet()
        ws = b.ws
        with mock.patch.object(S, "AGAIN_S", 0.3), mock.patch.object(S.Round, "icon", side_effect=OSError("voll")) as icon, self.assertLogs("koop", "WARNING"):
            self.read(a, "Erz", 2)
            await asyncio.sleep(1)
            self.assertLess(icon.call_count, 12)       # beide Hubs zusammen
        self.assertIs(b.ws, ws)
        await b.until(lambda: self.sees(b).get("Erz") == ["Ding 2"])

    async def test_opening_again_changes_nothing_in_the_own_list(self):
        a = await self.hub("A")
        self.read(a, "Holz", 1, at=self.now)
        was = json.dumps(a.chests.load(GAME))
        self.read(a, "Holz", 1)
        self.assertEqual(json.dumps(a.chests.load(GAME)), was)
        self.assertGreater(a.sharer.active(GAME).seen(a.chests.load(GAME)["boxes"][0]), self.now)

    async def test_nothing_new_is_not_compared_again(self):
        a = await self.hub("A")
        self.read(a, "Holz", 1)
        await self.quiet()
        with mock.patch.object(storage.chests, "distances", side_effect=AssertionError):
            await self.quiet()
        self.assertIsNone(a.sharer.said)

    async def test_same_name_in_the_solo_world(self):
        """Der Name ist einmal geteilt, aber was danach allein gelesen wird, ist eine andere Kiste."""
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.read(a, "Holz", 1, at=self.now)
        await self.switch(a)
        await a.sharer.command(GAME, "keep_round_give", {"round": self.round, "titles": ["Holz"]})
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1"]})
        await self.switch(a, False)
        self.read(a, "Holz", 6, 7)
        self.assertEqual(self.sees(a), {"Holz": ["Ding 6", "Ding 7"]})
        await self.switch(a)
        self.assertEqual(await self.quiet(a, b), [{"Holz": ["Ding 1"]}] * 2)
        await self.switch(a, False)
        self.assertEqual(self.sees(a), {"Holz": ["Ding 6", "Ding 7"]})

    async def solo_twin(self, a, b):
        """„Holz“ steht in beiden Welten, zu sehen ist die der Runde."""
        self.read(b, "Holz", 1, 2)
        await a.until(lambda: self.named(a))
        await self.switch(a, False)
        self.read(a, "Holz", 6, 7)
        await self.switch(a)
        self.assertEqual(self.sees(a), {"Holz": ["Ding 1", "Ding 2"]})

    async def test_deleting_for_all_keeps_the_solo_twin(self):
        a, b = await self.hub("A"), await self.hub("B")
        await self.solo_twin(a, b)
        x = a.chests.view(GAME)["boxes"][0]
        self.assertTrue(x["all"] and a.chests.drop(GAME, x["id"]))
        await b.until(lambda: not self.sees(b))
        await self.switch(a, False)
        self.assertEqual(self.sees(a), {"Holz": ["Ding 6", "Ding 7"]})

    async def test_covered_places_bring_nothing_from_the_solo_twin(self):
        a, b = await self.hub("A"), await self.hub("B")
        await self.solo_twin(a, b)
        panel = {"title": "#Holz", "own": False, "hidden": {(1, 0)}, "cells": {(0, 0): (1, None)}}
        a.chests.take(GAME, [panel], None, int(time.time() * 1000))
        a.sharer.poke()
        self.assertEqual(await self.quiet(b), [{"Holz": ["Ding 1", "Ding 2"]}])       # halb gesehen: noch nicht
        self.assertEqual([c[2] for c in a.chests.load(GAME)["boxes"][0]["cells"]], [1, 7])      # in der eigenen Liste geht nichts verloren
        self.assertEqual([(x["id"] < 0, x["all"], sorted(i["name"] for i in x["items"])) for x in a.chests.view(GAME)["boxes"]], [(True, True, ["Ding 1", "Ding 2"])])
        a.chests.take(GAME, [{**panel, "hidden": set(), "cells": {(0, 0): (1, 9), (1, 0): (3, 1)}}], None, int(time.time() * 1000))
        a.sharer.poke()
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 3"]})

    async def test_server_restart_keeps_what_belongs(self):
        """Seit dem Senden wurde aus- und eingeschaltet, dann startet der Server neu, einmal mit einem alten Stand."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2)
        self.read(a, "Weg", 3)
        await b.until(lambda: len(self.named(b)) == 2)
        b.chests.drop(GAME, next(x["id"] for x in b.chests.view(GAME)["boxes"] if x["title"] == "Weg"))
        await a.until(lambda: list(self.sees(a)) == ["Holz"])
        await self.switch(a, False)
        await self.switch(a)
        with self.store:
            self.store.db.execute("UPDATE boxes SET cells = '[]', ts = ts - 9000 WHERE gone = 0")
        self.server.epoch = "neu"
        await a.ws.close()
        await b.ws.close()
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.assertEqual(await self.quiet(a, b), [{"Holz": ["Ding 1", "Ding 2"]}] * 2)

    async def test_read_offline_then_restarted_and_switched(self):
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.read(a, "Holz", 1, at=self.now)
        await self.switch(a)
        await self.quiet()
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: not a.account)
            self.read(a, "Holz", 1)                                  # Inhalt wie vor der Runde, aber hier gesehen
            box = a.chests.load(GAME)["boxes"][0]
            self.assertTrue(S.Round(a.sharer.active(GAME).dir).belongs(box))
            await a.choose(GAME, None)
            await a.choose(GAME, self.round)
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1"]})

    async def test_covered_place_is_not_filled_with_what_is_outdated(self):
        """Erst mit Inhalt aus der Solo-Welt (Runde vergessen), dann mit eigenem, den ein Freund inzwischen überholt hat."""
        a, b = await self.hub("A"), await self.hub("B")

        def covered():
            time.sleep(0.01)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": {(1, 0)}, "cells": {(0, 0): (1, 9), (2, 0): (3, 5)}}], None, int(time.time() * 1000))
            a.chests.open = None
            a.sharer.poke()
        self.read(b, "Holz", 1, 2, 3)
        await a.until(lambda: self.named(a))
        self.read(a, "Holz", 6, 7, 8)
        await a.until(lambda: a.sharer.info(GAME)["odd"])
        covered()
        self.assertEqual(await self.quiet(a, b), [{"Holz": ["Ding 1", "Ding 2", "Ding 3"]}] * 2)
        self.read(a, "Holz", 1, 2, 3)
        await a.until(lambda: a.sharer.active(GAME).sent)
        self.read(b, "Holz", 1, 4, 3)
        await a.until(lambda: "Ding 4" in self.sees(a)["Holz"])
        covered()
        self.assertEqual(await self.quiet(a, b), [{"Holz": ["Ding 1", "Ding 3", "Ding 4"]}] * 2)
        self.read(a, "Holz", 1, 5, 3)
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 3", "Ding 5"]})

    async def test_covered_chest_of_the_other_world_is_no_match(self):
        """Die eigene Lesung ist der Stand der Runde, dann dieselbe Überschrift in der Solo-Welt: Was verdeckt ist, macht die Kiste nicht zu einer, die passt."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2, 3, 4)
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 2", "Ding 3", "Ding 4"]})
        shared, solo = self.sees(b), {(0, 0): (5, 1), (1, 0): (6, 1), (2, 0): (7, 1), (3, 0): (8, 1)}
        for gone in ((1, 0), (2, 0)):
            time.sleep(0.01)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": {gone}, "cells": {at: c for at, c in solo.items() if at != gone}}], None, int(time.time() * 1000))
            a.chests.open = None
            a.sharer.poke()
            self.assertEqual(await self.quiet(b), [shared])
        self.assertEqual(a.sharer.info(GAME)["odd"], ["Holz"])
        a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": {(3, 0)}, "cells": {(0, 0): (5, 1)}}], None, int(time.time() * 1000))
        a.chests.open = None
        a.sharer.poke()
        self.assertEqual((await self.quiet(b), a.sharer.info(GAME)["odd"]), ([shared], ["Holz"]))       # halb gesehen: Die Frage bleibt
        a.chests.drop(GAME, a.chests.view(GAME)["boxes"][0]["id"])                                      # die der Runde, bewusst entfernt
        await b.until(lambda: not self.sees(b))
        self.assertEqual(a.sharer.info(GAME)["odd"], [])

    async def test_emptied_while_a_place_is_covered(self):
        """Alles herausgenommen, ein leerer Platz liegt unter dem Hinweisfenster: Die Kiste war seither offen, es ist also dieselbe."""
        a, b = await self.hub("A"), await self.hub("B")
        for hidden, cells in ((set(), {(0, 0): (1, 5)}), ({(4, 0)}, {})):
            time.sleep(0.01)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": hidden, "cells": cells}], None, int(time.time() * 1000), 1)
            a.sharer.poke()
            await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1"] if cells else []})
        self.assertEqual(self.sees(a), {"Holz": []})

    async def test_unreadable_count_comes_from_the_round(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(b, "Erz", 1)
        await a.until(lambda: self.named(a))
        a.chests.take(GAME, [{"title": "#Erz", "own": False, "hidden": set(), "cells": {(0, 0): (1, None), (1, 0): (2, 7)}}], None, int(time.time() * 1000))
        a.chests.open = None
        a.sharer.poke()
        await b.until(lambda: self.named(b) == {"Erz": ["Ding 1", "Ding 2"]})
        self.assertEqual([c[3] for c in b.sharer.active(GAME).boxes[shape("Erz")]["cells"]], [5, 7])
        b.chests.drop(GAME, b.chests.view(GAME)["boxes"][0]["id"])
        await a.until(lambda: not self.sees(a))
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.read(b, "Holz", 1, 3)
        await a.until(lambda: self.sees(a) == {"Holz": ["Ding 1", "Ding 3"]})
        a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": set(), "cells": {(0, 0): (1, None), (1, 0): (4, None)}}], None, int(time.time() * 1000))
        a.chests.open = None
        a.sharer.poke()
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 4"]})
        self.assertEqual([c[3] for c in b.sharer.active(GAME).boxes[shape("Holz")]["cells"]], [5, None])

    async def test_kept_places_do_not_count_as_a_match(self):
        """Solo halb gesehen, der verdeckte Platz behielt „Ding 1“ von vorher: Zurück in der gemeinsamen Welt beweist das nichts."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2, 3)
        await b.until(lambda: self.named(b))
        self.read(b, "Holz", 2, 3, 4)
        await a.until(lambda: "Ding 4" in self.sees(a)["Holz"])
        for hidden, cells in (({(0, 0)}, {(1, 0): (6, 1), (2, 0): (7, 1)}), ({(1, 0)}, {(0, 0): (4, 1), (2, 0): (1, 1), (3, 0): (2, 1)})):
            time.sleep(0.01)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": hidden, "cells": cells}], None, int(time.time() * 1000))
            a.chests.open = None
            a.sharer.poke()
            self.assertEqual(await self.quiet(b), [{"Holz": ["Ding 2", "Ding 3", "Ding 4"]}])

    async def test_unreadable_count_is_not_filled_from_the_solo_twin(self):
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.read(a, "Holz", 1)
        await self.switch(a)
        panel = {"title": "#Holz", "own": False, "hidden": set(), "cells": {(0, 0): (1, None)}}
        a.chests.take(GAME, [panel], None, int(time.time() * 1000))
        a.chests.open = None
        a.sharer.poke()
        await b.until(lambda: self.named(b))
        self.assertEqual(b.sharer.active(GAME).boxes[shape("Holz")]["cells"][0][3], None)

    async def test_playing_alone_keeps_the_solo_world_at_home(self):
        """Runde vergessen, ohne Netz solo gespielt, dann „Ich spiele allein“: Auch wer später „gleiche Welt“ sagt, schickt davon nichts."""
        a, b = await self.hub("A"), await self.hub("B")
        for t, *things in (("Aa", 1, 2, 3), ("Bb", 1, 2, 4), ("Weg", 3, 4, 5)):
            self.read(b, t, *things)
        await a.until(lambda: len(self.named(a)) == 3)
        shared = self.sees(b)
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: not a.account)
            self.read(a, "Aa", 6, 7, 8)
            a.chests.drop(GAME, next(x["id"] for x in a.chests.view(GAME)["boxes"] if x["title"] == "Weg"))
            self.read(a, "Aa", 6, 7, 8)
            self.read(a, "Bb", 3, 5, 6)
        await a.until(lambda: a.sharer.info(GAME)["hold"])
        await self.switch(a, False)
        self.assertEqual(self.sees(a), {"Aa": ["Ding 6", "Ding 7", "Ding 8"], "Bb": ["Ding 3", "Ding 5", "Ding 6"]})
        await self.switch(a)
        a.sharer.active(GAME).trust()
        a.sharer.poke()
        self.assertEqual(await self.quiet(a, b), [shared] * 2)

    async def test_own_solo_chest_proves_nothing(self):
        """Runde vergessen: Eine neue Kiste aus der Solo-Welt geht hinaus. Noch einmal geöffnet passt sie zu sich selbst, das gibt „Aa“ nicht frei."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(b, "Aa", 1, 2, 3)
        await a.until(lambda: self.named(a))
        self.read(a, "Neu", 5, 6, 7)
        await b.until(lambda: len(self.named(b)) == 2)
        self.read(a, "Aa", 6, 7, 8)
        await a.until(lambda: a.sharer.info(GAME)["odd"])
        self.read(a, "Neu", 5, 6, 7)
        self.assertEqual((await self.quiet(b))[0]["Aa"], ["Ding 1", "Ding 2", "Ding 3"])
        self.assertEqual(a.sharer.info(GAME)["odd"], ["Aa"])

    async def test_back_from_the_solo_world_without_switching(self):
        """Runde vergessen, solo „Aa“ geöffnet, dann zurück: Weder eine passende Kiste noch „Ja“ schickt den Inhalt aus der Solo-Welt."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(b, "Aa", 1, 2, 3)
        self.read(b, "Bb", 1, 2, 4)
        await a.until(lambda: len(self.named(a)) == 2)
        shared = self.sees(b)
        self.read(a, "Aa", 6, 7, 8)
        await a.until(lambda: a.sharer.info(GAME)["odd"])
        self.read(a, "Bb", 1, 2, 4)
        self.assertEqual((await self.quiet(b), a.sharer.info(GAME)["odd"]), ([shared], ["Aa"]))
        await a.sharer.command(GAME, "keep_round_world", {"round": self.round})
        self.assertEqual((await self.quiet(a, b), a.sharer.info(GAME)["odd"]), ([shared] * 2, []))
        self.read(a, "Aa", 5, 6, 7)                               # dort wirklich umgeräumt
        await b.until(lambda: self.sees(b)["Aa"] == ["Ding 5", "Ding 6", "Ding 7"])

    async def test_switched_off_before_the_hub_could_ask(self):
        a, b = await self.hub("A"), await self.hub("B")
        for t, *things in (("Aa", 1, 2, 3), ("Bb", 1, 2, 4), ("Weg", 3, 4, 5)):
            self.read(b, t, *things)
        await a.until(lambda: len(self.named(a)) == 3)
        shared = self.sees(b)
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: not a.account)
            self.read(a, "Aa", 6, 7, 8)
            self.read(a, "Bb", 3, 5, 6)
            self.read(a, "Solo", 8)
            a.chests.drop(GAME, next(x["id"] for x in a.chests.view(GAME)["boxes"] if x["title"] == "Weg"))
            await a.choose(GAME, None)
        await self.switch(a)
        await a.until(lambda: a.sharer.info(GAME)["hold"])
        await self.switch(a, False)
        await self.switch(a)                                    # wieder zusammen: Die Frage kommt nicht noch einmal
        self.assertEqual(await self.quiet(a, b), [{**shared, "Solo": ["Ding 8"]}, shared])
        self.assertEqual((a.sharer.info(GAME)["hold"], a.sharer.info(GAME)["offer"]), (False, ["Solo"]))

    async def test_half_seen_chest_can_be_removed_offline(self):
        a, b = await self.hub("A"), await self.hub("B")
        await self.solo_twin(a, b)
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: not a.account)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": {(1, 0)}, "cells": {(0, 0): (1, None)}}], None, int(time.time() * 1000))
            a.chests.open = None
            self.assertTrue(a.chests.drop(GAME, a.chests.view(GAME)["boxes"][0]["id"]))
            self.assertEqual(self.sees(a), {})
        await b.until(lambda: not self.sees(b))

    async def test_covered_reading_belongs_after_switching(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: self.named(b))
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: not a.account)
            await asyncio.sleep(0.02)
            a.chests.take(GAME, [{"title": "#Holz", "own": False, "hidden": {(1, 0)}, "cells": {(0, 0): (1, 99)}}], None, int(time.time() * 1000))
            await a.choose(GAME, None)
            await a.choose(GAME, self.round)
        await b.until(lambda: [c[3] for c in b.sharer.active(GAME).boxes[shape("Holz")]["cells"]][:1] == [99])

    async def test_no_room_for_a_thing_keeps_the_chest_back(self):
        """Ohne das Ding wäre die Kiste für die anderen falsch. Ist wieder Platz, kommt sie ganz."""
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        await b.until(lambda: self.named(b))

        def room(_self, reserve=0):
            if not reserve:
                raise tk.k.Refused("full")
        with mock.patch.object(tk.k.Store, "room_left", room), self.assertLogs("koop", "WARNING"):
            self.read(a, "Holz", 1, 2)
            await a.until(lambda: a.sharer.info(GAME)["full"])
            self.assertEqual(await self.quiet(b), [{"Holz": ["Ding 1"]}])
            r = a.sharer.active(GAME)
            with mock.patch.dict(r.map, {2: 2}):            # jemand hatte dasselbe Ding schon hochgeladen
                self.assertFalse(r.full())
        with mock.patch.object(rounds, "RETRY_MS", -1):
            a.sharer.poke()
            await b.until(lambda: self.sees(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.assertFalse(a.sharer.info(GAME)["full"])

    async def test_already_open_when_switched_on(self):
        a = await self.hub("A")
        r = a.sharer.active(GAME)
        self.assertEqual((a.sharer.when(GAME, r.start - 5, r.start + 9), a.sharer.when(GAME, r.start + 5, r.start + 9)), (r.start - 5, r.start + 9))

    async def test_full_server_still_takes_changes(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1)
        await b.until(lambda: self.named(b))

        def room(_self, reserve=0):
            if not reserve:
                raise tk.k.Refused("full")
        with mock.patch.object(tk.k.Store, "room_left", room), self.assertLogs("koop", "WARNING"):
            self.read(a, "Neu", 1)
            await a.until(lambda: a.sharer.info(GAME)["full"])
            self.read(a, "Holz", 1, 1)
            await b.until(lambda: len(b.sharer.active(GAME).boxes[shape("Holz")]["cells"]) == 2)

    async def test_a_tap_meant_for_another_round_does_nothing(self):
        a = await self.hub("A", on=False)
        self.read(a, "Solo", 1, at=self.now)
        await self.switch(a)
        r = a.sharer.active(GAME)
        r.asks = [[2, 1]]
        for t, msg in (("keep_round_give", {"titles": ["Solo"]}), ("keep_round_world", {}), ("keep_round_rest", {}), ("keep_round_same", {"a": 2, "b": 1})):
            for rnd in ({}, {"round": "andere"}):
                self.assertFalse(await a.sharer.command(GAME, t, {**msg, **rnd}))
        self.assertEqual((r.given, r.sure, r.still, r.asks), ({}, {}, False, [[2, 1]]))

    async def test_new_round_shows_up_and_switching_works_offline(self):
        a = await self.hub("A")
        a.keep.refresh.reset_mock()
        await a.ask("create", name="Zweite", game="valheim")
        await a.until(lambda: a.sharer.info("valheim") and a.keep.refresh.called)
        with mock.patch.object(tk.K, "connect", side_effect=OSError):
            await a.ws.close()
            await a.until(lambda: a.sharer.info(GAME)["state"] == "off")
            self.assertTrue(await a.sharer.command(GAME, "keep_round", {"round": None}))
            self.assertTrue(await a.sharer.command(GAME, "keep_round", {"round": self.round}))
        await a.until(lambda: a.sharer.info(GAME)["state"] == "on")

    async def test_what_the_tablet_shows(self):
        a, b = await self.hub("A", on=False), await self.hub("B")
        self.assertEqual(a.sharer.info(GAME), {"rounds": [{"id": self.round, "name": "Unsere Welt"}], "active": None})
        self.assertIsNone(a.sharer.info("valheim"))
        await a.sharer.command(GAME, "keep_round", {"round": self.round})
        await a.until(lambda: a.sharer.info(GAME)["state"] == "on" and a.sharer.info(GAME)["with"] == ["B"])
        await a.sharer.command(GAME, "keep_round_rest", {"round": self.round})
        self.assertTrue(a.sharer.info(GAME)["still"])
        with self.assertLogs("koop", "WARNING"):
            await a.sharer.command(GAME, "keep_round", {"round": "fremd"})
        await a.sharer.command(GAME, "keep_round", {"round": None})
        await b.until(lambda: b.sharer.info(GAME)["with"] == [])
        await b.switch(on=False)
        self.assertIsNone(b.sharer.info(GAME))

    async def test_almost_the_same_is_asked_once(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: self.named(b))
        r = b.sharer.active(GAME)
        r.asks = [[2, 1], [2, 99]]
        ask = b.sharer.info(GAME)["asks"]
        self.assertEqual([(q["a"], q["b"], len(q["pics"])) for q in ask], [(2, 1, 2)])
        await b.sharer.command(GAME, "keep_round_same", {"round": self.round, "a": 2, "b": 1, "yes": True})
        await a.until(lambda: a.sharer.active(GAME).things[2]["same"] == 1)
        self.assertEqual(b.sharer.info(GAME)["asks"], [])
        for bad in ({"a": "x"}, {"a": 1, "b": True}, {}):
            await b.sharer.command(GAME, "keep_round_same", {**bad, "round": self.round})

    async def test_corrected_name_wins_everywhere(self):
        """Am Tablet berichtigt schlägt gelesen, bei beiden, und der Hub liest es nicht wieder um."""
        a, b = await self.hub("A"), await self.hub("B", order=(8, 7, 6, 5, 4, 3, 2))
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: self.named(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.assertTrue(a.chests.rename(GAME, 1, "Eiche"))
        await b.until(lambda: self.sees(b) == {"Holz": ["Ding 2", "Eiche"]})                     # B kennt Ding 1 nicht selbst
        for _ in range(3):
            a.chests.name(GAME, 1, "Ding 1")
        self.assertEqual(self.sees(a), {"Holz": ["Ding 2", "Eiche"]})
        thing = next(int(t) for i in b.chests.view(GAME)["all"] if i["name"] == "Eiche" for t in i["things"])
        self.assertLess(thing, 0)
        self.assertTrue(await b.sharer.rename(GAME, -thing, "Buche"))                            # nur aus der Runde bekannt: die eigene Stimme
        await b.until(lambda: any(i.get("unsure") for i in b.chests.view(GAME)["all"]))          # zwei von Hand, verschieden
        self.assertEqual(self.sees(a)["Holz"], ["Ding 2", "Eiche"])
        await self.switch(b, False)
        self.assertFalse(await b.sharer.rename(GAME, -thing, "Esche"))

    async def test_earlier_states_come_back(self):
        a, b = await self.hub("A"), await self.hub("B")
        self.read(a, "Holz", 1, 2)
        await b.until(lambda: self.named(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.read(b, "Holz", 3)
        await a.until(lambda: self.named(a) == {"Holz": ["Ding 3"]})
        box, ask = a.chests.view(GAME)["boxes"][0]["id"], {"round": self.round}
        past = await a.sharer.command(GAME, "keep_round_past", {**ask, "id": box})
        self.assertEqual([([i["name"] for i in p["items"]], p["by"]) for p in past["past"]], [(["Ding 1", "Ding 2"], "")])
        self.assertTrue(await a.sharer.command(GAME, "keep_round_back", {**ask, "id": box, "state": past["past"][0]["state"]}))
        await b.until(lambda: self.named(b) == {"Holz": ["Ding 1", "Ding 2"]})
        self.assertEqual(self.sees(a), self.sees(b))
        b.chests.drop(GAME, b.chests.view(GAME)["boxes"][0]["id"])                               # aus Versehen, für alle
        await a.until(lambda: not self.sees(a) and a.sharer.info(GAME)["gone"])
        gone = a.sharer.info(GAME)["gone"]
        self.assertEqual([(g["title"], g["by"]) for g in gone], [("Holz", "B")])
        self.assertTrue(await a.sharer.command(GAME, "keep_round_back", {**ask, "id": gone[0]["id"]}))
        await b.until(lambda: self.named(b) == {"Holz": ["Ding 1", "Ding 2"]})
        await a.until(lambda: self.sees(a) == self.sees(b) and not a.sharer.info(GAME)["gone"])
        self.assertFalse(await a.sharer.command(GAME, "keep_round_back", {**ask, "id": 999}))
        self.assertFalse(await a.sharer.command(GAME, "keep_round_back", {**ask, "id": gone[0]["id"]}))     # ein Tipp von vorhin: Es gibt sie wieder

    async def test_the_chosen_state_comes_back(self):
        """Umräumen: Stände nur Millisekunden auseinander."""
        a, b = await self.hub("A"), await self.hub("B")
        for things in ((1, 2, 3), (1, 2), (1,), (4,)):
            self.read(a, "Holz", *things)
            await b.until(lambda: self.named(b) == {"Holz": [f"Ding {n}" for n in things]})
        box, ask = b.chests.view(GAME)["boxes"][0]["id"], {"round": self.round}
        past = (await b.sharer.command(GAME, "keep_round_past", {**ask, "id": box}))["past"]
        self.assertEqual([len(p["items"]) for p in past], [1, 2, 3])
        self.assertTrue(await b.sharer.command(GAME, "keep_round_back", {**ask, "id": box, "state": past[2]["state"]}))
        await a.until(lambda: self.named(a) == {"Holz": ["Ding 1", "Ding 2", "Ding 3"]})

    async def test_places_on_the_map(self):
        """Teilen, ändern, zurücknehmen, auch ohne Netz. Die eigene steht nicht doppelt da."""
        a, b = await self.hub("A"), await self.hub("B")
        at = {"label": "", "text": "hinter dem\nWasserfall", "map": "/conan-exiles/maps/exiled-lands", "lng": -0.5, "lat": 0.25}
        b.keep.store_changed = a.keep.store_changed = b.keep.tell = mock.AsyncMock()
        b.sharer.pin(GAME, "n", 5, at)
        self.assertTrue(b.sharer.pinned(GAME, "n", 5))
        await a.until(lambda: a.sharer.places(GAME))
        p = a.sharer.places(GAME)[0]
        self.assertEqual(({k: p[k] for k in at}, p["who"], p["mine"]), (at, "B", False))
        await b.until(lambda: b.sharer.active(GAME).pins and not b.sharer.active(GAME).todo)
        self.assertEqual([(p["own"], p["mine"]) for p in b.sharer.places(GAME)], [("n5", True)])
        b.sharer.edited(GAME, {("n", 5): {**at, "text": "anders"}, ("n", 6): at})
        await a.until(lambda: [x["text"] for x in a.sharer.places(GAME)] == ["anders"])
        self.assertTrue(b.sharer.pin(GAME, "n", 5, None))
        await a.until(lambda: not a.sharer.places(GAME))
        b.sharer.pin(GAME, "m", 7, {**at, "label": "Eisen", "text": ""})
        await a.until(lambda: a.sharer.places(GAME))
        self.assertTrue(await a.sharer.command(GAME, "keep_round_unpin", {"round": self.round, "id": a.sharer.places(GAME)[0]["id"]}))      # A leitet die Runde
        await b.until(lambda: not b.sharer.pinned(GAME, "m", 7))
        b.sharer.active(GAME).todo["x" * 8] = {**at, "new": True, "map": "falsch"}
        b.sharer.poke()
        await b.until(lambda: b.keep.tell.await_count)                                              # der Server nahm es nicht an
        await b.until(lambda: not b.sharer.active(GAME).todo)

    async def test_taken_back_while_the_round_is_off(self):
        """Ausgeschaltet heißt nicht, dass es für die anderen stehen bleibt: Stelle und Rucksack verschwinden gleich. Auch nach einem Neustart."""
        a, b = await self.hub("A"), await self.hub("B")
        b.keep.store_changed = a.keep.store_changed = mock.AsyncMock()
        at = {"label": "Eisen", "text": "", "map": "/conan-exiles/maps/exiled-lands", "lng": -0.5, "lat": 0.25}
        for n in (1, 2):
            b.sharer.pin(GAME, "m", n, at)
        b.sharer.active(GAME).show_bag(True)
        self.bag(b, 1)
        await a.until(lambda: len(a.sharer.places(GAME)) == 2 and a.sharer.info(GAME)["bags"])
        await self.switch(b, False)
        await b.until(lambda: not b.sharer.at)
        self.assertIsNone(b.sharer.unpin(GAME, "m", 1))                                             # None: nicht in der eingeschalteten
        b.sharer.edited(GAME, {("m", 2): {**at, "label": "Kohle"}})
        b.chests.clear(GAME)                                                                        # andere Figur
        await a.until(lambda: len(a.sharer.places(GAME)) == 1 and not a.sharer.info(GAME)["bags"])
        self.assertEqual(a.sharer.places(GAME)[0]["label"], "Eisen")                                # geändert wird erst, wenn sie wieder an ist
        await self.switch(b)
        await a.until(lambda: [p["label"] for p in a.sharer.places(GAME)] == ["Kohle"])
        b.sharer.active(GAME).bag_sent = 0                                                          # die Antwort ging verloren
        self.bag(b, 2)
        await a.until(lambda: a.sharer.info(GAME)["bags"])
        b.sharer.active(GAME).bag_sent = 0
        await b.sharer.command(GAME, "keep_round_bag", {"round": self.round, "on": False})
        await a.until(lambda: not a.sharer.info(GAME)["bags"])

    async def test_bag_of_the_old_figure_is_not_sent_late(self):
        """„Alle leeren“, während die Kisten davor noch gesendet werden"""
        a, b = await self.hub("A"), await self.hub("B")
        await b.sharer.command(GAME, "keep_round_bag", {"round": self.round, "on": True})
        b.sharer.active(GAME).bag_out = False                                    # noch hat keiner einen von ihm
        ask = b.ask

        async def slow(t, *args, **kw):
            if t == "box":
                b.chests.clear(GAME)
            return await ask(t, *args, **kw)
        with mock.patch.object(b, "ask", slow):
            self.read(b, "Holz", 2)
            self.bag(b, 1)
            await a.until(lambda: self.named(a))
            await asyncio.sleep(0.3)
        self.assertEqual(a.sharer.active(GAME).bags, {})

    async def test_bag_stays_when_the_world_gets_doubtful_while_sending(self):
        a, b = await self.hub("A"), await self.hub("B")
        r = b.sharer.active(GAME)
        r.bag, r.bag_out = True, False
        ask = b.ask

        async def slow(t, *args, **kw):
            if t == "box":
                r.hold = True
                r.switch(False)                                                                     # „Nein, ich spiele allein“
            return await ask(t, *args, **kw)
        with mock.patch.object(b, "ask", slow):
            self.read(b, "Holz", 2)
            self.bag(b, 1)
            await a.until(lambda: self.sees(a))
            await asyncio.sleep(0.3)
        self.assertEqual(a.sharer.active(GAME).bags, {})

    async def test_refused_recall_waits(self):
        b = await self.hub("B")
        await b.until(lambda: b.sharer.active(GAME).can)
        r = b.sharer.active(GAME)
        await self.switch(b, False)
        await b.until(lambda: not b.sharer.at)
        r.todo, r.bag_out = {"x-m1": None, "x-m2": None}, True
        with mock.patch.object(b, "ask", mock.AsyncMock(side_effect=S.Refused("storage"))) as ask:
            for _ in range(3):
                await b.sharer.recall(r)
            self.assertEqual(ask.await_count, 3)                                                    # zwei Stellen und der Rucksack, danach Pause
            r.todo["x-m3"] = None
            await b.sharer.recall(r)
            self.assertEqual(ask.await_count, 4)                                                    # was neu dazukommt, wartet nicht mit
            r.pin("x-m4", {"map": "https://mapgenie.io/x/maps/y", "lng": float("nan"), "lat": 1, "label": "L", "text": ""})
        self.assertEqual(set(r.todo), {"x-m1", "x-m2", "x-m3"})
        b.sharer.turn()                                                                             # an den Runden geändert: gleich noch einmal
        await b.until(lambda: not r.todo and not r.bag_out)
        await self.switch(b, True)
        r, key = b.sharer.active(GAME), f"{b.sharer.active(GAME).tag}-m1"
        b.sharer.later = {(r.dir.name, key): 9e9, (r.dir.name, "x"): 9e9}
        b.sharer.pin(GAME, "m", 1, {"map": "https://mapgenie.io/x/maps/y", "lng": 1, "lat": 1, "label": "L", "text": ""})
        self.assertEqual(list(b.sharer.later), [(r.dir.name, "x")])                                 # wieder geteilt: Zurücknehmen gilt sofort

    async def test_who_leaves_takes_it_along(self):
        a, b = await self.hub("A"), await self.hub("B")
        b.keep.store_changed = a.keep.store_changed = mock.AsyncMock()
        b.sharer.pin(GAME, "m", 1, {"label": "Eisen", "text": "", "map": "/conan-exiles/maps/exiled-lands", "lng": -0.5, "lat": 0.25})
        b.sharer.active(GAME).show_bag(True)
        self.bag(b, 1)
        await a.until(lambda: a.sharer.places(GAME) and a.sharer.active(GAME).bags)
        await b.ask("leave", round=self.round)
        await b.ask("join", invite=self.invite)                                                     # gleich wieder da: An den Mitspielern ist nichts zu sehen
        await a.until(lambda: not a.sharer.places(GAME) and not a.sharer.active(GAME).bags)

    def bag(self, p, *things, at=None):
        cells = {(n, 0): (p.order.index(t) + 1, 5) for n, t in enumerate(things)}
        p.chests.take(GAME, [{"title": "Inventory", "own": True, "hidden": set(), "cells": cells}], None, at or int(time.time() * 1000))
        p.chests.open = None
        p.sharer.poke()

    async def test_same_backpack_counts_for_the_swap_once_it_was_open(self):
        a = await self.hub("A")
        r, at = a.sharer.active(GAME), int(time.time() * 1000)
        look = lambda hidden: a.chests.take(GAME, [{"title": "Inventory", "own": True, "hidden": hidden, "cells": {(0, 0): (a.order.index(1) + 1, 5)}}], None, at)
        look(set())
        r.bag_full = 0                                                                            # zuletzt vor dem Einschalten der Runde gelesen
        self.assertEqual((a.sharer.info(GAME)["seen"], a.sharer.trade(GAME, r, None, [])["people"][0]["ts"]), (False, None))
        self.assertFalse(look({(1, 0)}))                                                          # ein Platz ist verdeckt
        self.assertFalse(a.sharer.info(GAME)["seen"])
        self.assertTrue(look(set()))                                                              # derselbe Inhalt, trotzdem neu fürs Tablet
        self.assertTrue(a.sharer.info(GAME)["seen"] and a.sharer.trade(GAME, r, None, [])["people"][0]["ts"])
        self.assertFalse(look(set()))

    async def test_backpack_only_when_shown(self):
        a, b = await self.hub("A"), await self.hub("B", order=(3, 2, 1))
        bags = lambda p: {x["title"]: sorted(i["name"] for i in x["items"]) for x in p.sharer.info(GAME)["bags"]}
        self.bag(a, 1, 2)
        await asyncio.sleep(0.3)
        self.assertEqual(bags(b), {})
        r = a.sharer.active(GAME)
        r.bag, r.bag_full = True, 0                                                               # ein Platz war verdeckt: Darunter liegt vielleicht noch etwas aus einer anderen Welt
        a.sharer.poke()
        await asyncio.sleep(0.3)
        self.assertEqual(bags(b), {})
        self.bag(a, 1, 2)
        self.assertTrue(await a.sharer.command(GAME, "keep_round_bag", {"round": self.round, "on": True}))
        await b.until(lambda: bags(b) == {"A": ["Ding 1", "Ding 2"]})
        self.assertEqual((bags(a), self.sees(b)), ({}, {}))                                       # zählt nirgends mit
        self.bag(a, 7)
        await b.until(lambda: bags(b) == {"A": ["Ding 7"]})
        a.sharer.active(GAME).hold = True                                                         # vielleicht eine andere Welt
        self.bag(a, 4)
        await b.until(lambda: bags(b) == {})                                                      # auch der vorige stammt vielleicht von dort
        a.sharer.active(GAME).trust()
        self.bag(a, 4)
        await b.until(lambda: bags(b) == {"A": ["Ding 4"]})
        await a.sharer.command(GAME, "keep_round_bag", {"round": self.round, "on": False})
        await b.until(lambda: bags(b) == {})

    async def test_trade_plan(self):
        a, b = await self.hub("A"), await self.hub("B", order=(3, 2, 1))
        ask = {"round": self.round}
        await b.sharer.command(GAME, "keep_round_bag", {**ask, "on": True})
        self.bag(b, 1)
        await a.until(lambda: [i["name"] for x in a.sharer.info(GAME)["bags"] for i in x["items"]] == ["Ding 1"])
        m = await a.sharer.command(GAME, "keep_round_trade", ask)
        self.assertEqual([(p["name"], p["ts"] is None) for p in m["people"]], [("", True), ("B", False)])             # der eigene fehlt noch
        self.assertEqual((len(m["who"]), m["things"], m["steps"]), (1, [], []))
        self.bag(a, 1, 1, 1, 2)
        m = await a.sharer.command(GAME, "keep_round_trade", ask)
        self.assertEqual([(t["name"], t["n"]) for t in m["things"]], [("Ding 1", 20), ("Ding 2", 5)])
        m = await a.sharer.command(GAME, "keep_round_trade", {**ask, "who": m["who"], "things": [m["things"][0]["key"], "gibt es nicht", 5]})
        s, me = m["steps"][0], a.sharer.active(GAME).me
        out = s["give"] if s["a"] == me else s["take"]
        self.assertEqual((len(m["steps"]), {s["a"], s["b"]} == set(m["who"]), [(i["name"], i["n"]) for i in out]), (1, True, [("Ding 1", 5)]))
        self.assertEqual((await a.sharer.command(GAME, "keep_round_trade", {**ask, "who": [me], "things": [m["picked"][0]]}))["steps"], [])
        with a.chests.lock:
            a.chests.load(GAME)["things"][0]["name"] = "Dimg 1"                                   # selbst verlesen: dasselbe Ding bleibt eine Sorte
        m = await a.sharer.command(GAME, "keep_round_trade", ask)
        self.assertEqual([t["n"] for t in m["things"]], [20, 5])
        a.sharer.active(GAME).hold = True                                                         # vielleicht eine andere Welt
        self.assertIsNone((await a.sharer.command(GAME, "keep_round_trade", ask))["people"][0]["ts"])

    async def test_state_from_before_places_is_fetched_again(self):
        """Ein Hub, der Stellen und Rucksäcke noch nicht kannte, hat sie übergangen: Nach dem Update fehlen sie sonst für immer."""
        a = await self.hub("A")
        await a.until(lambda: a.sharer.active(GAME).rev >= 0)
        r = a.sharer.active(GAME)
        r.rev = 7
        r.save()
        f = r.dir / "stand.json"
        d = json.loads(f.read_text(encoding="utf-8"))
        self.assertEqual(rounds.Round(r.dir).rev, 7)
        for k in ("pins", "bags", "tag", "todo", "bag", "bag_sent"):
            del d[k]
        f.write_text(json.dumps(d), encoding="utf-8")
        self.assertEqual(rounds.Round(r.dir).rev, 0)

    async def test_offline_says_how_old_the_state_is(self):
        a = await self.hub("A")
        before = a.sharer.info(GAME)["heard"]
        await asyncio.sleep(0.01)
        a.sharer.gone()
        self.assertGreater(a.sharer.active(GAME).heard, before)

    async def test_left_round_is_forgotten(self):
        await self.hub("A")
        b = await self.hub("B")
        folder = b.sharer.active(GAME).dir
        self.assertTrue(folder.is_dir())
        await b.ask("leave", round=self.round)
        await b.until(lambda: not folder.exists())
        self.assertEqual(self.sees(b), {})

    async def test_server_from_a_backup_gets_everything_again(self):
        a = await self.hub("A")
        self.read(a, "Holz", 1)
        await a.until(lambda: self.store.one("SELECT COUNT(*) n FROM boxes")["n"])
        await self.quiet()
        with self.store:
            for t in ("boxes", "votes", "things"):
                self.store.db.execute(f"DELETE FROM {t}")
        self.server.epoch = "neu"
        await a.ws.close()
        await a.until(lambda: self.store.one("SELECT COUNT(*) n FROM boxes WHERE key = ?", shape("Holz"))["n"])
        self.assertEqual(self.sees(a), {"Holz": ["Ding 1"]})


if __name__ == "__main__":
    unittest.main()
