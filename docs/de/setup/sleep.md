# Tablet schläft mit dem PC

- **Herunterfahren, Neustart, Abmelden:** Der Wächter (bzw. ohne Wächter die Bridge) legt das Tablet über
  eine vorgehaltene adb-Shell schlafen (Bildschirm aus) - beim Herunterfahren startet Windows keine neuen
  Programme mehr. Startet der PC wieder, weckt die Bridge es beim Verbinden (im WLAN einmal pro Start bzw.
  Schlafbefehl, nicht nach jedem WLAN-Aussetzer; im WLAN braucht das Root und Modul `hardening` ab 1.7).
  Ausgeschaltet wird es nicht: Liefert der PC auch ausgeschaltet USB-Strom (BIOS „ErP“ aus, z. B. für Wake on LAN), startete es mit
  `off-mode-charge 0` nach etwa einer Minute von selbst wieder.
- **Rückfall am Tablet:** War es seit dem Einschalten mit dem PC verbunden und ist dann 5 Minuten weder
  per USB noch per WLAN verbunden, fährt es herunter - aber nur bei ausgeschaltetem Bildschirm (in
  Benutzung bleibt es an) und ohne Stromquelle (am Strom schläft es weiter und prüft alle 30 Minuten
  erneut). Abgesteckt geht es im Standby also spätestens 30 Minuten nach dem Abstecken aus. Solange es wartet, ist
  „Wach bleiben beim Laden“ aus; beim Wiederverbinden setzt die Bridge es wieder.
- `tablet_sleep_with_pc: false` in `config.json` schaltet das ab.
