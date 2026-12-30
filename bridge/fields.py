"""Layout der Übersicht in der Spiel-Ansicht: welcher Baustein in welchem Feld steht, je Spiel und auf Wunsch je Tablet.

gemerkt/<spiel>/layout.json: {"all": Layout für alle Tablets, "devices": {Gerät: eigenes}, "tablet": {Gerät: dort umgestellt}}
Layout: {"split": A (drei Felder) | B (zwei), "width": s | m | l, "height": auto | 1 | 2 | 3 (oben 1/3, halb, 2/3; nur bei A),
         "fields": [großes Feld, daneben, bei A darunter], "zoom": [Größe des Inhalts je Feld in Prozent; die Karte bleibt bei 100]}
Was davon auf ein Tablet passt und welche Vorlage ohne eigenes Layout gilt, entscheidet web/lib/fields.js für Tablet und Editor gemeinsam.
"""
import json
import logging
import os
import re
import time
from pathlib import Path

log = logging.getLogger("merken")
SPLITS = {"A": 3, "B": 2}
WIDTHS, HEIGHTS, ZOOMS = ("s", "m", "l"), ("auto", "1", "2", "3"), (60, 75, 100, 125)
BLOCK = re.compile(r"map|bag|all|box:[0-9]{1,6}|stock|craft|quests|marks|kept|macros")


def check(x):
    """Geprüftes Layout (nur die bekannten Angaben) oder ValueError."""
    if not isinstance(x, dict) or not isinstance(x.get("split"), str) or x["split"] not in SPLITS:
        raise ValueError("Layout ungültig")
    if x.get("width") not in WIDTHS or x.get("height") not in HEIGHTS:
        raise ValueError("Layout ungültig")
    f = x.get("fields")
    if not isinstance(f, list) or len(f) != SPLITS[x["split"]] or not all(isinstance(b, str) and BLOCK.fullmatch(b) for b in f):
        raise ValueError("Layout ungültig")
    if len(set(f)) < len(f) or "map" in f[1:]:       # die Karte braucht das große Feld
        raise ValueError("Layout ungültig")
    z = x.get("zoom", [100] * len(f))
    if not isinstance(z, list) or len(z) != len(f) or not all(type(v) is int and v in ZOOMS for v in z) or f[0] == "map" and z[0] != 100:
        raise ValueError("Layout ungültig")
    return {"split": x["split"], "width": x["width"], "height": x["height"], "fields": list(f), "zoom": list(z)}


class Layouts:
    def __init__(self, store):
        self.store = Path(store)

    def load(self, gid):
        p = self.store / gid / "layout.json"
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return {"all": check(d["all"]) if d.get("all") else None,
                    **{k: {dev: check(x) for dev, x in d.get(k, {}).items()} for k in ("devices", "tablet")}}
        except FileNotFoundError:
            pass
        except (ValueError, TypeError, KeyError, AttributeError) as e:      # nie überschreiben: so lässt sie sich noch retten
            bad = p.with_name(time.strftime("layout-kaputt-%Y%m%d-%H%M%S.json"))
            os.replace(p, bad)
            log.error("Layout von %s nicht lesbar (%s), beiseitegelegt: %s", gid, e, bad.name)
        return {"all": None, "devices": {}, "tablet": {}}

    def save(self, gid, d):
        p = self.store / gid / "layout.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False, indent=1))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, p)

    def of(self, gid, dev):
        """Für die Seite: {"layout": was dort gilt oder None = Vorlage, "swapped": am Tablet umgestellt?}. Ist die Datei gerade gesperrt,
        gilt so lange die Vorlage; geändert wird dann nichts (set und swap scheitern)."""
        dev = dev or ""
        try:
            d = self.load(gid)
        except OSError as e:
            log.warning("Layout von %s gerade nicht lesbar: %s", gid, e.__class__.__name__)
            return {"layout": None, "swapped": False}
        here = d["tablet"].get(dev)
        return {"layout": here or d["devices"].get(dev) or d["all"], "swapped": bool(here)}

    def set(self, gid, dev, layout):
        """Aus dem Editor, dev None = für alle Tablets, layout None = weg damit. Was am Tablet umgestellt war, gilt dort danach nicht mehr."""
        d, layout = self.load(gid), check(layout) if layout is not None else None
        if dev is None:
            d["all"] = layout
            d["tablet"] = {k: x for k, x in d["tablet"].items() if k in d["devices"]}      # eigene Layouts bleiben unberührt
        else:
            d["devices"].pop(dev, None)
            d["tablet"].pop(dev, None)
            if layout:
                d["devices"][dev] = layout
        self.save(gid, d)

    def swap(self, gid, dev, layout):
        """Am Tablet umgestellt, gilt nur dort. None = wieder wie am PC eingestellt."""
        d, dev = self.load(gid), dev or ""
        if layout is None:
            d["tablet"].pop(dev, None)
        else:
            d["tablet"][dev] = check(layout)
        self.save(gid, d)
