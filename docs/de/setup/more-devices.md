# Mehrere Geräte

Ein Hub bedient mehrere Tablets und Handys gleichzeitig, jedes mit eigener Betriebsart, eigenen Kacheln und eigenem Farbschema.

## Gerät hinzufügen

Zum Beispiel ein Handy im Begleit-Modus neben einem gerooteten Tablet als Startbildschirm:

1. Gerät vorbereiten: Entwickleroptionen und USB-Debugging an, per USB anstecken, die Debugging-Frage am Gerät
   bestätigen. Huawei/EMUI: vorher die [App-Start-Freigabe](companion.md#android-8-bis-10-und-huawei).
2. Seriennummer anzeigen: `.\install.ps1 -ListDevices` listet alle angesteckten Geräte mit Seriennummer, Modell
   und ob der Launcher schon drauf ist (ändert nichts).
3. Einrichten: `.\install.ps1 -Serial <Seriennummer> -Companion` (ohne `-Companion` als Startbildschirm, braucht
   Root). Sind mehrere Geräte angesteckt und fehlt `-Serial`, fragt das Skript, welches. `-Companion` trägt den
   Begleit-Modus für dieses Gerät ein (`tablet_modes` in `config.json`), die anderen bleiben, wie sie sind. Nur
   beim allerersten Gerät (allein angesteckt, ohne `-Serial`, Hub kennt noch keins) wird er zusätzlich Standard
   für alle (`tablet_mode`). Per WLAN-adb verbundene Geräte (`IP:Port`, `adb-…`) richtet das Skript nicht ein.
4. Bridge neu starten (geplante Aufgabe „Tablet Deck Bridge“ beenden und starten) und das Gerät angesteckt lassen,
   bis die App startet: Dabei trägt der Hub es in die [Geräteliste](#geräteliste-und-hauptgerät) ein. Danach geht es auch per WLAN.

Von Hand geht es auch: `tablet\setup-launcher.ps1 -Companion -Serial <Seriennummer>` und in `config.json`
```
"tablet_modes": { "<Seriennummer>": "companion" }
```
Der Hub schickt jedem Tablet seine Betriebsart beim Anstecken per ADB; eine geänderte Betriebsart wirkt also beim
nächsten Anstecken per USB (oder Hub-Neustart), nicht über WLAN. Geräte **ohne** installierten Tablet-Deck-Launcher
(Handy zum Laden, neues Tablet vor der Einrichtung) richtet der Hub gar nicht ein - kein Proxy, keine
Daueranzeige, kein Eingriff in Ausrichtung oder Startbildschirm.

## Geräteliste und Hauptgerät

Jedes Gerät mit Launcher, das per USB gekoppelt wird, trägt der Hub in
`devices.json` ein (Seriennummer, Modell; nicht im Git). Das **erste** wird Hauptgerät. Nur das Hauptgerät
bekommt „An Tablet senden“ (Browser-Erweiterung, Taskleiste, `bridge.send`); ist es nicht verbunden, kommt
„&lt;Name&gt; nicht verbunden“ - die Seite geht nicht an ein anderes Gerät. Umstellen: Taskleisten-Symbol →
„Webseiten senden an“ (erscheint ab zwei Geräten). Mit nur einem Gerät ändert sich nichts.

## Einstellungen pro Gerät

Pro Gerät lassen
sich in `devices.json` außerdem `name`, `mode` (`home`/`companion`, geht `tablet_modes` vor) und `rotation`
(0-3 wie `tablet_rotation`, `null` = nicht anfassen), `tiles` (Kachel-IDs aus `launcher.json`, die das Gerät
zeigt; fehlt das Feld, alle) und `panel` (Start-Panel, z. B. `"star-citizen/std--live"`; eine Wahl von Hand am
Gerät geht vor, bis dort wieder das Start-Panel angetippt wird) setzen; wirksam nach Hub-Neustart:
```
{"devices": {"<Seriennummer>": {"name": "Handy HOTAS", "main": false, "mode": "companion", "rotation": 0,
                                "tiles": ["touchpad", "panel"], "panel": "star-citizen/std--live"}}}
```

Das [Fenster am PC](../use/pc-window.md) steht dort als `gamingPC` (`"kind": "pc"`), sobald es einmal offen war. Hauptgerät wird es nie; `name`, `light`,
`theme` und `tiles` gelten auch dort.

Hochkant steht die Leiste des Launchers unten statt links.
Die Seriennummer bekommt der Launcher beim Anstecken per USB und meldet sich damit auch im WLAN; ein neues Gerät
oder eine neue App-Version also einmal per USB anstecken.
