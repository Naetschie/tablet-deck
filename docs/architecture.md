# Architektur

<img src="bilder/flaggen/gb.svg" alt="" width="20"> [English](architecture.en.md) · <img src="bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Einen Überblick gibt das Bild in der [README](../README.de.md). Hier folgt eine Ebene tiefer: welche Prozesse laufen,
über welche Ports sie sprechen und welche Datei was macht.

![Aufbau im Detail: oben die Launcher-App, darunter die Kanäle mit Ports, der Hub mit seinen Modulen und die weiteren Prozesse am PC](bilder/architektur-detail.svg)

## Weg eines Tastendrucks

1. Die Seite am Tablet schickt beim Berühren `down` mit Taste und Panel über `/ws`, beim Loslassen `up`. Gesicherte
   Tasten senden erst nach dem Halten bzw. dem zweiten Tipp.
2. Der Hub sucht die Taste im Panel und merkt sich ihre Belegung bis zum Loslassen, auch wenn das Panel inzwischen
   geändert wird.
3. Normale Tasten drückt er 80 ms lang, egal wie lange der Finger liegt. Tasten mit `hold` hält er so lange wie der Finger.
   Wertet das Spiel nur lange Drücke (`press_ms`), hält er beide mindestens so lange.
4. Windows bekommt den Druck per `SendInput` als Scancode, das aktive Fenster empfängt ihn wie von einer Tastatur.
5. Bricht die Verbindung ab, lässt der Hub alles los, was dieses Tablet hält. Beim Wechsel der Ansicht lässt er alles
   Gehaltene los, beim Ende des Spiels die Tasten der Panels.

## Was der Hub vom Bildschirm liest

Außer bei Star Citizen gibt es keine Schnittstelle zum Spiel. Der Hub liest deshalb vom Bildschirm ab. Von selbst nimmt er nur das
Fenster des Spiels auf, und nur, wenn es vorn ist. Nach einem Tipp am Tablet holt er das Spiel dafür nach vorn; läuft kein erkanntes
Spiel, nimmt er das vordere Fenster. Er liest dabei nicht im Speicher des Spiels und ändert nichts daran.

| Was | Wann | Wie |
|---|---|---|
| Kartenposition | beim Druck auf die Kartentaste | Bildvergleich (OpenCV) mit der eingelesenen Karte von Map Genie |
| Kisten (braucht OpenCV) | von selbst, bei Survival-Spielen | Raster, Symbole und Mengen im Bild, Namen über die Texterkennung |
| Quests, Rezepte, gemerkte Bilder | nach einem Tipp am Tablet | Texterkennung von Windows, ohne Internet |

Bilder fürs Lesen werden danach verworfen. Auf Dauer bleiben im Ordner `gemerkt` die Texte und Listen, die Bilder, die du selbst
merkst, und die Symbole der Dinge. Alles kommt per USB oder WLAN ans Tablet, im WLAN verschlüsselt und nur auf gekoppelte Tablets. Ausschalten kannst du es dort am PC, dann geht nur noch die Position ins WLAN. Ins Internet geht davon nur etwas, wenn
du die KI fragst (Hinweise, Fundorte): dann der Name des Spiels, der Text der Quest
oder die Materialien des Rezepts und die Kategorien der Karte, nie ein Bild. Davon getrennt fragt der Hub einmal je Spiel bei Steam nach dessen Tags
(`bridge/steamkind.py`, abschaltbar): mit der AppID, ohne sie mit dem Namen des Spiels. **Problem melden** (`bridge/report.py`, ab Werk aus) schickt Logs, Angaben zum PC,
die Kistenliste, den eigenen Text und auf Wunsch ein Bild an den Koop-Server, aber nur nach Vorschau und Tipp auf **Senden**.
Ausnahme ist **Abstürze automatisch senden** (eigener Schalter, ab Werk aus): Nach einem Absturz gehen die bereinigten Logs und die Angaben zum PC ohne Rückfrage dorthin, ohne Bild und
Kistenliste, höchstens einmal am Tag. **Mit Freunden teilen** (`bridge/koop.py`, `bridge/share.py`, ab Werk aus) schickt
Überschrift und Inhalt der geteilten Kisten sowie Symbole und Namen der Dinge darin dorthin, außerdem Stellen auf der Karte mit ihrer Notiz, wenn du sie teilst,
und deinen Rucksack, solange du ihn zeigst (ab Werk aus). Den Stand einer Runde legt der Hub getrennt unter `gemerkt/<spiel>/runde/` ab, die eigene Liste bleibt, wie sie ist.

## Ports

Tablet Deck öffnet außer 8767 nur Ports auf 127.0.0.1, also nur für den PC selbst. Über das
Kabel (`adb reverse`) erreicht das Tablet davon 8765, 8766 und 8769 sowie Ports eigener Kacheln (`launcher.json`), den
Sensor-Helfer nicht. 2942 gehört zum Spiel, 4242 zu opentrack. Sind 8765 oder 8766 am PC belegt, trägt `install.ps1` andere in
`config.json` ein (`bridge/portcheck.py`); am Tablet bleiben es diese beiden, `adb reverse` leitet um.

| Port | Dienst | Schutz |
|---|---|---|
| 8765 | Hub: Seiten, `/ws`, `/ctl`, `/edit`, `/send`, `/pc/` | `/ws`, `/ctl`: Kopplungs-Cookie und Herkunft; `/edit`, `/send`: eigener Schlüssel; Seiten und Panels lesen: am PC und über das Kabel offen |
| 8766 | Web-Proxy fürs Tablet | nur öffentliche Adressen, Ports 80 und 443 |
| 8767 | Hub im WLAN (abschaltbar) | TLS mit eigenem Zertifikat; Daten und Tasten nur mit Kopplungs-Cookie |
| 8768 | Sensor-Helfer | Token |
| 8769 | Kamerabilder fürs Headtracking | Token je Kamerastart, nur über USB |
| 2942 | Telemetrie von Star Citizen (vom Spiel) | Passphrase des Spiels |
| 4242 (UDP) | opentrack | keiner durch Tablet Deck |

Im WLAN geht das Tablet für Web und Karten direkt ins Internet, der Web-Proxy wird dann nicht benutzt.

**Fenster am PC** (`/pc/`, `bridge/pcview.py`): Die Taskleiste öffnet es mit einem Schlüssel, der einmal und eine Minute lang gilt. Der Hub tauscht
ihn gegen ein eigenes Cookie, das nur am PC selbst und nur für das Gerät „gamingPC“ gilt; das Kopplungsgeheimnis kommt nicht in den Browser. Browser schicken
ein Cookie an alle Ports von 127.0.0.1. Ein anderer Dienst auf diesem PC könnte damit also dasselbe wie das Fenster: die Spiel-Ansicht lesen und ändern
(auch löschen und Bilder vom Spiel aufnehmen), Spiele zuordnen, Lesezeichen und Web-Verlauf ändern, Ansagen einstellen, Karten einlesen und den Ton bedienen, aber keine Spieltasten drücken.
Ein neues `secret.key` macht es ungültig. Von diesem
Gerät nimmt der Hub nur Anzeige, Spielwahl, Spiel-Ansicht, Kartenbilder und Ton an, nie Tasten, Makros, Maus oder Text.

Das Kartenfenster steuert die Erweiterung `extension-map/`. Edge lädt sie beim Öffnen in ein eigenes Profil (`fenster/`, nie im Git: Dort liegt auch deine
Anmeldung bei Map Genie). Sie spricht nur mit dem Fenster am PC, nicht mit dem Hub, und darf nur auf `127.0.0.1` und `mapgenie.io` zugreifen. Das
Kartenskript ist dasselbe wie am Tablet (`mapfollow.js`).

Die Bilder erzeugt `python scripts/architecture.py` in beiden Sprachen.
