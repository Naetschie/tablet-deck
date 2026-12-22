"""Star Citizen: Tastenbelegung für die Panels aktuell halten.

    python -m bridge.starcitizen --setup [--auto-bind] [--hud]   StarBreaker laden/aktualisieren, Standardbelegung
                                                         erzeugen, fehlende Tasten eintragen, HUD-Look (install.ps1)
    python -m bridge.starcitizen --check                 nur berichten

Die Belegung eines Spielers besteht aus zwei Teilen: der Standardbelegung (steckt in Data.p4k) und seinen Änderungen
(actionmaps.xml). Dieses Modul
- hält unsere Kopie der Standardbelegung (tools/sc) auf dem Stand der Spielversion; Änderungen des Spielers gehen vor,
- liest die HUD-Farben der Schiffshersteller aus dem Spiel (tools/sc/makers.json, Hersteller-Look in themes.py),
- trägt für Aktionen von Cockpit Live, die gar keine Tastaturtaste haben, eine freie Kombination in actionmaps.xml ein.
  Nur mit config.json "star_citizen": {"auto_bind": true}, nur bei beendetem Spiel (es überschreibt die Datei sonst),
  immer mit Sicherung daneben, nie über eine vorhandene Belegung. Entfernt der Spieler eine solche Taste wieder,
  kommt sie nicht zurück (sc_keys.json merkt sich, was schon eingetragen wurde).
"""
import asyncio
import hashlib
import io
import json
import logging
import os
import re
import shutil
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

from . import themes
from .bindings.cryengine import FREE_POOL, effective_bindings, key_to_sc, sc_to_key
from .holo import game_version, run

log = logging.getLogger("starcitizen")

# Feste Version mit Prüfsumme (wie PresentMon in install-sensors.ps1). Neue Version: erst mit dem aktuellen Spiel
# prüfen (Belegung und Schiffsexport), dann hier ändern; install.ps1 aktualisiert sie beim nächsten Lauf.
SB_VERSION = "0.4.0"
SB_URL = (f"https://github.com/diogotr7/StarBreaker/releases/download/v{SB_VERSION}/"
          f"starbreaker-cli-v{SB_VERSION}-windows-x86_64.zip")
SB_SHA256 = "67f299cd9a5155cc085994bcd22e0a5106f09b7456b5bdccc2e32b9bf2779a5f"
SB_MAX = 60_000_000
PROFILE = Path("tools/sc/Data/Libs/Config/defaultProfile.plain.xml")
IN_P4K = "Data/Libs/Config/defaultProfile.xml"
MAKERS = Path("tools/sc/makers.json")
PANEL = Path("panels/star-citizen/live.json")
USER_FILE = Path("user/client/0/Profiles/default/actionmaps.xml")
MIN_ACTIONS = 300           # weniger: Datei unvollständig, nicht übernehmen
SETTLE_S = 15               # nach Spielende: das Spiel schreibt seine Dateien noch


def write_atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def read_json(path):
    try:
        d = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return d if isinstance(d, dict) else {}


# ---------------- StarBreaker ----------------
def starbreaker_dir(root):
    return Path(root) / "tools" / "starbreaker"


def starbreaker_exe(root, cfg):
    """Pfad aus config.json (früher unter "holo") oder der selbst geladene; None, wenn nicht vorhanden."""
    own = (cfg.get("star_citizen") or {}).get("starbreaker") or (cfg.get("holo") or {}).get("starbreaker")
    exe = Path(own) if own else starbreaker_dir(root) / "starbreaker.exe"
    return exe if exe.is_file() else None


def fetch(url, limit=SB_MAX):
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download größer als erwartet")
    return data


def install_starbreaker(root, get=fetch):
    """Feste Version laden, falls sie fehlt. True, wenn neu installiert. Die alte bleibt als starbreaker.alt.exe."""
    d = starbreaker_dir(root)
    exe, stamp = d / "starbreaker.exe", d / "version.json"
    if exe.is_file() and read_json(stamp).get("version") == SB_VERSION:
        return False
    data = get(SB_URL)
    if hashlib.sha256(data).hexdigest() != SB_SHA256:
        raise ValueError("StarBreaker: Prüfsumme falsch, nicht installiert")
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        new = z.read("starbreaker.exe")     # nur diese Datei, nie extractall
    d.mkdir(parents=True, exist_ok=True)
    if exe.is_file():
        shutil.copy2(exe, d / "starbreaker.alt.exe")
    write_atomic(exe, new)
    write_atomic(stamp, json.dumps({"version": SB_VERSION, "sha256": SB_SHA256}).encode())
    return True


# ---------------- Spiel finden ----------------
def running():
    from .sctelemetry.client import running_exe
    return running_exe() is not None


def find_channel(entries=None):
    """Kanalordner LIVE (mit Data.p4k) über laufendes Spiel oder Spielebibliothek; None, wenn nicht gefunden."""
    from . import library
    from .sctelemetry.client import DEFAULT_ROOTS, channel_root, running_exe
    starts = [channel_root(running_exe())]
    for g in library.scan_library() if entries is None else entries:
        names = [str(g.get("name", "")), str(g.get("exe", ""))] + [str(x) for x in g.get("exes", [])]
        if any("starcitizen" in n.lower().replace(" ", "") for n in names):
            starts += [g.get("dir")] + [str(Path(n).parent) for n in names[1:] if n]
    for s in starts + DEFAULT_ROOTS[:1]:
        for d in [Path(s), *Path(s).parents][:6] if s else ():
            for c in (d, d / "LIVE"):
                if c.name.upper() == "LIVE" and (c / "Data.p4k").is_file():
                    return c
    return None


# ---------------- Standardbelegung ----------------
def count_actions(path):
    return sum(1 for a in ET.parse(path).getroot().iter("action") if a.get("name"))


def profile_current(root, version):
    return (Path(root) / PROFILE).is_file() and read_json(Path(root) / "tools/sc/version.json").get("version") == version


async def refresh_profile(root, exe, channel, version, runner=run):
    """Kopie der Standardbelegung aus dem Spiel neu erzeugen und erst nach Prüfung austauschen."""
    dst, work = Path(root) / PROFILE, Path(root) / "tools" / "sc" / "neu"
    shutil.rmtree(work, ignore_errors=True)
    work.mkdir(parents=True, exist_ok=True)     # noch gesperrt: Rest eines abgebrochenen Laufs
    try:
        await runner([str(exe), "p4k", "extract", "--p4k", str(channel / "Data.p4k"), "-o", str(work),
                      "--filter", IN_P4K], 120)
        plain = work / "plain.xml"
        await runner([str(exe), "cryxml", "convert", str(work / IN_P4K), str(plain)], 60)
        n = count_actions(plain)
        if n < MIN_ACTIONS:
            raise ValueError(f"Standardbelegung unvollständig ({n} Aktionen), alte bleibt")
        dst.parent.mkdir(parents=True, exist_ok=True)
        if dst.is_file():
            shutil.copy2(dst, dst.with_name("defaultProfile.alt.xml"))
        os.replace(plain, dst)
        write_atomic(Path(root) / "tools/sc/version.json", json.dumps({"version": version}).encode())
        return n
    finally:
        shutil.rmtree(work, ignore_errors=True)


# ---------------- Farben der Hersteller ----------------
STYLES = "BuildingBlocks_Style.S_*_HUD*"
BASE, BACKGROUND, SLOTS = 0, 9, 17      # Plätze in colorStyles (Enum BB_ColorStyle des Spiels: Base, …, Background, …)
MIN_MAKERS = 5


def parse_makers(text):
    """Ausgabe von "dcb query" -> {"DRAK": ["#FFA040", "#281C0C"]} (Grundfarbe, Hintergrund des HUD-Stils).
    Gibt es mehrere Fassungen (S_RSI_HUD, S_RSI_HUD_2025), gilt die neueste."""
    found = {}
    parts = re.split(r"^--- (\S+)[ \t]*\r?\n", text, flags=re.M)
    for name, body in zip(parts[1::2], parts[2::2]):
        m = re.fullmatch(r"BuildingBlocks_Style\.S_([A-Z]{2,5})_HUD(?:_(\d{4}))?", name)
        if not m:
            continue
        try:
            slots = json.JSONDecoder().raw_decode(body.lstrip())[0]["_RecordValue_"]["colorStyles"]
            if len(slots) != SLOTS:
                continue                    # Aufbau geändert: Plätze nicht raten
            pair = ["#%02X%02X%02X" % tuple(slots[i]["color"][k] for k in "rgb") for i in (BASE, BACKGROUND)]
        except (ValueError, KeyError, TypeError, IndexError):
            continue
        year = int(m.group(2) or 0)
        if year >= found.get(m.group(1), (-1,))[0]:
            found[m.group(1)] = (year, pair)
    return {code: pair for code, (_, pair) in sorted(found.items())}


def makers_current(root, version):
    return read_json(Path(root) / MAKERS).get("version") == version


def load_makers(root):
    """Gelesene Farben für den Hersteller-Look übernehmen; ohne Datei gelten die Ersatzfarben."""
    return themes.set_game_makers(read_json(Path(root) / MAKERS).get("makers"))


async def refresh_makers(root, exe, channel, version, runner=run):
    out = await runner([str(exe), "dcb", "query", "--p4k", str(channel / "Data.p4k"), "--filter", STYLES,
                        "BuildingBlocks_Style"], 120)
    makers = parse_makers(out or "")
    if len(makers) < MIN_MAKERS:
        raise ValueError(f"nur {len(makers)} Hersteller gefunden, bisherige Farben bleiben")
    (Path(root) / MAKERS).parent.mkdir(parents=True, exist_ok=True)
    write_atomic(Path(root) / MAKERS, json.dumps({"version": version, "makers": makers}, indent=1).encode())
    load_makers(root)
    return len(makers)


# ---------------- Fehlende Tasten ----------------
def panel_actions(root):
    """Aktionen von Cockpit Live, die eine Taste brauchen (ohne die, die das Spiel über seine Schnittstelle annimmt)."""
    pages = json.loads((Path(root) / PANEL).read_text(encoding="utf-8"))["pages"]
    return [b["sc"] for p in pages for b in p["buttons"] if b.get("sc") and not b.get("api")]


def missing(root, user, actions=None):
    """([Aktionen ohne Tastaturtaste], [freie Kombinationen]). Doppeltipp-Belegungen zählen als belegt."""
    eff = effective_bindings(Path(root) / PROFILE, user)
    used = {sc_to_key(v[0]) for v in eff.values() if v[0]}
    out = []
    for a in panel_actions(root) if actions is None else actions:
        if a in eff and not sc_to_key(eff[a][0]) and a not in out:
            out.append(a)
    return out, [k for k in FREE_POOL if k not in used]


def locked(profile):
    """Aktionen, die in keinem Bereich belegbar sind (keyboard=""): Das Spiel wirft Einträge dafür beim Start weg."""
    keys = {}
    for a in ET.parse(profile).getroot().iter("action"):
        keys.setdefault(a.get("name"), set()).add(a.get("keyboard"))
    return {name for name, k in keys.items() if k == {""}}


def bind(user, profile, pairs, is_running=running):
    """[(Aktion, Taste)] zusätzlich in actionmaps.xml eintragen. Gibt die wirklich eingetragenen zurück.
    RuntimeError, wenn das Spiel läuft oder die Datei unerwartet aussieht; dann ist nichts geändert."""
    if not pairs:
        return []
    user = Path(user)
    before = user.read_bytes()
    tree = ET.ElementTree(ET.fromstring(before))
    prof = tree.getroot().find("ActionProfiles")
    if prof is None:
        raise RuntimeError("actionmaps.xml hat unerwarteten Aufbau (kein ActionProfiles)")
    maps = {}
    for am in ET.parse(profile).getroot().iter("actionmap"):
        for a in am.iter("action"):
            if a.get("keyboard") == "":
                continue                    # nicht belegbar: Das Spiel wirft den Eintrag beim Start weg (belegbar ist " ")
            maps.setdefault(a.get("name"), []).append((am.get("name"), sc_to_key(a.get("keyboard") or "")))   # nur Maus = keine Taste
    done = []
    for act, key in pairs:
        wrote = False
        for name, default in maps.get(act, []):
            mine = [rb.get("input", "") for x in prof.findall("actionmap") if x.get("name") == name
                    for a in x.findall("action") if a.get("name") == act for rb in a.findall("rebind")]
            if any(i.startswith("kb1_") and i.strip() != "kb1_" for i in mine) or default and "kb1_" not in [
                    i.strip() for i in mine]:
                continue                    # in diesem Bereich schon belegt (selbst oder ab Werk): nie anfassen
            am = next((x for x in prof.findall("actionmap") if x.get("name") == name), None)
            if am is None:
                am = ET.SubElement(prof, "actionmap", name=name)
            a = next((x for x in am.findall("action") if x.get("name") == act), None)
            if a is None:
                a = ET.SubElement(am, "action", name=act)
            for rb in a.findall("rebind"):
                if rb.get("input", "").strip() == "kb1_":
                    a.remove(rb)            # leerer Eintrag = Taste entfernt; die alte Taste kommt nicht zurück
            ET.SubElement(a, "rebind", input="kb1_" + key_to_sc(key))
            wrote = True
        if wrote:
            done.append((act, key))
    if done:
        save_user(user, before, tree, is_running)
    return done


def save_user(user, before, tree, is_running):
    """actionmaps.xml mit Sicherung ersetzen; RuntimeError, wenn das Spiel läuft oder sie inzwischen geändert hat."""
    ET.indent(tree, space=" ")
    data = ET.tostring(tree.getroot(), encoding="utf-8")
    if is_running() or user.read_bytes() != before:
        raise RuntimeError("Star Citizen läuft, Tasten werden nach dem Beenden eingetragen")
    stamp, n = time.strftime("%Y%m%d-%H%M%S"), 1
    backup = user.with_name(f"actionmaps.backup-{stamp}.xml")
    while backup.exists():                  # zwei Änderungen in einer Sekunde: die erste Sicherung bleibt
        n += 1
        backup = user.with_name(f"actionmaps.backup-{stamp}-{n}.xml")
    shutil.copy2(user, backup)
    write_atomic(user, data)


OLD_POOL = re.compile(r"kb1_rctrl\+rshift\+f\d{1,2}", re.I)


def replace_old_keys(root, channel, is_running=running):
    """Bis 5.7 vergebene Kombinationen mit Shift rechts ersetzen (sperren die Drehung, siehe FREE_POOL). Hat die Aktion
    eine Standardtaste, gilt wieder die, sonst eine freie Kombination. -> [(Aktion, Taste oder "" ohne Ersatz)]"""
    root, user = Path(root), channel / USER_FILE
    if not user.is_file():
        return []
    before = user.read_bytes()
    tree = ET.ElementTree(ET.fromstring(before))
    prof = tree.getroot().find("ActionProfiles")
    old = [(am, a, rb) for am in (prof.findall("actionmap") if prof is not None else []) for a in am.findall("action")
           for rb in a.findall("rebind") if OLD_POOL.fullmatch(rb.get("input", "").strip())]
    if not old:
        return []
    default = {(am.get("name"), a.get("name")): sc_to_key(a.get("keyboard") or "")
               for am in ET.parse(root / PROFILE).getroot().iter("actionmap") for a in am.iter("action")}
    free, new, back = missing(root, user, [])[1], {}, {}
    for am, a, rb in old:
        act = a.get("name")
        if default.get((am.get("name"), act)):
            back[act] = default[(am.get("name"), act)]
        else:
            if act not in new:
                new[act] = free.pop(0) if free else ""
            if new[act]:
                rb.set("input", "kb1_" + key_to_sc(new[act]))
                continue
        a.remove(rb)
        if not len(a):
            am.remove(a)
    save_user(user, before, tree, is_running)
    memo = root / "sc_keys.json"
    bound = read_json(memo).get("bound", {})
    if bound:                               # Standardtaste zurück: gilt nicht mehr als vom Hub belegt
        bound = {k: new.get(k) or v for k, v in bound.items() if k not in back or k in new}
        write_atomic(memo, json.dumps({"bound": bound}, indent=1).encode())
    return list({**back, **new}.items())


def remember(root, done):
    """Eingetragene Aktionen merken: Was der Spieler danach entfernt, belegt der Hub nicht noch einmal."""
    if done:
        memo = Path(root) / "sc_keys.json"
        write_atomic(memo, json.dumps({"bound": {**read_json(memo).get("bound", {}), **dict(done)}}, indent=1).encode())


def bind_missing(root, channel, is_running=running):
    """Fehlende Tasten eintragen, jede Aktion höchstens einmal. -> [(Aktion, Taste)]"""
    root, user = Path(root), channel / USER_FILE
    if not user.is_file():
        return []                           # Spiel noch nie gestartet
    known = read_json(root / "sc_keys.json").get("bound", {})
    acts, free = missing(root, user)
    skip = locked(root / PROFILE)           # sonst verbrauchen sie eine freie Kombination
    acts = [a for a in acts if a not in skip]
    done = bind(user, root / PROFILE, list(zip([a for a in acts if a not in known], free)), is_running)
    remember(root, done)
    return done


# ---------------- Im Hub ----------------
class Keeper:
    """Prüft bei Hub-Start, Spielstart und nach Spielende. Fehler stehen im Log und stören den Hub nie."""

    def __init__(self, root, cfg, runner=run, channel=find_channel, is_running=running, settle=SETTLE_S):
        self.root, self.cfg, self.runner = Path(root), cfg, runner
        self.channel, self.is_running, self.settle = channel, is_running, settle
        self.auto = (cfg.get("star_citizen") or {}).get("auto_bind") is True
        self.task = None
        self.no_makers = None               # Spielversion, deren Farben nicht lesbar waren: erst nach Hub-Neustart wieder
        self.on_makers = None               # async () -> offene Seiten über neue Farben informieren
        load_makers(self.root)

    def info(self):
        """Für die Seite: gibt es die Standardbelegung, und trägt der Hub fehlende Tasten selbst ein?"""
        return {"defaults": (self.root / PROFILE).is_file(), "auto": self.auto}

    def start(self, delay=0):
        if self.task:
            self.task.cancel()
        self.task = asyncio.ensure_future(self._guard(delay))

    def set_game(self, was, gid):
        if gid == "star-citizen":
            self.start()
        elif was == "star-citizen":
            self.start(self.settle)

    async def _guard(self, delay):
        try:
            await asyncio.sleep(delay)
            await self.check()
        except Exception as e:  # noqa: BLE001
            log.warning("Star-Citizen-Belegung: %s", e or e.__class__.__name__)

    async def check(self):
        loop = asyncio.get_running_loop()
        exe = starbreaker_exe(self.root, self.cfg)
        if exe is None and not (self.root / PROFILE).is_file():
            return                          # Star Citizen nicht eingerichtet
        channel = await loop.run_in_executor(None, self.channel)
        if channel is None:
            return
        version = game_version(channel)
        if exe and version and not profile_current(self.root, version):
            try:
                n = await refresh_profile(self.root, exe, channel, version, self.runner)
                log.info("Standardbelegung aus Star Citizen %s übernommen (%d Aktionen)", version, n)
            except Exception as e:  # noqa: BLE001 - alte Kopie weiter benutzen
                log.warning("Standardbelegung nicht aktualisiert: %s", e or e.__class__.__name__)
        if exe and version and version != self.no_makers and not makers_current(self.root, version):
            try:
                n = await refresh_makers(self.root, exe, channel, version, self.runner)
                log.info("Farben von %d Schiffsherstellern aus Star Citizen %s übernommen", n, version)
                if self.on_makers:
                    await self.on_makers()
            except Exception as e:  # noqa: BLE001 - nur Farben: bisherige bleiben
                self.no_makers = version
                log.warning("Herstellerfarben nicht aktualisiert: %s", e or e.__class__.__name__)
        if not self.auto or not (self.root / PROFILE).is_file() or await loop.run_in_executor(None, self.is_running):
            return
        moved = await loop.run_in_executor(None, replace_old_keys, self.root, channel, self.is_running)
        if moved:
            log.info("%d Taste(n) ohne Shift rechts neu belegt: %s", len(moved), ", ".join(f"{a} = {k or '-'}" for a, k in moved))
        done = await loop.run_in_executor(None, bind_missing, self.root, channel, self.is_running)
        if done:
            log.info("%d fehlende Taste(n) im Spiel belegt: %s", len(done), ", ".join(f"{a} = {k}" for a, k in done))


# ---------------- Aufruf ----------------
TELEMETRY = (("GameTelemetryEnabled", "server.game.telemetry.enabled", "Game Telemetry"),
             ("GameTelemetryTriggerActions", None, "Game Telemetry Actions"))
HUD = {"surface": "hud", "accent": "cyan"}


def telemetry_off(channel):
    """Schalter, die im Spiel noch aus sind (Namen wie in dessen Optionen). Liest nur; die Passphrase bleibt außen vor.
    Es zählt das zuletzt benutzte Profil, für das Einschalten auch user.cfg."""
    from .sctelemetry.client import profile_files
    on = {}
    for f in profile_files(str(channel))[:1]:
        try:
            for a in ET.parse(f).getroot().iter("Attr"):
                if a.get("name") in {t[0] for t in TELEMETRY}:
                    on[a.get("name")] = a.get("value") == "1"
        except (OSError, ET.ParseError):
            pass
    try:
        for line in (Path(channel) / "user.cfg").read_text(encoding="utf-8", errors="replace").splitlines():
            k, _, v = line.partition("=")
            for attr, cvar, _label in TELEMETRY:
                if cvar and k.strip().lower() == cvar:
                    on[attr] = v.strip().strip('"') == "1"
    except OSError:
        pass
    return [label for attr, _cvar, label in TELEMETRY if not on.get(attr)]


def main(argv):
    import argparse
    ap = argparse.ArgumentParser(prog="python -m bridge.starcitizen")
    ap.add_argument("--setup", action="store_true")
    ap.add_argument("--auto-bind", action="store_true", help="fehlende Tasten eintragen, auch künftig")
    ap.add_argument("--hud", action="store_true", help="HUD-Look für alle Geräte ohne eigenes Farbschema")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    root = Path(__file__).resolve().parent.parent
    cfg_path = root / "config.json"
    cfg = read_json(cfg_path)
    ok = True
    if a.setup:
        own = (cfg.get("star_citizen") or {}).get("starbreaker") or (cfg.get("holo") or {}).get("starbreaker")
        try:
            if own:
                print(f"StarBreaker aus config.json: {own}")
            else:
                print(f"StarBreaker {SB_VERSION} " + ("installiert" if install_starbreaker(root) else "vorhanden"))
        except Exception as e:  # noqa: BLE001
            print(f"StarBreaker nicht geladen: {e}")
            ok = False
    if a.setup and (a.auto_bind or a.hud) and not cfg:
        print("config.json fehlt oder ist unlesbar - Einstellungen nicht gespeichert (erst install.ps1 ausführen)")
        ok = False
    if a.setup and a.auto_bind and cfg:
        sc = dict(cfg.get("star_citizen") or {}, auto_bind=True)
        if cfg.get("star_citizen") != sc:
            cfg["star_citizen"] = sc
            write_atomic(cfg_path, (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode())
    if a.setup and a.hud and cfg and not cfg.get("tablet_theme"):   # eine eigene Wahl bleibt
        cfg["tablet_theme"] = HUD
        write_atomic(cfg_path, (json.dumps(cfg, indent=2, ensure_ascii=False) + "\n").encode())
        print("HUD-Look eingestellt (gilt ab dem nächsten Start des Hubs)")
    channel = find_channel()
    if channel is None:
        print("Star Citizen nicht gefunden - der Hub holt es nach, sobald das Spiel läuft")
        return 0 if ok else 1
    off = telemetry_off(channel)
    if off:   # nur ein Hinweis: Die Tasten gehen auch ohne
        print("Im Spiel noch einschalten (Options > Comms, FOIP, VR & Head Tracking): " + ", ".join(off))
    exe, version = starbreaker_exe(root, cfg), game_version(channel)
    if a.setup and exe and version and not profile_current(root, version):
        try:
            print(f"Standardbelegung {version}: {asyncio.run(refresh_profile(root, exe, channel, version))} Aktionen")
        except Exception as e:  # noqa: BLE001
            print(f"Standardbelegung nicht erzeugt: {e}")
            ok = False
    if a.setup and exe and version and not makers_current(root, version):
        try:
            print(f"Farben von {asyncio.run(refresh_makers(root, exe, channel, version))} Schiffsherstellern übernommen")
        except Exception as e:  # noqa: BLE001 - nur Farben: kein Fehler der Einrichtung
            print(f"Herstellerfarben nicht gelesen, es gelten die Ersatzfarben: {e}")
    if not (root / PROFILE).is_file():
        print("Standardbelegung fehlt - die Tasten in Cockpit Live haben keine Belegung")
        return 1
    if a.setup and (cfg.get("star_citizen") or {}).get("auto_bind") is True:
        try:
            for act, key in replace_old_keys(root, channel):
                print(f"neu belegt (ohne Shift rechts): {act} = {key or 'keine Taste frei'}")
            for act, key in bind_missing(root, channel):
                print(f"belegt: {act} = {key}")
        except Exception as e:  # noqa: BLE001
            print(f"Tasten noch nicht eingetragen: {e}")
            ok = False
    left = missing(root, channel / USER_FILE)[0]
    print(f"Ohne Taste: {', '.join(left)}" if left else "Alle Tasten von Cockpit Live sind belegt")
    if not profile_current(root, version):
        print("Standardbelegung ist nicht auf dem Stand der Spielversion")
        ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
