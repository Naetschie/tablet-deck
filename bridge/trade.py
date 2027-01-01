"""Tauschplan: Stapelware mit möglichst wenigen Übergaben gleichmäßig verteilen. Nur Rechnung, ohne Spiel und Netz.

Eine Übergabe ist ein Treffen von zweien, egal wie viele Sorten dabei in welche Richtung gehen. n Leute brauchen höchstens n - 1, solange jeder beim Treffen schon hat,
was er weitergibt. Lässt sich eine Gruppe unter sich ausgleichen, spart das eine: Gesucht ist also die Aufteilung mit den meisten solchen Gruppen,
danach die mit den wenigsten bewegten Sorten und Mengen.
"""
from functools import lru_cache
from itertools import permutations, product

MAX_PEOPLE = 8
TREES = 5                       # bis zu so vielen Leuten alle Wege durchprobieren, darüber trifft sich jeder mit demselben


def plan(have, things):
    """have: je Person {Ding: Menge}, things: was verteilt wird -> [(a, b, {Ding: Menge, negativ = von b an a})] in der Reihenfolge der Treffen"""
    n = len(have)
    if not 2 <= n <= MAX_PEOPLE:
        return []
    have = [[p.get(t, 0) for t in things] for p in have]
    totals = [sum(c) for c in zip(*have)]
    share = [t // n for t in totals]

    @lru_cache(None)
    def group(mask):
        """Die Gruppe nur unter sich ausgleichen -> (Übergaben, Sorten, Menge, Schritte) oder None"""
        who = [i for i in range(n) if mask >> i & 1]
        over = {i: [] for i in who}             # was jeder zu viel hat
        for t, base in enumerate(share):
            rest = sum(have[i][t] for i in who) - base * len(who)
            if not 0 <= rest <= (len(who) if totals[t] % n else 0):
                return None
            more = sorted(who, key=lambda i: -have[i][t])[:rest]        # eins mehr behält, wer am meisten hat
            for i in who:
                over[i].append(have[i][t] - base - (i in more))
        return cost(steps(who, over, have))

    @lru_cache(None)
    def best(mask):
        if not mask:
            return 0, 0, 0, ()
        low, sub, out = mask & -mask, mask, None
        while sub:
            if sub & low and (g := group(sub)) and (out is None or g[0] <= out[0]) and (rest := best(mask ^ sub)):
                new = (*(a + b for a, b in zip(g[:3], rest)), g[3] + rest[3])
                if out is None or new[:3] < out[:3]:
                    out = new
            sub = (sub - 1) & mask
        return out

    return [(a, b, {things[t]: v for t, v in enumerate(f) if v}) for a, b, f in best(2 ** n - 1)[3]]


def cost(found):
    return len(found), sum(1 for _, _, f in found for v in f if v), sum(abs(v) for _, _, f in found for v in f), tuple(found)


def steps(who, over, have):
    """Treffen, nach denen keiner der Gruppe mehr zu viel oder zu wenig hat"""
    found = []
    for edges in trees(who):
        left, flows = {i: list(over[i]) for i in who}, []
        for a, b in edges:                      # a hängt nur noch an b
            flows.append((a, b, left[a]))
            left[b] = [x + y for x, y in zip(left[b], left[a])]
        found.append(cost([f for f in flows if any(f[2])]))
    for c in sorted(found, key=lambda c: c[:3]):
        if got := in_order(c[3], have):
            return got
        if not c[3]:
            return []
    return min((gather(hub, who, over) for hub in who), key=lambda s: cost(s)[:3])


def trees(who):
    """Alle Wege, die die Gruppe verbinden, je [(Blatt, woran es hängt)] von außen nach innen"""
    k = len(who)
    if k > TREES:
        yield from ([(i, hub) for i in who if i != hub] for hub in who)
        return
    for code in product(range(k), repeat=k - 2) if k > 2 else [()] if k == 2 else ():
        degree, edges = [1 + code.count(i) for i in range(k)], []
        for c in code:
            leaf = degree.index(1)
            edges.append((who[leaf], who[c]))
            degree[leaf] = 0
            degree[c] -= 1
        a, b = (i for i in range(k) if degree[i] == 1)
        yield [*edges, (who[a], who[b])]


def in_order(flows, have):
    """Reihenfolge, in der jeder schon hat, was er weitergibt, oder None"""
    def possible(order):
        bag = {i: list(have[i]) for a, b, _ in flows for i in (a, b)}
        for a, b, f in order:
            for t, v in enumerate(f):
                bag[a][t] -= v
                bag[b][t] += v
                if bag[a][t] < 0 or bag[b][t] < 0:
                    return False
        return True
    first = sorted(flows, key=lambda f: -min(f[2]))             # wer nur gibt, zuerst
    orders = permutations(first) if len(flows) < TREES else (first, sorted(flows, key=lambda f: -sum(f[2])))
    return next((list(o) for o in orders if possible(o)), None)


def gather(hub, who, over):
    """Erst sammelt einer ein, was die anderen zu viel haben, dann verteilt er. Den letzten trifft er dafür nur einmal."""
    rest = [i for i in who if i != hub and any(over[i])]
    both = [i for i in rest if min(over[i]) < 0 < max(over[i])]
    once = both[-1:]
    give = [(i, hub, [max(v, 0) for v in over[i]]) for i in rest if max(over[i]) > 0 and i not in once]
    take = [(i, hub, [min(v, 0) for v in over[i]]) for i in rest if min(over[i]) < 0 and i not in once]
    return give + [(i, hub, over[i]) for i in once] + take
