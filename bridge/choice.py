"""Spielwahl am Tablet: „Spiel wählen“ in der Spiel-Ansicht, im Cockpit und bei den Tasten-Panels.

Die Wahl gilt je Gerät (Keep.views) und bis das nächste Spiel startet. Läuft ein anderes Spiel, ist sie nur zum Ansehen:
nichts einlesen, keine Tasten. Ein Programm, das der Hub nicht als Spiel erkennt, lässt sich hier einem Spiel zuordnen
(config.json game_exes, {"programm.exe": "spiel-id"}).
"""
import asyncio
import json
import logging
import os

from . import library, pcview
from .mapfollow import foreground
from .profiles import EXE, ID

log = logging.getLogger("wahl")
MAX_EXES = 50
# Steht so etwas vorn, ist es kein unbekanntes Spiel (dazu alles aus dem Windows-Ordner)
NO_GAME = {"chrome.exe", "msedge.exe", "firefox.exe", "opera.exe", "brave.exe", "vivaldi.exe", "discord.exe", "spotify.exe", "teams.exe",
           "ms-teams.exe", "whatsapp.exe", "whatsapp.root.exe", "telegram.exe", "code.exe", "windowsterminal.exe", "pwsh.exe", "python.exe",
           "pythonw.exe", "obs64.exe", "claude.exe", "outlook.exe", "winword.exe", "excel.exe", "vlc.exe", "notepad++.exe"}


def valid_exes(data):
    """Zuordnungen aus config.json, Unbrauchbares fällt weg."""
    return {e.lower(): g for e, g in data.items() if isinstance(g, str) and ID.fullmatch(g) and EXE.fullmatch(e)} if isinstance(data, dict) else {}


def candidate(path):
    """Programmname, wenn das ein Spiel sein könnte, sonst None."""
    exe, windows = os.path.basename(path).lower(), os.path.normcase(os.environ.get("SystemRoot", r"C:\Windows")) + os.sep
    if exe in NO_GAME or not EXE.fullmatch(exe) or library.is_helper(path) or os.path.normcase(path).startswith(windows):
        return None
    return exe


class Choice:
    def __init__(self, bridge, front=foreground):
        self.bridge, self.front = bridge, front
        self.offered = set()                     # nur diese Programme darf ein Tablet zuordnen
        self.load()

    def load(self):
        self.bridge.profiles.own_exes = valid_exes(self.bridge.cfg.get("game_exes"))

    async def program(self):
        """Programm vorn am PC, das der Hub nicht als Spiel erkennt, oder None."""
        if self.bridge.game:
            return None
        try:
            win = await asyncio.get_running_loop().run_in_executor(None, self.front)
        except Exception as e:  # noqa: BLE001 - z. B. Bildschirm gesperrt
            log.info("Fenster vorn nicht lesbar: %s", e.__class__.__name__)
            return None
        exe = candidate(win[0]) if win else None
        if not exe or self.bridge.profiles.detect({exe}) or self.bridge.profiles.match_library([win[0]]):
            return None                          # eben gestartet: Die Spielerkennung meldet es gleich selbst
        self.offered.add(exe)
        return exe

    async def listing(self, ws):
        """Spiele zur Auswahl: die mit Tasten-Panels, dazu für die Spiel-Ansicht die mit Gespeichertem und die übrigen installierten."""
        b, p = self.bridge, self.bridge.profiles
        full, keys, saved, more = b.game_view(ws), [], [], []
        on_pc = b.device_of(ws) == pcview.DEV
        for gid in p.game_ids():
            s = p.summary(gid)
            e = {"id": gid, "name": s["name"], "cover": s["cover"], **({} if p.game(gid) else {"bare": True})}      # bare: nicht eingetragen, also nicht zu erkennen
            if s["panels"] and not on_pc:        # am PC gibt es keine Tasten
                keys.append(e)
                if gid == "star-citizen":        # hat nur sein Cockpit, keine Spiel-Ansicht
                    continue
            if full and (b.keep.store / gid).is_dir():
                saved.append(e)
            elif full and (p.is_installed(gid) or on_pc and s["panels"]):      # sonst fehlte es am PC ganz
                more.append(e)
        for part in (keys, saved, more):
            part.sort(key=lambda e: e["name"].casefold())
        own = [{"exe": x, "name": p.summary(g)["name"]} for x, g in sorted(p.own_exes.items())]
        return {"t": "view_list", "now": b.keep.gid(b.device_of(ws)), "running": b.game, "keys": keys, "saved": saved, "more": more, "pc": on_pc,
                "program": await self.program() if full else None, "own": own if full else []}

    async def on_message(self, ws, msg):
        b, t, gid, exe = self.bridge, msg["t"], msg.get("game"), msg.get("exe")
        known = isinstance(gid, str) and b.profiles.known(gid)
        if t == "view_list":
            await ws.send(json.dumps(await self.listing(ws)))
        elif t == "view_set" and (gid is None or known and (b.game_view(ws) or b.profiles.summary(gid)["panels"])):
            await self.show(b.device_of(ws), gid)
        elif not b.game_view(ws):
            return
        elif t == "view_assign" and known and b.profiles.game(gid) and isinstance(exe, str) and exe in self.offered:
            self.assign(exe, gid)
            await ws.send(json.dumps(await self.listing(ws)))
        elif t == "view_unassign" and isinstance(exe, str) and exe in b.profiles.own_exes:
            self.assign(exe, None)
            await ws.send(json.dumps(await self.listing(ws)))

    def assign(self, exe, gid):
        """Programm einem Spiel zuordnen (None: Zuordnung lösen). Die Spielerkennung nimmt es beim nächsten Durchlauf."""
        exes = {e: g for e, g in self.bridge.profiles.own_exes.items() if e != exe}
        if gid:
            exes = dict(list(exes.items())[-(MAX_EXES - 1):], **{exe: gid})
        try:
            self.bridge.dashboards.save_setting("game_exes", exes or None)
        except (ValueError, OSError) as e:       # config.json kaputt oder gesperrt: Die Liste zeigt weiter den alten Stand
            log.warning("Zuordnung nicht gespeichert: %s", e.__class__.__name__)
            return
        self.load()
        log.info("Programm %s: %s", exe, f"gehört zu {gid}" if gid else "Zuordnung gelöst")

    async def show(self, dev, gid):
        """Alle Seiten dieses Geräts auf das gewählte Spiel (None: wieder das laufende bzw. zuletzt gespielte)."""
        b = self.bridge
        if gid is None or gid == b.game:         # das laufende Spiel braucht keine Wahl
            b.keep.views.pop(dev, None)
        else:
            b.keep.views[dev] = gid
        for ws in [w for w in list(b.clients) if b.device_of(w) == dev]:
            try:
                await ws.send(json.dumps(dict(b.hello_msg(ws), t="view")))
            except Exception:  # noqa: BLE001 - gerade getrennt
                pass
        await b.keep.send_pins()
