# Hub neu starten und prüfen

- Taskleisten-Symbol: Modus am Tablet wählen, Spiel-Ansicht im WLAN erlauben, [Fenster am PC](../use/pc-window.md) und Panel-Editor öffnen, beenden.
- Aktualisieren: **`update.bat`** doppelklicken, siehe [Update](update.md).
- Hub neu starten (nach Änderungen an `config.json` oder am Code in `bridge/`): `python -m bridge.restart` im Projektordner. Das Tablet ist
  nach wenigen Sekunden wieder verbunden. Geht nur mit Autostart, sonst beenden und neu starten.
  Während einer KI-Anfrage lehnt der Hub ab, dann nach der Antwort noch einmal aufrufen.
  Nach einem Update von Hand (ohne `update.bat`) auch die geplante Aufgabe „Tablet Deck Bridge“ einmal beenden und starten, damit der Wächter neu lädt.
- Logs: `bridge.log`, `supervise.log` im Projektordner.
- Autostart entfernen: `scripts\install-autostart.ps1 -Remove`. Alles entfernen: [Deinstallieren](uninstall.md).
