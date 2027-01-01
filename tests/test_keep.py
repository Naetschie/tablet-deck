"""Gemerktes: Ablage, Nachrichten der Tablet-Seite, Timer und das Fenster am PC (bridge/keep.py, bridge/snip.py)."""
import asyncio
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import keep as k
from bridge.macros import Macros
from bridge.saves import Saves

try:
    import bridge.__main__ as hub
    from bridge import snip
except (ImportError, AttributeError):       # nicht Windows
    hub = snip = None


MAP = "https://mapgenie.io/spiel/maps/a"


class FakeWs:
    def __init__(self):
        self.sent = []

    async def send(self, data):
        self.sent.append(json.loads(data))


class Base(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.ctl = []                                    # an die Launcher geschickt: (Gerät, Nachricht)

        async def ctl_keep(msg, dev=False):
            self.ctl.append((dev, msg))
        self.bridge = SimpleNamespace(
            cfg={}, game="spiel", ctl_device={}, device_of=lambda ws: "tab", ctl_keep=ctl_keep,
            mapfollow=SimpleNamespace(last=None, installed=lambda: True, teachable=lambda gid: False, again=lambda gid: False, here=lambda gid: True, near=lambda at: 0.5 if at["lng"] < 2 else None),
            profiles=SimpleNamespace(game=lambda g: g != "weg" and {"id": g, "maps": [{"name": "A", "url": MAP}]}, summary=lambda g: {"name": g.title(), "panels": []}),
            macro_store=Macros(self.dir / "makros.json"), saves=Saves(self.dir / "orte.json", self.dir / "sicherungen", 0))
        self.keep = k.Keep(self.bridge, self.dir)
        self.jobs, self.ws = [], FakeWs()

        async def order(job):
            self.jobs.append(job)

        async def start():
            pass
        self.keep.order, self.keep.start, self.keep.read = order, start, None

    async def send(self, t, **more):
        await self.keep.on_message(self.ws, {"t": t, **more})

    async def shot(self, share=(0.1, 0.1, 0.5, 0.5), **more):
        """Auftrag vom Tablet, Bild und Meldung wie von bridge/snip.py."""
        await self.send("keep_shot", **more)
        job = self.jobs[-1]
        out = Path(job["out"])
        while out.exists():                               # zwei Bilder in derselben Millisekunde
            out = out.with_name(out.stem[:-3] + f"{int(out.stem[-3:]) + 1:03d}.jpg")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(b"jpg")
        await self.keep.event({"ev": "shot", "ref": job["ref"], "file": out.name, "size": [10, 10], "share": list(share)})
        return out.name


class Shots(Base):
    async def test_frame_is_remembered_per_game(self):
        await self.shot()
        self.assertIsNone(self.jobs[0]["share"])
        await self.shot()
        self.assertEqual(self.jobs[1]["share"], [0.1, 0.1, 0.5, 0.5])
        self.bridge.game = "anderes"
        await self.send("keep_shot")
        self.assertIsNone(self.jobs[2]["share"])
        self.assertIn("anderes", Path(self.jobs[2]["out"]).parts)

    async def test_pages_belong_to_one_entry(self):
        a = await self.shot()
        nid = self.keep.load("spiel")["items"][0]["id"]
        b = await self.shot(id=nid)
        c = await self.shot()
        self.assertEqual([i["files"] for i in self.keep.load("spiel")["items"]], [[a, b], [c]])

    async def test_done_then_delete(self):
        name = await self.shot()
        nid = self.keep.load("spiel")["items"][0]["id"]
        await self.send("keep_del", kind="item", id=nid)       # nur Erledigtes lässt sich löschen
        self.assertTrue((self.dir / "spiel" / name).exists())
        await self.send("keep_done", kind="item", id=nid, on=True)
        self.assertTrue(self.keep.load("spiel")["items"][0]["done"])
        await self.send("keep_del", kind="item", id=nid)
        self.assertEqual(self.keep.load("spiel")["items"], [])
        self.assertFalse((self.dir / "spiel" / name).exists())

    async def test_pictures_without_entry_are_shown(self):
        (self.dir / "spiel").mkdir()
        (self.dir / "spiel" / "20261228-145103.jpg").write_bytes(b"x")
        (self.dir / "spiel" / "fremd.jpg").write_bytes(b"x")
        self.assertEqual([i["files"] for i in self.keep.load("spiel")["items"]], [["20261228-145103.jpg"]])

    def test_time_from_the_name(self):
        old, new = k.made("20261228-145103.jpg"), k.made("20261228-145103-007.jpg")
        self.assertEqual((new - old, time.localtime(old / 1000)[:5]), (7, (2026, 12, 28, 14, 51)))

    def test_shared_with_the_round(self):
        """Erledigt: für alle weg. Zurückgenommen wird es nur in der Runde wieder geteilt, in der es geteilt war."""
        at, share, rid = {"url": MAP, "lng": 1.5, "lat": 2.5}, mock.Mock(), SimpleNamespace(dir=SimpleNamespace(name="eins"))
        share.unpin.return_value, share.active.return_value, share.places.return_value = "eins", rid, []
        self.keep.chests.share = share
        d = self.keep.load("spiel")
        d["notes"] = [{"id": 5, "text": "5\u00a0m\tlinks\u200d", "ts": 1, "at": at}, {"id": 6, "text": "\u200d", "ts": 1, "at": at}, {"id": 7, "text": "ohne Ort", "ts": 1}]
        self.keep.save("spiel", d)
        said = share.edited.call_args[0][1]
        self.assertEqual((said["n", 5]["text"], said["n", 6], said["n", 7]), ("5 m links", None, None))      # so nimmt es der Server an
        for name, n in (("zwei", 0), ("eins", 1)):
            rid.dir.name = "eins"
            self.keep.change("spiel", "notes", 5, False, True)
            self.assertEqual(self.keep.load("spiel")["notes"][0]["shared"], "eins")
            rid.dir.name = name
            self.keep.change("spiel", "notes", 5, False, False)
            self.assertEqual((share.pin.call_count, "shared" in self.keep.load("spiel")["notes"][0]), (n, False))
        p = {"id": "x-n5", "own": "n5", "map": "/spiel/maps/a", "label": "", "text": "a", "lng": 1, "lat": 2}
        share.places.return_value = [p, {**p, "id": "x-n9", "own": "n9"}, {**p, "id": "y-n5", "own": ""}]
        self.assertEqual([f["id"] for f in self.keep.friends("spiel")], ["x-n9", "y-n5"])            # die eigene steht schon in der Liste, außer sie fehlt dort

    async def test_place_on_the_map(self):
        at = {"url": "https://mapgenie.io/spiel/maps/a", "lng": 1.5, "lat": 2.5}
        self.bridge.mapfollow.last = (time.monotonic(), {"t": "map_pos", "game": "spiel", "dir": 3, **at})
        await self.shot()
        self.bridge.mapfollow.last = (time.monotonic() - k.PLACE_S - 1, {"game": "spiel", **at})     # zu lange her
        await self.shot()
        items = self.keep.load("spiel")["items"]
        self.assertEqual([i.get("at") for i in items], [at, None])
        self.bridge.mapfollow.last = (time.monotonic(), {"game": "spiel", "view": True, **at})       # nur der Ausschnitt bekannt
        self.assertEqual(self.keep.place("spiel"), {**at, "view": True})
        self.ctl.clear()
        for i in items:
            await self.send("keep_map", id=i["id"])
        self.assertEqual(self.ctl, [("tab", {"t": "map_go", "game": "spiel", **at})])

    def test_only_own_pictures_are_served(self):
        (self.dir / "spiel").mkdir()
        (self.dir / "spiel" / "20261228-145103-007.jpg").write_bytes(b"x")
        (self.dir / "20261228-145103.jpg").write_bytes(b"x")
        self.assertEqual(self.keep.image("/gemerkt/spiel/20261228-145103-007.jpg"), b"x")
        for p in ("/gemerkt/spiel/liste.json", "/gemerkt/../20261228-145103.jpg", "/gemerkt/spiel/../20261228-145103.jpg",
                  "/gemerkt/20261228-145103.jpg", "/gemerkt/spiel/20261228-145103.jpg"):
            self.assertIsNone(self.keep.image(p), p)


class Titles(Base):
    async def test_new_and_old_pictures_get_a_title_once(self):
        asked = []
        a = await self.shot()                            # noch ohne Texterkennung

        def read(paths):
            asked.append([p.name for p in paths])
            return [[{"t": "Chromanin", "y": 0, "h": 0.03}] if p.name == a else [] for p in paths]
        self.keep.read = read
        b = await self.shot()
        await self.keep.naming
        self.assertEqual({i["files"][0]: i["title"] for i in self.keep.msg()["items"]}, {a: "Chromanin", b: ""})
        self.keep.name_later("spiel")
        await self.keep.naming
        self.assertEqual(asked, [[a, b]])                # auch das leere Ergebnis gilt

    async def test_without_recognition_everything_still_works(self):
        def read(paths):
            raise k.ocr.Unavailable("x")
        self.keep.read = read
        with self.assertLogs("merken", "WARNING"):
            await self.shot()
            await self.keep.naming
        await self.shot()
        self.assertEqual((self.keep.read, len(self.keep.msg()["items"])), (None, 2))

    async def test_unreadable_picture_is_tried_again_later(self):
        asked = []

        def read(paths):
            asked.append(len(paths))
            if len(asked) == 1:
                raise k.ocr.Failed("belegt")
            return [None for p in paths] if len(asked) == 2 else [[{"t": "Buch", "y": 0, "h": 0.03}] for p in paths]
        self.keep.read = read
        with self.assertLogs("merken", "WARNING"):
            await self.shot()
            await self.keep.naming
        for want in (None, "Buch"):
            self.keep.name_later("spiel")
            await self.keep.naming
            self.assertEqual(self.keep.msg()["items"][0].get("title"), want)
        self.assertEqual(asked, [1, 1, 1])

    async def test_unreadable_picture_is_given_up_after_three_times(self):
        asked = []
        self.keep.read = lambda paths: asked.append(1) or [None for p in paths]
        await self.shot()
        for _ in range(5):
            self.keep.name_later("spiel")
            await self.keep.naming
        self.assertEqual(len(asked), 3)

    async def test_second_game_is_not_forgotten(self):
        self.keep.read = lambda paths: [[{"t": "Buch", "y": 0, "h": 0.03}] for p in paths]
        for gid in ("a", "b"):
            (self.dir / gid).mkdir()
            (self.dir / gid / "20261228-120000-000.jpg").write_bytes(b"jpg")
            self.keep.name_later(gid)
        await self.keep.naming
        self.assertEqual([self.keep.load(g)["items"][0]["title"] for g in ("a", "b")], ["Buch", "Buch"])

    def test_answers_of_the_reader(self):
        k.ocr.close()                                    # wartet noch ein echter Prozess, bekäme er den Auftrag
        self.addCleanup(k.ocr.close)
        for code, out, want in ((0, '{"lines":null}\n{"lines":[]}\n', [None, []]), (0, '{"lines":[]}\n', k.ocr.Failed),
                                (1, "", k.ocr.Failed), (3, "", k.ocr.Unavailable), (0, "x\ny\n", k.ocr.Failed)):
            with self.subTest(code=code, out=out), mock.patch.object(k.ocr, "COMMAND", [sys.executable, "-c", f"input(); print(end={out!r}); raise SystemExit({code})"]):
                if isinstance(want, list):
                    self.assertEqual(k.ocr.read(["a", "b"]), want)
                else:
                    self.assertRaises(want, k.ocr.read, ["a", "b"])

    def test_title_line(self):
        def lines(*rows):
            return [{"t": t, "y": 0, "h": h} for t, h in rows]
        for rows, want in (((("Elementare  Arcanei", 0.026), ("Einordnung der Magie", 0.028)), "Elementare Arcanei"),
                           ((("Neues Lager", 0.026), ("DAS BANDITENLAGER", 0.04), ("Ich soll", 0.026), ("finden", 0.026)), "DAS BANDITENLAGER"),
                           ((("1/4", 0.03), ("< >", 0.03), ("Buch der Kreise", 0.03)), "Buch der Kreise"), ((("12", 0.1),), ""), ((), ""),
                           ((("Neues Lager", 0.026), ("DAS BANDITENLAGER", 0.04)), "DAS BANDITENLAGER")):
            self.assertEqual(k.ocr.title(lines(*rows)), want)
        long = k.ocr.title(lines(("Wort " * 30, 0.03)))
        self.assertTrue(long.endswith("…") and len(long) <= k.ocr.MAX_TITLE)

    def test_missing_program_is_reported(self):
        k.ocr.close()
        with mock.patch.object(k.ocr, "COMMAND", ["gibt-es-nicht.exe"]), self.assertRaises(k.ocr.Unavailable):
            k.ocr.read([self.dir / "a.jpg"])


class Map(Base):
    AT = {"url": MAP, "lng": 1.5, "lat": 2.5}

    async def note(self, text):
        await self.send("keep_note")
        await self.keep.event({"ev": "note", "ref": self.jobs[-1]["ref"], "text": text})
        return max(n["id"] for n in self.keep.load("spiel")["notes"])

    async def test_place_by_tap_and_numbers(self):
        a, b, c = [await self.note(t) for t in "abc"]
        await self.send("keep_place", kind="note", id=b, at=self.AT)
        await self.send("keep_place", kind="note", id=c, at={**self.AT, "lng": 9})
        n = {x["text"]: (x.get("n"), x.get("near")) for x in self.keep.msg()["notes"]}
        self.assertEqual(n, {"a": (None, None), "b": (1, 0.5), "c": (2, None)})
        pins = self.keep.pins()["pins"]
        self.assertEqual(pins[0], {"id": f"n{b}", "path": "/spiel/maps/a", "lng": 1.5, "lat": 2.5, "n": 1})
        self.assertNotIn("text", json.dumps(pins))           # die Kartenseite ist fremd
        await self.send("keep_done", kind="note", id=b, on=True)
        self.assertEqual([p["n"] for p in self.keep.pins()["pins"]], [2])       # c behält seine Nummer
        await self.send("keep_place", kind="note", id=a, at=self.AT)
        await self.send("keep_done", kind="note", id=b, on=False)               # zurückgeholt: dieselbe Nummer
        self.assertEqual({x["text"]: x["n"] for x in self.keep.load("spiel")["notes"]}, {"a": 3, "b": 1, "c": 2})
        await self.send("keep_done", kind="note", id=c, on=True)
        self.assertNotIn("n", next(x for x in self.keep.msg()["notes"] if x["id"] == c))
        await self.send("keep_done", kind="note", id=a, on=True)
        d = await self.note("d")
        await self.send("keep_place", kind="note", id=d, at=self.AT)            # bekommt die 2
        await self.send("keep_done", kind="note", id=c, on=False)               # hatte die 2, d behält sie
        self.assertEqual({x["text"]: x["n"] for x in self.keep.msg()["notes"] if not x["done"]}, {"b": 1, "c": 3, "d": 2})

    async def test_too_many_marks_are_reported(self):
        with mock.patch.object(k, "MAX_MARKS", 1):
            self.assertTrue(self.keep.add_mark("spiel", self.AT, "Eisen"))
            self.keep.subs.add(self.ws)
            for send in (self.send("keep_mark", at=self.AT, label="Harz"),
                         self.keep.event({"ev": "note", "ref": {"gid": "spiel", "mark": self.AT}, "text": "Harz"})):
                self.ws.sent.clear()
                await send
                self.assertIn({"t": "keep_info", "why": "marks_full"}, self.ws.sent)
        self.assertEqual(len(self.keep.load("spiel")["marks"]), 1)

    async def test_mark_colors_stay(self):
        for label in ("Eisen", "Harz", "Eisen", "Salz"):
            await self.send("keep_mark", label=label, at=self.AT)
        d = self.keep.load("spiel")
        by = {m["label"]: m["color"] for m in d["marks"]}
        self.assertEqual(([m["color"] for m in d["marks"]][0::2], len(set(by.values()))), ([by["Eisen"]] * 2, 3))
        await self.send("keep_del", kind="mark", id=d["marks"][1]["id"])        # „Harz“ weg: die anderen bleiben, wie sie sind
        await self.send("keep_mark", label="Lehm", at=self.AT)
        now = {m["label"]: m["color"] for m in self.keep.load("spiel")["marks"]}
        self.assertEqual((now["Eisen"], now["Salz"], now["Lehm"]), (by["Eisen"], by["Salz"], by["Harz"]))
        self.assertEqual({p["label"]: p["color"] for p in self.keep.pins()["pins"]}, now)
        d["marks"][0]["color"] = "url(x)"                                       # geht an eine fremde Seite: nur bekannte Farben
        self.keep.save("spiel", d)
        self.assertTrue(all(m["color"] in k.themes.MARKS for m in self.keep.load("spiel")["marks"]))

    async def test_old_position_does_not_sort(self):
        nid = await self.note("a")
        await self.send("keep_place", kind="note", id=nid, at=self.AT)
        self.bridge.mapfollow.here = lambda gid: False
        m = self.keep.msg()
        self.assertEqual((m["here"], m["notes"][0]["near"], m["notes"][0]["n"]), (False, None, 1))

    async def test_marks(self):
        for label in ("Eisen", " Eisen ", "Harz", "", "x" * 60):
            await self.send("keep_mark", label=label, at=self.AT)
        d = self.keep.load("spiel")
        self.assertEqual([m["label"] for m in d["marks"]], ["Eisen", "Eisen", "Harz", "x" * k.MAX_LABEL])
        await self.send("keep_hide", label="Eisen", on=True)
        self.assertEqual([p["label"] for p in self.keep.pins()["pins"]], ["Harz", "x" * k.MAX_LABEL])
        await self.send("keep_mark", label="Eisen", at=self.AT)       # neu gesetzt: wieder sichtbar
        self.assertEqual(self.keep.load("spiel")["hide"], [])
        await self.send("keep_done", kind="mark", id=d["marks"][0]["id"], on=True)      # nur löschen, nicht abhaken
        await self.send("keep_del", kind="mark", id=d["marks"][2]["id"])
        self.assertNotIn("Harz", [m["label"] for m in self.keep.load("spiel")["marks"]])
        self.assertFalse(any("done" in m for m in self.keep.load("spiel")["marks"]))

    async def test_mark_with_own_name(self):
        await self.send("keep_note", mark=self.AT)
        job = self.jobs[-1]
        self.assertEqual((job["max"], job["ref"]["mark"]), (k.MAX_LABEL, self.AT))
        k.save_draft(self.dir, job["ref"], "Höhle")          # Hub endet beim Tippen
        self.keep.drafts()
        d = self.keep.load("spiel")
        self.assertEqual(([m["label"] for m in d["marks"]], d["notes"]), (["Höhle"], []))

    async def test_foreign_places_are_refused(self):
        for at in (None, [], {}, {**self.AT, "url": "https://mapgenie.io/anderes/maps/a"}, {**self.AT, "url": "https://example.org/"},
                   {**self.AT, "lng": "1"}, {**self.AT, "lng": True}, {**self.AT, "lat": 90}, {**self.AT, "lat": float("nan")},
                   {**self.AT, "lng": float("inf")}, {**self.AT, "lng": 1000}):
            await self.send("keep_mark", label="x", at=at)
            await self.send("keep_note", mark=at)
        self.assertEqual((self.keep.load("spiel")["marks"], self.jobs), ([], []))

    async def test_box_and_taps_stay_on_the_device(self):
        other = FakeWs()
        self.bridge.device_of = lambda ws: "handy" if ws is other else "tab"
        await self.send("keep_map_box", box=[0, 0.1, 0.7, 0.8], set=True)
        self.assertEqual(self.ctl, [("tab", {"t": "panel_map", "game": "spiel", "box": [0, 0.1, 0.7, 0.8], "pop": None, "set": True, "mark": False})])
        await self.send("keep_map_box", box=[0, 0, 1, 1], pop=[0.1, 0.5, 0.4, 0.4])
        self.assertEqual(self.ctl[-1][1]["pop"], [0.1, 0.5, 0.4, 0.4])
        for mark, want in ((True, True), (False, False), ("x", False), (1, False)):         # Fadenkreuz auf der Karte
            await self.send("keep_map_box", box=[0, 0, 1, 1], mark=mark)
            self.assertIs(self.ctl[-1][1]["mark"], want)
        await self.send("keep_map_box", box=[0, 0, 1, 1], pop=[0.1, 0.5, 4, 0.4])
        self.assertIsNone(self.ctl[-1][1]["pop"])
        await self.keep.on_message(other, {"t": "keep_map_box", "box": [0, 0, 1, 1]})
        await self.send("keep_mark", label="Eisen", at=self.AT)
        pin = self.keep.pins()["pins"][0]["id"]
        await self.keep.picked("tab", {"id": pin, "url": MAP})
        await self.keep.picked("tab", {**self.AT, "t": "map_pick"})
        await self.keep.picked("tab", {"id": "m1"})          # gibt es nicht
        self.assertEqual(self.ws.sent, [{"t": "keep_pick", "key": pin}, {"t": "keep_spot", "game": "spiel", "at": self.AT}])
        self.assertEqual(other.sent, [])

    async def test_map_goes_when_the_page_goes(self):
        for bad in ([0, 0, 1], [0, 0, 2, 1], "x", None, [0, 0, True, 1]):
            await self.send("keep_map_box", box=bad)
            self.assertIsNone(self.ctl[-1][1]["box"], bad)
        await self.send("keep_map_box", box=[0, 0, 1, 1])
        again = FakeWs()
        await self.keep.on_message(again, {"t": "keep_map_box", "box": [0, 0, 1, 1]})
        self.ctl.clear()
        await self.keep.gone(self.ws)                        # Seite neu geladen: die neue war schneller
        self.assertEqual(self.ctl, [])
        await self.keep.gone(again)
        self.assertEqual([(d, m["box"]) for d, m in self.ctl], [("tab", None)])


class Notes(Base):
    async def test_write_and_edit(self):
        await self.send("keep_note")
        await self.keep.event({"ev": "note", "ref": self.jobs[0]["ref"], "text": "Hebel: links\nrechts"})
        n = self.keep.load("spiel")["notes"][0]
        await self.send("keep_note", id=n["id"])
        self.assertEqual(self.jobs[1]["text"], "Hebel: links\nrechts")
        await self.keep.event({"ev": "note", "ref": self.jobs[1]["ref"], "text": "neu"})
        await self.keep.event({"ev": "note", "ref": self.jobs[1]["ref"], "text": "  "})              # leer ändert nichts
        self.assertEqual([x["text"] for x in self.keep.load("spiel")["notes"]], ["neu"])

    async def test_game_change_while_writing(self):
        await self.send("keep_note")
        self.bridge.game = "anderes"
        await self.keep.event({"ev": "note", "ref": self.jobs[0]["ref"], "text": "gehört zu spiel"})
        self.assertEqual((len(self.keep.load("spiel")["notes"]), len(self.keep.load("anderes")["notes"])), (1, 0))

    async def test_last_game_stays_visible(self):
        self.bridge.game = None
        self.assertEqual(self.keep.msg()["game"], k.FREE)
        self.keep.played("spiel")
        self.assertEqual(k.Keep(self.bridge, self.dir).msg()["game"], "spiel")       # auch nach einem Neustart
        for bad in ("weg", "../spiel", ""):
            self.keep.played(bad)
            self.assertEqual(self.keep.msg()["game"], k.FREE, bad)

    async def test_broken_list_is_put_aside(self):
        (self.dir / "spiel").mkdir()
        (self.dir / "spiel" / "liste.json").write_text('{"notes": [', encoding="utf-8")
        with self.assertLogs("merken", "ERROR"):
            self.assertEqual(self.keep.load("spiel")["notes"], [])
        self.assertEqual(len(list((self.dir / "spiel").glob("liste-kaputt-*.json"))), 1)

    async def test_nonsense_is_ignored(self):
        for m in ({"t": "keep_done"}, {"t": "keep_del", "kind": "x", "id": 1}, {"t": "keep_done", "kind": "note", "id": []},
                  {"t": "keep_done", "kind": []},
                  {"t": "keep_map", "id": None}, {"t": "keep_timer", "min": "5"}, {"t": "keep_timer", "min": True},
                  {"t": "keep_timer", "min": -1}, {"t": "keep_was"},
                  {"t": "keep_mark"}, {"t": "keep_place", "kind": [], "id": 1}, {"t": "keep_hide", "label": 3}):
            await self.keep.on_message(self.ws, m)
        self.assertEqual((self.jobs, self.keep.timer), ([], None))


class Robust(Base):
    async def test_wrong_structure_is_put_aside(self):
        (self.dir / "spiel").mkdir()
        for bad in ('[]', '{"items": [{"id": "a"}]}', '{"items": [{"id": "a", "files": [1]}]}', '{"notes": [{"id": 1}]}', '{"notes": 3}',
                    '{"marks": [{"id": 1, "label": "a"}]}', '{"hide": [1]}'):
            (self.dir / "spiel" / "liste.json").write_text(bad, encoding="utf-8")
            with self.assertLogs("merken", "ERROR"):
                self.assertEqual(self.keep.load("spiel")["notes"], [], bad)

    async def test_note_survives_a_failed_save(self):
        ev = {"ev": "note", "ref": {"gid": "spiel"}, "text": "Hebel links"}
        with mock.patch.object(k.os, "replace", side_effect=PermissionError), self.assertRaises(OSError):
            await self.keep.event(ev)
        self.assertEqual(self.keep.load("spiel")["notes"], [])
        await self.send("keep_sub")                          # beim nächsten Öffnen nachgeholt
        self.assertEqual([n["text"] for n in self.ws.sent[-1]["notes"]], ["Hebel links"])
        self.assertEqual(list(self.dir.glob("entwurf-*")), [])

    async def test_draft_never_overwrites_a_newer_text(self):
        notes = lambda: sorted(n["text"] for n in self.keep.load("spiel")["notes"])
        await self.keep.event({"ev": "note", "ref": {"gid": "spiel"}, "text": "v1"})
        nid = self.keep.load("spiel")["notes"][0]["id"]
        await self.send("keep_note", id=nid)
        ref = self.jobs[-1]["ref"]
        k.save_draft(self.dir, ref, "v2")
        await self.send("keep_note", id=nid)                 # nachgeholt, bevor das Feld aufgeht
        self.assertEqual((self.jobs[-1]["text"], notes()), ("v2", ["v2"]))
        await self.keep.event({"ev": "note", "ref": self.jobs[-1]["ref"], "text": "v3"})
        k.save_draft(self.dir, ref, "alt")                   # Stand von v1, inzwischen überholt
        await self.send("keep_sub")
        self.assertEqual(notes(), ["alt", "v3"])

    async def test_long_draft_is_split_not_cut(self):
        k.save_draft(self.dir, {"gid": "spiel"}, "a" * k.MAX_TEXT + "b" * 10)
        self.keep.drafts()
        n = self.keep.load("spiel")["notes"]
        self.assertEqual(([len(x["text"]) for x in n], len({x["id"] for x in n})), ([k.MAX_TEXT, 10], 2))

    async def test_draft_that_cannot_be_deleted_is_used_once(self):
        k.save_draft(self.dir, {"gid": "spiel"}, "einmal")
        with mock.patch.object(k.Path, "unlink", side_effect=PermissionError):
            self.keep.drafts()
            self.keep.drafts()
        self.assertEqual(len(self.keep.load("spiel")["notes"]), 1)

    async def test_close_lets_the_window_finish(self):
        out = self.dir / "fertig"
        code = f"import sys, time; sys.stdin.read(); time.sleep(.3); open({str(out)!r}, 'w').close()"
        self.keep.proc = await asyncio.create_subprocess_exec(sys.executable, "-c", code, stdin=asyncio.subprocess.PIPE,
                                                             stdout=asyncio.subprocess.PIPE)
        self.keep.listener = asyncio.ensure_future(self.keep.listen(self.keep.proc))
        await asyncio.sleep(0)
        with self.assertNoLogs("merken"):
            await self.keep.close()
        self.assertTrue(out.exists())

    async def test_unreadable_draft_stays(self):
        (self.dir / "entwurf-1.json").write_text("{", encoding="utf-8")
        with self.assertLogs("merken", "WARNING"):
            await self.send("keep_sub")
        self.assertTrue((self.dir / "entwurf-1.json").exists())

    async def listen(self, code):
        proc = await asyncio.create_subprocess_exec(sys.executable, "-c", code, stdout=asyncio.subprocess.PIPE)
        self.keep.subs.add(self.ws)
        with self.assertLogs("merken", "WARNING"):
            await asyncio.wait_for(self.keep.listen(proc), 20)
        return proc

    async def test_window_process_dies(self):
        proc = await self.listen("raise SystemExit(3)")
        self.assertEqual((proc.returncode, self.ws.sent), (3, [{"t": "keep_info", "why": "error"}]))

    async def test_endless_line_restarts_the_process(self):
        proc = await self.listen("import time; print('x' * 200000, flush=True); time.sleep(60)")
        self.assertIsNotNone(proc.returncode)                # sonst startete start() nichts Neues


@unittest.skipUnless(hub, "nur Windows")
class Access(unittest.IsolatedAsyncioTestCase):
    """Spiel-Ansicht: nur gekoppelt, per USB immer, im WLAN nur eingeschaltet (bridge/__main__.py game_view)."""
    def setUp(self):
        self.hub = SimpleNamespace(cfg={}, secret="geheim", require_secret=True, wlan_server=None, game=None, out=SimpleNamespace(name="x"), report=SimpleNamespace(on=True),
                                   profiles=SimpleNamespace(summary=lambda g: {"id": g, "panels": []}),
                                   keep=SimpleNamespace(image=lambda p: b"jpg", last=lambda: "spiel", subs=set(), views={},
                                                        pins=lambda dev=False, gid=None: {"t": "map_pins", "pins": [1]}))
        self.hub.device_of, self.hub.ctl_device = lambda ws: "tab", {}
        self.hub.wlan_games = lambda: hub.Bridge.wlan_games(self.hub)
        self.hub.game_view = lambda ws: hub.Bridge.game_view(self.hub, ws)
        self.hub.no_marks = lambda: hub.Bridge.no_marks(self.hub)
        self.hub.drop_view, self.hub.map_game = lambda ws: hub.Bridge.drop_view(self.hub, ws), lambda dev: "spiel"
        self.hub.hello_msg = lambda ws=None: hub.Bridge.hello_msg(self.hub, ws)
        self.hub.paired = lambda con, req: hub.Bridge.paired(self.hub, con, req)
        self.hub.pc_window = lambda con, req: hub.Bridge.pc_window(self.hub, con, req)

    def get(self, host, cookie):
        con = SimpleNamespace(remote_address=(host, 1), respond=lambda code, text: SimpleNamespace(status_code=code))
        req = SimpleNamespace(path="/gemerkt/spiel/20261228-145103.jpg", headers={"Cookie": cookie, "Host": "127.0.0.1:8765"})
        return hub.Bridge.http(self.hub, con, req).status_code

    def test_pictures(self):
        self.hub.cfg["wlan_games"] = False
        self.assertEqual(self.get("127.0.0.1", "deck=geheim"), 200)
        self.assertEqual(self.get("127.0.0.1", "deck=falsch"), 404)
        self.assertEqual(self.get("127.0.0.1", ""), 404)
        self.assertNotEqual(self.get("192.0.2.7", "deck=geheim"), 200)

    def test_hello(self):
        say = lambda host: hub.Bridge.hello_msg(self.hub, SimpleNamespace(remote_address=(host, 1)))
        self.assertEqual((say("127.0.0.1")["keep"], say("127.0.0.1")["last"]["id"]), (True, "spiel"))
        self.hub.cfg["wlan_games"] = False
        self.assertEqual((say("192.0.2.7")["keep"], say("192.0.2.7")["last"]), (False, None))
        self.assertNotIn("keep", hub.Bridge.hello_msg(self.hub))      # an alle: jede Seite behält ihren Stand
        self.hub.cfg["wlan_games"] = True
        self.assertEqual((say("192.0.2.7")["keep"], say("192.0.2.7")["last"]["id"]), (True, "spiel"))

    def test_pictures_over_wlan(self):
        self.hub.cfg["wlan_games"] = True
        self.assertEqual(self.get("192.0.2.7", "deck=geheim"), 200)
        self.assertEqual(self.get("192.0.2.7", "deck=falsch"), 404)
        self.hub.cfg["wlan_games"] = None                             # ab Werk an
        self.assertEqual(self.get("192.0.2.7", "deck=geheim"), 200)
        self.hub.cfg["wlan_games"] = "nein"                           # Unverständliches schaltet nicht frei
        self.assertEqual(self.get("192.0.2.7", "deck=geheim"), 404)
        self.hub.cfg["wlan_games"], self.hub.require_secret = True, False       # ohne Kopplung nie ins Netz
        self.assertEqual(self.get("192.0.2.7", "deck=geheim"), 404)

    def clients(self):
        class Client:
            def __init__(self, host):
                self.remote_address, self.sent = (host, 1), []

            async def send(self, raw):
                self.sent.append(json.loads(raw))
        return Client("127.0.0.1"), Client("192.0.2.7")

    async def test_switch(self):
        save = lambda key, value: self.hub.cfg.update({key: value})
        self.hub.dashboards = SimpleNamespace(save_setting=save)
        (usb, wlan), (ctl_usb, ctl_wlan) = self.clients(), self.clients()
        self.hub.clients, self.hub.ctl_clients = {usb: {}, wlan: {}}, {ctl_usb: None, ctl_wlan: None}
        await hub.Bridge.set_wlan_games(self.hub, True)
        self.assertEqual((usb.sent, wlan.sent[-1]["keep"], ctl_usb.sent, ctl_wlan.sent[-1]["pins"]), ([], True, [], [1]))
        self.hub.keep.subs.update((usb, wlan))
        await hub.Bridge.set_wlan_games(self.hub, False)
        self.assertEqual((self.hub.keep.subs, wlan.sent[-1]["keep"], ctl_wlan.sent[-2:]),
                         ({usb}, False, [{"t": "map_pins", "pins": []}, {"t": "map_find", "find": None}]))
        self.assertIs(self.hub.cfg["wlan_games"], False)
        self.hub.dashboards.save_setting = mock.Mock(side_effect=OSError)
        with self.assertRaises(OSError):
            await hub.Bridge.set_wlan_games(self.hub, True)
        self.assertEqual((self.get("192.0.2.7", "deck=geheim"), len(wlan.sent)), (404, 2))

    async def test_game_start_brings_up_the_panel(self):
        from bridge.games import to_panel
        usb, wlan = self.clients()
        self.hub.ctl_clients, self.hub.ctl_device, self.hub.tiles = {usb: None, wlan: None}, {}, [{"id": "panel"}]
        self.hub.tiles_for = lambda dev: self.hub.tiles
        self.hub.ctl_send = lambda msg, to=None: hub.Bridge.ctl_send(self.hub, msg, to)
        self.hub.cfg["wlan_games"] = False
        await to_panel(self.hub, {"panels": []})                       # keine Tasten: nur wo es die Spiel-Ansicht gibt
        self.assertEqual((len(usb.sent), len(wlan.sent)), (1, 0))
        await to_panel(self.hub, {"panels": [{"id": "std"}]})
        self.assertEqual((len(usb.sent), len(wlan.sent)), (2, 1))
        self.hub.cfg["wlan_games"] = True
        await to_panel(self.hub, {"panels": []})
        self.assertEqual((len(usb.sent), len(wlan.sent)), (3, 2))
        self.hub.tiles = []
        await to_panel(self.hub, {"panels": []})
        self.assertEqual((len(usb.sent), len(wlan.sent)), (3, 2))


class Timer(Base):
    async def test_start_replace_stop(self):
        await self.send("keep_timer", min=10)
        first = self.keep.timer[1]
        await self.send("keep_timer", min=5)
        self.assertAlmostEqual(self.keep.msg()["left"], 300, delta=2)
        await self.send("keep_timer", min=0)
        await asyncio.sleep(0)
        self.assertTrue(first.cancelled())
        self.assertIsNone(self.keep.msg()["left"])

    async def test_ring(self):
        await self.send("keep_sub")
        await self.keep.ring(0)
        self.assertEqual(self.jobs, [{"cmd": "timer"}])
        self.assertEqual(self.ws.sent[-1], {"t": "keep_info", "why": "timer"})


@unittest.skipUnless(snip, "braucht tkinter")
class Frame(unittest.TestCase):
    def test_norm(self):
        self.assertEqual(snip.norm(500, 400, 100, 90, 1000, 800), (100, 90, 500, 400))      # rückwärts gezogen
        self.assertEqual(snip.norm(-50, 10, 5000, 900, 1000, 800), (0, 10, 1000, 800))      # über den Rand
        self.assertIsNone(snip.norm(100, 100, 105, 300, 1000, 800))                          # nur ein Klick

    def test_share_follows_the_resolution(self):
        s = snip.to_share((512, 144, 2560, 720), (5120, 1440))
        self.assertEqual(s, (0.1, 0.1, 0.5, 0.5))
        self.assertEqual(snip.from_share(s, (1920, 1080)), (192, 108, 960, 540))

    def test_beside_the_frame(self):
        self.assertEqual(snip.beside((0, 100, 1500, 900), (5000, 1400)), (1500, 50, 5000, 900))
        self.assertEqual(snip.beside((1000, 0, 1900, 900), (1920, 1080)), (0, 0, 1000, 900))
        self.assertIsNone(snip.beside((100, 0, 1800, 900), (1920, 1080)))

    def test_order_from_the_pc_never_takes_the_front_window(self):
        s = snip.Snip.__new__(snip.Snip)
        s.u, s.place, s.win, s.toasts, s.looked, s.close, s.untoast = mock.Mock(), None, None, [], mock.Mock(), mock.Mock(), mock.Mock()
        s.say = mock.Mock()
        with mock.patch.object(snip, "foreground", lambda hwnd=None: ("C:/x/chrome.exe", (0, 0, 900, 900))), \
                mock.patch.object(snip, "game_window", lambda u, exe: None), mock.patch.object(snip.ImageGrab, "grab") as grab:
            s.run({"cmd": "shot", "exe": "spiel.exe", "only": True, "ref": {}})
            grab.assert_not_called()
            self.assertEqual(s.say.call_args[0][0]["ev"], "error")

    def test_raise_never_attaches_to_the_game(self):
        for stubborn in (False, True):
            s, at, win = snip.Snip.__new__(snip.Snip), [5], mock.Mock()
            s.u, s.place, s.root = mock.Mock(), None, None
            s.u.GetForegroundWindow = lambda at=at: at[0]
            s.u.GetAncestor = lambda *_: 9

            def to_front(h, at=at, stubborn=stubborn):   # Windows: aus dem Hintergrund nur das eigene, von dort aus jedes
                if h == 9 or not stubborn or at[0] == 9:
                    at[0] = h
            s.u.SetForegroundWindow = to_front
            with mock.patch.object(snip.tk, "Toplevel", return_value=win) as made:
                s.raise_(7)
            self.assertEqual((at[0], made.called, win.destroy.called), (7, stubborn, stubborn))
            s.u.AttachThreadInput.assert_not_called()

    def test_window_of_an_unreal_game(self):
        names = {1: "Foo-Win64-Shipping.exe", 2: "Foobar.exe"}
        u = mock.Mock(**{"IsIconic.return_value": 0})
        u.EnumWindows = lambda each, _: [each(h, 0) for h in names]
        with mock.patch.object(snip, "foreground", lambda hwnd: ("C:/x/" + names[hwnd], (0, 0, 100 * hwnd, 100))):
            self.assertEqual(snip.game_window(u, "Foo.exe"), (1, (0, 0, 100, 100)))
            self.assertIsNone(snip.game_window(u, "Foob.exe"))

    def test_game_window_wins_over_the_front_one(self):
        s = snip.Snip.__new__(snip.Snip)
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 5})
        s.raise_ = mock.Mock(side_effect=lambda hwnd: setattr(s.u.GetForegroundWindow, "return_value", hwnd))
        front = ("C:/x/chat.exe", (0, -1000, 900, 0))
        with mock.patch.object(snip, "foreground", lambda hwnd=None: front), mock.patch.object(snip.time, "sleep"), \
                mock.patch.object(snip, "game_window", lambda u, exe: (7, (0, 0, 1920, 1080)) if exe == "spiel.exe" else None):
            self.assertTrue(s.aim("spiel.exe"))
            self.assertEqual((s.game, s.box), (7, (0, 0, 1920, 1080)))
            s.raise_.assert_called_once_with(7)
            s.u.GetForegroundWindow.return_value, s.raise_.side_effect = 5, None
            self.assertFalse(s.aim("spiel.exe"))                          # bleibt hinten: kein Bild vom Fenster davor
            self.assertTrue(s.aim(None))
            self.assertEqual((s.game, s.box), (5, front[1]))
            self.assertTrue(s.aim("weg.exe"))
            self.assertFalse(s.aim("weg.exe", True))                      # vom Fenster am PC aus: nie das vordere

    def test_reads_along_only_in_the_same_window(self):
        from PIL import Image, ImageDraw
        def page(y):
            im = Image.new("RGB", (400, 300))
            for i in range(6):
                ImageDraw.Draw(im).rectangle((20, y + i * 50, 300, y + i * 50 + 14), fill="white")
            return im
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        said, box, first, folder = [], (0, 0, 800, 600), page(0), Path(tmp.name)
        s = snip.Snip.__new__(snip.Snip)
        s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, box, mock.Mock(), {}
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
        now, clock = time.monotonic(), mock.Mock()
        s.looking = job = {"ref": {"gid": "spiel"}, "dir": folder, "parts": {"list": [(0, 0, 400, 300), snip.small(first)], "page": [None, None]},
                           "still": {}, "rest": {}, "since": now, "until": now + 99, "n": 0}
        with mock.patch.object(snip, "foreground", lambda: (1, box)), mock.patch.object(snip, "Grabber") as grabber, mock.patch.object(snip.time, "monotonic", clock):
            grab = grabber.return_value.image
            def look(y, at):
                grab.return_value, clock.return_value = page(y), now + at
                s.look(job)
                return len(said)
            self.assertEqual([look(y, i / 10) for i, y in enumerate((0, 0, 10, 25, 25, 25))], [0, 0, 0, 0, 1, 1])     # erst, wenn es stillsteht
            self.assertTrue((folder / said[0]["file"]).exists())
            seen = [look(5 + 9 * (i % 5), 1 + i / 10) for i in range(24)]         # bewegt sich dauernd: trotzdem ab und zu eines, immer seltener
            self.assertEqual((seen[5], seen[7], seen[17], seen[20], seen[-1]), (1, 2, 2, 3, 3))
            seen = [look(5 + 6 * (i % 7), 4 + i / 2) for i in range(40)]            # hört auch nach langer Bewegung nicht auf
            self.assertEqual((s.looking, seen[-1] >= 9), (job, True))
            s.u.GetForegroundWindow.return_value = 8                        # anderes Fenster vorn
            grab.reset_mock()
            s.look(job)
            self.assertEqual((said[-1]["ev"], s.looking, grab.called, s.grabs), ("looked", None, False, {}))
            grabber.return_value.close.assert_called_once_with()
            s.look(job)
        self.assertEqual(said[-1]["ev"], "looked")

    def test_moving_background_does_not_hide_a_page(self):
        """Gothic 1 Remake läuft hinter dem Tagebuch weiter: Am Rand des Rahmens bewegt sich dauernd Wasser und Gras."""
        import random
        from PIL import Image, ImageDraw
        rnd = random.Random(1)
        def page(n):
            im = Image.new("RGB", (640, 400), (12, 12, 14))
            for i in range(8):
                ImageDraw.Draw(im).rectangle((120, 40 + i * 40, 200 + 37 * ((i + 3 * n) % 9), 54 + i * 40), fill=(200, 200, 200))
            for _ in range(500):
                x, y = rnd.choice((rnd.randint(0, 60), rnd.randint(590, 636))), rnd.randint(0, 396)
                ImageDraw.Draw(im).rectangle((x, y, x + 5, y + 5), fill=(rnd.randint(0, 255),) * 3)
            return im
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        said, box, now, clock = [], (0, 0, 800, 600), 1000, mock.Mock()
        s = snip.Snip.__new__(snip.Snip)
        s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, box, mock.Mock(), {}
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
        s.looking = job = {"ref": {}, "dir": Path(tmp.name), "parts": {"list": [(0, 0, 640, 400), snip.small(page(0))], "page": [None, None]},
                           "still": {}, "rest": {}, "since": now, "until": now + 99, "n": 0}
        seen = []
        with mock.patch.object(snip, "foreground", lambda: (1, box)), mock.patch.object(snip, "Grabber") as grabber, mock.patch.object(snip.time, "monotonic", clock):
            for i in range(130):                                           # 1,5 s Liste, dann je 0,75 s eine Quest, zuletzt 5 s dieselbe
                n = min(5, max(0, i - 10) // 10)
                grabber.return_value.image.return_value, clock.return_value, before = page(n), now + i * 0.075, len(said)
                s.look(job)
                seen += [n] * (len(said) - before)
        self.assertEqual(sorted(set(seen)), [0, 1, 2, 3, 4, 5])
        self.assertLessEqual(seen.count(5), 4)                             # nicht dauernd dasselbe Bild

    def test_pages_sliding_in_are_no_background(self):
        """Wer Quests schnell nacheinander anklickt: Das hereingleitende Papier ist kein Hintergrund, nur was sich ohne Pause bewegt."""
        from PIL import Image
        def look(*boxes):
            im = Image.new("L", (320, 200))
            for box in boxes:
                im.paste(255, box)
            return snip.fields(im)
        edge, paper = (0, 0, 40, 200), (60, 20, 300, 180)
        line = (100, 80, 200, 90)                                          # bei jeder Quest anders, bewegt sich aber nur beim Umblättern
        mask = snip.quiet([look(edge), look(edge), look(edge, line)] * 5, [look(edge)] * 15)
        self.assertEqual((mask.getpixel((10, 100)), mask.getpixel((150, 85))), (0, 255))
        self.assertIsNone(snip.quiet([look(edge, paper)] * 9, [look(edge)] * 9))             # fast alles, immer wieder: gescrollt
        rest = [500, 700, 600, 45000, 46000, 5000, 800, 650, 400, 700]     # Gothic 1 Remake: Gras am Rand, dazwischen umgeblättert
        self.assertEqual([snip.steady(rest, n) for n in (0, 450, 1000, 2800, 45000)], [True, True, True, False, False])
        self.assertFalse(snip.steady(rest[:5], 500))                       # noch nichts zu vergleichen

    def test_quick_pages_before_a_moving_background(self):
        """Papier gleitet 0,3 s lang herein und steht dann nur 0,3 s."""
        import random
        from PIL import Image, ImageDraw
        rnd, W = random.Random(2), (640, 400)
        def paper(n):
            im = Image.new("RGB", W, (12, 12, 14))
            if n % 2:                                                      # dazwischen immer wieder die Liste
                ImageDraw.Draw(im).rectangle((90, 20, 560, 380), fill=(220, 210, 200))
            for i in range(8):
                ImageDraw.Draw(im).rectangle((120, 40 + i * 40, 200 + 37 * ((i + 3 * n) % 9), 54 + i * 40), fill=(20, 20, 20) if n % 2 else (200, 200, 200))
            return im
        def shown(t):
            n = max(0, int((t - 1.5) / 0.6) + 1) if t >= 1.5 else 0
            slide = (t - 1.5) % 0.6 / 0.3 if n else 1
            im = paper(n)
            if slide < 1:
                im = paper(n - 1)
                im.paste(paper(n).crop((90, 0, 560, 400)), (90, int(400 * (1 - slide))))
            for _ in range(300):
                x, y = rnd.choice((rnd.randint(0, 60), rnd.randint(590, 636))), rnd.randint(0, 396)
                ImageDraw.Draw(im).rectangle((x, y, x + 5, y + 5), fill=(rnd.randint(0, 255),) * 3)
            return im, n, slide >= 1
        said, box, clock, seen = [], (0, 0, 800, 600), mock.Mock(), set()
        s = snip.Snip.__new__(snip.Snip)
        s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, box, mock.Mock(), {}
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
        s.seen = lambda job, part, cut: said.append(part)
        s.looking = job = {"ref": {}, "dir": None, "parts": {"list": [(0, 0, *W), snip.small(paper(0))], "page": [None, None]},
                           "still": {}, "rest": {}, "since": 0, "until": 99, "n": 0}
        with mock.patch.object(snip, "foreground", lambda: (1, box)), mock.patch.object(snip, "Grabber") as grabber, mock.patch.object(snip.time, "monotonic", clock):
            for i in range(87):
                im, n, rests = shown(i * 0.075)
                grabber.return_value.image.return_value, clock.return_value, before = im, i * 0.075, len(said)
                s.look(job)
                if rests and len(said) > before:
                    seen.add(n)
        self.assertLessEqual({1, 2, 3, 4, 5, 6, 7}, seen)

    def test_sparks_are_no_new_page(self):
        """Vereinzelte Funken hinter dem Tagebuch: jede Seite wird aufgenommen, aber nicht jeder Funke."""
        import random
        from PIL import Image, ImageDraw
        rnd, said, box, clock, seen = random.Random(4), [], (0, 0, 800, 600), mock.Mock(), set()
        def page(n):
            im = Image.new("RGB", (640, 400), (12, 12, 14))
            for i in range(8):
                ImageDraw.Draw(im).rectangle((120, 40 + i * 40, 200 + 37 * ((i * 5 + 3 * n) % 11), 54 + i * 40), fill=(200, 200, 200))
            for _ in range(4):
                x, y = rnd.choice((rnd.randint(0, 90), rnd.randint(570, 630))), rnd.randint(0, 390)
                ImageDraw.Draw(im).rectangle((x, y, x + 8, y + 8), fill=(255, 200, 90))
            return im
        s = snip.Snip.__new__(snip.Snip)
        s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, box, mock.Mock(), {}
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
        s.seen = lambda job, part, cut: said.append(part)
        s.looking = job = {"ref": {}, "dir": None, "parts": {"list": [(0, 0, 640, 400), snip.small(page(0))], "page": [None, None]},
                           "still": {}, "rest": {}, "since": 0, "until": 99, "n": 0}
        with mock.patch.object(snip, "foreground", lambda: (1, box)), mock.patch.object(snip, "Grabber") as grabber, mock.patch.object(snip.time, "monotonic", clock):
            for i in range(420):                                           # 1,5 s Liste, dann je 1,5 s eine Seite
                n = i // 20
                grabber.return_value.image.return_value, clock.return_value, before = page(n), i * 0.075, len(said)
                s.look(job)
                if len(said) > before:
                    seen.add(n)
        self.assertLessEqual(set(range(1, 21)), seen)
        self.assertLessEqual(len(said), 45)

    def test_done_while_the_page_turns(self):
        """„Fertig“: mitten im Umblättern vor stillem Hintergrund nichts aufnehmen, bei viel Bewegung im Hintergrund schon."""
        import random
        from PIL import Image, ImageDraw
        rnd, box = random.Random(5), (0, 0, 800, 600)
        def page(shift, wind):
            im = Image.new("RGB", (640, 400), (12, 12, 14))
            ImageDraw.Draw(im).rectangle((120 + shift, 40, 300 + shift, 360), fill=(200, 200, 200))
            for _ in range(wind):
                x, y = rnd.randint(0, 636), rnd.randint(0, 396)
                ImageDraw.Draw(im).rectangle((x, y, x + 9, y + 9), fill=(rnd.randint(60, 255),) * 3)
            return im
        for calm, wind, shift, want in (([True] * 16 + [False] * 4, 0, 90, []), ([False] * 20, 220, 0, ["page"])):
            said, s = [], snip.Snip.__new__(snip.Snip)
            s.toasts, s.game, s.box = [], 7, box
            s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
            s.seen = lambda job, part, cut: said.append(part)
            s.looking = {"parts": {"page": [(0, 0, 640, 400), snip.small(page(200, 0))]}, "flow": {"page": {"seen": [12000] * 10, "calm": calm}}}
            shots = [page(0, wind), page(shift, wind)]
            n = sum(snip.change(*map(snip.small, shots)).histogram()[1:])
            self.assertGreater(n, 3000)
            s.grab = lambda part, spot: shots.pop(0)
            with mock.patch.object(snip, "foreground", lambda: (1, box)):
                s.final()
            self.assertEqual(said, want)

    def test_background_that_starts_late(self):
        """Erst steht alles still, dann weht Wind: Kurz geöffnete Seiten kommen trotzdem an."""
        import random
        from PIL import Image, ImageDraw
        rnd, said, box, clock, seen = random.Random(3), [], (0, 0, 800, 600), mock.Mock(), set()
        def page(n, wind):
            im = Image.new("RGB", (640, 400), (12, 12, 14))
            for i in range(8):
                ImageDraw.Draw(im).rectangle((120, 40 + i * 40, 200 + 37 * ((i * 5 + 3 * n) % 11), 54 + i * 40), fill=(200, 200, 200))
            for _ in range(300 * wind):
                x, y = rnd.choice((rnd.randint(0, 60), rnd.randint(590, 636))), rnd.randint(0, 396)
                ImageDraw.Draw(im).rectangle((x, y, x + 5, y + 5), fill=(rnd.randint(0, 255),) * 3)
            return im
        s = snip.Snip.__new__(snip.Snip)
        s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, box, mock.Mock(), {}
        s.u = mock.Mock(**{"GetForegroundWindow.return_value": 7})
        s.seen = lambda job, part, cut: said.append(part)
        s.looking = job = {"ref": {}, "dir": None, "parts": {"list": [(0, 0, 640, 400), snip.small(page(0, 0))], "page": [None, None]},
                           "still": {}, "rest": {}, "since": 0, "until": 99, "n": 0}
        with mock.patch.object(snip, "foreground", lambda: (1, box)), mock.patch.object(snip, "Grabber") as grabber, mock.patch.object(snip.time, "monotonic", clock):
            for i in range(200):                                           # 8 s still, dann 1 s Wind, dann je 0,6 s eine Seite
                n = max(0, (i - 120) // 8 + 1)
                grabber.return_value.image.return_value, clock.return_value, before = page(n, i >= 107), i * 0.075, len(said)
                s.look(job)
                if len(said) > before:
                    seen.add(n)
        self.assertLessEqual(set(range(1, 11)), seen)

    def test_stop_ends_reading_even_without_a_last_picture(self):
        said, s = [], snip.Snip.__new__(snip.Snip)
        s.say, s.looking, s.grabs = said.append, {"ref": {}, "parts": {}}, {}
        with mock.patch.object(snip, "foreground", side_effect=OSError), self.assertRaises(OSError):
            s.run({"cmd": "stop"})
        self.assertEqual((said, s.looking), ([{"ev": "looked", "ref": {}}], None))

    def test_failed_save_is_told(self):
        said, s, cut = [], snip.Snip.__new__(snip.Snip), mock.Mock(**{"save.side_effect": ValueError})
        s.say = said.append
        with tempfile.TemporaryDirectory() as t:
            s.seen({"ref": 1, "dir": Path(t)}, "list", cut)
        self.assertEqual(said, [{"ev": "error", "ref": 1, "why": "ValueError"}])

    def test_the_game_beside_the_frame_is_left_alone(self):
        s, beside = snip.Snip.__new__(snip.Snip), mock.Mock()
        s.looking, s.grabs = {"ref": {"gid": "a"}, "parts": {"list": [(0, 0, 9, 9), None], "page": [(9, 0, 99, 9), None]}}, {"page": beside}
        s.run({"cmd": "inside", "ref": {"gid": "b"}})                     # längst ein anderes Einlesen
        self.assertTrue(s.looking["parts"]["page"][0])
        s.run({"cmd": "inside", "ref": {"gid": "a"}})
        self.assertIsNone(s.looking["parts"]["page"][0])
        beside.close.assert_called_once_with()

    def test_stop_takes_what_is_open_right_now(self):
        from PIL import Image
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for front, shown, want in ((7, "white", ["look", "looked"]), (7, "black", ["looked"]), (8, "white", ["looked"])):
            said, s = [], snip.Snip.__new__(snip.Snip)
            s.say, s.toasts, s.game, s.box, s.root, s.grabs = said.append, [], 7, (0, 0, 800, 600), mock.Mock(), {}
            s.u = mock.Mock(**{"GetForegroundWindow.return_value": front})
            s.looking = {"ref": {}, "dir": Path(tmp.name), "parts": {"list": [(0, 0, 400, 300), snip.small(Image.new("RGB", (400, 300)))], "page": [None, None]}}
            with mock.patch.object(snip, "foreground", lambda: (1, s.box)), mock.patch.object(snip, "Grabber") as grabber:
                grabber.return_value.image.return_value = Image.new("RGB", (400, 300), shown)
                s.run({"cmd": "stop"})
            self.assertEqual([e["ev"] for e in said], want)

    def test_open_quest_is_read_from_the_first_picture(self):
        from PIL import Image
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for watch, box, want in ((True, (0, 60, 300, 600), ["shot", "look"]), (True, (0, 60, 1000, 600), ["shot"]), (False, (0, 60, 300, 600), ["shot"])):
            said, s = [], snip.Snip.__new__(snip.Snip)
            s.say, s.toast, s.root, s.ref, s.share, s.done = said.append, mock.Mock(), mock.Mock(), {"gid": "spiel"}, None, "x"
            s.out, s.img, s.watch, s.place, s.looking = str(Path(tmp.name) / "a.jpg"), Image.new("RGB", (1000, 600), "white"), watch, None, None
            s.save(box)
            self.assertEqual([e["ev"] for e in said], want)
            if want[1:]:
                with Image.open(Path(tmp.name) / said[1]["file"]) as im:
                    self.assertEqual((said[1]["part"], im.size), ("page", (700, 570)))
                self.assertIsNotNone(s.looking["parts"]["page"][1])                  # dasselbe Bild nicht gleich noch einmal

    def test_other_short_title_counts_as_change(self):
        from PIL import Image, ImageDraw
        def page(*bars):
            im = Image.new("RGB", (3500, 1200), (12, 12, 14))
            for x, y, w, h in bars:
                for i in range(0, w, 14):
                    ImageDraw.Draw(im).rectangle((x + i, y, x + i + 6, y + h), fill=(190, 190, 190))
            return im
        rest = [(60, 400, 900, 24)]
        self.assertTrue(snip.moved(page((60, 280, 300, 26), *rest), page((60, 280, 420, 26), (500, 280, 150, 26), *rest)))
        self.assertFalse(snip.moved(page(*rest), page((900, 900, 20, 30), *rest)))              # Mauszeiger


if __name__ == "__main__":
    unittest.main()
