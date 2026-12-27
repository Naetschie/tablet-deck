"""Meldungen aus Game.log von Star Citizen, die es in der Telemetrie nicht gibt: Hangar bereit, Warteschlange für den Hangar,
Quantum-Ziel verdeckt. Nur lesend, solange das Spiel läuft. Alles andere wird überlesen und nie weitergegeben - im Log
stehen auch Namen von Spielern.

Die Texte sind die englischen des Spiels; mit einer übersetzten Spielsprache bleiben die Hinweise aus.
"""
import asyncio
import logging
from datetime import datetime, timezone
from pathlib import Path

from .joysticks import HEAD, running_game

log = logging.getLogger("gamelog")
POLL_S = 1
FIND_S = 5                  # Spiel oder neues Log noch nicht da
CHUNK = 1_000_000           # je Runde höchstens; der Rest kommt in der nächsten
MARK = b'<SHUDEvent_OnNotification> Added notification "'
NOTES = ((b"Hangar Request Completed", "hangar_ready"), (b"Joined hangar queue", "hangar_queue"),
         (b"Quantum Travel: Your destination is obstructed", "qt_blocked"))


def note(line):
    """Logzeile (Bytes) -> Name der Meldung oder None."""
    i = line.find(MARK)
    if i < 0:
        return None
    rest = line[i + len(MARK):]
    return next((name for text, name in NOTES if rest.startswith(text)), None)


class GameLog:
    def __init__(self, game=running_game, poll=POLL_S, find=FIND_S):
        self.game, self.poll, self.find = game, poll, find
        self.on_note = None             # async (Name)
        self.task = None
        self.path, self.pos, self.rest = None, 0, b""

    def set_game(self, was, gid):
        if (gid == "star-citizen") == (was == "star-citizen"):
            return
        if self.task:
            self.task.cancel()
            self.task = None
        if gid == "star-citizen":
            self.path = None
            self.task = asyncio.ensure_future(self._guard())

    async def _guard(self):
        while True:
            try:
                await self._run()
            except Exception as e:  # noqa: BLE001 - Hinweise sind Beiwerk; Datei kann kurz gesperrt sein
                log.warning("Game.log: %s", e.__class__.__name__)
                self.path = None
                await asyncio.sleep(60)

    async def _run(self):
        loop = asyncio.get_running_loop()
        while self.path is None:
            if not await loop.run_in_executor(None, self._open):
                await asyncio.sleep(self.find)
        while True:
            for name in await loop.run_in_executor(None, self._read):
                if self.on_note:
                    await self.on_note(name)
            await asyncio.sleep(self.poll)

    def _open(self):
        """Log des laufenden Spiels suchen und ans Ende gehen: Altes (Hub mitten im Spiel gestartet) nicht melden."""
        game = self.game()
        if not game or not game[0]:
            return False
        path = Path(game[0]) / "Game.log"
        try:
            with open(path, "rb") as f:
                m = HEAD.match(f.read(200).decode("utf-8", "replace"))
                size = f.seek(0, 2)
        except OSError:
            return False
        # kurz nach dem Start liegt noch das Log der letzten Sitzung da
        if not m or datetime.fromisoformat(m[1]).replace(tzinfo=timezone.utc).timestamp() < game[1] - 2:
            return False
        self.path, self.pos, self.rest = path, size, b""
        return True

    def _read(self):
        """Neue Meldungen seit dem letzten Mal."""
        with open(self.path, "rb") as f:
            if f.seek(0, 2) < self.pos:         # Datei neu begonnen
                self.pos, self.rest = 0, b""
            f.seek(self.pos)
            data = f.read(CHUNK)
        self.pos += len(data)
        lines = (self.rest + data).split(b"\n")
        self.rest = lines.pop()[-CHUNK:]        # letzte Zeile ist vielleicht noch nicht fertig geschrieben
        return [n for n in map(note, lines) if n]
