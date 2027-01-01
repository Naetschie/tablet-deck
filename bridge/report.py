"""„Problem melden“: packt Logs und ein paar Angaben zum PC, zeigt sie vorher am Gerät und schickt sie an den Betreiber des Koop-Servers.

Ab Werk aus (config.json "report", ⚙ Einstellungen). Die Seite zeigt den fertigen, bereinigten Text, gesendet wird genau dieser. Von selbst geht nur
etwas hinaus, wenn der Nutzer auch "report_crash" einschaltet: nach einem Absturz dieselben Logs, ohne Bild und Kisten, höchstens einmal am Tag. Ohne Server oder Anmeldung liegt dasselbe Paket als ZIP im Ordner meldungen/.
Clean ersetzt, was Personen oder das Heimnetz verrät, durch Platzhalter mit Nummer: Gleiches bleibt so im Log als Gleiches erkennbar.
Namen aus dem Spiel (Figur, Kisten) bleiben stehen: Ohne sie ließe sich ein Lesefehler nicht nachvollziehen, die Vorschau sagt das dazu."""
import asyncio
import base64
import bisect
import io
import ipaddress
import json
import logging
import os
import platform
import re
import secrets
import time
import zipfile
from pathlib import Path

from . import i18n

log = logging.getLogger("bridge")
LOGS = (("bridge.log", 200_000), ("supervise.log", 40_000))      # Name, so viele Bytes vom Ende
MAX_TEXT = 2000                 # Zeichen, die der Nutzer dazuschreiben kann
MAX_ZIP = 1_600_000             # der Server nimmt 80 Teile
PART = 21_000                   # Bytes je Nachricht, als Base64 unter seinen 32 KB
MAX_DRAFTS = 4
KEEP_S = 1800                   # so lange gilt eine Vorschau
LATE_S = 600                    # so lange wartet eine Antwort, bis eine Seite des Geräts sie bestätigt
PIC_WIDTH = 1600
CRASH = re.compile(r"(?m)^(\d{4}-\d\d-\d\d \d\d:\d\d:\d\d) Bridge beendet mit Code (-?\d+)")       # schreibt der Wächter (supervise.py)
STAMP = "%Y-%m-%d %H:%M:%S"
CRASH_WAIT_S = 60               # erst dann sind die Geräte verbunden, deren Namen zu ersetzen sind

IPV4 = re.compile(r"(?<![\d.])(?:\d{1,3}\.){3}\d{1,3}(?![\d.]*\d)")
IPV6 = re.compile(r"(?<![\w:])[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){2,7}(?:%\w+)?(?![\w:])")
MAC = re.compile(r"(?<![\w:-])(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}(?![\w:-])")
MAIL = re.compile(r"(?<![\w.+-])[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HOME = re.compile(r"(?i)([a-z]:[\\/]+Users[\\/]+)([^\\/\"'<>|:*?\r\n]+(?:'[^\\/\"'<>|:*?\r\n]+(?=[\\/]))*)")       # O'Brien: Apostroph nur, wenn der Pfad weitergeht
CLOUD = re.compile(r"(?i)(OneDrive - )([^\\/\"'<>|:*?\r\n]+)")                           # Name der Firma oder Schule
SHARE = re.compile(r"(?m)((?:^|(?<=[\s\"'(=„]))\\\\(?:\\\\)?)([\w.-]+)(?=\\)")                # \\rechner\ordner, auch mit verdoppelten Strichen
PAGE = re.compile(r"(Webseite ans Tablet: )(\S+)")
STEAM = re.compile(r"(?<!\d)7656119\d{10}(?!\d)|(?<=userdata[\\/])\d+|(?<=userdata\\\\)\d+")
URL = re.compile(r"(?i)\b((?:https?|wss?)://)([^\s/\"'<>)]+)([^\s\"'<>)]*)")
HOST = re.compile(r"(?i)(?<![\w.@-])(?:[a-z0-9_-]+\.)+(?:de|com|net|org|io|gg|tv|me|eu|at|ch|uk|nl|fr|it|pl|us|xyz|info|dev|app|cloud|online|local|lan|box|home|internal)(?![\w.-]*\w)")
SERIAL = re.compile(r"(?:Tablet|Gerät|Hauptgerät:) ((?=\w*\d)[A-Za-z0-9]{6,}|[A-Z0-9]{6,})(?!\w)")
CODE = re.compile(r"(?<!\w)(?=[A-Z]*\d)(?=\d*[A-Z])[A-Z0-9]{10,}(?!\w)")               # Seriennummern ohne „Tablet“ davor
TOKEN = re.compile(r"(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[A-Za-z0-9_]{24,}[\w-]*|(?<![\w-])sk-[\w-]{16,}")
DASHED = re.compile(r"(?<![\w-])[\w-]{24,}")    # Schlüssel mit Bindestrich, siehe random()
WORD = re.compile(r"[A-Z]?[a-z]+(?:[A-Z][a-z]+)*\d{0,4}|[A-Z]+\d{0,4}|\d{0,8}")
SOUND = re.compile(r"(Audio-Ausgabe zurück auf |Ausgabegerät )(.+?)( \(statt .*| wechseln| nicht wählbar|$)", re.M)
LOST = re.compile(r"(Audio-Ausgabe ')([^\r\n]{1,200}?)(' nicht gefunden, bleibe bei )([^\r\n]+)")
SOURCE = re.compile(r'(?m)^  File "[^"\r\n]*", line \d+[^\r\n]*\n( {4}.*)$')       # Quellzeile in einem Traceback: „log.info(“ ist keine Adresse
OPEN = {"127.0.0.1", "0.0.0.0", "::1", "::"}
PLAIN = {"tablet", "gamingpc", "handy", "bridge", "hub", "user", "admin", "pc"}       # als Name so häufig, dass Ersetzen nur den Text zerstört


def random(m):
    """Zufällig oder ein Name („Stanton-Microtech-NewBabbage-2“)? In einem Namen ist jedes Stück ein Wort oder eine kurze Zahl."""
    return m[0] if all(WORD.fullmatch(w) for w in re.split("[-_]", m[0])) else "<Schlüssel>"


class Clean:
    def __init__(self, names=(), devices=()):
        self.seen = {}
        self.names = [(n, "Name") for n in names] + [(d, "Gerät") for d in devices]

    def put(self, kind, value):
        """Platzhalter, für denselben Wert immer derselbe."""
        known = self.seen.setdefault(kind, {})
        return f"<{kind} {known.setdefault(value.lower(), len(known) + 1)}>"

    def ip(self, m):
        try:
            a = ipaddress.ip_address(m[0].partition("%")[0])
        except ValueError:
            return m[0]                         # Uhrzeit, Versionsnummer
        if a.version == 6 and len(re.findall(r"\w", m[0])) < 4:        # „x[::2]“
            return m[0]
        return m[0] if str(a) in OPEN else self.put("IP", str(a))

    def url(self, m):
        host = m[2].rpartition("@")[2]
        if re.fullmatch(r"(localhost|127\.0\.0\.1|\[::1\])(:\d+)?", host):
            return m[1] + host + m[3].partition("?")[0]
        return m[1] + self.put("Adresse", host)                      # der Pfad kann mehr verraten als der Name

    def __call__(self, text):
        for m in HOME.finditer(text):
            self.names.append((m[2], "Name"))
        for m in SERIAL.finditer(text):
            self.names.append((m[1], "Seriennummer"))
        text = HOME.sub(lambda m: m[1] + self.put("Name", m[2]), text)
        text = SOUND.sub(lambda m: m[1] + "<Ausgabe>" + ("" if m[3].startswith(" (statt") else m[3]), text)
        text = LOST.sub(r"\1<Ausgabe>\3<Ausgabe>", text)
        text = CLOUD.sub(lambda m: m[1] + self.put("Name", m[2]), text)
        text = SHARE.sub(lambda m: m[1] + self.put("Adresse", m[2]), text)
        text = PAGE.sub(lambda m: m[1] + self.put("Adresse", m[2]), text)
        text = STEAM.sub(lambda m: self.put("Steam-Konto", m[0]), text)
        text = MAIL.sub(lambda m: self.put("Mail", m[0]), text)
        text = URL.sub(self.url, text)
        text = MAC.sub(lambda m: self.put("MAC", m[0]), text)
        text = IPV6.sub(self.ip, IPV4.sub(self.ip, text))              # so herum, sonst bleibt von ::ffff:192.168.7.5 die Hälfte
        for name, kind in sorted(set(self.names), key=lambda n: -len(n[0])):
            if len(name) >= 3 and name.lower() not in PLAIN:
                text = re.sub(rf"(?<![^\W_]){re.escape(name)}(?![^\W_])", lambda m, k=kind: self.put(k, m[0]), text, flags=re.I)
        code = [m.span(1) for m in SOURCE.finditer(text)]
        inside = lambda i: (n := bisect.bisect(code, (i, len(text)))) and i < code[n - 1][1]       # noqa: E731
        text = HOST.sub(lambda m: m[0] if inside(m.start()) else self.put("Adresse", m[0]), text)
        text = CODE.sub(lambda m: self.put("Seriennummer", m[0]), text)
        return DASHED.sub(random, TOKEN.sub("<Schlüssel>", text))


def tail(path, size):
    """Ende einer Datei ab einer ganzen Zeile; ist sie frisch gewechselt, gehört das Ende der vorigen davor."""
    out = b""
    for p in (path, path.with_name(path.name + ".1")):
        try:
            with open(p, "rb") as f:
                n = f.seek(0, 2)
                f.seek(max(0, n - (size - len(out))))
                part = f.read()
                if f.tell() > size - len(out):
                    part = part.partition(b"\n")[2]
        except OSError:
            continue
        out = part + out
        if len(out) >= size * 0.9:
            break
    return out.decode("utf-8", "replace").replace("\r\n", "\n")


def version(root):
    try:
        found = re.search(r"^## (\d\S*)", (Path(root) / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    except OSError:
        found = None
    return found[1] if found else "?"


def screen():
    try:
        import ctypes
        u = ctypes.WinDLL("user32")
        u.SetThreadDpiAwarenessContext.restype, u.SetThreadDpiAwarenessContext.argtypes = ctypes.c_void_p, [ctypes.c_void_p]
        old = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))      # echte Pixel, nur für diesen Thread
        try:
            return f"{u.GetSystemMetrics(0)}x{u.GetSystemMetrics(1)}, {u.GetSystemMetrics(80)} Bildschirme"
        finally:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))
    except (OSError, AttributeError):
        return "?"


def picture(is_game):
    """JPEG vom Spiel, aber nur, wenn es vorn ist: Sonst wäre anderes vom Bildschirm mit drauf. -> (Bytes, Größe) oder None"""
    from PIL import ImageGrab
    from .mapfollow import foreground
    win = foreground()
    if not win or not is_game(win[0]):
        return None
    img = ImageGrab.grab(win[1], all_screens=True).convert("RGB")
    now = foreground()
    if not now or now != win:                   # währenddessen hat jemand das Fenster gewechselt
        return None
    size = f"{img.width}x{img.height}"
    img.thumbnail((PIC_WIDTH, PIC_WIDTH))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=75)
    return out.getvalue(), size


class Reports:
    def __init__(self, root, cfg, save, koop, store=None, wait=time.monotonic):
        self.root, self.cfg, self.save, self.koop, self.clock = Path(root), cfg, save, koop, wait
        self.store = Path(store) if store else self.root / "gemerkt"
        self.drafts = {}                        # Nummer -> (wann, {Dateiname: Bytes}, Bild oder None)
        self.jobs = set()
        self.running, self.done = set(), {}     # wird gerade gesendet; Nummer -> Antwort (die Seite fragt nach einem Abriss noch einmal)
        self.late = {}                          # (Gerät, Nummer) -> (wann, Antwort), noch von keiner Seite bestätigt

    @property
    def on(self):
        return self.cfg.get("report") is True

    def switch(self, on):
        if not isinstance(on, bool):
            raise ValueError("Unbekannter Befehl")
        self.save("report", on or None)
        if not on:
            self.drafts.clear()

    @property
    def crash(self):
        """Abstürze von selbst melden? -> {"after": ab wann sie zählen, "sent": wann zuletzt gemeldet} oder None"""
        c = self.cfg.get("report_crash")
        return c if isinstance(c, dict) and all(isinstance(c.get(k), str) for k in ("after", "sent")) else None

    def switch_crash(self, on):
        if not isinstance(on, bool):
            raise ValueError("Unbekannter Befehl")
        if on != bool(self.crash):
            self.save("report_crash", {"after": time.strftime(STAMP), "sent": ""} if on else None)       # was früher war, bleibt hier

    def crashed(self):
        """Neuester Absturz, der noch zu melden ist -> (wann, Code) oder None"""
        c, now = self.crash, time.time()
        found = [f for f in CRASH.findall(tail(self.root / "supervise.log", LOGS[1][1])) if f[1] != "-75"] if c else []      # -75: ein anderes Programm hatte den Port
        return found[-1] if found and found[-1][0] > c["after"] and c["sent"] <= time.strftime(STAMP, time.localtime(now - 86400)) else None

    async def watch_crash(self, devices):
        """Einmal nach jedem Start. Ohne Koop-Server wartet die Meldung, bis er da ist."""
        await asyncio.sleep(CRASH_WAIT_S)
        armed = self.crash                      # schaltet er aus oder neu ein, gilt dieser Absturz nicht mehr
        found = await asyncio.to_thread(self.crashed)
        if not found:
            return
        files, _ = await asyncio.to_thread(self.collect, "", devices(), {}, None, False)
        data = await asyncio.to_thread(self.pack, files, f"Automatisch nach einem Absturz: {found[0]}, Code {found[1]}", None)
        while self.crash == armed:
            if self.koop.account:
                armed = {**armed, "sent": time.strftime(STAMP)}
                self.save("report_crash", armed)                    # schon vor dem Versuch: Geht nur die Antwort verloren, käme er sonst bei jedem Start noch einmal
                try:
                    number = await self.upload(data, lambda: self.crash == armed)
                except ValueError as e:         # auch Refused. Morgen noch einmal
                    return log.warning("Absturz melden: nicht angekommen (%s)", e)
                log.info("Absturz gemeldet: Nummer %s", number)
                if self.crash == armed:
                    self.save("report_crash", {**armed, "after": found[0]})
                return
            await asyncio.sleep(CRASH_WAIT_S)

    def names(self):
        """Wie der Nutzer und sein PC heißen."""
        e = os.environ
        return {n for n in (e.get("USERNAME"), e.get("COMPUTERNAME"), e.get("USERDOMAIN"), Path(e.get("USERPROFILE") or "x").name) if n}

    def collect(self, game, devices, info, is_game, look=True):
        """Läuft in einem Thread -> ({Dateiname: Text}, Bild oder None)"""
        clean = Clean(self.names(), devices)
        shot = None
        try:
            shot = picture(is_game) if look else None
        except Exception as e:                  # noqa: BLE001 - ohne Bild geht es auch
            log.warning("Problem melden: kein Bild vom Spiel (%s)", e.__class__.__name__)
        about = {"Version": version(self.root), "Windows": platform.version(), "Python": platform.python_version(), "Bildschirm": screen(),
                 "Spiel": game, "Spielfenster": shot[1] if shot else "nicht vorn", "Sprache": i18n.lang(), "Zeit": time.strftime("%Y-%m-%d %H:%M"), **info}
        files = {"angaben.txt": "\n".join(f"{k}: {v}" for k, v in about.items())}
        for name, size in LOGS:
            files[name] = tail(self.root / name, size)
        if re.fullmatch(r"[\w-]+", game):
            try:
                files["kisten.json"] = (self.store / game / "kisten.json").read_text(encoding="utf-8")
            except (OSError, ValueError):
                pass
        return {n: clean(t) for n, t in files.items() if t}, shot and shot[0]

    async def prepare(self, game, devices, info, is_game):
        """-> Vorschau für die Seite"""
        files, shot = await asyncio.to_thread(self.collect, game, devices, info, is_game)
        now = self.clock()
        self.drafts = dict(list({n: d for n, d in self.drafts.items() if now - d[0] < KEEP_S}.items())[1 - MAX_DRAFTS:])
        self.drafts[n := secrets.token_hex(4)] = now, files, shot
        return {"t": "report", "id": n, "files": [{"name": k, "text": v} for k, v in files.items()], "server": bool(self.koop.account),
                "picture": base64.b64encode(shot).decode() if shot else None}

    async def send(self, n, text, with_picture):
        """Schickt genau das Gezeigte -> Antwort für die Seite. None: läuft schon, die Antwort kommt von dort"""
        if isinstance(n, str) and n in self.done:
            return self.done[n]
        if isinstance(n, str) and n in self.running:
            return None
        draft = self.drafts.pop(n, None) if isinstance(n, str) else None
        if not draft and (name := await asyncio.to_thread(self.left, n)):          # der Hub wurde beim Senden neu gestartet
            return {"t": "report_done", "file": f"meldungen\\{name}", "msg": "Ob die Meldung angekommen ist, ist unklar."}
        if not draft or not self.on or self.clock() - draft[0] >= KEEP_S:
            return {"t": "report_done", "why": "old"}
        self.running.add(n)
        try:
            out = await self.deliver(n, draft, text[:MAX_TEXT] if isinstance(text, str) else "", with_picture is True)
        except BaseException:
            self.drafts[n] = draft
            raise
        finally:
            self.running.discard(n)
        if out.get("why") == "disk":
            self.drafts[n] = draft              # noch einmal versuchen
        else:
            self.done = dict([*self.done.items(), (n, out)][-MAX_DRAFTS:])
        return out

    async def deliver(self, n, draft, text, with_picture):
        """Erst als ZIP speichern, dann senden: Bricht etwas ab oder startet der Hub neu, ist nichts verloren. Kommt es an, verschwindet die ZIP."""
        data, why, name = await asyncio.to_thread(self.pack, draft[1], text, draft[2] if with_picture else None), None, None
        try:
            name = await asyncio.to_thread(self.write, data, n)
        except OSError as e:
            log.error("Problem melden: ZIP nicht gespeichert (%s)", e.__class__.__name__)
        if self.koop.account:
            try:
                log.info("Problem gemeldet: Nummer %s", number := await self.upload(data))
                if name:
                    await asyncio.to_thread(self.unwrite, name)
                return {"t": "report_done", "number": number}
            except ValueError as e:             # auch Refused. Nichts geht verloren, die Datei gibt es trotzdem
                why = str(e)
                log.warning("Problem melden: nicht angekommen (%s)", why)
        return {"t": "report_done", "file": f"meldungen\\{name}", "msg": why} if name else {"t": "report_done", "why": "disk"}

    def left(self, n):
        """ZIP einer Meldung, deren Ausgang niemand mehr kennt -> Dateiname oder None"""
        if not isinstance(n, str) or not re.fullmatch(r"[0-9a-f]{8}", n):
            return None
        return next((f.name for f in (self.root / "meldungen").glob(f"meldung-*-{n}.zip")), None)

    def keep(self, dev, out):
        """Antwort aufheben, bis eine Seite des Geräts sie bestätigt: Auf einer halb abgerissenen Verbindung geht sie ohne Fehler verloren."""
        now = self.clock()
        self.late = {d: v for d, v in self.late.items() if now - v[0] < LATE_S}
        self.late[dev, out.get("id")] = now, out

    def waiting(self, dev):
        return [out for (d, _), (at, out) in self.late.items() if d == dev and self.clock() - at < LATE_S]

    def seen(self, dev, n):
        if n is None or isinstance(n, str):
            self.late.pop((dev, n), None)

    @staticmethod
    def pack(files, text, shot):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("nachricht.txt", text)
            for name, t in files.items():
                z.writestr(name, t)
            if shot:
                z.writestr("bild.jpg", shot, zipfile.ZIP_STORED)
        return out.getvalue()

    async def upload(self, data, wanted=lambda: True):
        if len(data) > MAX_ZIP:
            raise ValueError("Die Meldung ist zu groß")
        number, parts = None, [data[i:i + PART] for i in range(0, len(data), PART)]
        for i, part in enumerate(parts):
            if not wanted():
                raise ValueError("Abgebrochen")
            got = await self.koop.ask("report", n=i, last=i == len(parts) - 1, data=base64.b64encode(part).decode(), **({"report": number} if i else {}))
            number = got.get("report")
            if type(number) is not int:
                raise ValueError("Der Koop-Server antwortet nicht")
        return number

    def write(self, data, n):
        folder = self.root / "meldungen"
        folder.mkdir(exist_ok=True)
        name = time.strftime(f"meldung-%Y-%m-%d-%H%M%S-{n}.zip")
        (folder / name).write_bytes(data)
        return name

    def unwrite(self, name):
        """Ist angekommen. Den Ordner auch, wenn sonst nichts darin liegt."""
        try:
            (self.root / "meldungen" / name).unlink()
            (self.root / "meldungen").rmdir()
        except OSError:
            pass
