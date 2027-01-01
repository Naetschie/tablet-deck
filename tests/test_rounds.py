"""Stand einer Koop-Runde (bridge/rounds.py): ablegen, zuordnen, zusammenlegen."""
import base64
import json
import tempfile
import unittest
from pathlib import Path

from bridge import mapfollow, rounds as R
from bridge.storage import shape

LIBS = mapfollow.libs()


def box(title, cells, ts, i=1, **kw):
    return {"id": i, "title": title, "own": False, "ts": ts, "cells": cells, "mark": True, **kw}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name) / "runde" / "r1"
        self.r = R.Round(self.dir, lambda: 1000)              # jetzt = 1 000 000 ms
        self.r.start = 1                                       # eingeschaltet, bevor irgendetwas gelesen wurde

    def things(self, *ids, **same):
        for i in ids:
            self.r.things[i] = {"pic": f"runde-{i:016x}.jpg", "same": None}

    def put(self, *boxes):
        self.r.state(None, None, {"boxes": [{"key": k, "title": t, "cells": c, "age": age, "by": 7, "gone": gone} for k, t, c, age, gone in boxes]})


class Merging(Base):
    def test_newest_reading_wins_and_the_rest_stays_local(self):
        self.things(1, 2)
        self.r.map = {10: 1}
        self.put((shape("holz"), "Holz", [[0, 0, 1, 5], [1, 0, 2, 3]], 1000, False), (shape("alt"), "Alt", [[0, 0, 1, 9]], 900_000, False), (shape("erz"), "Erz", [[0, 0, 2, 1]], 5, False),
                 (shape("weg"), "Weg", [], 5, True), (shape("rest"), "Rest", [], 5, True))
        d = {"things": [{"id": 10, "name": "Wood"}], "boxes": [
            box("Holz", [[0, 0, 10, 1]], 500_000, 1), box("Alt", [[0, 0, 10, 2]], 500_000, 2), box("Weg", [[0, 0, 10, 2]], 500_000, 3),
            box("Rest", [[0, 0, 10, 2]], 999_999, 4),                              # nach dem Löschen wieder geöffnet
            {"id": 5, "title": "Holz", "own": True, "ts": 1, "cells": []}, {"id": 6, "title": "Erz", "own": False, "ts": 1, "cells": [], "loot": True}]}
        before = json.dumps(d)
        out = self.r.merged(json.loads(before), "en")
        got = {b["id"]: b for b in out["boxes"]}
        new = next(i for i in got if i < 0)
        self.assertEqual(sorted(got), [new, 1, 2, 4, 5, 6])
        self.assertEqual((got[1]["cells"], got[1]["ts"], got[1]["by"]), ([[0, 0, 10, 5], [1, 0, -2, 3]], 999_000, 7))
        self.assertEqual((got[2]["cells"], got[4]["cells"], got[new]["title"]), ([[0, 0, 10, 2]], [[0, 0, 10, 2]], "Erz"))
        self.assertEqual([t["id"] for t in out["things"]], [10, -2])
        self.assertEqual({b["id"] for b in self.r.merged(json.loads(before), "en")["boxes"]}, set(got))      # Nummern bleiben

    def test_merged_things_count_as_one(self):
        self.things(1, 2, 3)
        self.r.things[3]["same"] = 2
        self.r.things[2]["same"] = 1
        self.r.map = {10: 3}
        self.put(("a", "A", [[0, 0, 1, 1], [1, 0, 2, 1], [2, 0, 3, 1]], 0, False))
        self.assertEqual({c[2] for c in self.r.merged({"things": [{"id": 10, "name": "x"}], "boxes": []}, "en")["boxes"][0]["cells"]}, {10})

    def test_nonsense_from_the_server_is_dropped(self):
        self.things(1)
        self.r.state(None, None, {"boxes": [None, {}, {"key": "a"}, {"key": "b", "title": 5, "age": 1, "cells": [[0, 0, 1, 1], [0, 0, 99, 1], [-1, 0, 1, 1], [0, 0, 1, "x"], [0, 0, True, 1], [0]]},
                                            {"key": "c", "title": "C", "age": -1, "cells": []}], "votes": [5, {"thing": [], "player": 1, "name": "x"}, {"thing": True, "player": 1, "name": "x"}, {"thing": 1, "player": 1, "name": "\ud800"}, {"thing": 1, "player": 1, "name": ""}], "things": "x"})
        self.assertEqual((list(self.r.boxes), self.r.boxes["b"]["cells"], self.r.votes), (["b"], [[0, 0, 99, 1]], {}))       # 99 kommt vielleicht noch
        self.r.state(None, None, {"boxes": [{"key": f"k{i}", "title": "x", "age": 1, "cells": []} for i in range(500)]})
        self.assertEqual(len(self.r.boxes), R.MAX_BOXES)
        self.r.state(None, None, {"boxes": [{"key": "k7", "title": "x", "age": 9, "cells": [], "gone": True}, {"key": "neu", "title": "x", "age": 1, "cells": []}],
                                  "votes": [{"thing": 1, "player": p, "lang": "en", "name": "x"} for p in range(1, 500)]})
        self.assertEqual((len(self.r.boxes), "k7" in self.r.boxes, "neu" in self.r.boxes, len(self.r.votes[1])), (R.MAX_BOXES, False, True, R.MAX_VOTES))

    def test_two_own_boxes_with_one_name_count_once(self):
        self.things(1)
        self.put((shape("Holz"), "Holz", [[0, 0, 1, 5]], 1000, False))
        for ts, want in ((1, [[0, 0, -1, 5]]), (999_999, [[0, 0, 10, 1]])):
            d = self.r.merged({"things": [{"id": 10, "name": "x"}], "boxes": [box("Holz", [[0, 0, 10, 1]], ts, 1), box("Holz", [[0, 0, 10, 2]], 0, 2)]}, "en")
            self.assertEqual([b["cells"] for b in d["boxes"]][0 if ts > 1 else -1], want)
            self.assertEqual(len(d["boxes"]), 2 if ts > 1 else 1)

    def test_playing_alone_forgets_only_what_was_deleted_there(self):
        self.things(*range(1, 9))
        self.r.map = {i: i for i in range(1, 9)}
        self.put(*((k, k.title(), [[n, 0, i, 1] for n, i in enumerate((1, 2, 3))], 9000, False) for k in ("aa", "bb")))
        self.r.home = 994_500
        self.r.drops, self.r.given = {"früher": 994_000, "dort": 994_900}, {"oma": 994_000, "aa": 995_000, "bb": 995_001}
        self.r.save()
        self.r = type(self.r)(self.r.dir, self.r.clock)                 # auch nach einem Neustart
        self.assertEqual(self.r.unsent([box(t, [[n, 0, i, 1] for n, i in enumerate((6, 7, 8))], 995_000 + i, i) for i, t in enumerate(("Aa", "Bb"))] + [box("Oma", [[0, 0, 1, 1]], 994_000, 5)]), [])
        self.assertTrue(self.r.hold)
        self.r.switch(False)
        self.assertEqual((list(self.r.drops), list(self.r.given)), (["früher"], ["oma"]))

    def test_nothing_is_cleared_while_the_question_stands(self):
        """Ein Freund las beide unpassenden inzwischen selbst. Eine Kiste, die zufällig passt, gibt trotzdem nichts frei. „Ja“ gilt nicht ewig."""
        self.things(*range(1, 9))
        self.r.map = {i: i for i in range(1, 9)}
        cells = lambda *ids: [[n, 0, i, 1] for n, i in enumerate(ids)]  # noqa: E731
        self.put(*((k, k.title(), cells(1, 2, 3), 9000, False) for k in ("aa", "bb", "cc")))
        solo = [box("Aa", cells(6, 7, 8), 995_000), box("Bb", cells(5, 6, 7), 995_001, 2)]
        self.assertEqual(self.r.unsent(solo), [])
        self.r.drops = {"weg": 995_500}
        self.put(*((k, k.title(), cells(1, 2, 3), 1000, False) for k in ("aa", "bb")))
        self.assertEqual((self.r.unsent([*solo, box("Cc", cells(1, 2, 7), 996_000, 3)]), self.r.odd, self.r.hold, self.r.home), ([], {}, True, 0))
        self.r.switch(False)
        self.assertEqual((self.r.drops, self.r.given), ({}, {}))
        self.r.switch(True)
        self.r.sure = {"aa": self.r.now()}
        titles = lambda later: [b["title"] for b in self.r.unsent([box("Aa", cells(6, 7, 8), self.r.now() + later)])]  # noqa: E731
        self.assertEqual((titles(R.SURE_MS - 1), titles(R.SURE_MS + 1)), (["Aa"], []))

    def test_one_common_thing_proves_no_common_world(self):
        self.things(*range(1, 9))
        self.r.map = {i: i for i in range(1, 9)}
        self.put(("hoiz", "Holz", [[n, 0, i, 1] for n, i in enumerate((1, 2, 3))], 9000, False), ("erz", "Erz", [[n, 0, i, 1] for n, i in enumerate((1, 4, 5))], 9000, False))
        sent = lambda *boxes: ([b["title"] for b in self.r.unsent(boxes)], self.r.strange())  # noqa: E731
        holz = box("Holz", [[n, 0, i, 1] for n, i in enumerate((6, 7, 8))], 995_000)
        self.assertEqual(sent(holz), ([], ["Holz"]))
        self.assertEqual(sent(holz, box("Erz", [[n, 0, i, 1] for n, i in enumerate((1, 6, 7))], 996_000, 2)), (["Erz"], ["Holz"]))
        # Auch eine, die passt, gibt „Holz“ nicht frei: Vielleicht kam er eben erst aus der anderen Welt zurück
        erz = box("Erz", [[n, 0, i, 1] for n, i in enumerate((1, 4, 7))], 997_000, 2)
        self.assertEqual((sent(holz, erz), self.r.home), ((["Erz"], ["Holz"]), 0))
        self.r.trust()
        self.assertEqual(sent(holz, erz), ([], []))
        holz["ts"] = erz["ts"] = self.r.now() + 1
        self.assertEqual(sent(holz, erz), (["Holz", "Erz"], []))
        self.assertEqual(self.r.home, erz["ts"])

    def test_own_reading_coming_back_changes_nothing(self):
        self.things(1)
        self.r.map, self.r.me = {10: 1}, 7
        own = box("Holz", [[0, 0, 10, 5], [1, 0, 11, 2]], 999_000, twice=True)
        self.put((shape("Holz"), "Holz", [[0, 0, 1, 5]], 900, False))                     # durch den Weg 100 ms jünger
        self.assertEqual(self.r.merged({"things": [{"id": 10, "name": "x"}, {"id": 11, "name": "y"}], "boxes": [dict(own)]}, "en")["boxes"], [dict(own, all=True)])
        own["cells"].pop()
        self.r.boxes[shape("Holz")]["ts"] += 60_000                                          # ein anderer sah später hinein, gleicher Inhalt
        self.assertEqual(self.r.merged({"things": [{"id": 10, "name": "x"}, {"id": 11, "name": "y"}], "boxes": [dict(own)]}, "en")["boxes"], [dict(own, ts=1_059_100, by=7, all=True)])


class Names(Base):
    def vote(self, *votes):
        self.things(1)
        self.r.votes = {1: {p: {"lang": lang, "name": n, "hand": hand} for p, (lang, n, hand) in enumerate(votes, 1)}}
        return self.r.name(1, "en")

    def test_votes(self):
        for votes, want in (
                ((), ("", False, None)),
                ((("en", "Iron Bar", False), ("en", "Iron Bar", False), ("en", "Copper Bar", False)), ("Iron Bar", False, None)),
                ((("en", "Copper Bar", True), ("en", "Iron Bar", False), ("en", "Iron Bar", False)), ("Copper Bar", False, None)),           # von Hand
                ((("en", "Lron Bar", False), ("en", "Iron Bar", False), ("en", "Iron Bar", False), ("en", "Cloth", False), ("en", "Cloth", False)), ("Iron Bar", False, None)),
                ((("en", "Iron Bar", False), ("en", "Cloth", False)), ("Cloth", True, None)),                                                    # Gleichstand
                ((("de", "Eisenbarren", False),), ("Eisenbarren", False, "de")),
                ((("de", "Eisenbarren", False), ("de", "Eisenbarren", False), ("en", "Iron Bar", False)), ("Iron Bar", False, None)),
                ((("en", "Fireball I", False), ("en", "Fireball II", False), ("en", "Fireball II", False)), ("Fireball II", False, None))):
            with self.subTest(votes=votes):
                self.assertEqual(self.vote(*votes), want)

    def test_one_vote_per_player_after_merging(self):
        self.vote(("en", "Cloth", False), ("en", "Iron Bar", False))
        self.things(2)
        self.r.things[2]["same"] = 1
        self.r.votes[2] = {1: {"lang": "en", "name": "Cloth", "hand": False}}
        self.assertEqual(self.r.name(2, "en"), ("Cloth", True, None))
        self.r.votes[2][2] = {"lang": "en", "name": "Iron Bar", "hand": True}
        self.assertEqual(self.r.name(1, "en"), ("Iron Bar", False, None))

    def test_same_name_at_two_icons_counts_less(self):
        """Ein einzelner Spieler las „Cloth“ an zwei Symbolen: An einem ist es falsch. Der Name eines anderen gewinnt, von Hand gilt es überall."""
        self.things(1, 2)
        v = lambda name, hand=False: {"lang": "en", "name": name, "hand": hand}
        self.r.votes = {1: {1: v("Cloth")}, 2: {1: v("Cloth")}}
        self.assertEqual([self.r.name(t, "en") for t in (1, 2)], [("Cloth", True, None)] * 2)
        self.r.votes[2][2] = v("Iron Bar")
        self.assertEqual(self.r.name(2, "en"), ("Iron Bar", False, None))
        self.r.votes[1][1] = v("Cloth", True)
        self.assertEqual(self.r.name(1, "en"), ("Cloth", False, None))
        self.r.votes = {1: {1: v("Cloth")}, 2: {1: v("Cloth"), 2: v("Iron Bar", True)}}
        self.assertEqual(self.r.name(1, "en"), ("Cloth", False, None))                       # am anderen Symbol ist er überstimmt

    def test_own_correction_wins_here(self):
        self.vote(("en", "Ash", True), ("en", "Oak", True), ("en", "Ash", True))
        self.r.me = 2
        self.assertEqual(self.r.name(1, "en"), ("Oak", True, None))

    def test_corrected_by_another_replaces_only_what_was_read(self):
        self.vote(("en", "Iron Bar", True), ("en", "Cloth", False))
        self.r.map = {10: 1, 11: 1, 12: 1}
        d = self.r.merged({"things": [{"id": 10, "name": "Cloth"}, {"id": 11, "name": "Meins", "hand": True}, {"id": 12, "name": "Iron Bar II"}], "boxes": []}, "en")
        self.assertEqual([t["name"] for t in d["things"]], ["Iron Bar", "Meins", "Iron Bar II"])

    def test_former_players_do_not_count_and_own_names_stay(self):
        self.vote(("en", "Cloth", False), ("en", "Iron Bar", False), ("en", "Iron Bar", False))
        self.assertEqual(self.r.name(1, "en", {1: "en", 2: "de"})[0], "Cloth")
        self.r.map = {10: 1, 11: 1}
        d = self.r.merged({"things": [{"id": 10, "name": "Meins"}, {"id": 11, "name": ""}], "boxes": []}, "en")
        self.assertEqual([t["name"] for t in d["things"]], ["Meins", "Iron Bar"])


@unittest.skipUnless(LIBS, "OpenCV fehlt")
class Pictures(Base):
    def setUp(self):
        super().setUp()
        self.cv, self.np = LIBS
        rnd = self.np.random.default_rng(1)
        self.pic = [self.cv.resize(rnd.integers(0, 255, (6, 6, 3), self.np.uint8), (64, 64), interpolation=self.cv.INTER_CUBIC) for _ in range(6)]

    def jpg(self, pic, quality=92):
        return base64.b64encode(self.cv.imencode(".jpg", pic, [self.cv.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()).decode()

    def test_same_icons_find_each_other(self):
        self.r.state(self.cv, self.np, {"things": [{"id": i + 1, "icon": self.jpg(p, 60)} for i, p in enumerate(self.pic[:4])]})
        new, ask = self.r.match(self.cv, self.np, {10: self.pic[2], 11: self.pic[5], 12: self.pic[0]})
        self.assertEqual((self.r.map, new, ask), ({10: 3, 12: 1}, [11], []))
        self.assertEqual(self.r.match(self.cv, self.np, {10: self.pic[2]}), ([], []))         # schon bekannt
        self.assertEqual(self.r.map, {10: 3})                                                     # und was es nicht mehr gibt, ist vergessen

    def test_only_mutual_and_close_pairs(self):
        np = self.np
        self.assertEqual(R.pairs(np, np.array([[.05, .5], [.04, .5], [.9, .15], [.9, .3]])), ({1: 0}, [(2, 1)]))
        self.assertEqual(R.pairs(np, np.zeros((0, 3))), ({}, []))

    def test_bad_pictures(self):
        big = self.jpg(self.cv.resize(self.pic[0], (128, 64)))
        cut = base64.b64encode(base64.b64decode(self.jpg(self.pic[0]))[:40]).decode()
        self.r.state(self.cv, self.np, {"things": [{"id": i, "icon": x} for i, x in enumerate((big, cut, "?", None, "QUJD", "A" * 30_000), 1)]})
        self.assertEqual((self.r.things, self.dir.exists()), ({}, False))

        good = base64.b64decode(self.jpg(self.pic[0]))
        fake = b"\xff\xfe\x00\x0d\xff\xc0\x00\x11\x08" + bytes((0, 64, 0, 64, 3, 0))                # vorgetäuschte Maße in einem Kommentar
        huge = good.replace(bytes((8, 0, 64, 0, 64)), bytes((8, 23, 112, 23, 112)))
        self.assertEqual([R.is_icon(x) for x in (good, huge, good[:2] + fake + huge[2:], good[:2] + fake + good[2:], good[:200], b"")], [True, False, False, True, False, False])

    def test_like_a_merged_one_is_like_the_whole(self):
        self.r.state(self.cv, self.np, {"things": [{"id": 1, "icon": self.jpg(self.pic[0])}, {"id": 2, "icon": self.jpg(self.pic[1]), "same": 1}]})
        self.assertEqual((self.r.match(self.cv, self.np, {10: self.pic[1]}), self.r.map), (([], []), {10: 1}))

    def test_missing_picture_means_start_over(self):
        def fill():
            self.r.welcome(True)
            self.r.state(self.cv, self.np, {"things": [{"id": 1, "icon": self.jpg(self.pic[0])}]})
            self.assertTrue(self.r.ready(5, "e"))
        fill()
        f = self.dir / self.r.things[1]["pic"]
        for spoil in (lambda: f.write_bytes(b""), f.unlink):
            spoil()
            self.r = R.Round(self.dir)
            with self.assertLogs("koop", "WARNING"):
                self.assertIsNone(self.r.match(self.cv, self.np, {10: self.pic[0]}))
            self.assertEqual(self.r.rev, 0)
            fill()
            self.assertEqual((f.stat().st_size > 0, self.r.match(self.cv, self.np, {10: self.pic[0]})), (True, ([], [])))
        self.r.delete()
        fill()
        self.assertTrue(f.is_file())

    def test_change_during_the_sync_loses_nothing(self):
        """Ding 2 wird zusammengelegt, während die Kisten schon unterwegs sind: Der Server schickt es erst danach."""
        self.r.welcome(True)
        self.r.state(self.cv, self.np, {"things": [{"id": 1, "icon": self.jpg(self.pic[0])}]})
        self.r.state(self.cv, self.np, {"boxes": [{"key": "a", "title": "A", "age": 0, "cells": [[0, 0, 1, 1], [1, 0, 2, 4]]}], "votes": [{"thing": 2, "player": 1, "lang": "en", "name": "Wood"}]})
        self.assertEqual((self.r.boxes, self.r.things), ({}, {}))                                # noch nicht vollständig
        self.r.state(self.cv, self.np, {"things": [{"id": 2, "icon": self.jpg(self.pic[1]), "same": 1}]})
        self.r.ready(3, "e")
        d = self.r.merged({"things": [], "boxes": []}, "en")
        self.assertEqual((d["boxes"][0]["cells"], d["things"][0]["name"]), ([[0, 0, -1, 1], [1, 0, -1, 4]], "Wood"))

    def test_interrupted_new_start_keeps_the_old_state_on_disk(self):
        self.r.welcome(True)
        self.r.state(self.cv, self.np, {"things": [{"id": 1, "icon": self.jpg(self.pic[0])}], "boxes": [{"key": "a", "title": "A", "age": 5, "cells": [[0, 0, 1, 2]]}],
                                        "votes": [{"thing": 1, "player": 3, "lang": "de", "name": "Holz", "hand": True}]})
        self.r.ready(5, "e1")
        self.r.match(self.cv, self.np, {10: self.pic[0]})
        self.r.save()
        same = lambda a, b: self.assertEqual(*[[getattr(x, k) for k in ("rev", "epoch", "things", "boxes", "votes", "map")] for x in (a, b)])  # noqa: E731
        same(R.Round(self.dir), self.r)
        old, first = R.Round(self.dir), self.r.things[1]["pic"]
        self.r.welcome(True)
        self.r.state(self.cv, self.np, {"things": [{"id": 1, "icon": self.jpg(self.pic[1])}]})        # Abriss: ready kommt nicht
        same(R.Round(self.dir), old)
        same(self.r, old)                                     # und angezeigt wird auch noch der alte
        self.assertTrue((self.dir / first).is_file())
        self.r.ready(9, "e2")
        self.assertEqual([f.name for f in self.dir.glob("*.jpg")], [self.r.things[1]["pic"]])
        (self.dir / "stand.json").write_text('{"rev": 1}', encoding="utf-8")
        with self.assertLogs("koop", "WARNING"):
            self.assertEqual(R.Round(self.dir).rev, 0)
        self.r.delete()
        self.assertFalse(self.dir.exists())
