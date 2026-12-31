# Tablet Deck

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> [English](README.md) · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Android-Tablet als Erweiterung für den Windows-PC, per USB oder WLAN: Bedienpanel (Star Citizen u. a.), Touchpad,
Medien und Lautstärke, PC-Werte, Karten, auf Wunsch Zweitbildschirm (spacedesk) und Headtracking über die Tablet-Kamera.
Entwickelt auf einem Lenovo Tab M10 HD (TB-X505F, gerootet als Startbildschirm); andere Tablets und Handys ab Android 8
laufen ohne Root im [Begleit-Modus](docs/install.md#begleit-modus-ohne-root). Einrichtung des Lenovo: [docs/tablet-setup.md](docs/tablet-setup.md).

**Bedienung mit Bildern: [docs/guide.md](docs/guide.md)**

Änderungen je Version: [CHANGELOG.md](CHANGELOG.md)

![Tablet Deck: links die Leiste, rechts das Star-Citizen-Panel (Montage mit Beispieldaten)](docs/bilder/tablet-gesamt.png)

| | |
|---|---|
| ![Web-Kachel](docs/bilder/tablet-web.png) **Web** | ![Karten-Kachel mit einer Karte von Map Genie](docs/bilder/tablet-karten.png) **Karten** (hier: Map Genie) |
| ![PC-Werte](docs/bilder/tablet-pc-werte.png) **PC-Werte** | ![Panel für DayZ](docs/bilder/panel-dayz.png) **Panels für andere Spiele** (hier: DayZ) |

Läuft ein Spiel, zeigt das Panel die Karte und was du dir dazu gemerkt hast: Orte, Quests aus dem Tagebuch, Bilder, Notizen,
Timer, Makros und Rezepte, bei Survival-Spielen auch den Inhalt deiner Kisten. Karte, Quests, Rezepte und Kisten liest der Hub nur
vom Bildschirm ab. In unterstützten Spielen springt die Karte an deine Position. Einzelheiten im [Guide](docs/guide.md#bilder-notizen-und-timer).
Übersicht, PC-Werte und Ton gibt es auch als [Fenster am PC](docs/guide.md#fenster-am-pc), etwa für den zweiten Bildschirm.
Mit Freunden in derselben Welt könnt ihr eure [Kisten teilen](docs/guide.md#11-mit-freunden-teilen), über einen eigenen kleinen Server (ab Werk aus).
Geht etwas nicht, hilft [Problem melden](docs/guide.md#10-problem-melden) (ab Werk aus, du siehst vorher, was gesendet wird).

![Spiel-Ansicht: links die Karte mit eigener Position, rechts Markierungen und Quests (erfundenes Spiel)](docs/bilder/spiel-uebersicht.png)

| | |
|---|---|
| ![Rezepte mit vorhandenem und fehlendem Material (erfundenes Spiel)](docs/bilder/spiel-rezepte.png) **Rezepte:** was da ist und was fehlt | ![Kisten mit Popup, wo ein Ding liegt (erfundenes Spiel)](docs/bilder/spiel-kisten.png) **Kisten:** was in welcher Kiste liegt |

Für Star Citizen gibt es Cockpit Live mit Live-Daten aus dem Spiel:

![Rundgang durch die Seiten von Cockpit Live (Beispieldaten)](docs/bilder/rundgang.gif)

Cockpit Live nimmt die Farben des Schiffsherstellers an ([alle Hersteller](docs/star-citizen.md#farben-des-schiffsherstellers)):

![Cockpit Live in den Farben der Hersteller (Beispieldaten)](docs/bilder/herstellerfarben.gif)

So arbeiten die Teile zusammen (blau: der Weg eines Tastendrucks). Im WLAN gehen Web und Karten direkt ins Internet:

![Architektur: Das Tablet schickt Tastendrücke an den Hub am PC, der gibt sie ans Spiel; Live-Daten und PC-Werte kommen zurück](docs/bilder/architektur.svg)

Prozesse, Ports und Module im Detail: [docs/architecture.md](docs/architecture.md)

## Installation
Am einfachsten: **`einrichten.bat`** doppelklicken - die geführte Einrichtung erklärt jeden Schritt, prüft die
Verbindung zum Tablet und schlägt Betriebsart und Light-Modus passend zum Gerät vor.
`powershell -ExecutionPolicy Bypass -File .\install.ps1` richtet PC und (angestecktes) Tablet ohne Fragen ein:
Python (falls es fehlt), Python-Pakete, adb, Autostart, Launcher (mit `-Spacedesk` auch den Zweitbildschirm). Die Launcher-App
(`tablet-deck.apk`) liegt in den [Releases](https://github.com/Naetschie/tablet-deck/releases); das Skript lädt
sie selbst, wenn sie fehlt, oder nimmt sie mit `-Apk <Pfad>`. Details und Fehlersuche:
[docs/install.md](docs/install.md).

Aktualisieren: Tablet anstecken und **`update.bat`** doppelklicken ([was es macht](docs/install.md#update)).

## Start
`start.bat` (oder `python -m bridge`). Der Hub
- liefert die Tablet-Seiten aus und nimmt Eingaben per WebSocket an (`/ws`, Launcher-Steuerung `/ctl`),
- richtet für jedes angesteckte Tablet `adb reverse` ein, hält es wach, öffnet den Launcher und stellt
  die Uhrzeit des Tablets (beim Verbinden und stündlich),
- zeigt ein Taskleisten-Symbol (Modus am Tablet wählen, Seiten neu laden, beenden),
- wechselt den Tablet-Modus automatisch nach laufenden Programmen (`auto_modes`).

Sicherheit: Verbindung weg → alle gehaltenen Tasten und Maustasten werden losgelassen. Nur Seiten des
Hubs (Origin-Prüfung, CSP) dürfen Eingaben senden.

## Konfiguration
`config.json`:

| Feld | Bedeutung |
|---|---|
| `language` | Sprache von Editor, Tablet und Taskleiste: `en` (Standard) oder `de`; umschalten: Editor → Einstellungen → Sprache |
| `host` / `port` | `127.0.0.1:8765` = nur USB; das WLAN hat einen eigenen Zugang (`wlan`, siehe [docs/install.md](docs/install.md#wlan-betrieb-ohne-kabel)) |
| `output` | `keyboard` (Panel-Tasten per SendInput) |
| `tablet_autostart` | beim Anstecken den Launcher in den Vordergrund holen |
| `tablet_mode` | `home` (Standard: Launcher ist der Startbildschirm, Root) oder `companion` (normale App ohne Root, `install.ps1 -Companion`; siehe [docs/install.md](docs/install.md#begleit-modus-ohne-root)) |
| `tablet_lights` | Light-Modus für schwache Tablets je Seriennummer (`install.ps1 -Light` oder Editor → Einstellungen; siehe [docs/install.md](docs/install.md#light-modus-schwache-tablets)) |
| `tablet_theme` | Farbschema für alle Geräte ohne eigene Wahl, z. B. `{"surface": "schwarz", "accent": "violett"}` (Flächen `standard`, `schwarz`, `kontrast`, `hud`; Akzente `blau`, `cyan`, `violett`, `pink`, `weiss`; pro Gerät: Editor → Einstellungen) |
| `tablet_timezone` | Zeitzone für das Tablet (z. B. `Europe/Berlin`) |
| `tray` | Taskleisten-Symbol an/aus |
| `auto_modes` / `auto_default` | z. B. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `headtracking` | Feineinstellung des Headtrackings, siehe [docs/headtracking.md](docs/headtracking.md#feineinstellung) |
| `holo`, `star_citizen` | Star Citizen: Hologramme (Ablage, aus) und Einrichtung, z. B. `{"starbreaker": "<Pfad>"}`, falls nicht in `tools/`; siehe [docs/star-citizen.md](docs/star-citizen.md) |
| `tablet_rotation`, `spacedesk_usb`, `spacedesk_silence`, `audio_output`, `web`, `web_proxy_port`, `tablet_sleep_with_pc` | siehe [docs/install.md](docs/install.md#einstellungen-configjson) |

`launcher.json`: Kacheln des Launchers. `web` mit `path` (optional `port` für einen anderen Dienst am PC,
z. B. ein Dashboard; die Bridge leitet ihn per adb weiter), `app` mit Paketname, `browser` für
fremde Webseiten. `"start": true` wählt die Kachel beim Start, `"small": true` zeigt sie nur als
Symbol unten in der Leiste neben dem Ton-Knopf (hochkant nur, wenn es sonst eng wird).
Änderungen werden live übernommen.

`games.json`: Spiele mit Programmnamen (`exe`, für die Erkennung), Steam-AppID, Reihenfolge der Panels
und Kartenanbietern. Läuft ein Spiel, zeigt die Kachel per USB und im WLAN die Spiel-Ansicht (die Tasten-Panels öffnen dort die drei Punkte,
**Tasten-Panel öffnen**), bei Star Citizen, und im WLAN, wenn du sie dort im Taskleisten-Menü ausschaltest, das erste Tasten-Panel, falls es eines gibt (Wechsel per Reiter bleibt bis zum nächsten Spielwechsel); `"game_panel": false` in config.json schaltet den Kachelwechsel ab.
Installierte Spiele ohne Eintrag (Steam, Epic, GOG usw.) schlägt der Hub im Hintergrund bei Map Genie nach und
bietet deren Karten direkt in der Karten-Kachel an (Ergebnis 30 Tage in `mapgenie_cache.json`). Dabei gehen die
Namen der installierten Spiele an mapgenie.io (eine Anfrage je Spiel und Monat).

Ob ein Spiel ein Survival-Spiel ist (Rezepte und Kisten von Anfang an), sieht der Hub an den Tags bei Steam nach, einmal je Spiel, wenn es zum
ersten Mal gezeigt oder gestartet wird (Ergebnis in `gemerkt/spielarten.json`). **Dafür schickt der Hub das Spiel an Steam:** die Steam-AppID, wenn
sie bekannt ist, sonst den Namen des Spiels. Abschalten: Editor → Einstellungen → **Art des Spiels** oder `"steam_kinds": false` in config.json; dann
gilt nur eine eingebaute Namensliste.

`profiles/<spiel>/<panel>.json`: ein Panel (Titel, Seiten, Tasten), live neu geladen. `key` =
Tastenkombination (z. B. `"LALT+F"`), `mode: "hold-confirm"` löst erst nach `holdMs` Halten aus. Tasten
ohne Belegung sind gestrichelt. Ein altes `layout.json` (frühe Versionen) wird beim ersten Start als
`profiles/star-citizen/main.json` übernommen; sonst ist für Star Citizen das mitgelieferte Panel **Cockpit Live**
der Standard (siehe `docs/star-citizen.md`).

### Star-Citizen-Telemetrie (ab Star Citizen 5.0)
Das Panel **Cockpit Live** zeigt den Live-Zustand des Spiels (Schiff, Schilde, Energie, Flug, Quantum, Pilot,
verfolgter Auftrag). Der Hub liest ihn über die offizielle lokale Schnittstelle des Spiels (`127.0.0.1:2942`, nur
dieser PC); sie muss im Spiel eingeschaltet sein (`install.ps1 -StarCitizen` richtet den Rest ein, Einzelheiten in `docs/star-citizen.md`).
- **Daten:** nur für die Anzeige im Panel - darunter Spielername, Ort, verfolgter Auftrag, Kontostand (aUEC), CrimeStat und
  Körperwerte. Empfänger ist allein dein Tablet (USB oder verschlüsselt im WLAN). Der Hub liest mit, solange
  das Spiel läuft, auch ohne offenes Panel. Die Werte liegen nur im Arbeitsspeicher des Hubs; gespeichert wird nur die
  Liste deiner Joysticks (für den Hinweis, wenn einer fehlt; dazu die Kartendaten, siehe unten), nichts verlässt PC und Tablet. Die Systemkarte ist in der
  Vorgabe aus; eingeschaltet lädt der PC Orte und Entfernungen von uexcorp.space (api.uexcorp.uk),
  behält sie und deine letzten Quantumsprünge (Schiffstyp, Strecke, Dauer) lokal und sendet nichts aus dem Spiel. Das Log enthält nur
  Statuswechsel, keine Werte. Die Passphrase des Spiels wird nie geloggt oder ans Tablet geschickt.
- **Aktionen:** Das Panel löst nur etwas aus, wenn du tippst - nie automatisch aus der Telemetrie. Normalerweise ist
  das ein Tastendruck nach deiner Belegung. Hat eine Aktion keine Taste (z. B. Mining-Modus, Türen), löst der Hub sie
  über dieselbe Schnittstelle des Spiels aus; das geht nur aus dem mitgelieferten Panel Cockpit Live.
- **Grenzen:** Energiestufen, Munition, eigene Raketen, Ladung und Koordinaten meldet das Spiel nicht.
- Die Anbindung nutzt Dateien aus dem Star Citizen SDK von RSI; für sie gelten die Star Citizen Developer Terms
  (nur kostenlos, nicht kommerziell, nur für Star Citizen), siehe `LICENSE-EXCEPTION.md`.
- Tablet Deck ist ein unabhängiges Projekt und wird weder von Cloud Imperium Games noch von RSI unterstützt.
- Fragen, Fehler und Datenschutz: [GitHub-Issues](https://github.com/Naetschie/tablet-deck/issues). Dort bitte
  keine Passphrasen, Logs mit Heimnetz-Daten oder andere vertrauliche Angaben posten.

### Headtracking über die Tablet-Kamera (optional)
`install.ps1 -HeadTracking`, dann der Kamera-Knopf am Tablet: Kopf drehen, in Star Citizen umschauen. Bilder gehen nur per
USB an den eigenen PC und werden nicht gespeichert. Einzelheiten: [docs/headtracking.md](docs/headtracking.md).

`panels/<spiel>/<name>.json`: **mitgelieferte** Panels (im Git und im Zip, schreibgeschützt). Sie erscheinen
im Editor und am Tablet mit Schloss neben den eigenen (`profiles/`), nichts wird verdeckt; intern heißen sie
`<spiel>/std--<name>`. Bearbeiten geht nur über „Kopie bearbeiten“ (landet als `<name>-eigen` in `profiles/`),
Updates ändern daher nie etwas Eigenes. Hat ein Spiel eigene Panels, bleibt das erste eigene das Standard-Panel;
ein mitgeliefertes ist nur der Rückfall. Tasten mit `sc` bekommen beim Laden die echte Star-Citizen-Belegung.

## Ton-Feld: Lautstärke, Mixer, Wiedergabe
Der kleine Lautsprecher-Knopf in der Leiste klappt die Seite `/ton/` über der aktuellen Ansicht auf (kein
Moduswechsel, gehaltene Tasten bleiben; `SoundPane.java`, gemeinsam mit dem Helligkeits-Regler `BrightPane.java`: `PopPane.java`). Wer lieber eine Kachel möchte: in `launcher.json`
`{"id": "sound", "title": "Ton", "type": "web", "path": "/ton/"}`.
Unter dem Gesamt-Regler zeigt die Seite je App einen Regler mit Stumm-Knopf (Apps mit mehreren
Audio-Sitzungen erscheinen einmal, Systemklänge als „Systemklänge“) und darunter die Wiedergabegeräte; ein Tipp
stellt die Standard-Ausgabe um. Nachrichten (`/ws`, Details in `bridge/pcinput.py`):
- Tablet → PC: `{"t":"app_volume","k":"1234","v":0.4}`, `{"t":"app_mute","k":"1234","on":true}`,
  `{"t":"output","id":"…"}` (`k` = PID als Text oder `"sys"`; nur Geräte-IDs aus der aktuellen Liste gelten)
- PC → Tablet: `{"t":"mixer","sessions":[{"k","name","v","mute"}],"devices":[{"id","name"}],"default":"id"}`,
  etwa jede Sekunde, nur bei Änderung; beim Verbinden gleich nach `hello`. Läuft ein Spiel, trägt dessen
  Prozess den Spielnamen, sonst gilt die Programmbeschreibung der exe.

## Tablet-Teil
- Launcher bauen und einrichten: `python android/build.py`, dann `tablet\setup-launcher.ps1`
- Magisk-Module: `tablet\install-module.ps1 tablet\<modul>\module -Reboot`
  - `chargectl`: Akku zwischen 45 und 55 % halten
  - `hardening`: Fabrik-Testdienste aus, Firewall gegen eingehende Verbindungen
  - `selinux-fix`: vorbereitete SELinux-Regeln (Tablet läuft noch permissive, siehe docs/tablet-setup.md)
- Werkzeuge (JDK, Android-SDK, platform-tools, Firmware) liegen in `tools/` und sind nicht im Git.

## Tests
`python -m unittest discover -s tests -q`, dazu `python tests/smoke_bridge.py` gegen einen laufenden Hub (sendet nur
Tasten ohne Belegung). Bilder der Doku neu erzeugen: `python scripts/screenshots.py`.
`python scripts/pruefstand.py` nimmt ein Spielfenster auf und spielt es durch die Erkennung von Quests, Kisten und Karte ab (nur lokal).

## Lizenz
GNU General Public License v3.0, siehe `LICENSE`, mit einer zusätzlichen Erlaubnis für die
Star-Citizen-Telemetrie (`LICENSE-EXCEPTION.md`): `bridge/sctelemetry/proto/` und der daraus erzeugte Code stehen
unter den Star Citizen Developer Terms von RSI, nicht unter der GPL. Fremde Bestandteile (Icons, Schriften,
Abhängigkeiten): `THIRD_PARTY.md`.
