# Selbst bauen und weitergeben

## Launcher selbst bauen

`android\build.py` braucht JDK 17 unter `tools\jdk\jdk-17*` und das Android-SDK unter `tools\android-sdk`
(platform `android-36`, build-tools `36.0.0`). Beides ist nicht im Git. Die Bezugsquellen stehen in
[Lenovo Tab M10 HD umrüsten](lenovo.md).

## Tablet-Teil

- Launcher bauen und einrichten: `python android/build.py`, dann `tablet\setup-launcher.ps1`
- Magisk-Module: `tablet\install-module.ps1 tablet\<modul>\module -Reboot`
  - `chargectl`: Akku zwischen 45 und 55 % halten
  - `hardening`: Fabrik-Testdienste aus, Firewall gegen eingehende Verbindungen
  - `selinux-fix`: vorbereitete SELinux-Regeln (Tablet läuft noch permissive, siehe [Lenovo Tab M10 HD umrüsten](lenovo.md))
- Werkzeuge (JDK, Android-SDK, platform-tools, Firmware) liegen in `tools/` und sind nicht im Git.

## Tests

`python -m unittest discover -s tests -q`, dazu `python tests/smoke_bridge.py` gegen einen laufenden Hub (sendet nur
Tasten ohne Belegung). Bilder der Doku neu erzeugen: `python scripts/screenshots.py`.
`python scripts/pruefstand.py` nimmt ein Spielfenster auf und spielt es durch die Erkennung von Quests, Kisten und Karte ab (nur lokal).

## Weitergabe als Zip

Für Weitergabe an andere, die das Repo nicht klonen:

```powershell
python scripts\make_zip.py          # -> dist\TabletDeck-<git describe oder Datum>.zip
```

Das Paket enthält alle von git verwalteten Dateien plus `android\build\tablet-deck.apk` (fehlt sie, gibt es eine
Warnung; vorher `python android\build.py`). Nie enthalten sind `secrets\`, `tls\`, `*.key`, Logs, Zwischenspeicher,
Signierschlüssel (`*.keystore`), `tools\`, Lesezeichen und Verlauf (`bookmarks.json`, `web_history.json`),
`sensors.json`, die PC-gebundenen `config.json` und `launcher.json` (statt ihrer liegen die `*.example.json`
bei) sowie lokale Entwicklungsnotizen. Eine Prüfliste bricht den Bau ab, wenn eine Datei mit geheimnisverdächtigem Namen (`*.pem`, `.env` …)
oder Inhalt (privater Schlüssel, `sk-ant-…`) ins Paket käme; gemeldet werden nur Dateiname und Art des Fundes.

Empfänger: Zip entpacken, [Installieren](../start/install.md). Kopplungsgeheimnis (`secret.key`) und WLAN-Zertifikat entstehen
neu auf dem PC des Empfängers.
