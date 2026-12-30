"""Questliste aus dem Tagebuch (bridge/quests.py), KI-Hinweise (bridge/ai_hints.py) und beides im Hub (bridge/keep.py)."""
import asyncio
import json
import tempfile
import threading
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
        self.assertEqual((f["open"], f["list"]), (None, [{"title": "DAS BANDITENLAGER", "by": "Lee", "group": "NEUES LAGER"},
                                                    {"title": "DER KRAUTUÄNDLER", "by": "Baal Isidro", "group": "NEUES LAGER"}]))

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

    def test_label_once_read_as_giver(self):
        old = {"id": 1, "title": "Salt Mine Location", "by": "REWARDS · OBJECTIVE", "group": "", "text": "Reach the mine.", "done": False}
        kept = {**old, "id": 2, "title": "Obelisk Research", "by": "Loraine Crim"}
        for q, by in ((old, ""), (kept, "Loraine Crim")):
            page = {"title": q["title"], "by": "", "text": "Reach the mine and come back with salt."}
            quests.merge(liste := [dict(q)], {"list": [], "open": page, "seq": [], "low": 0, "step": 0}, 5)
            self.assertEqual(liste[0]["by"], by)

    def test_name_in_capitals_stays_the_giver(self):
        for name in ("BAAL ISIDRO", "DIEGO", "OLD CAMP"):
            page = [z("Das Kraut des Sumpfes", 0.1, 0.05, 0.5, 0.3), z(name, 0.16, 0.025, 0.5, 0.1),
                    z("Er will, dass ich ihm das Kraut aus dem Sumpf bringe.", 0.3, 0.025, 0.5, 0.42), z("Im alten Lager wartet er schon auf mich.", 0.335, 0.025, 0.5, 0.25)]
            f = quests.parse(page)["open"]
            self.assertEqual((f["by"], f["text"].startswith("Er will")), (name, True))
            quests.merge(liste := [{"id": 1, "title": f["title"], "by": name, "group": "", "text": "", "done": False}], {"list": [], "open": f}, 5)
            self.assertEqual(liste[0]["by"], name)

    def test_names_that_look_like_signs(self):
        for t in ("V Rising", "X Rebirth", "T REX", "Vault-101", "Area-51"):
            self.assertEqual(quests.heading(t), t)
        self.assertEqual([quests.heading(t) for t in ("V ! SIDE QUESTS -6", "! MAIN QUESTS", "QUESTS —12")], ["SIDE QUESTS", "MAIN QUESTS", "QUESTS"])
        for t, button in (("Dieb verfolgen", False), ("Spur verfolgen", False), ("LEER Verfolgen", True), ("O Show on Map", True), ("Tab Track Quest", True), ("Esc Show on Map", True)):
            self.assertEqual(bool(quests.BUTTONS.fullmatch(t)), button, t)

    def test_own_line_for_a_value(self):
        page = [z("A Time For Harvest", 0.1, 0.05, 0.6, 0.2), z("Find Treasure In The Landfill At The End", 0.3, 0.025, 0.5, 0.42),
                z("Difficulty: Hard", 0.335, 0.025, 0.64, 0.12), z("You gave the farmer strawberries and got a hint.", 0.5, 0.025, 0.5, 0.42)]
        self.assertTrue(quests.parse(page)["open"]["text"].startswith("Find Treasure In The Landfill At The End\nDifficulty: Hard\n"))

    def test_misread_once_in_the_middle(self):
        """Eine Zeile leuchtet gerade auf und wird einmal falsch gelesen: An ihrer Stelle steht in anderen Bildern die richtige."""
        def view(*names):
            return {"list": [{"title": t, "by": "", "group": ""} for t in names], "open": None, "seq": [(i, i > 0) for i in range(len(names))], "low": 0, "step": 0}
        liste, trip = [], quests.start()
        for middle in ("Salt Mine Location", "uzzæ", "Salt Mine Location"):
            quests.merge(liste, view("Vukah Ceremony", middle, "Obelisk Research"), 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual([q["title"] for q in liste], ["Vukah Ceremony", "Salt Mine Location", "Obelisk Research"])

    def test_other_tab_of_the_journal(self):
        """Gothic: Im zweiten Reiter stehen lauter andere Quests, nur eine hat einen Auftraggeber. Das Tagebuch ist trotzdem noch offen."""
        def tab(head, *quests_):
            out = [z(head, 0.14, 0.033, 0.4, 0.2)]
            for i, (t, by) in enumerate(quests_):
                out += [z(t, 0.274 + 0.1 * i, 0.022, 0.25, 0.3)] + ([z(by, 0.305 + 0.1 * i, 0.021 if "g" in by else 0.016, 0.25, 0.1)] if by else [])
            return out
        one = quests.parse(tab("NEUES LAGER", ("DAS BANDITENLAGER", "Lee"), ("STIMMT ETWAS NICHT?", "Lares"), ("DER SUMPF", "Isidro"), ("EIN STÜCK VOM KUCHEN", "Lares")))
        two = quests.parse(tab("DIE KOLONIE", ("KRIEGEREHRE", "Ur-Nazkrog"), ("DER GEWÄHLTE PFAD", ""), ("ULBERTS LAGERSCHUPPEN", ""), ("BESTIEN VON KHORINIS IV", "")))
        self.assertEqual([(q["title"], q["by"]) for q in two["list"]], [("KRIEGEREHRE", "Ur-Nazkrog"), ("DER GEWÄHLTE PFAD", ""),
                                                                        ("ULBERTS LAGERSCHUPPEN", ""), ("BESTIEN VON KHORINIS IV", "")])
        liste, trip = [], quests.start()
        quests.merge(liste, one, 5, trip=trip)
        self.assertTrue(quests.belongs(liste, two, trip))

    def test_text_scrolls_below_a_fixed_summary(self):
        """Gothic: Titel und Kurztext bleiben stehen, darunter scrollt der Text, seine oberste Zeile ist angeschnitten."""
        lead, parts = "Ich muss einen Weg in den Tempel finden.", [
            "Ich muss einen Weg in den Tempel des Schläfers finden.", "Ur-Shak hat angeboten, mich in ihrer Sprache zu unterrichten.",
            "Die Orks fordern, dass ich einen Zweikampf bestehe.", "Ich darf mich in ihrem Lager aufhalten und mit allen dort sprechen.",
            "Einer der Orks folgt mir anscheinend und lässt mich nicht aus den Augen.", "Sie sagt, ich muss zunächst Leben aus Tod formen."]
        top, middle, end = "\n\n".join([lead] + parts[:4]), f"{lead}\n\nas umu u sc etn ntc auszuretc en. " + "\n\n".join(parts[2:5]), "\n\n".join([lead] + parts[3:])
        whole, text = "\n\n".join([lead] + parts), ""
        for page in (top, middle, end, middle, top):          # bis ganz unten und wieder zurück
            text = quests.grown(text, {"title": "DER GEWÄHLTE PFAD", "by": "", "text": page})
        self.assertEqual(text, whole)
        page = {"title": "DER GEWÄHLTE PFAD", "by": "", "text": end.replace("Tod formen", "Tod ormen")}      # noch einmal, schlechter gelesen
        self.assertEqual(quests.grown(whole, page), whole)
        self.assertEqual(quests.grown(f"{lead}\n\n{parts[0]}", {"title": "X", "by": "", "text": "Ganz neuer Kurztext steht hier.\n\nUnd alles ist anders."}),
                         "Ganz neuer Kurztext steht hier.\n\nUnd alles ist anders.")

    def test_finished_tab(self):
        """Gothic: Der Reiter „Abgeschlossen“. Eine Quest ohne Auftraggeber ist dort keine Überschrift, und alle gelten als erledigt."""
        def tab(head, *quests_):
            out = [z(head, 0.14, 0.033, 0.4, 0.2)]
            for i, (t, by) in enumerate(quests_):
                out += [z(t, 0.27 + 0.1 * i, 0.022, 0.25, 0.3)] + ([z(by, 0.301 + 0.1 * i, 0.016, 0.25, 0.1)] if by else [])
            return out
        found = quests.parse(tab("ABGESCHLOSSEN", ("DAS ORKLAGER", "Ulf"), ("DIE FREIE MINE", "Torben"), ("NEUE LISTEN", ""), ("DAS BANNER DER BANNER", "Ulf")))
        self.assertEqual([(q["title"], q["group"]) for q in found["list"]],
                         [(t, "ABGESCHLOSSEN") for t in ("DAS ORKLAGER", "DIE FREIE MINE", "NEUE LISTEN", "DAS BANNER DER BANNER")])
        liste, trip = [], quests.start()
        quests.merge(liste, quests.parse(tab("NEUES LAGER", ("DAS ORKLAGER", "Ulf"), ("DER SUMPF", "Lee"), ("DIE LISTE", "Lares"))), 5, trip=trip)
        self.assertEqual((quests.finish(liste, trip)[0], [q["done"] for q in liste]), (3, [False] * 3))
        trip = quests.start()                                    # später noch einmal eingelesen
        quests.merge(liste, found, 6, trip=trip)
        self.assertEqual({q["title"]: q["done"] for q in liste}, {"DAS ORKLAGER": True, "DER SUMPF": False, "DIE LISTE": False, "DIE FREIE MINE": True,
                                                                  "NEUE LISTEN": True, "DAS BANNER DER BANNER": True})
        for title in ("NEUE LISTEN", "DER ALTE TURM"):           # die zweite war in keiner Liste zu sehen
            quests.merge(liste, {"list": [], "open": {"title": title, "by": "Abgeschlossen", "text": "Ich habe die Liste abgegeben."}}, 7, trip=trip)
        self.assertEqual([q["by"] for q in liste if q["title"] == "NEUE LISTEN"], [""])
        self.assertEqual(quests.finish(liste, trip)[0], 0)       # schon abgeschlossen: kommt gar nicht erst in die Liste
        self.assertEqual({q["title"]: q["done"] for q in liste}, {"DAS ORKLAGER": True, "DER SUMPF": False, "DIE LISTE": False})

    def test_tabs_read_with_different_height(self):
        """Gothic, Werte aus der Aufnahme: Zwei der vier Reiter sind höher gelesen, stehen aber auf derselben Grundlinie."""
        rows = [("wi TE", 0.759, 0.059, 0.082, 0.03), ("GLO", 0.568, 0.069, 0.038, 0.02), ("INVi TAR", 0.193, 0.059, 0.121, 0.03), ("STS", 0.438, 0.069, 0.037, 0.02),
                ("ABGESCHLOSSEN", 0.373, 0.141, 0.307, 0.033), ("DAS ORKLAGER", 0.254, 0.273, 0.194, 0.023), ("Ur-Shak", 0.254, 0.304, 0.105, 0.018),
                ("DIE BEFREIUNG DER MINE", 0.254, 0.371, 0.427, 0.023), ("Gorn", 0.255, 0.403, 0.063, 0.017),
                ("NEUE LOYALITÄTEN", 0.254, 0.466, 0.253, 0.028), ("DAS BANNER DER BANNER", 0.254, 0.562, 0.345, 0.023), ("Ur-Shak", 0.254, 0.593, 0.105, 0.018)]
        found = quests.parse([z(t, y, h, x, w) for t, x, y, w, h in rows])["list"]
        self.assertEqual([(q["title"], q["group"]) for q in found], [
            (t, "ABGESCHLOSSEN") for t in ("DAS ORKLAGER", "DIE BEFREIUNG DER MINE", "NEUE LOYALITÄTEN", "DAS BANNER DER BANNER")])

    def test_heading_once_read_as_quest(self):
        """Die Mehrheit der Bilder entscheidet: Eine Überschrift, die in einem Bild als Quest gelesen wurde, bleibt eine Überschrift."""
        names = ["DER SUMPF", "DIE LISTE", "DER ALTE TURM"]
        def pic(group, *titles):
            return {"list": [{"title": t, "by": "", "group": group} for t in titles], "open": None, "low": 0.9, "step": 0.1, "left": 0.25,
                    "seq": [(group, False)] + [(i, True) for i in range(len(titles))]}
        good, bad = pic("NEUES LAGER", *names), pic("MENÜ", "NEUES LAGER", *names)
        for order in ((good, bad, good, good), (bad, good, good, good)):
            liste, trip = [], quests.start()
            for i, found in enumerate(order):
                quests.merge(liste, found, 5 + i, trip=trip)
            quests.finish(liste, trip)
            self.assertEqual([(q["title"], q["group"]) for q in liste], [(t, "NEUES LAGER") for t in names])

    def test_giver_while_a_row_lights_up(self):
        """Gothic, Werte aus der Aufnahme: Unter der leuchtenden Zeile fehlt der Name, die anderen bleiben Auftraggeber."""
        rows = [("ABGESCHLOSSEN", 0.373, 0.141, 0.033), ("DAS ORKLAGER", 0.254, 0.273, 0.023), ("Ur-Shak", 0.254, 0.304, 0.018), ("DIE BEFREIUNG DER MINE", 0.254, 0.371, 0.023),
                ("DIE MINECRAWLER-RÜSTUNG", 0.254, 0.465, 0.028), ("Wolf", 0.254, 0.5, 0.018), ("DER KREIS DES WASSERS", 0.254, 0.567, 0.023), ("Saturas", 0.255, 0.599, 0.017),
                ("BEI DEN SÖLDNERN", 0.254, 0.661, 0.027), ("Lee", 0.255, 0.697, 0.017), ("NEUE LOYALITÄTEN", 0.254, 0.766, 0.028),
                ("DAS BANNER DER BANNER", 0.254, 0.862, 0.023), ("Ur-Shak", 0.254, 0.893, 0.018)]
        found = quests.parse([z(t, y, h, x, 0.3) for t, x, y, h in rows])["list"]
        self.assertEqual([(q["title"], q["by"]) for q in found], [
            ("DAS ORKLAGER", "Ur-Shak"), ("DIE BEFREIUNG DER MINE", ""), ("DIE MINECRAWLER-RÜSTUNG", "Wolf"), ("DER KREIS DES WASSERS", "Saturas"),
            ("BEI DEN SÖLDNERN", "Lee"), ("NEUE LOYALITÄTEN", ""), ("DAS BANNER DER BANNER", "Ur-Shak")])

    @staticmethod
    def rows(head, *quests_, y=0.27):
        """Überschrift in der Mitte, darunter Quests mit oder ohne Auftraggeber"""
        out = [z(head, y - 0.13, 0.033, 0.4, 0.2)] if head else []
        for i, (t, by) in enumerate(quests_):
            out += [z(t, y + 0.1 * i, 0.022, 0.25, 0.3)] + ([z(by, y + 0.031 + 0.1 * i, 0.016, 0.25, 0.1)] if by else [])
        return out

    @staticmethod
    def centred(page, *names, big=0):
        """Rechtsbündige Liste, in der die Quest in der Mitte größer steht, daneben die angewählte. names: (Titel, Helligkeit)"""
        out = [z("QUESTS", 0.08, 0.034, 0.2, 0.06), z("GENERAL STATS", 0.08, 0.032, 0.45, 0.11), z("SYSTEM", 0.08, 0.032, 0.75, 0.06)]
        for i, (t, ink) in enumerate(names):
            w = 0.0055 * len(t) * (1.7 if i == big else 1)
            out.append(dict(z(t, 0.3 + 0.09 * i, 0.037 if i == big else 0.021, 0.281 - w, w), ink=ink))
        return out + [z(page, 0.2, 0.032, 0.58, 0.16), z("Der Text zu " + page.title() + " ist lang genug für eine Zeile", 0.27, 0.043, 0.356, 0.59),
                      z("und eine zweite, damit es Fließtext ist, wie im Spiel.", 0.32, 0.043, 0.356, 0.56)]

    def test_selected_quest_is_larger(self):
        """Nur die Quest in der Mitte ist groß: Die kleine darunter ist trotzdem eine eigene Quest, nicht ihr Auftraggeber."""
        names = [("LIVE ANOTHER LIFE", 160), ("UNBOUND", 160), ("THE GOLDEN CLAW", 160)]
        for n in (2, 3):
            for big in range(n):
                for page in range(n):
                    found = quests.parse(self.centred(names[page][0], *names[:n], big=big))
                    self.assertEqual([(q["title"], q["by"], q["group"]) for q in found["list"]], [(t, "", "") for t, _ in names[:n]], (n, big, page))
        found = quests.parse([z("DAS LAGER", 0.3, 0.037, 0.1, 0.18), z("Lee", 0.36, 0.021, 0.1, 0.18)] + self.centred("DAS LAGER")[3:])
        self.assertEqual([(q["title"], q["by"]) for q in found["list"]], [("DAS LAGER", "Lee")])         # linksbündig: der Auftraggeber

    def read(self, liste, *views):
        """views: (Titel der Seite, Zeilen ...) -> [(Titel, Auftraggeber, erledigt)]"""
        trip = quests.start()
        for v in views:
            quests.merge(liste, quests.parse(self.centred(v[0], *v[1:]) if v[0] else self.centred("", *v[1:])[:-3]), 5, trip=trip)
        quests.finish(liste, trip)
        return [(q["title"], q["by"], q["done"]) for q in liste]

    def test_greyed_out_quests_are_finished(self):
        """Erledigte stehen dunkler unten in derselben Liste. Sicher ist das erst, wenn eine auch angewählt dunkler ist als andere."""
        a, b, c, d = "LIVE ANOTHER LIFE", "UNBOUND", "A SECOND CHANCE", "THE GOLDEN CLAW"
        one, two = (a, (a, 253), (c, 64)), (c, (a, 157), (c, 98))
        self.assertEqual(self.read([], one), [(a, "", False), (c, "", False)])            # hier ist nur die angewählte heller
        for views in ((one, two), (two, one), (two, one, one)):
            self.assertEqual(self.read([], *views), [(a, "", False)], views)
        three = (a, (a, 253), (b, 157), (c, 64), (d, 66)), (c, (a, 157), (b, 157), (c, 98), (d, 65))         # d nie angewählt, aber genauso dunkel wie c
        self.assertEqual(self.read([], *three), [(a, "", False), (b, "", False)])

    def test_open_quest_is_not_greyed_out(self):
        a, b, c, d, e = "LIVE ANOTHER LIFE", "UNBOUND", "A SECOND CHANCE", "THE GOLDEN CLAW", "BLEAK FALLS BARROW"
        for views in (((c, (a, 253), (b, 157), (c, 157)), (a, (a, 253), (b, 157), (c, 157))),                # Maus schon auf einer anderen, die Seite noch nicht
                      ((a, (a, 253), (b, 157), (c, 150), (d, 110), (e, 100)), (e, (a, 100), (b, 110), (c, 150), (d, 157), (e, 253))),      # zum Rand hin blasser
                      ((b, (a, 157), (b, 253), (c, 157)), (c, (a, 157), (b, 157), (c, 253))),
                      ((a, (a, 98), (b, 157), (c, 157)), (b, (a, 64), (b, 253), (c, 157)))):                 # dunkel über hell: etwas anderes
            names = [n for n, _ in views[0][1:]]
            self.assertEqual(self.read([], *views), [(n, "", False) for n in names], views)

    def test_known_quest_becomes_greyed_out(self):
        a, b, c = "LIVE ANOTHER LIFE", "UNBOUND", "A SECOND CHANCE"
        one, two = (a, (a, 253), (c, 64)), (c, (a, 157), (c, 98))
        liste = [{"id": 1, "title": a, "by": c, "group": "", "text": "", "done": False, "listed": True},
                 {"id": 2, "title": c, "by": "", "group": "", "text": "", "done": False}]
        self.assertEqual(self.read(liste, one, two), [(a, "", False), (c, "", True)])
        for views in ((one,), (two,), (("", (a, 157), (c, 64)),), (one, two)):
            self.assertEqual(self.read(liste, *views), [(a, "", False), (c, "", True)], views)
        liste[1]["done"] = False                 # der Spieler holt sie zurück
        liste[1].pop("gone")
        for views in ((("", (a, 157), (c, 64)),), (one, two)):
            self.assertFalse(self.read(liste, *views)[1][2], views)
        self.assertEqual(self.read([dict(q, done=True, gone=True, grey=True) if q["title"] == c else q for q in liste],         # wieder offen, eine andere ist erledigt
                                   (b, (a, 157), (c, 157), (b, 98)), (a, (a, 253), (c, 157), (b, 64))), [(a, "", False), (c, "", False)])

    def test_right_aligned_list_with_givers(self):
        page = self.centred("WOLF HUNT")[3:]
        lines = [z(t, y, h, 0.281 - 0.008 * len(t), 0.008 * len(t)) for i, (q, by) in enumerate((("WOLF HUNT", "Old Anna"), ("THE DEEP WELL", "Bram"), ("LOST HELMET", "Cora Miller")))
                 for t, y, h in ((q, 0.3 + 0.1 * i, 0.024), (by, 0.332 + 0.1 * i, 0.02 * 0.78))]
        self.assertEqual([(q["title"], q["by"]) for q in quests.parse(lines + page)["list"]], [(q["title"], q["by"]) for q in quests.parse(lines)["list"]])
        found = quests.parse([z("WOLF HUNT", 0.3, 0.037, 0.181, 0.1), z("ANNA", 0.35, 0.021, 0.241, 0.04)] + page)
        self.assertEqual([(q["title"], q["by"]) for q in found["list"]], [("WOLF HUNT", "ANNA")])         # so dicht darunter steht nur der Auftraggeber

    def test_heading_in_centred_list(self):
        lines = self.centred("UNBOUND", ("SIDE QUESTS", 160), ("UNBOUND", 160), ("THE GOLDEN CLAW", 160))
        self.assertEqual([(q["title"], q["group"]) for q in quests.parse(lines)["list"]], [("UNBOUND", "SIDE QUESTS"), ("THE GOLDEN CLAW", "SIDE QUESTS")])

    def test_giver_named_like_quest(self):
        liste = [{"id": 1, "title": "WOLF HUNT", "by": "Riverwood", "group": "", "text": "", "done": False, "listed": True}]
        quests.merge(liste, quests.parse([z("WOLF HUNT", 0.2, 0.03), z("OLD WELL", 0.3, 0.03), z("RIVERWOOD", 0.4, 0.03)]), 5)
        self.assertEqual(liste[0]["by"], "Riverwood")

    def test_capitals_that_look_like_small_letters(self):
        for read, want in (("anything USefUI anymore", "anything useful anymore"), ("Jail WOUId do. WOUId you", "Jail would do. Would you"), ("I' ve seen, they' ll", "I've seen, they'll"),
                           ("die UFOs und VIPs", "die UFOs und VIPs"), ("XVIII", "XVIII"), ("SOS", "SOS"), ("CDs", "CDs"), ("McDONALD", "McDONALD"), ("LIVE ANOTHER LIFE", "LIVE ANOTHER LIFE"),
                           ("COUSCOUS", "COUSCOUS"), ("iVIVOX", "iVIVOX"), ("XIIIth", "XIIIth"), ("SUVs", "SUVs"), ("CSIs", "CSIs"), ("Die CSUler", "Die CSUler")):
            self.assertEqual(quests.clean(read), want)

    def test_spaced_label(self):
        page = [*self.centred("UNBOUND")[3:], z("OBJ ECTIVES", 0.46, 0.032, 0.61, 0.1), z("Make your way to the keep", 0.58, 0.043, 0.378, 0.3)]
        self.assertIn("\nOBJECTIVES\n", quests.parse(page)["open"]["text"])
        page = [page[0], z("OBJ ECTIVES", 0.235, 0.02, 0.58, 0.1), *page[1:3]]
        self.assertEqual(quests.parse(page)["open"]["by"], "")

    def test_quest_named_like_heading(self):
        """„Neue Aufgaben“ kann eine Quest sein, „Neue Quests“ nicht."""
        for name, quest in (("NEUE AUFGABEN", True), ("WEITERE AUFGABEN", True), ("OTHER TASKS", True), ("NEW MISSIONS", True), ("NEUE QUESTS", False)):
            lines = (self.rows("MAIN QUESTS", ("WOLF HUNT", "Anna"), ("OLD WELL", "Bram"), (name, ""), ("LOST HELM", "Cora"), y=0.2)
                     + self.rows("SIDE QUESTS", ("RED BARN", "Dora"), y=0.75))
            titles = [q["title"] for q in quests.parse(lines)["list"]]
            self.assertEqual((name in titles, "LOST HELM" in titles), (quest, True), name)

    def test_quest_without_giver_moves_up(self):
        """Unten steht sie als Quest da, nach dem Scrollen in der Mitte wie eine Überschrift. Sie bleibt eine Quest."""
        a = quests.parse(self.rows("", ("DER SUMPF", "Lee"), ("DIE LISTE", "Lares"), ("DER TURM", "Ulf"), ("NEUE LISTEN", "")))
        b = quests.parse(self.rows("", ("DIE LISTE", "Lares"), ("DER TURM", "Ulf"), ("NEUE LISTEN", ""), ("DAS BANNER", "Gorn")))
        liste, trip = [], quests.start()
        for found in (a, b, b, b):
            quests.merge(liste, found, 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual([(q["title"], q["group"]) for q in liste], [(t, "") for t in ("DER SUMPF", "DIE LISTE", "DER TURM", "NEUE LISTEN", "DAS BANNER")])

    def test_finished_tab_leaves_the_others_alone(self):
        three = (("DER SUMPF", "Lee"), ("DIE LISTE", "Lares"), ("DER TURM", "Ulf"))
        active, closed = quests.parse(self.rows("NEUES LAGER", *three)), quests.parse(self.rows("ABGESCHLOSSEN", three[0], three[2]))
        plain = quests.parse(self.rows("", *three))
        liste = []
        def read(found):
            trip = quests.start()
            quests.merge(liste, found, 5, trip=trip)
            quests.finish(liste, trip)
            return [q["done"] for q in liste]
        read(active)
        self.assertEqual(read(closed), [True, False, True])      # die zwischen den beiden ist noch offen
        liste[0]["done"] = False                                 # zurückgeholt wie in keep.change
        liste[0].pop("gone")
        self.assertEqual(read(closed), [False, False, True])     # von Hand entschieden
        self.assertEqual(read(plain)[0], False)                  # auch ohne sichtbare Überschrift
        liste.clear()
        read(active)
        liste[2]["done"] = True                                  # selbst abgehakt
        read(closed)
        self.assertEqual(read(active), [False, False, True])     # DER SUMPF hatte das Einlesen abgehakt, sie ist doch noch da

    def test_same_quest_open_and_finished(self):
        """Wiederholbare Quest: Sie steht in einem Bild offen und noch einmal unter „Completed“."""
        found = {"list": [{"title": t, "by": "", "group": g} for t, g in (("Daily Patrol", "ACTIVE"), ("Old Well", "ACTIVE"), ("Daily Patrol", "COMPLETED"))],
                 "open": None, "seq": [("ACTIVE", False), (0, True), (1, True), ("COMPLETED", True), (2, True)], "low": 0.6, "step": 0.1, "left": 0.2}
        liste, trip = [], quests.start()
        quests.merge(liste, found, 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual([(q["title"], q["done"]) for q in liste], [("Daily Patrol", False), ("Old Well", False)])
        names = [("Wolf Hunt", "Anna"), ("Old Well", "Bram"), ("Lost Helm", "Cora")]        # erst nach dem Scrollen zu sehen
        liste, trip = [], quests.start()
        for found in (quests.parse(self.rows("ACTIVE", *names)), quests.parse(self.rows("COMPLETED", names[0], names[2], ("The Mill", "Dora")))):
            quests.merge(liste, found, 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual([(q["title"], q["done"], q["group"]) for q in liste], [(t, False, "ACTIVE") for t, _ in names])

    def test_headings_like_titles_below_a_page_title(self):
        page = self.rows("JOURNAL", ("Main Quests", ""), ("Wolf Hunt", "Anna"), ("Old Well", "Bram"), ("Side Quests", ""), ("Lost Helm", "Cora"))
        self.assertEqual([(q["title"], q["group"]) for q in quests.parse(page)["list"]],
                         [("Wolf Hunt", "Main Quests"), ("Old Well", "Main Quests"), ("Lost Helm", "Side Quests")])

    def test_headings_of_other_groups(self):
        for name in ("COMPLETED QUESTS", "ABGESCHLOSSENE AUFGABEN", "ABGESCHLOSSEN", "FAILED QUESTS", "COMPANION QUESTS", "TRACKED QUESTS", "SECONDARY MISSIONS", "WEITERE QUESTS"):
            page = self.rows("JOURNAL", ("MAIN QUESTS", ""), ("WOLF HUNT", "Anna"), ("OLD WELL", "Bram"), (name, ""), ("LOST HELM", "Cora"))
            self.assertEqual([(q["title"], q["group"]) for q in quests.parse(page)["list"]],
                             [("WOLF HUNT", "MAIN QUESTS"), ("OLD WELL", "MAIN QUESTS"), ("LOST HELM", name)])

    COUNTED = [z("TRACKED QUEST", 0.025, 0.018, 0.077, 0.09), z("Find the baker", 0.061, 0.026, 0.117, 0.16),
               z("V ! MAIN QUESTS", 0.136, 0.02, 0.04, 0.132), z("— 2 (Inactive)", 0.135, 0.02, 0.177, 0.07), z("Wolf Hunt", 0.187, 0.02, 0.12, 0.2), z("Old Mill by the river", 0.244, 0.025, 0.12, 0.13),
               z("V ! SIDE QUESTS", 0.422, 0.02, 0.04, 0.127), z("— o (Inactive)", 0.421, 0.02, 0.172, 0.07), z("You currently don't have any unfinished Side Quests", 0.461, 0.019, 0.08, 0.285),
               z("V C!) MISSED QUESTS", 0.502, 0.033, 0.04, 0.146), z("— 1 (Active)", 0.508, 0.02, 0.192, 0.062), z("Find the baker", 0.559, 0.026, 0.113, 0.16),
               z("V COMPLETED", 0.624, 0.02, 0.065, 0.097), z("— 10", 0.627, 0.014, 0.167, 0.023)]

    def test_headings_with_count_and_state(self):
        f = quests.parse(self.COUNTED)
        self.assertEqual([(q["title"], q["group"]) for q in f["list"]],
                         [("Find the baker", "TRACKED QUEST"), ("Wolf Hunt", "MAIN QUESTS"), ("Old Mill by the river", "MAIN QUESTS"), ("Find the baker", "MISSED QUESTS")])
        kept = []
        quests.merge(kept, f, 1)
        self.assertEqual([(q["title"], q["group"]) for q in kept], [("Find the baker", "MISSED QUESTS"), ("Wolf Hunt", "MAIN QUESTS"), ("Old Mill by the river", "MAIN QUESTS")])

    def test_group_with_its_own_name_after_an_empty_one(self):
        names = ["The Lost Ring", "A Debt Repaid", "Night Work"]
        page = [z(t, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(t)) for i, t in enumerate(["Main Quests — 0", "Thieves Guild Quests — 3", *names])]
        self.assertLessEqual(set(names), {q["title"] for q in quests.parse(page)["list"]})

    def test_titles_that_sound_like_a_hint(self):
        for t in ("Keine halben Aufgaben", "Keine leichten Missionen"):
            page = [z(n, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(n)) for i, n in enumerate(["Die alte Mühle", t, "Der Turm"])]
            self.assertIn(t, [q["title"] for q in quests.parse(page)["list"]])
        for t in ("Keine Quests", "Keine aktiven Aufgaben", "Du hast derzeit keine offenen Nebenquests.", "Keine Aufgaben vorhanden", "No active quests", "You don't have any quests"):
            self.assertTrue(quests.NONE.fullmatch(t), t)

    def test_short_page_with_the_text_above_the_label(self):
        for rest in (["REWARDS", "100 Gold"], ["OBJECTIVE", "Search the mill"]):
            names = ["The Miller", "Find the missing miller near the river.", *rest]
            f = quests.parse([z(t, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(t)) for i, t in enumerate(names)])
            self.assertEqual((f["open"] or {}).get("title"), "The Miller", rest)
            self.assertEqual(f["list"], [])

    def test_hints_below_an_empty_group(self):
        for hint in (["There are no quests here."], ["Complete quests to see them here."], ["You currently don't have any", "active side quests."]):
            names = ["Main Quests — 1", "Wolf Hunt", "Completed — 0", *hint, "Side Quests — 1", "Old Mill"]
            f = quests.parse([z(t, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(t)) for i, t in enumerate(names)])
            self.assertEqual([q["title"] for q in f["list"]], ["Wolf Hunt", "Old Mill"], hint)
        for t in ("Keine erledigten Aufgaben", "Keine verpassten Quests", "Keine beendeten Missionen", "No missed quests", "No failed quests"):
            self.assertTrue(quests.NONE.fullmatch(t), t)

    def test_cut_title_is_no_sentence(self):
        names = ["Main Quests", "The Long Road to the Sunken Capital...", "Rewards", "Night Work", "Lost Ring"]
        f = quests.parse([z(t, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(t)) for i, t in enumerate(names)])
        self.assertIsNone(f["open"])
        self.assertLessEqual({"Night Work", "Lost Ring"}, {q["title"] for q in f["list"]})

    def test_list_below_tasks_is_no_page(self):
        page = [z(t, 0.1 + 0.06 * i, 0.02, 0.1, 0.012 * len(t)) for i, t in enumerate(["Tasks", "The Disappearance of the Miller", "Lost Ring", "Night Work"])]
        f = quests.parse(page)
        self.assertIsNone(f["open"])
        self.assertLessEqual({"The Disappearance of the Miller", "Lost Ring", "Night Work"}, {q["title"] for q in f["list"]})

    def test_counted(self):
        for t, name, n in (("V ! MAIN QUESTS 4 (Inactive)", "MAIN QUESTS", 4), ("V C!) MISSED QUESTS I (Active)", "MISSED QUESTS", 1), ("SIDE QUESTS o (Inactive)", "SIDE QUESTS", 0),
                           ("COMPLETED — 10", "COMPLETED", 10), ("Nebenquests (3)", "Nebenquests", 3), ("Aktive Quests: 12", "Aktive Quests", 12)):
            self.assertEqual(quests.counted(t), (name, n), t)
        for t in ("MAIN QUESTS", "Main Quest 1", "Main Quest I", "Side Quests II", "Wolf Hunt 3", "The Last Quest 2", "Collect 5 (optional)", "Chapter 4 (Active)"):
            self.assertIsNone(quests.counted(t), t)

    def test_nothing_to_do_in_other_words(self):
        for t in ("Derzeit keine Nebenquests vorhanden", "No active quests", "You don't have any quests"):
            page = [z("Main Quests", 0.05, 0.03), z("Wolf Hunt", 0.1, 0.03), z("Old Mill", 0.15, 0.03), z("Side Quests", 0.2, 0.03), z(t, 0.25, 0.03)]
            self.assertEqual([q["title"] for q in quests.parse(page)["list"] if q["title"] not in ("Main Quests", "Side Quests")], ["Wolf Hunt", "Old Mill"], t)
        for t in ("No Quest for the Wicked", "Keine Aufgabe für Feiglinge", "No Quests Barred"):
            self.assertIn(t, [q["title"] for q in quests.parse([z("Wolf Hunt", 0.1, 0.03), z("Old Mill", 0.15, 0.03), z(t, 0.2, 0.03)])["list"]])

    def test_short_page_beside_the_list(self):
        page = [z("Find the baker", 0.06, 0.038, 0.6, 0.24), z("OBJECTIVE", 0.33, 0.018, 0.687, 0.062), z("Talk to the baker", 0.354, 0.02, 0.639, 0.16), z("Difficulty: Easy", 0.397, 0.025, 0.665, 0.1),
                z("New adventures await!", 0.492, 0.021, 0.498, 0.164), z("World Quest - Has already been completed by another character in this world.", 0.87, 0.019, 0.506, 0.424),
                z("Stop Tracking", 0.924, 0.026, 0.686, 0.1)]
        f = quests.parse(self.COUNTED + page)
        self.assertEqual((f["open"]["title"], f["open"]["text"].split("\n")[:3], len(f["list"])), ("Find the baker", ["OBJECTIVE", "Talk to the baker", "Difficulty: Easy"], 4))
        self.assertIn("New adventures await!", f["open"]["text"])

    def test_titles_that_sound_like_headings(self):
        names = [("Wolf Hunt", "Anna"), ("The Last Quest", ""), ("Old Well", "Bram"), ("Suicide Mission", ""), ("Lost Helm", "Cora")]
        self.assertEqual([(q["title"], q["by"]) for q in quests.parse(self.rows("JOURNAL", *names))["list"]], names)
        for name in ("ALTE AUFGABEN", "UNFINISHED TASKS"):
            names = [("DER SUMPF", "Lee"), ("DIE LISTE", "Lares"), (name, ""), ("DER TURM", "Ulf")]
            self.assertEqual([(q["title"], q["by"]) for q in quests.parse(self.rows("NEUES LAGER", *names))["list"]], names)

    def test_mark_beside_a_title_is_not_part_of_it(self):
        page = self.rows("", ("Wolf Hunt", ""), ("Old Well", "")) + [z("Lost Helm in the Forest", 0.47, 0.022, 0.25, 0.5)]
        self.assertIn("Wolf Hunt", [q["title"] for q in quests.parse(page + [z("NEW", 0.27, 0.022, 0.6, 0.05)])["list"]])

    def test_new_goal_below_the_same_summary(self):
        lead = "Die Wölfe im Tal machen den Bauern seit Wochen zu schaffen."
        story = "Anna wohnt am Rand des Dorfes und hat schon viele Jäger losgeschickt. Keiner von ihnen ist zurückgekommen, und der Winter steht vor der Tür."
        old = f"{lead}\n\nBring fünf Felle zu Anna, die am Tor auf dich wartet, bevor die Sonne untergeht. {story}"
        for goal in ("Anna hat die Felle, jetzt sprich mit Bram.", "Sprich jetzt mit Bram in der Taverne am See!"):
            new = f"{lead}\n\n{goal} {story}"
            self.assertEqual(quests.grown(old, {"title": "WÖLFE", "by": "", "text": new}), new)

    def test_scrolling_back_up_keeps_the_end(self):
        """Der untere Teil wurde zuerst gelesen, die neue Lesung beginnt mit einem ganzen Satz darüber."""
        a, b, c = ("Ich soll die Wölfe im Tal vertreiben, bevor der Winter kommt.", "Anna wohnt am Rand des Dorfes und hat schon viele Jäger losgeschickt.",
                   "Keiner von ihnen ist bisher zurückgekommen, sagt der Wirt.")
        for title in ("", "WÖLFE"):
            self.assertEqual(quests.grown(f"{b} {c}", {"title": title, "by": "", "text": f"{a} {b}"}), f"{a} {b} {c}")

    def test_row_read_in_pieces(self):
        page = [z(t, 0.2 + 0.1 * i, 0.022, 0.25, 0.3) for i, t in enumerate(("DER GEWÄHLTE PFAD", "ULBERTS LAGERSCHUPPEN", "DAS BANDITENLAGER"))]
        page += [z("BES", 0.501, 0.022, 0.25, 0.04), z("IEN VON KHORINIS", 0.5, 0.022, 0.31, 0.2)]
        self.assertEqual([q["title"] for q in quests.parse(page)["list"]][-2:], ["DAS BANDITENLAGER", "BES IEN VON KHORINIS"])

    def test_new_quest_while_reading_stays(self):
        def view(*names):
            return {"list": [{"title": t, "by": "", "group": ""} for t in names], "open": None, "seq": [(i, i > 0) for i in range(len(names))], "low": 0, "step": 0}
        old, new = ["Vukah Ceremony", "Salt Mine Location", "Obelisk Research"], ["Vukah Ceremony", "Der alte Turm", "Salt Mine Location", "Obelisk Research"]
        liste, trip = [], quests.start()
        for names in (old, old, new):
            quests.merge(liste, view(*names), 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual([q["title"] for q in liste], new)
        liste, trip = [], quests.start()             # beide Fassungen nur einmal gelesen: Keine widerlegt die andere
        for middle in ("Salt Mine Location", "Der alte Turm"):
            quests.merge(liste, view("Vukah Ceremony", middle, "Obelisk Research"), 5, trip=trip)
        quests.finish(liste, trip)
        self.assertEqual(len(liste), 4)

    def test_title_is_not_spoiled_by_the_list(self):
        for times, text in ((1, "It is deep in the mine."), (2, "The mines are near, deep in the mine.")):       # nur einmal so gelesen, oder der Text kennt beides
            liste, trip = [], quests.start()
            f = {"list": [{"title": "The Lost Mine", "by": "", "group": ""}], "open": {"title": "The Lost Mines", "by": "", "text": text}, "seq": [(0, False)], "low": 0, "step": 0}
            for _ in range(times):
                quests.merge(liste, f, 5, trip=trip)
            quests.finish(liste, trip)
            self.assertEqual([q["title"] for q in liste], ["The Lost Mines"])

    def test_colon_inside_a_sentence(self):
        page = [z("The Old Tower", 0.1, 0.05, 0.6, 0.2), z("The caretaker of the old tower had only one single", 0.3, 0.025, 0.5, 0.42),
                z("Wish: nobody should ever enter the lower halls again.", 0.335, 0.025, 0.5, 0.42)]
        self.assertNotIn("\n", quests.parse(page)["open"]["text"])

    def test_title_as_the_text_spells_it(self):
        for text, title in (("Gormander's Treasure is hidden here.", "Gormander's Gardens"), ("Find the hidden treasure.", "Gormanderrs Gardens")):
            liste, trip = [], quests.start()
            f = {"list": [{"title": "Gormander's Gardens", "by": "", "group": ""}], "open": {"title": "Gormanderrs Gardens", "by": "", "text": text}, "seq": [(0, False)], "low": 0, "step": 0}
            for _ in range(2):
                quests.merge(liste, f, 5, trip=trip)
            quests.finish(liste, trip)
            self.assertEqual([q["title"] for q in liste], [title])

    def test_short_task_under_a_label(self):
        """„OBJECTIVE“ und eine kurze Aufgabe unter dem Titel sind kein Auftraggeber, „REWARDS“ über Bildern steht nicht im Text."""
        page = [z("Obelisk Research", 0.1, 0.05, 0.6, 0.2), z("REWARDS", 0.16, 0.015, 0.67, 0.06), z("OBJECTIVE", 0.33, 0.015, 0.67, 0.06),
                z("Read The Obelisk", 0.36, 0.025, 0.62, 0.16), z("Difficulty: Easy", 0.4, 0.025, 0.64, 0.12),
                z("Notes from the researcher detail the location of obelisks", 0.55, 0.025, 0.5, 0.42),
                z("in the Revelwood and in the highlands. Read them all!", 0.585, 0.025, 0.5, 0.4)]
        f = quests.parse(page)["open"]
        self.assertEqual((f["title"], f["by"]), ("Obelisk Research", ""))
        self.assertEqual(f["text"], "OBJECTIVE\nRead The Obelisk\nDifficulty: Easy\n\nNotes from the researcher detail the location of obelisks "
                                    "in the Revelwood and in the highlands. Read them all!")

    def test_journal_with_arrows_counts_and_buttons(self):
        """Wie in Enshrouded: Pfeil, Symbol und Anzahl an der Gruppe, Haken hinter der Aufgabe, Tasten unter dem Text."""
        left = [z("V ! MAIN QUESTS", 0.1, 0.03, 0.02, 0.2), z("Claim A Spot", 0.16, 0.03, 0.07, 0.2), z("The Alchemist' s Rumors", 0.22, 0.03, 0.07, 0.2),
                z("V ! SIDE QUESTS -6", 0.3, 0.03, 0.02, 0.2), z("Obelisk Research", 0.36, 0.03, 0.07, 0.2), z("Salt Mine Location", 0.42, 0.03, 0.07, 0.2)]
        right = [z("Salt Mine Location", 0.1, 0.05, 0.5, 0.3), z("Reach The Mine And Acquire The Salt s/", 0.2, 0.03, 0.5, 0.4),
                 z("The Hunter has given the location of a nearby salt mine.", 0.3, 0.03, 0.5, 0.45), z("Salt is required to preserve the fur.", 0.34, 0.03, 0.5, 0.4),
                 z("O Show on Map", 0.8, 0.03, 0.7, 0.1), z("G View referenced Lore", 0.801, 0.03, 0.85, 0.1), z("LEER", 0.802, 0.03, 0.5, 0.03), z("Stop Tracking", 0.803, 0.03, 0.55, 0.1)]
        f = quests.parse(left + right)
        self.assertEqual([(q["title"], q["group"]) for q in f["list"]], [("Claim A Spot", "MAIN QUESTS"), ("The Alchemist's Rumors", "MAIN QUESTS"),
                                                                        ("Obelisk Research", "SIDE QUESTS"), ("Salt Mine Location", "SIDE QUESTS")])
        self.assertEqual(f["open"]["text"], "☑ Reach The Mine And Acquire The Salt\n\nThe Hunter has given the location of a nearby salt mine. "
                                            "Salt is required to preserve the fur.")
        self.assertEqual([quests.heading(t) for t in ("A NEW HOPE", "MISC", "Kapitel - 2", "I Ging")], ["A NEW HOPE", "MISC", "Kapitel - 2", "I Ging"])

    def test_spelling_from_the_hints_stays(self):
        q = [{"id": 1, "title": "Der Krauthändler", "by": "", "group": "", "text": "", "done": False, "named": True}]
        quests.merge(q, {"list": [], "open": {"title": "DER KRAUTUÄNDLER", "by": "", "text": "Baal Isidro hat Kraut."}}, 9)
        self.assertEqual((len(q), q[0]["title"], q[0]["text"]), (1, "Der Krauthändler", "Baal Isidro hat Kraut."))

    def test_heading_ends_the_section_before(self):
        rows = [z("A Crow", 0.1, 0.04), z("FAILED OBJECTIVES", 0.2, 0.03), dict(z("Find the old tower in the woods.", 0.25, 0.03, 0.1, 0.6), mark="☐"),
                z("Optional Objectives", 0.29, 0.03), dict(z("Ask the guard.", 0.33, 0.03), mark="☐")]
        self.assertEqual(quests.detail(rows, [{"title": "A Crow"}])["text"],
                         "FAILED OBJECTIVES\n☒ Find the old tower in the woods.\nOptional Objectives\n☐ Ask the guard.")

    def test_last_words_of_a_sentence_are_no_heading(self):
        rows = [z("Der Turm", 0.1, 0.04), z("Ich helfe dem Wächter gern noch bei", 0.2, 0.03, 0.1, 0.6), z("seine Aufgaben.", 0.24, 0.03)]
        self.assertEqual(quests.detail(rows, [{"title": "Der Turm"}])["text"], "Ich helfe dem Wächter gern noch bei seine Aufgaben.")

    def test_heading_across_both_columns(self):
        rows = [z("TAGEBUCH DER AUFGABEN", 0.02, 0.05, 0.1, 0.8), z("Der erste Auftrag", 0.1, 0.03, 0.02, 0.2), z("Der zweite Auftrag", 0.2, 0.03, 0.02, 0.2)]
        f = quests.parse(rows + [dict(r, x=r["x"] * 0.6 + 0.35, w=r["w"] * 0.6) for r in PAGE])
        self.assertEqual(([q["title"] for q in f["list"]], f["open"]["title"]), (["Der erste Auftrag", "Der zweite Auftrag"], "DAS BANDITENLAGER"))

    def test_menu_tabs_above_the_list(self):
        """Gothic 1 Remake, wie am 29.12.2026 gelesen: Die Reiter des Menüs liegen mit im Rahmen."""
        tabs = [z("GLO", 0.069, 0.02, 0.568, 0.038), z("INVE TAR", 0.069, 0.02, 0.193, 0.12), z("STS", 0.069, 0.02, 0.439, 0.037)]
        rows = [z("NEUES LAGER", 0.141, 0.033, 0.4, 0.252), z("DAS BANDITENLAGER", 0.274, 0.022, 0.255, 0.273), z("Lee", 0.306, 0.016, 0.255, 0.044),
                z("STIMMT ETWAS NICHT?", 0.372, 0.022, 0.255, 0.301), z("Lares", 0.404, 0.016, 0.255, 0.07), z("DER KRAUTUÄNDLER", 0.464, 0.028, 0.255, 0.268),
                z("Baal Isidro", 0.501, 0.017, 0.255, 0.139), z("EIN STÜCK VOM KUCHEN", 0.563, 0.027, 0.255, 0.312), z("Lares", 0.6, 0.016, 0.255, 0.07)]
        want = [("DAS BANDITENLAGER", "Lee", "NEUES LAGER"), ("STIMMT ETWAS NICHT?", "Lares", "NEUES LAGER"), ("DER KRAUTUÄNDLER", "Baal Isidro", "NEUES LAGER"),
                ("EIN STÜCK VOM KUCHEN", "Lares", "NEUES LAGER")]
        for more in ([], tabs, [z("wi TE", 0.059, 0.03, 0.759, 0.082)] + tabs):
            self.assertEqual([(f["title"], f["by"], f["group"]) for f in quests.parse(more + rows)["list"]], want)
        mixed = [z("Inventar", 0.069, 0.0156, 0.193, 0.12), z("Aufgaben", 0.069, 0.02, 0.439, 0.1), z("Karte", 0.069, 0.0156, 0.7, 0.07)]     # „g“ reicht tiefer
        self.assertEqual([f["title"] for f in quests.parse(mixed + rows)["list"]], [t for t, *_ in want])
        page = quests.parse(tabs + [dict(r, y=r["y"] + 0.1) for r in PAGE] + [z("IALi.Har.et.a.ncl..-aahv.achen..—.E.r.....iGt...-iQ", 0.62, 0.015, 0.1, 0.7)])["open"]
        self.assertEqual((page["title"], page["text"]), ("DAS BANDITENLAGER", quests.parse(PAGE)["open"]["text"]))
        tiles = [z(t, y, 0.03, x, 0.2) for t, x, y in (("Der Turm", 0.05, 0.1), ("Die Brücke", 0.35, 0.1), ("Das Tor", 0.65, 0.1), ("Der Brunnen", 0.05, 0.3), ("Die Mühle", 0.35, 0.3))]
        first = [z(t, y, 0.03, x, 0.15) for t, x, y in (("Der Turm", 0.05, 0.1), ("Nordwald", 0.4, 0.1), ("Verfolgt", 0.75, 0.1), ("Die Brücke", 0.05, 0.2), ("Südsee", 0.4, 0.2))]
        head = [z("Der alte Turm", 0.1, 0.05), z("Stufe 12", 0.11, 0.025, 0.5, 0.1), z("Lohn 300 EP", 0.11, 0.025, 0.75, 0.15)] + PAGE[2:]
        for real in (tiles, first, head):                                                     # echte Quests, keine Reiter
            self.assertEqual(quests.untabbed(real), real)
        self.assertEqual([quests.garbled(t) for t in ("Hilf S.H.I.E.L.D. gegen S.P.E.C.I.A.L.", "et.a.ncl..-aahv achen..—.E.r.....iGt...-iQ")], [False, True])
        table = [z(t + str(i), 0.1 + i / 10, 0.03, x, 0.15) for i in range(3) for t, x in (("Auftrag", 0.1), ("Ort", 0.4), ("Lohn", 0.7))]
        self.assertEqual(quests.untabbed(table), table)                                       # eine Tabelle hat keine Reiter

    def test_nothing_readable(self):
        for lines in ([], [z("12", 0, 0.1), z("?!", 0.2, 0.1)]):
            f = quests.parse(lines)
            self.assertEqual((f["list"], f["open"]), ([], None))

    def test_indented_quests_below_group_names(self):
        rows = [("MAIN", 0.064, 0.0228), ("A WORLD To WIN", 0.128, 0.0191), ("SHADOW OF THE HORNS", 0.128, 0.02), ("SIDE", 0.065, 0.0237),
                ("THE LAST VOYAGE", 0.128, 0.02), ("PUMPKIN PERIL", 0.128, 0.0191), ("PAIN RELIEF", 0.128, 0.0191)]
        cut = quests.parse([z("r KUM", 0.05, 0.011, 0.203, 0.05)] + [z(t, 0.1 + i / 10, h, x, 0.05) for i, (t, x, h) in enumerate(rows[1:])])
        self.assertEqual({q["group"] for q in cut["list"][3:]}, {"SIDE"})        # angeschnittene Zeile weiter rechts stört nicht
        for w in (0.06, 0.03):                               # kurze Namen links sind keine eigene Spalte
            f = quests.parse([z(t, 0.1 + i / 10, h, x, w if x < 0.1 else 0.2) for i, (t, x, h) in enumerate(rows)])
            self.assertEqual([(q["title"], q["group"]) for q in f["list"]],
                             [(t, "MAIN" if i < 3 else "SIDE") for i, (t, x, _) in enumerate(rows) if x > 0.1])
        rows[5] = "W PUMPKIN PERIL", 0.09, 0.0191              # Symbol als Buchstabe gelesen
        f = quests.parse([dict(z(t, 0.1 + i / 10, h, x), **({"rest": z(t[2:], 0.1 + i / 10, h, 0.128)} if x == 0.09 else {})) for i, (t, x, h) in enumerate(rows)])
        self.assertEqual([(q["title"], q["group"]) for q in f["list"][3:]], [("PUMPKIN PERIL", "SIDE"), ("PAIN RELIEF", "SIDE")])
        flat = quests.parse([z(t, i / 10, 0.03, 0.1 + i % 2 / 100) for i, t in enumerate(("Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"))])
        self.assertEqual(len(flat["list"]), 3)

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

    # -------- eine lange Liste in mehreren Bildern
    NAMES = ["Der Turm", "Das Wrack", "Alte Schuld", "Die Mine", "Verlorener Ring", "Gift im Brunnen", "Letzte Wache", "Roter Mond", "Stille Post", "Zwei Brüder"]

    def view(self, names, top=0.1, skip=()):
        return quests.parse([z("HAUPT", top, 0.024, 0.05, 0.05)] * (names[0] == "Der Turm") +
                            [z(n, top + 0.09 * (i + 1), 0.02, 0.1, 0.2) for i, n in enumerate(names) if n not in skip])

    def trip(self, q, *views, low=0):
        t = quests.start()
        t["low"] = low
        for i, v in enumerate(views):
            quests.merge(q, v, 100 * len(q) + i, trip=t)
        new, gone = quests.finish(q, t)
        return new, [x["title"] for x in q if x["id"] in gone], t["low"]

    def test_scrolling_through_a_long_list(self):
        n, q = self.NAMES, []
        self.assertEqual(self.trip(q, self.view(n[:5]), self.view(n[3:8]), self.view(n[5:]))[:2], (10, []))
        self.assertEqual([x["title"] for x in q], n)
        self.assertEqual({x["group"] for x in q}, {"HAUPT"})
        self.assertEqual(self.trip(q, self.view(n[:5]))[:2], (0, []))              # nur der Anfang: über den Rest sagt das nichts
        self.assertEqual(self.trip(q, self.view(n[3:8]))[:2], (0, []))

    def test_vanished_quest_is_done_and_comes_back(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n))
        left = [x for x in n if x not in ("Der Turm", "Die Mine")]
        first = quests.parse([z("HAUPT", 0.1, 0.024, 0.05, 0.05)] + [z(x, 0.19 + 0.09 * i, 0.02, 0.1, 0.2) for i, x in enumerate(left[:5])])
        self.assertEqual(self.trip(q, first)[:2], (0, ["Der Turm", "Die Mine"]))
        self.assertTrue(q[0]["done"] and q[3]["done"])
        self.assertEqual(self.trip(q, self.view(n))[:2], (0, []))
        self.assertFalse(any(x["done"] for x in q))
        q[4]["done"] = True                                                       # von Hand abgehakt bleibt so
        self.trip(q, self.view(n))
        self.assertTrue(q[4]["done"])

    def test_unreadable_line_and_moved_quest_are_not_vanished(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n))
        self.assertEqual(self.trip(q, self.view(n, skip=("Die Mine",)))[1], [])      # dort bleibt eine Lücke
        moved = [n[7]] + n[:7] + n[8:]
        plain = lambda names: quests.parse([z(x, 0.05 + 0.09 * i, 0.02, 0.1, 0.2) for i, x in enumerate(names)])
        self.assertEqual(self.trip(q, plain(moved[:5]), plain(moved[4:]))[1], [])
        self.assertEqual([x["title"] for x in q], moved)
        q.append({"id": 9999, "title": "Nur als Text gelesen", "by": "", "group": "", "text": "x", "done": False})
        q.insert(2, q.pop())
        self.assertEqual(self.trip(q, plain(moved))[1], [])

    def test_end_of_the_list_needs_known_free_space(self):
        n, q = self.NAMES[:8], []
        low = self.trip(q, self.view(n))[2]
        self.assertEqual(self.trip(q, self.view(n[:5]))[1], [])                     # vielleicht ragt der Rahmen nur weiter nach unten
        self.assertEqual(self.trip(q, self.view(n[:5]), low=low)[1], n[5:])
        for x in q:
            x["done"] = False
        self.assertEqual(self.trip(q, self.view(n[:6]), low=low)[1], [])             # zwei Zeilen können auch unlesbar sein

    def test_quest_that_looks_like_a_heading_stays(self):
        n = self.NAMES[:6]
        rows = [z("HAUPT", 0.05, 0.05)] + [r for i, t in enumerate(n) for r in (z(t.upper(), 0.15 + i / 8, 0.04), z("Lee", 0.2 + i / 8, 0.024, w=0.05))]
        q = []
        self.trip(q, quests.parse(rows))
        self.assertEqual({x["group"] for x in q}, {"HAUPT"})
        q[1]["done"] = True
        ids = [x["id"] for x in q]
        self.assertEqual(self.trip(q, quests.parse([r for i, r in enumerate(rows[:9]) if i != 4]))[1], [])       # Zeile unter der zweiten fehlt
        self.assertEqual(([x["id"] for x in q], [x["done"] for x in q], {x["group"] for x in q}), (ids, [False, True] + [False] * 4, {"HAUPT"}))

    def test_sorted_list_checks_nothing_off(self):
        n, q = self.NAMES, []
        plain = lambda names: quests.parse([z(x, 0.05 + 0.09 * i, 0.02, 0.1, 0.2) for i, x in enumerate(names)])
        self.trip(q, plain(n))
        self.assertEqual(self.trip(q, plain([n[0], n[7], n[1], n[2]]))[1], [])

    def test_page_by_page_keeps_the_last_line(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n[:5]), self.view(n[5:]))
        self.assertEqual([x["title"] for x in q], n)

    def test_cut_line_at_the_top_is_no_group(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n[:6]), quests.parse([z("r KUM", 0.0, 0.011, 0.05, 0.05)] + [z(x, 0.19 + 0.09 * i, 0.02, 0.1, 0.2) for i, x in enumerate(n[3:])]))
        self.assertEqual(([x["title"] for x in q], {x["group"] for x in q}), (n, {"HAUPT"}))

    def test_cut_line_inside_the_picture_is_no_quest(self):          # der Rahmen beginnt über der Liste, Zeilen wie in Tainted Grail gelesen
        n = self.NAMES
        rows = [z(x, 0.19 + 0.09 * i, 0.02, 0.13, 0.2) for i, x in enumerate(n[1:7])]
        for cut in ([z("UWVV UF A IViUKUEK", 0.09, 0.0118, 0.145)], [z("DHAL'OVV UF", 0.09, 0.012, 0.13, 0.08), z("ri0KN5", 0.091, 0.0115, 0.23, 0.05)]):
            low = [dict(c, y=c["y"] + 0.64) for c in cut]
            self.assertEqual([x["title"] for x in quests.parse(cut + rows + low)["list"]], n[1:7])
        self.assertEqual(quests.parse([z("MAIN", 0.09, 0.015, 0.06, 0.05)] + rows)["list"][0]["group"], "MAIN")      # eine Überschrift bleibt

    def test_checkbox_read_as_a_letter_goes(self):
        for text in ("Ü Gardener Eogan", "C] Gardener Eogan", "[] Gardener Eogan", "▪ Gardener Eogan", "v Gardener Eogan"):
            self.assertEqual(quests.unmark("ACTIVE\n" + text), "ACTIVE\nGardener Eogan", text)
        for text in ("I Need", "A Crow", "À Paris", "3 Wölfe", "0/1 Carapace", "\"Zitat\" Text", "Zu Hause", "Er Ist", "— Nein", "… Dann", "E Poi"):
            self.assertEqual(quests.unmark(text), text)
        for second, text in (("Ü Berichte dem Wächter vor dem großen Tor", "\n• Berichte dem Wächter vor dem großen Tor"),
                             ("□ Berichte dem Wächter vor dem großen Tor", "\n☐ Berichte dem Wächter vor dem großen Tor"),
                             ("• Berichte dem Wächter vor dem großen Tor", "\n• Berichte dem Wächter vor dem großen Tor"),
                             ("□ Ü Berichte dem Wächter vor dem großen Tor", "\n☐ Berichte dem Wächter vor dem großen Tor"),
                             ("| Wächter, er wartet dort schon lange", " Wächter, er wartet dort schon lange"),
                             ("- Wächter, er wartet dort schon lange", " Wächter, er wartet dort schon lange"),
                             ("— Nein, sagte der alte Wächter am Tor", " — Nein, sagte der alte Wächter am Tor"),
                             ("… Dann ging er fort und kam nie wieder", " … Dann ging er fort und kam nie wieder"),
                             ("— WAS DU NOCH ERLEDIGEN MUSST HEUTE", " WAS DU NOCH ERLEDIGEN MUSST HEUTE"),
                             ("— Was du noch erledigen musst heute —", " Was du noch erledigen musst heute")):
            page = quests.parse([z("DER TURM", 0.05, 0.05, w=0.3), z("Finde den alten Turm im Norden der Insel", 0.2, 0.03, w=0.7), z(second, 0.25, 0.03, w=0.7)])
            self.assertEqual(page["open"]["text"], "Finde den alten Turm im Norden der Insel" + text)
        q = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "text": "Side\nÜ Gardener Eogan asked me to find pumpkin seeds.", "done": False}]
        quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": "Side\nGardener Eogan asked me to find pumpkin seeds."}}, 9)
        self.assertEqual(q[0]["text"], "Side\nGardener Eogan asked me to find pumpkin seeds.")

    def test_group_name_taken_for_a_quest_once_goes_again(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n))
        q.insert(3, dict(q[3], id=1, title="HAUPT"))
        self.trip(q, self.view(n))
        self.assertEqual([x["title"] for x in q], n)

    def test_scrolling_up_loses_nothing(self):
        n = self.NAMES
        for views in ((n[5:], n[1:6], n[:5]), (n[5:], n[:6])):
            q = []
            self.assertEqual(self.trip(q, *map(self.view, views))[:2], (10, []))
            self.assertEqual({x["title"] for x in q}, set(n))
        self.assertEqual({x["group"] for x in q if x["title"] in n[:5]}, {"HAUPT"})

    def test_scrolled_details_keep_the_beginning(self):
        words = [f"Wort{i}" for i in range(60)]
        q = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "text": "", "done": False}]
        page = lambda a, b: {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": " ".join(words[a:b])}}
        for a, b in ((0, 36), (24, 60), (0, 36)):
            quests.merge(q, page(a, b), 9)
        self.assertEqual(q[0]["text"].split(), words)
        quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": "Geh zum Turm 120 m"}}, 9)
        self.assertEqual(q[0]["text"].split(), words)
        self.assertFalse(quests.misread("Du sollst den Turm betreten", "Du sollst den Turm nicht betreten"))
        q[0]["text"] = "Ihelped Vidareliminate the Children ofMorrigan"
        quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": "I helped Vidar eliminate the Children of Morrigan"}}, 9)
        self.assertEqual(q[0]["text"], "I helped Vidar eliminate the Children of Morrigan")      # sauberer gelesen

    def test_symbol_read_into_the_title_makes_no_second_quest(self):
        n, q = self.NAMES, []
        for wrong in ("2 " + n[4], n[4][1:]):
            q = []
            self.trip(q, self.view(n[:4] + [wrong] + n[5:6]), self.view(n[2:]), self.view(n[2:4] + [wrong] + n[5:]))
            self.assertEqual([x["title"].casefold() for x in q if "erlorener" in x["title"]], [q[4]["title"].casefold()])
            self.assertEqual(len(q), 10)
        self.assertFalse(quests.cut_front("Der Turm", "Turm"))

    DETAIL = [z("Der Turm", 0.05, 0.018, 0.02, 0.2), z("Haupt I Hafen I Kapitel 2", 0.12, 0.024, 0.02, 0.3), z("OFFENE ZIELE", 0.18, 0.022, 0.02, 0.2),
              z("D Den Wächter im obersten Stock", 0.24, 0.028, 0.02, 0.6), z("nach dem Schlüssel fragen.", 0.275, 0.024, 0.05, 0.3), z("ERLEDIGTE ZIELE", 0.36, 0.022, 0.02, 0.2),
              z("V", 0.42, 0.028, 0.02, 0.02), z("Den Turm finden.", 0.42, 0.024, 0.05, 0.2)]

    def test_details_beside_the_list(self):
        q = [{"id": i, "title": t.upper(), "by": "", "group": "", "text": "", "done": False} for i, t in enumerate(self.NAMES)]
        found = quests.detail(self.DETAIL, q)
        self.assertEqual((found["title"], found["text"]), ("Der Turm", "Haupt · Hafen · Kapitel 2\nOFFENE ZIELE\n☐ Den Wächter im obersten Stock nach dem Schlüssel fragen."
                                                                       "\nERLEDIGTE ZIELE\nDen Turm finden."))
        self.assertIsNone(quests.detail(self.DETAIL[1:], q))                       # keine bekannte Quest offen
        self.assertEqual(quests.merge(q, {"list": [], "open": found}, 9), (0, 1))
        again = dict(found, text=found["text"].replace("Wächter", "Wachter"))
        self.assertEqual((quests.merge(q, {"list": [], "open": again}, 9), q[0]["text"]), ((0, 0), found["text"]))      # nur ein Lesefehler
        more = dict(found, text=found["text"].replace("Den Turm finden.", "Den Schlüssel holen.\nDen Turm finden."))
        self.assertEqual((quests.merge(q, {"list": [], "open": more}, 9), q[0]["text"]), ((0, 1), more["text"]))

    def test_signs_in_front_of_objectives(self):
        q = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "text": "Den Turm im Norden finden.\nMit dem Wächter am Tor sprechen.", "done": False}]
        read = lambda text: quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": text}}, 9)[1]
        both = "☐ Den Turm im Norden finden.\n☐ Mit dem Wächter am Tor sprechen."
        self.assertEqual((read(both), q[0]["text"]), (1, both))                    # vorher ohne Zeichen gelesen
        self.assertEqual((read(quests.bare(both)), q[0]["text"]), (0, both))       # einmal nicht erkannt: bleibt
        self.assertEqual((read(both.replace("Wächter", "Wachter")), q[0]["text"]), (0, both))
        half = both.replace("☐ Den", "☑ Den")
        self.assertEqual((read(half), q[0]["text"]), (1, half))                    # inzwischen erledigt
        self.assertFalse(quests.news(both, half))
        for text, new, old, want in (                                              # kein Häkchen von einer ähnlichen Aufgabe
                ("Talk to the guard\nTalk to the guard captain", "☑ Talk to the guard\n☐ Talk to the guard captain", "", "☑ Talk to the guard\n☐ Talk to the guard captain"),
                ("Find the tower before the night falls\nFind the tower", "Find the tower before the night falls\n☑ Find the tower", "", "Find the tower before the night falls\n☑ Find the tower"),
                ("Sammle 3 Felle\nSammle 5 Felle", "☑ Sammle 5 Felle", "☐ Sammle 3 Felle\n☑ Sammle 5 Felle", "☐ Sammle 3 Felle\n☑ Sammle 5 Felle"),
                ("Sammle 3 Felle", "☑ Sammle 5 Felle", "", "Sammle 3 Felle"), ("Prüfung II", "☑ Prüfung I", "", "Prüfung II"),
                ("Den Turm finden", "• Den Turm finden", "☑ Den Turm finden", "☑ Den Turm finden"), ("Den Turm finden", "• Den Turm finden", "", "• Den Turm finden"),
                ("Den Wächter fragen", "☑ Den Wachter fragen", "☐ Den Wächter fragen", "☑ Den Wächter fragen")):
            self.assertEqual(quests.signs(text, new, old), want)
        self.assertEqual(quests.unmark(half), half)                                # beim Laden aus der Liste

    def test_struck_through(self):
        rows = [z("DER TURM", 0.05, 0.03, w=0.2), z("Der Händler am Hafen hat vom Turm erzählt.", 0.2, 0.03, w=0.7), z("Frago in dor Tavorno nach dom Weg zum", 0.3, 0.03, w=0.7),
                z("Turm.", 0.35, 0.03, w=0.1), z("Betritt den Turm um Mitternacht.", 0.4, 0.03, w=0.5)]
        for i in (2, 3):
            rows[i]["struck"] = True
        want = "Der Händler am Hafen hat vom Turm erzählt.\n☑ Frago in dor Tavorno nach dom Weg zum Turm.\nBetritt den Turm um Mitternacht."
        q = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "done": False, "text": "Der Händler am Hafen hat vom Turm erzählt.\nFrage in der Taverne nach dem Weg zum Turm.\nBetritt den Turm um Mitternacht."}]
        found = quests.detail(rows, q)
        self.assertEqual(found["text"], want)
        self.assertEqual(quests.parse(rows)["open"]["text"].replace("\n\n", "\n"), want)
        quests.merge(q, {"list": [], "open": found}, 9)
        self.assertEqual(q[0]["text"], "Der Händler am Hafen hat vom Turm erzählt.\n☑ Frage in der Taverne nach dem Weg zum Turm.\nBetritt den Turm um Mitternacht.")
        self.assertEqual(quests.rescued("Des Besitzers Turm finden", "☑ Doe Boeitzore Turm findon"), "☑ Des Besitzers Turm finden")
        for old, new in (("Hole 3 rote Pilze", "Hole 5 rote Pilze"), ("Prüfung I bestehen", "Prüfung II bestehen"), ("Finde Lord Aldric im Lager", "Finde Lady Aldric im Lager"),
                         ("Durchsuche die Kisten im westlichen Lager", "Durchsuche die Kisten im östlichen Lager")):
            self.assertEqual(quests.rescued(old, "☑ " + new), "☑ " + new)
        self.assertEqual(quests.signs("Light the northern beacon of the old fortress\nLight the southern beacon of the old fortress", "☑ Light the southern beacom of thee old fortrss"),
                         "Light the northern beacon of the old fortress\nLight the southern beacon of the old fortress")      # passt zu beiden: keiner
        two = [f"Light the {side} beacon of the old fortress" for side in ("northern", "southern")]
        for marks in ("☑☐", "☐☑", "☑☑"):
            q, text = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "done": False, "text": "\n".join(two)}], "\n".join(f"{m} {t}" for m, t in zip(marks, two))
            for _ in range(2):
                quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": text}}, 9)
                self.assertEqual(q[0]["text"], text)

    def test_heading_tells_the_state(self):
        for text, want in (("COMPLETED OBJECTIVES\n• Find the tower.", "COMPLETED OBJECTIVES\n☑ Find the tower."),
                           ("Active Objectives\n• Find the tower.\nRewards\n• Gold", "Active Objectives\n☐ Find the tower.\nRewards\n• Gold"),
                           ("COMPLETED OBJECTIVES\n☐ Find the tower.", "COMPLETED OBJECTIVES\n☐ Find the tower."),      # das Zeichen im Bild geht vor
                           ("FAILED OBJECTIVES\n☐ One.\n☑ Two.\nACTIVE OBJECTIVES\n☐ Three.", "FAILED OBJECTIVES\n☒ One.\n☒ Two.\nACTIVE OBJECTIVES\n☐ Three."),
                           ("Gescheiterte Ziele\n• Eins.", "Gescheiterte Ziele\n☒ Eins."),
                           ("COMPLETED OBJECTIVES\n• One.\n• ACTIVE OBJECTIVES\n• Two.", "COMPLETED OBJECTIVES\n☑ One.\nACTIVE OBJECTIVES\n☐ Two.")):
            self.assertEqual(quests.states(text), want)
        for line in ("Tasks completed: 1/3", "Erledigte Aufgaben: 1 von 3", "Complete all tasks", "COMPLETE THE TASKS", "I completed the task."):
            self.assertEqual(quests.states(line + "\n• Weiter"), line + "\n• Weiter")
        page = quests.parse([z("DER TURM", 0.05, 0.05, w=0.3), z("Der alte Turm steht im Norden der Insel und", 0.2, 0.03, w=0.7), z("niemand weiß, wer ihn vor so langer Zeit baute.", 0.25, 0.03, w=0.7),
                             z("ERLEDIGTE ZIELE", 0.3, 0.03, w=0.3), z("▪ Den Wächter nach dem Weg zum Turm fragen", 0.35, 0.03, w=0.7)])
        self.assertEqual(page["open"]["text"].split("\n")[1:], ["ERLEDIGTE ZIELE", "☑ Den Wächter nach dem Weg zum Turm fragen"])

    def test_other_picture_does_not_belong(self):
        n, q, t = self.NAMES, [], quests.start()
        quests.merge(q, self.view(n[:5]), 1, trip=t)
        hud = quests.parse([z("Leben 120", 0.8, 0.03, 0.02, 0.1), z("Goldbarren erhalten", 0.3, 0.02, 0.4, 0.2), z("Drücke E zum Öffnen", 0.6, 0.02, 0.3, 0.2)])
        self.assertFalse(quests.belongs(q, hud, t))
        self.assertTrue(quests.belongs(q, self.view(n[4:]), t) and quests.belongs(q, self.view(n[5:]), t))

    def test_cut_off_line_at_the_edge_is_dropped(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n[:4] + ["Vorlcrcncr Pinq"]), self.view(n[2:7]), self.view(n[5:]))
        self.assertEqual([x["title"] for x in q], n)

    def test_most_frequent_reading_wins(self):
        n, q = self.NAMES, []
        self.trip(q, self.view(n[:3] + ["Die Mlne"]), self.view(n[:5]), self.view(n[:5]), self.view(n))
        self.assertEqual([x["title"] for x in q], n)

    def test_group_name_once_read_as_quest_is_removed(self):
        q = [{"id": 1, "title": "Haupt", "by": "", "group": "", "text": "", "done": False}]
        self.trip(q, self.view(self.NAMES))
        self.assertEqual([x["title"] for x in q], self.NAMES)

    def test_text_without_title_finds_its_quest(self):
        q, other = [], [z("Etwas ganz anderes steht auf dieser Seite hier", 0.1, 0.03, w=0.7), z("und es gehört zu keiner Quest aus der Liste.", 0.15, 0.03, w=0.7)]
        quests.merge(q, quests.parse(OVERVIEW), 5)
        quests.merge(q, quests.parse(PAGE), 6)
        full = q[0]["text"]
        self.assertEqual((quests.merge(q, quests.parse(PAGE[3:]), 7), q[0]["text"]), ((0, 0), full))      # weitergeblättert
        self.assertEqual((quests.merge(q, quests.parse(other), 8, picked=5), q[0]["text"]), ((0, 0), full))   # überschreibt nichts
        self.assertEqual(quests.merge(q, quests.parse(other), 9, picked=6), (0, 1))                       # angetippt und noch leer
        self.assertIsNone(quests.home(q[:1], quests.parse(other)["open"]))

    def test_equally_good_reading_changes_only_spaces(self):
        good = "OFFENE ZIELE\nGeh zu King's Turm, dann warte dort auf den Boten."
        q = [{"id": 1, "title": "Der Turm", "by": "", "group": "", "text": good.replace("'", " '"), "done": False}]
        read = lambda text: quests.merge(q, {"list": [], "open": {"title": "Der Turm", "by": "", "beside": True, "text": text}}, 9)
        self.assertEqual((read(good), q[0]["text"]), ((0, 1), good))
        for worse in (good.replace("'", " '"), good.replace(",", "").replace(".", ""), good.replace("\n", " "), good.replace("OFFENE", "Offene")):
            self.assertEqual((read(worse), q[0]["text"]), ((0, 0), good), worse)
        for a, b in (("ist in der", "isti n der"), ("eins\nzwei drei", "eins zwei\ndrei")):
            self.assertEqual((quests.tidier(a, b), quests.tidier(b, a)), (False, False))
        self.assertEqual((quests.tidier("eins\nzwei", "eins\n\nzwei"), quests.tidier("eins\n\nzwei", "eins\nzwei")), (True, False))
        self.assertEqual((quests.tidier("eins zwei", "eins\nzwei"), quests.tidier("eins\nzwei", "eins zwei")), (True, False))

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

    def test_quest_with_its_tasks_inside_the_list(self):
        """Hogwarts Legacy: ein Kasten mit Aufgaben, darunter die übrigen Quests, darüber der Filter „ALL“."""
        rows = [("ALL", 0.17, ""), ("LIVE AS A STUDENT", 0.12, ""), ("Attend Herbology Class", 0.03, "☑"), ("Meet with Natty", 0.03, "☐")]
        rows += [(n, 0.05, "") for n in ("THE GIRL FROM UAGADOU", "HERBOLOGY CLASS", "GOBS OF GOBSTONES", "CROSSED WANDS: ROUND 3")]
        lines = [dict(z(t, 0.05 + 0.09 * i, 0.02, x, 0.2), **({"mark": m} if m else {})) for i, (t, x, m) in enumerate(rows)]
        f = quests.parse(lines)
        self.assertEqual([(q["title"], q["group"], q.get("tasks")) for q in f["list"]],
                         [("LIVE AS A STUDENT", "", "☑ Attend Herbology Class\n☐ Meet with Natty")] + [(t, "", None) for t, *_ in rows[4:]])
        q = []
        quests.merge(q, f, 1)
        self.assertEqual(q[0]["text"], "☑ Attend Herbology Class\n☐ Meet with Natty")
        quests.merge(q, {"list": [], "open": {"title": "LIVE AS A STUDENT", "by": "", "text": "Professor Fig wants me to go to my classes first."}}, 2)
        self.assertEqual(q[0]["text"], "Professor Fig wants me to go to my classes first.")

    def test_page_with_a_single_long_line(self):
        names = [z(n, 0.1 + 0.09 * i, 0.02, 0.05, 0.2) for i, n in enumerate(("THE GIRL FROM UAGADOU", "HERBOLOGY CLASS", "GOBS OF GOBSTONES"))]
        page = [z("HERBOLOGY CLASS", 0.05, 0.03, 0.6, 0.2), z("I need to attend Herbology class in the Greenhouses.", 0.14, 0.02, 0.45, 0.5), z("Go to Herbology Class", 0.2, 0.02, 0.45, 0.2)]
        f = quests.parse(names + page)
        self.assertEqual((len(f["list"]), f["open"]["title"]), (3, "HERBOLOGY CLASS"))
        self.assertIsNone(quests.parse(names + [dict(page[0], t="Something else")] + page[1:])["open"])

    def test_similar_quests_with_other_numbers_stay_two(self):
        """Römische Zahlen zählen wie arabische, auch gegen die Regeln für den Mauszeiger und für unlesbare Überschriften."""
        a, b, rest = "Prüfung I des Meisters", "Prüfung II des Meisters", ["Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"]
        q, trip = [], quests.start()
        for names in [[a] + rest] * 4 + [rest + [b]]:
            quests.merge(q, quests.parse([z(t, 0.1 + 0.09 * i, 0.015) for i, t in enumerate(names)]), 1, trip=trip)
        quests.finish(q, trip)
        self.assertEqual({a, b} - {x["title"] for x in q}, set())
        text = "Bring die Kiste mit den Kräutern zum Händler am Markt und sprich danach mit dem Wirt."
        q, trip = [], quests.start()
        for n in "12":
            quests.merge(q, {"list": [], "open": {"title": f"Lieferung {n}", "by": "", "group": "", "text": text}}, 1, trip=trip)
        self.assertEqual([x["title"] for x in q], ["Lieferung 1", "Lieferung 2"])

    def test_mouse_pointer_on_a_line(self):
        """Der Zeiger macht seine Zeile größer und schlechter lesbar: weder eine Überschrift noch eine zweite Quest."""
        n = ["LIVE AS A STUDENT", "THE GIRL FROM UAGADOU", "HERBOLOGY CLASS", "GOBS OF GOBSTONES", "CROSSED WANDS: ROUND 3"]
        q, trip = [], quests.start()

        def show(names, big=None):
            f = quests.parse([z(t, 0.1 + 0.09 * i, 0.034 if i == big else 0.015) for i, t in enumerate(names)])
            quests.merge(q, f, 1, trip=trip)
        show(n, 1)                                       # gleich im ersten Bild
        for _ in range(8):
            show(n)
        show(n[:2] + ["HERBOLOCCLASS"] + n[3:], 2)
        for _ in range(2):
            show(n[:3] + ["GOBS QF GOBSTOWES"] + n[4:])
        quests.finish(q, trip)
        self.assertEqual([(x["title"], x["group"]) for x in q], [(t, "") for t in n])

    def test_giver_in_mixed_case_under_a_title_in_capitals(self):
        rows = [("DIE KOLONIE", 0.141, 0.0327, 0.41), ("KRIEGEREHRE", 0.274, 0.0221, 0.255), ("Ur-Nazkrog", 0.305, 0.027, 0.249), ("DER GEWÄHLTE PFAD", 0.375, 0.027, 0.255),
                ("ULBERTS LAGERSCHUPPEN", 0.478, 0.0221, 0.255), ("BESTIEN VON KHORINIS IV", 0.576, 0.0221, 0.255)]
        f = quests.parse([z(t, y, h, x, 0.2) for t, y, h, x in rows])
        self.assertEqual([(q["title"], q["by"]) for q in f["list"]], [("KRIEGEREHRE", "Ur-Nazkrog"), ("DER GEWÄHLTE PFAD", ""), ("ULBERTS LAGERSCHUPPEN", ""), ("BESTIEN VON KHORINIS IV", "")])

    def test_same_text_under_an_unreadable_heading(self):
        text = "Natty Onai has asked me to meet her at a hamlet called Lower Hogsfield."
        for first, second in ((("THEGVRLSFRO", text), ("THE GIRL FROM UAGADOU", text)), (("THE GIRL FROM UAGADOU", text), ("THEGVRLSFRO", text))):
            q, trip = [], quests.start()
            quests.merge(q, {"list": [{"title": "THE GIRL FROM UAGADOU", "by": "", "group": ""}], "open": None}, 1, trip=trip)
            for title, t in (first, second):
                quests.merge(q, {"list": [], "open": {"title": title, "by": "", "text": t}}, 2, trip=trip)
            self.assertEqual([(x["title"], x["text"]) for x in q], [("THE GIRL FROM UAGADOU", text)])


class Slanted(unittest.TestCase):
    def test_slant_and_language(self):
        from PIL import Image, ImageDraw
        im = Image.new("L", (400, 60), 20)
        for x in range(20, 380, 14):
            ImageDraw.Draw(im).rectangle((x, 10, x + 3, 50), fill=200)
        row = z("x", 10 / 60, 41 / 60, 0.02, 0.96)
        self.assertEqual(ocr.slant(im, row), 0)
        self.assertAlmostEqual(ocr.slant(im.transform(im.size, Image.AFFINE, (1, 0.25, -8, 0, 1, 0), Image.BICUBIC, fillcolor=20), row), 0.25, delta=0.051)
        self.assertEqual([ocr.language([{"t": t}]) for t in ("The gate guard told me that I should report to the captain of the horns", "Ich soll mit dem Wächter reden und die Tür zu der Mine finden", "Truhe")],
                         ["en", "de", ""])

    def test_second_reading_keeps_numbers_and_first_reading(self):
        for new in ("Eisenbarren 813", "Eisenbarren"):
            self.assertEqual(ocr.better([z("Eisenbarren 8/3", 0.1, 0.03)], [z(new, 0.1, 0.03)], {0: 0}, 0)[0]["t"], "Eisenbarren 8/3")
        for words in (("It", "’s"), ("Don", "'t.")):                                   # nur ein Wort bleibt übrig
            self.assertEqual(ocr.line([[w, 0.1 + i / 10, 0.1, 0.05, 0.02] for i, w in enumerate(words)])["t"], "".join(words))

    def test_second_reading_corrects_digits_inside_words(self):
        a, b = [z("He1p the guard", 0.1, 0.03)], [z("Help the guard", 0.1, 0.03)]
        self.assertEqual(ocr.better(a, b, {0: 0.3}, 0.3)[0]["t"], "Help the guard")
        for old, new, ok in (("Bringe12Felle zum Gerber", "Bringe 12 Felle zum Gerber", True), ("Bringe12Felle zum Gerber", "Bringe Felle zum Gerber", False),
                             ("bring5pelts", "bring pelts", False), ("I helped", "I he1ped", False), ("Eisen 8/3", "Eisen 813", False), ("3kg Erz", "kg Erz", False)):
            self.assertEqual(ocr.same_numbers(old, new), ok, (old, new))

    def test_second_reading_replaces_only_its_lines(self):
        a = [z("ACTIVE OBJECTIVES", 0.1, 0.03), z("Ihelped Vidareliminate", 0.2, 0.03), z("Unten", 0.3, 0.03)]
        b = [z("ACTTVE OBJECTTVES", 0.1, 0.03), z("I helped Vidar eliminate", 0.2, 0.03), z("U", 0.3, 0.03)]
        self.assertEqual([x["t"] for x in ocr.better(a, b, {0: 0, 1: 0.3, 2: 0.3}, 0.3)], ["ACTIVE OBJECTIVES", "I helped Vidar eliminate", "Unten"])
        self.assertEqual([x["t"] for x in ocr.better(a, b, {0: 0, 1: 0.3, 2: 0.3}, 0)], ["ACTTVE OBJECTTVES", "Ihelped Vidareliminate", "Unten"])


class Thorough(unittest.TestCase):
    def test_second_reading_only_where_text_is(self):
        from PIL import Image
        with tempfile.TemporaryDirectory() as t:
            p, sizes, langs = Path(t) / "lesen-1.png", [], []
            Image.new("RGB", (3000, 1000), 20).save(p)
            first = [z("The gate guard told me that I should report to him", 0.2, 0.02, 0.1, 0.3), z("KÜRZE", 0.1, 0.02, 0.1, 0.1)]

            def read(paths, lang=None):
                if lang is None:
                    return [first for _ in paths]
                for f in paths:
                    with Image.open(f) as im:
                        sizes.append(im.size)
                langs.extend(lang)
                place = [0.07, 0, 0.38, 0.32]
                return [[ocr.into(dict(first[0], t="The gate guard told me that I should report to him!"), place)] for _ in paths]
            with mock.patch.object(ocr, "read", read):
                got = ocr.read_text([p])[0]
            self.assertEqual((sizes, langs), ([(2280, 640)] * 2, [None, "en"]))                  # doppelt so groß, aber nur die Fläche mit Schrift
            self.assertEqual([x["t"] for x in got], ["KÜRZE", "The gate guard told me that I should report to him!"])
            self.assertAlmostEqual(got[1]["x"], 0.1, delta=0.002)
            self.assertAlmostEqual(got[1]["y"], 0.2, delta=0.002)
            self.assertEqual([f.name for f in Path(t).iterdir()], ["lesen-1.png"])

    def test_many_pictures_keep_their_order(self):
        with mock.patch.object(ocr, "run", lambda paths, langs, timeout: [(p, lang) for p, lang in zip(paths, langs)]):
            for n in (0, 1, 2, 3, 7, 8, 11):
                self.assertEqual(ocr.read(list(range(n)), [str(i) for i in range(n)]), [(i, str(i)) for i in range(n)])


class TwoSizes(unittest.TestCase):
    def test_icon_before_the_title_is_dropped(self):
        r = ocr.line([["V/", 0.086, 0.458, 0.02, 0.047], ["THE", 0.128, 0.47, 0.02, 0.019], ["VOYAGE", 0.2, 0.47, 0.07, 0.019]])
        self.assertEqual((r["t"], r["x"], r["y"]), ("THE VOYAGE", 0.128, 0.47))
        self.assertAlmostEqual(r["h"], 0.019)
        self.assertEqual(ocr.line([["u.)", 0.08, 0.458, 0.02, 0.03], ["OATH", 0.2, 0.47, 0.07, 0.019]])["t"], "OATH")
        for n in ("2", "3×", "1/3"):                                                   # eine Menge bleibt, auch wenn sie höher ist
            self.assertEqual(ocr.line([[n, 0.1, 0.1, 0.01, 0.045], ["raw", 0.12, 0.1, 0.05, 0.02]])["t"], n + " raw")
        r = ocr.line([["Ü", 0.1, 0.1, 0.01, 0.028]] + [[w, 0.15 + i / 20, 0.1, 0.04, 0.02] for i, w in enumerate(("I", "won", "'t", "go", "there"))])
        self.assertEqual((r["box"], r["rest"]["t"]), (True, "I won't go there"))
        for w, h in (("A", 0.02), ("3", 0.028), ("Die", 0.028)):
            self.assertEqual(ocr.line([[w, 0.1, 0.1, 0.01, h], ["CROW", 0.12, 0.1, 0.05, 0.02]])["t"], w + " CROW")
        self.assertEqual(ocr.line([["CROW", 0.12, 0.1, 0.05, 0.02]])["t"], "CROW")

    def test_line_in_two_parts_is_not_doubled(self):
        a = [z("V", 0.467, 0.036, 0.028, 0.014), z("King Arthur asked me", 0.479, 0.031, 0.049, 0.35)]
        self.assertEqual(ocr.join(a, [z("V King Arthur askedme", 0.466, 0.043, 0.028, 0.377)]), a)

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
    async def scan(self, lines, *after, **more):
        self.keep.read_all = lambda paths: [json.loads(p.read_bytes()) for p in paths]
        self.keep.read_first = mock.Mock(side_effect=lines) if isinstance(lines, Exception) else lambda path: lines
        await self.send("keep_quests", **more)
        job = self.jobs[-1]
        Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(job["out"]).write_bytes(b"png")
        await self.keep.event({"ev": "shot", "ref": job["ref"], "file": Path(job["out"]).name, "size": [9, 9], "share": [0, 0, 1, 1]})
        for i, page in enumerate(after):                 # der Spieler scrollt
            p = Path(job["out"]).with_name(f"lesen-{i}.png")
            part = "page" if isinstance(page, dict) else "list"
            p.write_bytes(json.dumps(page["page"] if part == "page" else page).encode())
            await self.keep.event({"ev": "look", "ref": job["ref"], "file": p.name, "part": part})
        await self.keep.event({"ev": "looked", "ref": job["ref"]})
        await self.keep.scans["quests"]
        self.assertEqual(list(Path(job["out"]).parent.glob("lesen*")), [])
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

    async def test_text_inside_the_frame_means_nothing_beside_it(self):
        """Öffnet das Spiel die Quest an der Stelle der Liste, ist daneben nur die Spielwelt: nicht mehr lesen, das dauert."""
        read, world = [], {"page": [z("Spielwelt", 0.5, 0.03)]}
        both = lambda paths: [read.append(json.loads(p.read_bytes())) or read[-1] for p in paths]
        scan = asyncio.ensure_future(self.scan(OVERVIEW, PAGE, *[world] * 9))
        await asyncio.sleep(0)
        self.keep.read_all = both
        await scan
        self.assertLessEqual(read.count(world["page"]), 3)                 # nur die im selben Schwung wie die geöffnete Quest
        self.assertIn("Ich soll das Banditenlager", self.keep.msg()["quests"][0]["text"])
        self.assertGreater(len(read), 0)

    async def test_text_from_before_closing_is_not_lost(self):
        """Listen werden zuerst gelesen: Ist das Tagebuch schon zu, wartet der Text von davor noch."""
        names = [z("DAS BANDITENLAGER", 0.05, 0.03), z("DER KRAUTUÄNDLER", 0.14, 0.03), z("DER TURM", 0.23, 0.03)]
        text = {"page": [dict(PAGE[0], x=0.1)] + PAGE[1:]}
        shut = [z("Spielwelt", 0.5, 0.03)]
        await self.scan(names, names, text, shut, shut, shut, {"page": [z("DER TURM", 0.1, 0.05), z("Text aus einem anderen Fenster danach", 0.3, 0.03, 0.02, 0.6)]})
        q = {x["title"]: x["text"] for x in self.keep.msg()["quests"]}
        self.assertIn("Ich soll das Banditenlager", q["DAS BANDITENLAGER"])
        self.assertEqual(q["DER TURM"], "")

    async def test_the_game_beside_is_dropped_only_for_a_known_quest(self):
        for title, want in (("DAS BANDITENLAGER", 1), ("TIPP", 0)):
            opened = {"list": [], "open": {"title": title, "by": "", "text": "Ein langer Text."}, "seq": []}
            real, first = quests.parse, []
            def parse(lines):
                if first:
                    return dict(real(OVERVIEW), open=opened["open"])
                first.append(1)
                return real(lines)
            self.jobs.clear()
            with mock.patch.object(quests, "parse", parse):
                await self.keep_open(OVERVIEW, OVERVIEW)
            self.assertEqual([j["cmd"] for j in self.jobs].count("inside"), want, title)

    async def test_tick_at_the_tablet_while_reading_is_kept(self):
        """Mitten im Lesen geht ein Befehl an das Fenster am PC und wartet dort: Was am Tablet dann abgehakt wird, darf nicht überschrieben werden."""
        d = self.keep.load("spiel")
        d["notes"].append({"id": 5, "text": "Notiz", "ts": 1, "done": False})
        self.keep.save("spiel", d)

        async def order(job):
            self.jobs.append(job)
            if job["cmd"] == "inside":
                await self.send("keep_done", kind="note", id=5, on=True)
        self.keep.order = order
        opened, real, first = {"title": "DAS BANDITENLAGER", "by": "", "text": "Ein langer Text."}, quests.parse, []

        def parse(lines):
            if first:
                return dict(real(OVERVIEW), open=opened)
            first.append(1)
            return real(lines)
        with mock.patch.object(quests, "parse", parse):
            await self.keep_open(OVERVIEW, OVERVIEW)
        d = self.keep.load("spiel")
        self.assertEqual([j["cmd"] for j in self.jobs].count("inside"), 1)
        self.assertTrue(d["notes"][0]["done"])
        self.assertEqual(d["quests"][0]["text"], "Ein langer Text.")

    async def keep_open(self, lines, page):
        """Wie scan(), aber der Spieler ist noch nicht fertig, wenn das zweite Bild gelesen wird."""
        self.keep.read_all = lambda paths: [json.loads(p.read_bytes()) for p in paths]
        self.keep.read_first = lambda path: lines
        await self.send("keep_quests")
        job = self.jobs[-1]
        Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
        Path(job["out"]).write_bytes(b"png")
        await self.keep.event({"ev": "shot", "ref": job["ref"], "file": Path(job["out"]).name, "size": [9, 9], "share": [0, 0, 1, 1]})
        p = Path(job["out"]).with_name("lesen-0.png")
        p.write_bytes(json.dumps(page).encode())
        await self.keep.event({"ev": "look", "ref": job["ref"], "file": p.name, "part": "list"})
        for _ in range(100):
            await asyncio.sleep(0.01)
            if not p.exists():
                break
        await asyncio.sleep(0.05)
        await self.keep.event({"ev": "looked", "ref": job["ref"]})
        await self.keep.scans["quests"]

    async def test_text_beside_the_list_is_read_to_the_end(self):
        await self.scan(OVERVIEW, *[{"page": [z("Spielwelt", 0.5, 0.03)]}] * 9, {"page": [dict(PAGE[0], x=0.1)] + PAGE[1:]})
        self.assertIn("Ich soll das Banditenlager", self.keep.msg()["quests"][0]["text"])

    async def test_scrolling_adds_and_checks_off(self):
        names = [f"Aufgabe {w}" for w in ("Nebel", "Turm", "Quelle", "Hafen", "Feuer", "Wolf", "Brücke")]
        page = lambda ns: [z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(ns)]
        r = await self.scan(page(names[:4]), page(names[2:6]), page(names[3:]))
        self.assertEqual((r["why"], r["new"], r["gone"]), ("quests", 7, []))
        self.assertIn(4, [m.get("n") for m in self.ws.sent])
        self.assertEqual([q["title"] for q in self.keep.msg()["quests"]], names)
        r = await self.scan(page(names[:2] + names[3:]))
        self.assertEqual(len(r["gone"]), 1)
        self.assertEqual([q["title"] for q in self.keep.msg()["quests"] if q["done"]], ["Aufgabe Quelle"])
        await self.send("keep_done", kind="quest", id=r["gone"][0], on=False)
        self.assertFalse(any(q["done"] for q in self.keep.msg()["quests"]))
        await self.send("keep_quests", stop=True)
        self.assertEqual((self.jobs[-1], self.ws.sent[-1]["why"]), ({"cmd": "stop"}, "quests"))

    async def test_details_are_added_while_reading_along(self):
        names = ["Der Turm", "Das Wrack", "Alte Schuld"]
        await self.scan([z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(names)], {"page": Parse.DETAIL}, {"page": [z("Goldbarren erhalten", 0.3, 0.02)]})
        self.assertEqual([bool(q["text"]) for q in self.keep.msg()["quests"]], [True, False, False])

    async def test_text_read_before_closing_counts(self):
        names = ["Der Turm", "Das Wrack", "Alte Schuld"]
        rows = [z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(names)]
        hud = [z("Goldbarren erhalten", 0.3, 0.02, 0.4)]
        await self.scan(rows, rows, {"page": [z("Der Turm", 0.1, 0.03), z("Geh zum alten Turm im Norden", 0.2, 0.02)]}, hud)      # alles in einem Stapel
        self.assertEqual({q["title"]: q["text"] for q in self.keep.msg()["quests"]}["Der Turm"], "Geh zum alten Turm im Norden")

    async def test_one_unreadable_list_loses_no_text(self):
        rows = [z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(["Der Turm", "Das Wrack", "Alte Schuld"])]
        hud, page = [z("Goldbarren erhalten", 0.3, 0.02, 0.4)], {"page": [z("Der Turm", 0.1, 0.03), z("Geh zum alten Turm im Norden", 0.2, 0.02)]}
        text = lambda: self.keep.msg()["quests"][0]["text"]
        await self.scan(rows, hud, page, hud, rows)      # zweimal nicht erkannt: Das Tagebuch war zu
        self.assertEqual(text(), "")
        with mock.patch.object(keep, "HOLD", -1):        # erst viel später wieder offen: Das war die Quest-Anzeige im Spiel
            await self.scan(rows, hud, page, rows)
        self.assertEqual(text(), "")
        await self.scan(rows, rows, rows, rows, hud, page, rows)      # über die Grenze eines Stapels (4 Bilder)
        self.assertEqual(text(), "Geh zum alten Turm im Norden")

    async def test_tracker_after_closing_changes_no_text(self):
        names = ["Der Turm", "Das Wrack", "Alte Schuld"]
        hud = [z("Goldbarren erhalten", 0.3, 0.02, 0.4)]
        await self.scan([z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(names)], hud, {"page": Parse.DETAIL})
        self.assertFalse(any(q["text"] for q in self.keep.msg()["quests"]))

    async def test_closed_journal_and_reading_errors(self):
        names = [f"Aufgabe {w}" for w in ("Nebel", "Turm", "Quelle", "Hafen", "Feuer", "Wolf")]
        page = lambda ns: [z(n, 0.05 + 0.09 * i, 0.02) for i, n in enumerate(ns)]
        hud = [z("Leben 120", 0.8, 0.03), z("Goldbarren erhalten", 0.3, 0.02, 0.4)]
        r = await self.scan(page(names[:4]), hud, hud, page(names[2:]), hud, hud, hud, page(["Truhe", "Fass", "Sack"]))
        self.assertEqual((r["new"], [q["title"] for q in self.keep.msg()["quests"]]), (6, names))
        with mock.patch.object(self.keep, "save", side_effect=self.keep.save):
            r = await self.scan(page(names), None)
        self.assertEqual((r["why"], r["new"]), ("quests", 0))

    async def test_window_that_falls_silent_does_not_block(self):
        with mock.patch.object(keep, "READ_WAIT", 0.01):
            await self.send("keep_quests")
            job = self.jobs[-1]
            self.assertTrue(job["watch"])
            Path(job["out"]).parent.mkdir(parents=True, exist_ok=True)
            Path(job["out"]).write_bytes(b"png")
            self.keep.read_first = lambda path: OVERVIEW
            await self.keep.event({"ev": "shot", "ref": job["ref"], "file": Path(job["out"]).name, "size": [9, 9], "share": [0, 0, 1, 1]})
            await self.keep.scans["quests"]
        self.assertEqual((self.ws.sent[-1]["why"], self.jobs[-1], self.keep.trip), ("quests", {"cmd": "stop"}, None))
        late = Path(job["out"]).with_name("lesen-9.png")
        late.write_bytes(b"png")
        await self.keep.event({"ev": "look", "ref": job["ref"], "file": late.name})
        self.assertFalse(late.exists())

    async def test_next_reading_starts_while_the_last_one_is_still_read(self):
        """Nach „Fertig“ liest der Hub im Hintergrund zu Ende. Das nächste Einlesen und ein Rezept warten nicht darauf."""
        go, pages, folder = threading.Event(), {"a": OVERVIEW, "b": [z(n, 0.1 + i / 10, 0.02) for i, n in enumerate(("Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"))]}, self.keep.store / "spiel"
        folder.mkdir(parents=True, exist_ok=True)

        def first(path):
            go.wait(5)
            return pages[Path(path).stem[-1]]
        self.keep.read_first = first
        ref = {"gid": "spiel", "read": "quests", "id": None}
        for name in "ab":
            (folder / f"lesen-{name}.png").write_bytes(b"png")
            await self.keep.event({"ev": "shot", "ref": ref, "file": f"lesen-{name}.png", "size": [9, 9], "share": [0, 0, 1, 1]})
            await asyncio.sleep(0.02)
            self.assertEqual(self.ws.sent[-1]["why"], "quests_run")
            if name == "a":
                await self.keep.event({"ev": "looked", "ref": ref})
                self.assertEqual(self.ws.sent[-1]["why"], "quests_rest")
        self.keep.read_fast = self.keep.read_best = lambda path: []
        (folder / "lesen-r.png").write_bytes(b"png")
        await self.keep.event({"ev": "look", "ref": ref, "file": "lesen-r.png"})        # gehört zum zweiten Einlesen
        self.assertEqual(len(self.keep.trip["files"]), 1)
        self.keep.read_all = lambda paths: [pages["b"] for _ in paths]
        await self.keep.event({"ev": "looked", "ref": ref})
        go.set()
        await self.keep.scans["quests"]
        self.assertEqual([m["why"] for m in self.ws.sent if m.get("why") == "quests"], ["quests"])          # das erste meldet sich nicht mehr dazwischen
        self.assertEqual({q["title"] for q in self.keep.msg()["quests"] if not q["done"]}, {"DAS BANDITENLAGER", "DER KRAUTUÄNDLER", "Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"})
        self.assertEqual((list(folder.glob("lesen*")), self.keep.trip), ([], None))

    async def two(self, *answers):
        """Zwei Einlesen, das zweite beginnt, solange das erste noch liest -> alle Schlussmeldungen."""
        go, folder, left = threading.Event(), self.keep.store / "spiel", list(answers)
        folder.mkdir(parents=True, exist_ok=True)

        def first(path):
            go.wait(5)
            a = left.pop(0)
            if isinstance(a, Exception):
                raise a
            return a
        self.keep.read_first = first
        ref, start = {"gid": "spiel", "read": "quests", "id": None}, len(self.ws.sent)
        for name in "ab":
            (folder / f"lesen-{name}.png").write_bytes(b"png")
            await self.keep.event({"ev": "shot", "ref": ref, "file": f"lesen-{name}.png", "size": [9, 9], "share": [0, 0, 1, 1]})
            await asyncio.sleep(0.02)
            await self.keep.event({"ev": "looked", "ref": ref})
            self.assertEqual((self.ws.sent[-1]["why"], self.ws.sent[-1]["n"]), ("quests_rest", 0))      # noch nichts gelesen
            await self.send("keep_quests", stop=True)        # noch ein Tipp auf „Fertig“: nicht „nichts Neues“
            self.assertEqual(self.ws.sent[-1]["why"], "quests_rest")
        go.set()
        await self.keep.scans["quests"]
        return [m for m in self.ws.sent[start:] if m.get("why") in ("quests", "error", "quests_none", "read_off", "quests_lost")]

    async def test_result_of_the_overtaken_reading_is_reported_too(self):
        one = [z(n, 0.1 + i / 10, 0.02) for i, n in enumerate(("Erste Aufgabe", "Zweite Aufgabe", "Dritte Aufgabe"))]
        with self.assertLogs("merken", "WARNING"):
            m = await self.two(ocr.Failed("x"), one)
        self.assertEqual([(x["why"], x["new"], x["lost"]) for x in m], [("quests", 3, 1)])
        m = await self.two(OVERVIEW, one)                    # nur das erste bringt Neues
        self.assertEqual([(x["why"], x["new"], x["lost"]) for x in m], [("quests", 2, 0)])
        with self.assertLogs("merken", "WARNING"):
            m = await self.two(one, ocr.Failed("x"))
        self.assertEqual([(x["why"], x["lost"]) for x in m], [("quests", 1)])
        with self.assertLogs("merken", "WARNING"):
            m = await self.two(ocr.Failed("x"), ocr.Failed("x"))
        self.assertEqual([x["why"] for x in m], ["error"])
        with self.assertLogs("merken", "WARNING"):
            m = await self.two(ocr.Failed("x"), [])          # der Fehler zählt mehr als „keine Quests“
        self.assertEqual([x["why"] for x in m], ["error"])
        self.assertEqual([x["why"] for x in await self.two(PAGE[2:], [])], ["quests_lost"])
        m = await self.two(PAGE[2:], one)                    # lesbar, nur ohne Überschrift
        self.assertEqual([(x["why"], x["lost"], x["untitled"]) for x in m], [("quests", 0, True)])

    async def test_end_of_the_hub_while_reading_is_reported(self):
        await self.keep.stop_reading()                       # liest nichts: keine Meldung
        self.assertNotIn("read_stopped", [m.get("why") for m in self.ws.sent])
        go, folder = threading.Event(), self.keep.store / "spiel"
        folder.mkdir(parents=True, exist_ok=True)
        self.keep.read_first = lambda path: go.wait(5) and OVERVIEW
        ref = {"gid": "spiel", "read": "quests", "id": None}
        for name in "ab":
            (folder / f"lesen-{name}.png").write_bytes(b"png")
            await self.keep.event({"ev": "shot", "ref": ref, "file": f"lesen-{name}.png", "size": [9, 9], "share": [0, 0, 1, 1]})
            await asyncio.sleep(0.02)
            if name == "a":
                await self.keep.event({"ev": "looked", "ref": ref})
        with self.assertLogs("merken", "WARNING"), mock.patch("bridge.reader.stop"):
            await self.keep.stop_reading()
        go.set()
        self.assertEqual((self.ws.sent[-1]["why"], self.keep.reads, list(folder.glob("lesen*"))), ("read_stopped", set(), []))

    async def test_unreadable_pictures_are_not_hidden(self):
        self.assertEqual({k: (await self.scan(OVERVIEW, OVERVIEW))[k] for k in ("lost", "weak")}, {"lost": 0, "weak": False})
        self.assertEqual((await self.scan(OVERVIEW, None, OVERVIEW))["lost"], 1)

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
        self.keep.scans["recipe"] = asyncio.get_running_loop().create_future()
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
