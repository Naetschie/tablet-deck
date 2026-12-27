"""Ansagen (bridge/sctelemetry/callouts.py): wann welche fällig ist."""
import re
import unittest
from pathlib import Path

from bridge.sctelemetry import callouts as K

ROOT = Path(__file__).resolve().parent.parent
FLY = {"ship.class": "X", "ship.type": "spaceship", "ship.mode": "scm", "flight.landed": False, "flight.ralt": 900,
       "flight.vs": -5, "flight.speed": 40, "flight.gear": "deployed", "warn.misl": "nominal", "shield.level": 1,
       "cm.decoy": 40, "flight.h2": .9, "flight.qf": .9, "qt.state": "idle"}


class CalloutTest(unittest.TestCase):
    def setUp(self):
        self.t = 100.0
        self.c = K.Callouts(clock=lambda: self.t)

    def say(self, dt=2, **kw):
        self.t += dt
        return self.c.update({**FLY, **{k.replace("__", "."): v for k, v in kw.items()}})

    def test_descent_calls_each_height_once(self):
        said = [self.say(flight__ralt=r, flight__vs=-2) for r in (900, 480, 450, 195, 98, 90, 49, 29, 19, 9, 4)]
        self.assertEqual([x for x in said if x], [f"height.{h}" for h in K.HEIGHTS])

    def test_height_again_after_climb(self):
        self.say()
        self.assertEqual(self.say(flight__ralt=95), "height.100")
        self.assertIsNone(self.say(20, flight__ralt=110))                   # pendelt um die Grenze
        self.assertIsNone(self.say(flight__ralt=95))
        self.say(flight__ralt=130, flight__vs=5)
        self.assertEqual(self.say(flight__ralt=95), "height.100")

    def test_no_height_when_climbing_or_missed(self):
        self.assertIsNone(self.say(flight__ralt=5, flight__vs=8))
        self.assertIsNone(self.say(flight__ralt=95, flight__vs=8))
        self.c.gap()
        self.say()
        self.assertIsNone(self.say(flight__ralt=70, flight__vs=-2))     # an 100 vorbei, 50 noch nicht erreicht

    def test_fast_low_flight_is_no_landing(self):
        fast = {"flight__gear": "retracted", "flight__speed": 300}
        self.say(**fast)
        self.assertIsNone(self.say(flight__ralt=95, flight__vs=-2, **fast))
        self.assertEqual(self.say(flight__ralt=95, flight__vs=-40, **fast), "sink")

    def test_gear_and_sink_repeat(self):
        up = {"flight__gear": "retracted", "flight__ralt": 140, "flight__vs": -2}
        self.say()
        self.assertEqual(self.say(**up), "gear")
        self.assertIsNone(self.say(**up))
        self.assertEqual(self.say(7, **up), "gear")
        self.assertIsNone(self.say(9, **up))                            # zweimal je Anflug reicht
        hard = {"flight__ralt": 25, "flight__vs": -10}
        self.assertEqual(self.say(**hard), "sink")
        self.assertIsNone(self.say(.5, **hard))
        self.assertEqual(self.say(3, **hard), "sink")

    def test_gear_over_buildings_twice_only(self):
        up = {"flight__gear": "retracted", "flight__vs": -2}
        said = [self.say(5, flight__ralt=190 if i % 2 else 140, **up) for i in range(1, 40)]
        self.assertEqual(said.count("gear"), 2)
        self.say(flight__gear="retracted", flight__ralt=300, flight__vs=8)   # durchgestartet
        self.assertEqual(self.say(9, flight__ralt=140, **up), "gear")

    def test_no_gear_after_takeoff_or_hovering(self):
        self.say()
        self.say(flight__landed=True, flight__ralt=3)
        for _ in range(4):
            self.assertIsNone(self.say(9, flight__gear="retracted", flight__ralt=30, flight__vs=-.6))
        self.c.gap()                                                    # Hub startet mitten im Schweben
        self.assertIsNone(self.say(flight__gear="retracted", flight__ralt=140, flight__vs=-2))

    def test_height_over_buildings_not_repeated(self):
        self.say()
        said = [self.say(flight__ralt=r, flight__vs=-2) for r in (95, 140, 95, 140, 95)]
        self.assertEqual([x for x in said if x], ["height.100"])

    def test_not_on_ground_or_without_values(self):
        for kw in ({"flight__landed": True}, {"flight__landed": None}, {"flight__ralt": None}, {"flight__vs": None},
                   {"ship__type": "gravlev"}):
            self.c.gap()
            self.say()                                                  # für jeden Fall neu scharf
            self.assertIsNone(self.say(**{"flight__ralt": 9, "flight__vs": -9, **kw}), kw)

    def test_arrival(self):
        jump = lambda eta, **kw: self.say(qt__state="traveling", qt__eta=eta, flight__ralt=None, **kw)  # noqa: E731
        self.assertEqual([jump(e) for e in (60, 31, 30, 31, 30, 10, 3)],
                         [None, None, "eta.30", None, None, "eta.10", None])
        self.say(flight__ralt=None)
        self.assertIsNone(jump(25))                                     # kurzer Sprung: 30 war nie voraus
        self.assertEqual(jump(9), "eta.10")
        self.say(flight__ralt=None)
        jump(60)
        self.assertIsNone(jump(None))                                   # Abbruch: Restzeit weg
        self.assertIsNone(self.say(qt__state="cooldown", qt__eta=10, flight__ralt=None))

    def test_missile_first_and_interrupts(self):
        self.say()
        self.assertEqual(self.say(flight__ralt=95), "height.100")
        self.assertIsNone(self.say(.3, flight__ralt=95, shield__level=.1))   # unwichtiger: warten
        self.assertEqual(self.say(.1, warn__misl="minor_flashing", shield__level=.1), "missile")
        self.assertIsNone(self.say(.5, warn__misl="major_on", shield__level=.1))
        self.assertEqual(self.say(1, warn__misl="major_on", shield__level=.1), "shield")   # nachgeholt
        self.assertEqual(self.say(4, warn__misl="major_on"), "missile")

    def test_shield_only_in_combat_mode(self):
        self.say()
        self.assertIsNone(self.say(ship__mode="navigation", shield__level=0))
        self.assertIsNone(self.say(shield__level=.1))                   # lädt nach dem Umschalten erst auf
        self.say(shield__level=.8)
        self.assertIsNone(self.say(shield__level=.1, pwr__shields=False))
        self.say(shield__level=.8)
        self.assertIsNone(self.say(shield__level=.1, pwr__plant=False))  # Strom gesamt aus
        self.say(shield__level=.8)
        self.assertIsNone(self.say(shield__level=.1, flight__landed=True))
        self.say(shield__level=.8)
        self.assertEqual(self.say(shield__level=.2), "shield")

    def test_supplies_once(self):
        self.say()
        self.assertEqual(self.say(cm__decoy=0), "decoy")
        self.assertIsNone(self.say(cm__decoy=0))
        self.assertEqual(self.say(flight__h2=.19), "fuel")
        self.assertIsNone(self.say(flight__h2=.21))
        self.assertEqual(self.say(flight__qf=.1, flight__h2=.21), "qfuel")

    def test_silent_after_gap_and_ship_change(self):
        low = {"shield__level": .1, "cm__decoy": 0, "flight__h2": .1, "flight__ralt": 95, "flight__vs": -2}
        self.assertIsNone(self.say(**low))                              # Hub startet mittendrin
        self.say()
        self.c.gap()
        self.assertIsNone(self.say(**low))
        self.say()
        self.assertIsNone(self.say(ship__class="Y", **low))

    def test_groups(self):
        self.c.groups = {"quantum"}
        self.say()
        self.assertIsNone(self.say(flight__ralt=95, warn__misl="major_on", shield__level=.1))
        self.assertEqual(self.say(flight__h2=.1), "fuel")

    def test_same_limits_as_page(self):
        js = (ROOT / "web/sc/ui.js").read_text(encoding="utf-8")
        m = re.search(r"SOFT = (\d+), WARN_S = \d+, BAD_S = (\d+)", js)
        self.assertEqual((K.SOFT, K.BAD_S), (int(m[1]), int(m[2])))


if __name__ == "__main__":
    unittest.main()
