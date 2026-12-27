"""Systemkarte für Cockpit Live: Orte und Entfernungen von UEX (uexcorp.space), eigener Ort aus der Telemetrie.

Das Spiel meldet nur Namen, keine Koordinaten. UEX kennt je Ortspaar die Entfernung in ganzen Gigametern; mit dem Abstand
zum Stern (Radius) ergibt sich die Lage bis auf Drehung und Spiegelung (place()). Beides ist frei gewählt: Die Karte
zeigt, was wie weit auseinanderliegt, nicht die Ausrichtung der Sternkarte im Spiel.

Vorgabe aus (config.json "sc_map": true schaltet ein). Dann holt der Hub die Daten selbst, frühestens nach REFRESH_S
erneut, und legt sie verdichtet in sc_map.json ab. Die Datei ist gitignoriert: UEX regelt eine Weitergabe nicht. Gesendet
wird an UEX nichts außer der Abfrage.
"""
import json
import logging
import math
import os
import re
import threading
import time
import urllib.request
from pathlib import Path

from .pace import Pace, seconds

log = logging.getLogger("starmap")

API = "https://api.uexcorp.uk/2.0/"
CLIENT = "starmap-client/1.0"     # Pythons Standardkennung weist die Schnittstelle ab (403)
SOURCE = "UEX · uexcorp.space"
REFRESH_S = 7 * 86400       # Orte ändern sich nur mit Spielversionen
RETRY_S = 3600              # nach einem Fehler
MAX_BYTES = 5_000_000
MAX_SYSTEMS = 8
VERSION = 1                 # Aufbau von sc_map.json
STEP = 3                    # Grad, Raster beim Ausrichten


def norm(name):
    """Namen aus Spiel und UEX vergleichbar machen: ohne Klammerzusatz, Leer- und Satzzeichen."""
    return re.sub(r"[\W_]+", "", re.sub(r"\(.*?\)", "", str(name or ""))).casefold()


def fetch(path, urlopen=urllib.request.urlopen):
    with urlopen(urllib.request.Request(API + path, headers={"User-Agent": CLIENT}), timeout=20) as r:
        raw = r.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("Antwort zu groß")
    d = json.loads(raw)
    if not isinstance(d, dict) or not isinstance(d.get("data"), list):
        raise ValueError("unerwartete Antwort")
    return [x for x in d["data"] if isinstance(x, dict)]


def _ids(rows, *keys):
    """Nur Datensätze mit brauchbaren Nummern: ein kaputter soll nicht die ganze Karte kosten."""
    return [x for x in rows if all(type(x.get(k)) is int for k in keys)]


# ---------------- Lage ----------------
def place(radius, dist):
    """{Ort: Radius}, {(a, b): Entfernung} -> {Ort: (x, y)}, Stern bei (0, 0).

    Je Ort ist nur der Winkel offen. Nacheinander bekommt jeder Ort den Winkel, der am besten zu den schon gesetzten
    passt; danach mehrere Runden über alle, weil die ersten noch wenig Anhalt hatten."""
    def d(a, b):
        return dist.get((a, b), dist.get((b, a)))
    pairs = {a: [b for b in radius if b != a and d(a, b) is not None] for a in radius}
    order = sorted(radius, key=lambda a: (-len(pairs[a]), -radius[a], str(a)))
    angle = {}

    def error(a, w):
        x, y = radius[a] * math.cos(w), radius[a] * math.sin(w)
        e = 0.0
        for b in pairs[a]:
            if b in angle:
                e += (math.hypot(x - radius[b] * math.cos(angle[b]), y - radius[b] * math.sin(angle[b])) - d(a, b)) ** 2
        return e

    def best(a):
        w = min((math.radians(g) for g in range(0, 360, STEP)), key=lambda w: error(a, w))
        for fine in (1.0, .3, .1):
            w = min((w + math.radians(fine * k) for k in range(-3, 4)), key=lambda w: error(a, w))
        return w
    for a in order:
        angle[a] = best(a) if angle else math.pi      # der erste liegt links
    for _ in range(4):
        for a in order[1:]:
            angle[a] = best(a)
    return {a: (round(radius[a] * math.cos(w), 2), round(radius[a] * math.sin(w), 2)) for a, w in angle.items()}


# ---------------- Verdichten ----------------
def _gm(x):
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if 0 <= v < 1e5 else None


def _short(name):
    """„Pyro I Lagrange Point 2“ -> „Pyro I L2“; Klammerzusatz weg"""
    return re.sub(r"\s*\(.*?\)", "", re.sub(r"Lagrange Point (\d)", r"L\1", str(name))).strip()[:40]


def system(name, orbits, distances, stations, moons, cities, outposts):
    """Ein Sternsystem: {"name", "places": [{id, name, kind, x, y, r, near}], "dist": {"a-b": Gm}, "names": {Name: id}}"""
    orbits, distances = _ids(orbits, "id"), _ids(distances, "id_orbit_origin", "id_orbit_destination")
    stars = {o["id"] for o in orbits if o.get("is_star")}
    # Delamar gilt bei UEX als nicht live, Levski darauf schon: Es zählt auch, was live an der Bahn liegt
    used = {x.get("id_orbit") for k in (stations, moons, cities, outposts) for x in k if x.get("is_available_live")}
    towns = {x.get("id_orbit") for x in cities if x.get("is_available_live")}
    dist, radius = {}, {}
    for x in distances:
        a, b, gm = x.get("id_orbit_origin"), x.get("id_orbit_destination"), _gm(x.get("distance"))
        if gm is None or a == b:
            continue
        if a in stars or b in stars:
            radius.setdefault(b if a in stars else a, gm)
        else:
            dist.setdefault((min(a, b), max(a, b)), gm)
    live = {o["id"]: o for o in orbits if (o.get("is_available_live") or o["id"] in used) and o["id"] in radius}
    radius = {k: v for k, v in radius.items() if k in live}
    dist = {k: v for k, v in dist.items() if k[0] in live and k[1] in live}
    pos, names, places = place(radius, dist), {}, []
    for i, o in live.items():
        here = [s for s in stations if s.get("id_orbit") == i and s.get("is_available_live") and not s.get("is_decommissioned")]
        kind = "planet" if o.get("is_planet") or i in towns else "gate" if o.get("is_jump_point") else "point"
        label = _short(o.get("name"))
        near = [str(s.get("name"))[:60] for s in here]
        if kind == "point" and here:                    # Station am Lagrange-Punkt: unter ihrem Namen bekannt
            label = _short(here[0].get("nickname") or here[0].get("name"))
        elif kind == "planet":
            near += [str(m.get("name"))[:60] for m in list(cities) + list(moons) if m.get("id_orbit") == i and m.get("is_available_live")]
        places.append({"id": i, "name": label, "kind": kind, "x": pos[i][0], "y": pos[i][1], "r": radius[i],
                       "near": [] if kind == "gate" else [n for n in near if n != label]})
        for n in [o.get("name"), label] + [v for s in here for v in (s.get("name"), s.get("nickname"))]:
            names.setdefault(norm(n), i)
    for m in list(moons) + list(cities) + list(outposts):                  # Monde, Städte, Außenposten: gehören zu ihrem Planeten
        if m.get("id_orbit") in live:
            for n in (m.get("name"), m.get("nickname")):
                names.setdefault(norm(n), m["id_orbit"])
    names.pop("", None)
    return {"name": str(name)[:40], "places": sorted(places, key=lambda p: (p["r"], p["name"])),
            "dist": {f"{a}-{b}": v for (a, b), v in sorted(dist.items())}, "names": names}


def build(get=fetch):
    """Alles von UEX holen und verdichten. Ein System mit Fehlern oder ohne Orte fällt weg."""
    systems = [s for s in get("star_systems") if s.get("is_available_live")][:MAX_SYSTEMS]
    lists = {k: get(k) for k in ("orbits", "space_stations", "moons", "cities", "outposts")}

    def of(kind, sid):
        return [x for x in lists[kind] if x.get("id_star_system") == sid]
    out = []
    for s in systems:
        sid = s.get("id")
        if type(sid) is not int:
            continue
        far = get(f"orbits_distances?id_star_system={sid}")     # schlägt der Abruf fehl, bleibt die alte Karte ganz
        try:
            one = system(s.get("name"), of("orbits", sid), far,
                         of("space_stations", sid), of("moons", sid), of("cities", sid), of("outposts", sid))
        except (ValueError, TypeError, KeyError, AttributeError) as e:
            log.warning("Systemkarte: ein System ausgelassen (%s)", e.__class__.__name__)
            continue
        if one["places"]:
            out.append(one)
    if not out:
        raise ValueError("keine Orte")
    return {"version": VERSION, "source": SOURCE, "at": int(time.time()), "systems": out}


# ---------------- im Hub ----------------
class StarMap:
    def __init__(self, path, enabled, build=build, now=time.time):
        self.path, self.enabled = Path(path), enabled       # enabled() -> bool
        self.make, self.now = build, now
        self.pace = Pace(self.path.parent)  # Flugzeiten aus eigenen Sprüngen
        self.data, self.failed, self.busy = None, 0.0, False
        self.on_change = None               # aus dem Lade-Thread, ohne Argumente
        self.here = None                    # (System, Ort): zuletzt bekannt, unterwegs der Startort
        self.load()

    def load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            if d.get("version") == VERSION and d["systems"][0]["places"]:
                self.data = d
        except (OSError, ValueError, KeyError, IndexError, TypeError, AttributeError):
            self.data = None

    def refresh(self, again=False):
        """Bei Bedarf im Hintergrund laden. Aufruf ist billig und jederzeit erlaubt. again = nicht auf RETRY_S warten"""
        now = self.now()
        if again:
            self.failed = 0.0
        if (not self.enabled() or self.busy or now - self.failed < RETRY_S
                or self.data and 0 <= now - self.data.get("at", 0) < REFRESH_S):
            return False
        self.busy = True
        threading.Thread(target=self._work, name="starmap", daemon=True).start()
        return True

    def _work(self):
        try:
            d = self.make()
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(d, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.path)
            self.data, self.failed = d, 0.0
            log.info("Systemkarte geladen: %d Systeme", len(d["systems"]))
        except Exception as e:  # noqa: BLE001 - kein Internet, Schnittstelle geändert: alte Karte behalten
            self.failed = self.now()
            log.warning("Systemkarte nicht geladen: %s", e.__class__.__name__)
        finally:
            self.busy = False
        if self.on_change:
            self.on_change()

    def message(self):
        """An die Seite: Karte ohne das Namensverzeichnis."""
        on = bool(self.enabled())
        m = {"t": "sc_map", "on": on, "busy": self.busy, "failed": bool(self.failed)}
        if on and self.data:
            m.update(source=self.data["source"],
                     systems=[{k: s[k] for k in ("name", "places", "dist")} for s in self.data["systems"]])
        return m

    # ---- Ort ----
    def _find(self, sysname, names):
        for s in self.data["systems"]:
            if sysname is None or norm(s["name"]) == norm(sysname):
                for n in names:
                    i = s["names"].get(norm(n))
                    if i is not None:
                        return s["name"], i
        return None

    def update(self, state, done=None):
        """Zustand -> zusätzliche Schlüssel: map.sys, map.at (Ort), map.last (nur zuletzt bekannt), map.to (Sprungziel),
        map.pace (Flugzeit dieses Schiffs, siehe pace.fit), vor dem Sprung map.gm und map.eta (Strecke, geschätzte Dauer).
        done: (Meter, Sekunden) eines gerade beendeten Sprungs."""
        if not self.data or not self.enabled():
            return {}
        ship = state.get("ship.class")
        if done:
            self.pace.add(ship, *done)
        where = state.get("me.where") or []
        sysname = next((s["name"] for s in self.data["systems"] if where and norm(s["name"]) == norm(where[0])),
                       where[0] if where else None)     # Schreibweise von UEX, danach sucht die Seite
        flying = state.get("qt.state") == "traveling"
        spot = self._find(where[0], reversed(where[1:])) if where else None
        if where and self.here and norm(self.here[0]) != norm(where[0]):
            self.here = None                            # anderes System: der alte Ort gilt nicht mehr
        if not flying:
            self.here = spot or self.here
        to = self._find(where[0] if where else None, [state["qt.dest"]]) if state.get("qt.dest") else None
        if state.get("qt.end") == "arrived" and not spot:
            self.here = self._find(where[0] if where else None, [state.get("qt.end_dest")]) or self.here
        # unterwegs gilt der letzte Ort nur, wenn der Hub den Beginn gesehen hat (jump.py), sonst wäre der Start geraten
        at = self.here if not flying or "qt.from" in state or "qt.total" in state else None
        out = {"map.sys": sysname or (at[0] if at else None), "map.at": at[1] if at else None,
               "map.last": True if at and not spot and not flying else None, "map.to": to[1] if to else None,
               "map.pace": self.pace.get(ship)}
        if at and to and at[0] == to[0] and spot and not flying:
            gm = next(s["dist"] for s in self.data["systems"] if s["name"] == at[0]).get(f"{min(at[1], to[1])}-{max(at[1], to[1])}")
            if gm:
                t = seconds(out["map.pace"], gm)
                out.update({"map.gm": gm, "map.eta": round(t) if t else None})
        return {k: v for k, v in out.items() if v is not None}
