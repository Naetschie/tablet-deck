# Headtracking über die Tablet-Kamera (Star Citizen)

<img src="bilder/flaggen/gb.svg" alt="" width="20"> [English](headtracking.en.md) · <img src="bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Die Frontkamera des Tablets verfolgt den Kopf, der PC rechnet daraus den Blick und gibt ihn über
[opentrack](https://github.com/opentrack/opentrack) als TrackIR an Star Citizen. Optional, ab Werk nicht installiert.
Neu in 5.6 und noch wenig erprobt; Rückmeldungen gern als [GitHub-Issue](https://github.com/Naetschie/tablet-deck/issues).

## Einrichten
```powershell
.\install.ps1 -HeadTracking
```
Oder in `einrichten.bat` die Frage „Headtracking einrichten?“ mit Ja beantworten. Das installiert

- opentrack per winget (Windows fragt nach Administratorrechten),
- eine eigene Python-Umgebung mit MediaPipe und das Gesichtsmodell in `tools\headtrack` (400 MB),
- in opentrack das Profil `tablet-deck.ini` und einen Eintrag für `StarCitizen.exe`. Andere Profile und Spiele bleiben.
  Hat Star Citizen dort schon ein eigenes Profil, bleibt es und wird benutzt; dort dann Eingang „UDP over network“
  (Port 4242) und Ausgang „freetrack 2.0 Enhanced“ wählen.

Im Spiel unter Optionen → Comms, FOIP, VR & Head Tracking die Quelle **TrackIR** wählen.

Entfernen (Kamera vorher ausschalten): `.\install.ps1 -HeadTracking:$false`. Das löscht `tools\headtrack`, das Profil
`tablet-deck.ini` (auch mit eigenen Änderungen) und den Spiel-Eintrag und nimmt der App die Kamera-Berechtigung; sie
beendet sich dabei kurz, im Begleit-Modus die App neu öffnen. opentrack selbst bleibt (`winget uninstall opentrack.opentrack`).

## Benutzen
1. Star Citizen starten. Der Hub startet opentrack mit; es beginnt von selbst, sobald das Spiel läuft.
2. Am Tablet den **Kamera-Knopf** in der Leiste antippen. Beim ersten Mal fragt Android nach der Berechtigung.
3. Etwa eine Sekunde ruhig geradeaus schauen: Das wird die Mitte.

Das Panel bleibt sichtbar. Farbe des Knopfs: grau = aus, Akzentfarbe = startet, grün = Gesicht erkannt, rot = kein Gesicht.
Erneut antippen schaltet aus.

Headtracking wirkt nur im Sitz: Zu Fuß und im All (EVA) geht der Blick zur Mitte, beim Hinsetzen läuft es von selbst
weiter. Die Kamera bleibt dabei an. Das braucht die Telemetrie des Spiels
([Live-Zustand](star-citizen.md#live-zustand-aus-dem-spiel-telemetrie-ab-sc-50)); ohne sie wirkt es immer.

Im Panel **Cockpit Live** (Kampf, „Modus & Zielen“):

- **Blick mittig** nullt neu. Läuft die Tablet-Kamera nicht, zentriert die Taste im Spiel (TrackIR, Tobii).
- **Gimbal-Ziel** schaltet entriegelte Waffen zwischen Blick und Zeiger um. Das Spiel meldet nicht, was gerade gilt.
  Ab Werk liegt darauf keine Taste; `install.ps1 -StarCitizen -BindKeys` belegt sie
  ([Tastenbelegung](star-citizen.md#tastenbelegung-automatisch-aktuell)).

## Privatsphäre
- Einschalten geht nur mit einem Tipp am Tablet. Der Hub kann die Kamera nur ausschalten.
- Sie geht aus, wenn das Spiel endet, eine andere App nach vorn kommt, der Bildschirm ausgeht oder die Verbindung abreißt.
- Bilder gehen nur per USB an den eigenen PC, nie über WLAN. Sie bleiben im Arbeitsspeicher und werden nicht gespeichert.
- Nur das Hauptgerät (Editor → Einstellungen → Geräte) bekommt den Knopf.

## Feineinstellung
Die Umgebung der Mitte wirkt 1:1 (zum Zielen), weiter außen verstärkt. Die Mitte zieht langsam nach, wenn man anders
sitzt. Werte in `config.json`, sie gelten ab dem nächsten Einschalten der Kamera nach einem Neustart des Hubs:

```json
"headtracking": { "yaw": 4.2, "pitch": 3.5, "down": 6.0, "raw": 5.0, "raw_down": 3.0, "tau": 6.0 }
```

| Wert | Bedeutung |
|---|---|
| `yaw`, `pitch`, `down` | Verstärkung weit außen: seitlich, nach oben, nach unten |
| `raw`, `raw_down` | Bereich in Grad um die Mitte ohne Verstärkung (`raw_down` nach unten) |
| `soft` | Breite des Übergangs dazwischen (5) |
| `cut`, `beta` | Glättung in Ruhe (kleiner = ruhiger) und wie stark sie bei schnellen Drehungen nachlässt (1.2, 0.06) |
| `tau` | Sekunden, in denen die Mitte nachzieht; `0` = gar nicht |
| `still`, `near`, `near_down` | nachgezogen wird nur unter diesem Tempo (Grad/s) und in diesem Abstand zur Mitte (Grad) |
| `on_foot` | `true` = auch zu Fuß und im All (Standard `false`) |
| `port` | TCP-Port der Kamera (8769) |
| `opentrack` | Pfad zu `opentrack.exe`, falls nicht unter „Programme“ |

## Fehlersuche
| Anzeichen | Ursache |
|---|---|
| kein Kamera-Knopf | nicht eingerichtet, nicht das Hauptgerät oder nur per WLAN verbunden |
| Knopf rot | Gesicht nicht im Bild oder zu dunkel |
| Knopf grün, Blick bewegt sich nicht | opentrack zeigt kein laufendes Tracking (Profil siehe oben) oder im Spiel ist nicht TrackIR gewählt |
| Blick steht schief | geradeaus schauen und „Blick mittig“ tippen |

Meldungen stehen in `bridge.log` (Suchwort „Headtracking“ bzw. „Kamera“), die der Bibliotheken in `tools\headtrack\worker.log`.

## Technik
Launcher `HeadCam.java` (640x480, 30 Bilder/s, feste Belichtung 20 ms) → TCP 8769 über adb reverse, mit Einmal-Token →
eigener Prozess `bridge/headtrack/worker.py` (MediaPipe) → `pose.py` (Mitte, Glättung, Kennlinie) → UDP 127.0.0.1:4242 →
opentrack → TrackIR-Schnittstelle. Gemessen vom Bild am Tablet bis zum Ergebnis und zurück: 23–26 ms.
