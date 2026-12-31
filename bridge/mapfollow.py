"""Tablet springt mit: Öffnet man im Spiel die Karte, zeigt die Karten-Kachel (Map Genie) dieselbe Stelle.

Ablauf:
1. Die Karten-Kachel meldet eine geladene Map-Genie-Karte (map_ready). Fehlt für sie das Vergleichsbild, nimmt das
   Tablet sie einmal ohne Markierungen auf (map_scan -> map_shot ... map_scanned). Gespeichert werden nur Bildmerkmale
   (SIFT) mit ihren Kartenkoordinaten, keine Bilder: mapfollow/<spiel>--<karte>.npz. Zart gezeichnete Karten (wenige
   Merkmale, etwa nur Höhenlinien) nimmt es danach noch einmal näher auf; sie werden anders verglichen (Reference.vote).
2. Ein Spiel mit Map-Genie-Karte läuft: Der Hub fragt den Zustand genau einer Taste ab, der Kartentaste.
   Beim Druck nimmt er sofort eine kurze Bilderserie des Spielfensters auf - nur, wenn es vorn ist -, und wertet sie
   aus, während oder nachdem die Karte offen war: Ein kurzer Blick genügt. Er sucht den Ausschnitt in den Merkmalen und
   schickt die Position ans Tablet (map_pos). Die Bilder bleiben im Arbeitsspeicher und werden danach verworfen.
Woran man die eigene Figur erkennt, steht je Spiel in mapfollow.json; ohne Eintrag springt die Karte nur zum sichtbaren
Ausschnitt (map_pos mit view: true, ohne Punkt).

Koordinaten: x = Längengrad, y = Mercator-Breite in Grad (beide linear auf der Karte), y zeigt nach Norden.
Braucht OpenCV (requirements-karte.txt, von install.ps1 nach tools/mapfollow); ohne ruht die Funktion."""
import asyncio
import base64
import binascii
import contextlib
import io
import json
import logging
import math
import os
import re
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlparse

from websockets.exceptions import ConnectionClosed

from . import mapgenie, pcview
from .lessons import Lessons
from .reader import LOCKED, locked

log = logging.getLogger("karte")
ROOT = Path(__file__).resolve().parent.parent
LIB = ROOT / "tools" / "mapfollow"
RULES = ROOT / "mapfollow.json"
STORE = ROOT / "mapfollow"
OWN = "eigene.json"             # darin: vom Nutzer angelernte Zeichen, {Name in der Map-Genie-Adresse: Regel wie "player" in mapfollow.json}
VERSION = 1                     # Format der Vergleichsdaten; höher = neu einlesen
MAX_SHOTS = 40, 120              # je Einlesen, grob und genau
MAX_IMG = 900_000               # Zeichen Base64 je Aufnahme
SHOT_FEATURES = 1500
QUERY_FEATURES = 2500
QUERY_H = 720                   # Höhe, auf die das Spielbild verkleinert wird
MIN_INLIERS = 25
FAINT = 600                     # weniger Merkmale je Aufnahme: zart gezeichnet, genauer einlesen
FAINT_OLD = 5000                # dasselbe für Dateien von früher, in denen die Zahl der Aufnahmen fehlt
FINE_SHOTS = 90                 # so viele Aufnahmen etwa beim genaueren Einlesen
FINE_FEATURES = 5000
FINE_H = 480, 360, 800          # Höhen, in denen das Spielbild mit einer zarten Karte verglichen wird. Weit herausgezoomt hilft nur die große
MIN_VOTES = 7                   # Bilder ohne Karte kommen auf höchstens 4
PAIRS = 2000
AXES = 32                       # so viele Zahlen je Merkmal statt 128: ein Drittel des Speichers, Treffer kaum weniger
TRACE = 3                       # so viele Punkte in der ersten Höhe braucht es für den Vergleich in der großen: weit herausgezoomte Karten haben ab 4, die Spielwelt meist keine
CROWD = 0.012                   # Merkmale je Bildpunkt: zarte Karten haben höchstens 0,005, die Spielwelt ab 0,013. Dort lohnt kein Vergleich
LOOK_FEATURES = 4000            # eine Karte hat höchstens gut 3000, die Spielwelt über 20000
AGAIN_S = 1.5                   # Pause, bis das Tablet die nächste Aufnahme annimmt
BURST_S = 1.6                   # so lange nach dem Tastendruck Bilder aufnehmen (die Karte blendet ein)
OPEN_S = 0.6                    # war die Karte schon im ersten Bild da, muss sie jetzt noch offen sein
FRAME_S = 0.07, 0.2             # Abstand der Bilder: bis OPEN_S dicht (kurzer Blick), danach sparsam
FRAME_H = 1080                  # Höhe, in der die Bilder bis zur Auswertung im Speicher liegen
MAX_FAILS = 2                   # so oft eine Karte je Hub-Start vergeblich einlesen
QUEUE = 150                     # wartende Nachrichten je Tablet
EDGE = 0.05                     # Rand um den erkannten Kartenbereich, in dem das eigene Zeichen noch zählt
DARK = 60                       # bis zu dieser Helligkeit gilt der Kern eines weiß umrandeten Zeichens als dunkel
MARGIN = 0.1                    # Rand in Bildhöhen, in dem ein halb verdecktes eigenes Zeichen nicht gilt
LATE = 6                        # nach Ende der Aufnahme ohne Treffer höchstens so viele Bilder rechnen
TOUR_MAX = 8                    # hat ein Spiel mehr Karten, liest das Tablet nur die geöffneten ein
LOAD_S = 90                     # lädt eine Karte so lange nicht, ist das Einlesen der übrigen zu Ende
QUIET_S = 60                    # so lange die Karte im Spiel nicht geöffnet: Dann holt das Tablet fehlende Karten nach
NEAR_S = 3600                   # danach gilt die eigene Position nicht mehr für „In der Nähe“
KEEP_S = 6 * 3600               # so lange bekommt eine neu geladene Karte die letzte Position
VK = {**{chr(c): c for c in range(0x30, 0x3A)}, **{chr(c): c for c in range(0x41, 0x5B)},
      **{f"F{i}": 0x6F + i for i in range(1, 13)}, "TAB": 0x09}


def libs():
    """(cv2, numpy) oder None. Der Ordner steht am Ende des Suchpfads: ein vorhandenes numpy hat Vorrang."""
    if LIB.is_dir() and str(LIB) not in sys.path:
        sys.path.append(str(LIB))
    try:
        import cv2
        import numpy
        cv2.setNumThreads(2)    # neben einem laufenden Spiel nicht alle Kerne belegen
        return cv2, numpy
    except (ImportError, PermissionError, AttributeError):
        for name in ("cv2", "numpy"):           # Ordner gesperrt: Python hält sie für leere Pakete. Nach der Reparatur neu laden
            if name in sys.modules and getattr(sys.modules[name], "__file__", None) is None:
                sys.modules.pop(name, None)
        return None


def validate_rules(data):
    """mapfollow.json prüfen: {None: Standard, slug: {"key", "player"}}."""
    out = {}
    if not isinstance(data, dict) or not isinstance(data.get("games", {}), dict) or not isinstance(data.get("default"), dict):
        raise ValueError("mapfollow.json braucht Objekte 'default' und 'games'")
    for slug, own in [(None, {})] + list(data.get("games", {}).items()):
        r = {**data["default"], **own} if isinstance(own, dict) else None
        if slug is not None and not mapgenie.MAP_ID.fullmatch(slug) or r is None:
            raise ValueError(f"mapfollow.json: ungültiges Spiel {slug!r}")
        if r.get("key") not in VK:
            raise ValueError(f"mapfollow.json: unbekannte Taste bei {slug}")
        p = r.get("player")
        if p is not None and p != "center":
            nums = lambda v, n, top: (isinstance(v, list) and len(v) == n and all(  # noqa: E731
                isinstance(x, (int, float)) and not isinstance(x, bool) and 0 <= x <= top for x in v))
            colour = isinstance(p, dict) and (nums([p["rim"]], 1, 255) and nums([p.get("dark")], 1, 1) and p["rim"] > DARK and p["dark"] > 0 and not {"part", "hue"} & set(p) if "rim" in p
                                              else nums(p.get("hue"), 2, 179) and nums([p.get("sat"), p.get("val")], 2, 255))
            if not (colour and nums(p.get("area"), 2, 1000) and p["area"][0] < p["area"][1]
                    and ("part" not in p or nums([p["part"]], 1, p["area"][0]))):
                raise ValueError(f"mapfollow.json: player bei {slug} ungültig")
        out[slug] = {"key": r["key"], "player": p}
    return out


def parse_url(url):
    """(slug, karte) einer Map-Genie-Karte oder None."""
    if not isinstance(url, str) or len(url) > 500:
        return None
    try:
        u = urlparse(url)
    except ValueError:
        return None
    m = re.fullmatch(r"/([a-z0-9][a-z0-9-]{0,79})/maps/([a-z0-9][a-z0-9-]{0,79})/?", u.path)
    return (m[1], m[2]) if u.scheme == "https" and u.hostname in mapgenie.HOSTS and m else None


def lat_of(y):
    """Mercator-Breite (Grad) -> geografische Breite."""
    return math.degrees(2 * math.atan(math.exp(math.radians(y))) - math.pi / 2)


def y_of(lat):
    """Umkehrung von lat_of."""
    return math.degrees(math.log(math.tan(math.pi / 4 + math.radians(lat) / 2)))


# ---------------------------------------------------------------- Bildteil (blockierend, im Hilfs-Thread)

def upright(cv, np, g, limit=0, crowd=float("inf")):
    """Graubild einer zarten Karte -> (Punkte, Größen, Merkmale). Örtlich mehr Kontrast; die Richtung der Merkmale steht fest,
    denn Karten sind nie gedreht: An langen, dünnen Linien wäre sie sonst Zufall. Mehr als crowd Merkmale je Bildpunkt: keine Karte, leer."""
    h, w = g.shape
    g = cv.createCLAHE(4, (max(1, w // 100), max(1, h // 100))).apply(g)
    sift = cv.SIFT_create(0, contrastThreshold=0.015, edgeThreshold=20)
    seen = {(round(p.pt[0], 1), round(p.pt[1], 1), round(p.size, 1)): p for p in sift.detect(g, None)}
    if len(seen) > crowd * g.size:
        seen = {}
    k = sorted(seen.values(), key=lambda p: -p.response)[:limit or None]
    k, d = sift.compute(g, [cv.KeyPoint(p.pt[0], p.pt[1], p.size, 0, p.response, p.octave) for p in k])
    if d is None or not len(k):
        return np.zeros((0, 2)), np.zeros(0), np.zeros((0, 128), np.uint8)
    return np.array([p.pt for p in k]), np.array([p.size for p in k]), d.astype(np.uint8)


def shot_features(cv, np, msg, fine=False):
    """Aufnahme vom Tablet -> (Weltpunkte Nx2, Merkmale Nx128, Grad je Pixel, Größen oder None). ValueError bei ungültigen Daten."""
    img, box = msg.get("img"), [msg.get(k) for k in ("x0", "y0", "x1", "y1")]
    if not isinstance(img, str) or len(img) > MAX_IMG:
        raise ValueError("Bild fehlt oder zu groß")
    if not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) <= 360 for v in box):
        raise ValueError("Koordinaten ungültig")
    x0, y0, x1, y1 = box
    if not (x1 > x0 and y0 > y1):
        raise ValueError("Ausschnitt ungültig")
    try:
        raw = base64.b64decode(img, validate=True)
    except (binascii.Error, ValueError) as e:
        raise ValueError("Bild ungültig") from e
    if raw[:2] != b"\xff\xd8":
        raise ValueError("kein JPEG")
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:   # liest nur den Kopf: Maße vor dem Entpacken prüfen
            size = im.size
    except Exception as e:  # noqa: BLE001 - kaputte Datei
        raise ValueError("Bild ungültig") from e
    if not all(100 <= v <= 2000 for v in size):
        raise ValueError("Bildmaße ungültig")
    g = cv.imdecode(np.frombuffer(raw, np.uint8), cv.IMREAD_GRAYSCALE)
    if g is None or not (100 <= g.shape[1] <= 2000 and 100 <= g.shape[0] <= 2000):
        raise ValueError("Bild ungültig")
    h, w = g.shape
    size = None
    if fine:
        p, size, d = upright(cv, np, g, FINE_FEATURES)
    else:
        k, d = cv.SIFT_create(SHOT_FEATURES).detectAndCompute(g, None)
        if d is None or not len(k):
            return np.zeros((0, 2)), np.zeros((0, 128), np.uint8), (x1 - x0) / w, None
        p = np.array([q.pt for q in k])
    pts = np.column_stack([x0 + p[:, 0] / w * (x1 - x0), y0 + p[:, 1] / h * (y1 - y0)])
    return pts, d.astype(np.uint8), (x1 - x0) / w, size


class TooOld(ValueError):
    """Vergleichsdaten von früher, die neu eingelesen werden müssen."""


class Reference:
    """Merkmale einer ganzen Karte. unit = Grad je Pixel der Aufnahme, size = Größen der Merkmale (nur zarte Karten)."""

    def __init__(self, cv, np, pts, desc, unit, size=None):
        self.cv, self.np, self.pts, self.desc, self.unit, self.size = cv, np, pts, desc, float(unit), size
        self.matcher = self._span = self.small = None

    @classmethod
    def load(cls, cv, np, path):
        with np.load(path, allow_pickle=False) as z:
            if int(z["version"]) != VERSION:
                raise TooOld("altes Format")
            pts, desc = z["pts"], z["desc"]
            if pts.ndim != 2 or pts.shape[1] != 2 or desc.shape != (len(pts), 128) or len(pts) < 50:
                raise ValueError("unvollständig")
            size = z["size"] if "size" in z else None
            if size is not None and size.shape != (len(pts),):
                raise ValueError("unvollständig")
            if "shots" not in z and len(pts) < FAINT_OLD:
                raise TooOld("zu grob eingelesen")
            return cls(cv, np, pts, desc, z["unit"], size)

    def save(self, path, shots=0):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with open(tmp, "wb") as f:
            self.np.savez_compressed(f, version=VERSION, pts=self.pts, desc=self.desc, unit=self.unit, shots=shots,
                                     **({} if self.size is None else {"size": self.size}))
        os.replace(tmp, path)

    def _match(self, desc, k):
        np, small = self.np, self.size is not None
        if self.matcher is None and small:               # auf die Achsen verdichten, in denen sich die Merkmale am meisten unterscheiden
            d = self.desc
            mean = d.mean(0, dtype=np.float32)
            some = d[::max(1, len(d) // 20000)].astype(np.float32) - mean
            axes = np.linalg.eigh(some.T @ some)[1][:, ::-1][:, :AXES].astype(np.float32)
            self.small = lambda x: (x.astype(np.float32) - mean) @ axes
            data = np.concatenate([self.small(d[i:i + 20000]) for i in range(0, len(d), 20000)])
        elif self.matcher is None:
            data = self.desc.astype(np.float32)
        if self.matcher is None:
            matcher = self.cv.FlannBasedMatcher({"algorithm": 1, "trees": 2 if small else 4}, {"checks": 128 if small else 48})
            matcher.add([data])
            matcher.train()
            self.matcher = matcher
            if small:
                self.desc = None                         # erst jetzt: ohne beides hält _ref() die Karte für freigegeben
        return self.matcher.knnMatch(self.small(desc) if small else desc.astype(np.float32), k=k)

    def vote(self, kp, size, desc, px):
        """Wie locate() für zarte Karten: Nur wenige Paare stimmen, die aber genau. Je zwei Paare geben Maßstab und Lage vor (gedreht ist
        nichts, und die Größe der Merkmale muss dazu passen); es gilt, womit die meisten übereinstimmen. px = Bildpunkte je Pixel, in
        dem gesucht wurde. Erkannt ist die Karte erst ab MIN_VOTES."""
        np = self.np
        if len(desc) < MIN_VOTES:
            return None
        # Höhenlinien ähneln sich überall: Wie eindeutig ein Paar ist, entscheidet nur, welche bei zu vielen wegfallen
        good = [m for m in self._match(desc, 3) if len(m) == 3]
        good = [m[0] for m in sorted(good, key=lambda m: m[0].distance / max(m[2].distance, 1e-9))[:PAIRS]]
        if len(good) < MIN_VOTES:
            return None
        q, t = kp[[m.queryIdx for m in good]], self.local(self.pts[[m.trainIdx for m in good]])
        s = self.size[[m.trainIdx for m in good]] / size[[m.queryIdx for m in good]]
        best, logs = None, np.log(s)
        x, y, u, v = (c.astype(np.float32) for c in (*(q - q[0]).T, *(t - t[0]).T))      # halb so breite Zahlen, keine Wurzeln: doppelt so schnell
        for i in range(len(q)):
            dq, dt = q - q[i], t - t[i]
            far = (dq ** 2).sum(1)
            use = np.nonzero((far > (40 * px) ** 2) & (np.abs(logs - logs[i]) < 0.25))[0][:60]
            if not len(use):
                continue
            e = (dq[use] * dt[use]).sum(1) / far[use]
            e = e[(e > s[i] * 0.74) & (e < s[i] * 1.35)]
            if not len(e):
                continue
            k = e.astype(np.float32)[:, None]
            off, off2 = (u - u[i]) - k * (x - x[i]), (v - v[i]) - k * (y - y[i])
            off *= off
            off2 *= off2
            off += off2
            fits = off < (np.maximum(4, 1.5 * e * px) ** 2).astype(np.float32)[:, None]
            n = np.count_nonzero(fits, axis=1)
            j = int(n.argmax())
            if best is None or n[j] > best[0]:
                best = int(n[j]), fits[j]
        if best is None:
            return None
        a, b = q[best[1]], t[best[1]]
        # Dieselbe Stelle zählt einmal: Mehrere Größen an einem Punkt bestätigen sich nicht gegenseitig
        n = min(len({(round(x / px / 4), round(y / px / 4)) for x, y in p}) for p in (a, b * px))
        if n < 2:
            return None
        ca, cb = a.mean(0), b.mean(0)
        e = float(((a - ca) * (b - cb)).sum() / ((a - ca) ** 2).sum())
        M = np.array([[e, 0, cb[0] - e * ca[0]], [0, e, cb[1] - e * ca[1]]])
        return M, n, None

    def locate(self, kp, desc):
        """Spielbild (Punkte, Merkmale) -> (Matrix 2x3 Bild -> Karte in Einheiten von unit ab origin, Treffer,
        Bereich der Karte im Bild (x0, y0, x1, y1)) oder None. Karten sind nie gespiegelt oder verzerrt: nur Verschieben,
        Vergrößern, (kaum) Drehen."""
        cv, np = self.cv, self.np
        if desc is None or len(desc) < MIN_INLIERS:
            return None
        good = [m[0] for m in self._match(desc, 2)
                if len(m) == 2 and m[0].distance < 0.75 * m[1].distance]
        if len(good) < MIN_INLIERS:
            return None
        src = np.float32([kp[m.queryIdx] for m in good])
        dst = self.local(self.pts[[m.trainIdx for m in good]]).astype(np.float32)
        M, inl = cv.estimateAffinePartial2D(src, dst, ransacReprojThreshold=4, maxIters=4000)
        n = int(inl.sum()) if inl is not None else 0
        if M is None or n < MIN_INLIERS or n < 0.25 * len(good):
            return None
        scale, turn = math.hypot(M[0, 0], M[1, 0]), math.degrees(math.atan2(M[1, 0], M[0, 0]))
        if not 0.05 < scale < 20 or abs(turn) > 3:
            return None
        at = src[inl.ravel() > 0]
        return M, n, (*np.percentile(at, 1, 0), *np.percentile(at, 99, 0))   # ohne einzelne Ausreißer

    def span(self):
        """Größere Seite der Karte in Grad, ohne einzelne Ausreißer."""
        if self._span is None:
            self._span = float(self.np.ptp(self.np.percentile(self.pts, (2, 98), 0), 0).max())
        return self._span

    def local(self, pts):
        """Kartenkoordinaten -> Pixel der Aufnahme (y nach unten wie im Bild)."""
        o = self.pts[0]
        return (pts - o) * [1 / self.unit, -1 / self.unit]

    def world(self, xy):
        o = self.pts[0]
        return float(o[0] + xy[0] * self.unit), float(o[1] - xy[1] * self.unit)


def pinned(cv, np, img, box):
    """Steckt das Zeichen in einer Plakette? So heften Spiele es an den Rand, wenn die Figur außerhalb des Ausschnitts steht.
    Rundherum ist es dann gleichmäßig und ganz anders hell als weiter außen (gemessen: ab 59, frei auf der Karte bis 7)."""
    x, y, w, h = box
    turn = np.linspace(0, 2 * np.pi, 48, False)

    def ring(k):
        r = k * math.hypot(w, h) / 2
        xs, ys = (np.clip((c + r * v).astype(int), 0, n - 1) for c, v, n in (
            (x + w / 2, np.cos(turn), img.shape[1]), (y + h / 2, np.sin(turn), img.shape[0])))
        return cv.cvtColor(img[ys, xs][None], cv.COLOR_BGR2GRAY)[0].astype(float)
    near, far = ring(1.3), ring(2.3)
    lo, hi = np.percentile(near, (15, 85))
    return hi - lo < 25 and abs(np.median(far) - np.median(near)) > 30


def covered(cv, np, hsv, c):
    """Liegt das bunte Zeichen eines Mitspielers auf diesem Umriss? Gemessen in Enshrouded: dann ab 17 % der Fläche, sonst höchstens 8 %."""
    k = max(3, round(hsv.shape[0] / 120)) | 1
    x, y, w, h = cv.boundingRect(c)
    x0, y0 = max(0, x - k), max(0, y - k)
    hull = np.zeros(hsv[y0:y + h + k, x0:x + w + k].shape[:2], np.uint8)
    cv.fillPoly(hull, [cv.convexHull(c)], 255, offset=(-x0, -y0))
    wide = cv.dilate(hull, np.ones((k, k), np.uint8))
    other = cv.inRange(hsv[y0:y + h + k, x0:x + w + k], (35, 80, 120), (165, 255, 255))      # Grün bis Violett; Gelb sind die Quest-Rauten
    return np.count_nonzero(other & wide) > 0.12 * np.count_nonzero(hull)


def rimmed(cv, np, img, hsv, rule):
    """Umrisse mit weißem Rand und dunklem Kern, z. B. der schwarze Tropfen in Conan. Weiße Schrift und helle Flecken der Karte haben keinen
    dunklen Kern oder sind zerklüftet."""
    h, out = img.shape[0], []
    cs, tree = cv.findContours(cv.inRange(hsv, (0, 0, rule["rim"]), (179, 60, 255)), cv.RETR_CCOMP, cv.CHAIN_APPROX_NONE)
    for c in (c for i, c in enumerate(cs) if tree[0][i][3] < 0):      # Außenränder, auch wenn sie in einem weißen Kreis oder Rahmen liegen
        if not rule["area"][0] <= cv.contourArea(c) * 1000 / h / h <= rule["area"][1] or cv.contourArea(c) < 0.85 * cv.contourArea(cv.convexHull(c)):
            continue
        x, y, w, hh = cv.boundingRect(c)
        fill = np.zeros((hh, w), np.uint8)
        cv.drawContours(fill, [c], -1, 255, -1, offset=(-x, -y))
        if (hsv[y:y + hh, x:x + w, 2][fill > 0] < DARK).mean() >= rule["dark"]:
            out.append(c)
    return out


def outlines(cv, np, img, hsv, rule):
    """Umrisse aller Flecken, die zu Farbe bzw. Rand der Regel passen."""
    if "rim" in rule:
        return rimmed(cv, np, img, hsv, rule)
    a, b = rule["hue"]
    lo, spans = (rule["sat"], rule["val"]), ([(a, b)] if a <= b else [(a, 179), (0, b)])
    mask = np.zeros(img.shape[:2], np.uint8)
    for s, e in spans:
        mask |= cv.inRange(hsv, (s, *lo), (e, 255, 255))
    k = max(3, round(img.shape[0] / 288)) | 1
    mask = cv.morphologyEx(mask, cv.MORPH_CLOSE, np.ones((k, k), np.uint8))
    return cv.findContours(mask, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_NONE)[0]


def teach(cv, np, img, at, area=None):
    """Regel für find_mark() aus einem Tipp auf das eigene Zeichen: [(Regel, (x, y, Radius))], die beste zuerst, leer = nichts Eindeutiges dort.
    Geprüft an Aufnahmen aus Gothic, Conan und Enshrouded: aus einem Bild gelernt, in den anderen richtig oder gar nicht gefunden. Falsch wird es nur,
    wenn ein anderes Symbol auf dem Zeichen liegt, deshalb bestätigt der Nutzer das Ergebnis."""
    h, (x, y) = img.shape[0], at
    near, hsv, out = 0.015 * h, cv.cvtColor(img, cv.COLOR_BGR2HSV), []
    r = round(near)
    p = hsv[max(0, round(y) - r):round(y) + r, max(0, round(x) - r):round(x) + r].reshape(-1, 3).astype(int)
    tries = [{"rim": v, "dark": 0.08} for v in (200, 170, 140)]
    p = p[(p[:, 1] >= 110) & (p[:, 2] >= 70)]
    count = np.bincount(p[:, 0], minlength=180)
    count = sum(np.roll(count, k) for k in range(-3, 4))
    for _ in range(2):                           # die zwei häufigsten kräftigen Farben um den Tipp
        c = int(count.argmax())
        if count[c] < 12:
            break
        q = p[np.minimum((p[:, 0] - c) % 180, (c - p[:, 0]) % 180) <= 4]
        sat, val = np.median(q[:, 1]), np.median(q[:, 2])
        tries += [{"hue": [(c - w) % 180, (c + w) % 180], "sat": int(max(80, sat * f)), "val": int(max(60, val * f))} for w in (8, 5, 3) for f in (0.6, 0.8)]
        for k in range(-12, 13):
            count[(c + k) % 180] = 0
    for t in tries:
        cs = [(c, a) for c in outlines(cv, np, img, hsv, {**t, "area": [0.05, 4]}) if 0.05 <= (a := cv.contourArea(c) * 1000 / h / h) <= 4]
        hits = sorted(((max(0.0, -cv.pointPolygonTest(c, (float(x), float(y)), True)), -a, i) for i, (c, a) in enumerate(cs)))
        if not hits or hits[0][0] > near:
            continue
        off, _, i = hits[0]
        c, a = cs[i]
        rule = {**t, "area": [round(0.7 * a, 3), round(1.4 * a, 3)]}
        bx, by, w, hh = cv.boundingRect(c)
        if "rim" in t:
            fill = np.zeros((hh, w), np.uint8)
            cv.drawContours(fill, [c], -1, 255, -1, offset=(-bx, -by))
            rule["dark"] = round(0.6 * float((hsv[by:by + hh, bx:bx + w, 2][fill > 0] < DARK).mean()), 3)
        mark = find_mark(cv, np, img, rule, area)
        if mark and math.dist(mark[0], at) < 2 * near:
            rivals = sum(0.4 * a <= b <= 2.5 * a for _, b in cs) - 1
            out.append(((a < 0.15, rivals, off > 0, -a), rule, (bx + w / 2, by + hh / 2, max(w, hh) / 2)))
    kept = []
    for _, rule, spot in sorted(out, key=lambda e: e[0]):         # je Fleck nur die beste Regel
        if all(math.dist(spot[:2], k[1][:2]) > 0.3 * spot[2] or not 0.6 < spot[2] / k[1][2] < 1.6 for k in kept):
            kept.append((rule, spot))
    return kept


def find_mark(cv, np, img, rule, area=None):
    """Farbiges oder weiß umrandetes (rim) Zeichen der eigenen Figur: ((x, y), Richtung in Grad ab Norden oder None) oder None. Mehrere passende
    Flecken sind nicht eindeutig (z. B. selbst gesetzte Markierungen) - dann lieber keine Position.
    area = Bereich der Karte im Bild: Daneben ist die Spielwelt zu sehen, z. B. rote Büsche."""
    h = img.shape[0]
    hsv = cv.cvtColor(img, cv.COLOR_BGR2HSV)
    cs = outlines(cv, np, img, hsv, rule)
    if area:                                     # mit etwas Rand: Dort sind kaum Merkmale, die Figur kann da aber stehen
        dx, dy = (area[2] - area[0]) * EDGE, (area[3] - area[1]) * EDGE
        cs = [c for c in cs if (r := cv.boundingRect(c)) and area[0] - dx <= r[0] + r[2] / 2 <= area[2] + dx
              and area[1] - dy <= r[1] + r[3] / 2 <= area[3] + dy]
    hits = [c for c in cs if rule["area"][0] <= cv.contourArea(c) * 1000 / h / h <= rule["area"][1]]
    part = not hits and "part" in rule           # vielleicht liegt das Zeichen eines Mitspielers darüber
    if part:                                     # am Bildrand hat das Spiel eigene rote Symbole
        hits = [c for c in cs if rule["part"] <= cv.contourArea(c) * 1000 / h / h < rule["area"][0] and (r := cv.boundingRect(c))
                and MARGIN * h < r[0] + r[2] / 2 < img.shape[1] - MARGIN * h and MARGIN * h < r[1] + r[3] / 2 < (1 - MARGIN) * h]
    if len(hits) != 1:
        return None
    c = hits[0]
    x, y, w, hh = cv.boundingRect(c)
    if pinned(cv, np, img, (x, y, w, hh)):
        return None
    if "part" in rule and covered(cv, np, hsv, c):
        return (x + w / 2, y + hh / 2), None     # die Spitze kann verdeckt sein
    if part:
        return None                              # klein und nichts darüber: irgendein anderes rotes Zeichen
    fill = np.zeros((hh + 2, w + 2), np.uint8)
    cv.drawContours(fill, [c], -1, 255, -1, offset=(1 - x, 1 - y))
    _, r, _, at = cv.minMaxLoc(cv.distanceTransform(fill, cv.DIST_L2, 5))
    cx, cy = at[0] - 1 + x, at[1] - 1 + y
    pts = c.reshape(-1, 2)
    far = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    tip = pts[int(far.argmax())]
    turn = math.degrees(math.atan2(tip[0] - cx, cy - tip[1])) % 360 if far.max() > 1.3 * r else None
    return (float(cx), float(cy)), turn


def features(cv, np, img):
    """Spielbild (BGR) -> (Punkte in Originalpixeln, Merkmale)."""
    f = min(1.0, QUERY_H / img.shape[0])
    g = cv.cvtColor(cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA) if f < 1 else img, cv.COLOR_BGR2GRAY)
    k, d = cv.SIFT_create(QUERY_FEATURES).detectAndCompute(g, None)
    return [(p.pt[0] / f, p.pt[1] / f) for p in k], d


def position(cv, np, img, refs, player):
    """Bild gegen alle Karten des Spiels -> {"map", "x", "y", "dir", "n"}; "map" ohne "x" = Karte erkannt, Figur nicht.
    "area": Bereich der Karte im Bild, "view": statt der Figur nur die Mitte des Ausschnitts, siehe lacks()."""
    seen, best = {}, None

    def look(ref, h):
        """Merkmale des Spielbilds nur einmal rechnen; h = Höhe für zarte Karten, None = übliche."""
        if h not in seen:
            f = (h or 1) / img.shape[0]
            seen[h] = features(cv, np, img) if h is None else upright(cv, np, cv.cvtColor(
                cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA), cv.COLOR_BGR2GRAY), LOOK_FEATURES, CROWD) + (1 / f,)
        if h is None:
            return ref.locate(*seen[h])
        p, size, d, px = seen[h]
        return ref.vote(p * px, size * px, d, px)

    for name, ref in refs.items():
        hit, trace = None, 0
        for h in (None,) if ref.size is None else FINE_H:
            if h and h > FINE_H[0] and trace < TRACE:
                continue                         # Spielwelt, keine Karte: nicht auch noch groß rechnen
            hit = look(ref, h)
            if h == FINE_H[0]:
                trace = hit[1] if hit else 0     # die kleinste Höhe rauscht, sie zählt hier nicht
            if hit and hit[1] >= MIN_VOTES:      # sonst die andere Höhe: Sie erkennt auch Karten, von denen die erste keine Spur sieht
                break
        if hit and ref.size is not None and hit[1] < MIN_VOTES:
            hit = None
        if hit and (best is None or hit[1] > best[2]):
            best = (name, *hit)
    if not best:
        return None
    name, M, n, area = best
    if player is None:
        h, w = img.shape[:2]
        x0, y0 = refs[name].world(M @ np.array([0, 0, 1.0]))
        x1, y1 = refs[name].world(M @ np.array([w, h, 1.0]))
        lo, hi = refs[name].pts.min(0), refs[name].pts.max(0)
        if x1 - x0 > 0.8 * (hi[0] - lo[0]) and y0 - y1 > 0.8 * (hi[1] - lo[1]):
            return {"map": name, "n": n, "area": area}         # die ganze Karte ist zu sehen: kein Ausschnitt, dem man folgen könnte
        return {"map": name, "x": (x0 + x1) / 2, "y": (y0 + y1) / 2, "dir": None, "n": n, "view": True, "area": area}
    if player == "center":
        at, turn = (img.shape[1] / 2, img.shape[0] / 2), None
    else:
        mark = find_mark(cv, np, img, player, area)
        if not mark:
            return {"map": name, "n": n, "area": area}
        at, turn = mark
    x, y = refs[name].world(M @ np.array([at[0], at[1], 1.0]))
    return {"map": name, "x": x, "y": y, "dir": turn, "n": n, "area": area}


def lacks(hit):
    """Karte erkannt, aber nicht, wo die Figur steht?"""
    return "x" not in hit or bool(hit.get("view"))


def same(a, b, tol=0.004):
    """Zwei Treffer zeigen dieselbe Stelle: Die Karte steht still."""
    return "x" in a and "x" in b and a["map"] == b["map"] and abs(a["x"] - b["x"]) < tol and abs(a["y"] - b["y"]) < tol


def pick(n, hits):
    """Nächstes Bild von n: erstes, neuestes, dann neben dem letzten Treffer (ein zweites Bild bestätigt ihn), sonst dort,
    wo am wenigsten gerechnet ist. None = alle gerechnet."""
    todo = [i for i in range(n) if i not in hits]
    if not todo:
        return None
    if 0 in todo:
        return 0
    if n - 1 in todo:
        return n - 1
    good = [i for i, h in hits.items() if h]
    if good:
        return min(todo, key=lambda i: (abs(i - max(good)), -i))
    return max(todo, key=lambda i: min(abs(i - k) for k in hits))


def evaluate(frames, done, closed, find, wait=0.02):
    """Wachsende Bilderserie [(Zeit, Bild)] auswerten (Reihenfolge: pick).

    Die Kartentaste schließt die Karte auch. Das zählt nicht als Öffnen: Verschiebt man die Karte und schließt sie,
    läge die Bildmitte sonst irgendwo. Erkennbar daran, dass die Karte im ersten Bild da ist und am Ende nicht mehr -
    außer sie wurde inzwischen mit einem zweiten Druck geschlossen (closed), dann war es ein kurzer Blick."""
    hits, late = {}, 0
    while True:
        finished = done.is_set()                 # vor dem Blick auf die Liste: danach kommt nichts mehr hinzu
        n = len(frames)
        i = pick(n, hits)
        if i is None or finished and late >= LATE and not any(hits.values()):
            if finished:
                break
            time.sleep(wait)
            continue
        late += finished
        hits[i] = hit = find(frames[i][1])
        if finished and hits.get(0) and hits.get(n - 1, True) is None and (
                not closed.is_set() or sum(h is None for h in hits.values()) > 1):
            return None                          # war offen, ist zu: geschlossen, nicht geöffnet (der nächste Druck öffnet dann wieder)
        if hit:
            near = [k for k, h in hits.items() if k != i and h and same(h, hit)]
            if near and (not hits[0] or closed.is_set() or max(frames[k][0] for k in near + [i]) >= OPEN_S):
                return hits[max(near + [i])]
    good = [h for h in hits.values() if h]
    if not good:
        return None
    if hits.get(0) and not hits.get(len(frames) - 1) and not closed.is_set():
        return None                              # wie oben, wenn alles gerechnet war, bevor done kam
    return max(good, key=lambda h: ("x" in h, h["n"]))


# ---------------------------------------------------------------- Windows

def key_down(vk):
    import ctypes
    return bool(ctypes.windll.user32.GetAsyncKeyState(vk) & 0x8000)


def foreground(hwnd=None):
    """Vorderes (oder dieses) Fenster: (exe-Pfad, (links, oben, rechts, unten)) oder None."""
    import ctypes
    from ctypes import wintypes as w
    u, k = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    u.GetForegroundWindow.restype = w.HWND
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    u.GetClientRect.argtypes = [w.HWND, ctypes.POINTER(w.RECT)]
    u.ClientToScreen.argtypes = [w.HWND, ctypes.POINTER(w.POINT)]
    k.OpenProcess.restype = w.HANDLE
    k.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    k.CloseHandle.argtypes = [w.HANDLE]
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
    u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    old = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))   # echte Pixel, nur für diesen Thread
    try:
        hwnd = hwnd or u.GetForegroundWindow()
        pid, r, p = w.DWORD(), w.RECT(), w.POINT(0, 0)
        if not hwnd or not u.GetWindowThreadProcessId(hwnd, ctypes.byref(pid)):
            return None
        if not u.GetClientRect(hwnd, ctypes.byref(r)) or not u.ClientToScreen(hwnd, ctypes.byref(p)):
            return None
        h = k.OpenProcess(0x1000, False, pid.value)             # PROCESS_QUERY_LIMITED_INFORMATION
        if not h:
            return None
        try:
            buf, size = ctypes.create_unicode_buffer(32768), w.DWORD(32768)
            ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
        finally:
            k.CloseHandle(h)
        return (buf.value, (p.x, p.y, p.x + r.right, p.y + r.bottom)) if ok and r.right > 300 and r.bottom > 300 else None
    finally:
        if old:
            u.SetThreadDpiAwarenessContext(ctypes.c_void_p(old))


class Grabber:
    """Bildschirmausschnitt wiederholt aufnehmen (GDI). Gleicher Speicher für alle Bilder: rund viermal so schnell wie
    Pillow. grab() liefert eine Ansicht darauf - vor dem nächsten Aufruf kopieren oder verkleinern."""

    def __init__(self, np=None):                         # ohne numpy nur image()
        import ctypes
        from ctypes import wintypes as w
        self.np, self.c, self.size, self.bmp, self.view = np, ctypes, None, None, None
        self.u, self.g = u, g = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32")
        u.GetDC.restype = g.CreateCompatibleDC.restype = w.HDC
        u.GetDC.argtypes = [w.HWND]
        u.ReleaseDC.argtypes = [w.HWND, w.HDC]
        u.SetThreadDpiAwarenessContext.restype = ctypes.c_void_p
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        g.CreateCompatibleDC.argtypes = g.DeleteDC.argtypes = [w.HDC]
        g.CreateDIBSection.restype = w.HBITMAP
        g.CreateDIBSection.argtypes = [w.HDC, ctypes.c_void_p, w.UINT, ctypes.POINTER(ctypes.c_void_p), w.HANDLE, w.DWORD]
        g.SelectObject.restype = w.HGDIOBJ
        g.SelectObject.argtypes = [w.HDC, w.HGDIOBJ]
        g.DeleteObject.argtypes = [w.HGDIOBJ]
        g.BitBlt.argtypes = [w.HDC] + [ctypes.c_int] * 4 + [w.HDC, ctypes.c_int, ctypes.c_int, w.DWORD]
        self.old_dpi = u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))   # echte Pixel, nur für diesen Thread
        self.screen = u.GetDC(None)
        self.dc = g.CreateCompatibleDC(self.screen)

    def grab(self, box):
        c, (x, y, r, b) = self.c, box
        w, h = r - x, b - y
        if (w, h) != self.size:
            self._free()
            head = (c.c_uint32 * 10)(40, w, -h & 0xFFFFFFFF, 1 | 32 << 16)   # BITMAPINFOHEADER, 32 Bit, oben zuerst
            bits = c.c_void_p()
            self.bmp = self.g.CreateDIBSection(self.screen, head, 0, c.byref(bits), None, 0)
            if not self.bmp:
                raise OSError("CreateDIBSection")
            self.first = self.g.SelectObject(self.dc, self.bmp)
            self.bits, self.size = bits, (w, h)
            self.view = self.np and self.np.ctypeslib.as_array(c.cast(bits, c.POINTER(c.c_uint8)), (h, w, 4))
        if not self.g.BitBlt(self.dc, 0, 0, w, h, self.screen, x, y, 0x00CC0020):   # SRCCOPY
            raise OSError("BitBlt")
        self.g.GdiFlush()
        return self.view

    def image(self, box):
        """Wie grab(), als eigenes Pillow-Bild."""
        from PIL import Image
        self.grab(box)
        return Image.frombuffer("RGB", self.size, self.c.string_at(self.bits, self.size[0] * self.size[1] * 4), "raw", "BGRX", 0, 1)

    def _free(self):
        self.view = None
        if self.bmp:
            self.g.SelectObject(self.dc, self.first)
            self.g.DeleteObject(self.bmp)
            self.bmp = None

    def close(self):
        self._free()
        self.g.DeleteDC(self.dc)
        self.u.ReleaseDC(None, self.screen)
        if self.old_dpi:
            self.u.SetThreadDpiAwarenessContext(self.c.c_void_p(self.old_dpi))


# ---------------------------------------------------------------- Hub

class Look:
    """Eine Bilderserie nach einem Druck auf die Kartentaste."""

    def __init__(self):
        self.frames = []
        self.stop, self.done = threading.Event(), threading.Event()        # Aufnahme beenden / ist beendet
        self.closed = threading.Event()                                    # Karte schon wieder zu
        self.best = {}                                                     # Fehlt die Figur? -> (Punkte, Bild, Bereich der Karte) mit den meisten Punkten
        self.shot = None                                                   # am Ende davon das zum Ergebnis passende: (JPEG, [Breite, Höhe], Bereich)
        self.stale = threading.Event()                                     # überholt, bevor die Auswertung begann


class MapFollow:
    def __init__(self, bridge, rules=RULES, store=STORE):
        self.bridge, self.store = bridge, Path(store)
        self.pool = ThreadPoolExecutor(1, "karte")       # Einlesen
        self.eye = ThreadPoolExecutor(1, "kartenblick")  # Spielbilder: wartet nicht auf das Einlesen
        self.libs = None        # (cv2, numpy), beim ersten Bedarf geladen
        self.said = None        # warum das nicht ging, steht einmal im Log
        self.refs = {}          # (slug, karte) -> Reference
        self.shots = {}         # ws -> {"key", "parts"}: laufende Aufnahme
        self.fails = {}         # (slug, karte) -> vergebliche Versuche seit dem Start
        self.tours = {}         # ws -> {"game", "home", "next", "todo"}: übrige Karten des Spiels einlesen
        self.opened = {}        # (slug, karte) -> so oft zum Einlesen geöffnet
        self.hand = set()       # Spiele, bei denen der Nutzer beim Einlesen selbst eine andere Karte gewählt hat
        self.later = {}         # ws -> Task: unterbrochenes Einlesen fortsetzen, wenn Ruhe ist
        self.queues = {}        # ws -> (Warteschlange, Task): der Steuerkanal selbst wartet nie auf Bilder
        self.last = None        # (Zeitpunkt, map_pos-Nachricht)
        self.lessons = Lessons("map")
        self.windows = set()    # Fenster am PC (pcview.py), die gerade eine Karte offen haben
        try:
            self.rules = validate_rules(json.loads(Path(rules).read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            log.error("Karte folgt nicht: %s", e)
            self.rules = {}
        self.own = None         # {slug: Regel für das eigene Zeichen, vom Nutzer angelernt}, None = noch nicht gelesen
        self.learned()

    def learned(self):
        """Angelernte Zeichen. Ist die Datei gerade gesperrt, leer für jetzt und beim nächsten Mal ein neuer Versuch."""
        if self.own is None:
            p = self.store / OWN
            try:
                own = json.loads(p.read_text(encoding="utf-8"))
                rules = validate_rules({"default": {"key": "M", "player": None}, "games": {s: {"player": r} for s, r in own.items()}})
                self.own = {s: r["player"] for s, r in rules.items() if s}
            except FileNotFoundError:
                self.own = {}
            except (ValueError, AttributeError) as e:
                log.error("Angelernte Zeichen nicht lesbar, beiseitegelegt: %s", e)
                with contextlib.suppress(OSError):
                    os.replace(p, p.with_name("eigene-kaputt.json"))
                    self.own = {}
            except OSError as e:
                log.error("Angelernte Zeichen gerade nicht lesbar: %s", e)
        return self.own or {}

    def rule(self, slug):
        r, own = self.rules.get(slug, self.rules[None]), self.learned()
        return {**r, "player": own[slug]} if slug in own else r

    async def work(self, fn, *args, pool=None):
        return await asyncio.get_running_loop().run_in_executor(pool or self.pool, fn, *args)

    def installed(self):
        return bool(self.rules) and (LIB / "cv2").is_dir()

    def _libs(self):
        if self.libs is None:
            self.libs = libs()
            if self.libs is None:
                why = LOCKED % "tools\\mapfollow" if locked(LIB / "cv2") or locked(LIB / "numpy") else "OpenCV nicht ladbar (install.ps1 -MapFollow)"
                if why != self.said:                     # die Kisten fragen alle zwei Sekunden nach
                    self.said = why
                    log.warning("Karte folgt nicht: %s", why)
        return self.libs

    def path(self, key):
        return self.store / f"{key[0]}--{key[1]}.npz"

    def free(self):
        """Kein Spiel läuft: Die großen Karten belegen über 100 MB, geladen sind sie in gut einer Sekunde."""
        for key, ref in list(self.refs.items()):
            if getattr(ref, "size", None) is not None and ref.matcher is not None:
                self.refs[key] = Reference(ref.cv, ref.np, ref.pts, None, ref.unit, ref.size)

    def _ref(self, key):
        r = self.refs.get(key)
        if isinstance(r, Reference) and r.desc is None and r.matcher is None:
            self.refs.pop(key, None)                     # nach free()
        if key not in self.refs and self.path(key).exists() and self._libs():
            try:
                self.refs[key] = Reference.load(*self.libs, self.path(key))
            except Exception as e:  # noqa: BLE001 - kaputt oder alt: neu einlesen
                log.info("Vergleichsdaten %s unbrauchbar (%s)", "/".join(key), e)
                if isinstance(e, TooOld):                # sonst gilt die Karte im Menü als eingelesen
                    with contextlib.suppress(OSError):
                        self.path(key).unlink()
        return self.refs.get(key)

    # -------- Nachrichten der Karten-Kachel
    def submit(self, ws, msg):
        """Vom Steuerkanal: einreihen, der Reihe nach abarbeiten."""
        if msg["t"] == "map_closed":
            return self.gone(ws)
        if self.on_pc(ws) and parse_url(msg.get("url")):
            self.windows.add(ws)
        if ws not in self.queues:
            q = asyncio.Queue(QUEUE)
            self.queues[ws] = q, asyncio.ensure_future(self._serve(ws, q))
        try:
            self.queues[ws][0].put_nowait(msg)
        except asyncio.QueueFull:
            log.warning("Karte: zu viele Nachrichten, verworfen")      # fällt am Ende auf: Anzahl der Bilder stimmt nicht

    def on_pc(self, ws):
        return self.bridge.ctl_device.get(ws) == pcview.DEV

    def watching(self):
        """Zeigt jemand die Position? Jedes Tablet, das Fenster am PC nur mit offener Karte."""
        return bool(pcview.tablets(self.bridge) or self.windows)

    async def _serve(self, ws, q):
        while True:
            msg = await q.get()
            try:
                await self.on_message(ws, msg)
            except ConnectionClosed:             # kurz getrennt: Die Karte kann nichts dafür
                self.shots.pop(ws, None)
            except Exception as e:  # noqa: BLE001 - z. B. Platte voll: Karte überspringen, Verbindung behalten
                key = parse_url(msg.get("url"))
                log.error("Karte %s: %s: %s", "/".join(key or ("?",)), e.__class__.__name__, e)
                self.shots.pop(ws, None)
                self.tours.pop(ws, None)         # sonst stünde für immer „Liest …“ da
                self.fails[key] = MAX_FAILS
                await self.tell()

    async def on_message(self, ws, msg):
        if not self.installed():
            return
        if msg["t"] == "map_missing":
            return await self.missing(ws, msg)
        key = parse_url(msg.get("url"))
        if key:
            try:
                await self.handle(ws, key, msg)
            finally:
                if msg["t"] != "map_shot":
                    await self.tell()

    # -------- Kartenmenü: „1 von 4 eingelesen“
    def state(self, ws):
        """Spiele, denen Karten fehlen, und was dieses Tablet gerade einliest."""
        busy = ws in self.shots or ws in self.tours
        games, now = {}, (self.shots.get(ws) or {}).get("key") or (self.tours.get(ws) or {}).get("next")
        for g in self.bridge.profiles.map_games() if self.installed() else ():
            maps = {k: m["name"] for m in g["maps"] if (k := parse_url(m["url"]))}
            have = sum(self.path(k).exists() for k in maps)
            if have < len(maps) and (len(maps) > 1 or any(self.fails.get(k) for k in maps)):
                games[g["id"]] = {"have": have, "all": len(maps), "now": maps.get(now), "busy": busy}
        return {"t": "map_state", "games": games}

    async def tell(self):
        for ws in list(self.bridge.ctl_clients):
            try:
                await ws.send(json.dumps(self.state(ws)))
            except ConnectionClosed:
                pass

    async def missing(self, ws, msg):
        """Knopf am Tablet: alle fehlenden Karten eines Spiels einlesen, auch die, bei denen es schon aufgegeben hat. Läuft das Spiel nicht, geht es auch."""
        gid = msg.get("game")
        g = self.bridge.profiles.game(gid) if isinstance(gid, str) else None
        maps = {k: m["url"] for m in (g or {}).get("maps", []) if (k := parse_url(m["url"]))}
        todo = [k for k in maps if not self.path(k).exists()]
        if not todo or ws in self.shots:
            return await self.tell()
        self.hand.discard(gid)
        for k in todo:
            self.fails.pop(k, None)
            self.opened.pop(k, None)
        shown = parse_url(msg.get("url"))
        # Danach steht wieder die Karte von vorher da, auch die eines anderen Spiels
        back, home = next(((o["id"], (shown, x["url"])) for o in [g] + self.bridge.profiles.map_games() for x in o["maps"]
                           if shown and parse_url(x["url"]) == shown), (gid, next(iter(maps.items()))))
        todo.sort(key=lambda k: k != shown)              # die gezeigte zuerst, sie steht schon
        self.tours[ws] = {"game": gid, "home": home, "back": back, "todo": [(k, maps[k]) for k in todo], "next": None}
        if todo[0] == shown:
            self.tours[ws].update(next=shown, todo=self.tours[ws]["todo"][1:])
            await self.handle(ws, shown, {"t": "map_ready", "url": maps[shown]})
        else:
            await self.tour(ws, *home)
        await self.tell()

    def watch(self, ws, job):
        """Bricht das Tablet eine Aufnahme ab, ohne es zu melden, stünde sonst für immer „Liest …“ da."""
        async def look():
            if self.shots.get(ws) is not job:
                return
            if time.monotonic() - job["at"] < LOAD_S:
                return self.watch(ws, job)
            log.warning("Karte %s: Aufnahme abgerissen, das Tablet meldet sich nicht mehr (%s Durchgang, %d Bilder)", "/".join(job["key"]),
                        "genauer" if job.get("fine") else "erster", len(job["parts"]))
            del self.shots[ws]
            self.tours.pop(ws, None)
            self.fails[job["key"]] = self.fails.get(job["key"], 0) + 1
            await self.tell()
        asyncio.get_running_loop().call_later(max(0.01, job["at"] + LOAD_S - time.monotonic()), lambda: asyncio.ensure_future(look()))

    async def stuck(self, ws, t, key):
        """Die Karte lädt nicht (Internet weg, Kachel zu): nicht ewig „Liest …“ anzeigen."""
        if self.tours.get(ws) is t and t["next"] == key and ws not in self.shots:
            log.warning("Karte %s: lädt am Tablet nicht, Einlesen beendet", "/".join(key))
            del self.tours[ws]
            await self.tell()

    async def handle(self, ws, key, msg):
        t = msg["t"]
        if t == "map_ready":
            self.shots.pop(ws, None)
            self.hand &= {self.bridge.game}              # gilt, solange dieses Spiel läuft
            if ws in self.later:
                self.later.pop(ws).cancel()
            tour = self.tours.get(ws)
            if tour and tour["next"] != key:
                del self.tours[ws]
                if not (self.last and parse_url(self.last[1]["url"]) == key):      # von Hand gewechselt: nicht dazwischenfunken
                    self.hand.add(tour["game"])
            if not await self.work(self._libs):
                self.tours.pop(ws, None)
                return
            if await self.work(self._ref, key) is None:
                if msg.get("hidden") is True:            # verdecktes Fenster am PC: meldet sich wieder, sobald es zu sehen ist
                    return
                if self.fails.get(key, 0) < MAX_FAILS:
                    self.shots[ws] = {"key": key, "parts": [], "at": time.monotonic()}
                    self.watch(ws, self.shots[ws])
                    await ws.send(json.dumps({"t": "map_scan", "url": msg["url"]}))
                return
            if ws in self.tours:                         # inzwischen eingelesen, etwa von einem zweiten Tablet
                return await self.tour(ws, key, msg["url"])
            if self.bridge.game not in self.hand:
                self.later[ws] = asyncio.ensure_future(self.resume(ws, key, msg["url"]))
            if self.last and time.monotonic() - self.last[0] < KEEP_S and parse_url(self.last[1]["url"]) == key:
                await ws.send(json.dumps(dict(self.last[1], old=True)))
            return
        job = self.shots.get(ws)
        if not job or job["key"] != key:
            return
        job["at"] = time.monotonic()
        fine = job.get("fine", 0)
        if t == "map_shot" and len(job["parts"]) < MAX_SHOTS[bool(fine)]:
            try:
                job["parts"].append(await self.work(shot_features, *self.libs, msg, bool(fine)))
            except ValueError as e:
                log.warning("Karte %s: Aufnahme verworfen (%s)", "/".join(key), e)
        elif t == "map_scanned":
            self.shots.pop(ws, None)
            ok = False
            if msg.get("err"):
                log.warning("Karte %s: Einlesen abgebrochen", "/".join(key))
            elif msg.get("n") != len(job["parts"]):      # Lücke (z. B. Verbindung kurz weg): keine Teilkarte behalten
                log.warning("Karte %s: unvollständig eingelesen", "/".join(key))
            else:
                ok = await self.work(self._finish, key, job["parts"], bool(fine))
                if isinstance(ok, float):                # zart gezeichnet: gleich noch einmal, näher
                    self.shots[ws] = again = {"key": key, "parts": [], "at": time.monotonic(), "fine": ok}
                    self.watch(ws, again)
                    await asyncio.sleep(AGAIN_S)
                    if self.shots.get(ws) is again:
                        await ws.send(json.dumps({"t": "map_scan", "url": msg["url"], "fine": ok}))
                    return
                if ok and msg.get("cut"):
                    log.warning("Karte %s: sehr groß, der Rand fehlt", "/".join(key))
            if not ok:
                self.fails[key] = self.fails.get(key, 0) + 1
            await self.tour(ws, key, msg["url"])

    async def resume(self, ws, key, url):
        """Wer beim Einlesen der übrigen Karten im Spiel die Karte öffnet, unterbricht es. Später weitermachen, sonst fehlen sie für immer."""
        wait = QUIET_S
        while wait > 0:
            await asyncio.sleep(wait)
            wait = self.last[0] + QUIET_S - time.monotonic() if self.last else 0
        if ws not in self.shots and ws not in self.tours:
            try:
                await self.tour(ws, key, url)
            except ConnectionClosed:
                pass
            except Exception as e:  # noqa: BLE001 - läuft allein, sonst erfährt es niemand
                log.error("Karte %s: %s: %s", "/".join(key), e.__class__.__name__, e)

    async def tour(self, ws, key, url):
        """Eine Karte ist eingelesen: die übrigen des laufenden Spiels laden, am Ende zurück zur ersten."""
        t = self.tours.get(ws)
        if t is None:
            if self.on_pc(ws):                           # am PC nur die Karte, die offen ist
                return
            act = self.active()
            if not act or act[0] in self.hand or key not in act[2] or len(act[2]) > TOUR_MAX:
                return
            t = {"game": act[0], "home": (key, act[2][key]),
                 "todo": [(k, u) for k, u in act[2].items() if k != key and not self.path(k).exists() and not self.fails.get(k)
                          and self.opened.get(k, 0) < MAX_FAILS]}
            if not t["todo"]:
                return
            self.tours[ws] = t
        last = not t["todo"]
        k, u = t["home"] if last else t["todo"].pop(0)
        t["next"] = k
        if last:
            del self.tours[ws]
        else:
            asyncio.get_running_loop().call_later(LOAD_S, lambda: asyncio.ensure_future(self.stuck(ws, t, k)))
            self.opened[k] = self.opened.get(k, 0) + 1       # lädt sie nie, nicht ewig versuchen
        await ws.send(json.dumps({"t": "map_open", "game": t.get("back", t["game"]) if last else t["game"], "url": u}))
        await self.tell()

    def _finish(self, key, parts, fine=False):
        """Vergleichsdaten speichern -> geklappt, oder um wie viele Zoomstufen näher die Karte noch einmal aufzunehmen ist."""
        cv, np = self.libs
        shots, parts = len(parts), [p for p in parts if len(p[0])]
        if not fine and shots and sum(len(p[0]) for p in parts) < FAINT * shots:
            closer = round(min(2.0, math.log2(FINE_SHOTS / shots) / 2), 2)
            if closer >= 0.5:
                log.info("Karte %s: zart gezeichnet, wird genauer eingelesen", "/".join(key))
                return closer
        if sum(len(p[0]) for p in parts) < 200:
            log.warning("Karte %s: zu wenig zu erkennen", "/".join(key))
            return False
        ref = Reference(cv, np, np.concatenate([p[0] for p in parts]), np.concatenate([p[1] for p in parts]), parts[0][2],
                        np.concatenate([p[3] for p in parts]) if fine else None)
        ref.save(self.path(key), shots)
        self.refs[key] = ref
        log.info("Karte %s eingelesen: %d Bilder, %d Merkmale", "/".join(key), len(parts), len(ref.pts))
        return True

    def gone(self, ws):
        self.windows.discard(ws)
        if ws in self.queues:
            self.queues.pop(ws)[1].cancel()
        self.shots.pop(ws, None)
        self.tours.pop(ws, None)
        if ws in self.later:
            self.later.pop(ws).cancel()

    # -------- Spiel
    def active(self):
        """(Spiel-id, Regel, {karte: url}) des laufenden Spiels oder None."""
        gid = self.bridge.game
        g = self.bridge.profiles.game(gid) if gid else None
        found = {}
        for m in (g or {}).get("maps", []):
            key = parse_url(m["url"])
            if key:
                found.setdefault(key[0], {})[key] = m["url"]
        if not found:
            return None
        slug = next(iter(found))
        return gid, self.rule(slug), found[slug]

    def _is_game(self, gid, exe):
        p = self.bridge.profiles
        return bool(gid) and (p.detect({os.path.basename(exe).lower()}) == gid or p.match_library([exe]) == gid)

    def _capture(self, gid, look):
        """Bilder aufnehmen, bis die Zeit um ist, stop gesetzt wird oder das Spiel nicht mehr vorn ist (eigener Thread)."""
        t0, cam = time.monotonic(), None
        try:
            cv, np = self._libs()
            cam = Grabber(np)
            while not look.stop.is_set() and time.monotonic() - t0 < BURST_S:
                win = foreground()
                if not win or not self._is_game(gid, win[0]):
                    return
                t = time.monotonic() - t0
                img = cam.grab(win[1])
                f = min(1.0, FRAME_H / img.shape[0])
                small = cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA) if f < 1 else img
                look.frames.append((t, cv.cvtColor(small, cv.COLOR_BGRA2BGR)))      # eigener Speicher
                look.stop.wait(max(0.0, FRAME_S[t > OPEN_S] - (time.monotonic() - t0 - t)))
        except Exception as e:  # noqa: BLE001 - z. B. Bildschirm gesperrt
            log.info("Spielbild nicht lesbar: %s", e)
        finally:
            if cam:
                cam.close()
            look.done.set()

    def look(self, rule, urls, look):
        """Bilderserie auswerten (blockierend, während sie noch wächst) -> Treffer wie position() oder None."""
        try:
            refs = {} if look.stale.is_set() else {k: r for k in urls if (r := self._ref(k))}
            if not refs:
                return None

            def find(img):
                hit = position(*self.libs, img, refs, rule["player"])
                if hit and hit["n"] >= look.best.get(lacks(hit), (0,))[0]:
                    look.best[lacks(hit)] = hit["n"], img, hit["area"]
                return hit
            hit = evaluate(look.frames, look.done, look.closed, find)
            if hit:                              # gleich hier: missed() darf nicht warten, sonst überholt es eine neuere Serie
                _, img, area = look.best[lacks(hit)]
                cv = self.libs[0]
                look.shot = cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 95])[1].tobytes(), [img.shape[1], img.shape[0]], area
            return hit
        finally:
            look.stop.set()
            look.done.wait(2)
            look.frames.clear()
            look.best.clear()

    # -------- Anlernen: Der Nutzer zeigt am Tablet auf einem Standbild sein Zeichen. Angeboten, wo es nicht von selbst gefunden wird, sonst ein
    # kleiner Knopf auf der Karte: Vielleicht ist das Gefundene falsch
    async def missed(self, gid, rule, look, hit):
        was = self.teachable(gid), self.again(gid)
        if look.shot:
            jpg, size, area = look.shot
            more = {"area": area, "slug": hit["map"][0], "known": rule["player"] is not None}
            if lacks(hit):
                self.lessons.miss(gid, jpg, size, **more)
                self.lessons.last[gid] = self.lessons.lost[gid]
            else:
                self.lessons.found(gid, jpg, size, **more)
        look.shot = None
        if was != (self.teachable(gid), self.again(gid)):
            await self.bridge.keep.moved()

    def again(self, gid):
        """Gibt es ein Bild, auf dem der Nutzer sein Zeichen neu zeigen kann?"""
        return gid in self.lessons.last

    def teachable(self, gid):
        """Fehlt die eigene Position, und lässt sich das ändern? Mit bekanntem Zeichen erst beim zweiten Mal: Manchmal liegt nur etwas darüber."""
        lost = self.lessons.lost.get(gid)
        return bool(lost) and (not lost["known"] or lost["n"] >= 2)

    async def learn(self, gid, msg):
        """Nachricht der Seite -> Antwort, siehe Lessons.answer."""
        async def find(x, at):
            def look():
                cv, np = self.libs
                return teach(cv, np, cv.imdecode(np.frombuffer(x["jpg"], np.uint8), cv.IMREAD_COLOR), at, x["area"])
            w, h = x["size"]
            return [(rule, {"mark": [float(cx / w), float(cy / h), float(r / h)]}) for rule, (cx, cy, r) in await self.work(look, pool=self.eye)]

        async def keep(x, rule):
            own = {**self.learned(), x["slug"]: rule}
            if self.own is None:                 # Datei gesperrt: Schreiben löschte alles früher Gelernte
                raise OSError("angelernte Zeichen gerade nicht lesbar")
            await self.work(self._keep_own, own)
            self.own = own
            log.info("Eigenes Zeichen auf %s angelernt: %s", x["slug"], rule)
        out = await self.lessons.answer(gid, msg, self.teachable(gid), find, keep)
        if out.get("why") == "learned":
            await self.bridge.keep.moved()
        return out

    def _keep_own(self, own):
        self.store.mkdir(parents=True, exist_ok=True)
        tmp = self.store / (OWN + ".tmp")
        tmp.write_text(json.dumps(own, indent=1), encoding="utf-8")
        os.replace(tmp, self.store / OWN)

    def here(self, gid):
        """Ist die eigene Position in diesem Spiel frisch genug für „In der Nähe“?"""
        return bool(self.last and self.last[1]["game"] == gid and time.monotonic() - self.last[0] < NEAR_S)

    def near(self, at, share=0.1):
        """Entfernung einer Stelle {url, lng, lat} von der letzten eigenen Position, wenn sie höchstens share der
        Kartenbreite beträgt, sonst None."""
        key = parse_url(at["url"])
        here = self.last and self.last[1]
        ref = self.refs.get(key)
        if not here or not ref or parse_url(here["url"]) != key:
            return None
        d = math.hypot(at["lng"] - here["lng"], y_of(at["lat"]) - y_of(here["lat"]))
        return d if d <= share * ref.span() else None

    async def follow(self, gid, rule, urls, look=None):
        """Kartentaste gedrückt: sofort aufnehmen, Position suchen und senden."""
        t0, look = time.monotonic(), look or Look()
        threading.Thread(target=self._capture, args=(gid, look), daemon=True).start()
        hit = await self.work(self.look, rule, urls, look, pool=self.eye)
        if not hit:
            return False
        await self.missed(gid, rule, look, hit)
        if "x" not in hit:
            log.info("Karte erkannt, eigene Position nicht eindeutig (%d Punkte)", hit["n"])
            return False
        msg = {"t": "map_pos", "id": int(time.time() * 1000), "game": gid, "url": urls[hit["map"]],
               "lng": round(hit["x"], 7), "lat": round(lat_of(hit["y"]), 7)}
        if hit["dir"] is not None:
            msg["dir"] = round(hit["dir"])
        if hit.get("view"):
            msg["view"] = True
        self.last = (time.monotonic(), msg)
        await self.bridge.keep.moved()
        log.info("Position auf %s nach %.1f s (%d Punkte)", hit["map"][1], time.monotonic() - t0, hit["n"])
        await self.bridge.ctl_send(msg, lambda ws: ws in self.windows or self.bridge.map_game(self.bridge.ctl_device.get(ws)) == gid)     # nicht, wo ein anderes Spiel gewählt ist
        return True

    async def run(self, interval=0.03):
        """Kartentaste des laufenden Spiels beobachten - nur diese eine und nur, wenn ein Spiel mit Map-Genie-Karte läuft."""
        was, job, act, checked = True, None, None, 0.0
        look, past = None, []                    # past: frühere Serien, die vielleicht noch auf die Auswertung warten
        while True:
            try:
                now = time.monotonic()
                if now - checked > 2:
                    checked, act = now, self.active() if self.installed() and self.watching() else None
                    if act and not self.libs and not await self.work(self._libs):   # vor dem ersten Druck bereit
                        act, checked = None, now + 600
                if not act:
                    was = True
                    if not job or job.done():
                        self.free()
                    await asyncio.sleep(1)
                    continue
                down = key_down(VK[act[1]["key"]])
                if down and not was:
                    if job and not job.done() and not look.done.is_set():
                        look.closed.set()        # schon wieder zu: nichts mehr aufnehmen, aber fertig auswerten
                        look.stop.set()
                    # Läuft die Auswertung der vorigen Serie noch, rechnet sie zu Ende (höchstens LATE Bilder ohne Treffer). Die neue wird
                    # sofort aufgenommen: Ob ein Druck die Karte öffnet oder schließt, zeigen erst die Bilder.
                    past = [k for k in past if not k.done.is_set() or k.frames]
                    for k in past:               # öfter gedrückt, als gerechnet werden kann: Nur die letzten zwei zählen noch
                        k.stale.set()
                    past += [look] if look else []
                    look = Look()
                    job = asyncio.ensure_future(self.follow(*act, look))
                    job.add_done_callback(lambda t: t.cancelled() or (e := t.exception()) is None
                                          or log.error("Karte: %s", e))
                was = down
            except Exception as e:  # noqa: BLE001
                log.error("Karte: %s", e)
                await asyncio.sleep(5)
            await asyncio.sleep(interval)
