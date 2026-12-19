# Star-Citizen-Belegung für das Panel

Für ein Handy hochkant gibt es zusätzlich **Handy (hochkant)** (`panels/star-citizen/handy.json`): Seite
„Schilde“ mit großem Schildfeld, Energieverteilung und Abwehr, Seite „Komfort“ mit Systemen, Schiff und Pilot.
Als Start-Panel eines Geräts: `devices.json` → `"panel": "star-citizen/std--handy"` (siehe docs/install.md).

Mitgeliefert ist das Panel **Cockpit** (`panels/star-citizen/cockpit.json`) mit vier Bereichen: Flug & Kampf,
Start & Landung, Industrie, Zu Fuß. Es enthält bewusst nur, was nicht ohnehin auf einem HOTAS liegt (Energie,
Schilde, MFD, Systeme, Abwehr). Die Panel-Tasten verweisen über das Feld `sc` auf die Spielaktion. Die
Tastenkombination (`key`) wird **aus dem Spiel abgeleitet**:

```
python scripts/sc_bindings.py                                   # Bericht (Standard: Cockpit)
python scripts/sc_bindings.py --layout profiles/star-citizen/x.json --write   # eigenes Panel aktualisieren
```

Aktionen, die das Spiel erst nach einer Haltezeit auslöst (`delayed_press`, z. B. Autolandung,
Selbstzerstörung), hält der Hub so lange wie im Standardprofil angegeben (`pressTriggerThreshold` + 100 ms) -
ein Tipp am Tablet genügt.

**Mitgelieferte Panels** (`panels/star-citizen/*.json`) werden vom Skript nicht beschrieben: Der Hub setzt
`key` (und `hold`) von Tasten mit `sc` beim Laden aus derselben Quelle (Standardprofil + eigene
`actionmaps.xml`) und lädt neu, wenn sich eine der Dateien ändert. Aktionen ohne Tastaturbelegung oder unbekannte
Aktionen behalten, was in der Panel-Datei steht. Das Skript bleibt für eigene Panels in `profiles/`.

Quellen:
- Standardbelegung: `Data.p4k → Data/Libs/Config/defaultProfile.xml`, mit StarBreaker extrahiert und
  umgewandelt. Die Datei stammt aus den Spieldateien und liegt deshalb nicht im Repo - jeder erzeugt sie
  aus der eigenen Installation (Pfad anpassen):
  ```
  set SC_DATA_P4K=<Star-Citizen-Ordner>\LIVE\Data.p4k
  starbreaker p4k extract -o tools\sc --filter "Data/Libs/Config/defaultProfile.xml"
  starbreaker cryxml convert tools\sc\Data\Libs\Config\defaultProfile.xml tools\sc\Data\Libs\Config\defaultProfile.plain.xml
  ```
  Nach einem Spiel-Patch erneut ausführen (Belegungen ändern sich).
- Eigene Änderungen: `<Star-Citizen-Ordner>\LIVE\user\client\0\Profiles\default\actionmaps.xml`
  (nur `kb1_…`-Einträge zählen). Der Ordner wird über die Spielebibliothek gefunden; sonst `--user <Pfad>`.

## Impuls oder Halten
Viele Aktionen sind in SC „tap“: Sie lösen nur bei einem kurzen Druck aus (unter etwa 0,25 s). Panel-Tasten
senden deshalb standardmäßig einen **Impuls von 80 ms**, egal wie lange der Finger liegt. Aktionen, die
das Spiel gehalten erwartet (`activationMode` hold/smart_toggle u. a., z. B. Ping), bekommen vom Skript
`"hold": true`. Dann ist die Taste so lange gedrückt wie der Finger. Hupe ist von Hand auf `hold` gesetzt.
Belegungen per Doppeltipp (`multiTap="2"` bzw. `double_tap`) kann das Panel nicht nachbilden. Das Skript
meldet sie, solche Aktionen bitte mit einer eigenen Kombination binden.

## Bekannte Doppelbelegungen (Kontext beachten)
- `SPACE` (Hupe) ist im Raumschiff „nach oben schieben“. Die Taste ist nur im Bodenfahrzeug sinnvoll.
- `LALT+1..3` (Mining-Module) pinnt im Kampf-Kontext auch Ziele (`v_target_toggle_pin_index_*`).
- `F11` (Kontakte) schaltet im Fahrzeug zusätzlich den Cursor-Modus.
- `]` (Ablehnen) gehalten = Benachrichtigung ignorieren (durch den Impuls ausgeschlossen).
- Ziffern `4`–`7` (Zielzyklen) im Spiel prüfen: Sie sind zugleich `*_reset` derselben Zyklen.

## Wichtig: Numpad ist nicht mehr Schilde
In SC 4.x haben die Schild-Aktionen (`v_shield_raise_level_*`, `v_shield_reset_level`) **keine**
Standard-Tastaturbelegung mehr. Numpad 1–6 sind jetzt Emotes (`emote_cs_*`). Die frühere Annahme
Eine frühere Annahme „Numpad 8/2/4/6/7/1/5 = Schilde“ gilt nicht mehr. Die Schilde liegen in deinem
Profil auf dem X-56-Throttle (`js2_button20–23`, `js2_button3`).

## Fehlende Belegungen im Spiel anlegen (wie ein GameGlass-Belegungsprofil)
```
python scripts/sc_bindings.py --apply-game --write
```
Trägt für Panel-Aktionen **ohne** Tastaturbelegung freie Kombinationen (`RCTRL+Numpad`, `RCTRL+F…`,
danach `RCTRL+RSHIFT+…`) **zusätzlich** in `actionmaps.xml` ein. Bestehende Belegungen bleiben unverändert,
auch die des X-56 und eigene Doppeltipp-Belegungen. Vorher wird `actionmaps.backup-<zeit>.xml` angelegt.
Das Spiel muss geschlossen sein, weil es die Datei beim Beenden überschreibt. Wirksam beim nächsten Spielstart.

Stand 2026-11-12: angewendet, 20 Belegungen eingetragen (Schilde `RCTRL+NUMPAD1–7`, Quantum-/Raketen-Modus
`RCTRL+NUMPAD8/9`, MFD-Ansichten `RCTRL+NUMPAD0`, `RCTRL+F1–F7`, Reparieren `RCTRL+F8`, Gimbal sperren
`RCTRL+F9`, Vorhalt `RCTRL+F10`). Geprüft: 179 → 199 Einträge, keiner entfernt, Joystick unverändert.
Alle 60 Panel-Tasten sind damit belegt.

Rückgängig: Sicherung zurückkopieren (bei geschlossenem Spiel) oder die Einträge im Spiel löschen.

## Live-Zustand aus dem Spiel (Telemetrie, ab SC 5.0)

Star Citizen 5.0 hat eine offizielle lokale Schnittstelle (gRPC auf `127.0.0.1:2942`, nur dieser PC). Der Hub
liest darüber den Zustand des Spiels (Schiff, Schilde, Energie, Flug, Quantum, Pilot, Auftrag) und schickt ihn ans
SC-Panel. Tablet Deck ist ein unabhängiges Projekt und weder von Cloud Imperium Games noch von RSI unterstützt.
Die Daten bleiben auf dem PC und im Heimnetz zwischen PC und Tablet; nichts wird gespeichert oder geloggt.
Fragen und Fehler: GitHub-Issues des Projekts.

**Einrichten (einmal, im Spiel):** Options → *Comms, FOIP, VR & Head Tracking* → **Game Telemetry: Yes**. Für
Spielaktionen über die Schnittstelle (noch nicht im Panel genutzt) zusätzlich *Game Telemetry Actions: Yes*.
Alternativ in `<Star-Citizen-Ordner>\LIVE\user.cfg`: `server.game.telemetry.enabled = 1`.

**Passphrase:** Jeder Zugriff braucht sie. Der Hub liest sie selbst: zuerst `server.game.telemetry.passphrase` aus
`user.cfg` (falls gesetzt), sonst `GameTelemetryPassphrase` aus `LIVE\user\client\*\Profiles\*\attributes.xml`
(neuestes zuerst; so macht es auch CIGs StarDeck). Den Ordner findet er über die laufende `StarCitizen.exe`. Wird
eine Passphrase abgelehnt, versucht er die nächste. Sie wird nie geloggt und nie ans Tablet geschickt. Nach
„Regenerate“ im Spiel liest der Hub sie beim nächsten Versuch neu (spätestens nach 10 s).

**Prüfen:** `python -m bridge.sctelemetry` zeigt Status und Werte (Spiel muss laufen),
`python -m bridge.sctelemetry --actions` die Aktionen, die das Spiel annimmt.

**Ablauf im Hub** (`bridge/sctelemetry/client.py`): Verbindung nur, solange Star Citizen läuft und eine Panel-Seite
mit `{"t":"sc_sub"}` angemeldet ist. Das Spiel sendet etwa 20 Frames je Sekunde; der Hub verdichtet sie und schickt
höchstens 5 Nachrichten je Sekunde, nur bei Änderung: `{"t":"sc","status":…,"v":{…},"ev":[…]}`.

| status | Bedeutung |
|---|---|
| `off` | kein Star Citizen oder kein Panel angemeldet |
| `wait` | Dienst nicht erreichbar (Spiel lädt, Telemetrie im Spiel aus) |
| `nopass` | keine Passphrase gefunden (Telemetrie noch nie eingeschaltet?) |
| `auth` | alle gefundenen Passphrasen abgelehnt |
| `stale` | Verbindung steht, aber seit 3 s kein Frame |
| `live` | Daten kommen |

Werte in `v` (fehlt ein Teil im Spiel, fehlt der Schlüssel; Anteile 0…1):

| Gruppe | Schlüssel |
|---|---|
| Spiel | `game.state` (front_end, loading, in_game), `game.menu` |
| Schiff | `ship.name`, `ship.type`, `ship.health`, `ship.lights`, `ship.doors_open`, `ship.doors_locked`, `ship.mode` (navigation, scm, stealth), `ship.spooled` |
| Energie | `pwr.plant`, `pwr.engines`, `pwr.weapons`, `pwr.shields`, `pwr.emitters`, `pwr.coolers`, `pwr.life`, `pwr.gravity`, `pwr.sensors` |
| Schilde | `shield.level`, `shield.faces` (Liste: vorn, hinten, links, rechts; 1, 2 oder 4 Einträge) |
| Warnlampen | `warn.pwr`, `warn.wpn`, `warn.thr`, `warn.shld`, `warn.cool`, `warn.qdrv`, `warn.radr`, `warn.prox`, `warn.hit`, `warn.misl` (nominal, off, minor_on, minor_flashing, major_on, major_flashing) |
| Flugsysteme | `ifcs.coupled`, `ifcs.esp`, `ifcs.gsafe`, `ifcs.cruise`, `ifcs.limiter`, `ifcs.prox`, `ifcs.gravcomp`, `ifcs.stability`, `ifcs.core` (nur wenn umschaltbar) |
| Flug | `flight.landed`, `flight.gear`, `flight.vtol`, `flight.transformation` (retracted, deploying, deployed, retracting), `flight.speed` (m/s), `flight.h2`, `flight.qf`, `flight.alt`, `flight.ralt` (m), `flight.vs` (m/s), `flight.heading`, `flight.g`, `flight.boost`, `flight.boosting`, `flight.nightvision` |
| Quantum | `qt.state` (off, idle, aligning, traveling, cooldown), `qt.spool`, `qt.cal`, `qt.dest`, `qt.eta` (s), `qt.dist` (m) |
| Waffen | `wpn.preset`, `wpn.gimbals_locked`, `wpn.ready`, `wpn.count`, `cm.decoy`, `cm.noise`, `turret.nightvision` |
| Pilot | `me.move` (on_foot, eva, seated), `me.role`, `me.op` (flight, combat, mining, salvage, scanning, quantum_navigation, …), `me.seat`, `me.health`, `me.oxygen`, `me.hunger`, `me.thirst`, `me.temp`, `me.pulse`, `me.drugs`, `me.crime`, `me.uec`, `me.where` (Liste: System … Ort), `me.law`, `me.armistice` |
| Umgebung | `env.temp`, `env.rad`, `env.air` |
| Auftrag | `contract.title`, `contract.goal`, `contract.done`, `contract.total`, `contract.ends` (UTC ms) |

`ev`: Ereignisse seit der letzten Nachricht (`spawn`, `dead`, `enter_seat`, `leave_seat`, `respawn`, `downed`).

Nicht in der Telemetrie: die Energieverteilung (Waffen/Schilde/Antrieb-Pfeile) und Positionskoordinaten.

**Neue Spielversion:** Die Protos (`bridge/sctelemetry/proto/`) sind Kopien aus dem offiziellen SDK
(github.com/cig-oss/starcitizen-sdk, Stand SDK 5.0.4). Neue Fassung hineinkopieren und
`python scripts/gen_sc_proto.py` ausführen (braucht `pip install grpcio-tools`). Lizenz: `proto/LICENSE`
(Star Citizen Developer Terms): kostenlos, nicht kommerziell, nur für Star Citizen; Aktionen nur auf ausdrücklichen
Tastendruck, nie automatisch aus der Telemetrie heraus.
