"""Architekturbilder, je Sprache in docs/bilder/ (Deutsch) und docs/bilder/en/: architektur.svg (Überblick, README) und
architektur-detail.svg (Prozesse, Ports, Module), koop.svg (Mit Freunden teilen).

    python scripts/architecture.py

Eine Quelle für beide Sprachen: Texte stehen als (deutsch, englisch). Passt ein Text nicht in seinen Kasten, bricht das
Skript ab (gemessen mit Inter plus Reserve, GitHub nimmt die Systemschrift).
"""
from html import escape
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "bilder"
BG, FRAME, HUB, BOX, LINE, TX, DIM, AC = "#0E1114", "#161A1F", "#1A2733", "#1E242B", "#3A4654", "#E8ECF0", "#9AA6B2", "#4FB3FF"
W, TOP, ROW, PITCH = 1100, 104, 80, 100
TAB, HUBX, RIGHT = (34, 276), (456, 700), (846, 1064)      # Spalten: links, rechts
SPARE = 1.06


def y(row):
    return TOP + row * PITCH


class Svg:
    def __init__(self, lang):
        self.lang, self.out = lang, []

    def t(self, text):
        return text if isinstance(text, str) else text[self.lang]

    def text(self, x, yy, text, size=14, weight=400, color=DIM, anchor="start", room=None):
        text = self.t(text)
        f = ImageFont.truetype(str(ROOT / "web" / "lib" / "fonts" / "inter-latin-var.woff2"), size)
        f.set_variation_by_axes([weight])
        if room and f.getlength(text) * SPARE > room:
            raise SystemExit(f"zu breit ({f.getlength(text) * SPARE:.0f} > {room}): {text}")
        self.out.append(f'<text x="{x}" y="{yy}" font-size="{size}" font-weight="{weight}" fill="{color}" text-anchor="{anchor}">{escape(text)}</text>')

    def mono(self, x, yy, text, room, size=12):
        """Dateinamen; feste Breite je Zeichen, deshalb gerechnet statt gemessen."""
        if len(text) * size * .605 > room:
            raise SystemExit(f"zu breit ({len(text) * size * .605:.0f} > {room}): {text}")
        self.out.append(f'<text x="{x}" y="{yy}" font-size="{size}" fill="{AC}" font-family="ui-monospace, Consolas, Menlo, monospace">{escape(text)}</text>')

    def part(self, x0, y0, x1, y1, title, files, *lines, dash=False):
        """Kasten im Detailbild: Überschrift, Dateien, Zeilen."""
        self.rect(x0, y0, x1, y1, dash=dash)
        room, yy = x1 - x0 - 22, y0 + 23
        self.text(x0 + 12, yy, title, 15, 650, TX, room=room)
        if files:
            yy += 18
            self.mono(x0 + 12, yy, files, room)
        for line in lines:
            yy += 18
            self.text(x0 + 12, yy, line, 13, room=room)
        if yy + 9 > y1:
            raise SystemExit(f"zu hoch: {self.t(title)}")

    def line(self, x0, y0, x1, y1, both=False, main=False):
        c, w, m = (AC, 2.5, "m") if main else (DIM, 1.5, "a")
        self.out.append(f'<line x1="{x0}" y1="{y0}" x2="{x1}" y2="{y1}" stroke="{c}" stroke-width="{w}" marker-end="url(#{m})"'
                        + (f' marker-start="url(#{m})"' if both else "") + "/>")

    def done(self, width, height, label):
        marker = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="{n}" markerHeight="{n}" orient="auto-start-reverse">'
                         f'<path d="M0 0L10 5L0 10Z" fill="{c}"/></marker>' for i, c, n in (("a", DIM, 7), ("m", AC, 5.5)))
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" width="{width}" height="{height}" role="img" '
                f'aria-label="{escape(self.t(label))}" font-family="Inter, \'Segoe UI\', Roboto, \'Helvetica Neue\', Arial, sans-serif">\n'
                f'<defs>{marker}</defs>\n<rect width="{width}" height="{height}" rx="16" fill="{BG}"/>\n' + "\n".join(self.out) + "\n</svg>\n")

    def rect(self, x0, y0, x1, y1, fill=BOX, stroke=LINE, dash=False, r=10):
        self.out.append(f'<rect x="{x0}" y="{y0}" width="{x1 - x0}" height="{y1 - y0}" rx="{r}" fill="{fill}" stroke="{stroke}"'
                        + (' stroke-dasharray="5 4"' if dash else "") + "/>")

    def box(self, col, y0, y1, title, *lines, dash=False):
        """Kasten mit Überschrift und Zeilen, senkrecht mittig."""
        self.rect(col[0], y0, col[1], y1, dash=dash)
        yy = (y0 + y1) / 2 - 19 * len(lines) / 2 + 6
        self.text(col[0] + 14, yy, title, 16, 650, TX, room=col[1] - col[0] - 24)
        for i, line in enumerate(lines):
            self.text(col[0] + 14, yy + 20 + 19 * i, line, room=col[1] - col[0] - 24)

    def arrow(self, x0, x1, yy, over, under=None, both=False, main=False):
        """Pfeil von x0 nach x1 mit Beschriftung darüber und darunter."""
        c, s, m = (AC, 2.5, "m") if main else (DIM, 1.5, "a")
        a, b = (x0 + 5, x1 - 5) if x1 > x0 else (x0 - 5, x1 + 5)
        self.out.append(f'<line x1="{a}" y1="{yy}" x2="{b}" y2="{yy}" stroke="{c}" stroke-width="{s}" marker-end="url(#{m})"'
                        + (f' marker-start="url(#{m})"' if both else "") + "/>")
        mid, room = (x0 + x1) / 2, abs(x1 - x0) - 6
        self.text(mid, yy - 9, over, 13, 600 if main else 500, TX, "middle", room)
        if under:
            self.text(mid, yy + 19, under, 13, 400, DIM, "middle", room)


def draw(lang):
    s = Svg(lang)
    bottom = y(8) + ROW + 20
    height = bottom + 20
    # Rahmen: Tablet; PC mit Aussparung oben rechts (Internet und Koop-Server liegen außerhalb)
    s.rect(14, 20, 296, bottom, FRAME, r=14)
    s.out.append(f'<path d="M450 20H716a14 14 0 0 1 14 14V{y(2) - 26}a14 14 0 0 0 14 14H1072a14 14 0 0 1 14 14V{bottom - 14}a14 14 0 0 1 -14 14H450'
                 f'a14 14 0 0 1 -14 -14V34a14 14 0 0 1 14 -14Z" fill="{FRAME}" stroke="{LINE}"/>')
    s.text(34, 50, ("Tablet oder Handy", "Tablet or phone"), 18, 700, TX, room=250)
    s.text(34, 74, ("Launcher-App „Tablet Deck“", "Launcher app “Tablet Deck”"), 14, 500, AC, room=250)
    s.text(456, 50, ("Windows-PC", "Windows PC"), 18, 700, TX, room=250)
    s.text(366, 44, "USB: adb reverse", 13, 600, TX, "middle", 134)
    s.text(366, 63, ("WLAN: TLS, 8767", "Wi-Fi: TLS, 8767"), 13, 400, DIM, "middle", 134)
    # Hub = ein Prozess, sieben Aufgaben
    s.rect(446, 60, 710, y(6) + ROW + 10, HUB, AC, r=12)
    s.text(456, 86, ("Hub (python -m bridge)", "Hub (python -m bridge)"), 14, 600, AC, room=244)

    s.box(TAB, y(0), y(0) + ROW, ("Web und Karten", "Web and maps"), ("fremde Webseiten,", "third-party websites,"), ("getrennt vom Hub", "kept apart from the hub"))
    s.box(TAB, y(1), y(5) + ROW, ("Seiten vom Hub", "Pages from the hub"), ("Spiel-Ansicht: Karte, Quests,", "Game view: map, quests,"),
          ("Rezepte, Kisten, Notizen", "recipes, chests, notes"), ("Tasten-Panels für Spiele", "Key panels for games"), "Cockpit Live (Star Citizen)", "Touchpad",
          ("PC-Werte", "PC stats"), ("Ton: Lautstärke, Mixer", "Sound: volume, mixer"))
    s.box(TAB, y(6), y(6) + ROW, ("Leiste mit Kacheln", "Bar with tiles"), ("wechselt die Ansicht,", "switches the view,"), ("wählt USB oder WLAN", "picks USB or Wi-Fi"))
    s.box(TAB, y(7), y(7) + ROW, ("Kamera", "Camera"), ("optional, nur nach Tipp", "optional, only after a tap"), dash=True)
    s.box(TAB, y(8), y(8) + ROW, "spacedesk", ("optional, eigene App", "optional, separate app"), dash=True)

    s.box(HUBX, y(0), y(0) + ROW, ("Web-Proxy", "Web proxy"), ("Internet über das Kabel,", "internet over the cable,"), ("Heimnetz gesperrt", "home network blocked"))
    s.box(HUBX, y(1), y(1) + ROW, ("Mit Freunden teilen", "Share with friends"), ("optional: Kisten, Stellen,", "optional: chests, places,"), ("Rucksäcke, Meldungen", "backpacks, reports"), dash=True)
    s.box(HUBX, y(2), y(2) + ROW, ("Eingaben", "Input"), ("prüft Taste und Panel,", "checks button and panel,"), ("drückt und lässt los", "presses and releases"))
    s.box(HUBX, y(3), y(3) + ROW, ("Live-Daten", "Live data"), ("verdichtet, höchstens", "condensed, at most"), ("5-mal pro Sekunde", "5 times per second"))
    s.box(HUBX, y(4), y(4) + ROW, ("Bildschirm lesen", "Screen reading"), ("Kartenposition, Quests,", "map position, quests,"), ("Rezepte, Kisten", "recipes, chests"))
    s.box(HUBX, y(5), y(5) + ROW, ("PC-Werte und Ton", "PC stats and sound"), ("Last, Temperatur, FPS,", "load, temperature, FPS,"), ("Lautstärke je Programm", "volume per program"))
    s.box(HUBX, y(6), y(6) + ROW, ("Steuerung", "Control"), ("Spielerkennung, Editor,", "game detection, editor,"), ("Taskleisten-Symbol", "tray icon"))
    s.box(HUBX, y(7), y(7) + ROW, ("Headtracking", "Head tracking"), ("optional, eigener Prozess", "optional, own process"), dash=True)
    s.box(HUBX, y(8), y(8) + ROW, ("spacedesk-Treiber", "spacedesk driver"), ("nicht über den Hub", "not through the hub"), dash=True)

    s.box(RIGHT, y(0) - 10, y(0) + ROW - 24, "Internet", dash=False)
    s.box(RIGHT, y(1) - 20, y(1) + ROW - 34, ("Koop-Server", "Co-op server"), ("betreibt ihr selbst", "you run it yourselves"), dash=True)
    s.box(RIGHT, y(2), y(4) + ROW, ("Spiel", "Game"), ("bekommt Tasten wie von", "gets keys as if from a"), ("einer echten Tastatur;", "real keyboard;"),
          ("Star Citizen meldet", "Star Citizen reports"), ("seinen Zustand zurück,", "its state back, other"), ("andere Spiele liest der", "games are read by the"), ("Hub vom Bildschirm ab", "hub from the screen"))
    s.box(RIGHT, y(5), y(5) + 37, ("Sensor-Helfer", "Sensor helper"))
    s.box(RIGHT, y(5) + 43, y(5) + ROW, ("Windows-Ton", "Windows sound"))
    s.box(RIGHT, y(6), y(6) + ROW, ("Dateien am PC", "Files on the PC"), ("Panels, Einstellungen,", "panels, settings,"), ("Belegungen, Gemerktes", "key bindings, notes"))
    s.box(RIGHT, y(7), y(7) + ROW, "opentrack", ("gibt den Blick ans Spiel", "passes the view on"), dash=True)

    def left(row, *a, back=False, **k):
        x = (TAB[1], HUBX[0])
        s.arrow(*(x[::-1] if back else x), y(row) + ROW / 2, *a, **k)

    def right(yy, *a, back=False, **k):
        x = (HUBX[1], RIGHT[0])
        s.arrow(*(x[::-1] if back else x), yy, *a, **k)

    left(0, ("Webseiten", "Websites"), ("nur über USB", "USB only"))
    left(1, ("Kisten, Stellen", "Chests, places"), both=True)
    left(2, ("Tasten, Maus, Text", "Keys, mouse, text"), "WebSocket", main=True)
    left(3, ("Spielzustand", "Game state"), back=True)
    left(4, ("Position, Listen", "Position, lists"), ("Listen: WLAN optional", "lists: Wi-Fi optional"), back=True)
    left(5, ("Werte, Lautstärke", "Values, volume"), both=True)
    left(6, ("Modus, Kacheln", "Mode, tiles"), ("Steuerkanal", "control channel"), both=True)
    left(7, ("Kamerabild", "Camera image"), ("nur über USB", "USB only"))
    left(8, ("Zweitbildschirm", "Second screen"), back=True)
    right(y(0) + 23, ("öffentliche Seiten", "public pages"))
    right(y(1) + 13, ("verschlüsselt", "encrypted"), "WSS", both=True)
    right(y(2) + ROW / 2, "SendInput", main=True)
    right(y(3) + ROW / 2, ("Telemetrie", "Telemetry"), ("lokal, gRPC", "local, gRPC"), both=True)
    right(y(4) + ROW / 2, ("Bild vom Fenster", "Window image"), ("nur lesen", "read only"), back=True)
    right(y(5) + 18, ("Messwerte", "Readings"), back=True)
    right(y(5) + 62, ("Lautstärke", "Volume"), both=True)
    right(y(6) + ROW / 2, ("liest, speichert", "reads, saves"), both=True)
    right(y(7) + ROW / 2, ("Blickrichtung", "View direction"))

    return s.done(W, height, ("Architektur von Tablet Deck: Tastendrücke gehen vom Tablet über den Hub am PC an das Spiel, Live-Daten, Gelesenes vom Bildschirm und PC-Werte zurück",
                              "Architecture of Tablet Deck: key presses go from the tablet through the hub on the PC to the game, live data, what is read from the screen and PC stats come back"))


def detail(lang):
    """Eine Ebene tiefer. Spalten 1-3: Hub, 4-5: andere Prozesse; Kanäle vom Tablet stehen über ihrem Ziel."""
    s = Svg(lang)
    c = [(22, 218), (230, 426), (438, 634), (734, 930), (982, 1178)]
    h, a = 98, 414                                      # Kastenhöhe, erste Reihe im PC

    def row(n):
        return a + n * 122

    def part(col, n, *args, to=None, rows=1, **k):
        s.part(c[col][0], row(n), c[to if to is not None else col][1], row(n + rows - 1) + h, *args, **k)

    # Tablet
    s.rect(10, 14, 1190, 232, FRAME, r=14)
    s.text(22, 42, ("Tablet oder Handy: Launcher-App „Tablet Deck“", "Tablet or phone: launcher app “Tablet Deck”"), 17, 700, TX, room=600)
    top = [(("Web und Karten", "Web and maps"), "BrowserPane, MapPane", ("fremde Seiten, ohne", "third-party pages, no"), ("Zugriff auf den Hub", "access to the hub")),
           (("Seiten vom Hub", "Pages from the hub"), "/ /merken/ /sc/ …", ("je Kachel eine WebView,", "one WebView per tile,"), ("bleibt im Speicher", "stays in memory")),
           (("Steuerseite", "Control page"), "/ctl.html, DeckJs", ("unsichtbar: Ansicht,", "invisible: view, tiles,"), ("Kacheln, Kartenposition", "map position")),
           (("Kopplung", "Pairing"), "PairingReceiver", ("nimmt nur Befehle der", "only takes commands"), ("ADB-Shell an", "from the ADB shell")),
           (("Kamera", "Camera"), "HeadCam", ("640 × 480, 30 Bilder/s,", "640 × 480, 30 fps,"), ("speichert nichts", "stores nothing"))]
    for (x0, x1), t in zip(c, top):
        s.part(x0, 56, x1, 56 + h, *t, dash=t[1] == "HeadCam")
    s.rect(c[1][0], 168, c[2][1], 220)
    s.text(c[1][0] + 12, 190, ("Verbindungsweg", "Connection path"), 15, 650, TX, room=200)
    s.mono(c[1][0] + 190, 190, "HubLink, HubTrust", 200)
    s.text(c[1][0] + 12, 209, ("USB zuerst; nach etwa 9 s ohne: WLAN mit Zertifikat", "USB first; about 9 s without it: Wi-Fi, verified cert"), 13, room=390)

    # PC mit Aussparung unten rechts (Internet und Legende liegen außerhalb)
    end, notch = row(8) + h + 44, row(5) + h + 12
    s.out.append(f'<path d="M24 340H1176a14 14 0 0 1 14 14V{notch - 14}a14 14 0 0 1 -14 14H674a14 14 0 0 0 -14 14V{end - 14}a14 14 0 0 1 -14 14H24'
                 f'a14 14 0 0 1 -14 -14V354a14 14 0 0 1 14 -14Z" fill="{FRAME}" stroke="{LINE}"/>')
    s.rect(14, 350, 644, row(7) + h + 10, HUB, AC, r=12)
    s.text(26, 374, ("Hub", "Hub"), 17, 700, TX)
    s.mono(66, 374, "python -m bridge", 200)
    s.text(26, 396, ("ein Prozess; supervise.py (geplante Aufgabe) startet ihn und nach einem Absturz neu",
                     "one process; supervise.py (scheduled task) starts it, and again after a crash"), 13, room=606)
    s.text(770, 374, ("Andere Prozesse am PC", "Other PC processes"), 17, 700, TX, room=222)

    # Kanäle Tablet - PC
    wifi = ("WLAN: 8767, TLS", "Wi-Fi: 8767, TLS")
    usb = ("nur über USB", "USB only")
    for i, (t1, t2, t3, kind) in enumerate((
            (("HTTP-Proxy", "HTTP proxy"), "USB: 8766", usb, "down"),
            ("WebSocket /ws", "USB: 8765", wifi, "main"),
            ("WebSocket /ctl", "USB: 8765", wifi, "both"),
            ("adb shell", ("Zertifikat, Uhrzeit, Modus;", "certificate, clock, mode;"), ("Einrichtung: Geheimnis", "setup: secret"), "up"),
            (("TCP, JPEG-Bilder", "TCP, JPEG images"), "USB: 8769", usb, "down"))):
        x, y0, y1 = c[i][0] + 14, 236, (346 if i < 3 else a - 5)
        s.line(x, *((y1, x, y0) if kind == "up" else (y0, x, y1)), both=kind in ("both", "main"), main=kind == "main")
        for k, (t, size, w, col) in enumerate(((t1, 14, 600, TX), (t2, 13, 400, DIM), (t3, 13, 400, DIM))):
            s.text(x + 14, 264 + 19 * k, t, size, w, col, room=172)

    # Hub: rechts in jeder Reihe das Modul mit Verbindung nach draußen
    part(0, 0, ("Web-Proxy", "Web proxy"), "proxy.py", ("nur öffentliche Adressen,", "public addresses only,"), ("Ports 80 und 443", "ports 80 and 443"))
    part(1, 0, ("Zugang", "Access"), "__main__.py, tls.py", ("/ws und /ctl nur mit Kopplungs-Cookie und Herkunft;", "/ws and /ctl only with pairing cookie and own origin;"),
         ("liefert die Seiten aus, verteilt die Nachrichten", "serves the pages, passes the messages on"), to=2)
    part(0, 1, ("Maus, Text, Medien", "Mouse, text, media"), "pcinput.py", ("Touchpad, Makros,", "touchpad, macros,"), ("Medientasten", "media keys"))
    part(1, 1, ("Ton", "Sound"), "audio.py", ("Lautstärke, Mixer,", "volume, mixer,"), ("Ausgabegerät", "output device"))
    part(2, 1, ("Tasten", "Keys"), "outputs.py, keys.py", ("Impuls ab 80 ms, Halten;", "pulse from 80 ms, hold;"), ("lässt bei Trennung los", "releases on disconnect"))
    part(0, 2, ("Spielerkennung", "Game detection"), "games.py, library.py", ("Prozessliste und", "process list and"), ("installierte Spiele", "installed games"))
    part(1, 2, ("Panels, Belegung", "Panels, bindings"), "profiles.py, bindings/", ("setzt die Tasten aus der", "takes the keys from the"), ("Belegung des Spielers", "player's own bindings"))
    part(2, 2, ("Telemetrie", "Telemetry"), "sctelemetry/, holo/", ("nur Star Citizen,", "Star Citizen only,"), ("höchstens 5-mal/s weiter", "sent on at most 5 times/s"))
    part(0, 3, ("Spiel-Ansicht", "Game view"), "keep.py, macros.py", ("Notizen, Bilder, Timer,", "notes, pictures, timer,"), ("Makros; WLAN optional", "macros; Wi-Fi optional"))
    part(1, 3, ("Kisten", "Chests"), "storage.py, chests.py", ("liest offene Kisten, führt", "reads open chests, lists"), ("Buch, wo was liegt", "what is where"))
    part(2, 3, ("Karte springt mit", "Map follows"), "mapfollow.py", ("vergleicht das Kartenbild", "compares the map image"), ("(OpenCV, optional)", "(OpenCV, optional)"))
    part(0, 4, ("Spielstand-Backup", "Saved game backup"), "saves.py", ("kopiert auf Knopfdruck,", "copies at a tap,"), ("ändert nichts am Spiel", "leaves the game alone"))
    part(1, 4, ("Ansagen, Spiel-Log", "Callouts, game log"), "voice.py, gamelog.py", ("nur Star Citizen,", "Star Citizen only,"), ("Ansagen ab Werk aus", "callouts off by default"))
    part(2, 4, ("Quests, Rezepte", "Quests, recipes"), "quests.py, recipes.py", ("macht aus gelesenem", "turns the text it reads"), ("Text Listen", "into lists"))
    part(0, 5, ("Geräte, Aussehen", "Devices, look"), "devices.py, themes.py", ("je Tablet Betriebsart,", "mode, colors and tiles"), ("Farben, Kacheln", "per tablet"))
    part(1, 5, ("Taskleiste, Sitzung", "Tray, session"), "tray.py, session.py", ("Tablet schläft und wacht", "tablet sleeps and wakes"), ("mit dem PC", "with the PC"))
    part(2, 5, ("PC-Werte", "PC stats"), "stats.py, dashboard.py", ("jede Sekunde; ordnet sie", "every second; arranged"), ("in Dashboards an", "in dashboards"))
    part(0, 6, "Editor", "layout.py, generate.py", ("baut Panels, auch", "builds panels, also"), ("aus Vorlagen", "from templates"))
    part(1, 6, ("Web-Startseite", "Web start page"), "webhome.py", ("Lesezeichen, Verlauf,", "bookmarks, history,"), ("vom PC Gesendetes", "pages sent by the PC"))
    part(2, 6, ("Karten und KI", "Maps and AI"), "mapgenie.py, ai_*.py", ("sucht Karten; KI nur", "finds maps; AI only"), ("mit eigenem Schlüssel", "with your own key"))
    part(0, 7, ("Mit Freunden teilen", "Share with friends"), "koop.py, share.py", ("gleicht Kisten, Stellen", "syncs chests, places"), ("und Rucksäcke ab", "and backpacks"), dash=True)
    part(1, 7, ("Problem melden", "Report a problem"), "report.py", ("bereinigt Logs, sendet", "cleans logs, sends them"), ("nach Tipp oder Absturz", "after a tap or a crash"), dash=True)
    part(2, 7, ("Fenster am PC", "Window on the PC"), "pcview.py, tray.py", ("Spiel-Ansicht, PC-Werte", "game view, PC stats"), ("und Ton ohne Tablet", "and sound, no tablet"))
    s.line(c[2][0] + 98, row(0) + h + 1, c[2][0] + 98, row(1) - 2, main=True)

    # andere Prozesse
    part(3, 0, ("adb-Server", "adb server"), "adb.exe", ("USB-Tunnel und Befehle", "USB tunnel, commands"), ("ans Tablet", "to the tablet"))
    part(4, 0, ("Headtracking", "Head tracking"), "headtrack/worker.py", ("MediaPipe: Bild wird", "MediaPipe: image to"), ("Kopfhaltung", "head pose"), dash=True)
    part(3, 1, ("Spiel, Programme", "Game, programs"), None, ("Das aktive Fenster", "The active window"), ("bekommt die Tasten.", "gets the keys."), "",
         ("Star Citizen bietet dazu", "Star Citizen also offers"), ("seine Telemetrie an,", "its telemetry, on"), "127.0.0.1:2942.", "", ("Andere Spiele liest der", "Other games are read"), ("Hub vom Bildschirm ab.", "from the screen."), rows=3)
    part(3, 4, ("Helfer für die Spiel-Ansicht", "Helpers for the game view"), "ocr.ps1, snip.py", ("Texterkennung von Windows, ohne Internet;", "Windows text recognition, without internet;"),
         ("Rahmen ziehen, Notizen schreiben, Tagebuch aufnehmen", "drawing frames, writing notes, capturing the journal"), to=4)
    part(4, 1, "opentrack", None, ("gibt den Blick als", "passes the view on"), ("TrackIR ans Spiel", "to the game as TrackIR"), dash=True)
    part(3, 5, ("Sensor-Helfer", "Sensor helper"), "bridge/sensors", ("geplante Aufgabe mit", "scheduled task with"), ("Adminrechten, Token", "admin rights, token"), dash=True)
    part(4, 5, ("Messquellen", "Sources"), None, "LibreHardwareMonitor,", "NVIDIA NVML,", ("PresentMon (FPS)", "PresentMon (FPS)"), dash=True)

    def out(n, over, under=None, dy=0, **k):
        pts = (644, c[3][0]) if not k.pop("back", False) else (c[3][0], 644)
        s.arrow(*pts, row(n) + h / 2 + dy, over, under, **k)

    out(0, ("alle 3 s", "every 3 s"), ("prüfen", "check"))
    out(1, "SendInput", main=True)
    out(2, "gRPC", ("lokal", "local"), both=True)
    out(3, ("Bild", "Image"), ("nur lesen", "read only"), back=True)
    out(4, ("Bild, Text", "Image, text"), ("lokal", "local"), both=True)
    out(5, "HTTP 8768", ("lokal", "local"), back=True)
    s.arrow(c[4][0], c[3][1], row(1) + h / 2, ("Blick", "View"))
    s.arrow(c[4][0], c[3][1], row(5) + h / 2, ("Werte", "Data"))
    s.line(c[4][0] + 20, row(0) + h + 2, c[4][0] + 20, row(1) - 3)
    s.text(c[4][0] + 34, row(1) - 7, "UDP 4242", 13, 500, TX)

    # Internet und Legende
    s.part(c[3][0], row(6) + 14, c[4][1], row(6) + h - 4, "Internet", None, ("Webseiten, Map Genie, KI-Anbieter (optional);", "websites, Map Genie, AI provider (optional);"),
           ("Tablet Deck betreibt keinen eigenen Cloud-Dienst", "Tablet Deck runs no cloud service of its own"))
    s.arrow(644, c[3][0], row(6) + 54, "HTTP(S)")
    s.part(c[3][0], row(7) + 6, c[4][1], row(7) + h - 12, ("Koop-Server", "Co-op server"), "server/koop_server.py", ("betreibt ihr selbst, Anmeldung mit Discord (optional)", "you run it yourselves, sign-in with Discord (optional)"), dash=True)
    s.arrow(644, c[3][0], row(7) + 46, "WSS", both=True)
    ly = row(8) + 24
    s.line(740, ly, 790, ly, main=True)
    s.text(804, ly + 5, ("Weg eines Tastendrucks", "path of a key press"), 13)
    s.rect(740, ly + 18, 790, ly + 38, dash=True, r=5)
    s.text(804, ly + 33, ("optional, läuft auch ohne", "optional, works without it"), 13)
    s.mono(740, ly + 63, "name.py", 60)
    s.text(804, ly + 63, ("Quelltext: bridge/, am Tablet android/ und web/", "source: bridge/, on the tablet android/ and web/"), 13)

    # Unter dem Hub: wer ihn am PC bedient, was er liest und speichert
    f = row(8) + 32
    s.part(c[0][0], f, c[0][1], f + h, ("Browser am PC", "Browser on the PC"), "/edit, /send", ("Editor mit Token,", "editor with token,"), ("„An Tablet senden“", "“Send to tablet”"))
    s.part(c[1][0], f, c[1][1], f + h, ("Eigene Dateien", "Your files"), "profiles/, gemerkt/", ("Panels, Einstellungen,", "panels, settings, notes,"), ("Notizen, Kisten, Quests", "chests, quests"))
    s.part(c[2][0], f, c[2][1], f + h, ("Geheimnisse", "Secrets"), "secret.key, tls/", ("nie im Git und nie", "never in Git, never"), ("im Log", "in the log"))
    for i, both in ((0, True), (1, True), (2, False)):
        x = c[i][0] + 98
        s.line(x, f - 2 if i != 1 else row(7) + h + 12, x, row(7) + h + 12 if i != 1 else f - 2, both=both)
    return s.done(1200, end + 14, ("Aufbau von Tablet Deck im Detail: Teile der Launcher-App, Kanäle mit Ports, Module des Hubs, weitere Prozesse und Dateien am PC",
                                   "Tablet Deck in detail: parts of the launcher app, channels with ports, modules of the hub, other processes and files on the PC"))


def coop(lang):
    """Mit Freunden teilen: wer sich wohin verbindet."""
    s = Svg(lang)
    a, b, c = (34, 290), (446, 686), (806, 1040)
    s.rect(14, 20, 310, 384, FRAME, r=14)
    s.text(34, 50, ("PCs der Mitspieler", "Players' PCs"), 18, 700, TX, room=250)
    s.rect(426, 20, 1086, 264, FRAME, r=14)
    s.text(446, 50, ("Euer Server", "Your server"), 18, 700, TX, room=250)
    s.text(446, 72, ("Einer von euch betreibt ihn. Nur der Proxy ist von außen erreichbar.", "One of you runs it. Only the proxy can be reached from outside."), 13, room=610)
    s.box(a, 84, 164, ("Dein Hub", "Your hub"), ("gleicht ab und legt den", "syncs and keeps the state"), ("Stand am PC ab", "on the PC"))
    s.box(a, 180, 260, ("Hub eines Mitspielers", "Another player's hub"), ("kein Port muss offen sein", "no port has to be open"))
    s.box(a, 284, 364, ("Browser am PC", "Browser on the PC"), ("nur zum Anmelden", "only to sign in"))
    s.box(b, 104, 184, "Reverse Proxy", ("HTTPS, WebSockets", "HTTPS, WebSockets"))
    s.box(c, 92, 158, ("Koop-Server", "Co-op server"), ("Docker, Port 8770", "Docker, port 8770"))
    s.box(c, 182, 248, "koop_data", ("SQLite: Runden, Kisten …", "SQLite: rounds, chests …"))
    s.box(b, 284, 364, "Discord", ("bestätigt, wer du bist", "confirms who you are"))
    s.arrow(a[1], b[0], 130, ("Kisten, Stellen", "Chests, places"), "WSS", both=True, main=True)
    s.line(a[1] + 5, 212, b[0] - 5, 170, both=True, main=True)
    s.line(a[1] + 5, 300, b[0] + 24, 188)
    s.arrow(a[1], b[0], 324, ("Anmeldung", "Sign-in"), "HTTPS")
    s.arrow(b[1], c[0], 130, "HTTP", ("nur intern", "internal only"), both=True)
    s.line(923, 160, 923, 179, both=True)
    s.out.append(f'<path d="M1040 125H1063V324H{b[1] + 5}" fill="none" stroke="{DIM}" stroke-width="1.5" marker-end="url(#a)"/>')
    s.text(875, 314, ("fragt Nummer und Anzeigename ab", "asks for number and display name"), 13, 500, TX, "middle", 360)
    return s.done(W, 404, ("Mit Freunden teilen: Die Hubs verbinden sich verschlüsselt mit dem eigenen Koop-Server hinter einem Reverse Proxy, angemeldet wird mit Discord",
                           "Share with friends: the hubs connect, encrypted, to your own co-op server behind a reverse proxy, sign-in is done with Discord"))


if __name__ == "__main__":
    for lang, folder in enumerate((OUT, OUT / "en")):
        for name, make in (("architektur", draw), ("architektur-detail", detail), ("koop", coop)):
            path = folder / f"{name}.svg"
            path.write_text(make(lang), encoding="utf-8", newline="\n")
            print(path.relative_to(ROOT))
