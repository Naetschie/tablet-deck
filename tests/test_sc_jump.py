"""Quantumsprung im Hub (bridge/sctelemetry/jump.py): Gesamtstrecke, Startort und Ende."""
import unittest

from bridge.sctelemetry.jump import END_S, JumpTracker

IDLE = {"qt.state": "aligning", "me.where": ["Stanton", "ArcCorp"]}
OVER = {"qt.state": "cooldown", "me.where": ["Stanton", "Crusader"]}


def go(dist=None, eta=None, dest="Crusader"):
    s = {"qt.state": "traveling", "qt.dist": dist, "qt.eta": eta, "qt.dest": dest}
    return {k: v for k, v in s.items() if v is not None}


class JumpTest(unittest.TestCase):
    def setUp(self):
        self.now = 100.0
        self.t = JumpTracker(clock=lambda: self.now)

    def run_all(self, *states):
        """None = Datenlücke. Gibt das Ergebnis des letzten Zustands zurück."""
        out = None
        for s in states:
            out = self.t.gap() if s is None else self.t.update(s)
        return out

    def test_start_seen(self):
        self.assertEqual(self.run_all(IDLE, go(dest=None)), {"qt.from": "ArcCorp"})     # erster Frame ohne Strecke
        self.assertEqual(self.run_all(go(40e9), go(10e9)), {"qt.from": "ArcCorp", "qt.total": 40e9})

    def test_duration_only_when_seen_completely(self):
        def fly(*mid):
            self.setUp()
            self.run_all(IDLE, go(40e9, 90))
            for s in mid:
                self.now += 30
                self.run_all(s)
            self.now += 30
            self.run_all(OVER)
            return self.t.done
        self.assertEqual(fly(go(1e9, 1)), (40e9, 60.0))
        self.run_all(OVER)
        self.assertIsNone(self.t.done)              # nur einmal melden
        self.assertIsNone(fly(go(20e9, 50)))        # abgebrochen
        self.assertIsNone(fly(None, go(1e9, 1)))    # Lücke
        self.setUp()
        self.run_all(go(40e9, 1), OVER)             # Beginn verpasst
        self.assertIsNone(self.t.done)

    def test_start_missed(self):
        self.assertEqual(self.run_all(go(40e9), go(10e9)), {})

    def test_gap_in_same_jump_keeps_route(self):
        for gap in (None, {"game.state": "in_game"}):       # Verbindung weg oder aufgestanden
            self.setUp()
            self.assertEqual(self.run_all(IDLE, go(40e9), gap, go(20e9))["qt.total"], 40e9)

    def test_other_jump_after_gap(self):
        for s in (go(50e9), go(5e9, dest="Hurston")):
            self.setUp()
            self.assertEqual(self.run_all(IDLE, go(40e9), None, s), {})

    def test_second_jump_starts_fresh(self):
        self.assertEqual(self.run_all(IDLE, go(40e9), OVER, go(8e9)), {"qt.from": "Crusader", "qt.total": 8e9})

    def test_jitter_at_destination_is_same_jump(self):
        self.assertEqual(self.run_all(IDLE, go(40e9), go(100), go(5000))["qt.total"], 40e9)

    def test_arrived_and_aborted(self):
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), go(1e9, 2), OVER),
                         {"qt.end": "arrived", "qt.end_dist": 1e9, "qt.end_dest": "Crusader"})
        self.setUp()
        want = {"qt.end": "aborted", "qt.end_dist": 12e9, "qt.end_dest": "Crusader"}
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), OVER), want)
        self.setUp()        # Restzeit und Strecke verschwinden einen Frame vor dem Zustandswechsel
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), go(dest=None), OVER), want)

    def test_no_end_when_unsure(self):
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), None, OVER), {})              # Ende lag in der Lücke
        self.assertEqual(self.run_all(IDLE, go(), OVER), {})                            # nie eine Restzeit
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), {}, OVER), {})                # Spiel im Menü
        self.assertEqual(self.run_all(go(12e9, 30), go(5e9, dest="Hurston"), OVER), {})  # neuer Sprung ohne Restzeit
        self.assertEqual(self.run_all(IDLE, go(12e9, 30), None, go(1e9, 2), OVER)["qt.end"], "arrived")

    def test_end_expires(self):
        self.run_all(IDLE, go(1e9, 2), OVER)
        self.now += END_S - 1
        self.assertEqual(self.t.update(OVER)["qt.end"], "arrived")
        self.now += 1
        self.assertEqual(self.t.update(OVER), {})


if __name__ == "__main__":
    unittest.main()
