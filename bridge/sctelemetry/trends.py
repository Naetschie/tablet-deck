"""Aus dem Verlauf abgeleitet, nur im Arbeitsspeicher: wie lange der Wasserstoff noch reicht, für wie viele Sprünge der
Quantum-Treibstoff, und wie sich der Kontostand seit Spielstart verändert hat. Ohne genug Daten fehlt der Wert.
"""
import time
from collections import deque

WINDOW_S = 20           # Verbrauch über so viele Sekunden mitteln
MIN_S = 5               # vorher ist es Rauschen
MIN_DROP = .005         # das Spiel meldet Tausendstel
MAX_LEFT_S = 3600       # länger ist keine brauchbare Aussage
JUMP_MIN = .002         # weniger Verbrauch: kein echter Sprung
HOUR_AFTER_S = 600      # je Stunde erst nach zehn Minuten hochrechnen


class Trends:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.reset()

    def reset(self):
        """Spiel beendet."""
        self.money = None               # (Kontostand, Zeitpunkt) beim ersten Wert
        self.ship = None
        self._new_ship()

    def _new_ship(self):
        self.h2 = deque()               # (Zeit, Füllstand), höchstens zwei je Sekunde
        self.before, self.travel = None, False      # Quantum-Treibstoff vor dem laufenden Sprung
        self.jumps = []                 # Verbrauch je Sprung in dieser Sitzung

    def gap(self):
        """Keine Daten: Verbrauch neu messen, ein angefangener Sprung zählt nicht."""
        self.h2.clear()
        self.before = None

    def update(self, s):
        if s.get("ship.class") and s["ship.class"] != self.ship:
            self.ship = s["ship.class"]
            self._new_ship()
        out = {"flight.h2_left": self._h2(s.get("flight.h2")), "flight.qf_jumps": self._qf(s), **self._money(s)}
        return {k: v for k, v in out.items() if v is not None}

    def _h2(self, x):
        now, h = self.clock(), self.h2
        if x is None:
            h.clear()
            return None
        if h and x > h[-1][1]:
            h.clear()                   # getankt oder nachgesammelt
        if not h or now - h[-1][0] >= .5:
            h.append((now, x))
        while now - h[0][0] > WINDOW_S:
            h.popleft()
        t, drop = now - h[0][0], h[0][1] - x
        if t < MIN_S or drop < MIN_DROP:
            return None
        left = x * t / drop
        # grob runden, sonst flackert die Zahl
        return None if left > MAX_LEFT_S else round(left / 10) * 10 if left < 120 else round(left / 60) * 60

    def _qf(self, s):
        x, state = s.get("flight.qf"), s.get("qt.state")
        if x is None or state is None:
            self.before = None
            return None
        if state == "traveling":
            self.travel = True
        else:
            if self.before is not None and self.travel and self.before - x >= JUMP_MIN:
                self.jumps.append(self.before - x)
            self.before, self.travel = x, False
        if not self.jumps:
            return None
        return int(x / (sum(self.jumps) / len(self.jumps)))

    def _money(self, s):
        # bis der Server Name und Konto schickt, steht hier 0; Arena Commander hat ein eigenes Konto
        uec, now = s.get("me.uec"), self.clock()
        if not uec or not s.get("me.name") or s.get("game.mode") not in (None, "SC_Default"):
            return {}
        if self.money is None:
            self.money = (uec, now)
        diff, t = uec - self.money[0], now - self.money[1]
        out = {"me.earned": diff}
        if t >= HOUR_AFTER_S:
            # je Minute neu und auf drei Stellen, sonst änderte sich der Zustand mit jedem Frame
            hour = diff / (t // 60 * 60) * 3600
            out["me.earned_h"] = int(float(f"{hour:.3g}"))
        return out
