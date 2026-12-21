"""Headtracking über die Tablet-Kamera (optional, install.ps1 -HeadTracking; docs/headtracking.md).

Eingeschaltet wird die Kamera nur am Tablet: Der Knopf in der Leiste meldet {"t":"camera","on":true} über den
gekoppelten Steuerkanal, der Hub startet den Rechenprozess (worker.py) und nennt dem Launcher Port und Einmal-Token.
Von sich aus kann der Hub die Kamera nur ausschalten. opentrack gibt den Blick als TrackIR an das Spiel weiter.
"""
import asyncio
import json
import logging
import os
import secrets
import subprocess
from pathlib import Path

log = logging.getLogger("headtrack")
PORT = 8769
GAME = "star-citizen"
GONE_S = 15         # Kamera getrennt: so lange auf ein Wiederverbinden warten
READY_S = 45        # MediaPipe laden dauert unter Volllast
OPENTRACK_EXE = "opentrack.exe"


def folder(root):
    return Path(root) / "tools" / "headtrack"


def installed(root):
    """Eingerichtet und gewünscht? version.json schreibt setup.py zuletzt, --remove löscht sie zuerst."""
    return (folder(root) / "version.json").is_file()


def find_opentrack(cfg=None):
    own = (cfg or {}).get("opentrack")
    dirs = [os.environ.get(k) for k in ("ProgramFiles(x86)", "ProgramFiles", "ProgramW6432")]
    for p in ([Path(own)] if isinstance(own, str) and own else []) + [
            Path(d) / "opentrack" / OPENTRACK_EXE for d in dirs if d]:
        if p.is_file():
            return p
    return None


def opentrack_running():
    import psutil
    return any((p.info.get("name") or "").lower() == OPENTRACK_EXE for p in psutil.process_iter(["name"]))


class Headtrack:
    def __init__(self, root, cfg, send, need=lambda on: None):
        """send(ws, dict): Nachricht an einen Launcher (Coroutine). need(bool): Telemetrie des Spiels wird gebraucht."""
        self.root, self.send, self.need = Path(root), send, need
        self.cfg = cfg.get("headtracking") if isinstance(cfg.get("headtracking"), dict) else {}
        self.port = PORT if type(self.cfg.get("port")) is not int else self.cfg["port"]
        self.ws = self.proc = self.task = self.gone = None
        self.playing = False
        self.on_foot = False        # zu Fuß/EVA laut Telemetrie: Blick geradeaus, die Kamera läuft weiter
        self.opentrack = None       # nur ein selbst gestartetes opentrack wird wieder beendet
        self.lock, self.order, self.ot_lock = asyncio.Lock(), asyncio.Lock(), asyncio.Lock()
        self.jobs = set()

    @property
    def available(self):
        return installed(self.root)

    @property
    def active(self):
        return self.proc is not None

    def ports(self):
        """Zusätzliche USB-Weiterleitung (adb reverse), nur wenn eingerichtet."""
        return [self.port] if self.available else []

    # ---------------------------------------------------------------- Kamera
    def submit(self, ws, msg, allowed):
        """message() im Hintergrund, der Reihe nach: Starten und Beenden dauern Sekunden, der Steuerkanal soll
        währenddessen weiter antworten."""
        async def job():
            async with self.order:
                try:
                    await self.message(ws, msg, allowed)
                except Exception:  # noqa: BLE001 - z. B. Launcher gerade getrennt
                    log.exception("Kamera-Nachricht nicht verarbeitet")
        t = asyncio.create_task(job())
        self.jobs.add(t)
        t.add_done_callback(self.jobs.discard)
        return t

    async def message(self, ws, msg, allowed):
        """Vom Launcher: Knopf in der Leiste. allowed: Hauptgerät per USB."""
        if not isinstance(msg.get("on"), bool):
            return
        if not msg["on"]:
            if ws is self.ws:
                self.ws = None      # weiß es schon; ein spätes "off" träfe sonst einen neuen Tipp
                await self.stop("am Tablet ausgeschaltet")
        elif not allowed or not self.available:
            await self.send(ws, {"t": "camera", "state": "off", "msg": "Kamera geht nur am Hauptgerät per USB"})
        else:
            await self.start(ws)

    async def start(self, ws):
        async with self.lock:
            await self._stop()
            self.ws = ws
            await self.ensure_opentrack()
            token = secrets.token_urlsafe(24)
            flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "ABOVE_NORMAL_PRIORITY_CLASS", 0)
            err = open(folder(self.root) / "worker.log", "wb")   # nur Meldungen der Bibliotheken
            try:
                self.proc = await asyncio.create_subprocess_exec(
                    str(folder(self.root) / "venv" / "Scripts" / "python.exe"), "-m", "bridge.headtrack.worker",
                    cwd=self.root, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=err,
                    creationflags=flags)
            except OSError as e:
                log.error("Headtracking startet nicht: %s", e)
                await self._tell("off", "Headtracking startet nicht, siehe bridge.log")
                self.ws = None
                return
            finally:
                err.close()
            log.info("Kamera: am Tablet eingeschaltet")
            self._write({"token": token, "port": self.port, "tuning": self.cfg})
            self.on_foot = False    # ohne Telemetrie immer aktiv; sonst meldet der nächste Frame den Stand
            if self.cfg.get("on_foot") is not True:
                self.need(True)
            self.task = asyncio.create_task(self._read(self.proc, token))

    def _write(self, obj):
        try:
            self.proc.stdin.write((json.dumps(obj) + "\n").encode())
        except (OSError, RuntimeError, AttributeError):
            pass

    async def _tell(self, state, msg=None, **kw):
        if self.ws is None:
            return
        try:
            await self.send(self.ws, {"t": "camera", "state": state, **({"msg": msg} if msg else {}), **kw})
        except Exception:  # noqa: BLE001 - Launcher gerade weg
            pass

    async def _read(self, proc, token):
        """Ereignisse des Rechenprozesses. Endet er von selbst, ist die Kamera aus."""
        ready = False
        try:
            while True:
                line = await asyncio.wait_for(proc.stdout.readline(), None if ready else READY_S)
                if not line:
                    break
                try:
                    ev = json.loads(line)
                    kind = ev.get("ev")
                except (ValueError, AttributeError):
                    continue
                if kind == "ready":
                    ready = True
                    await self._tell("go", port=self.port, token=token)
                    self._wait_gone()          # kommt keine Kamera, wieder beenden
                elif kind == "camera":
                    self._cancel_gone()
                    log.info("Kamera: Bilder kommen an")
                elif kind == "gone":
                    log.info("Kamera: getrennt (%s)", ev.get("why"))
                    self._wait_gone()
                elif kind == "face":
                    await self._tell("face" if ev.get("ok") else "noface")
                elif kind == "center":
                    log.info("Headtracking: Mitte gesetzt")
                elif kind == "stats":
                    log.info("Headtracking: %s Bilder/s, Gesicht %s %%, %s ms", ev.get("fps"), ev.get("face"), ev.get("ms"))
        except asyncio.TimeoutError:
            log.error("Headtracking: Rechenprozess antwortet nicht (tools/headtrack/worker.log)")
        if self.proc is proc:                  # nicht durch stop() beendet
            log.warning("Headtracking beendet sich (tools/headtrack/worker.log)")
            self.task = None
            await self.stop("Headtracking ist ausgefallen", tell="Headtracking ist ausgefallen, siehe bridge.log")

    def _wait_gone(self):
        self._cancel_gone()

        async def later():
            await asyncio.sleep(GONE_S)
            self.gone = None
            await self.stop("keine Bilder mehr")
        self.gone = asyncio.create_task(later())

    def _cancel_gone(self):
        if self.gone:
            self.gone.cancel()
            self.gone = None

    async def stop(self, why, tell=None):
        async with self.lock:
            if self.proc is None:
                return
            log.info("Kamera aus: %s", why)
            await self._stop(tell)

    async def _stop(self, tell=None):
        self._cancel_gone()
        proc, self.proc = self.proc, None
        task, self.task = self.task, None
        if proc is None:
            return
        self.need(False)
        await self._tell("off", tell)
        self.ws = None
        if not self.playing:
            self.close()                       # ohne Spiel braucht opentrack niemand mehr
        try:
            proc.stdin.close()                 # Ende der Eingabe: führt den Blick zur Mitte und beendet sich
            await asyncio.wait_for(proc.wait(), 4)
        except (asyncio.TimeoutError, OSError, RuntimeError):
            try:
                proc.kill()
            except OSError:
                pass
        if task and task is not asyncio.current_task():
            task.cancel()

    def on_move(self, move):
        """Telemetrie me.move je Frame: Headtracking nur im Sitz. Unbekannt (Ladebildschirm) ändert nichts."""
        if not self.active or self.cfg.get("on_foot") is True or move not in ("on_foot", "eva", "seated"):
            return
        foot = move != "seated"
        if foot != self.on_foot:
            self.on_foot = foot
            log.info("Headtracking: %s", "zu Fuß, Pause" if foot else "im Sitz, aktiv")
            self._write({"cmd": "pause", "on": foot})

    async def launcher_gone(self, ws):
        async with self.order:                 # erst nach einem noch wartenden Einschalten dieses Launchers
            if ws is self.ws:
                await self.stop("Launcher getrennt")

    def center(self):
        """Neu nullen (Taste „Zentrieren“). False, wenn die Kamera nicht läuft: dann ist das Spiel zuständig."""
        if not self.active:
            return False
        self._write({"cmd": "center"})
        return True

    # ---------------------------------------------------------------- opentrack, Spiel
    async def ensure_opentrack(self):
        """opentrack starten, falls es nicht läuft. Es erkennt das Spiel selbst und beginnt dann (setup.py)."""
        exe = find_opentrack(self.cfg)
        if exe is None:
            log.warning("opentrack fehlt - install.ps1 -HeadTracking ausführen")
            return
        try:
            async with self.ot_lock:           # Spielstart und Kamera-Knopf gleichzeitig: nur ein opentrack
                if not await asyncio.get_running_loop().run_in_executor(None, opentrack_running):
                    self.opentrack = subprocess.Popen([str(exe)], cwd=exe.parent)
                    log.info("opentrack gestartet")
        except Exception as e:  # noqa: BLE001 - Kamera trotzdem weiter
            log.warning("opentrack startet nicht: %s", e)

    async def set_game(self, gid):
        """opentrack läuft schon beim Spielstart (das Spiel sucht TrackIR dann); nach dem Spiel ist alles aus."""
        was, self.playing = self.playing, gid == GAME
        if self.playing and not was and self.available:
            await self.ensure_opentrack()
        elif was and not self.playing:
            await self.stop("Spiel beendet")
            self.close()

    def close(self):
        if self.opentrack and self.opentrack.poll() is None:
            self.opentrack.terminate()
            try:
                self.opentrack.wait(1)         # sonst gilt es beim gleich folgenden Neustart noch als laufend
            except subprocess.TimeoutExpired:
                pass
        self.opentrack = None
