# Ports und Nachrichten

Für alle, die eine Firewall einrichten oder am Quelltext arbeiten. Den Überblick gibt [So arbeitet Tablet Deck](../background/how-it-works.md).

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

**Koop-Server:** Für [Mit Freunden teilen](../coop/start.md) und [Problem melden](../use/report-problem.md) verbindet sich der Hub nach außen mit eurem [Koop-Server](../coop/server.md). Der lauscht auf seinem
Rechner auf Port 8770 hinter einem Reverse Proxy; am PC öffnet sich dafür kein Port.

Im WLAN geht das Tablet für Web und Karten direkt ins Internet, der Web-Proxy wird dann nicht benutzt.

## Fenster am PC

**Fenster am PC** (`/pc/`, `bridge/pcview.py`): Die Taskleiste öffnet es mit einem Schlüssel, der einmal und eine Minute lang gilt. Der Hub tauscht
ihn gegen ein eigenes Cookie, das nur am PC selbst und nur für das Gerät „gamingPC“ gilt; das Kopplungsgeheimnis kommt nicht in den Browser. Browser schicken
ein Cookie an alle Ports von 127.0.0.1. Ein anderer Dienst auf diesem PC könnte damit also dasselbe wie das Fenster: die Spiel-Ansicht lesen und ändern
(auch löschen und Bilder vom Spiel aufnehmen), Spiele zuordnen, Lesezeichen und Web-Verlauf ändern, Ansagen einstellen, Karten einlesen und den Ton bedienen, aber keine Spieltasten drücken.
Ein neues `secret.key` macht es ungültig. Von diesem
Gerät nimmt der Hub nur Anzeige, Spielwahl, Spiel-Ansicht, Kartenbilder und Ton an, nie Tasten, Makros, Maus oder Text.

Das Kartenfenster steuert die Erweiterung `extension-map/`. Edge lädt sie beim Öffnen in ein eigenes Profil (`fenster/`, nie im Git: Dort liegt auch deine
Anmeldung bei Map Genie). Sie spricht nur mit dem Fenster am PC, nicht mit dem Hub, und darf nur auf `127.0.0.1` und `mapgenie.io` zugreifen. Das
Kartenskript ist dasselbe wie am Tablet (`mapfollow.js`).

## Nachrichten des Ton-Felds

Nachrichten (`/ws`, Details in `bridge/pcinput.py`):
- Tablet → PC: `{"t":"app_volume","k":"1234","v":0.4}`, `{"t":"app_mute","k":"1234","on":true}`,
  `{"t":"output","id":"…"}` (`k` = PID als Text oder `"sys"`; nur Geräte-IDs aus der aktuellen Liste gelten)
- PC → Tablet: `{"t":"mixer","sessions":[{"k","name","v","mute"}],"devices":[{"id","name"}],"default":"id"}`,
  etwa jede Sekunde, nur bei Änderung; beim Verbinden gleich nach `hello`. Läuft ein Spiel, trägt dessen
  Prozess den Spielnamen, sonst gilt die Programmbeschreibung der exe.
