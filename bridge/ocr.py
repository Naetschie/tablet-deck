"""Texterkennung von Windows (offline, nichts verlässt den PC) für Bilder aus dem Panel: bridge/ocr.ps1.

Sie liest die Sprachen, die in Windows eingerichtet sind. Verzierte Schriften gehen nicht immer fehlerfrei, deshalb
bleibt das Bild das Original und der Text nur eine Hilfe.
"""
import json
import logging
import re
import subprocess
from pathlib import Path

log = logging.getLogger("merken")
SCRIPT = Path(__file__).with_name("ocr.ps1")
MAX_TITLE = 60


class Unavailable(Exception):
    """Keine Texterkennung auf diesem PC."""


class Failed(Exception):
    """Diesmal nicht gelesen, später noch einmal versuchen."""


def read(paths, timeout=30):
    """Bilder lesen (blockierend) -> je Bild eine Liste von Zeilen {"t": Text, "y", "h"} oder None, wenn es nicht ging."""
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                            *(str(Path(p).resolve()) for p in paths)],
                           capture_output=True, timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = [json.loads(line)["lines"] for line in r.stdout.decode("utf-8").splitlines() if line.strip()]
    except FileNotFoundError as e:
        raise Unavailable("powershell.exe fehlt") from e
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired) as e:
        raise Failed(e.__class__.__name__) from e
    if r.returncode == 3:                        # keine Sprache mit Texterkennung eingerichtet
        raise Unavailable("keine Sprache")
    if r.returncode or len(out) != len(paths):
        raise Failed(f"Rückgabe {r.returncode}")
    return out


def title(lines):
    """Überschrift einer Seite: eine deutlich größere Zeile weit oben, sonst die erste richtige Zeile."""
    real = [z for z in lines if len(re.findall(r"[^\W\d_]", z["t"])) >= 3]
    if not real:
        return ""
    usual = sorted(z["h"] for z in real)[(len(real) - 1) // 2]
    text = " ".join(next((z for z in real[:4] if z["h"] >= 1.3 * usual), real[0])["t"].split())
    return text if len(text) <= MAX_TITLE else text[:MAX_TITLE - 1].rstrip() + "…"
