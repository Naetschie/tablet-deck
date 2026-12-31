# Installation

<img src="bilder/flaggen/gb.svg" alt="" width="20"> [English](install.en.md) · <img src="bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Zwei Wege, je nach Tablet:

- **Begleit-Modus** (Schnellstart): jedes Android-Tablet, ohne Root. Die Launcher-App läuft als normale App.
- **Startbildschirm-Modus** (optional): gerootetes Tablet (Lenovo TB-X505F mit Magisk), die App ersetzt den
  Android-Startbildschirm. Siehe [Tablet als Startbildschirm / Root](#tablet-als-startbildschirm--root-optional).

## Schnellstart
Voraussetzungen: Windows 10/11, das Tablet per USB am PC, am Tablet in den Entwickleroptionen
**USB-Debugging** an (beim ersten Anstecken den Dialog „USB-Debugging zulassen“ bestätigen). Fehlt Python
(ab 3.11), installiert `install.ps1` es selbst (winget, sonst python.org): für alle Benutzer mit einer
UAC-Abfrage, weil der Sensor-Helfer das braucht; mit `-SkipSensors` nur für den aktuellen Benutzer.

Die Launcher-App liegt fertig als `tablet-deck.apk` in den
[GitHub-Releases](https://github.com/Naetschie/tablet-deck/releases). `install.ps1` lädt die zur Version passende
APK selbst, wenn keine Build-Werkzeuge da sind. Geprüft werden die SHA-256-Prüfsumme aus der GitHub-API und das
Zertifikat im Signaturblock (`android\release-cert.sha256`, fängt einen falschen Schlüssel ab); man vertraut
damit den Releases dieses Repos. Offline, bei
einer Version ohne Release (z. B. ein Zip vom aktuellen Stand) oder wenn die GitHub-API gerade nicht antwortet
(Grenze 60 Anfragen pro Stunde): die Datei nach `android\build\` legen oder mit `-Apk <Pfad>` angeben.

**Am einfachsten:** den Projektordner an einen festen Ort legen (z. B. `C:\TabletDeck`, nicht unter
`C:\Program Files` - dort darf der Hub nicht schreiben) und **`einrichten.bat`** doppelklicken. Die geführte
Einrichtung erklärt jeden Schritt, prüft die Verbindung zum Tablet (Entwickleroptionen, USB-Debugging,
Freigabe-Dialog), liest das Tablet aus (Android, RAM, Grafik, Root) und schlägt danach Begleit- oder
Startbildschirm-Modus und den [Light-Modus](#light-modus-schwache-tablets) vor. Sie fragt, ob Zweitbildschirm und
alle PC-Werte, Star Citizen und das Headtracking eingerichtet werden sollen, und prüft am Ende, ob sich das Tablet beim PC meldet. Dasselbe in
PowerShell: `.\install.ps1 -Interactive`.

Ohne Fragen, im Projektordner (bzw. im entpackten Zip, siehe [Weitergabe als Zip](#weitergabe-als-zip)):

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Companion
```

Soll das Tablet auch als Zweitbildschirm dienen (spacedesk), zusätzlich `-Spacedesk`. Das Skript lässt sich beliebig oft ausführen;
was schon eingerichtet ist, überspringt es. `.\install.ps1 -Check` ändert nichts und listet auf, was fehlt.

Beim ersten Mal legt das Skript (bzw. der erste Start der Bridge) `config.json` und `launcher.json` aus
`config.example.json` und `launcher.example.json` an. Diese beiden Dateien gehören zu deinem PC und stehen nicht
im Git; vorhandene Dateien werden nie überschrieben. Die Kachel „Bildschirm“ gibt es nur
mit `-Spacedesk`. Das WLAN-Zertifikat schickt der Hub bei jedem Anstecken per USB ans Tablet (siehe „WLAN-Betrieb“).

Danach: Taskleisten-Symbol am PC, die App „Tablet Deck“ am Tablet. Weiter mit
[Begleit-Modus](#begleit-modus-ohne-root) (was anders ist als im Startbildschirm-Modus), WLAN ohne Kabel
([WLAN-Betrieb](#wlan-betrieb-ohne-kabel)) und den [Einstellungen](#einstellungen-configjson).

## Sprache
Die Oberfläche ist ab Werk englisch. Auf Deutsch umstellen: Editor → **⚙ Settings** → Language, oder
`install.ps1 -Language de`. Der Editor übernimmt das sofort; nach `-Language` die Bridge neu starten, falls sie schon lief.
Die Einstellung (`language` in `config.json`) gilt für Einrichtung, Editor, Tablet und Taskleisten-Menü; die
Browser-Erweiterung folgt der Sprache des Browsers. Mitgelieferte Panels und Dashboards werden übersetzt, eigene behalten
ihre Beschriftung. Die Launcher-App bekommt die Sprache vom Hub (englisch bis zur ersten Verbindung). Die Logs sind deutsch.

## Schalter von `install.ps1`
| Schalter | Wirkung |
|---|---|
| `-Language en\|de` | Sprache von Einrichtung und Oberfläche (sonst `config.json`, sonst Englisch; die geführte Einrichtung fragt beim ersten Mal) |
| `-SkipTablet` | nur den PC einrichten |
| `-Spacedesk` | Tablet zusätzlich als Zweitbildschirm: Treiber (UAC-Abfrage), Kachel „Bildschirm“, MTP-Umschalten, Dialog-Wächter. Einmal eingerichtet, bleibt er bei späteren Läufen ohne den Schalter. Die Android-App belegt am Tablet dauerhaft Speicher (rund 250 MB) |
| `-RemoveSpacedesk` | Zweitbildschirm wieder abschalten: Kachel weg, spacedesk-App am angesteckten Tablet deaktiviert, kein MTP-Umschalten. Der Treiber am PC bleibt installiert (`winget uninstall Datronicsoft.SpacedeskDriver.Server`) |
| `-SkipSpacedesk` | MTP-Umschalten und Dialog-Wächter aus, auch wenn der Zweitbildschirm schon eingerichtet ist; Treiber, Kachel und App bleiben. Gilt, bis du wieder `-Spacedesk` angibst |
| `-SkipAutostart` | Bridge nur jetzt starten, keine geplante Aufgabe |
| `-SkipSensors` | ohne Sensor-Helfer: keine UAC-Abfrage dafür, PC-Werte zeigen nur die Grundwerte (CPU-Last, RAM, Netz, NVIDIA-GPU) |
| `-AllowLocalChanges` | Sensor-Helfer auch mit nicht eingecheckten Änderungen an seinen Dateien einrichten |
| `-Check` | nichts ändern, nur prüfen und auflisten, was fehlt (Exit-Code 1, wenn etwas offen ist) |
| `-Companion` | Begleit-Modus ohne Root: kein Startbildschirm. Gilt für das eingerichtete Gerät (`tablet_modes`); beim allerersten Gerät zusätzlich als Standard für alle (`tablet_mode`), mit `-SkipTablet` nur als Standard (siehe unten) |
| `-Interactive` | geführte Einrichtung mit Erklärungen und Verbindungstest (wie `einrichten.bat`); vorgegebene Schalter (`-Companion`, `-Light`, `-Spacedesk`, `-RemoveSpacedesk`, `-SkipSpacedesk`, `-RemoveHeadTracking`, `-SkipSensors`) gelten als schon beantwortet |
| `-Update` | [Update](#update) ohne Fragen (wie `update.bat`); `-SkipDownload` holt dabei keinen neuen Stand |
| `-Light` | [Light-Modus](#light-modus-schwache-tablets) für das angesteckte Gerät (schwache Tablets); startet die Bridge neu |
| `-StarCitizen` | Star Citizen einrichten: StarBreaker laden, Tastenbelegung aus dem Spiel lesen, Pakete für die Hologramme; spätere Läufe halten es ohne Schalter aktuell ([Details](star-citizen.md#tastenbelegung-automatisch-aktuell)) |
| `-BindKeys` | dazu fehlende Tasten im Spiel automatisch belegen (mit Sicherung, nie über vorhandene) |
| `-Hud` | dazu der HUD-Look (Fläche HUD, Akzent Cyan) für alle Geräte ohne eigenes Farbschema |
| `-MapFollow` | [Karten-Kachel springt mit](guide.md#karte-springt-mit): Bilderkennung (OpenCV) nach `tools\mapfollow`, rund 180 MB |
| `-Reader` | [Quests](guide.md#quests) genauer einlesen: RapidOCR nach `tools\reader`, rund 310 MB. Ohne liest Windows |
| `-HeadTracking` | [Headtracking über die Tablet-Kamera](headtracking.md): opentrack (UAC-Abfrage) und eigene Python-Umgebung in `tools\headtrack` (400 MB); spätere Läufe halten es aktuell. `-RemoveHeadTracking` entfernt es |
| `-ListDevices` | angesteckte Android-Geräte mit Seriennummer und Modell anzeigen, nichts ändern |
| `-Serial <Nr>` | nur dieses Gerät einrichten (weiteres Gerät, mehrere angesteckt; ohne den Schalter fragt das Skript) |
| `-Modules` | zusätzlich die Magisk-Module `chargectl` (Akku 45–55 %) und `hardening`, danach Tablet-Neustart |
| `-Apk <Pfad>` | diese Launcher-APK installieren (z. B. `tablet-deck.apk` aus den GitHub-Releases), wird nach `android\build\` kopiert |

## Was das Skript macht

**PC**
1. Python ab 3.11 suchen und die Pakete aus `requirements.txt` installieren (`pip --user`).
   Fehlt Python, wird es installiert: per winget, ohne winget mit dem Installer von python.org (bis zum Start
   gegen Austausch gesperrt, Signatur der Python Software Foundation wird geprüft). Für alle Benutzer (UAC-Abfrage), mit `-SkipSensors` nur für den
   aktuellen Benutzer. Ein neues Terminal ist nicht nötig.
2. adb (Android platform-tools) nach `tools\platform-tools` laden, falls es dort fehlt. Die Google-Signatur
   von `adb.exe` wird geprüft.
3. Nur mit `-Spacedesk` (oder wenn schon eingerichtet): spacedesk-Treiber per `winget` installieren und „USB Cable Android“ einschalten. Windows fragt dabei
   nach Administratorrechten.
   Mit `-StarCitizen` bzw. `-HeadTracking` (oder wenn schon eingerichtet) folgen StarBreaker und Tastenbelegung
   ([star-citizen.md](star-citizen.md#tastenbelegung-automatisch-aktuell)) bzw. opentrack und die Kopferkennung
   ([headtracking.md](headtracking.md)).
4. Autostart einrichten: geplante Aufgabe „Tablet Deck Bridge“ beim Anmelden, mit Wächter, der nach einem
   Absturz neu startet. Danach die Bridge starten. Sie legt beim ersten Start `secret.key` an (Kopplung).
5. Sensor-Helfer für die PC-Werte (ohne `-SkipSensors`, Einzelheiten unten):
   - Token `secrets\sensors.key` anlegen (ohne Adminrechte)
   - PawnIO-Treiber per `winget install -e --id namazso.PawnIO`, falls er fehlt (UAC-Abfrage)
   - `scripts\install-sensors.ps1` mit Administratorrechten (UAC-Abfrage): Kopie nach
     `%ProgramFiles%\TabletDeck\sensors`, Pakete, PresentMon, geplante Aufgabe „Tablet Deck Sensors“
   - Läuft der Helfer schon mit aktueller Kopie, entfällt die Abfrage. Nach einem Update von `bridge\sensors`
     meldet `install.ps1 -Check` „veraltet“ – dann `install.ps1` erneut ausführen.

**Tablet** (nur wenn es per USB verbunden und USB-Debugging erlaubt ist)
6. Launcher-App: die mit `-Apk` angegebene Datei, sonst bauen (falls JDK und Android-SDK in `tools\` liegen),
   sonst die schon geladene Release-APK, wenn ihre Version passt, sonst die APK aus dem GitHub-Release der passenden
   Version laden (Prüfsumme aus der GitHub-API), sonst (offline) eine vorhandene `android\build\tablet-deck.apk` mit
   Warnung. Fehlt sie danach noch, nennt das Skript den Release-Link und
   `-Apk`. War vorher eine anders signierte App installiert (selbst gebaut gegenüber Release), meldet es das
   mit dem Befehl zum Entfernen. Danach installieren, als Startbildschirm setzen, Overlay-Recht
   geben, Sperrbildschirm aus, Querformat fest, mit dem PC koppeln (`tablet\setup-launcher.ps1`).
7. Mit `-Modules`: Magisk-Module installieren.
8. Smoke-Test gegen die laufende Bridge.

## Sensor-Helfer (PC-Werte mit Adminrechten)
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
.\scripts\install-sensors.ps1 -Python C:\Python313\python.exe -Repo C:\TabletDeck
.\scripts\install-sensors.ps1 -Remove        # Aufgabe und Programmordner entfernen
```
PawnIO wieder entfernen: `winget uninstall namazso.PawnIO`. Zuordnung der Sensoren für andere Mainboards:
[sensors.md](sensors.md) (`python -m bridge.sensors --list`, vorher die Aufgabe beenden:
`Stop-ScheduledTask -TaskName "Tablet Deck Sensors"` als Administrator).

## Begleit-Modus (ohne Root)
Die Launcher-App läuft auch als normale App auf einem Tablet ohne Root und ohne eigenen Startbildschirm. Der
bisherige Betrieb heißt **Startbildschirm-Modus** und bleibt Standard (`tablet_mode` = `home`).

**Voraussetzungen:** USB-Debugging am Tablet an, der PC ist per adb gekoppelt (Dialog „USB-Debugging zulassen“
bestätigen), Python und adb wie oben. Root, Magisk und SELinux-Änderungen sind nicht nötig.

**Einrichten:**
```
.\install.ps1 -Companion
```
oder nur das Tablet: `python android\build.py`, dann `tablet\setup-launcher.ps1 -Companion`, und in `config.json`
`"tablet_mode": "companion"` setzen (`python scripts\set_config.py config.json companion`; zurück mit `home`).
Ohne `-Companion` bleibt der Wert in `config.json` unverändert. Der Hub schickt die Betriebsart beim Verbinden an
die App, die danach ihren HOME-Eintrag selbst abschaltet bzw. wieder einschaltet.

**Weiteres Gerät** (z. B. ein gerootetes Tablet als Startbildschirm und ein Handy im Begleit-Modus):
1. Gerät vorbereiten: Entwickleroptionen und USB-Debugging an, per USB anstecken, die Debugging-Frage am Gerät
   bestätigen. Huawei/EMUI: vorher die App-Start-Freigabe (siehe unten).
2. Seriennummer anzeigen: `.\install.ps1 -ListDevices` listet alle angesteckten Geräte mit Seriennummer, Modell
   und ob der Launcher schon drauf ist (ändert nichts).
3. Einrichten: `.\install.ps1 -Serial <Seriennummer> -Companion` (ohne `-Companion` als Startbildschirm, braucht
   Root). Sind mehrere Geräte angesteckt und fehlt `-Serial`, fragt das Skript, welches. `-Companion` trägt den
   Begleit-Modus für dieses Gerät ein (`tablet_modes` in `config.json`), die anderen bleiben, wie sie sind. Nur
   beim allerersten Gerät (allein angesteckt, ohne `-Serial`, Hub kennt noch keins) wird er zusätzlich Standard
   für alle (`tablet_mode`). Per WLAN-adb verbundene Geräte (`IP:Port`, `adb-…`) richtet das Skript nicht ein.
4. Bridge neu starten (geplante Aufgabe „Tablet Deck Bridge“ beenden und starten) und das Gerät angesteckt lassen,
   bis die App startet: Dabei trägt der Hub es in die Geräteliste ein (siehe unten). Danach geht es auch per WLAN.

Von Hand geht es auch: `tablet\setup-launcher.ps1 -Companion -Serial <Seriennummer>` und in `config.json`
```
"tablet_modes": { "<Seriennummer>": "companion" }
```
Der Hub schickt jedem Tablet seine Betriebsart beim Anstecken per ADB; eine geänderte Betriebsart wirkt also beim
nächsten Anstecken per USB (oder Hub-Neustart), nicht über WLAN. Geräte **ohne** installierten Tablet-Deck-Launcher
(Handy zum Laden, neues Tablet vor der Einrichtung) richtet der Hub gar nicht ein - kein Proxy, keine
Daueranzeige, kein Eingriff in Ausrichtung oder Startbildschirm.

**Geräteliste und Hauptgerät:** Jedes Gerät mit Launcher, das per USB gekoppelt wird, trägt der Hub in
`devices.json` ein (Seriennummer, Modell; nicht im Git). Das **erste** wird Hauptgerät. Nur das Hauptgerät
bekommt „An Tablet senden“ (Browser-Erweiterung, Taskleiste, `bridge.send`); ist es nicht verbunden, kommt
„<Name> nicht verbunden“ - die Seite geht nicht an ein anderes Gerät. Umstellen: Taskleisten-Symbol →
„Webseiten senden an“ (erscheint ab zwei Geräten). Mit nur einem Gerät ändert sich nichts. Pro Gerät lassen
sich in `devices.json` außerdem `name`, `mode` (`home`/`companion`, geht `tablet_modes` vor) und `rotation`
(0-3 wie `tablet_rotation`, `null` = nicht anfassen), `tiles` (Kachel-IDs aus `launcher.json`, die das Gerät
zeigt; fehlt das Feld, alle) und `panel` (Start-Panel, z. B. `"star-citizen/std--live"`; eine Wahl von Hand am
Gerät geht vor, bis dort wieder das Start-Panel angetippt wird) setzen; wirksam nach Hub-Neustart:
```
{"devices": {"<Seriennummer>": {"name": "Handy HOTAS", "main": false, "mode": "companion", "rotation": 0,
                                "tiles": ["touchpad", "panel"], "panel": "star-citizen/std--live"}}}
```
Das [Fenster am PC](guide.md#fenster-am-pc) steht dort als `gamingPC` (`"kind": "pc"`), sobald es einmal offen war. Hauptgerät wird es nie; `name`, `light`,
`theme` und `tiles` gelten auch dort.
Hochkant steht die Leiste des Launchers unten statt links.
Die Seriennummer bekommt der Launcher beim Anstecken per USB und meldet sich damit auch im WLAN; ein neues Gerät
oder eine neue App-Version also einmal per USB anstecken.

**Android 8 bis 10 und Huawei/EMUI:** Die App läuft ab Android 8 (im Begleit-Modus; getestet mit Android 8.0 auf
einem Huawei MediaPad M5 Lite 10 und Android 10). EMUI stellt Nachrichten des
PCs an die App (Kopplung, WLAN-Zertifikat, Betriebsart) erst zu, wenn sie freigegeben ist - sonst bricht
`setup-launcher.ps1` mit „Kopplung fehlgeschlagen … result=0“ ab. Vorher am Gerät: Einstellungen → Akku →
**App-Start** → Tablet Deck auf „manuell verwalten“, alle drei Schalter an. Ist der eingebaute WebView alt
(Android 10: oft Version 83), „Android System WebView“ im Play Store aktualisieren
(Android 8/9: Chrome, das stellt dort den WebView).
Unter Android 8 kann der PC die Uhrzeit nicht stellen (das Gerät holt sie sich selbst, wenn es Internet hat). Unter 8
und 9 kann die App einen hängenden WebView nicht beenden, sondern lädt nur neu.

**PIN oder Muster am Gerät:** Die App liegt vor dem Sperrbildschirm und ist ohne Entsperren bedienbar, auch Touchpad,
Web-Verlauf und angemeldete Seiten in Web und Karten. Alles andere am Gerät bleibt gesperrt.

**Was anders ist:**
- Die App ist kein Startbildschirm: kein `set-home-activity`, keine Prüfung des Startbildschirms, kein
  Rücksprung-Griff über anderen Apps. Beim Anstecken startet der Hub sie wie einen Tipp auf das App-Symbol.
- Das Skript fasst Sperrbildschirm, Browser (`org.lineageos.jelly`) und feste Ausrichtung per `settings` nicht an.
  Die App hält die Ausrichtung weiter selbst (`WRITE_SETTINGS` wird erteilt; auch für den Helligkeits-Regler).
- Ohne Verbindung zum PC (weder USB noch WLAN) blendet die App nach 60 s einen Hinweis ein und schließt sich
  10 s später; „Offen lassen“ setzt den Zähler zurück.
- Adb-Teil des Hubs bleibt: `adb reverse`, Proxy, Ausrichtung, Uhrzeit, „Wach bleiben beim Laden“.

**Was ohne Root fehlt:**
- Firewall-Modul `hardening` (nur ausgehender Verkehr zum PC/Internet über den Proxy) und Akku-Modul `chargectl`
  (Ladegrenze) - `-Modules` wird im Begleit-Modus mit Warnung übersprungen.
- Schlafen legen und Wecken: per USB erledigt das der Hub über adb (`tablet_sleep_with_pc`). Im WLAN geht es
  nur mit Root (Modul `hardening`), ohne Root bleibt die Anfrage des PCs wirkungslos (nur Logeintrag). Auch
  der Rückfall „nach 5 min ohne PC herunterfahren“ entfällt.
- Der Startbildschirm: HOME-Taste führt zum normalen Android-Launcher, die App startet man über ihr Symbol.

## Light-Modus (schwache Tablets)
Für Tablets mit schwacher Grafik oder wenig Speicher (z. B. 2 GB RAM und Mali-Grafik). Erkennbar daran, dass die
Karten-Kachel bei aufwendigen Karten hängt oder Android „App reagiert nicht“ meldet; die App zeigt dann selbst den
Hinweis „Die Karte bremst dieses Gerät“ mit einem Knopf zum Einschalten. Standard ist aus.

Was er ändert (nur auf diesem Gerät):
- Kartenseiten sehen die Pixeldichte 1: Eine 3D-Karte zeichnet bei Dichte 1,5 nur noch etwa 44 % der Pixel.
- Als schwer markierte Karten (z. B. die Ark Starmap) wählt die Kachel nicht von selbst; auswählen geht weiter.
- Solange die Karte offen ist, werden verdeckte Seiten (Panel, Touchpad) freigegeben, beim Verlassen die Karte
  selbst. Dafür laden sie beim nächsten Öffnen neu.
- Die Hub-Seiten verzichten auf Schatten und Übergänge.

Einschalten:
- beim Einrichten: `.\install.ps1 -Light` (bzw. zusammen mit `-Companion`), für das angesteckte Gerät;
- später: Editor → **⚙ Einstellungen** → Geräte → Haken „Light“ (wirkt sofort);
- von Hand: `devices.json` → `"light": true` beim Gerät, oder in `config.json`
  `"tablet_lights": { "<Seriennummer>": true }` (`devices.json` geht vor).

## Farbschema
Pro Gerät im Editor (**⚙ Einstellungen** → Geräte) oder von Hand in `devices.json`:
`"theme": { "surface": "schwarz", "accent": "violett" }`. Vorgabe für alle: `"tablet_theme"` in `config.json`
(Werte: [README](../README.de.md#konfiguration)). Eine ältere Launcher-App färbt nur die Seiten, nicht die Leiste. Nach Änderungen von Hand den Hub
neu starten.

## Tablet als Startbildschirm / Root (optional)
Nur für den Startbildschirm-Modus (`tablet_mode` = `home`, Standard ohne `-Companion`). Das Tablet (Lenovo
TB-X505F) bekommt LineageOS als GSI mit Magisk; die Firewall- und Akku-Module (`install.ps1 -Modules`) gibt es
nur mit Root. Die genaue Abfolge steht in [tablet-setup.md](tablet-setup.md).

### Tablet einmalig vorbereiten
Das Tablet (Lenovo TB-X505F) bekommt LineageOS als GSI mit Magisk. Diese Schritte löschen das Tablet und
werden nicht automatisch gemacht, die genaue Abfolge steht in [tablet-setup.md](tablet-setup.md):
Bootloader entsperren, vbmeta, GSI flashen, Magisk-Boot-Image, `fastboot oem off-mode-charge 0`.
Danach in den Entwickleroptionen USB-Debugging einschalten und den PC einmal am Tablet bestätigen.

### spacedesk-App (nur für den Zweitbildschirm)
Die Android-App `ph.spacedesk.beta` gibt es ohne Play Store nur als XAPK (z. B. APKPure). Entpacken und
die Teile gemeinsam installieren:

```powershell
tools\platform-tools\adb.exe install-multiple base.apk split_*.apk
```

Vorher die Signatur jedes Teils prüfen (`apksigner verify --print-certs`), erwartet ist das Zertifikat mit
SHA-256 `69572e37…aa8c48`. Beim ersten Verbinden fragt Android einmal nach der USB-Berechtigung, dabei
„Immer“ wählen.

### Launcher selbst bauen
`android\build.py` braucht JDK 17 unter `tools\jdk\jdk-17*` und das Android-SDK unter `tools\android-sdk`
(platform `android-36`, build-tools `36.0.0`). Beides ist nicht im Git. Die Bezugsquellen stehen in
[tablet-setup.md](tablet-setup.md).

## Tablet schläft mit dem PC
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

## Update
Tablet per USB anstecken und **`update.bat`** doppelklicken (oder `.\install.ps1 -Update`). USB ist nötig, auch wenn das Tablet sonst im WLAN
läuft: Die App lässt sich nur so installieren. Hängt keins am Kabel, fragt das Skript nach dem Download danach; mit `s` geht es ohne Tablet weiter. Fragen zur
Einrichtung kommen keine:
1. **Neuen Stand holen.** Git-Klon: vorspulen (`git fetch`, `merge --ff-only`); ist eine eigene Änderung im Weg, bricht es ab, ohne etwas
   zu ändern. Entpacktes Zip: das neueste GitHub-Release, wenn es neuer ist. Ersetzte Dateien liegen danach in `tools\update\vorher`
   (nur die des letzten Updates). Einstellungen, Schlüssel und alles in `profiles\` bleiben unberührt. Hast du `games.json`, `mapfollow.json`,
   `spielstaende.json` oder ein mitgeliefertes Dashboard geändert, bleibt deine Fassung, und die neue liegt in `tools\update\nicht-uebernommen`.
   Was es in der neuen Version nicht mehr gibt, bleibt liegen.
2. **PC:** Python-Pakete und was schon eingerichtet ist (Star Citizen, Headtracking, Sensor-Helfer mit UAC-Abfrage, falls er neu ist). Hast du
   im Git-Klon den Code des Sensor-Helfers geändert, bleibt der alte (dann `install.ps1 -AllowLocalChanges`). Neues richtet es nicht ein. OpenCV und RapidOCR bleiben in der installierten Version;
   darf der Hub sie nicht lesen, repariert es die Rechte (UAC-Abfrage).
3. **Hub und Wächter** neu starten. Läuft gerade eine KI-Anfrage, bleibt der alte Hub mit einem Hinweis an.
4. **Tablets:** die Launcher-App auf allen angesteckten Geräten, die sie schon haben, jedes in seiner Betriebsart. War ein
   Tablet länger aus, holt es zuerst seine Play-Store-Updates nach; die Installation wartet dann ein paar Minuten.

Dazu möglich: `-SkipDownload` (nur den Stand im Ordner verteilen), `-SkipTablet`, `-SkipSensors`, `-Serial <Nr>`, `-Apk <Pfad>`. Meldet das Skript
einen anderen Schlüssel (selbst gebaute App gegen Release), die App am Tablet erst entfernen, dann mit `einrichten.bat` neu einrichten.

## Nach der Installation
- Taskleisten-Symbol: Modus am Tablet wählen, Spiel-Ansicht im WLAN erlauben, [Fenster am PC](guide.md#fenster-am-pc) und Panel-Editor öffnen, beenden.
- Aktualisieren: **`update.bat`** doppelklicken, siehe [Update](#update).
- Hub neu starten (nach Änderungen an `config.json` oder am Code in `bridge/`): `python -m bridge.restart` im Projektordner. Das Tablet ist
  nach wenigen Sekunden wieder verbunden. Geht nur mit Autostart, sonst beenden und neu starten.
  Während einer KI-Anfrage lehnt der Hub ab, dann nach der Antwort noch einmal aufrufen.
  Nach einem Update von Hand (ohne `update.bat`) auch die geplante Aufgabe „Tablet Deck Bridge“ einmal beenden und starten, damit der Wächter neu lädt.
- Logs: `bridge.log`, `supervise.log` im Projektordner.
- Autostart entfernen: `scripts\install-autostart.ps1 -Remove`. Alles entfernen: [Deinstallieren](#deinstallieren).
- **Automatisch erzeugen:** „Automatisch …“ im Editor baut ein Panel aus einer Vorlage und deiner Belegung.
  Wählbar: Darstellung (Bereiche im Raster wie das Cockpit oder einfache Kacheln) und optional „was schon auf
  Joystick/HOTAS oder Gamepad liegt, weglassen“ (Standard aus).
- **KI (optional, Anthropic/Claude oder OpenAI):** Anbieter, Schlüssel und (bei OpenAI) Modell unter ⚙ Einstellungen.
  „Mit KI suchen“ findet Steuerungs-Seiten im Netz; jede Taste wird danach vom Seitenleser auf der Seite bestätigt.
  „Automatisch … → Mit KI erstellen“ entwirft ein Panel für Spiele ohne Vorlage. Die KI
  wählt und gliedert nur Aktionen; Tasten erfindet sie nie (die kommen aus deiner Belegung, sonst trägst du sie
  ein). Unter „Prompt ansehen und anpassen“ steht der feste Teil (Regeln) und ein änderbarer Gestaltungsteil. Dafür im
  Editor oben rechts **⚙ Einstellungen** öffnen und einen eigenen Anthropic-API-Schlüssel eintragen
  (console.anthropic.com → API Keys; jede Erzeugung kostet etwas API-Guthaben). „Prüfen“ testet ihn kostenlos,
  „Entfernen“ löscht ihn. Er liegt nur in `secrets/anthropic.key` bzw. `secrets/openai.key` (nicht im Git, nicht im Zip, nie im Log).

## Einstellungen (`config.json`)

| Feld | Standard | Bedeutung |
|---|---|---|
| `language` | `"en"` | Sprache von Editor, Tablet und Taskleiste, `en` oder `de`. Setzen: Editor → ⚙ Einstellungen → Sprache (wirkt sofort) oder `install.ps1 -Language de` (läuft die Bridge schon: danach neu starten) |
| `tablet_modes` | – | Betriebsart pro Seriennummer, z. B. `{"ABC123": "companion"}`; überschreibt `tablet_mode` für dieses Gerät (siehe Begleit-Modus, mehrere Tablets) |
| `tablet_mode` | `"home"` | `"home"` = Startbildschirm-Modus (gerootetes Tablet, Launcher ersetzt den Android-Startbildschirm), `"companion"` = Begleit-Modus ohne Root, siehe unten. Ungültige Werte gelten als `home` (mit Logeintrag). Setzen: `install.ps1 -Companion` oder von Hand |
| `tablet_rotation` | `1` | feste Ausrichtung (0–3 wie Android `user_rotation`). spacedesk schaltet beim Start die automatische Drehung mit Hochformat ein: Der Launcher stellt die Ausrichtung wieder her, sobald er vorn ist (braucht `appops … WRITE_SETTINGS allow`, setzt `setup-launcher.ps1`), die Bridge prüft zusätzlich alle 30 s. `null` = nicht anfassen |
| `spacedesk_usb` | `false` (mit `-Spacedesk`: `true`) | Tablet beim Verbinden auf MTP+ADB stellen, damit der spacedesk-Treiber es übernehmen kann. Dadurch erscheint das Tablet im Explorer als Gerät |
| `spacedesk_silence` | `false` (mit `-Spacedesk`: `true`) | den Dialog „spacedesk Connection Notification“ ausblenden, der sonst bei jedem Anstecken mitten auf dem Hauptmonitor erscheint |
| `web` / `web_proxy_port` | `true` / `8766` | Web-Kachel: Internet für das Tablet über einen Proxy der Bridge (per USB). Erreichbar ist nur das öffentliche Internet, nicht das Heimnetz oder der PC |
| `wlan` | `{"enabled": true, "port": 8767}` | WLAN-Zugang mit TLS, siehe oben |
| `wlan_games` | – | Spiel-Ansicht (Karte, Quests, Kisten, Bilder) auch im WLAN, ab Werk an. `false` = nur per USB. Schalter: Taskleisten-Symbol → „Spiel-Ansicht auch im WLAN“ (wirkt sofort) |
| `game_exes` | – | Programme, die du am Tablet einem Spiel zugeordnet hast (**Spiel wählen** → **Zuordnen …**), z. B. `{"meinspiel.exe": "gothic-1-remake"}` |
| `auto_modes` / `auto_default` | `[]` / `null` | Tablet-Modus nach laufenden Programmen wechseln, z. B. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `tablet_sleep_with_pc` | `true` | Beim Herunterfahren oder Abmelden von Windows den Tablet-Bildschirm ausschalten. Beim nächsten Verbinden wird es wieder geweckt |
| `audio_output` | `{"avoid": "spacedesk", "prefer": null}` | Macht spacedesk seinen virtuellen Lautsprecher zum Standard, stellt die Bridge auf `prefer` zurück (ohne `prefer` bleibt es, wie es ist), z. B. `"Lautsprecher (Realtek USB Audio)"`. Den Gerätenamen findest du unter Windows-Einstellungen → Sound. Wechselst du selbst auf ein anderes Gerät, bleibt das unberührt |
| `headtracking` | – | Feineinstellung, siehe [headtracking.md](headtracking.md#feineinstellung) |

Weitere Felder stehen in der [README](../README.de.md#konfiguration).

## WLAN-Betrieb (ohne Kabel)
Touchpad, Ton-Feld, Panel, PC-Werte und die Web-Kachel laufen auch über WLAN. PC-Werte laufen über den Hub (Seite `/stats/`). spacedesk hat ein
eigenes WLAN in seiner App.

**Einrichten**
1. Tablet einmal ins WLAN bringen: Kachel „Android“ → Netzwerk & Internet → WLAN. Das Passwort gibst du
   am Tablet selbst ein.
2. Tablet einmal per USB anstecken: Die Bridge teilt dem Launcher dabei die WLAN-Adresse des PCs mit.
3. Kabel ab: Nach etwa 9 s wechselt der Launcher auf WLAN, der Statuspunkt wird **blau** (grün = USB,
   rot = getrennt). Kabel wieder dran: zurück auf USB.
4. Empfehlung: Im Router dem PC eine feste IP geben (DHCP-Reservierung). Der Launcher erfährt die
   Adresse nur per USB. Ändert sie sich, findet er den PC erst nach dem nächsten Anstecken wieder.

**Sicherheit**
- Verschlüsselt mit TLS. Die Bridge erzeugt dafür einmalig eine eigene CA in `tls/` (nicht im Git). Die
  APK enthält sie nicht (eine APK für alle PCs): Bei jedem Anstecken per USB schickt der Hub die öffentlichen
  Zertifikate (Wurzel und Zwischen-CA, nie einen Schlüssel) per ADB an den Launcher. Nur die ADB-Shell darf
  diesen Empfänger aufrufen. Wird `tls/` gelöscht, entsteht eine neue CA; das Tablet bekommt sie beim
  nächsten Anstecken.
- Jeder PC, dem du am Tablet USB-Debugging erlaubst, kann seine eigene CA setzen (er steuert das Tablet per
  ADB ohnehin). USB-Debugging deshalb nur für den eigenen PC bestätigen.
- Der Launcher prüft die Kette nur für die WLAN-Adresse des Hubs (Wurzel, Zwischen-CA, IP-Adresse im
  Zertifikat). Die Web-Kachel und alle anderen Verbindungen vertrauen nur den System-CAs.
- Die Zwischen-CA darf nur private IP-Adressen beglaubigen (auf dem Tablet geprüft). Selbst mit ihrem
  Schlüssel lassen sich keine fremden Webseiten fälschen.
- Ohne Kopplungsgeheimnis nimmt die Bridge über WLAN keine Steuerverbindung an. Editor und Senden bleiben
  nur am PC selbst erreichbar.
- Bilder und Texte, die der Hub vom Bildschirm liest, gehen im WLAN nur verschlüsselt an gekoppelte Geräte. Abschalten am PC:
  Taskleisten-Symbol → „Spiel-Ansicht auch im WLAN“, dann gibt es sie nur noch per USB.
- Im WLAN geht die Web-Kachel direkt ins Internet. Geräte im Heimnetz (Router, NAS, der PC) sind für
  den Launcher gesperrt, ausgenommen der Hub-Port 8767 (Modul `hardening`).

**Windows-Firewall**
Der WLAN-Zugang lauscht auf TCP 8767. Er muss nur im **privaten** Netz erreichbar sein. Eine passende
Regel (PowerShell als Administrator):

```powershell
New-NetFirewallRule -DisplayName "Tablet Deck (WLAN)" -Direction Inbound -Action Allow -Protocol TCP `
  -LocalPort 8767 -Profile Private -RemoteAddress LocalSubnet -Program "C:\Python313\pythonw.exe"
```

`-Program` muss das pythonw sein, mit dem die Bridge läuft (siehe geplante Aufgabe „Tablet Deck
Bridge“). Alternativ `-Program` weglassen, Port, `Private` und `LocalSubnet` grenzen bereits ein.

Hast du früher den Windows-Dialog „python.exe zulassen“ bestätigt, gibt es schon Regeln namens
„Python“. Sie erlauben **jeden** Port, auch in öffentlichen Netzen. Prüfen und auf „Privat“ beschränken
(oder löschen und die Regel oben verwenden). Solange sie gelten, ist die eingeschränkte Regel oben
wirkungslos:

```powershell
Get-NetFirewallRule -DisplayName Python | Format-Table DisplayName, Profile, Action
Get-NetFirewallRule -DisplayName Python | Set-NetFirewallRule -Profile Private
```

## Webseiten ans Tablet schicken
- Taskleisten-Symbol → „URL aus Zwischenablage ans Tablet“
- Kommandozeile: `python -m bridge.send https://…`
- Browser-Erweiterung (Chrome, Edge, Firefox): Rechtsklick → „Seite/Link/Bild ans Tablet senden“ oder das
  Symbol in der Leiste. Einrichten:
  1. Chrome/Edge: `chrome://extensions` bzw. `edge://extensions` → Entwicklermodus an → „Entpackte
     Erweiterung laden“ → Ordner `extension`. Firefox: `about:debugging` → „Temporäres Add-on laden“ →
     `extension\manifest.json` (bleibt nur bis zum Neustart von Firefox).
  2. Taskleisten-Symbol → „Schlüssel für Browser-Erweiterung kopieren“, in den Optionen der Erweiterung
     einfügen. Der Schlüssel (`send.key`) erlaubt nur das Senden von Webseiten, keine Tasten oder Maus.

Das Tablet wechselt dann in die Kachel „Web“. Dort lässt sich auch direkt eine Adresse eintippen.

## Weitergabe als Zip
Für Weitergabe an andere, die das Repo nicht klonen:

```powershell
python scripts\make_zip.py          # -> dist\TabletDeck-<git describe oder Datum>.zip
```

Das Paket enthält alle von git verwalteten Dateien plus `android\build\tablet-deck.apk` (fehlt sie, gibt es eine
Warnung; vorher `python android\build.py`). Nie enthalten sind `secrets\`, `tls\`, `*.key`, Logs, Zwischenspeicher,
Signierschlüssel (`*.keystore`), `tools\`, Lesezeichen und Verlauf (`bookmarks.json`, `web_history.json`),
`sensors.json`, die PC-gebundenen `config.json` und `launcher.json` (statt ihrer liegen die `*.example.json`
bei) sowie lokale Entwicklungsnotizen (`CLAUDE.md`, `PLAN.md`, `docs\weiter.md`, `docs\review.md`, falls vorhanden). Eine Prüfliste bricht den Bau ab, wenn eine Datei mit geheimnisverdächtigem Namen (`*.pem`, `.env` …)
oder Inhalt (privater Schlüssel, `sk-ant-…`) ins Paket käme; gemeldet werden nur Dateiname und Art des Fundes.

Empfänger: Zip entpacken, Schnellstart oben. Kopplungsgeheimnis (`secret.key`) und WLAN-Zertifikat entstehen
neu auf dem PC des Empfängers.

## Deinstallieren
**`deinstallieren.bat`** doppelklicken, danach den Ordner löschen. Eigene Panels liegen in `profiles\`, bei Bedarf vorher sichern. Das Skript
- beendet Hub, Wächter, adb und das Fenster am PC und entfernt den Autostart,
- entfernt den Sensor-Helfer (`C:\Program Files\TabletDeck\sensors` samt Aufgabe) und das Headtracking-Profil,
- gibt Ordner frei, die nur mit Administratorrechten zu löschen wären. Windows fragt dafür nach Administratorrechten.

Python, spacedesk, PawnIO und opentrack bleiben, am Ende steht der Befehl zum Entfernen. Die App am Tablet entfernst du dort unter Einstellungen, Apps.
Nur nachsehen, was läuft: `.\scripts\uninstall.ps1 -Check`.

## Fehlerbehebung
- **Der Hub startet nicht, in `bridge.log` steht `winerror 10013` oder „Port 8765 ist gesperrt“:** Ein anderes Programm belegt den Port, oder Windows
  hat ihn für Hyper-V, WSL oder Docker reserviert. Mit dem Tablet hat das nichts zu tun. `einrichten.bat` erneut starten: Es sucht einen freien Port und trägt
  ihn als `port` in `config.json` ein, beim Web-Proxy als `web_proxy_port`. Am Tablet ändert sich nichts, der Hub leitet per USB um. Nur in den
  Optionen der Browser-Erweiterung zum Senden musst du den neuen Port selbst eintragen. Von Hand: einen Port ab 8770 nehmen (8765 bis 8769 nutzt Tablet Deck
  selbst), danach `python -m bridge.restart`, oder `Start-ScheduledTask -TaskName "Tablet Deck Bridge"`, wenn der Hub nicht läuft.
- **WLAN-Port 8767 belegt oder gesperrt:** Den ändert das Skript nicht, weil Firewall-Regeln daran hängen. Das andere Programm beenden; welches es ist, zeigt
  `Get-NetTCPConnection -LocalPort 8767 -State Listen | % { Get-Process -Id $_.OwningProcess }`. Kommt nichts, hat Windows ihn wohl reserviert
  (`netsh int ipv4 show excludedportrange protocol=tcp`). Dann in einer PowerShell **als Administrator** dauerhaft freihalten, das trennt kurz das Netz von
  WSL, Docker und virtuellen Maschinen: `net stop winnat`, `netsh int ipv4 add excludedportrange protocol=tcp startport=8767 numberofports=1`,
  `net start winnat`.
- **Karten werden nicht eingelesen („0 von 1 Karten eingelesen“), Kisten bleiben leer, in `bridge.log` steht `Der Hub darf tools\mapfollow nicht lesen`, `Permission denied`
  oder `module 'cv2' has no attribute 'setNumThreads'`:** Die Einrichtung lief mit Administratorrechten, der Hub ohne darf die Ordner nicht lesen. `update.bat`
  starten und die Abfrage der Administratorrechte bestätigen. Von Hand in einer PowerShell **als Administrator** im Ordner von Tablet Deck:
  `icacls tools\mapfollow /reset /T /C /L /Q`, dasselbe für `tools\reader`, danach den Hub neu starten.
- **`su` wird verweigert** (`install-module.ps1` bricht ab): In der Magisk-App unter „Superuser“ den
  Eintrag „Shell“ erlauben.
- **Tablet wird nicht erkannt:** `tools\platform-tools\adb.exe devices`. Bei `unauthorized` den Dialog am
  Tablet bestätigen.
- **APK-Installation: `splice failed: EINVAL`:** Neuere adb-Versionen übertragen per „Streamed Install“, das
  scheitert auf manchen Tablets. `setup-launcher.ps1` versucht es dann selbst mit `--no-streaming`; von Hand:
  `tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.
- **„Bildschirm“ bleibt schwarz:** In der „spacedesk DRIVER Console“ muss unter COMMUNICATION INTERFACES
  „USB Cable Android“ an sein. Das Tablet einmal ab- und wieder anstecken.
- **PC-Ton kommt aus dem Tablet:** `audio_output.prefer` prüfen, er muss den Gerätenamen exakt enthalten.
- **Zustand des Tablets im Log:** Die Bridge schreibt alle 5 Minuten in `bridge.log`, wie viel Speicher frei
  ist und wie lange das Tablet läuft, dazu neue Android-Ereignisse (Neustart `SYSTEM_BOOT`, Abstürze, hängende
  Apps `…_anr`, System-Hänger `system_server_pre_watchdog`). Beim Anstecken stehen dort die letzten drei Starts.
  Suchbegriff: `Tablet <Seriennummer>:`.
- **Tablet zeigt „getrennt“, obwohl `bridge.log` „per USB verbunden“ meldet:** Meist hängt der
  WebView-Renderer (nach Tagen Laufzeit mit vollem Speicher). Ab 4.3 ersetzt der Launcher ihn nach 60 s selbst
  (höchstens zweimal je Ausfall; zu sehen mit `tools\platform-tools\adb.exe logcat -s TabletDeck`: „Renderer
  wird beendet“). Sonst die Launcher-App oder das Tablet neu starten. Bleibt es dann getrennt, kann es an der
  Bridge liegen, z. B. wenn sie die Steuerverbindung ablehnt: `bridge.log` prüfen.
- **Tablet wird mit dem PC nicht dunkel:** Im Wächter-Log (`supervise.log`) steht „Tablet … schlafen
  gelegt“. Steht dort „kein Tablet per USB/adb gefunden“, war es beim Herunterfahren nicht per adb verbunden.
- **Tablet zeigt Hochformat:** Der Launcher korrigiert das sofort, wenn er vorn ist, die Bridge spätestens nach 30 s. Sonst `tablet_rotation` und `adb shell appops get app.tabletdeck.launcher WRITE_SETTINGS` (muss `allow` sein, sonst `tablet\setup-launcher.ps1` erneut) prüfen.
- **`config.json`/`launcher.json` fehlen:** `python -m bridge.firstrun` legt sie aus den Beispielen an (die
  Bridge tut das beim Start ebenfalls). Kaputte Dateien: löschen und neu anlegen lassen.
- **Sensor-Werte fehlen:** `.\install.ps1 -Check`, Abschnitt „Sensor-Helfer“; Zuordnung: [sensors.md](sensors.md).
- **Logs:** `bridge.log`, `supervise.log` im Projektordner.
