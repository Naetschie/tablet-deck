"""Ausgabe-Backends: keyboard (SendInput) und pico (USB-Seriell)."""
import logging
import threading
from collections import Counter

log = logging.getLogger("out")


class KeyboardOutput:
    name = "keyboard"
    closing = False

    def __init__(self, cfg):
        from . import keys
        self.keys = keys
        self.held = Counter()  # (scan, ext) -> Anzahl gehaltener Buttons, die diese Taste brauchen
        self.owed = set()      # Loslassen, das Windows abgelehnt hat (gesperrter PC, UAC-Abfrage): settle() holt es nach

    def can(self, btn):
        k = btn.get("key")
        if not k:
            return False
        try:
            self.keys.parse_combo(k)
            return True
        except KeyError:
            return False

    def press(self, btn):
        if self.closing:
            return
        done = []
        try:
            for sc in self.keys.parse_combo(btn["key"]):
                if self.held[sc] <= 0:
                    self.keys.send_scan(*sc, up=False)
                    self.owed.discard(sc)
                self.held[sc] += 1      # erst nach dem Senden: ein abgelehnter Druck zählt nicht als gehalten
                done.append(sc)
        except OSError:
            self._up(reversed(done))    # Kombination nur ganz oder gar nicht
            raise

    def _up(self, scans):
        """Je Taste einen Halter weniger, die letzte lässt los. Abgelehntes merken; Rückgabe: letzter Fehler."""
        err = None
        for sc in scans:
            if self.held[sc] <= 0:
                continue
            self.held[sc] -= 1
            if self.held[sc] == 0:
                try:
                    self.keys.send_scan(*sc, up=True)
                except OSError as e:
                    self.owed.add(sc)
                    err = e
        return err

    def release(self, btn):
        """Ein abgelehntes Loslassen holt settle() nach."""
        err = self._up(reversed(self.keys.parse_combo(btn["key"])))
        if err:
            log.warning("Loslassen von %s abgelehnt (%s) - wird nachgeholt", btn["key"], err)

    def unstick(self, key):
        """Taste loslassen, die ein hart beendeter Hub gedrückt hinterlassen haben kann (sendet erst settle())."""
        self.owed.update(self.keys.parse_combo(key))

    def settle(self):
        """Ausstehendes Loslassen senden. True = nichts mehr offen."""
        for sc in list(self.owed):
            if self.held[sc] <= 0:      # sonst inzwischen neu gedrückt: das Loslassen kommt mit release()
                try:
                    self.keys.send_scan(*sc, up=True)
                except OSError:
                    return False
            self.owed.discard(sc)
        return True

    def release_all(self):
        self.owed.update(sc for sc, n in list(self.held.items()) if n > 0)
        self.held.clear()
        if not self.settle():
            log.warning("Loslassen abgelehnt, noch offen: %d Taste(n)", len(self.owed))

    def close(self):
        self.release_all()


class PicoOutput:
    """Zeilenprotokoll: 'P 65' / 'R 65' / 'A' / '?' -> 'OK ...' oder 'ERR ...'."""
    name = "pico"

    def __init__(self, cfg):
        import serial
        self.port = cfg["pico_port"]
        self.ser = serial.Serial(self.port, 115200, timeout=0.2)
        self.lock = threading.Lock()
        self.held = Counter()
        reply = self._cmd("?")
        log.info("Pico an %s: %s", self.port, reply or "(keine Antwort)")

    def _cmd(self, line):
        with self.lock:
            self.ser.write((line + "\n").encode("ascii"))
            reply = self.ser.readline().decode("ascii", "replace").strip()
        if reply.startswith("ERR"):
            log.warning("Pico %r -> %s", line, reply)
        return reply

    def can(self, btn):
        j = btn.get("joy")
        return isinstance(j, int) and 65 <= j <= 128

    def press(self, btn):
        j = btn["joy"]
        if self.held[j] <= 0:
            self._cmd(f"P {j}")
        self.held[j] += 1

    def release(self, btn):
        j = btn["joy"]
        if self.held[j] <= 0:
            return
        self.held[j] -= 1
        if self.held[j] == 0:
            self._cmd(f"R {j}")

    def settle(self):
        return True

    def release_all(self):
        self.held.clear()
        self._cmd("A")

    def close(self):
        try:
            self.release_all()
        finally:
            self.ser.close()


def make_output(cfg):
    return {"keyboard": KeyboardOutput, "pico": PicoOutput}[cfg["output"]](cfg)
