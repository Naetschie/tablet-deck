"""Tauschplan: Am Ende haben alle gleich viel, keiner gibt her, was er nicht hat, und es sind so wenige Übergaben wie möglich."""
import random
import unittest

from bridge import trade


class Trade(unittest.TestCase):
    def play(self, have, things):
        """Plan ausführen und prüfen -> Zahl der Übergaben"""
        steps, bags = trade.plan(have, things), [dict(h) for h in have]
        for a, b, f in steps:
            self.assertTrue(f)
            for t, n in f.items():
                bags[a][t], bags[b][t] = bags[a].get(t, 0) - n, bags[b].get(t, 0) + n
                self.assertGreaterEqual(min(bags[a][t], bags[b][t]), 0, (have, steps))
        for t in things:
            n = [b.get(t, 0) for b in bags]
            self.assertLessEqual(max(n) - min(n), 1, (have, steps))
            self.assertEqual(sum(n), sum(h.get(t, 0) for h in have))
        return len(steps)

    def test_known_cases(self):
        for have, want in (
                ([{"h": 10}, {}], 1), ([{"h": 5}, {"h": 5}], 0), ([{"h": 1}, {}], 0), ([{}, {}], 0),
                ([{"h": 10}, {}, {"h": 20}, {"h": 10}], 1),                                    # nur zwei treffen sich
                ([{"h": 8}, {"h": 2}, {"h": 9}, {"h": 1}], 2),                                 # zwei Paare statt reihum
                ([{"h": 9, "s": 0}, {"h": 0, "s": 9}], 1),                                     # beide Richtungen sind eine Übergabe
                ([{"h": 9}, {"s": 9}, {"e": 9}], 3)):                                          # jeder braucht etwas von jedem
            self.assertEqual(self.play(have, ["h", "s", "e"]), want, have)

    def test_random(self):
        r = random.Random(7)
        for _ in range(400):
            things = list("abcd"[:r.randint(1, 4)])
            have = [{t: r.choice((0, r.randint(0, 60))) for t in things} for _ in range(r.randint(2, trade.MAX_PEOPLE))]
            n = self.play(have, things)
            if len(things) == 1:
                self.assertLess(n, len(have))

    def test_limits(self):
        self.assertEqual(trade.plan([{"h": 3}], ["h"]), [])
        self.assertEqual(trade.plan([{"h": n} for n in range(trade.MAX_PEOPLE + 1)], ["h"]), [])


if __name__ == "__main__":
    unittest.main()
