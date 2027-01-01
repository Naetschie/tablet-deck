# Schalter von `install.ps1`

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
| `-Companion` | Begleit-Modus ohne Root: kein Startbildschirm. Gilt für das eingerichtete Gerät (`tablet_modes`); beim allerersten Gerät zusätzlich als Standard für alle (`tablet_mode`), mit `-SkipTablet` nur als Standard  |
| `-Interactive` | geführte Einrichtung mit Erklärungen und Verbindungstest (wie `einrichten.bat`); vorgegebene Schalter (`-Companion`, `-Light`, `-Spacedesk`, `-RemoveSpacedesk`, `-SkipSpacedesk`, `-RemoveHeadTracking`, `-SkipSensors`) gelten als schon beantwortet |
| `-Update` | [Update](../setup/update.md) ohne Fragen (wie `update.bat`); `-SkipDownload` holt dabei keinen neuen Stand |
| `-Light` | [Light-Modus](../setup/light-mode.md) für das angesteckte Gerät (schwache Tablets); startet die Bridge neu |
| `-StarCitizen` | Star Citizen einrichten: StarBreaker laden, Tastenbelegung aus dem Spiel lesen, Pakete für die Hologramme; spätere Läufe halten es ohne Schalter aktuell ([Details](../star-citizen/key-bindings.md)) |
| `-BindKeys` | dazu fehlende Tasten im Spiel automatisch belegen (mit Sicherung, nie über vorhandene) |
| `-Hud` | dazu der HUD-Look (Fläche HUD, Akzent Cyan) für alle Geräte ohne eigenes Farbschema |
| `-MapFollow` | [Karten-Kachel springt mit](../use/maps.md#karte-springt-mit): Bilderkennung (OpenCV) nach `tools\mapfollow`, rund 180 MB |
| `-Reader` | [Quests](../games/quests.md) genauer einlesen: RapidOCR nach `tools\reader`, rund 310 MB. Ohne liest Windows |
| `-HeadTracking` | [Headtracking über die Tablet-Kamera](../star-citizen/head-tracking.md): opentrack (UAC-Abfrage) und eigene Python-Umgebung in `tools\headtrack` (400 MB); spätere Läufe halten es aktuell. `-RemoveHeadTracking` entfernt es |
| `-ListDevices` | angesteckte Android-Geräte mit Seriennummer und Modell anzeigen, nichts ändern |
| `-Serial <Nr>` | nur dieses Gerät einrichten (weiteres Gerät, mehrere angesteckt; ohne den Schalter fragt das Skript) |
| `-Modules` | zusätzlich die Magisk-Module `chargectl` (Akku 45–55 %) und `hardening`, danach Tablet-Neustart |
| `-Apk <Pfad>` | diese Launcher-APK installieren (z. B. `tablet-deck.apk` aus den GitHub-Releases), wird nach `android\build\` kopiert |

## Was das Skript macht

## PC

1. Python ab 3.11 suchen und die Pakete aus `requirements.txt` installieren (`pip --user`).
   Fehlt Python, wird es installiert: per winget, ohne winget mit dem Installer von python.org (bis zum Start
   gegen Austausch gesperrt, Signatur der Python Software Foundation wird geprüft). Für alle Benutzer (UAC-Abfrage), mit `-SkipSensors` nur für den
   aktuellen Benutzer. Ein neues Terminal ist nicht nötig.
2. adb (Android platform-tools) nach `tools\platform-tools` laden, falls es dort fehlt. Die Google-Signatur
   von `adb.exe` wird geprüft.
3. Nur mit `-Spacedesk` (oder wenn schon eingerichtet): spacedesk-Treiber per `winget` installieren und „USB Cable Android“ einschalten. Windows fragt dabei
   nach Administratorrechten.
   Mit `-StarCitizen` bzw. `-HeadTracking` (oder wenn schon eingerichtet) folgen StarBreaker und Tastenbelegung
   ([Tastenbelegung](../star-citizen/key-bindings.md)) bzw. opentrack und die Kopferkennung
   ([Headtracking mit der Tablet-Kamera](../star-citizen/head-tracking.md)).
4. Autostart einrichten: geplante Aufgabe „Tablet Deck Bridge“ beim Anmelden, mit Wächter, der nach einem
   Absturz neu startet. Danach die Bridge starten. Sie legt beim ersten Start `secret.key` an (Kopplung).
5. Sensor-Helfer für die PC-Werte (ohne `-SkipSensors`, siehe [Alle PC-Werte freischalten](../setup/sensor-helper.md)):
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
