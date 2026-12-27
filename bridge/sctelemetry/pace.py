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
CHANGED = .25       # weicht ein Sprung so stark ab, ist ein anderer Antrieb eingebaut: alte Werte verwerfen
MIN_GM, MIN_S, MAX_S = .5, 5, 3600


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


class Pace:
    def __init__(self, root):
        self.path = Path(root) / FILE
        self.ships = self._load()
        self.fits = {k: fit(v) for k, v in self.ships.items()}

    def _load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {str(k): [(float(x), float(y)) for x, y in v if x >= MIN_GM and y >= MIN_S][-KEEP:]
                    for k, v in d.items()}
        except (OSError, ValueError, TypeError, AttributeError):
            return {}

    def add(self, ship, metres, secs):
        """Ein vollständig gesehener, angekommener Sprung."""
        gm = (metres or 0) / 1e9
        if not ship or gm < MIN_GM or not MIN_S <= secs <= MAX_S:
            return
        old = self.ships.pop(ship, [])
        guess = seconds(self.fits.get(ship), gm)
        if guess and abs(secs - guess) > CHANGED * guess:
            old = []
        self.ships[ship] = (old + [(round(gm, 2), round(secs, 1))])[-KEEP:]
        while len(self.ships) > SHIPS:              # am längsten nicht geflogen
            self.fits.pop(next(iter(self.ships)), None)
            del self.ships[next(iter(self.ships))]
        self.fits[ship] = fit(self.ships[ship])
        try:
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.ships), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("Flugzeiten nicht gespeichert: %s", e.__class__.__name__)

    def get(self, ship):
        f = self.fits.get(ship)
        return list(f) if f else None
