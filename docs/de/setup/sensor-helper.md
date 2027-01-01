# Alle PC-Werte freischalten

Kerntakte, CPU-Temperaturen und -Leistung, Mainboard-Lüfter und -Spannungen (LibreHardwareMonitor) sowie FPS
und Frametime (PresentMon) gibt es nur mit Adminrechten. Der Hub selbst bleibt ohne; ein eigener Helfer läuft
als geplante Aufgabe „Tablet Deck Sensors“ mit höchsten Rechten. Damit kein normaler Prozess in deiner
Sitzung über ihn Adminrechte bekommt, startet er nichts, was ein solcher Prozess ändern kann:

| Teil | Ort | Warum |
|---|---|---|
| Code (`bridge\sensors`, `run.py`) | `%ProgramFiles%\TabletDeck\sensors\app`, `run.py` | nur Admin beschreibbar; aus dem Projektordner kopiert |
| Pakete (psutil, nvidia-ml-py, HardwareMonitor, pythonnet …) | `…\sensors\lib` | `pip --isolated --require-hashes --no-deps`, nur von pypi.org: feste Versionen mit SHA-256 (`bridge\sensors\requirements.txt`), nur Wheels; ohne pip-Cache, pip-Konfiguration und `PIP_*`-Variablen des Nutzers; entpackt in `…\sensors\tmp` statt im `%TEMP%` des Nutzers |
| PresentMon 2.6.0 | `…\sensors\PresentMon.exe` | aus dem GitHub-Release, SHA-256 und Intel-Signatur geprüft (Download ebenfalls in `…\sensors\tmp`); `presentmon_exe` in `config.json` gilt hier nicht |
| Python | dein Python (z. B. `C:\Python313`) | wird geprüft: alle Dateien, Besitzer und übergeordnete Ordner nur für Admins änderbar, keine venv, sonst Abbruch; Start mit `-I` (ohne Nutzer-site-packages und `PYTHON*`-Variablen) |
| Umgebung | `run.py` | feste Liste statt der geerbten Nutzer-Umgebung (`HKCU\Environment`): kein `COR_PROFILER`/`DOTNET_*` für .NET, `PATH` nur System32 und Python, `TEMP` im Programmverzeichnis |
| Daten | Projektordner | nur gelesen: `config.json`, `sensors.json`, `secrets\sensors.key` (Token wird nicht angelegt) |
| Log | `…\sensors\logs\sensors.log`, Einrichtung: `install.log` | |

Vor der UAC-Abfrage zeigt `install.ps1` den Stand (letzter Commit) der Dateien, die kopiert werden, und bricht
bei nicht eingecheckten Änderungen an `bridge\sensors`, `scripts\install-sensors.ps1` oder
`scripts\sensors-run.py` ab (bewusst trotzdem: `-AllowLocalChanges`) - was dort steht, läuft danach mit
Adminrechten. Das schützt vor versehentlichen Änderungen, nicht vor Schadsoftware in deiner Sitzung: Die
Skripte liegen im Projektordner, den jeder deiner Prozesse ändern kann (auch `install.ps1` selbst). Die
UAC-Abfrage beim Einrichten ist deshalb die eigentliche Grenze - nur bestätigen, wenn du `install.ps1` gerade
selbst gestartet hast. Nach der Einrichtung gilt das nicht mehr: Die Aufgabe startet nur noch die geprüfte
Kopie im Programmverzeichnis.

Eigene PC-Werte-Dashboards (Editor) liegen in `dashboards\eigene\`; sie sind nicht im Git und nicht im
Weitergabe-Paket, Updates lassen sie unberührt (sichern: den Ordner kopieren).

Liegt Python unter `%LOCALAPPDATA%` (Standard bei „nur für mich“), überspringt `install.ps1` den Sensor-Helfer
mit einem Hinweis. Dann Python für alle Benutzer installieren:
`winget install -e --id Python.Python.3.13 --scope machine`, neues Terminal, `install.ps1` erneut. Gefunden wird
zuerst ein Python unter `%ProgramFiles%`, dann das im PATH, zuletzt eines im Benutzerprofil.

Von Hand (PowerShell als Administrator):
```
.\scripts\install-sensors.ps1 -Python C:\Python313\python.exe -Repo "C:\Users\<Name>\TabletDeck"
.\scripts\install-sensors.ps1 -Remove        # Aufgabe und Programmordner entfernen
```
PawnIO wieder entfernen: `winget uninstall namazso.PawnIO`. Zuordnung der Sensoren für andere Mainboards:
[Sensoren](../reference/sensors.md) (`python -m bridge.sensors --list`, vorher die Aufgabe beenden:
`Stop-ScheduledTask -TaskName "Tablet Deck Sensors"` als Administrator).
