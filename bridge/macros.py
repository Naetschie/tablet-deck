"""Makros für die Seite /merken/: angelegt im Editor am PC (Reiter „Makros“), ausgelöst am Tablet nur über die Kennung.

makros.json: {"macros": [{"id", "game" (leer = für alle Spiele), "label", "macro": [Schritte wie in Panels]}]}
"""
import hashlib
import json
import logging
import os
import re
import time
from pathlib import Path

from .layout import validate_macro

log = logging.getLogger("merken")
ROOT = Path(__file__).resolve().parent.parent
FILE = ROOT / "makros.json"
MAX_MACROS = 100
MAX_LABEL = 30
ID = re.compile(r"[a-z0-9_-]{1,40}")
GAME = re.compile(r"([a-z0-9-]{1,80})?")


def validate(items):
    """Geprüfte Liste (nur die bekannten Felder) oder ValueError."""
    if not isinstance(items, list) or len(items) > MAX_MACROS:
        raise ValueError(f"Höchstens {MAX_MACROS} Makros")
    out, seen = [], set()
    for m in items:
        if not isinstance(m, dict):
            raise ValueError("Makro ungültig")
        mid, game, label = m.get("id"), m.get("game"), m.get("label")
        if (not isinstance(mid, str) or not ID.fullmatch(mid) or mid in seen
                or not isinstance(game, str) or not GAME.fullmatch(game)):
            raise ValueError("Makro ungültig")
        label = label.strip() if isinstance(label, str) else ""
        if not 0 < len(label) <= MAX_LABEL:
            raise ValueError(f"Jedes Makro braucht einen Namen (höchstens {MAX_LABEL} Zeichen)")
        validate_macro(m.get("macro"), label)
        seen.add(mid)
        out.append({"id": mid, "game": game, "label": label, "macro": m["macro"]})
    return out


def rev(items):
    """Kennung eines Stands: Der Editor schickt sie beim Speichern zurück."""
    return hashlib.sha256(json.dumps(items, sort_keys=True).encode()).hexdigest()[:16]


class Macros:
    def __init__(self, path=FILE):
        self.path = Path(path)

    def load(self):
        try:
            return validate(json.loads(self.path.read_text(encoding="utf-8"))["macros"])
        except FileNotFoundError:
            return []
        except (ValueError, TypeError, KeyError) as e:    # nie überschreiben: so lässt sich die Datei noch retten
            bad = self.path.with_name(time.strftime("makros-kaputt-%Y%m%d-%H%M%S.json"))
            os.replace(self.path, bad)
            log.error("Makros nicht lesbar (%s), beiseitegelegt: %s", e.__class__.__name__, bad.name)
            return []

    def save(self, items, base=None):
        """base: Stand, auf dem die Änderung beruht (rev). Ist er veraltet, wird nichts überschrieben."""
        data = {"macros": validate(items)}
        if base is not None and base != rev(self.load()):
            raise ValueError("Die Makros wurden in einem anderen Fenster geändert. Mit „Verwerfen“ lädst du den neuen Stand.")
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(data, ensure_ascii=False, indent=1))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, self.path)
        return data["macros"]

    def find(self, mid, gid):
        """Makro zur Kennung, wenn es für dieses Spiel gilt, sonst None."""
        return next((m for m in self.load() if m["id"] == mid and m["game"] in ("", gid)), None)

    def buttons(self, gid):
        """Fürs Tablet: nur Kennung und Name, nie die Schritte."""
        short = [(m["game"], {"id": m["id"], "label": m["label"]}) for m in self.load()]
        return {"game": [b for g, b in short if g and g == gid], "all": [b for g, b in short if not g]}
