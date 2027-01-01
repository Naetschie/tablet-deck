# Aktualisieren

Tablet per USB anstecken und **`update.bat`** doppelklicken (oder `.\install.ps1 -Update`). USB ist nötig, auch wenn das Tablet sonst im WLAN
läuft: Die App lässt sich nur so installieren. Hängt keins am Kabel, fragt das Skript nach dem Download danach; mit `s` geht es ohne Tablet weiter. Fragen zur
Einrichtung kommen keine:
1. **Neuen Stand holen.** Git-Klon: vorspulen (`git fetch`, `merge --ff-only`); ist eine eigene Änderung im Weg, bricht es ab, ohne etwas
   zu ändern. Entpacktes Zip: das neueste GitHub-Release, wenn es neuer ist. Ersetzte Dateien liegen danach in `tools\update\vorher`
   (nur die des letzten Updates). Einstellungen, Schlüssel und alles in `profiles\` bleiben unberührt. Hast du `games.json`, `mapfollow.json`,
   `spielstaende.json` oder ein mitgeliefertes Dashboard geändert, bleibt deine Fassung, und die neue liegt in `tools\update\nicht-uebernommen`.
   Was es in der neuen Version nicht mehr gibt, bleibt liegen.
2. **PC:** Python-Pakete und was schon eingerichtet ist (Star Citizen, Headtracking, Sensor-Helfer mit UAC-Abfrage, falls er neu ist). Hast du
   im Git-Klon den Code des Sensor-Helfers geändert, bleibt der alte (dann `install.ps1 -AllowLocalChanges`). Neues richtet es nicht ein. OpenCV und RapidOCR bleiben in der installierten Version;
   darf der Hub sie nicht lesen, repariert es die Rechte (UAC-Abfrage).
3. **Hub und Wächter** neu starten. Läuft gerade eine KI-Anfrage, bleibt der alte Hub mit einem Hinweis an.
4. **Tablets:** die Launcher-App auf allen angesteckten Geräten, die sie schon haben, jedes in seiner Betriebsart. War ein
   Tablet länger aus, holt es zuerst seine Play-Store-Updates nach; die Installation wartet dann ein paar Minuten.

Dazu möglich: `-SkipDownload` (nur den Stand im Ordner verteilen), `-SkipTablet`, `-SkipSensors`, `-Serial <Nr>`, `-Apk <Pfad>`. Meldet das Skript
einen anderen Schlüssel (selbst gebaute App gegen Release), die App am Tablet erst entfernen, dann mit `einrichten.bat` neu einrichten.
