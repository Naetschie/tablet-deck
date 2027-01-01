# Installieren

Zwei Wege, je nach Tablet:

- [**Begleit-Modus**](../setup/companion.md): jedes Android-Tablet, ohne Root. Die Launcher-App läuft als normale App.
- **Startbildschirm-Modus** (optional): gerootetes Tablet (Lenovo TB-X505F mit Magisk), die App ersetzt den
  Android-Startbildschirm. Siehe [Tablet als Startbildschirm](../setup/home-screen.md).

## Voraussetzungen

Windows 10/11, das Tablet per USB am PC, am Tablet in den Entwickleroptionen
**USB-Debugging** an (beim ersten Anstecken den Dialog „USB-Debugging zulassen“ bestätigen). Fehlt Python
(ab 3.11), installiert `install.ps1` es selbst (winget, sonst python.org): für alle Benutzer mit einer
UAC-Abfrage, weil der Sensor-Helfer das braucht; mit `-SkipSensors` nur für den aktuellen Benutzer.

## Mit geführter Einrichtung

So geht es am einfachsten: Tablet Deck [herunterladen](https://github.com/Naetschie/tablet-deck/releases/latest) (**Source code (zip)**), entpacken und den Ordner, in dem `install.bat` liegt, in deinen Benutzerordner legen (z. B. `C:\Users\<Name>\TabletDeck`) und
**`install.bat`** doppelklicken, nicht über **Als Administrator ausführen**: Der Hub läuft später ohne diese Rechte. Wo es sie braucht, fragt Windows danach.
Zeigt Windows keine Endungen an, ist es die Datei **install** vom Typ **Windows-Batchdatei**.

Im Benutzerordner darf der Hub immer schreiben, unter `C:\Program Files` nie, und **Downloads** oder OneDrive werden aufgeräumt oder synchronisiert. Die geführte
Einrichtung erklärt jeden Schritt, prüft die Verbindung zum Tablet (Entwickleroptionen, USB-Debugging,
Freigabe-Dialog), liest das Tablet aus (Android, RAM, Grafik, Root) und schlägt danach Begleit- oder
Startbildschirm-Modus und den [Light-Modus](../setup/light-mode.md) vor. Sie fragt, ob Zweitbildschirm und
alle PC-Werte, Star Citizen und das Headtracking eingerichtet werden sollen, und prüft am Ende, ob sich das Tablet beim PC meldet. Dasselbe in
PowerShell: `.\install.ps1 -Interactive`.

Danach siehst du das Taskleisten-Symbol am PC und die App „Tablet Deck“ am Tablet. Weiter mit den [ersten Schritten](first-steps.md).

## Mit einem Befehl

Ohne Fragen geht es in PowerShell, im Projektordner (bzw. im entpackten Zip, siehe [Weitergabe als Zip](../background/development.md#weitergabe-als-zip)):

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Companion
```

Soll das Tablet auch als Zweitbildschirm dienen (spacedesk), zusätzlich `-Spacedesk`. Das Skript lässt sich beliebig oft ausführen;
was schon eingerichtet ist, überspringt es. `.\install.ps1 -Check` ändert nichts und listet auf, was fehlt.

Beim ersten Mal legt das Skript (bzw. der erste Start der Bridge) `config.json` und `launcher.json` aus
`config.example.json` und `launcher.example.json` an. Diese beiden Dateien gehören zu deinem PC und stehen nicht
im Git; vorhandene Dateien werden nie überschrieben. Die Kachel „Bildschirm“ gibt es nur
mit `-Spacedesk`. Das WLAN-Zertifikat schickt der Hub bei jedem Anstecken per USB ans Tablet (siehe [WLAN](../setup/wifi.md)).

## Woher die App kommt

Die Launcher-App liegt fertig als `tablet-deck.apk` in den
[GitHub-Releases](https://github.com/Naetschie/tablet-deck/releases). `install.ps1` lädt die zur Version passende
APK selbst, wenn keine Build-Werkzeuge da sind. Geprüft werden die SHA-256-Prüfsumme aus der GitHub-API und das
Zertifikat im Signaturblock (`android\release-cert.sha256`, fängt einen falschen Schlüssel ab); du vertraust
damit den Releases dieses Repos. Offline, bei
einer Version ohne Release (z. B. ein Zip vom aktuellen Stand) oder wenn die GitHub-API gerade nicht antwortet
(Grenze 60 Anfragen pro Stunde): die Datei nach `android\build\` legen oder mit `-Apk <Pfad>` angeben.

## Sprache

Die Oberfläche ist ab Werk englisch. Auf Deutsch umstellen: Editor → **⚙ Settings** → Language, oder
`install.ps1 -Language de`. Der Editor übernimmt das sofort; nach `-Language` die Bridge neu starten, falls sie schon lief.
Die Einstellung (`language` in `config.json`) gilt für Einrichtung, Editor, Tablet und Taskleisten-Menü; die
Browser-Erweiterung folgt der Sprache des Browsers. Mitgelieferte Panels und Dashboards werden übersetzt, eigene behalten
ihre Beschriftung. Die Launcher-App bekommt die Sprache vom Hub (englisch bis zur ersten Verbindung). Die Logs sind deutsch.
