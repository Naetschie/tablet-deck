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
        self.assertIsNone(self.up(flight__h2=.9).get("flight.h2_left"))   # getankt
        self.assertIsNone(self.burn(.9, .0001, 30)[1])              # kaum Verbrauch: keine Aussage

    def test_hydrogen_after_boost_ends(self):
        h2, left = self.burn(.8, .01, 20)
        self.assertIsNotNone(left)
        self.assertIsNone(self.burn(h2, 0, 25)[1])

    def jump(self, before, after, **kw):
        self.up(flight__qf=before, **kw)
        self.up(flight__qf=before, qt__state="traveling", **kw)
        self.up(flight__qf=after, qt__state="traveling", **kw)
        return self.up(flight__qf=after, qt__state="cooldown", **kw).get("flight.qf_jumps")

    def test_jumps_left(self):
        self.assertNotIn("flight.qf_jumps", self.up())
        self.assertEqual(self.jump(.9, .8), 8)
        self.assertEqual(self.jump(.8, .5), 2)                      # Mittel 0,2
        self.assertEqual(self.up(flight__qf=1.0)["flight.qf_jumps"], 5)   # getankt
        self.assertNotIn("flight.qf_jumps", self.up(ship__class="Y"))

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
        self.x.gap()                                                # Verbindung weg: Sitzung läuft weiter
        self.assertEqual(self.up(me__uec=500)["me.earned"], -500)
        self.x.reset()
        self.assertEqual(self.up(me__uec=500)["me.earned"], 0)


if __name__ == "__main__":
    unittest.main()
