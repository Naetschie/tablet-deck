"""Quantumsprung verfolgen: Das Spiel meldet unterwegs nur Restzeit und Reststrecke. Startort, Gesamtstrecke und das
Ende (angekommen oder abgebrochen) leitet der Hub ab - er liest mit, solange das Spiel läuft, auch ohne offene Seite.

Was nicht sicher ist, fehlt: ohne gesehenen Beginn keine Gesamtstrecke, endet der Sprung in einer Datenlücke, kein Ende.
"""
import time

ABORT_S = 5         # endet der Sprung mit mehr Restzeit, ist er abgebrochen (Grenze angenommen)
END_S = 10          # so lange steht das Ende im Zustand; länger wäre es nach einem Kachelwechsel eine alte Nachricht
SLACK_M = 1e6       # so viel darf die Reststrecke schwanken, ohne dass es ein neuer Sprung ist


class JumpTracker:
    def __init__(self, clock=time.monotonic):
        self.clock = clock
        self.jump = None            # {"from", "total", "dest", "last", "at"} des laufenden Sprungs; total None = Beginn verpasst
        self.origin = None          # letzter Ort vor dem Sprung
        self.ready = False          # der Frame davor war sicher kein Sprung
        self.leg = None             # letzter Stand unterwegs mit Restzeit: (eta, dist)
        self.end, self.end_at = {}, 0.0
        self.done = None            # (Strecke, Sekunden) eines ganz gesehenen Sprungs, nur im Frame der Ankunft (pace.py)

    def gap(self):
        """Keine Daten (Verbindung weg, aufgestanden): Beginn oder Ende kann hier drin liegen."""
        self.ready, self.leg, self.end = False, None, {}
        if self.jump:
            self.jump["at"] = None      # Dauer nicht mehr sicher

    def update(self, s):
        """Zustand aus reduce() -> zusätzliche Schlüssel: qt.from, qt.total unterwegs, qt.end* kurz danach."""
        state, self.done = s.get("qt.state"), None
        if state is None:
            self.gap()
        elif state != "traveling":
            if self.leg:
                eta, dist = self.leg
                self.end = {"qt.end": "aborted" if eta > ABORT_S else "arrived",
                            "qt.end_dist": dist, "qt.end_dest": self.jump["dest"]}
                self.end = {k: v for k, v in self.end.items() if v is not None}
                self.end_at = self.clock()
                if eta <= ABORT_S and self.jump["total"] and self.jump["at"] is not None:
                    self.done = (self.jump["total"], self.end_at - self.jump["at"])
            self.jump, self.leg, self.ready = None, None, True
            self.origin = (s.get("me.where") or [None])[-1]
        else:
            self._travel(s)
            return {k: v for k, v in (("qt.from", self.jump["from"]), ("qt.total", self.jump["total"])) if v}
        if self.end and self.clock() - self.end_at >= END_S:
            self.end = {}
        return self.end

    def _travel(self, s):
        dist, dest, eta, j = s.get("qt.dist"), s.get("qt.dest"), s.get("qt.eta"), self.jump
        # nach einer Lücke kann es schon der nächste Sprung sein: anderes Ziel oder wieder mehr Strecke
        if (j is None or dest and j["dest"] and dest != j["dest"]
                or dist is not None and j["last"] is not None and dist > j["last"] * 1.01 + SLACK_M):
            j = self.jump = {"from": self.origin if self.ready else None, "total": 0 if self.ready else None,
                             "dest": None, "last": None, "at": self.clock() if self.ready else None}
            self.leg = None
        self.ready, self.end = False, {}
        j["dest"] = dest or j["dest"]
        # bricht der Sprung ab, löscht das Spiel Restzeit und Strecke schon vor dem Zustandswechsel (types.proto)
        if eta is not None:
            self.leg = (eta, dist)
        if dist is not None:
            j["last"] = dist
            if j["total"] is not None:
                j["total"] = max(j["total"], dist)
