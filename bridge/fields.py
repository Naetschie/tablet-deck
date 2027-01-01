"""Reiter der Spiel-Ansicht: welche es gibt, welcher Baustein in welchem Feld steht und wie groß, je Spiel und auf Wunsch je Tablet.

gemerkt/<spiel>/layout.json: {"all": Ansicht für alle Tablets, "devices": {Gerät: eigene}, "tablet": {Gerät: {Reiter: dort umgestellt}}}
Ansicht: {"tabs": [Reiter in der Reihenfolge der Anzeige]}, die fünf eingebauten sind immer dabei
Reiter:  {"id": main | craft | chest | kept | macros | u1 …, "name", "icon", "off": ausgeblendet,
          "layout": bei main (None = Vorlage) und den eigenen (u…), "zoom": Größe in Prozent bei den vier festen}
Layout: {"split": A (drei Felder) | B (zwei) | C (eins über die ganze Breite), "width": s | m | l, "height": auto | 1 | 2 | 3 (oben 1/3, halb, 2/3; nur bei A),
         "fields": [großes Feld, daneben, bei A darunter], "zoom": [Größe des Inhalts je Feld in Prozent; die Karte bleibt bei 100]}
Bis 30.12.2026 stand statt einer Ansicht nur das Layout der Übersicht in der Datei; view() macht daraus deren Reiter.
Was davon auf ein Tablet passt und welche Vorlage ohne eigenes Layout gilt, entscheidet web/lib/fields.js für Tablet und Editor gemeinsam.
"""
import json
import logging
import os
import re
import time
from pathlib import Path

log = logging.getLogger("merken")
SPLITS = {"A": 3, "B": 2, "C": 1}
WIDTHS, HEIGHTS, ZOOMS = ("s", "m", "l"), ("auto", "1", "2", "3"), (60, 75, 100, 125)
BLOCK = re.compile(r"map|bags?|all|box:[0-9]{1,6}|stock|craft|quests|marks|kept|macros")
TABS = ("main", "craft", "chest", "kept", "macros")
ICONS = ("quest", "hammer", "chest", "bookmark", "keyboard", "map", "pin", "grid", "star", "heart", "flag", "shield", "home", "zap", "target", "timer", "pencil", "globe")
OWN, OWN_MAX, NAME = re.compile(r"u[1-9]"), 5, re.compile(r"[^\x00-\x1f\x7f-\x9f\u2028\u2029\ud800-\udfff]{1,16}")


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


def free(tab):
    """Reiter aus frei wählbaren Feldern, die übrigen haben nur eine Größe."""
    return tab == "main" or bool(OWN.fullmatch(tab))


def content(tab, x):
    """Geprüfter Inhalt eines Reiters: {"layout": …} oder {"zoom": …}."""
    if free(tab):
        return {"layout": None if tab == "main" and x.get("layout") is None else check(x.get("layout"))}
    z = x.get("zoom", 100)
    if type(z) is not int or z not in ZOOMS:
        raise ValueError("Größe ungültig")
    return {"zoom": z}


def view(x):
    """Geprüfte Ansicht oder ValueError. Fehlende eingebaute Reiter kommen hinten dazu."""
    if isinstance(x, dict) and "split" in x:
        x = {"tabs": [{"id": "main", "layout": x}]}
    tabs = x.get("tabs") if isinstance(x, dict) else None
    if not isinstance(tabs, list) or len(tabs) > len(TABS) + OWN_MAX:
        raise ValueError("Ansicht ungültig")
    out = []
    for t in tabs:
        tab = t.get("id") if isinstance(t, dict) else None
        if not isinstance(tab, str) or not (tab in TABS or OWN.fullmatch(tab)) or any(o["id"] == tab for o in out):
            raise ValueError("Reiter ungültig")
        name, icon, mine = t.get("name"), t.get("icon"), tab not in TABS
        if isinstance(name, str):
            name = name.strip()
        if (mine or name is not None) and not (isinstance(name, str) and NAME.fullmatch(name)):
            raise ValueError("Name des Reiters ungültig")
        if (mine or icon is not None) and not (isinstance(icon, str) and icon in ICONS):
            raise ValueError("Symbol des Reiters ungültig")
        off = t.get("off") is True and tab != "main"         # die Übersicht bleibt: Quests, Orte und Fundorte führen dorthin
        out.append({"id": tab, **({"name": name} if name else {}), **({"icon": icon} if icon else {}), **({"off": True} if off else {}), **content(tab, t)})
    if sum(t["id"] not in TABS for t in out) > OWN_MAX:
        raise ValueError("Zu viele Reiter")
    return {"tabs": out + [{"id": tab, **content(tab, {})} for tab in TABS if all(t["id"] != tab for t in out)]}


def swapped(x):
    """Am Tablet umgestellte Reiter {Reiter: Inhalt}; früher ein einzelnes Layout der Übersicht."""
    if "split" in x:
        x = {"main": {"layout": x}}
    if not all(tab in TABS or OWN.fullmatch(tab) for tab in x):
        raise ValueError("Reiter ungültig")
    return {tab: content(tab, v) for tab, v in x.items()}


def tab_of(v, tab):
    """Inhalt eines Reiters der Ansicht v (None = Vorlage), None = den Reiter gibt es nicht."""
    t = next((t for t in (v or view({"tabs": []}))["tabs"] if t["id"] == tab), None)
    return t and {k: t[k] for k in ("layout", "zoom") if k in t}


class Layouts:
    def __init__(self, store):
        self.store = Path(store)

    def load(self, gid):
        p = self.store / gid / "layout.json"
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            return {"all": view(d["all"]) if d.get("all") else None, "devices": {dev: view(x) for dev, x in d.get("devices", {}).items()},
                    "tablet": {dev: swapped(x) for dev, x in d.get("tablet", {}).items()}}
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
        """Für die Seite: {"view": Ansicht, die dort gilt, oder None = Vorlage, "swapped": [am Tablet umgestellte Reiter]}. Ist die Datei
        gerade gesperrt, gilt so lange die Vorlage; geändert wird dann nichts (set und swap scheitern)."""
        dev = dev or ""
        try:
            d = self.load(gid)
        except OSError as e:
            log.warning("Layout von %s gerade nicht lesbar: %s", gid, e.__class__.__name__)
            return {"view": None, "swapped": []}
        v, here = d["devices"].get(dev) or d["all"], d["tablet"].get(dev, {})
        here = {tab: x for tab, x in here.items() if tab_of(v, tab)}
        if here:
            v = {"tabs": [{**t, **here.get(t["id"], {})} for t in (v or view({"tabs": []}))["tabs"]]}
        return {"view": v, "swapped": list(here)}

    def set(self, gid, dev, new, undo=False):
        """Aus dem Editor, dev None = für alle Tablets, new None = weg damit. Ein am Tablet umgestellter Reiter bleibt es, bis er sich hier
        ändert; „weg damit“ gilt ganz, außer es macht nur eine Änderung rückgängig. Eigene Ansichten einzelner Tablets bleiben unberührt."""
        d, new = self.load(gid), view(new) if new is not None else None
        old = d["all"] if dev is None else d["devices"].get(dev) or d["all"]
        if dev is None:
            d["all"] = new
        elif new:
            d["devices"][dev] = new
        else:
            d["devices"].pop(dev, None)
        now = new or (d["all"] if dev is not None else None)
        for k in [k for k in d["tablet"] if (k not in d["devices"] if dev is None else k == dev)]:
            left = {tab: x for tab, x in d["tablet"][k].items() if (new or undo) and tab_of(now, tab) and tab_of(now, tab) == tab_of(old, tab)}
            if left:
                d["tablet"][k] = left
            else:
                del d["tablet"][k]
        self.save(gid, d)

    def swap(self, gid, dev, tab, x):
        """Einen Reiter am Tablet umgestellt, gilt nur dort. x: {"layout": …} oder {"zoom": …}, None = wieder wie am PC eingestellt."""
        d, dev = self.load(gid), dev or ""
        if not isinstance(tab, str) or not tab_of(d["devices"].get(dev) or d["all"], tab):
            raise ValueError("Reiter unbekannt")
        here = d["tablet"].setdefault(dev, {})
        if x is None:
            here.pop(tab, None)
        elif ("layout" if free(tab) else "zoom") not in x:
            raise ValueError("Angabe passt nicht zum Reiter")
        else:
            here[tab] = content(tab, x)
        if not here:
            del d["tablet"][dev]
        self.save(gid, d)
