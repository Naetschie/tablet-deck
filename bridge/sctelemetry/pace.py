"""Flugzeit im Quantumsprung schätzen: Das Spiel meldet Antrieb und Reisetempo vor dem Sprung nicht. Der Hub misst deshalb
die eigenen Sprünge und merkt sich je Schiff Strecke und Dauer (sc_quantum.json, bleibt am PC, gitignoriert).

Gerechnet wird Dauer = Anlauf + Strecke / Tempo. Beides trennen lässt sich erst mit verschieden langen Sprüngen; bis dahin
gilt die Schätzung nur für ähnliche Strecken. Außerhalb des gemessenen Bereichs gibt es keine.
"""
import json
import logging
import os
from pathlib import Path

log = logging.getLogger("pace")

FILE = "sc_quantum.json"
KEEP = 12           # Sprünge je Schiff
SHIPS = 100
SPREAD = 1.5        # ab diesem Verhältnis längster/kürzester Sprung lassen sich Anlauf und Tempo trennen
REACH = 1.5         # so weit über den gemessenen Bereich hinaus gilt die Schätzung
CHANGED = .25       # so starke Abweichung: Ausreißer (Server hakt) oder, beim zweiten Mal in Folge, ein anderer Antrieb
NEAR = 1.2          # ohne bekannten Anlauf sind nur so ähnlich lange Sprünge vergleichbar
MIN_GM, MAX_GM, MIN_S, MAX_S = .5, 1e4, 5, 3600


def fit(jumps):
    """[(Gm, s)] -> (Anlauf s, s je Gm, von Gm, bis Gm) oder None"""
    if not jumps:
        return None
    xs, ys, n = [j[0] for j in jumps], [j[1] for j in jumps], len(jumps)
    lo, hi, a, b = min(xs), max(xs), 0.0, sum(ys) / sum(xs)
    if hi >= lo * SPREAD:
        mx, my = sum(xs) / n, sum(ys) / n
        slope = sum((x - mx) * (y - my) for x, y in jumps) / sum((x - mx) ** 2 for x in xs)
        if slope > 0 and my - slope * mx >= 0:      # sonst Messfehler: beim einfachen Verhältnis bleiben
            a, b = my - slope * mx, slope
    return round(a, 1), round(b, 3), round(lo / REACH, 2), round(hi * REACH, 2)


def seconds(f, gm):
    return f[0] + f[1] * gm if f and f[2] <= gm <= f[3] else None


def odd(base, jump):
    """Passt der Sprung nicht zu den bisherigen? 1 = viel langsamer, -1 = viel schneller, 0 = passt, None = nicht vergleichbar"""
    f, (gm, s) = fit(base), jump
    if not f or not (f[2] <= gm <= f[3] if f[0] else any(max(gm / x, x / gm) <= NEAR for x, _ in base)):
        return None
    guess = f[0] + f[1] * gm
    return 0 if abs(s - guess) <= CHANGED * guess else 1 if s > guess else -1


def extend(jumps, new):
    """Neuen Sprung anhängen. Ein Ausreißer zählt nicht und fliegt mit dem nächsten Sprung. Nur wenn der genauso
    abweicht, ist es ein anderer Antrieb: Dann gelten nur noch diese zwei. Sind sie vergleichbar, müssen sie auch
    zueinander passen; das immer zu verlangen hieße, den Antrieb bei stets verschieden langen Sprüngen nie zu erkennen."""
    last = odd(jumps[:-1], jumps[-1]) if len(jumps) > 1 else None
    if last:
        other = odd(jumps[:-1], new) == last and not odd(jumps[-1:], new)
        jumps = jumps[-1:] if other else jumps[:-1]
    return (jumps + [new])[-KEEP:]


def usable(jumps):
    return jumps[:-1] if len(jumps) > 1 and odd(jumps[:-1], jumps[-1]) else jumps


class Pace:
    def __init__(self, root):
        self.path = Path(root) / FILE
        self.ships = self._load()
        self.fits = {k: fit(usable(v)) for k, v in self.ships.items()}

    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(k): [(float(x), float(y)) for x, y in v
                             if MIN_GM <= x <= MAX_GM and MIN_S <= y <= MAX_S][-KEEP:] for k, v in d.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def add(self, ship, metres, secs):
        """Ein vollständig gesehener, angekommener Sprung."""
        gm = (metres or 0) / 1e9
        if not ship or not MIN_GM <= gm <= MAX_GM or not MIN_S <= secs <= MAX_S:
            return
        self.ships[ship] = extend(self.ships.pop(ship, []), (round(gm, 2), round(secs, 1)))
        while len(self.ships) > SHIPS:              # am längsten nicht geflogen
            self.fits.pop(next(iter(self.ships)), None)
            del self.ships[next(iter(self.ships))]
        self.fits[ship] = fit(usable(self.ships[ship]))
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.ships), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("Flugzeiten nicht gespeichert: %s", e.__class__.__name__)

    def get(self, ship):
        f = self.fits.get(ship)
        return list(f) if f else None
