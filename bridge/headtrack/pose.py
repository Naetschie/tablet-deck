"""Kopfhaltung -> Blickwinkel fürs Spiel: Nullstellung, Glättung, Kennlinie. Nur Standardbibliothek (Tests ohne Kamera).

Eingang ist die Drehmatrix des Gesichts (3x3, Kamera-Koordinaten), Ausgang (yaw, pitch) in Grad für opentrack.
Die Kamera steht schräg unter dem Bildschirm: Gerechnet wird deshalb immer relativ zur Nullstellung.
"""
import math
import threading

# Werte aus dem Test im Spiel (21.12.2026). config.json "headtracking": {"yaw": 4.2, ...} überschreibt einzelne.
DEFAULTS = {
    "yaw": 4.2, "pitch": 3.5, "down": 6.0,      # Steigung weit außen: seitlich, nach oben, nach unten (Panels)
    "raw": 5.0, "raw_down": 3.0, "soft": 5.0,   # bis raw Grad 1:1, danach stufenloser Übergang (soft = Breite)
    "cut": 1.2, "beta": 0.06,                   # One-Euro-Filter: Grundglättung (Hz), Öffnung bei Tempo
    "still": 4.0, "near": 9.0, "near_down": 5.0, "tau": 6.0,   # Mitte nachführen: ruhig (Grad/s), Bereich, Zeit (s)
}
MAX_YAW, MAX_PITCH = 150.0, 80.0
ZERO_FRAMES, ZERO_SPAN = 30, 2.5    # Nullstellung: so viele Bilder in Folge, Kopf darin höchstens so viel bewegt


def settings(cfg):
    """DEFAULTS mit den gültigen Werten aus config.json. Ungültiges wird übergangen."""
    out = dict(DEFAULTS)
    for k, v in (cfg.items() if isinstance(cfg, dict) else ()):
        if k in out and type(v) in (int, float) and math.isfinite(v) and 0 <= v <= 100:
            out[k] = float(v)
    out["soft"] = max(out["soft"], 0.1)
    out["cut"] = max(out["cut"], 0.01)
    return out


def curve(v, k, soft, limit, raw):
    """Bis raw Grad genau 1:1, danach wächst die Steigung ohne Sprung von 1 auf k."""
    a = abs(v)
    d = max(0.0, a - raw)
    return math.copysign(min(limit, a + ((k - 1) * d * d / (d + soft) if d else 0.0)), v)


class Euro:
    """One-Euro-Filter: ruhiger Kopf = stark glätten, schnelle Drehung = kaum Verzug."""

    def __init__(self):
        self.x, self.d = None, 0.0

    def __call__(self, v, dt, cut, beta):
        if self.x is None:
            self.x = v
            return v
        def alpha(fc):
            return 1 / (1 + 1 / (2 * math.pi * fc * dt))
        self.d += alpha(1.0) * ((v - self.x) / dt - self.d)
        self.x += alpha(cut + beta * abs(self.d)) * (v - self.x)
        return self.x


def _col(m, j):
    return [m[0][j], m[1][j], m[2][j]]


def _unit(v):
    n = math.sqrt(sum(x * x for x in v))
    if n < 1e-6:
        raise ValueError("keine Drehung")
    return [x / n for x in v]


def _cross(a, b):
    return [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]]


def rotation(m):
    """Obere 3x3 einer (skalierten, evtl. gemittelten) Matrix als saubere Drehung; Blickrichtung (z) führt."""
    z = _unit(_col(m, 2))
    y = _col(m, 1)
    dot = sum(a * b for a, b in zip(y, z))
    y = _unit([a - dot * b for a, b in zip(y, z)])
    x = _cross(y, z)
    return [[x[i], y[i], z[i]] for i in range(3)]


def _yaw_pitch(m):
    return (math.degrees(math.atan2(m[0][2], m[2][2])),
            math.degrees(math.asin(max(-1.0, min(1.0, -m[1][2])))))


def upright(m):
    """Um wie viele Grad (0, 90, 180, 270) das Bild noch gedreht werden muss, damit das Gesicht aufrecht steht."""
    r = rotation(m)
    return round(math.degrees(math.atan2(r[1][0], r[1][1])) / 90) * 90 % 360


class Tracker:
    """Ein Bild nach dem anderen: feed(Matrix, Sekunden) -> (yaw, pitch) oder None, solange die Mitte fehlt."""

    def __init__(self, cfg=None):
        self.t = settings(cfg)
        self._lock = threading.Lock()     # „Zentrieren“ kommt aus einem anderen Thread als die Bilder
        self.center()

    def center(self):
        """Neu nullen, sobald der Kopf etwa eine Sekunde ruhig ist."""
        with self._lock:
            self.zero, self._frames, self._mats = None, [], []

    def _find_zero(self, r):
        self._frames = (self._frames + [_yaw_pitch(r)])[-ZERO_FRAMES:]
        self._mats = (self._mats + [r])[-ZERO_FRAMES:]
        if len(self._frames) < ZERO_FRAMES or any(
                max(f[i] for f in self._frames) - min(f[i] for f in self._frames) >= ZERO_SPAN for i in (0, 1)):
            return False
        n = len(self._mats)
        self.zero = rotation([[sum(m[i][j] for m in self._mats) / n for j in range(3)] for i in range(3)])
        self._fy, self._fp = Euro(), Euro()
        self._last, self._prev, self.drift = None, (0.0, 0.0), [0.0, 0.0]
        return True

    def feed(self, m, now):
        with self._lock:
            return self._feed(m, now)

    def _feed(self, m, now):
        r = rotation(m)
        if self.zero is None and not self._find_zero(r):
            return None
        t, z = self.t, self.zero
        rel = [[sum(z[k][i] * r[k][j] for k in range(3)) for j in range(3)] for i in range(3)]   # zero^T * r
        yaw, pitch = _yaw_pitch(rel)                                                       # pitch > 0 = nach unten
        dt = min(0.2, max(0.005, now - self._last)) if self._last is not None else 0.033
        self._last = now
        yaw, pitch = self._fy(yaw, dt, t["cut"], t["beta"]), self._fp(pitch, dt, t["cut"], t["beta"])
        # Mitte langsam nachführen (andere Sitzhaltung), solange der Kopf ruhig und fast geradeaus ist. Nach unten
        # enger, sonst wandert sie beim Blick auf die unteren Panels mit.
        calm = abs(yaw - self._prev[0]) < t["still"] * dt and abs(pitch - self._prev[1]) < t["still"] * dt
        self._prev = (yaw, pitch)
        dy, dp = yaw - self.drift[0], pitch - self.drift[1]
        if calm and t["tau"] and abs(dy) < t["near"] and -t["near"] < dp < t["near_down"]:
            self.drift[0] += dy * dt / t["tau"]
            self.drift[1] += dp * dt / t["tau"]
            dy, dp = yaw - self.drift[0], pitch - self.drift[1]
        down = dp > 0
        return (-curve(dy, t["yaw"], t["soft"], MAX_YAW, t["raw"]),
                -curve(dp, t["down" if down else "pitch"], t["soft"], MAX_PITCH, t["raw_down" if down else "raw"]))


class Blend:
    """Blendet zwischen zwei Bildern (30/s) weich über. Ohne neue Bilder: Blick kurz halten, dann zur Mitte."""
    HOLD_S, HOME_S = 1.5, 0.6

    def __init__(self):
        self.a = self.b = None
        self.t = 0.0          # Beginn der laufenden Überblendung
        self.last = -1e9      # letztes Bild mit Gesicht
        self.d = 0.033
        self.paused, self.t_pause = False, -1e9

    def pause(self, on, now):
        """Zu Fuß: Blick weich zur Mitte und dort lassen; im Sitz weich zurück."""
        if on != self.paused:
            done = min(1.0, (now - self.t_pause) / self.HOME_S)      # mitten im Übergang: von dort weiter
            self.paused, self.t_pause = on, now - (1 - done) * self.HOME_S

    def put(self, v, now):
        if self.b is None:
            self.a = v
        else:
            self.a = self._look(now)
            gap = now - self.last
            if gap > 0.3:
                self.d = 0.3            # nach einer Lücke nicht springen
            elif self.d > 0.1:
                self.d = 0.033          # Lücke vorbei
            else:
                self.d += 0.2 * (min(0.06, max(0.02, gap)) - self.d)
        self.b, self.t, self.last = v, now, now

    def at(self, now):
        if self.b is None:
            return None
        w = min(1.0, max(0.0, (now - self.t_pause) / self.HOME_S))
        w = 1 - w if self.paused else w
        return tuple(x * w for x in self._look(now))

    def _look(self, now):
        f = min(1.0, max(0.0, (now - self.t) / self.d))
        v = tuple(x + (y - x) * f for x, y in zip(self.a, self.b))
        idle = now - self.last - self.HOLD_S
        if idle <= 0:
            return v
        g = max(0.0, 1 - idle / self.HOME_S)
        return tuple(x * g for x in v)

    def release(self, now):
        """Kamera aus: gleich zur Mitte statt erst nach HOLD_S (sonst bleibt der Blick im Spiel schräg stehen)."""
        self.last = min(self.last, now - self.HOLD_S)
