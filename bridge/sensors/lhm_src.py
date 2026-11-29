"""LibreHardwareMonitor über das pip-Paket „HardwareMonitor“ (pythonnet, bringt LibreHardwareMonitorLib.dll mit).

Liefert Kerntakte, CPU-Temperaturen und -Leistung (Intel MSR/RAPL), Lüfter und Spannungen des Mainboards
(Super-I/O) sowie GPU-Werte über NVAPI. Die CPU- und Mainboard-Werte brauchen Adminrechte und den
PawnIO-Treiber. Ohne Admin bleiben sie leer; die Quelle meldet dann „kein Admin“ und liefert nur, was LHM
trotzdem lesen kann (z. B. GPU-Werte).

Startet der Helfer beim Hochfahren vor dem PawnIO-Treiber, legt LHM CPU- und Mainboard-Sensoren ohne Treiber
an und liest sie nie (keine CPU-Temperaturen, 0 W, kein Super-I/O). Mit Admin wird LHM deshalb neu geöffnet,
solange keine CPU-Temperatur kommt (alle REOPEN_EVERY s, höchstens REOPEN_MAX Mal).
"""
import logging
import time

from . import Adapter, Raw, Unavailable, is_admin

log = logging.getLogger("sensors")

REOPEN_EVERY = 30.0     # s zwischen zwei Versuchen, LHM ohne CPU-Temperaturen neu zu öffnen
REOPEN_MAX = 10         # danach aufgeben (CPU ohne Temperatursensor bzw. Treiber fehlt wirklich)

# LHM-Sensortyp -> Einheit (wie LibreHardwareMonitor selbst anzeigt)
UNITS = {
    "Voltage": "V", "Current": "A", "Power": "W", "Clock": "MHz", "Temperature": "°C", "Load": "%",
    "Frequency": "Hz", "Fan": "RPM", "Flow": "L/h", "Control": "%", "Level": "%", "Factor": "",
    "Data": "GB", "SmallData": "MB", "Throughput": "B/s", "Energy": "mWh", "Noise": "dBA",
    "Conductivity": "µS/cm", "Humidity": "%", "TimeSpan": "s",
}


def _open_computer():
    try:
        from HardwareMonitor.Hardware import Computer
    except ImportError as e:
        raise Unavailable("HardwareMonitor fehlt (pip install HardwareMonitor)") from e
    # andere Ladefehler (.NET, Treiber) können vorübergehend sein: der Collector versucht es später erneut
    c = Computer()
    try:
        c.IsCpuEnabled = True
        c.IsGpuEnabled = True
        c.IsMotherboardEnabled = True
        c.Open()
    except BaseException:
        try:
            c.Close()
        except Exception:  # noqa: BLE001 - der ursprüngliche Fehler zählt
            pass
        raise
    return c


class LhmSource(Adapter):
    name = "lhm"

    def __init__(self, open_computer=_open_computer, admin=None, clock=time.monotonic):
        self._open = open_computer
        self._admin = admin
        self._clock = clock
        self.computer = None
        self.admin = False
        self.reopens = 0
        self._reopen_at = None      # Zeitpunkt des nächsten Neu-Öffnens; None = nicht (mehr) nötig

    def start(self):
        self.admin = is_admin() if self._admin is None else self._admin
        self.computer = self._open()
        self.status = "ok" if self.admin else "kein Admin"
        self.reopens = 0
        self._reopen_at = self._clock() + REOPEN_EVERY if self.admin else None

    def close(self):
        c, self.computer = self.computer, None
        if c is not None:
            c.Close()

    def read(self):
        if self.computer is None:   # Neu-Öffnen ist gescheitert: klare Meldung, der Collector startet später neu
            raise RuntimeError("LHM nicht geöffnet")
        out = []
        for hw in self.computer.Hardware:
            self._walk(hw, out)
        if self._reopen_at is not None:
            self._check_driver(out)
        return out

    @staticmethod
    def _has_cpu_temp(raws):
        return any(r.kind == "Temperature" and "cpu/" in r.path.split("/temperature/")[0] for r in raws)

    def _check_driver(self, raws):
        """Keine CPU-Temperatur trotz Admin: Treiber war beim Öffnen nicht bereit - LHM neu öffnen."""
        if self._has_cpu_temp(raws):
            if self.reopens:
                log.info("LHM: CPU-Sensoren da nach %d-mal neu öffnen", self.reopens)
            self._reopen_at = None
            return
        if self._clock() < self._reopen_at:
            return
        if self.reopens >= REOPEN_MAX:
            log.warning("LHM: keine CPU-Temperaturen (PawnIO-Treiber?) - gebe auf")
            self._reopen_at = None
            return
        self.reopens += 1
        self._reopen_at = self._clock() + REOPEN_EVERY
        if self.reopens == 1:
            log.info("LHM: keine CPU-Temperaturen - öffne neu (Treiber beim Start noch nicht bereit?)")
        c, self.computer = self.computer, None
        try:
            c.Close()
        except Exception:  # noqa: BLE001 - das neue Öffnen zählt
            pass
        self.computer = self._open()     # Fehler: Collector schließt und startet die Quelle später neu

    def _walk(self, hw, out):
        hw_name = str(getattr(hw, "Name", "") or "")
        try:
            hw.Update()
        except Exception:  # noqa: BLE001 - ein Baustein hakt: die übrigen trotzdem lesen
            pass
        for s in hw.Sensors:
            v = s.Value
            if v is None:           # ohne Admin bleiben z. B. Kerntakte und CPU-Temperaturen leer
                continue
            kind = str(s.SensorType)
            ident = str(s.Identifier)
            # CPU-Leistung (RAPL) meldet LHM ohne Admin als 0 W statt leer: lieber kein Wert als ein falscher
            if not self.admin and kind == "Power" and "cpu" in ident.split("/power/")[0].lower():
                continue
            out.append(Raw(self.name, ident, str(s.Name), float(v), UNITS.get(kind, ""), kind, hw_name))
        for sub in hw.SubHardware:
            self._walk(sub, out)
