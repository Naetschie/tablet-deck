"""Joystick-Prüfung für Star Citizen, nur lesend: Fehlt beim Spielstart ein Gerät, das sonst da ist, oder hat sich die
Reihenfolge geändert (dann liegen Belegungen auf dem falschen Gerät)?

Quelle sind die Zeilen „Connected joystickN: <Name> {<GUID>}“ am Anfang von Game.log; das gilt für jeden Joystick. Der Hub
merkt sich Name, GUID und Nummern in sc_joysticks.json (nur lokal). In Spieldateien wird nie geschrieben. Geräte, die erst im
laufenden Spiel aus- oder eingesteckt werden, stehen nicht im Log.
"""
import asyncio
import hashlib
import json
import logging
import re
from datetime import datetime, timezone
from pathlib import Path

from .starcitizen import read_json, write_atomic

log = logging.getLogger("joysticks")
FILE = "sc_joysticks.json"
READ_MAX = 1_000_000        # die Zeilen standen in 98 Logs immer in den ersten 164 KB
WAIT_S = 45                 # ... und spätestens 23 s nach dem Start; vorher hieße „keine Zeile“ noch nichts
LINE = re.compile(r"^<[^>]*> - Connected joystick(\d+): (.*?)\s*\{([0-9A-Fa-f-]{36})\}", re.M)
HEAD = re.compile(r"<(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?)Z>")


def parse(text):
    """Logtext -> {GUID: {"name", "nums": [Nummern]}}; zwei gleiche Geräte teilen sich die GUID."""
    out = {}
    for num, name, guid in LINE.findall(text):
        d = out.setdefault(guid.upper(), {"name": name[:80] or "Joystick", "nums": []})
        if int(num) not in d["nums"]:
            d["nums"].append(int(num))
    for d in out.values():
        d["nums"].sort()
    return out


def compare(known, now):
    """-> (fehlende [(GUID, Name, Anzahl)], verschobene [Name]). Fehlt etwas, rutschen die Nummern der anderen von selbst:
    dann nur das Fehlen melden."""
    missing = [(g, d["name"], len(d["nums"]) - len(now.get(g, {"nums": []})["nums"])) for g, d in known.items()]
    missing = [m for m in missing if m[2] > 0]
    moved = [] if missing else [d["name"] for g, d in known.items() if now[g]["nums"][:len(d["nums"])] != d["nums"]]
    return missing, moved


def learn(known, now):
    """Neue Geräte still aufnehmen; Nummern nur übernehmen, wenn nichts fehlt."""
    out = {g: dict(d) for g, d in known.items()}
    full = not compare(known, now)[0]
    for g, d in now.items():
        if g not in out or full:
            out[g] = d
    return out


def short(guid):
    """Kennung für die Seite, damit die GUID den PC nicht verlässt."""
    return hashlib.sha256(guid.encode()).hexdigest()[:12]


def valid(d):
    return {g: x for g, x in d.items() if isinstance(x, dict) and isinstance(x.get("name"), str)
            and isinstance(x.get("nums"), list) and x["nums"] and all(type(n) is int for n in x["nums"])} \
        if isinstance(d, dict) else {}


class Joysticks:
    def __init__(self, root, channel, wait=WAIT_S, now=lambda: datetime.now(timezone.utc)):
        self.path = Path(root) / FILE
        self.channel, self.wait, self.now = channel, wait, now    # channel() -> Ordner des laufenden Spiels oder None
        self.missing, self.moved = [], []
        self.on_change = None           # async (Nachricht) -> offene Seiten informieren
        self.task = None

    def message(self, new=False):
        return {"t": "sc_sticks", "new": new, "moved": self.moved,
                "missing": [{"id": short(g), "name": n, "count": c} for g, n, c in self.missing]}

    def set_game(self, was, gid):
        if (gid == "star-citizen") == (was == "star-citizen"):
            return
        if self.task:
            self.task.cancel()
            self.task = None
        had = self.missing or self.moved
        self.missing, self.moved = [], []
        if had and self.on_change:          # Spiel beendet: Hinweis auf offenen Seiten erledigt
            asyncio.ensure_future(self.on_change(self.message()))
        if gid == "star-citizen":
            self.task = asyncio.ensure_future(self._guard())

    async def _guard(self):
        try:
            await self.check()
        except Exception as e:  # noqa: BLE001 - Hinweis ist Beiwerk, der Hub läuft weiter
            log.warning("Joystick-Prüfung: %s", e.__class__.__name__)

    async def check(self):
        # erst warten, dann lesen: direkt nach dem Start liegt noch das Log der letzten Sitzung da
        await asyncio.sleep(self.wait)
        loop = asyncio.get_running_loop()
        folder = await loop.run_in_executor(None, self.channel)
        if folder is None:
            return
        for _ in range(5):
            text = await loop.run_in_executor(None, self._read, Path(folder) / "Game.log")
            m = HEAD.match(text)
            if not m:
                return                  # unbekanntes Format: nichts behaupten
            age = (self.now() - datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc)).total_seconds()
            if age >= self.wait:
                break
            await asyncio.sleep(max(1, min(self.wait - age, self.wait)))
        else:
            return
        self.apply(m[1], parse(text))
        log.info("Joysticks: %d fehlt, %d verschoben", len(self.missing), len(self.moved))
        if self.on_change and (self.missing or self.moved):
            await self.on_change(self.message(new=True))

    @staticmethod
    def _read(path):
        with open(path, "rb") as f:
            return f.read(READ_MAX).decode("utf-8", "replace")

    def apply(self, session, now):
        d = read_json(self.path)
        known = valid(d.get("devices"))
        self.missing, self.moved = compare(known, now)
        if d.get("session") == session:         # Hub im laufenden Spiel neu gestartet: Verschiebung ist schon gelernt
            old = d.get("moved")
            self.moved = [x for x in old if isinstance(x, str)] if isinstance(old, list) and not self.missing else self.moved
        self._save(learn(known, now), session)

    def _save(self, devices, session):
        write_atomic(self.path, json.dumps({"session": session, "moved": self.moved, "devices": devices},
                                           ensure_ascii=False, indent=1).encode("utf-8"))

    def forget(self, sid):
        """„Benutze ich nicht mehr“: fehlendes Gerät streichen. Kommt es wieder, wird es neu aufgenommen."""
        hit = [m for m in self.missing if short(m[0]) == sid]
        if not hit:
            return False
        d = read_json(self.path)
        devices = valid(d.get("devices"))
        guid, _, count = hit[0]
        if guid in devices:
            devices[guid]["nums"] = devices[guid]["nums"][:-count]
            if not devices[guid]["nums"]:
                del devices[guid]
        self.missing = [m for m in self.missing if m is not hit[0]]
        self._save(devices, d.get("session"))
        return True
