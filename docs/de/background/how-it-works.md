# So arbeitet Tablet Deck

![Architektur: Tablet und PC sind per USB oder WLAN verbunden, der Hub drückt Tasten im Spiel und liest es aus; wer mit Freunden teilt, verbindet den Hub mit dem eigenen Koop-Server](../../bilder/architektur.svg)

Blau ist der Weg eines Tastendrucks. Der Hub am PC ist die Mitte: Das Tablet zeigt nur seine Seiten an. Der Koop-Server kommt dazu, wenn ihr [mit Freunden teilt](../coop/start.md), alles andere läuft ohne ihn.

## Was der Hub macht

Der Hub startet mit Windows, von Hand mit `start.bat` oder `python -m bridge`. Er

- liefert die Tablet-Seiten aus und nimmt Eingaben per WebSocket an (`/ws`, Launcher-Steuerung `/ctl`),
- richtet für jedes angesteckte Tablet `adb reverse` ein, hält es wach, öffnet den Launcher und stellt
  die Uhrzeit des Tablets (beim Verbinden und stündlich),
- zeigt ein Taskleisten-Symbol (Modus am Tablet wählen, Seiten neu laden, beenden),
- wechselt den Tablet-Modus automatisch nach laufenden Programmen (`auto_modes`).

Sicherheit: Verbindung weg → alle gehaltenen Tasten und Maustasten werden losgelassen. Nur Seiten des
Hubs (Origin-Prüfung, CSP) dürfen Eingaben senden.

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

## Weg einer geteilten Kiste

1. Du öffnest im Spiel eine Kiste. Der Hub liest sie vom Bildschirm, wie ohne Runde auch.
2. Ist eine Runde eingeschaltet, steht ein `#` im Namen und war die Kiste ganz zu sehen, vergleicht er sie mit dem Stand der Runde. Passt sie gar nicht dazu, behält er sie bei dir und
   fragt, ob du gerade [in der gemeinsamen Welt bist](../coop/play.md#wenn-du-in-einer-anderen-welt-spielst).
3. Sonst gehen Überschrift, Plätze, Mengen und neue Symbole verschlüsselt an euren Koop-Server. Die Verbindung baut immer der Hub auf.
4. Der Server versteht nichts vom Spiel: Er speichert, gibt der Änderung eine Nummer und verteilt sie an alle Hubs, die gerade in der Runde sind.
5. Deren Hubs prüfen alles, was ankommt, ordnen die Symbole ihren eigenen zu und legen den Stand getrennt von der eigenen Liste ab. Dann zeigen es ihre Tablets.
6. War ein Hub weg, holt er beim nächsten Verbinden alles ab der letzten Nummer nach und reicht Gelesenes nach.

## Eine Ebene tiefer

Welche Prozesse laufen, über welche Wege sie sprechen und welche Datei was macht. Die Ports stehen einzeln unter [Ports und Nachrichten](../reference/ports.md).

![Aufbau im Detail: oben die Launcher-App, darunter die Kanäle mit Ports, der Hub mit seinen Modulen und die weiteren Prozesse am PC](../../bilder/architektur-detail.svg)

Den Koop-Server von innen zeigt das Bild unter [Koop-Server betreiben](../coop/server.md). Alle Bilder erzeugt `python scripts/architecture.py` in beiden Sprachen.
