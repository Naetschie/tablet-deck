"""Übersicht am PC: die Oberfläche des Tablets als Fenster (web/pc/), im Editor das Gerät „gamingPC“.

Öffnen: Taskleisten-Symbol. Es erzeugt einen Einmal-Schlüssel, öffnet damit /pc/login in Chrome oder Edge, und der Hub tauscht ihn
gegen Cookies. Das Kopplungsgeheimnis kommt nie in den Browser: Cookies gelten dort für alle Ports von 127.0.0.1, also auch für
andere Dienste am PC. Statt seiner steht im Cookie ein daraus abgeleiteter Wert. Er gilt nur am PC selbst und nur für dieses Gerät.
127.0.0.1 statt localhost: So bleiben die Cookies vom Editor (localhost) getrennt, der sonst das Farbschema des Geräts bekäme.

Tasten gibt es hier nicht, auch nicht auf Wunsch: Ein Klick ins Fenster nimmt dem Spiel den Fokus, die Taste landete im Browser.
Der Hub nimmt von diesem Gerät deshalb nur an, was in allowed() steht, über /ctl nur CTL.
"""
import hashlib
import hmac
import logging
import os
import secrets
import subprocess
import time

log = logging.getLogger("bridge")

DEV = "gamingPC"                 # Kennung und Name in devices.json
COOKIE = "deckpc"
TICKET_S = 60
KEEP_S = 400 * 24 * 3600         # länger bewahrt Chrome kein Cookie auf
LINKS = ("maps", "browser")      # öffnen einen normalen Browser-Tab
NOT_HERE = ("/touchpad/",)
STANDARD = [{"id": "panel", "title": "Panel", "type": "web", "path": "/"},
            {"id": "pcstats", "title": "PC-Werte", "type": "web", "path": "/stats/"}]
ALLOWED = {"ping", "panel", "stats_sub", "stats_unsub", "callouts", "callouts_set", "sc_sub", "sc_unsub", "sc_map", "sc_map_on",
           "sc_stick_forget", "web_bookmark", "web_clear", "media", "volume", "mute", "app_volume", "app_mute", "output"}

CTL = ("ping", "state")          # mehr sendet web/pc/ über /ctl nicht


def allowed(msg):
    """Was der Hub vom gamingPC annimmt: Anzeige, Spielwahl, Spiel-Ansicht ohne Makros und Ton."""
    t = msg.get("t")
    if not isinstance(t, str):
        return False
    return t in ALLOWED or t.startswith("view_") or t.startswith("keep_") and not t.startswith("keep_macro")


def tablets(bridge):
    """Verbundene Launcher ohne das Fenster am PC."""
    return [ws for ws in bridge.ctl_clients if bridge.ctl_device.get(ws) != DEV]


def tiles(all_tiles):
    """Kacheln, die am PC Sinn haben: Seiten des Hubs, Karten und Web. Apps, Touchpad und Dienste auf anderen Ports fehlen."""
    out = [t for t in all_tiles if t.get("type") in LINKS or t.get("type") == "web" and "port" not in t
           and str(t.get("path", "")).startswith("/") and t["path"] not in NOT_HERE]
    return out if any(t["type"] == "web" for t in out) else STANDARD + out


class PcView:
    def __init__(self, secret):
        self.value = hmac.new(secret.encode(), b"pc-view", hashlib.sha256).hexdigest()
        self.tickets = {}        # Einmal-Schlüssel -> gültig bis

    def ticket(self):
        now = time.monotonic()
        self.tickets = {k: t for k, t in self.tickets.items() if t > now}
        k = secrets.token_urlsafe(24)
        self.tickets[k] = now + TICKET_S
        return k

    def redeem(self, k):
        return self.tickets.pop(k, 0) > time.monotonic()

    def valid(self, value):
        return hmac.compare_digest(value.encode(), self.value.encode())

    def cookies(self):
        rest = f"; Path=/; Max-Age={KEEP_S}; HttpOnly; SameSite=Strict"
        return [f"{COOKIE}={self.value}{rest}", f"deckdev={DEV}{rest}"]


def browser():
    """Chrome, sonst Edge (gehört zu Windows), oder None."""
    import winreg                # nur Windows; die Tests laufen auch woanders
    for exe, folder in (("chrome.exe", r"Google\Chrome\Application"), ("msedge.exe", r"Microsoft\Edge\Application")):
        for root in (winreg.HKEY_CURRENT_USER, winreg.HKEY_LOCAL_MACHINE):
            try:
                path = winreg.QueryValue(root, rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}").strip('"')
            except OSError:
                continue
            if os.path.isfile(path):
                return path
        for base in ("ProgramFiles", "ProgramFiles(x86)", "LocalAppData"):
            path = os.path.join(os.environ.get(base, ""), folder, exe)
            if os.path.isabs(path) and os.path.isfile(path):
                return path
    return None


def open_window(url):
    """Fenster ohne Adresszeile. False, wenn es weder Chrome noch Edge gibt. Die Adresse enthält den Schlüssel: nie ins Log."""
    exe = browser()
    if not exe:
        return False
    subprocess.Popen([exe, f"--app={url}", "--window-size=1200,760"], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, close_fds=True)
    log.info("Übersicht am PC geöffnet (%s)", os.path.basename(exe))
    return True
