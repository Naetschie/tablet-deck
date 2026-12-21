"""Schiffs-Hologramme für Cockpit Live (optional).

Sitzt der Spieler in einem Schiff, zu dem es noch kein Modell gibt, exportiert der Hub es im Hintergrund aus der
eigenen Spielinstallation (StarBreaker, nur lesend), wandelt es um (convert.py) und legt es im Zwischenspeicher ab:
    <cache>/<Kanal>/<Klasse>.bin   Modell fürs Tablet (/holo/<Klasse>.bin)
    <cache>/<Kanal>/<Klasse>.json  {"version": "<Spielversion>-<MODEL>", "made": Datum}
Schlüssel ist der interne Klassenname aus der Telemetrie, z. B. AEGS_Gladius. Nach einem Spiel-Update gilt ein Modell
als veraltet: Es bleibt sichtbar und wird neu erzeugt, sobald man wieder in dem Schiff sitzt. Modelle gehören dem
Spielhersteller: nur lokal, nie ins Repo.

config.json: "holo": {"enabled": true, "starbreaker": "<Pfad zur exe>", "cache": "<Ordner>"} - alles optional.
Ohne StarBreaker oder Python-Pakete (requirements-holo.txt) bleibt die Silhouette stehen."""
import asyncio
import importlib.util
import json
import logging
import os
import re
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger("holo")

CLASS_RE = re.compile(r"[A-Za-z][A-Za-z0-9_]{2,79}")
EXPORT_S, CONVERT_S = 180, 120
LOW = getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0) | getattr(subprocess, "CREATE_NO_WINDOW", 0)
MODEL = 2      # Stand der Umwandlung: erhöhen, wenn vorhandene Modelle neu erzeugt werden sollen
PACKAGES = ("numpy", "fast_simplification")


def game_version(channel):
    """Spielversion aus <Kanal>/build_manifest.id, z. B. "5.0.205.33738"; None, wenn nicht lesbar."""
    try:
        data = json.loads((Path(channel) / "build_manifest.id").read_text(encoding="utf-8-sig"))["Data"]
        v = str(data["Version"])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return v if re.fullmatch(r"[\w.\-]{1,40}", v) else None


async def run(args, timeout, cwd=None):
    """Programm mit niedriger Priorität ausführen -> Ausgabe; RuntimeError bei Fehler oder Zeitüberschreitung."""
    p = await asyncio.create_subprocess_exec(*args, cwd=cwd, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                             stderr=subprocess.STDOUT, creationflags=LOW)
    try:
        out, _ = await asyncio.wait_for(p.communicate(), timeout)
    except BaseException as e:
        if p.returncode is None:
            p.kill()
            await p.wait()
        if isinstance(e, asyncio.TimeoutError):
            raise RuntimeError(f"nach {timeout} s abgebrochen") from None
        raise
    text = out.decode("utf-8", "replace")
    if p.returncode:
        raise RuntimeError((text.strip().splitlines() or ["ohne Ausgabe"])[-1][:200])
    return text


class Holo:
    def __init__(self, root, cfg, roots, runner=run):
        """roots: () -> mögliche Kanalordner des Spiels (sctelemetry.client.find_roots)."""
        cfg = cfg if isinstance(cfg, dict) else {}
        self.root, self.roots, self.run = Path(root), roots, runner
        self.exe = Path(cfg.get("starbreaker") or self.root / "tools" / "starbreaker" / "starbreaker.exe")
        self.cache = Path(cfg.get("cache") or self.root / "holo_cache")
        self.enabled = cfg.get("enabled", True) is not False and self.exe.is_file()
        if self.enabled:
            missing = [m for m in PACKAGES if importlib.util.find_spec(m) is None]
            if missing:
                self.enabled = False
                log.warning("Hologramme aus: %s fehlt (pip install -r requirements-holo.txt)", ", ".join(missing))
        self.channel = self.version = None      # laufendes Spiel: Kanalordner und Version
        self.models = {}                        # Klasse -> Version des vorhandenen Modells
        self.failed = set()                     # (Klasse, Version): in diesem Hub-Lauf nicht noch einmal
        self.current = self.busy = self.task = None

    def set_game(self, running):
        """Spiel gestartet oder beendet: Kanal und Version beim nächsten Schiff neu lesen."""
        self.channel = self.version = self.current = None
        self.models = {}

    def look(self, cls):
        """Zu jedem Telemetrie-Frame: Werte für die Seite; stößt bei einem neuen Schiff den Export an."""
        if not self.enabled or not isinstance(cls, str) or not CLASS_RE.fullmatch(cls):
            return {}
        if cls != self.current and (self.task is None or self.task.done()):
            self.current = cls
            self.task = asyncio.ensure_future(self._work(cls))
        if cls in self.models:
            return {"ship.holo": self.models[cls]}
        return {"ship.holo_busy": True} if self.busy == cls else {}

    def file(self, cls):
        """Modelldatei zu einem Klassennamen aus der Anfrage oder None."""
        if self.channel is None or cls not in self.models:
            return None
        return self.dir() / (cls + ".bin")

    def dir(self):
        return self.cache / self.channel.name

    def _find_game(self):
        for r in self.roots():
            if r and (Path(r) / "Data.p4k").is_file():
                v = game_version(r)
                return Path(r), v and f"{v}-{MODEL}"
        return None, None

    def _scan(self):
        out = {}
        for f in self.dir().glob("*.json"):
            try:
                v = json.loads(f.read_text(encoding="utf-8"))["version"]
            except (OSError, ValueError, KeyError, TypeError):
                continue
            if isinstance(v, str) and CLASS_RE.fullmatch(f.stem) and f.with_suffix(".bin").is_file():
                out[f.stem] = v
        return out

    def _clean(self):
        """Reste eines hart beendeten Hubs (bis 100 MB)."""
        for f in self.dir().glob("*.tmp.*"):
            try:
                f.unlink()
            except OSError:
                pass

    async def _work(self, cls):
        try:
            if self.channel is None:
                channel, version = await asyncio.get_running_loop().run_in_executor(None, self._find_game)
                if channel is None or version is None:
                    log.warning("Hologramm: Spielordner oder Version nicht gefunden")
                    return
                self.channel, self.version = channel, version
                self._clean()
                self.models = self._scan()
            if self.models.get(cls) == self.version or (cls, self.version) in self.failed:
                return
            self.busy = cls
            await self._export(cls, self.channel, self.version)
        except Exception as e:  # noqa: BLE001 - Hologramm ist Beiwerk, nie den Hub stören
            self.failed.add((cls, self.version))
            log.warning("Hologramm %s nicht erstellt: %s", cls, e or e.__class__.__name__)
        finally:
            self.busy = None

    async def _export(self, cls, channel, version):
        t, d = time.monotonic(), self.cache / channel.name
        d.mkdir(parents=True, exist_ok=True)
        glb, tmp = d / (cls + ".tmp.glb"), d / (cls + ".tmp.bin")
        try:
            out = await self.run([str(self.exe), "entity", "export", cls, str(glb), "--p4k", str(channel / "Data.p4k"),
                                  "--lod", "1", "--materials", "colors", "--no-interior", "--no-lights",
                                  "--threads", "4"], EXPORT_S)
            # Der Name ist für StarBreaker nur ein Suchtext, bei mehreren Treffern gewinnt der kürzeste
            m = re.search(r"shortest match: \w+\.(\w+)", out)
            if m and m.group(1).lower() != cls.lower():
                raise RuntimeError(f"nicht im Spiel gefunden (nur {m.group(1)})")
            t2 = time.monotonic()
            out = await self.run([sys.executable, "-m", "bridge.holo.convert", str(glb), str(tmp)], CONVERT_S,
                                 cwd=str(self.root))
            os.replace(tmp, d / (cls + ".bin"))
            (d / (cls + ".json")).write_text(json.dumps({"version": version, "made": time.strftime("%Y-%m-%d")}),
                                             encoding="utf-8")
        finally:
            for f in (glb, tmp):
                try:
                    f.unlink(missing_ok=True)
                except OSError:
                    pass
        if self.channel == channel:
            self.models[cls] = version
        log.info("Hologramm %s erstellt: Export %.0f s, Umwandlung %.0f s (%s)", cls, t2 - t, time.monotonic() - t2, out.strip()[:80])
