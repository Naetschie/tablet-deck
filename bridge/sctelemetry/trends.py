"""Aus dem Verlauf abgeleitet, nur im Arbeitsspeicher: wie lange der Wasserstoff noch reicht, für wie viele Sprünge der
Quantum-Treibstoff, und wie sich der Kontostand seit Spielstart verändert hat. Ohne genug Daten fehlt der Wert.
"""
import time
from collections import deque

WINDOW_S = 60           # Verbrauch über etwa so viele Sekunden mitteln
MIN_S = 5               # vorher ist es Rauschen
MIN_DROP = .005         # das Spiel meldet Tausendstel
STEADY = .1             # die Anzeige erst ab so viel Abweichung ändern, sonst flackert sie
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
        self.h2, self.level, self.left = deque(), None, None    # Wertwechsel (Zeit, Füllstand), letzter Füllstand, Anzeige
        self.boost = None
        self.before, self.travel = None, False      # Quantum-Treibstoff vor dem laufenden Sprung
        self.jumps = []                 # Verbrauch je Sprung in dieser Sitzung

    def gap(self):
        """Keine Daten: Verbrauch neu messen, ein angefangener Sprung zählt nicht."""
        self._h2(None)
        self.before = None

    def update(self, s):
        if s.get("ship.class") and s["ship.class"] != self.ship:
            self.ship = s["ship.class"]
            self._new_ship()
        if s.get("flight.landed") is True:
            self._h2(None)              # Landepause nicht mitmessen
        if s.get("flight.boosting") != self.boost:      # ganz anderer Verbrauch: neu messen
            self.boost = s.get("flight.boosting")
            self._h2(None)
        out = {"flight.h2_left": self._h2(s.get("flight.h2")), "flight.qf_jumps": self._qf(s), **self._money(s)}
        return {k: v for k, v in out.items() if v is not None}

    def _h2(self, x):
        """Gemessen wird zwischen Wertwechseln: der Füllstand kommt in Stufen, dazwischen sagt die Uhr nichts aus."""
        now, h, was = self.clock(), self.h2, self.level
        self.level = x
        if x is None or was is None or x > was:     # keine Daten, erster Wert, getankt
            h.clear()
            self.left = None
            return None
        if len(h) == 1 and now - h[0][0] > WINDOW_S:    # einzelner alter Punkt: eine Flugpause nicht mitmessen
            h.clear()
        if x < was:
            h.append((now, x))
        while len(h) > 1 and now - h[1][0] >= WINDOW_S:     # mindestens das ganze Fenster, sonst blinkt die Anzeige
            h.popleft()
        # Pause (Schweben, Treiben) am Anfang des Fensters: der erste Abstand ist viel länger als die übrigen
        while len(h) > 3 and h[1][0] - h[0][0] > 4 * (h[-1][0] - h[1][0]) / (len(h) - 2):
            h.popleft()
        if len(h) < 2:
            self.left = None
            return None
        t, drop = h[-1][0] - h[0][0], h[0][1] - h[-1][1]
        if now - h[-1][0] > 2 * t / (len(h) - 1) + 2:   # länger keine Stufe als bisher üblich: Verbrauch hat aufgehört
            h.clear()
            self.left = None
            return None
        if t < MIN_S or drop < MIN_DROP - 1e-6:
            self.left = None            # nicht den alten Wert stehen lassen: er gälte für einen anderen Verbrauch
            return None
        left = x * t / drop
        if left > MAX_LEFT_S:
            self.left = None
        elif self.left is None or abs(left - self.left) > STEADY * self.left:
            self.left = round(left / 10) * 10 if left < 120 else round(left / 60) * 60
        return self.left

    def _qf(self, s):
        x, state = s.get("flight.qf"), s.get("qt.state")
        if x is None or state is None:
            self.before = None
            return None
        if state == "traveling":
            self.travel = True
        else:
            if (self.before is not None and self.travel and self.before - x >= JUMP_MIN
                    and s.get("qt.end") != "aborted"):      # jump.py läuft im selben Frame davor
                self.jumps.append(self.before - x)
            self.before, self.travel = x, False
        if not self.jumps:
            return None
        return int(x / (sum(self.jumps) / len(self.jumps)) + 1e-6)     # 0,04 / 0,01 ist als Kommazahl knapp unter 4

    def _money(self, s):
        # bis der Server Name und Konto schickt, steht hier 0; Arena Commander hat ein eigenes Konto
        uec, now = s.get("me.uec"), self.clock()
        if uec is None or not uec and self.money is None or not s.get("me.name") or s.get("game.mode") not in (None, "SC_Default"):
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
