"""Questliste aus dem Tagebuch (bridge/quests.py), KI-Hinweise (bridge/ai_hints.py) und beides im Hub (bridge/keep.py)."""
import asyncio
import json
import unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest import mock

from bridge import ai_hints, keep, ocr, quests
from tests.test_keep import Base


def z(t, y, h, x=0.1, w=0.3):
    return {"t": t, "x": x, "y": y, "w": w, "h": h}


OVERVIEW = [z("NEUES.LAGER", 0.24, 0.055, 0.3), z("! DAS BANDITENLAGER", 0.46, 0.038), z("Lee", 0.52, 0.028, 0.1, 0.05),
            z("DER KRAUTUÄNDLER", 0.63, 0.047), z("Baal Isidro", 0.68, 0.029, 0.1, 0.1)]
PAGE = [z("DAS BANDITENLAGER", 0.1, 0.05, 0.3), z("Neues Lager", 0.18, 0.035), z("Ich soll das Banditenlager in der Schlucht", 0.25, 0.035, 0.1, 0.7),
        z("finden und mit ihrem Anführer Quentin reden.", 0.30, 0.035, 0.1, 0.7), z("Den Eingang zu ihrem Lager habe ich gefunden.", 0.45, 0.035, 0.1, 0.7)]


class Parse(unittest.TestCase):
    def test_overview_with_group_and_giver(self):
        f = quests.parse(OVERVIEW)
        self.assertEqual(f, {"open": None, "list": [{"title": "DAS BANDITENLAGER", "by": "Lee", "group": "NEUES LAGER"},
                                                    {"title": "DER KRAUTUÄNDLER", "by": "Baal Isidro", "group": "NEUES LAGER"}]})

    def test_plain_list_and_cut_off_last_entry(self):
        f = quests.parse([z(t, i / 10, 0.03) for i, t in enumerate(("Erste Aufgabe", "Zweite Aufgabe", "12", "Dritte Aufgabe"))])
        self.assertEqual([q["title"] for q in f["list"]], ["Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"])
        self.assertEqual([q["title"] for q in quests.parse(OVERVIEW[:-1])["list"]], ["DAS BANDITENLAGER", "DER KRAUTUÄNDLER"])

    def test_heading_above_a_plain_list(self):
        f = quests.parse([z("AUFGABEN", 0.05, 0.05)] + [z(t, 0.15 + i / 10, h) for i, (t, h) in enumerate((("Lager bauen", 0.03), ("Holz sammeln", 0.024), ("Den See finden", 0.024)))])
        self.assertEqual([(q["title"], q["group"]) for q in f["list"]],
                         [("Lager bauen", "AUFGABEN"), ("Holz sammeln", "AUFGABEN"), ("Den See finden", "AUFGABEN")])

    def test_opened_quest_keeps_paragraphs(self):
        f = quests.parse(PAGE)
        self.assertEqual((f["list"], f["open"]["title"], f["open"]["by"]), ([], "DAS BANDITENLAGER", "Neues Lager"))
        self.assertEqual(f["open"]["text"], "Ich soll das Banditenlager in der Schlucht finden und mit ihrem Anführer Quentin reden."
                                            "\n\nDen Eingang zu ihrem Lager habe ich gefunden.")

    def test_list_and_page_side_by_side(self):
        left = [z("Der erste Auftrag", 0.1, 0.03, 0.02, 0.2), z("Der zweite Auftrag", 0.2, 0.03, 0.02, 0.2)]
        f = quests.parse(left + [dict(r, x=r["x"] * 0.6 + 0.35, w=r["w"] * 0.6) for r in PAGE])
        self.assertEqual(([q["title"] for q in f["list"]], f["open"]["title"]), (["Der erste Auftrag", "Der zweite Auftrag"], "DAS BANDITENLAGER"))

    def test_heading_across_both_columns(self):
        rows = [z("TAGEBUCH DER AUFGABEN", 0.02, 0.05, 0.1, 0.8), z("Der erste Auftrag", 0.1, 0.03, 0.02, 0.2), z("Der zweite Auftrag", 0.2, 0.03, 0.02, 0.2)]
        f = quests.parse(rows + [dict(r, x=r["x"] * 0.6 + 0.35, w=r["w"] * 0.6) for r in PAGE])
        self.assertEqual(([q["title"] for q in f["list"]], f["open"]["title"]), (["Der erste Auftrag", "Der zweite Auftrag"], "DAS BANDITENLAGER"))

    def test_nothing_readable(self):
        for lines in ([], [z("12", 0, 0.1), z("?!", 0.2, 0.1)]):
            self.assertEqual(quests.parse(lines), {"list": [], "open": None})

    def test_text_without_title(self):
        self.assertEqual(quests.parse(PAGE[2:])["open"]["title"], "")

    def test_merge_updates_instead_of_doubling(self):
        q = []
        self.assertEqual(quests.merge(q, quests.parse(OVERVIEW), 5), (2, 0))
        self.assertEqual(quests.merge(q, quests.parse(PAGE), 6), (0, 1))
        self.assertEqual(quests.merge(q, quests.parse(PAGE), 7), (0, 0))
        better = [dict(r, t=r["t"].replace("UÄ", "HÄ")) for r in OVERVIEW]
        self.assertEqual(quests.merge(q, quests.parse(better), 8), (0, 0))
        self.assertEqual([(x["id"], x["title"], x["by"], x["group"], bool(x["text"])) for x in q],
                         [(5, "DAS BANDITENLAGER", "Lee", "NEUES LAGER", True), (6, "DER KRAUTUÄNDLER", "Baal Isidro", "NEUES LAGER", False)])

    def test_text_without_title_finds_its_quest(self):
        q, other = [], [z("Etwas ganz anderes steht auf dieser Seite hier", 0.1, 0.03, w=0.7), z("und es gehört zu keiner Quest aus der Liste.", 0.15, 0.03, w=0.7)]
        quests.merge(q, quests.parse(OVERVIEW), 5)
        quests.merge(q, quests.parse(PAGE), 6)
        full = q[0]["text"]
        self.assertEqual((quests.merge(q, quests.parse(PAGE[3:]), 7), q[0]["text"]), ((0, 0), full))      # weitergeblättert
        self.assertEqual((quests.merge(q, quests.parse(other), 8, picked=5), q[0]["text"]), ((0, 0), full))   # überschreibt nichts
        self.assertEqual(quests.merge(q, quests.parse(other), 9, picked=6), (0, 1))                       # angetippt und noch leer
        self.assertIsNone(quests.home(q[:1], quests.parse(other)["open"]))

    def test_scrolled_text_is_joined(self):
        a, b = "eins zwei drei vier fünf sechs sieben acht", "drei vier fünf sechs sieben acht\n\nneun zehn elf zwölf dreizehn"
        self.assertEqual(quests.extend(a, b, False), "eins zwei drei vier fünf sechs sieben acht\n\nneun zehn elf zwölf dreizehn")
        self.assertEqual(quests.extend(quests.extend(a, b, False), a, True), quests.extend(a, b, False))
        self.assertEqual(quests.extend(a, "Neu davor: " + a, True), "Neu davor: " + a)
        self.assertIsNone(quests.extend(a, "ganz etwas anderes steht hier", False))

    def test_common_phrase_does_not_join_two_quests(self):
        net = "Repariere das Netz am Ufer und sprich mit dem alten Fischer. Kehre danach zu mir zurück und hol dir den Lohn."
        iron = "Bring mir zehn Barren Eisen aus der Mine im Süden. Kehre danach zu mir zurück und wir reden über deine Aufnahme im Lager."
        q = [{"id": 1, "title": "Netz", "by": "", "group": "", "text": net}, {"id": 2, "title": "Eisen", "by": "", "group": "", "text": ""}]
        self.assertEqual(quests.merge(q, {"list": [], "open": {"title": "", "by": "", "text": iron}}, 9, picked=2), (0, 1))
        self.assertEqual([x["text"] for x in q], [net, iron])

    def test_numbered_quests_stay_apart(self):
        for a, b in (("Lieferung 1", "Lieferung 2"), ("Die Prüfung I", "Die Prüfung II"), ("Der erste Schritt", "Der letzte Schritt"),
                     ("Der Turm im Norden", "Der Turm im Osten"), ("Jagd auf Wölfe", "Jagd auf Wölfin")):
            self.assertFalse(quests.same(a, b), (a, b))
            q = []
            self.assertEqual(quests.merge(q, {"list": [{"title": t, "by": "", "group": ""} for t in (a, b)], "open": None}, 1), (2, 0))
            self.assertEqual(quests.merge(q, {"list": [{"title": t, "by": "", "group": ""} for t in (a, b)], "open": None}, 9), (0, 0))
        self.assertTrue(quests.same("DER KRAUTUÄNDLER", "Der Krauthändler"))
        self.assertFalse(quests.same("Der Krauthändler", "Der Buchhändler von Khorinis"))


class TwoSizes(unittest.TestCase):
    def test_better_reading_wins_and_nothing_is_lost(self):
        a = [z("BANDITENLAGER", 0.1, 0.03), z("herausfinden,.vassie iwSchilde", 0.3, 0.03), z("nur klein", 0.5, 0.03)]
        b = [z("DAS BANDITENLAGER", 0.101, 0.03), z("herausfinden, was sie im Schilde", 0.3, 0.03), z("nur groß", 0.7, 0.03)]
        self.assertEqual([r["t"] for r in ocr.join(a, b)], ["DAS BANDITENLAGER", "herausfinden, was sie im Schilde", "nur klein", "nur groß"])
        self.assertEqual((ocr.join(None, b), ocr.join(a, [])), (b, a))


GOOD = {"title": "Der Krauthändler", "nudge": "Such einen Hehler.", "clear": "Sprich mit Cipher.", "solution": "Verkauf ihm alles.",
        "sources": ["https://www.wiki.example/quest/", "https://erfunden.example/x"]}
QUEST = {"id": 1, "title": "DER KRAUTUÄNDLER", "by": "Baal Isidro", "group": "", "text": "Ich soll Kraut verkaufen."}


class Ask(unittest.TestCase):
    def client(self, *answers):
        calls, left = [], list(answers)

        def create(**kw):
            calls.append(kw)
            return left.pop(0)
        return NS(beta=NS(messages=NS(create=create)), calls=calls)

    def found(self):
        return NS(type="web_search_tool_result", content=[NS(url="https://wiki.example/quest")])

    def test_only_sources_that_were_really_read(self):
        c = self.client(NS(stop_reason="pause_turn", content=[self.found()]),
                        NS(stop_reason="tool_use", content=[NS(type="web_fetch_tool_result", content=NS(error_code="x")),
                                                            NS(type="tool_use", name="report_hints", input=GOOD)]))
        r = ai_hints.ask(".", "Gothic", QUEST, "de", client=c)
        self.assertEqual(r, {"title": "Der Krauthändler", "hints": ["Such einen Hehler.", "Sprich mit Cipher.", "Verkauf ihm alles."],
                             "src": ["https://www.wiki.example/quest/"]})
        sent = json.dumps(c.calls[0]["messages"], ensure_ascii=False)
        self.assertIn("Ich soll Kraut verkaufen.", sent)
        self.assertEqual(len(c.calls[1]["messages"]), 2)

    def test_nothing_without_source_or_text(self):
        for change in ({"sources": ["https://erfunden.example/x"]}, {"sources": []}, {"clear": ""}, {"solution": None}):
            with self.assertRaises(ai_hints.Nothing):
                ai_hints.check({**GOOD, **change}, {"wiki.example/quest"}, "x")
        with self.assertRaises(ai_hints.Nothing):
            ai_hints.check(None, None, "x")

    def test_foreign_title_is_not_taken(self):
        self.assertEqual(ai_hints.check(GOOD, None, "Ganz andere Quest")["title"], "")

    def test_stop_for_a_broken_answer(self):
        c = self.client(NS(stop_reason="schema_enforcement_failed", content=[NS(type="tool_use", name="report_hints", input=GOOD)]))
        with self.assertRaises(ValueError):
            ai_hints.ask(".", "Gothic", QUEST, "de", client=c)

    def test_pages_that_differ_only_in_the_query(self):
        self.assertNotEqual(ai_hints.norm("https://w.example/index.php?title=A"), ai_hints.norm("https://w.example/index.php?title=B"))
        self.assertEqual(ai_hints.norm("https://www.w.example/a/?utm_source=openai"), "w.example/a")

    def test_no_key(self):
        with mock.patch.object(ai_hints.ai_providers, "key_status", return_value={"set": False}), self.assertRaises(ai_hints.NoKey):
            ai_hints.ask(".", "Gothic", QUEST, "de")


class Hub(Base):
    async def scan(self, lines, **more):
        self.keep.read_best = mock.Mock(side_effect=lines) if isinstance(lines, Exception) else lambda path: lines
        await self.send("keep_quests", **more)
        job = self.jobs[-1]
        Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(job["out"]).write_bytes(b"png")
        await self.keep.event({"ev": "shot", "ref": job["ref"], "file": Path(job["out"]).name, "size": [9, 9], "share": [0, 0, 1, 1]})
        await self.keep.scanning
        self.assertFalse(Path(job["out"]).exists())      # das Bild bleibt nicht liegen
        return self.ws.sent[-1]

    async def asyncSetUp(self):
        self.keep.subs.add(self.ws)

    async def test_scan_fills_the_list_and_remembers_its_own_frame(self):
        r = await self.scan(OVERVIEW)
        self.assertEqual({k: r[k] for k in ("why", "new", "changed")}, {"why": "quests", "new": 2, "changed": 0})
        m = self.keep.msg()
        self.assertEqual(([q["title"] for q in m["quests"]], m["framed"], m["items"]), (["DAS BANDITENLAGER", "DER KRAUTUÄNDLER"], True, []))
        await self.send("keep_quests")
        self.assertEqual((self.jobs[-1]["cmd"], self.jobs[-1]["share"]), ("shot", [0, 0, 1, 1]))
        await self.send("keep_quests", frame=True)
        self.assertEqual(self.jobs[-1]["cmd"], "frame")
        await self.send("keep_shot")
        self.assertIsNone(self.jobs[-1]["share"])         # der Rahmen für Bücher ist ein anderer

    async def test_scan_problems_are_reported(self):
        self.assertEqual((await self.scan([]))["why"], "quests_none")
        self.assertEqual((await self.scan(None))["why"], "quests_none")
        for error, why in ((ocr.Unavailable("x"), "read_off"), (ocr.Failed("x"), "error")):
            self.assertEqual((await self.scan(error))["why"], why)
        self.assertEqual((await self.scan(PAGE[2:]))["why"], "quests_lost")

    async def test_second_picture_while_reading_is_dropped(self):
        folder = self.keep.store / "spiel"
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "lesen-2.png").write_bytes(b"png")
        self.keep.scanning = asyncio.get_running_loop().create_future()
        await self.keep.event({"ev": "shot", "ref": {"gid": "spiel", "read": "quests"}, "file": "lesen-2.png", "size": [9, 9], "share": None})
        self.assertEqual((self.ws.sent[-1]["why"], list(folder.glob("lesen*"))), ("read_busy", []))
        (folder / "lesen-3.png").write_bytes(b"png")                # Hub mitten im Lesen beendet
        keep.Keep(self.keep.bridge, self.keep.store)
        self.assertEqual(list(folder.glob("lesen*")), [])

    async def test_hints_step_by_step(self):
        await self.scan(OVERVIEW)
        asked = []

        def ask(root, game, quest, lang):
            asked.append((game, quest["title"]))
            return {"title": "Der Krauthändler", "hints": ["eins", "zwei", "drei"], "src": ["https://www.wiki.example/quest/"]}
        self.keep.ask = ask
        qid = self.keep.msg()["quests"][1]["id"]
        await self.send("keep_hint", id=qid)
        await self.send("keep_hint", id=qid)              # Doppeltipp: keine zweite Frage
        self.assertTrue(self.keep.msg()["quests"][1]["asking"])
        await self.keep.asking["spiel", qid]
        for want in (["eins"], ["eins", "zwei"], ["eins", "zwei", "drei"], ["eins", "zwei", "drei"]):
            q = self.keep.msg()["quests"][1]
            self.assertEqual((q["hints"], q["src"], q["title"]), (want, ["wiki.example"], "Der Krauthändler"))
            if len(want) < 3:
                self.assertNotIn("drei", json.dumps(self.keep.msg()))
            await self.send("keep_hint", id=qid)
        self.assertEqual(asked, [("Spiel", "DER KRAUTUÄNDLER")])
        self.assertEqual((await self.scan(OVERVIEW))["new"], 0)       # der berichtigte Name passt weiter
        await self.send("keep_hint", id=qid, again=True)
        self.assertEqual((len(asked), self.keep.msg()["quests"][1]["stale"]), (1, False))      # gleicher Text: nicht noch einmal bezahlen
        await self.scan([dict(r, t=r["t"].replace("DAS BANDITENLAGER", "DER KRAUTHÄNDLER")) for r in PAGE])
        self.assertTrue(self.keep.msg()["quests"][1]["stale"])
        await self.send("keep_hint", id=qid, again=True)
        await self.keep.asking["spiel", qid]
        q = self.keep.msg()["quests"][1]
        self.assertEqual((len(asked), q["hints"], q["stale"]), (2, ["eins"], False))
        d = self.keep.load("spiel")                       # die nächste Suche fand nichts: die bezahlten Stufen bleiben erreichbar
        d["quests"][1]["none"] = d["quests"][1]["text"]
        self.keep.save("spiel", d)
        await self.send("keep_hint", id=qid)
        self.assertEqual(self.keep.msg()["quests"][1]["hints"], ["eins", "zwei"])

    async def test_hint_problems(self):
        await self.scan(OVERVIEW)
        qid = self.keep.msg()["quests"][0]["id"]
        for error, why in ((ai_hints.NoKey(), "hint_key"), (ai_hints.Nothing(), "hint_none"), (ValueError("x"), "hint_error"), (OSError("x"), "hint_error")):
            self.keep.ask = mock.Mock(side_effect=error)
            await self.send("keep_hint", id=qid)
            await self.keep.asking["spiel", qid]
            self.assertEqual((self.ws.sent[-1]["why"], self.keep.asking), (why, {}))
            self.keep.save("spiel", dict(d := self.keep.load("spiel"), quests=[{k: v for k, v in q.items() if k != "none"} for q in d["quests"]]))
        await self.send("keep_hint", id=99)
        self.keep.ask = mock.Mock(side_effect=ai_hints.Nothing())
        await self.send("keep_hint", id=qid)
        await self.keep.asking["spiel", qid]
        await self.send("keep_hint", id=qid)               # schon bezahlt: nicht noch einmal fragen
        self.assertEqual((self.keep.ask.call_count, self.ws.sent[-1]["why"]), (1, "hint_none"))
        self.keep.asking = {("spiel", n): object() for n in range(3)}
        await self.send("keep_hint", id=self.keep.msg()["quests"][1]["id"])
        self.assertEqual(self.ws.sent[-1]["why"], "hint_busy")

    async def test_place_done_and_delete(self):
        await self.scan(OVERVIEW)
        a, b = [q["id"] for q in self.keep.msg()["quests"]]
        at = {"url": "https://mapgenie.io/spiel/maps/a", "lng": 1.5, "lat": 2.5}
        await self.send("keep_place", kind="quest", id=a, at=at)
        pin = self.keep.pins()["pins"][0]
        self.assertEqual((pin["id"], pin["n"]), (f"q{a}", 1))
        self.assertNotIn("BANDITEN", json.dumps(self.keep.pins()))     # die Kartenseite ist fremd
        await self.send("keep_del", kind="quest", id=b)
        self.assertEqual(len(self.keep.msg()["quests"]), 2)           # nur Erledigtes
        await self.send("keep_done", kind="quest", id=b, on=True)
        await self.send("keep_del", kind="quest", id=b)
        self.assertEqual([q["id"] for q in self.keep.msg()["quests"]], [a])


if __name__ == "__main__":
    unittest.main()
