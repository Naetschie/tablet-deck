"""Restzeiten und Verdienst (bridge/sctelemetry/trends.py)."""
import unittest

from bridge.sctelemetry.trends import Trends

BASE = {"ship.class": "X", "flight.h2": .8, "flight.qf": .9, "qt.state": "idle", "me.uec": 1000, "me.name": "Pilot",
        "game.mode": "SC_Default"}


class TrendTest(unittest.TestCase):
    def setUp(self):
        self.t = 0.0
        self.x = Trends(clock=lambda: self.t)

    def up(self, dt=1, **kw):
        self.t += dt
        return self.x.update({**BASE, **{k.replace("__", "."): v for k, v in kw.items()}})

    def burn(self, h2, rate, seconds):
        for _ in range(int(seconds * 5)):
            h2 -= rate / 5
            out = self.up(.2, flight__h2=round(h2, 3))
        return h2, out.get("flight.h2_left")

    def test_hydrogen_left(self):
        h2, left = self.burn(.8, .01, 3)
        self.assertIsNone(left)                                     # noch zu kurz
        h2, left = self.burn(h2, .01, 20)
        self.assertAlmostEqual(left, h2 / .01, delta=10)
        for rate in (.001, .0005, .0003):                           # ruhig und auf etwa 15 % genau
            self.x.gap()
            seen, h2 = [], .77
            for _ in range(90):
                h2, left = self.burn(h2, rate, 1)
                seen.append(left)
            seen = [x for i, x in enumerate(seen) if x is not None or i > 30]
            self.assertNotIn(None, seen)
            self.assertLessEqual(len(set(seen)), 4, (rate, seen))
            self.assertAlmostEqual(seen[-1], h2 / rate, delta=.15 * h2 / rate)
        self.assertIsNone(self.up(flight__h2=.9).get("flight.h2_left"))   # getankt
        self.assertIsNone(self.burn(.9, .0001, 30)[1])              # kaum Verbrauch: keine Aussage

    def test_hydrogen_after_boost_ends(self):
        h2, left = self.burn(.8, .01, 20)
        self.assertIsNotNone(left)
        self.assertIsNone(self.burn(h2, 0, 25)[1])

    def test_hydrogen_economical_flight_does_not_blink(self):
        h2, seen = .2, []
        for _ in range(600):
            h2, left = self.burn(h2, .00009, 1)
            seen.append(left)
        first = next(i for i, x in enumerate(seen) if x is not None)
        self.assertLess(first, 90)
        self.assertNotIn(None, seen[first:])

    def test_hydrogen_after_a_break(self):
        for pause in (5, 20, 40, 55, 70, 300):
            self.x.gap()
            self.up(flight__h2=.8)
            self.up(flight__h2=.799)                                # eine Stufe, dann schweben ohne Verbrauch
            self.burn(.799, 0, pause)
            h2, seen = .799, []
            for _ in range(60):
                h2, left = self.burn(h2, .01, 1)
                seen.append((left or 0) - h2 / .01)
            self.assertLess(max(seen), 15, pause)
            self.assertIsNotNone(left, pause)
        self.assertIsNone(self.up(flight__h2=round(h2, 3), flight__landed=True).get("flight.h2_left"))

    def test_hydrogen_rate_change_shows_nothing_wrong(self):
        h2, left = self.burn(.3, .0001, 120)
        h2, left = self.burn(h2, .00005, 200)                       # sehr sparsam: nicht auf dem alten Wert stehen bleiben
        self.assertIsNone(left)
        h2 = .8
        for _ in range(100):
            h2 -= .001
            left = self.up(.2, flight__h2=round(h2, 3), flight__boosting=True).get("flight.h2_left")
        self.assertAlmostEqual(left, h2 / .005, delta=20)
        for i in range(150):
            h2 -= .0001
            left = self.up(.2, flight__h2=round(h2, 3), flight__boosting=False).get("flight.h2_left")
            self.assertTrue(left is None or left > 900, (i, left))  # nie mehr die Restzeit des Boosts
        self.assertAlmostEqual(left, h2 / .0005, delta=.15 * h2 / .0005)

    def jump(self, before, after, end="arrived", **kw):
        self.up(flight__qf=before, **kw)
        self.up(flight__qf=before, qt__state="traveling", **kw)
        self.up(flight__qf=after, qt__state="traveling", **kw)
        return self.up(flight__qf=after, qt__state="cooldown", qt__end=end, **kw).get("flight.qf_jumps")

    def test_jumps_left(self):
        self.assertNotIn("flight.qf_jumps", self.up())
        self.assertEqual(self.jump(.9, .8), 8)
        self.assertEqual(self.jump(.8, .5), 2)                      # Mittel 0,2
        self.assertEqual(self.up(flight__qf=1.0)["flight.qf_jumps"], 5)   # getankt
        self.assertNotIn("flight.qf_jumps", self.up(ship__class="Y"))

    def test_jumps_rounding_and_abort(self):
        self.assertEqual(self.jump(.05, .04), 4)
        self.assertEqual(self.jump(.04, .035, end="aborted"), 3)    # zählt nicht als ganzer Sprung

    def test_jump_with_gap_or_missed_start_does_not_count(self):
        self.up(flight__qf=.9, qt__state="traveling")
        self.assertNotIn("flight.qf_jumps", self.up(flight__qf=.7, qt__state="cooldown"))
        self.up(flight__qf=.7, qt__state="traveling")
        self.x.gap()
        self.assertNotIn("flight.qf_jumps", self.up(flight__qf=.5))

    def test_money(self):
        self.assertNotIn("me.earned", self.up(me__uec=0))
        self.assertNotIn("me.earned", self.up(me__name=None))
        self.assertNotIn("me.earned", self.up(me__uec=5, game__mode="EA_Duel"))
        self.assertEqual(self.up()["me.earned"], 0)
        out = self.up(60, me__uec=6000)
        self.assertEqual((out["me.earned"], out.get("me.earned_h")), (5000, None))
        self.assertEqual(self.up(1740, me__uec=61000)["me.earned_h"], 120000)
        self.assertEqual(self.up(me__uec=0)["me.earned"], -1000)    # alles ausgegeben
        self.x.gap()                                                # Verbindung weg: Sitzung läuft weiter
        self.assertEqual(self.up(me__uec=500)["me.earned"], -500)
        self.x.reset()
        self.assertEqual(self.up(me__uec=500)["me.earned"], 0)


if __name__ == "__main__":
    unittest.main()
