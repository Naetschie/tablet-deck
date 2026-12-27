"""Erster Start: PC-gebundene Dateien (config.json, launcher.json) aus den eingecheckten Beispielen anlegen.

Vorhandene Dateien werden nie überschrieben; geschrieben wird atomar (tmp + os.replace).
Aufruf aus install.ps1:  python -m bridge.firstrun [--spacedesk=new|add|remove]
Die Kachel „Bildschirm“ (spacedesk) gibt es nur auf Wunsch:
  new:    nur in eine neu angelegte launcher.json
  add:    auch in eine vorhandene (falls sie fehlt)
  remove: aus einer vorhandenen entfernen
"""
import json
import logging
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPACEDESK_PKG = "ph.spacedesk.beta"
SPACEDESK_TILE = {"id": "screen", "title": "Bildschirm", "type": "app", "pkg": SPACEDESK_PKG}
FILES = (("config.json", "config.example.json"), ("launcher.json", "launcher.example.json"))
log = logging.getLogger("bridge")


def set_spacedesk(path, on):
    """Kachel in einer vorhandenen launcher.json ergänzen (vorn) oder entfernen. True = geändert. Alles andere bleibt."""
    path = Path(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    tiles = data["tiles"]
    rest = [t for t in tiles if t.get("pkg") != SPACEDESK_PKG]
    if on == (len(rest) < len(tiles)):
        return False
    data["tiles"] = [SPACEDESK_TILE] + tiles if on else rest
    # eine Kachel je Zeile, wie im Beispiel
    lines = ",\n".join("    " + json.dumps(t, ensure_ascii=False) for t in data["tiles"])
    text = json.dumps(dict(data, tiles="@"), indent=2, ensure_ascii=False).replace('"@"', "[\n" + lines + "\n  ]", 1) + "\n"
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    os.replace(tmp, path)
    return True


def ensure_from_example(path, example):
    """path aus example anlegen, wenn path fehlt. True = angelegt. Fehlt auch das Beispiel: False."""
    path, example = Path(path), Path(example)
    if path.exists() or not example.is_file():
        return False
    text = example.read_text(encoding="utf-8")
    # Erst vollständig in eine Temp-Datei, dann per Hardlink an den Zielnamen: atomar (nie halb geschrieben) und
    # schlägt fehl, wenn path inzwischen existiert (nie überschreiben). Ohne Hardlinks (FAT, manche
    # Netzlaufwerke) exklusiv mit "x" anlegen - dort nicht atomar, aber ebenfalls ohne Überschreiben.
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="\n")
    try:
        os.link(tmp, path)
    except FileExistsError:
        return False
    except OSError:
        try:
            with open(path, "x", encoding="utf-8", newline="\n") as f:
                f.write(text)
        except FileExistsError:
            return False
    finally:
        tmp.unlink(missing_ok=True)
    log.info("%s aus %s angelegt", path.name, example.name)
    return True


def ensure_all(root=ROOT, spacedesk=None):
    """Beide Dateien anlegen, Kachel „Bildschirm“ nach Wunsch (new, add, remove). Meldungen, was geändert wurde."""
    made = []
    for name, ex in FILES:
        if ensure_from_example(Path(root) / name, Path(root) / ex):
            made.append(f"{name} angelegt")
    tiles = Path(root) / "launcher.json"
    if spacedesk in ("add", "remove") and tiles.is_file() or spacedesk == "new" and "launcher.json angelegt" in made:
        if set_spacedesk(tiles, spacedesk != "remove"):
            made.append("Kachel „Bildschirm“ " + ("entfernt" if spacedesk == "remove" else "hinzugefügt"))
    return made


if __name__ == "__main__":
    want = [a.split("=", 1)[1] for a in sys.argv[1:] if a.startswith("--spacedesk=")]
    if want and want[0] not in ("new", "add", "remove"):
        sys.exit("--spacedesk=new|add|remove")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    for n in ensure_all(spacedesk=want[0] if want else None):
        print(n)
