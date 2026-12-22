"""Architekturbild für die README, je Sprache: docs/bilder/architektur.svg (Deutsch) und docs/bilder/en/architektur.svg.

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
    bottom = y(6) + ROW + 20
    height = bottom + 20
    # Rahmen: Tablet; PC mit Aussparung oben rechts (Internet liegt außerhalb)
    s.rect(14, 20, 296, bottom, FRAME, r=14)
    s.out.append(f'<path d="M450 20H716a14 14 0 0 1 14 14V{y(1) - 26}a14 14 0 0 0 14 14H1072a14 14 0 0 1 14 14V{bottom - 14}a14 14 0 0 1 -14 14H450'
                 f'a14 14 0 0 1 -14 -14V34a14 14 0 0 1 14 -14Z" fill="{FRAME}" stroke="{LINE}"/>')
    s.text(34, 50, ("Tablet oder Handy", "Tablet or phone"), 18, 700, TX, room=250)
    s.text(34, 74, ("Launcher-App „Tablet Deck“", "Launcher app “Tablet Deck”"), 14, 500, AC, room=250)
    s.text(456, 50, ("Windows-PC", "Windows PC"), 18, 700, TX, room=250)
    s.text(366, 44, ("USB: adb reverse", "USB: adb reverse"), 13, 600, TX, "middle", 134)
    s.text(366, 63, ("oder WLAN: TLS", "or Wi-Fi: TLS"), 13, 400, DIM, "middle", 134)
    # Hub = ein Prozess, fünf Aufgaben
    s.rect(446, 60, 710, y(4) + ROW + 10, HUB, AC, r=12)
    s.text(456, 86, ("Hub (python -m bridge)", "Hub (python -m bridge)"), 14, 600, AC, room=244)

    s.box(TAB, y(0), y(0) + ROW, ("Web und Karten", "Web and maps"), ("fremde Webseiten,", "third-party websites,"), ("getrennt vom Hub", "kept apart from the hub"))
    s.box(TAB, y(1), y(3) + ROW, ("Seiten vom Hub", "Pages from the hub"), ("Panels für Spiele", "Panels for games"), "Cockpit Live (Star Citizen)", "Touchpad",
          ("PC-Werte", "PC stats"), ("Ton: Lautstärke, Mixer", "Sound: volume, mixer"))
    s.box(TAB, y(4), y(4) + ROW, ("Leiste mit Kacheln", "Bar with tiles"), ("wechselt die Ansicht,", "switches the view,"), ("wählt USB oder WLAN", "picks USB or Wi-Fi"))
    s.box(TAB, y(5), y(5) + ROW, ("Kamera", "Camera"), ("optional, nur nach Tipp", "optional, only after a tap"), dash=True)
    s.box(TAB, y(6), y(6) + ROW, "spacedesk", ("optional, eigene App", "optional, separate app"), dash=True)

    s.box(HUBX, y(0), y(0) + ROW, ("Web-Proxy", "Web proxy"), ("Internet über das Kabel,", "internet over the cable,"), ("Heimnetz gesperrt", "home network blocked"))
    s.box(HUBX, y(1), y(1) + ROW, ("Eingaben", "Input"), ("prüft Taste und Panel,", "checks button and panel,"), ("drückt und lässt los", "presses and releases"))
    s.box(HUBX, y(2), y(2) + ROW, ("Live-Daten", "Live data"), ("verdichtet, höchstens", "condensed, at most"), ("5-mal pro Sekunde", "5 times per second"))
    s.box(HUBX, y(3), y(3) + ROW, ("PC-Werte und Ton", "PC stats and sound"), ("Last, Temperatur, FPS,", "load, temperature, FPS,"), ("Lautstärke je Programm", "volume per program"))
    s.box(HUBX, y(4), y(4) + ROW, ("Steuerung", "Control"), ("Spielerkennung, Editor,", "game detection, editor,"), ("Taskleisten-Symbol", "tray icon"))
    s.box(HUBX, y(5), y(5) + ROW, ("Headtracking", "Head tracking"), ("optional, eigener Prozess", "optional, own process"), dash=True)
    s.box(HUBX, y(6), y(6) + ROW, ("spacedesk-Treiber", "spacedesk driver"), ("läuft ohne den Hub", "works without the hub"), dash=True)

    s.box(RIGHT, y(0) - 10, y(0) + ROW - 24, "Internet", dash=False)
    s.box(RIGHT, y(1), y(2) + ROW, ("Spiel", "Game"), ("bekommt Tasten wie von", "gets keys as if from a"), ("einer echten Tastatur;", "real keyboard;"),
          ("Star Citizen meldet", "Star Citizen reports"), ("seinen Zustand zurück", "its state back"))
    s.box(RIGHT, y(3), y(3) + 37, ("Sensor-Helfer", "Sensor helper"))
    s.box(RIGHT, y(3) + 43, y(3) + ROW, ("Windows-Ton", "Windows sound"))
    s.box(RIGHT, y(4), y(4) + ROW, ("Dateien am PC", "Files on the PC"), ("Panels, Einstellungen,", "panels, settings,"), ("Tasten der Spiele", "key bindings of games"))
    s.box(RIGHT, y(5), y(5) + ROW, "opentrack", ("gibt den Blick ans Spiel", "passes the view on"), dash=True)

    def left(row, *a, back=False, **k):
        x = (TAB[1], HUBX[0])
        s.arrow(*(x[::-1] if back else x), y(row) + ROW / 2, *a, **k)

    def right(yy, *a, back=False, **k):
        x = (HUBX[1], RIGHT[0])
        s.arrow(*(x[::-1] if back else x), yy, *a, **k)

    left(0, ("Webseiten", "Websites"), ("nur über USB", "USB only"))
    left(1, ("Tasten, Maus, Text", "Keys, mouse, text"), "WebSocket", main=True)
    left(2, ("Spielzustand", "Game state"), back=True)
    left(3, ("Werte, Lautstärke", "Values, volume"), both=True)
    left(4, ("Modus, Kacheln", "Mode, tiles"), ("Steuerkanal", "control channel"), both=True)
    left(5, ("Kamerabild", "Camera image"), ("nur über USB", "USB only"))
    left(6, ("Zweitbildschirm", "Second screen"), back=True)
    right(y(0) + 23, ("öffentliche Seiten", "public pages"))
    right(y(1) + ROW / 2, "SendInput", main=True)
    right(y(2) + ROW / 2, ("Telemetrie", "Telemetry"), ("lokal, gRPC", "local, gRPC"), back=True)
    right(y(3) + 18, ("Messwerte", "Readings"), back=True)
    right(y(3) + 62, ("Lautstärke", "Volume"), both=True)
    right(y(4) + ROW / 2, ("liest, speichert", "reads, saves"), both=True)
    right(y(5) + ROW / 2, ("Blickrichtung", "View direction"))

    label = s.t(("Architektur von Tablet Deck: Tastendrücke gehen vom Tablet über den Hub am PC an das Spiel, Live-Daten und PC-Werte zurück",
                 "Architecture of Tablet Deck: key presses go from the tablet through the hub on the PC to the game, live data and PC stats come back"))
    marker = "".join(f'<marker id="{i}" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="{n}" markerHeight="{n}" orient="auto-start-reverse">'
                     f'<path d="M0 0L10 5L0 10Z" fill="{c}"/></marker>' for i, c, n in (("a", DIM, 7), ("m", AC, 5.5)))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {height}" width="{W}" height="{height}" role="img" aria-label="{escape(label)}" '
            f'font-family="Inter, \'Segoe UI\', Roboto, \'Helvetica Neue\', Arial, sans-serif">\n<defs>{marker}</defs>\n'
            f'<rect width="{W}" height="{height}" rx="16" fill="{BG}"/>\n' + "\n".join(s.out) + "\n</svg>\n")


if __name__ == "__main__":
    for i, path in enumerate((OUT / "architektur.svg", OUT / "en" / "architektur.svg")):
        path.write_text(draw(i), encoding="utf-8", newline="\n")
        print(path.relative_to(ROOT))
