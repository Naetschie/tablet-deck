# Deinstallieren

**`deinstallieren.bat`** doppelklicken, danach den Ordner löschen. Eigene Panels liegen in `profiles\`, bei Bedarf vorher sichern. Das Skript
- beendet Hub, Wächter, adb und das Fenster am PC und entfernt den Autostart,
- entfernt den Sensor-Helfer (`C:\Program Files\TabletDeck\sensors` samt Aufgabe) und das Headtracking-Profil,
- gibt Ordner frei, die nur mit Administratorrechten zu löschen wären. Windows fragt dafür nach Administratorrechten.

Python, spacedesk, PawnIO und opentrack bleiben, am Ende steht der Befehl zum Entfernen. Die App am Tablet entfernst du dort unter Einstellungen, Apps.
Nur nachsehen, was läuft: `.\scripts\uninstall.ps1 -Check`.
