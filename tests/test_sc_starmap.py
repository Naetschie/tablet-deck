"""Systemkarte (bridge/sctelemetry/starmap.py) mit erfundenen Orten; es wird nichts aus dem Internet geladen."""
import io
import json
import math
import tempfile
import threading
import time
import unittest
from pathlib import Path

from bridge.sctelemetry import starmap as M

XY = {1: (0, 0), 2: (20, 0), 3: (0, 40), 4: (-30, -30), 5: (22, 0), 6: (60, 10), 7: (-50, 20)}


def orbit(i, name, live=1, **kind):
    return {"id": i, "id_star_system": 9, "name": name, "is_available_live": live, **kind}


ORBITS = [orbit(1, "Sol (Star)", is_star=1), orbit(2, "Alpha", is_planet=1), orbit(3, "Beta", is_planet=1), orbit(4, "Gamma", is_planet=1),
          orbit(5, "Alpha Lagrange Point 1", is_lagrange=1), orbit(6, "Nord Gateway (Sol system)", is_jump_point=1), orbit(7, "Fels", live=0),
          orbit(8, "Ohne Entfernung"), orbit(9, "Weg", live=0)]
DIST = [{"id_orbit_origin": a, "id_orbit_destination": b, "distance": str(round(math.dist(XY[a], XY[b])))} for a in XY for b in XY if a != b]


def at(i, name, nick=None, **more):
    return {"id_star_system": 9, "id_orbit": i, "name": name, "nickname": nick, "is_available_live": 1, **more}


REPLY = {"star_systems": [{"id": 9, "name": "Sol", "is_available_live": 1}, {"id": 3, "name": "Leer", "is_available_live": 0}],
         "orbits": ORBITS, "orbits_distances?id_star_system=9": DIST + [{"id_orbit_origin": 2, "id_orbit_destination": 3, "distance": "x"}],
         "space_stations": [at(5, "ALP-L1 Stille Station", "ALP-L1"), at(2, "Alter Hafen", is_decommissioned=1), at(2, "Neuer Hafen")],
         "moons": [at(2, "Mond A")], "cities": [at(7, "Felsstadt")], "outposts": [at(3, "Mine 7", "M7")]}


def build():
    return M.build(REPLY.__getitem__)


class LayoutTest(unittest.TestCase):
    def test_positions_match_distances(self):
        s = build()["systems"][0]
        p = {x["id"]: x for x in s["places"]}
        for k, gm in s["dist"].items():
            a, b = (p[int(i)] for i in k.split("-"))
            self.assertAlmostEqual(math.hypot(a["x"] - b["x"], a["y"] - b["y"]), gm, delta=1.6, msg=k)

    def test_missing_pair_is_no_error(self):
        pos = M.place({1: 10, 2: 10, 3: 5}, {(1, 2): 20})
        self.assertAlmostEqual(math.dist(pos[1], pos[2]), 20, delta=.2)
        self.assertEqual(len(pos), 3)

    def test_places(self):
        s = build()["systems"][0]
        by = {x["name"]: x for x in s["places"]}
        self.assertEqual(set(by), {"Alpha", "Beta", "Gamma", "ALP-L1", "Nord Gateway", "Fels"})     # Fels: live über die Stadt
        self.assertEqual((by["Fels"]["kind"], by["Nord Gateway"]["kind"], by["ALP-L1"]["kind"]), ("planet", "gate", "point"))
        self.assertEqual(by["Alpha"]["near"], ["Neuer Hafen", "Mond A"])
        for name, i in (("alp-l1 stille station", 5), ("Alpha Lagrange Point 1", 5), ("Nord Gateway", 6), ("Mine 7", 3), ("Felsstadt", 7)):
            self.assertEqual(s["names"][M.norm(name)], i, name)

    def test_broken_rows_do_not_cost_the_map(self):
        more = {"orbits": ORBITS + [{"id_star_system": 9, "name": "ohne Nummer"}, orbit("7", "Text")],
                "orbits_distances?id_star_system=9": DIST + [{"id_orbit_origin": None, "id_orbit_destination": "3", "distance": "5"}]}
        self.assertEqual(M.build({**REPLY, **more}.__getitem__)["systems"], build()["systems"])
        two = {**REPLY, "star_systems": REPLY["star_systems"] + [{"id": 5, "name": "Kaputt", "is_available_live": 1}],
               "orbits_distances?id_star_system=5": None}
        with self.assertLogs("starmap", "WARNING"):
            self.assertEqual(len(M.build(two.__getitem__)["systems"]), 1)

    def test_failed_fetch_stops_everything(self):
        """Sonst ersetzte eine halbe Karte die gute alte."""
        def get(path):
            if path.startswith("orbits_distances"):
                raise ValueError("unerwartete Antwort")
            return REPLY[path]
        with self.assertRaises(ValueError):
            M.build(get)

    def test_nothing_usable(self):
        with self.assertRaises(ValueError):
            M.build(lambda p: [])

    def test_fetch_checks_reply(self):
        seen = []

        def opener(body):
            def f(req, timeout):
                seen.append(req)
                return io.BytesIO(body)
            return f
        self.assertEqual(M.fetch("moons", opener(b'{"data": [{"id": 1}, 5]}')), [{"id": 1}])
        self.assertEqual(dict(seen[0].header_items()), {"User-agent": M.CLIENT})      # sonst nichts über den Nutzer
        for body in (b"[]", b'{"data": 1}', b"<html>"):
            with self.assertRaises(ValueError):
                M.fetch("moons", opener(body))


class Loaded:
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path, self.on, self.calls, self.t = Path(tmp.name) / "sc_map.json", True, 0, time.time() + 5   # build() stempelt mit der echten Uhr, das darf nie danach liegen
        self.fail = False

        def make():
            self.calls += 1
            if self.fail:
                raise OSError
            return build()
        self.make = make
        self.m = M.StarMap(self.path, lambda: self.on, make, lambda: self.t)

    def wait(self):
        for t in threading.enumerate():
            if t.name == "starmap":
                t.join(5)

    def loaded(self):
        self.assertTrue(self.m.refresh())
        self.wait()
        return self.m


class HubTest(Loaded, unittest.TestCase):
    def test_off_loads_and_sends_nothing(self):
        self.on = False
        self.assertFalse(self.m.refresh(again=True))
        self.assertEqual((self.calls, self.m.message()["on"], self.m.update({"me.where": ["Sol", "Alpha"]})), (0, False, {}))
        self.assertNotIn("systems", self.m.message())

    def test_cached_and_refreshed_weekly(self):
        self.loaded()
        again = M.StarMap(self.path, lambda: True, self.make, lambda: self.t)
        self.assertEqual(again.data["systems"][0]["name"], "Sol")
        self.assertFalse(again.refresh())
        self.t += M.REFRESH_S + 5
        self.assertTrue(again.refresh())
        self.wait()
        self.assertEqual(self.calls, 2)
        self.assertNotIn("names", again.message()["systems"][0])

    def test_failure_keeps_old_map_and_waits(self):
        self.loaded()
        self.fail, self.t = True, self.t + M.REFRESH_S + 5
        self.m.refresh()
        self.wait()
        self.assertTrue(self.m.data and self.m.message()["failed"])
        self.assertFalse(self.m.refresh())
        self.assertTrue(self.m.refresh(again=True))
        self.wait()

    def test_broken_file(self):
        for raw in ("", "[]", '{"version": 1}', '{"version": 1, "systems": []}'):
            self.path.write_text(raw, encoding="utf-8")
            self.assertIsNone(M.StarMap(self.path, lambda: True).data)

    def test_place_last_known_and_jump(self):
        m = self.loaded()
        self.assertEqual(m.update({"me.where": ["Sol", "Alpha", "Mond A", "Loch 5"]}), {"map.sys": "Sol", "map.at": 2})
        self.assertEqual(m.update({"me.where": ["Sol"]}), {"map.sys": "Sol", "map.at": 2, "map.last": True})
        fly = {"qt.state": "traveling", "qt.dest": "Mine 7", "qt.total": 4e10}      # qt.total: Beginn gesehen (jump.py)
        self.assertEqual(m.update({"me.where": ["Sol"], **fly}), {"map.sys": "Sol", "map.at": 2, "map.to": 3})
        self.assertEqual(m.update({"me.where": ["Sol", "Beta"], **fly})["map.at"], 2)        # Start bleibt bis zum Ende
        end = {"me.where": ["Sol"], "qt.state": "idle", "qt.end": "arrived", "qt.end_dest": "Mine 7"}
        self.assertEqual(m.update(end)["map.at"], 3)
        blind = {"qt.state": "traveling", "qt.dest": "Alpha"}       # Beginn verpasst: keinen Start raten
        self.assertEqual(m.update({"me.where": ["SOL ", "Alpha"], **blind}), {"map.sys": "Sol", "map.to": 2})
        self.assertEqual(m.update({"me.where": ["Anderswo", "X"]}), {"map.sys": "Anderswo"})
        self.assertEqual(m.update({}), {})


class FlightTimeTest(Loaded, unittest.TestCase):
    def test_time_before_the_jump(self):
        m, ship = self.loaded(), {"ship.class": "TEST_Ship"}
        here = {"me.where": ["Sol", "Alpha"], "qt.dest": "Mine 7", **ship}
        out = m.update(here)
        self.assertEqual((out["map.gm"], out.get("map.eta"), out.get("map.pace")), (45, None, None))
        out = m.update(here, (45e9, 90.0))
        self.assertEqual((out["map.gm"], out["map.eta"]), (45, 90))
        self.assertNotIn("map.eta", m.update({**here, "ship.class": "Anderes"}))
        self.assertNotIn("map.gm", m.update({**here, "qt.state": "traveling", "qt.total": 1}))
        self.assertNotIn("map.gm", m.update({**here, "me.where": ["Sol"]}))         # Ort nur zuletzt bekannt
        self.on = False
        m.update(here, (45e9, 95.0))                # Karte aus: nichts speichern
        self.assertEqual(len(m.pace.ships["TEST_Ship"]), 1)


if __name__ == "__main__":
    unittest.main()
