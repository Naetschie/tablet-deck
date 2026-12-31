# SPDX-License-Identifier: GPL-3.0-or-later
"""Anlernen am Tablet: Der Nutzer tippt auf einem Standbild aus dem Spiel an, was der Hub nicht von selbst findet, und bestätigt das Ergebnis.
Angeboten wird es von selbst nur, solange etwas fehlt; auf der Karte geht es auch danach noch, falls der Hub etwas Falsches findet. Die Bilder bleiben im Arbeitsspeicher. Genutzt von mapfollow.py (eigenes Zeichen) und storage.py (Rucksack)."""
import logging
import time

log = logging.getLogger("lernen")


class Lessons:
    def __init__(self, what):
        self.what = what        # "map" oder "bag", steht in jeder Antwort
        self.lost = {}          # Spiel -> {"id", "n", "jpg", "size", ...}: zuletzt nicht gefunden, n-mal nacheinander
        self.last = {}          # Spiel -> das neueste Standbild, auch wenn alles gefunden wurde (nur Karte)
        self.open = {}          # Spiel -> dasselbe, während der Nutzer darauf tippt; "found": {Nr. der Suche: was dort gefunden wurde}

    def miss(self, gid, jpg, size, **more):
        self.lost[gid] = {"id": time.time_ns() // 1_000_000, "n": self.lost.get(gid, {"n": 0})["n"] + 1, "jpg": jpg, "size": size, **more}

    def found(self, gid, jpg, size, **more):
        """Von selbst gefunden, vielleicht falsch: Standbild behalten. Wer gerade neu zeigt, tippt auf seinem weiter."""
        x = self.open.get(gid)
        self.drop(gid)
        if x and x.get("again"):
            self.open[gid] = x
        self.last[gid] = {"id": time.time_ns() // 1_000_000, "jpg": jpg, "size": size, **more}

    def drop(self, gid):
        """Von selbst gefunden oder gelernt."""
        self.lost.pop(gid, None)
        self.open.pop(gid, None)

    def still(self, gid, nr):
        """Standbild (JPEG) oder None."""
        x = self.open.get(gid)
        return x["jpg"] if x and x["id"] == nr else None

    async def answer(self, gid, msg, ready, find, keep):
        """Nachricht der Seite: {} = anfangen ({"again": true} = auch wenn nichts fehlt), {"id", "at": [x, y] als Anteile, "skip": so viele schon abgelehnt} -> dazu "mark" und "nr" der Suche,
        {"id", "ok": nr} -> Antwort. Die Nummer, weil zwei Tablets zugleich suchen können. ready: Wird es gerade angeboten?
        find(x, (x, y) in Punkten) -> [(was, Angaben für die Seite)], keep(x, was) merkt es sich, beide async."""
        out = {"t": "keep_lesson", "game": gid, "what": self.what}
        if "id" not in msg:
            again = msg.get("again") is True
            lost = self.last.get(gid) if again else self.lost.get(gid) if ready else None       # ein anderer Thread kann es eben gefunden haben
            if not lost:
                return {**out, "why": "gone"}
            x = self.open.get(gid)
            if not x or x["id"] != lost["id"]:
                self.open[gid] = x = dict(lost, found={})
            x["again"] = again or x.get("again", False)
            return {**out, "id": x["id"], "size": x["size"], "again": again}
        x = self.open.get(gid)
        if not x or x["id"] != msg["id"]:
            return {**out, "why": "gone"}
        out["id"] = x["id"]
        if type(ok := msg.get("ok")) is int:
            if ok not in x["found"]:
                return {**out, "why": "gone"}
            try:
                await keep(x, x["found"][ok])
            except OSError as e:
                log.error("Angelerntes nicht gespeichert: %s", e)
                return {**out, "why": "error"}
            self.drop(gid)
            return {**out, "why": "learned"}
        at, skip = msg.get("at"), msg.get("skip", 0)
        if not (isinstance(at, list) and len(at) == 2 and all(isinstance(v, (int, float)) and 0 <= v <= 1 for v in at) and type(skip) is int and skip >= 0):
            return {**out, "why": "gone"}
        found = await find(x, (at[0] * x["size"][0], at[1] * x["size"][1]))
        if skip >= len(found):
            return {**out, "mark": None}
        nr = max(x["found"], default=0) + 1
        x["found"][nr], more = found[skip]
        x["found"].pop(nr - 50, None)
        return {**out, "nr": nr, **more}
