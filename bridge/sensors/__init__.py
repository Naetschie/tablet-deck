"""Sensor-Helfer („sensord“): sammelt PC-Messwerte aus freien Quellen und stellt sie dem Hub lokal bereit.

Start: python -m bridge.sensors          (Server auf 127.0.0.1, siehe docs/sensors.md)
       python -m bridge.sensors --list   (alle Rohsensoren zum Zuordnen auflisten)

Jede Quelle ist ein Adapter mit start/read/close. read() liefert Rohsensoren (Raw); mapping.py ordnet sie
den stabilen IDs zu (cpu.load, gpu.temp, fan.sys1, …).
"""
import ctypes
from dataclasses import dataclass


@dataclass
class Raw:
    """Ein Rohsensor einer Quelle. path ist innerhalb der Quelle eindeutig."""
    source: str
    path: str
    name: str
    value: float
    unit: str = ""
    kind: str = ""      # Sensortyp, z. B. bei LHM „Temperature“, „Fan“, „Voltage“
    hw: str = ""        # Bauteil, z. B. „Intel Core i7-12700K“ (LHM), für die Gruppierung im Editor


class Unavailable(Exception):
    """Quelle dauerhaft nicht nutzbar (Paket/Programm fehlt). Der Text landet in „sources“."""


class Adapter:
    """Gemeinsame Schnittstelle der Quellen. Fehler fängt der Collector ab, nicht der Adapter."""
    name = "?"
    status = "ok"       # Text für „sources“, solange die Quelle läuft (z. B. „kein Admin“ bei Teilwerten)

    def start(self):
        pass

    def read(self):
        return []

    def close(self):
        pass


def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:  # noqa: BLE001 - z. B. kein Windows
        return False


def raise_priority():
    """Eigenen Prozess auf "höher als normal" heben (nie absenken). Geplante Aufgaben starten mit "niedriger als
    normal"; unter Volllast (Spiel, lokales KI-Modell) antwortete der Helfer dann nicht rechtzeitig und das
    Dashboard zeigte nur Grundwerte. True = geändert. Gleiche Regel wie bridge/priority.py (der Helfer wird ohne
    den übrigen Hub-Code installiert)."""
    try:
        from ctypes import wintypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.GetPriorityClass.argtypes = [wintypes.HANDLE]
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        h = k.GetCurrentProcess()
        if k.GetPriorityClass(h) in (0x8000, 0x80, 0x100):   # höher als normal, hoch, Echtzeit
            return False
        return bool(k.SetPriorityClass(h, 0x8000))
    except Exception:  # noqa: BLE001 - z. B. kein Windows; der Helfer läuft auch ohne
        return False
