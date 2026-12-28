"""Kopie eines Spielstands („Backup vom Spielstand“ auf /merken/). Die Spielstände werden nur gelesen.

Wo sie liegen, steht in spielstaende.json: {"<spiel>": {"pfad": "%LOCALAPPDATA%\\...", "ohne": ["Unterordner"]}}.
Kopien: sicherungen/<spiel>/<JJJJMMTT-HHMMSS-mmm>/. Zurückspielen ist Handarbeit (docs/guide.md).
"""
import json
import logging
import os
import re
import shutil
import time
from pathlib import Path

log = logging.getLogger("merken")
ROOT = Path(__file__).resolve().parent.parent
LISTING = ROOT / "spielstaende.json"
DEST = ROOT / "sicherungen"
KEEP = 20                       # Kopien je Spiel
MAX_BYTES = 5 * 1024 ** 3
TRIES = 3
NAME = re.compile(r"\d{8}-\d{6}-\d{3}")


class Failed(Exception):
    """Grund als Kurzwort: empty, big, changing, error."""


def linked(path):
    """Verknüpfung oder Junction: wird weder gelesen noch gelöscht."""
    return os.path.islink(path) or getattr(os.path, "isjunction", lambda p: False)(path)


def scan(source, skip):
    """{relativer Pfad: (Größe, Änderungszeit)} aller Dateien."""
    def fail(e):
        raise e
    out = {}
    for base, dirs, files in os.walk(source, onerror=fail):
        base = Path(base)
        dirs[:] = [d for d in dirs if not linked(base / d) and not (base == source and d.lower() in skip)]
        for f in files:
            if not linked(base / f):
                st = (base / f).stat()
                out[(base / f).relative_to(source)] = st.st_size, st.st_mtime_ns
    return out


class Saves:
    def __init__(self, listing=LISTING, dest=DEST, pause=1.0):
        self.listing, self.dest, self.pause = Path(listing), Path(dest), pause

    def source(self, gid):
        """(Ordner des Spielstands, ausgelassene Unterordner) oder None, wenn nichts bekannt oder vorhanden ist."""
        try:
            entry = json.loads(self.listing.read_text(encoding="utf-8")).get(gid)
            if not entry:
                return None
            path = os.path.expandvars(entry["pfad"])
            skip = {x.lower() for x in entry.get("ohne", [])}
        except FileNotFoundError:
            return None
        except (OSError, ValueError, TypeError, KeyError, AttributeError) as e:
            log.warning("spielstaende.json nicht lesbar: %s", e.__class__.__name__)
            return None
        if "%" in path or not os.path.isabs(path) or not os.path.isdir(path):
            return None
        return Path(path), skip

    def copies(self, gid):
        """Eigene Kopien eines Spiels, älteste zuerst."""
        try:
            return sorted(d for d in (self.dest / gid).iterdir()
                          if NAME.fullmatch(d.name) and d.is_dir() and not linked(d))
        except OSError:
            return []

    def last(self, gid):
        """Alter der jüngsten Kopie in Sekunden oder None."""
        copies = self.copies(gid)
        if not copies:
            return None
        try:
            then = time.mktime(time.strptime(copies[-1].name[:15], "%Y%m%d-%H%M%S"))
        except (ValueError, OverflowError):
            return None
        return max(0, round(time.time() - then))

    def backup(self, gid):
        """Neue Kopie anlegen (blockiert, im Hub in einem eigenen Thread). Ändert sich währenddessen etwas, noch einmal."""
        found = self.source(gid)
        if not found:
            raise Failed("empty")
        source, skip = found
        folder = self.dest / gid
        now = time.time()
        name = time.strftime("%Y%m%d-%H%M%S", time.localtime(now)) + f"-{int(now * 1000) % 1000:03d}"
        tmp = folder / f".tmp-{name}"
        for old in folder.glob(".tmp-*"):                   # Reste eines abgebrochenen Laufs
            if NAME.fullmatch(old.name[5:]) and not linked(old):
                shutil.rmtree(old, ignore_errors=True)
        for attempt in range(TRIES):
            if attempt:
                time.sleep(self.pause)
            try:
                before = scan(source, skip)
                if not before:                              # sonst verdrängten leere Kopien die guten
                    raise Failed("empty")
                if sum(size for size, _ in before.values()) > MAX_BYTES:
                    raise Failed("big")
                for rel, (_, mtime) in before.items():
                    to = tmp / rel
                    to.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(source / rel, to)       # ohne Schreibschutz: alte Kopien bleiben löschbar
                    os.utime(to, ns=(mtime, mtime))
                if scan(source, skip) == before:
                    os.replace(tmp, folder / name)
                    break
            except (FileNotFoundError, PermissionError) as e:    # gerade geschrieben, ersetzt oder gesperrt
                log.info("Sichern %s: Versuch %d: %s", gid, attempt + 1, e.__class__.__name__)
            except OSError as e:
                log.error("Sichern %s: %s (%s)", gid, e.__class__.__name__, e.errno)
                raise Failed("error") from None
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        else:
            raise Failed("changing")
        log.info("Spielstand gesichert: %s, %d Dateien", gid, len(before))
        # Die neue Kopie zählt nie als alt, auch wenn die Uhr zurückgestellt wurde
        for old in [c for c in self.copies(gid) if c.name != name][:-(KEEP - 1)]:
            try:
                shutil.rmtree(old)
            except OSError as e:
                log.warning("Alte Sicherung %s/%s nicht entfernt: %s", gid, old.name, e.__class__.__name__)
        return name
