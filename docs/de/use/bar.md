# Leiste und Kacheln

![Tablet Deck im Überblick (Montage mit Beispieldaten)](../../bilder/tablet-gesamt.png)

1. **Kacheln:** was rechts angezeigt wird
2. **Kleine Symbole:** Touchpad, Ton, Einstellungen, Kamera
3. **Verbindung** zum PC
4. **Inhalt** der gewählten Kachel, hier das Star-Citizen-Panel

Links am Tablet sitzt die Leiste mit den Kacheln (einstellbar in `launcher.json`, beim ersten Start aus `launcher.example.json` angelegt):

| Kachel | Wozu |
|---|---|
| **Bildschirm** | nur mit `install.ps1 -Spacedesk`: Tablet als Zweitbildschirm (spacedesk per USB) |
| **Web** | Webseiten im Tablet-Browser; Seiten lassen sich vom PC ans Tablet schicken |
| **Panel** | Spiel-Panel des laufenden Spiels |
| **Karten** | Spielkarten (Map Genie zuerst, wo vorhanden), siehe [Karten](maps.md) |
| **PC-Werte** | CPU, GPU, Speicher, Lüfter, FPS, siehe [PC-Werte](pc-stats.md) |

Darunter sitzen kleine Symbole (langes Drücken zeigt den Namen):

| Symbol | Wozu |
|---|---|
| **Touchpad** | Maus, Text und Tastatur-Kürzel |
| **Lautsprecher** | öffnet das [Ton-Feld](touchpad-sound.md#ton-feld) |
| **Zahnrad** | Android-Einstellungen |
| **Kamera** | Headtracking an/aus; nur nach der Einrichtung mit `-HeadTracking`, siehe [Headtracking mit der Tablet-Kamera](../star-citizen/head-tracking.md) |
| **Halbkreis** | [Helligkeit](touchpad-sound.md#helligkeit) des Tablets (nicht auf Handys) |

Welche Kacheln klein sind, legt `"small": true` in `launcher.json` fest. Der Punkt unten zeigt die Verbindung (**USB** oder **WLAN**). Läuft ein bekanntes Spiel, wechselt das
Tablet von selbst auf die Panel-Kachel (Spiele und Programmnamen in `games.json`). Im WLAN gilt das für Spiele ohne Tasten-Panel nur,
solange du die [Spiel-Ansicht dort nicht ausschaltest](../setup/wifi.md).
