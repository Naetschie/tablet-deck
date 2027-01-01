# Tablet Deck

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> [English](README.md) · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Ein Android-Tablet als Erweiterung für den Windows-PC, per USB oder WLAN: Bedien-Panels (Star Citizen und andere Spiele),
Touchpad, Medien und Lautstärke, PC-Werte, Karten und auf Wunsch ein Zweitbildschirm (spacedesk) und Headtracking mit der Tablet-Kamera.
Entwickelt auf einem Lenovo Tab M10 HD (TB-X505F, gerootet, als Startbildschirm); andere Tablets und Handys ab Android 8 laufen
ohne Root im [Begleit-Modus](docs/de/setup/companion.md).

**[Dokumentation](https://naetschie.github.io/tablet-deck/de/)** · [Installieren](docs/de/start/install.md) · [Erste Schritte](docs/de/start/first-steps.md) · [Fehler beheben](docs/de/setup/troubleshooting.md) · [Änderungen](CHANGELOG.md)

![Tablet Deck: links die Leiste, rechts das Star-Citizen-Panel (Montage mit Beispieldaten)](docs/bilder/tablet-gesamt.png)

## Installieren

1. Am Tablet USB-Debugging einschalten und es an den PC anstecken.
2. Den Ordner, in dem `install.bat` liegt, in deinen Benutzerordner legen, z. B. `C:\Users\<Name>\TabletDeck`.
3. **`install.bat`** doppelklicken, nicht als Administrator starten. Die geführte Einrichtung fragt nach der Sprache, erklärt jeden Schritt und prüft die Verbindung.

Voraussetzungen, Schalter und andere Wege: [Installieren](docs/de/start/install.md). Aktualisieren: **`update.bat`** doppelklicken, deinstallieren: **`uninstall.bat`**.
Die Oberfläche gibt es auf Englisch (ab Werk) und Deutsch; weitere Sprachen brauchen nur eine Datei, siehe [CONTRIBUTING.md](CONTRIBUTING.md#sprachen).

## Was es kann

| | |
|---|---|
| ![Spiel-Ansicht: links die Karte mit eigener Position, rechts Markierungen und Quests (erfundenes Spiel)](docs/bilder/spiel-uebersicht.png) **[Spiel-Ansicht](docs/de/games/game-view.md):** Karte, [Quests](docs/de/games/quests.md), Bilder, Notizen und Timer neben dem Spiel | ![Karten-Kachel mit einer Karte von Map Genie](docs/bilder/tablet-karten.png) **[Karten](docs/de/use/maps.md):** in unterstützten Spielen springt die Karte zu deiner Position |
| ![Rezepte mit vorhandenem und fehlendem Material (erfundenes Spiel)](docs/bilder/spiel-rezepte.png) **[Rezepte](docs/de/games/recipes.md):** was du hast und was fehlt | ![Kisten mit Popup, wo ein Ding liegt (erfundenes Spiel)](docs/bilder/spiel-kisten.png) **[Kisten](docs/de/games/chests.md):** was in welcher Kiste liegt, auch [mit Freunden geteilt](docs/de/coop/start.md) |
| ![PC-Werte](docs/bilder/tablet-pc-werte.png) **[PC-Werte](docs/de/use/pc-stats.md):** Auslastung, Temperaturen, Lüfter, FPS | ![Panel für DayZ](docs/bilder/panel-dayz.png) **[Tasten-Panels](docs/de/panels/button-panels.md):** selbst bauen oder [erzeugen lassen](docs/de/panels/generate.md) |

Ohne Tablet laufen Übersicht, PC-Werte und Ton auch als [Fenster am PC](docs/de/use/pc-window.md).

### Star Citizen

[Cockpit Live](docs/de/star-citizen/cockpit-live.md) zeigt den Live-Zustand deines Schiffs über die offizielle lokale Schnittstelle des Spiels. Es löst nur etwas aus, wenn du tippst.

![Rundgang durch die Seiten von Cockpit Live (Beispieldaten)](docs/bilder/rundgang.gif)

- **Daten:** nur für die Anzeige im Panel - darunter Spielername, Ort, verfolgter Auftrag, Kontostand (aUEC), CrimeStat und
  Körperwerte. Empfänger ist allein dein Tablet (USB oder verschlüsselt im WLAN). Der Hub liest mit, solange
  das Spiel läuft, auch ohne offenes Panel. Die Werte liegen nur im Arbeitsspeicher des Hubs; gespeichert wird nur die
  Liste deiner Joysticks (für den Hinweis, wenn einer fehlt; dazu die Kartendaten), nichts verlässt PC und Tablet. Die Systemkarte ist in der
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

## Datenschutz und Sicherheit

- Karte, Quests, Rezepte und Kisten liest der Hub nur vom Bildschirm. Im Speicher des Spiels ändert er nichts.
- Was wann ins Internet geht, steht unter [Was Tablet Deck liest und sendet](docs/de/background/privacy.md).
- Bricht die Verbindung ab, werden alle gehaltenen Tasten und Maustasten losgelassen. Nur Seiten des Hubs dürfen Eingaben senden.
- Fragen, Fehler und Datenschutz: [GitHub-Issues](https://github.com/Naetschie/tablet-deck/issues). Dort bitte keine Passphrasen, Logs mit Heimnetz-Daten
  oder andere vertrauliche Angaben posten.

## So funktioniert es

Blau ist der Weg eines Tastendrucks. Im WLAN gehen Web und Karten direkt ins Internet.

![Architektur: Tablet und PC sind per USB oder WLAN verbunden, der Hub drückt Tasten im Spiel und liest es aus; wer mit Freunden teilt, verbindet den Hub mit dem eigenen Koop-Server](docs/bilder/architektur.svg)

Mehr: [Prozesse, Ports und Module](docs/de/background/how-it-works.md), [Einstellungen](docs/de/reference/config.md), [Dateien](docs/de/reference/files.md),
[selbst bauen](docs/de/background/development.md), [mitmachen](CONTRIBUTING.md).

## Lizenz
GNU General Public License v3.0, siehe `LICENSE`, mit einer zusätzlichen Erlaubnis für die
Star-Citizen-Telemetrie (`LICENSE-EXCEPTION.md`): `bridge/sctelemetry/proto/` und der daraus erzeugte Code stehen
unter den Star Citizen Developer Terms von RSI, nicht unter der GPL. Fremde Bestandteile (Icons, Schriften,
Abhängigkeiten): `THIRD_PARTY.md`.
