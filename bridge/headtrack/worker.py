"""Kopfhaltung aus den Kamerabildern des Tablets (eigener Prozess in tools/headtrack/venv, gestartet vom Hub).

Tablet (HeadCam.java) -> TCP 127.0.0.1:PORT (adb reverse) -> MediaPipe -> pose.Tracker -> UDP 127.0.0.1:4242 (opentrack).
Bilder bleiben im Arbeitsspeicher, gespeichert oder weitergeleitet wird keines.

stdin  (Hub): 1. Zeile {"token", "port", "tuning"}, dann {"cmd": "center"} oder {"cmd": "pause", "on": bool}; Ende der Eingabe = beenden.
stdout (Hub): {"ev": "ready"|"camera"|"face"|"center"|"stats"|"gone", ...}, eine Zeile je Ereignis.
Verbindung: Token + "\n", dann je Bild Länge(int32) Drehung(int32) Zeit(int64) Umlaufzeit-ms(float32) JPEG; zurück: Zeit(int64).
"""
import hmac
import json
import socket
import struct
import sys
import threading
import time
from pathlib import Path

from .pose import Blend, Tracker, upright

MODEL = Path(__file__).resolve().parents[2] / "tools" / "headtrack" / "face_landmarker.task"
OPENTRACK = ("127.0.0.1", 4242)
HEAD = struct.Struct(">iiqf")
MAX_JPEG = 2_000_000
IDLE_S = 5          # so lange ohne Daten: Verbindung gilt als tot (Kabel ab)

_out_lock = threading.Lock()


def say(ev, **kw):
    with _out_lock:
        try:
            print(json.dumps({"ev": ev, **kw}), flush=True)
        except OSError:      # Hub weg
            pass


def read(conn, n):
    buf = bytearray()
    while len(buf) < n:
        part = conn.recv(n - len(buf))
        if not part:
            raise ConnectionError("getrennt")
        buf += part
    return bytes(buf)


def check_token(conn, token):
    """Nur der Launcher kennt das Token (kommt über den gekoppelten Steuerkanal). Andere Programme und Apps
    erreichen den Port auch."""
    conn.settimeout(3)
    want = token.encode() + b"\n"
    return hmac.compare_digest(read(conn, len(want)), want)


class Sender(threading.Thread):
    """Schickt mit rund 125 Hz den überblendeten Blick an opentrack, solange es einen gibt."""

    def __init__(self):
        super().__init__(daemon=True)
        self.lock, self.blend = threading.Lock(), Blend()
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)

    def put(self, v):
        with self.lock:
            self.blend.put(v, time.perf_counter())

    def release(self):
        with self.lock:
            self.blend.release(time.perf_counter())

    def pause(self, on):
        with self.lock:
            self.blend.pause(on, time.perf_counter())

    def run(self):
        while True:
            time.sleep(0.008)
            with self.lock:
                v = self.blend.at(time.perf_counter())
            if v:
                try:
                    self.sock.sendto(struct.pack("<6d", 0, 0, 0, v[0], v[1], 0), OPENTRACK)
                except OSError:      # opentrack (noch) nicht da
                    pass


class Face:
    """MediaPipe: JPEG -> 4x4-Matrix des Gesichts oder None."""

    def __init__(self):
        import cv2
        import mediapipe as mp
        import numpy as np
        from mediapipe.tasks.python import BaseOptions, vision
        self.cv2, self.mp, self.np = cv2, mp, np
        self.turn = {90: cv2.ROTATE_90_CLOCKWISE, 180: cv2.ROTATE_180, 270: cv2.ROTATE_90_COUNTERCLOCKWISE}
        # als Bytes laden: MediaPipe öffnet Pfade mit Umlauten nicht zuverlässig
        self.lm = vision.FaceLandmarker.create_from_options(vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_buffer=MODEL.read_bytes()), num_faces=1,
            running_mode=vision.RunningMode.VIDEO, output_facial_transformation_matrixes=True))
        self.ts = 0

    def find(self, jpeg, rot):
        img = self.cv2.imdecode(self.np.frombuffer(jpeg, self.np.uint8), self.cv2.IMREAD_COLOR)
        if img is None:
            return None
        if rot in self.turn:
            img = self.cv2.rotate(img, self.turn[rot])
        self.ts = max(self.ts + 1, int(time.monotonic() * 1000))     # muss streng steigen
        res = self.lm.detect_for_video(self.mp.Image(
            image_format=self.mp.ImageFormat.SRGB, data=self.cv2.cvtColor(img, self.cv2.COLOR_BGR2RGB)), self.ts)
        m = res.facial_transformation_matrixes
        return m[0].tolist() if m else None


def session(conn, face, tracker, sender, clock=time.monotonic):
    """Bilder einer Kamera-Verbindung verarbeiten, bis sie endet."""
    conn.settimeout(IDLE_S)
    extra, tilted, missing, centered = 0, 0, 0, tracker.zero is not None
    seen = None                 # zuletzt gemeldet: Gesicht da?
    t0, frames, faces, rtts = clock(), 0, 0, []
    while True:
        size, rot, stamp, rtt = HEAD.unpack(read(conn, HEAD.size))
        if not 0 < size <= MAX_JPEG:
            raise ConnectionError("ungültige Bildgröße")
        m = face.find(read(conn, size), (rot + extra) % 360)
        frames += 1
        if rtt >= 0:
            rtts.append(rtt)
        turn = upright(m) if m else 0
        if m and turn:
            # Gesicht liegt im Bild: Tablet steht anders als gemeldet. Nie mit verdrehten Achsen weiterrechnen
            tilted += 1
            if tilted >= 8:
                extra, tilted = (extra + turn) % 360, 0
                tracker.center()
        elif m:
            tilted, missing, faces = 0, 0, faces + 1
            look = tracker.feed(m, stamp / 1e9)
            if look:
                sender.put(look)
            if (tracker.zero is not None) != centered:
                centered = not centered
                if centered:
                    say("center")
        else:
            missing += 1
            if missing >= 45 and tracker.zero is None:   # noch nie ein Gesicht: Bild evtl. um 90° gedreht
                missing, extra = 0, (extra + 90) % 360
        ok = bool(m) or missing < 15
        if ok != seen:
            seen = ok
            say("face", ok=ok)
        conn.sendall(struct.pack(">q", stamp))
        if clock() - t0 >= 60:
            rtts.sort()
            say("stats", fps=round(frames / (clock() - t0)), face=round(100 * faces / frames),
                ms=round(rtts[len(rtts) // 2]) if rtts else None)
            t0, frames, faces, rtts = clock(), 0, 0, []


def commands(tracker, sender, stop):
    for line in sys.stdin:
        try:
            msg = json.loads(line)
            if msg.get("cmd") == "center":
                tracker.center()
            elif msg.get("cmd") == "pause":
                sender.pause(msg.get("on") is True)
        except (ValueError, AttributeError):
            continue
    stop()                      # Hub beendet oder Kamera ausgeschaltet


def main():
    import os
    start = json.loads(sys.stdin.readline())
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
    srv.bind(("127.0.0.1", int(start["port"])))
    srv.listen(2)
    face, tracker, sender = Face(), Tracker(start.get("tuning")), Sender()
    sender.start()

    def stop():
        sender.release()
        time.sleep(Blend.HOME_S + 0.2)     # Blick im Spiel zur Mitte zurückführen
        os._exit(0)
    threading.Thread(target=commands, args=(tracker, sender, stop), daemon=True).start()
    say("ready")
    while True:
        conn, _ = srv.accept()
        with conn:
            try:
                conn.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                if not check_token(conn, start["token"]):
                    continue
                tracker.center()           # jedes Einschalten nullt neu
                say("camera")
                session(conn, face, tracker, sender)
            except (OSError, ValueError) as e:     # getrennt, Zeitüberschreitung, unlesbare Daten
                sender.release()
                say("gone", why=e.__class__.__name__)
            except Exception:              # Fehler in MediaPipe/OpenCV: beenden, aber nie mit schiefem Blick
                sender.release()
                time.sleep(Blend.HOME_S + 0.2)
                raise


if __name__ == "__main__":
    main()
