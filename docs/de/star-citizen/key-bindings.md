# Tastenbelegung

Einmal `install.ps1 -StarCitizen` (oder die Frage in `einrichten.bat`), danach hält der Hub alles selbst aktuell:

| Wann | Was |
|---|---|
| `install.ps1`, auch jeder spätere Lauf | StarBreaker in der festgelegten Version laden (SHA-256 geprüft), Belegung prüfen |
| Hub-Start, Spielstart, nach Spielende | Neue Spielversion? Dann die Standardbelegung neu aus dem Spiel lesen |
| Hub-Start, Spielstart, nach Spielende | Neue Spielversion? Dann auch die Farben der Schiffshersteller neu lesen |
| Belegung im Spiel geändert | Panels übernehmen sie innerhalb von Sekunden |
| Nach Spielende (nur mit `-BindKeys`) | Aktionen von Cockpit Live ganz ohne Taste bekommen eine freie Kombination |

## Fehlende Tasten

Eigene Änderungen gehen immer vor; ersetzt wird nur unsere Kopie der Standardbelegung. Mit `-BindKeys`
(`"star_citizen": {"auto_bind": true}` in `config.json`) schreibt der Hub in die `actionmaps.xml` des Spiels: nur bei
beendetem Spiel, mit Sicherung `actionmaps.backup-<zeit>.xml` daneben, nie über eine vorhandene Taste. Auch eine Aktion, deren Standardtaste man selbst gelöscht hat (z. B. weil sie auf dem
Joystick liegt), bekommt so eine freie Kombination; die gelöschte Taste bleibt gelöscht. Wer eine so
belegte Taste im Spiel wieder entfernt, bekommt sie nicht zurück (`sc_keys.json`). Aktionen, die das Spiel über seine
Schnittstelle annimmt, brauchen keine Taste und werden nicht belegt.
Aktionen mit `keyboard=""` in der Standardbelegung sind gesperrt: Das Spiel wirft einen Eintrag beim Start wieder weg
(am 21.12.2026 mit `toggle_ar_mode` beobachtet; belegbare Aktionen ohne Taste haben dort `" "`). Der Hub lässt sie aus,
in Panels gehören sie nicht.

**Nie Shift rechts:** Bis 5.7 vergab der Hub auch `Strg rechts + Shift rechts + F…`. Das Spiel wertet die rechte
Shift-Taste dabei zusätzlich einzeln, und dort liegt ab Werk „Drehung sperren“ (`v_lock_rotation`, Umschalter): Nach dem
Tastendruck ließ sich das Schiff nicht mehr drehen (22.12.2026, 5.0.205, ein Tipp auf Shift rechts löst es). Mit `auto_bind`
ersetzt der Hub solche Einträge (auch selbst vergebene) bei beendetem Spiel von selbst durch eine freie Kombination
(`replace_old_keys`), die einzige Ausnahme von „nie über eine vorhandene Taste“.
Fehlt trotzdem etwas, ist die Taste auf dem Tablet grau („keine Taste“) und oben steht „1 Taste fehlt“ mit Liste.
Der Hub sieht nur, ob eine Taste belegt ist, nicht ob das Spiel darauf reagiert. Prüfen am PC:
`python -m bridge.starcitizen --check`.

## Woher die Belegung kommt

- Standardbelegung: `Data.p4k → Data/Libs/Config/defaultProfile.xml`, abgelegt unter `tools/sc/`. Die Datei stammt aus
  den Spieldateien und liegt deshalb nicht im Repo.
- Eigene Änderungen: `<Star-Citizen-Ordner>\LIVE\user\client\0\Profiles\default\actionmaps.xml`
  (nur `kb1_…`-Einträge zählen). Der Ordner wird über die Spielebibliothek gefunden; sonst `--user <Pfad>`.

## Impuls oder Halten

Viele Aktionen sind in SC „tap“: Sie lösen nur bei einem kurzen Druck aus (unter etwa 0,25 s). Panel-Tasten
senden deshalb standardmäßig einen **Impuls von 80 ms**, egal wie lange der Finger liegt. Aktionen, die
das Spiel gehalten erwartet (`activationMode` hold/smart_toggle u. a., z. B. Ping), bekommen vom Skript `scripts/sc_bindings.py`
`"hold": true`. Dann ist die Taste so lange gedrückt wie der Finger. Hupe ist von Hand auf `hold` gesetzt.
Belegungen per Doppeltipp (`multiTap="2"` bzw. `double_tap`) kann das Panel nicht nachbilden. Das Skript
meldet sie, solche Aktionen bitte mit einer eigenen Kombination binden.

Aktionen, die das Spiel erst nach einer Haltezeit auslöst (`delayed_press`, z. B. Autolandung,
Selbstzerstörung), hält der Hub so lange wie im Standardprofil angegeben (`pressTriggerThreshold` + 100 ms, ab 0,5 s + 300 ms) -
ein Tipp am Tablet genügt.

## Eigene Panels

Cockpit Live ist das einzige mitgelieferte Star-Citizen-Panel und enthält bewusst wenig, was ohnehin auf einem HOTAS
liegt. Die Panel-Tasten verweisen über das Feld `sc` auf die Spielaktion. Die
Tastenkombination (`key`) wird **aus dem Spiel abgeleitet**:

```
python scripts/sc_bindings.py                                   # Bericht (Standard: Cockpit Live)
python scripts/sc_bindings.py --layout profiles/star-citizen/x.json --write   # eigenes Panel aktualisieren
```

**Mitgelieferte Panels** (`panels/star-citizen/*.json`) werden vom Skript nicht beschrieben: Der Hub setzt
`key` (und `hold`) von Tasten mit `sc` beim Laden aus derselben Quelle (Standardprofil + eigene
`actionmaps.xml`) und lädt neu, wenn sich eine der Dateien ändert. Aktionen ohne Tastaturbelegung oder unbekannte
Aktionen behalten, was in der Panel-Datei steht. Das Skript bleibt für eigene Panels in `profiles/`.

### Fehlende Tasten für ein eigenes Panel belegen

Für Cockpit Live macht das der Hub (siehe [Fehlende Tasten](#fehlende-tasten)). Für ein anderes Panel von Hand, bei beendetem Spiel:

```
python scripts/sc_bindings.py --apply-game --layout profiles/star-citizen/x.json
```

Als fehlend zählt jede Aktion ohne **Tastatur**taste, auch wenn sie nur auf der Maus liegt (`mouse1` …); die
Mausbelegung bleibt, die Taste kommt dazu.

Quantumsprung hat bewusst keine Panel-Taste: Gesprungen wird im Quantum-Modus mit der Feuertaste am HOTAS,
das Panel schaltet nur den Modus.

Rückgängig: Sicherung zurückkopieren (bei geschlossenem Spiel) oder die Einträge im Spiel löschen.

## Bekannte Doppelbelegungen

- `SPACE` (Hupe) ist im Raumschiff „nach oben schieben“. Die Taste ist nur im Bodenfahrzeug sinnvoll.
- `LALT+1..3` (Mining-Module) pinnt im Kampf-Kontext auch Ziele (`v_target_toggle_pin_index_*`).
- `F11` (Kontakte) schaltet im Fahrzeug zusätzlich den Cursor-Modus.
- `]` (Ablehnen) gehalten = Benachrichtigung ignorieren (durch den Impuls ausgeschlossen).
- Ziffern `4`–`7` (Zielzyklen) im Spiel prüfen: Sie sind zugleich `*_reset` derselben Zyklen.

## Numpad steuert keine Schilde mehr

In SC 4.x haben die Schild-Aktionen (`v_shield_raise_level_*`, `v_shield_reset_level`) **keine**
Standard-Tastaturbelegung mehr. Numpad 1–6 sind jetzt Emotes (`emote_cs_*`). Die frühere Annahme „Numpad 8/2/4/6/7/1/5 = Schilde“ gilt nicht mehr.
