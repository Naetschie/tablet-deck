# Backup vom Spielstand

**Backup vom Spielstand** (drei Punkte) kopiert die gespeicherten Spielstände des gezeigten Spiels nach `sicherungen/<spiel>/<Datum-Uhrzeit>/` im Projektordner,
zum Beispiel vor einer riskanten Stelle oder bei Spielen, die deinen Spielstand beim Tod löschen. Es speichert nicht im
Spiel: Speichere vorher selbst. Auf dem Knopf steht, wie alt die letzte Kopie ist. Der Spielstand wird dabei nur gelesen. Je Spiel bleiben die letzten
20 Kopien, ältere werden entfernt. Schreibt das Spiel gerade, versucht es der Hub noch zweimal und meldet sonst den Fehler.

Den Knopf gibt es nur für Spiele, deren Speicherort in `spielstaende.json` steht und auf diesem PC vorhanden ist:

| Spiel | Ordner |
|---|---|
| Gothic 1 Remake | `%LOCALAPPDATA%\G1R\Saved\SaveGames` |
| Tainted Grail: The Fall of Avalon | `%USERPROFILE%\AppData\LocalLow\Questline\Fall of Avalon` (ohne `Logs` und `Unity`) |

Weitere Spiele trägst du dort nach: Spielkennung (wie der Ordner unter `gemerkt`), `pfad` mit Umgebungsvariablen und bei
Bedarf `ohne` für Unterordner, die nicht mit sollen.

**Zurückspielen geht nur von Hand:** Spiel beenden (bei Steam- oder Cloud-Spielständen auch die Cloud-Synchronisierung
ausschalten, sonst überschreibt sie die Dateien wieder), den jetzigen Spielstand-Ordner zur Sicherheit umbenennen oder
wegkopieren, dann den Inhalt der gewünschten Kopie in den Ordner aus der Tabelle kopieren.
