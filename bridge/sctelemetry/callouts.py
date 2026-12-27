"""Ansagen: Zustand aus reduce() -> welcher Text jetzt gesprochen werden soll. Hier steht nur die Entscheidung, die
Ausgabe (PC oder Tablet) kommt getrennt dazu.

Jede Ansage muss erst scharf werden: Der gute Zustand (hoch genug, Schild voll ...) muss vorher zu sehen gewesen sein.
Deshalb spricht nach dem Einsteigen, nach einer Datenlücke oder beim Start des Hubs nichts von allein. Ausnahme sind
„missile“ und „sink“: Diese Gefahren gelten sofort.
Die Grenzen sind Startwerte und im Spiel noch nicht abgestimmt.
"""
import time

HEIGHTS = (500, 200, 100, 50, 30, 20, 10)       # m über Grund
ETAS = (30, 10)                                 # s bis zur Ankunft
# Reihenfolge = Vorrang; die Höhen und Ankünfte teilen sich je einen Platz
GROUPS = {"missile": "combat", "sink": "landing", "gear": "landing", "height": "landing", "shield": "combat",
          "decoy": "combat", "eta": "quantum", "fuel": "quantum", "qfuel": "quantum"}
RANK = {k: i for i, k in enumerate(GROUPS)}
# frühestens nach so vielen Sekunden dieselbe Ansage; Höhe: über Gebäuden und Gelände springt die Radarhöhe
REPEAT_S = {"missile": 5, "sink": 3, "gear": 8, "height": 20}
HOLD_S = 1.2            # so lange spricht eine Ansage; nur eine wichtigere darf sie unterbrechen
SOFT, BAD_S = 3, 4      # Sinkrate wie auf der Seite (web/sc/ui.js): ab SOFT m/s und unter BAD_S s bis zum Boden
SLOW = 75               # m/s: schneller und mit eingefahrenem Fahrwerk ist es ein Tiefflug, keine Landung
GEAR_M = 150            # darunter gehört das Fahrwerk heraus; nicht auf einer Höhe, sonst fallen sie sich ins Wort
GEAR_TIMES = 2          # höchstens so oft je Anflug
ETA_SLACK = 3           # s: die gerundete Restzeit darf um die Grenze schwanken


class Callouts:
    def __init__(self, clock=time.monotonic, groups=("landing", "quantum", "combat")):
        self.clock, self.groups = clock, set(groups)
        self.gap()

    def gap(self):
        """Keine Daten oder anderes Schiff: alles entschärfen."""
        self.armed, self.said_at = set(), {}
        self.last, self.ship = None, None       # last = (Vorrang, Zeitpunkt)
        self.gear_left = None                   # verbleibende Ansagen „Fahrwerk“ im Anflug; None = noch nie hoch genug

    def update(self, s):
        """-> Name der Ansage ("height.100", "sink", ...) oder None."""
        if s.get("ship.class") != self.ship:
            self.gap()
            self.ship = s.get("ship.class")
        now = self.clock()
        due = [k for k in self._due(s) if GROUPS[k.split(".")[0]] in self.groups]
        for key in sorted(due, key=lambda k: RANK[k.split(".")[0]]):
            kind = key.split(".")[0]
            if now - self.said_at.get(key, -1e9) < REPEAT_S.get(kind, 0):
                continue
            if self.last and now - self.last[1] < HOLD_S and RANK[kind] >= self.last[0]:
                return None                     # bleibt scharf und kommt danach, falls es dann noch stimmt
            self.armed.discard(key)
            if kind == "gear":
                self.gear_left -= 1
            self.said_at[key], self.last = now, (RANK[kind], now)
            return key
        return None

    def _once(self, key, good, bad, off=False):
        """Einmal je Wechsel von gut nach schlecht; off entschärft (Wert gilt gerade nicht)."""
        if off:
            self.armed.discard(key)
        elif good:
            self.armed.add(key)
        return bad and key in self.armed

    def _due(self, s):
        due = []
        if (s.get("warn.misl") or "").startswith(("minor", "major")):
            due.append("missile")
        self._landing(s, due)
        flying = s.get("qt.state") == "traveling"
        eta = s.get("qt.eta")
        for t in ETAS:
            if self._once(f"eta.{t}", eta is not None and eta > t + ETA_SLACK, eta is not None and t - 3 <= eta <= t, not flying):
                due.append(f"eta.{t}")
        # im Navigationsmodus, ohne Strom und am Boden (Herunterfahren) fällt der Schild von selbst
        lvl = s.get("shield.level")
        off = (s.get("ship.mode") != "scm" or s.get("flight.landed") is True
               or s.get("pwr.shields") is False or s.get("pwr.plant") is False)
        for key, v, good, bad, skip in (("shield", lvl, .5, .3, off), ("decoy", s.get("cm.decoy"), 0, .5, False),
                                        ("fuel", s.get("flight.h2"), .25, .2, False),
                                        ("qfuel", s.get("flight.qf"), .25, .2, False)):
            if self._once(key, v is not None and v > good, v is not None and v < bad, skip):
                due.append(key)
        return due

    def _landing(self, s, due):
        r, vs, gear = s.get("flight.ralt"), s.get("flight.vs"), s.get("flight.gear")
        air = (s.get("flight.landed") is False and r is not None and vs is not None
               and s.get("ship.type") not in ("ground", "gravlev", "boat"))
        down = air and vs < -.5
        if down and -vs > SOFT and max(0, r) / -vs < BAD_S:
            due.append("sink")
        slow = down and (gear != "retracted" or (s.get("flight.speed") or 0) < SLOW)
        # nur im Anflug, also von oben kommend: nach dem Start, beim Schweben und im Hangar nicht. Danach erst wieder nach
        # einem Steigflug, sonst zählte jeder Sprung der Radarhöhe über einem Gebäude als neuer Anflug
        if not air:
            self.gear_left = None
        elif r > GEAR_M * 1.25 and (self.gear_left is None or vs > .5):
            self.gear_left = GEAR_TIMES
        if slow and r < GEAR_M and gear == "retracted" and self.gear_left:
            due.append("gear")
        # Fenster statt Grenze: „Hundert“ bei 60 m wäre falsch, eine verpasste Höhe entfällt
        for h in HEIGHTS:
            if self._once(f"height.{h}", air and r > h * 1.25, slow and h * .8 <= r <= h, not air or r < h * .8):
                due.append(f"height.{h}")
