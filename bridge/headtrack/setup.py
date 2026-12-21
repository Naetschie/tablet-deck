"""Headtracking einrichten oder entfernen (ruft install.ps1 auf, ohne Adminrechte):
    python -m bridge.headtrack.setup            Umgebung, Modell und opentrack-Profil anlegen bzw. auffrischen
    python -m bridge.headtrack.setup --remove   alles davon wieder entfernen (opentrack selbst bleibt)
    python -m bridge.headtrack.setup --check    Exit 0, wenn eingerichtet
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import urllib.request
import venv
from pathlib import Path

from . import find_opentrack, folder, installed, opentrack_running

ROOT = Path(__file__).resolve().parents[2]
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/"
             "face_landmarker.task")
MODEL_SHA256 = "64184e229b263107bc2b804c6625db1341ff2bb731874b0bcc2fe6544e0bc9ff"
MODEL_MAX = 20_000_000
GAME_EXE, PROFILE = "StarCitizen.exe", "tablet-deck.ini"
OT_KEY = r"Software\opentrack-2.3\OrganizationDefaults"    # globale Einstellungen von opentrack (QSettings)
RS, US = "\x1e", "\x1f"                                    # Trenner seiner Spieleliste
# Eigenes Profil: Eingang UDP, Ausgang nur TrackIR (2). Zentriert wird bei uns, nicht zusätzlich in opentrack.
PROFILE_TEXT = """[modules]
tracker-dll=udp
filter-dll=accela
protocol-dll=freetrack

[udp-tracker]
port=4242

[proto-freetrack]
used-interfaces=2

[opentrack-ui]
center-at-startup=false
use-system-tray=true
start-in-tray=true
"""


def fetch(url, limit):
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Download zu groß")
    return data


def write_atomic(path, data):
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def install_model(d, get=fetch):
    dst = d / "face_landmarker.task"
    if dst.is_file() and hashlib.sha256(dst.read_bytes()).hexdigest() == MODEL_SHA256:
        return False
    data = get(MODEL_URL, MODEL_MAX)
    if hashlib.sha256(data).hexdigest() != MODEL_SHA256:
        raise ValueError("Prüfsumme des Gesichtsmodells stimmt nicht")
    write_atomic(dst, data)
    return True


def install_packages(root, d):
    """Eigene Umgebung (rund 400 MB), damit die Pakete den Hub nicht berühren."""
    py = d / "venv" / "Scripts" / "python.exe"
    if not py.is_file() or subprocess.run([str(py), "--version"], capture_output=True).returncode:
        shutil.rmtree(d / "venv", ignore_errors=True)
        venv.create(d / "venv", with_pip=True)
    r = subprocess.run([str(py), "-m", "pip", "install", "--disable-pip-version-check", "-q", "-r",
                        str(root / "requirements-headtrack.txt")], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError("Pakete nicht installiert: " + (r.stderr or r.stdout).strip()[-400:])
    r = subprocess.run([str(py), "-c", "import cv2, mediapipe"], capture_output=True, text=True, errors="replace")
    if r.returncode:
        raise RuntimeError("Pakete laufen nicht: " + r.stderr.strip()[-400:])


# ---------------- opentrack ----------------
def parse_list(text):
    """Spieleliste von opentrack: RS Programm US Profil, wiederholt."""
    out = {}
    for rec in str(text or "").split(RS):
        parts = rec.split(US)
        if len(parts) == 2 and all(parts):
            out[parts[0]] = parts[1]
    return out


def format_list(games):
    return "".join(RS + exe + US + prof for exe, prof in games.items())


def documents():
    import winreg
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as k:
        return Path(os.path.expandvars(winreg.QueryValueEx(k, "Personal")[0]))


def _values():
    import winreg
    out = {}
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, OT_KEY) as k:
            for name in ("executable-list", "executable-detector-enabled"):
                try:
                    out[name] = winreg.QueryValueEx(k, name)[0]
                except FileNotFoundError:
                    pass
    except FileNotFoundError:
        pass
    return out


def _set(name, value):
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, OT_KEY) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, name)
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, name, 0, winreg.REG_SZ, value)


def configure_opentrack(ini_dir=None, state=None):
    """Eigenes Profil und Eintrag für Star Citizen in der Spieleliste. Andere Profile und Spiele bleiben, ebenso ein
    eigener Eintrag für Star Citizen (dann False)."""
    ini_dir = Path(ini_dir) if ini_dir else documents() / "opentrack-2.3"
    ini_dir.mkdir(parents=True, exist_ok=True)
    if not (ini_dir / PROFILE).is_file():        # vom Nutzer angepasst: behalten
        write_atomic(ini_dir / PROFILE, PROFILE_TEXT.encode())
    old = _values()
    games = parse_list(old.get("executable-list"))
    if games.get(GAME_EXE, PROFILE) != PROFILE:
        return False
    if state and GAME_EXE not in games:          # wie es vor uns war, für --remove
        write_atomic(state, json.dumps({"detector": old.get("executable-detector-enabled")}).encode())
    games[GAME_EXE] = PROFILE
    _set("executable-list", format_list(games))
    _set("executable-detector-enabled", "true")
    return True


def unconfigure_opentrack(ini_dir=None, state=None):
    ini_dir = Path(ini_dir) if ini_dir else documents() / "opentrack-2.3"
    games = parse_list(_values().get("executable-list"))
    if games.get(GAME_EXE) == PROFILE:
        del games[GAME_EXE]
        _set("executable-list", format_list(games) or None)
        try:
            before = json.loads(state.read_text("utf-8")).get("detector")
        except (OSError, ValueError, AttributeError):    # nicht gemerkt: mit anderen Spielen an lassen
            before = "true" if games else None
        _set("executable-detector-enabled", before if isinstance(before, str) else None)
    (ini_dir / PROFILE).unlink(missing_ok=True)


def main(argv):
    d = folder(ROOT)
    if "--check" in argv:
        return 0 if installed(ROOT) else 1
    if "--remove" in argv:
        if not d.exists():
            return 0
        (d / "version.json").unlink(missing_ok=True)      # ab jetzt gibt es Knopf und Weiterleitung nicht mehr
        unconfigure_opentrack(state=d / "opentrack.json")
        shutil.rmtree(d, ignore_errors=True)
        print("Headtracking entfernt" + ("" if not d.exists() else f" (Rest in {d}: Kamera ausschalten, erneut ausführen)"))
        if find_opentrack():
            print("opentrack bleibt installiert - entfernen: winget uninstall opentrack.opentrack")
        return 0
    try:
        d.mkdir(parents=True, exist_ok=True)
        install_packages(ROOT, d)
        print("Gesichtsmodell " + ("geladen" if install_model(d) else "vorhanden"))
        if find_opentrack() and opentrack_running():
            print("Hinweis: opentrack läuft gerade und übernimmt das Profil erst nach einem Neustart von opentrack")
        if not configure_opentrack(state=d / "opentrack.json"):
            print("Hinweis: opentrack hat für Star Citizen schon ein eigenes Profil - es bleibt unverändert")
        write_atomic(d / "version.json", json.dumps({"model": MODEL_SHA256[:12]}).encode())
    except (OSError, ValueError, RuntimeError) as e:
        print(f"Headtracking nicht eingerichtet: {e}")
        return 1
    print("Headtracking eingerichtet, Knopf in der Leiste des Hauptgeräts")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
