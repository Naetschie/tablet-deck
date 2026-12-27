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
import time
from datetime import datetime, timezone
from pathlib import Path

from .starcitizen import read_json, write_atomic

log = logging.getLogger("joysticks")
FILE = "sc_joysticks.json"
READ_MAX = 1_000_000        # die Zeilen standen in 98 Logs immer in den ersten 164 KB
WAIT_S = 45                 # ... und spätestens 23 s nach dem Start; vorher hieße „keine Zeile“ noch nichts
POLL_S = 5
TRIES = 60                  # so lange auf ein neues Log warten (5 min), dann aufgeben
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


def readable(text):
    """False, wenn das Spiel die Zeilen anders schreibt als bekannt: dann nichts behaupten statt „alles fehlt“."""
    return text.count("- Connected joystick") == len(LINE.findall(text))


def running_game():
    """(Ordner, Startzeit als Unix-Zeit) des laufenden Spiels oder None."""
    import psutil
    from .sctelemetry.client import channel_root, running_exe
    exe = running_exe()
    if not exe:
        return None
    for p in psutil.process_iter(["name", "create_time"]):      # Name: der Pfad kann gesperrt sein
        if (p.info["name"] or "").lower() == Path(exe).name.lower() and p.info["create_time"]:
            return channel_root(exe), p.info["create_time"]
    return None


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
    def __init__(self, root, game=running_game, wait=WAIT_S, poll=POLL_S, now=time.time):
        self.path = Path(root) / FILE
        self.game, self.wait, self.poll, self.now = game, wait, poll, now
        self.missing, self.moved = [], []
        self.current = {}               # Geräte im laufenden Spiel
        self.checked = False            # False: noch kein Ergebnis, die Seite lässt ihre Hinweise stehen
        self.on_change = None           # async (Nachricht) -> offene Seiten informieren
        self.task = None

    def message(self, new=False):
        return {"t": "sc_sticks", "checked": self.checked, "new": new, "moved": self.moved,
                "missing": [{"id": short(g), "name": n, "count": c} for g, n, c in self.missing]}

    def set_game(self, was, gid):
        if (gid == "star-citizen") == (was == "star-citizen"):
            return
        if self.task:
            self.task.cancel()
            self.task = None
        self.missing, self.moved, self.current = [], [], {}
        self.checked = gid != "star-citizen"
        if gid == "star-citizen":
            self.task = asyncio.ensure_future(self._guard())
        else:
            self._tell()                    # Spiel beendet: Hinweis auf offenen Seiten erledigt

    def idle(self, gid):
        """Nach jeder Spielerkennung: läuft Star Citizen nach einem Hub-Start gar nicht, sind alte Hinweise erledigt."""
        if not self.checked and gid != "star-citizen":
            self.checked = True
            self._tell()

    def _tell(self):
        if self.on_change:
            asyncio.ensure_future(self.on_change(self.message()))

    async def _guard(self):
        try:
            await self.check()
        except Exception as e:  # noqa: BLE001 - Hinweis ist Beiwerk, der Hub läuft weiter
            log.warning("Joystick-Prüfung: %s", e.__class__.__name__)

    async def check(self):
        loop = asyncio.get_running_loop()
        for _ in range(TRIES):
            found = await loop.run_in_executor(None, self._look)
            if found:
                break
            await asyncio.sleep(self.poll)
        else:
            return
        if not readable(found[1]):
            log.warning("Joysticks: unbekanntes Zeilenformat in Game.log, keine Prüfung")
            return
        self.apply(found[0], parse(found[1]))
        log.info("Joysticks: %d fehlt, %d verschoben", len(self.missing), len(self.moved))
        if self.on_change:                  # auch ohne Befund: eine Seite kann noch einen alten Hinweis zeigen
            await self.on_change(self.message(new=True))

    def _look(self):
        """(Beginn des Logs, Text), sobald das Log zum laufenden Spiel gehört und alt genug ist, sonst None."""
        game = self.game()
        if not game or not game[0]:
            return None
        try:
            text = self._read(Path(game[0]) / "Game.log")
        except OSError:
            return None
        m = HEAD.match(text)
        if not m:
            return None
        begin = datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc).timestamp()
        # kurz nach dem Start liegt noch das Log der letzten Sitzung da
        return (m[1], text) if begin >= game[1] - 2 and self.now() - begin >= self.wait else None

    @staticmethod
    def _read(path):
        with open(path, "rb") as f:
            return f.read(READ_MAX).decode("utf-8", "replace")

    def apply(self, session, now):
        d = read_json(self.path)
        known = valid(d.get("devices"))
        self.missing, self.moved = compare(known, now)
        self.current, self.checked = now, True
        if d.get("session") == session:         # Hub im laufenden Spiel neu gestartet: Verschiebung ist schon gelernt
            old = d.get("moved")
            self.moved = [x for x in old if isinstance(x, str)] if isinstance(old, list) and not self.missing else self.moved
        self._save(learn(known, now), session)

    def _save(self, devices, session):
        try:
            write_atomic(self.path, json.dumps({"session": session, "moved": self.moved, "devices": devices},
                                               ensure_ascii=False, indent=1).encode("utf-8"))
        except OSError as e:            # Hinweis trotzdem zeigen; gemerkt wird es dann beim nächsten Start
            log.warning("%s nicht gespeichert: %s", FILE, e.__class__.__name__)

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
        if not self.missing:                # jetzt gilt der Aufbau: sofort sagen, wenn die übrigen verrutscht sind
            self.moved = compare(devices, self.current)[1]
            devices = learn(devices, self.current)
        self._save(devices, d.get("session"))
        return True
