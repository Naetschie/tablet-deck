# Star-Citizen-Telemetrie

Star Citizen 5.0 hat eine offizielle lokale Schnittstelle (gRPC auf `127.0.0.1:2942`, nur dieser PC). Der Hub
liest darüber den Zustand des Spiels (Schiff, Schilde, Energie, Flug, Quantum, Pilot, Auftrag) und schickt ihn ans
SC-Panel. Er liest mit, solange das Spiel läuft, auch ohne offenes Panel (abschalten: im Spiel *Game Telemetry: No*).
Tablet Deck ist ein unabhängiges Projekt und weder von Cloud Imperium Games noch von RSI unterstützt.

Einschalten: [Star Citizen einrichten](../star-citizen/setup.md).

## Daten

Gelesen werden auch persönliche Werte: Spielername, Ort, verfolgter Auftrag, Kontostand (aUEC), CrimeStat und Körperwerte.
Zweck ist allein die Anzeige im Panel. Empfänger ist nur dein Tablet (per USB oder verschlüsselt im
WLAN). Die Werte liegen nur im Arbeitsspeicher des Hubs und sind mit dem Beenden weg; gespeichert wird nur die
Liste deiner Joysticks (Name, Kennung, Nummer; `sc_joysticks.json`, bleibt am PC) und bei eingeschalteter Karte deren Daten, nichts verlässt PC und Tablet.
Einzige Ausnahme ist die Systemkarte (Vorgabe: aus): Eingeschaltet ruft der PC etwa einmal pro Woche Ortsdaten von uexcorp.space
(api.uexcorp.uk) ab und behält sie in `sc_map.json`, auch nach dem Ausschalten (die Datei darfst du löschen).
Mit eingeschalteter Karte liegen auch Strecke und Dauer deiner letzten Quantumsprünge je Schiffstyp am PC (`sc_quantum.json`). Dabei
sieht UEX wie jede Webseite die Internet-Adresse, aber nichts aus dem Spiel. Das Log enthält nur Statuswechsel (z. B. „live“, „wait (UNAVAILABLE)“), keine Werte.
Fragen, Fehler und Datenschutz: GitHub-Issues des Projekts.

## Passphrase

Jeder Zugriff braucht sie. Der Hub liest sie selbst: zuerst `server.game.telemetry.passphrase` aus
`user.cfg` (falls gesetzt), sonst `GameTelemetryPassphrase` aus `LIVE\user\client\*\Profiles\*\attributes.xml`
(neuestes zuerst; so macht es auch CIGs StarDeck). Den Ordner findet er über die laufende `StarCitizen.exe`. Wird
eine Passphrase abgelehnt, versucht er die nächste (höchstens 3 unbekannte je Runde) und versucht eine abgelehnte
erst nach 60 s oder einem Neustart des Spiels wieder - das Spiel sperrt nach mehreren Fehlversuchen kurz. Die zuletzt
angenommene kommt immer zuerst. Sie wird nie geloggt und nie ans Tablet geschickt. Nach „Regenerate“ im Spiel liest
der Hub die neue beim nächsten Versuch (spätestens nach 10 s), sobald das Spiel sie gespeichert hat.

## Status

**Ablauf im Hub** (`bridge/sctelemetry/client.py`): Verbindung, solange Star Citizen läuft, auch ohne offene Panel-Seite
(sonst fehlte z. B. der Beginn eines Quantumsprungs; Last am PC etwa 0,1 % eines Kerns). Seiten melden sich mit `{"t":"sc_sub"}` an. Das Spiel sendet etwa 20 Frames je Sekunde; der Hub verdichtet sie und schickt
höchstens 5 Nachrichten je Sekunde, nur bei Änderung: `{"t":"sc","status":…,"v":{…},"ev":[…]}`.

| status | Bedeutung |
|---|---|
| `off` | kein Star Citizen |
| `wait` | Dienst nicht erreichbar (Spiel lädt, Telemetrie im Spiel aus) |
| `nopass` | keine Passphrase gefunden (Telemetrie noch nie eingeschaltet?) |
| `auth` | alle gefundenen Passphrasen abgelehnt |
| `nodep` | `grpcio`/`protobuf` fehlen (`pip install -r requirements.txt`), neuer Versuch alle 5 min |
| `stale` | Verbindung steht, aber seit 3 s kein Frame (nach 10 s baut der Hub sie neu auf) |
| `live` | Daten kommen |

Bei `wait`, `stale`, `auth` und `nopass` bleiben die letzten Werte in `v` stehen (nur `off` leert sie); das Panel
entscheidet über `status`, ob es sie noch zeigt. Kommt nach dem Verbindungsaufbau nie ein Frame, bleibt der Status
`wait` ohne Neuaufbau (die Neuverbindung nach 10 s greift erst nach dem ersten Frame; das Spiel schickt auch im Menü Frames, der Fall ist bisher nicht beobachtet).

## Werte

Werte in `v` (fehlt ein Teil im Spiel, fehlt der Schlüssel; Anteile 0…1):

| Gruppe | Schlüssel |
|---|---|
| Spiel | `game.state` (front_end, loading, in_game), `game.menu`, `game.mode` (SC_Default = Universum; Arena Commander z. B. EA_FreeFlight, EA_Duel) |
| Debug | nur mit *Game Telemetry Debug Info*: `dbg.fps`, `dbg.frame_ms`, `dbg.gpu_ms`, `dbg.vram_mb`, `dbg.vram_budget_mb`, `dbg.ping`, `dbg.loss`, `dbg.server_fps`, `dbg.shard` |
| Schiff | `ship.name`, `ship.class` (interner Klassenname, z. B. `RSI_Aurora_MR`), `ship.maker` (Herstellerkürzel aus dem Klassennamen, z. B. `RSI`, `DRAK`), `ship.maker_name`, `ship.type`, `ship.health`, `ship.lights`, `ship.doors_open`, `ship.doors_locked`, `ship.mode` (navigation, scm, stealth), `ship.spooled` |
| Energie | `pwr.plant`, `pwr.engines`, `pwr.weapons`, `pwr.shields`, `pwr.emitters`, `pwr.coolers`, `pwr.life`, `pwr.gravity`, `pwr.sensors` |
| Schilde | `shield.level`, `shield.faces` (Liste: vorn, hinten, links, rechts; 1, 2 oder 4 Einträge) |
| Warnlampen | `warn.pwr`, `warn.wpn`, `warn.thr`, `warn.shld`, `warn.cool`, `warn.qdrv`, `warn.radr`, `warn.prox`, `warn.hit`, `warn.misl` (nominal, off, minor_on, minor_flashing, major_on, major_flashing) |
| Flugsysteme | `ifcs.coupled`, `ifcs.esp`, `ifcs.gsafe`, `ifcs.cruise`, `ifcs.limiter`, `ifcs.prox`, `ifcs.gravcomp`, `ifcs.stability`, `ifcs.core` (nur wenn umschaltbar) |
| Flug | `flight.landed`, `flight.gear`, `flight.vtol`, `flight.transformation` (retracted, deploying, deployed, retracting), `flight.speed` (m/s), `flight.h2`, `flight.qf`, `flight.alt`, `flight.ralt` (m), `flight.vs` (m/s), `flight.heading`, `flight.g`, `flight.boost`, `flight.boosting`, `flight.nightvision` |
| Quantum | `qt.state` (off, idle, aligning, traveling, cooldown), `qt.spool`, `qt.cal`, `qt.dest`, `qt.eta` (s), `qt.dist` (m); vom Hub abgeleitet (`jump.py`): `qt.from`, `qt.total` (m), nach dem Sprung 10 s lang `qt.end` (arrived, aborted), `qt.end_dist`, `qt.end_dest` |
| Karte | `map.sys`, `map.at` (Ort, Nummer von UEX), `map.last` (nur zuletzt bekannt), `map.to` (Sprungziel), `map.gm` und `map.eta` (Strecke und geschätzte Dauer vor dem Sprung), `map.pace` (Flugzeit des Schiffs); nur bei eingeschalteter Karte |
| Waffen | `wpn.preset`, `wpn.gimbals_locked`, `wpn.lag_pips` (Zielmarke Lag statt Lead), `wpn.ready`, `wpn.count`, `wpn.list` (je Waffe Name, Strom, bereit, in der gewählten Gruppe), `cm.decoy`, `cm.noise`, `turret.nightvision` |
| Pilot | `me.name` (Spielername; fehlt, bis der Server ihn schickt), `me.move` (on_foot, eva, seated), `me.role`, `me.op` (flight, combat, mining, salvage, scanning, quantum_navigation, …), `me.seat`, `me.health`, `me.oxygen`, `me.hunger`, `me.thirst`, `me.temp`, `me.pulse`, `me.drugs`, `me.crime`, `me.uec`, `me.where` (Liste: System … Ort), `me.law`, `me.armistice` |
| Vom Hub geschätzt (`trends.py`) | `flight.h2_left` (s, aus dem Verbrauch der letzten 60 s), `flight.qf_jumps` (Sprünge, aus dem Mittel der eigenen Sprünge mit diesem Schiff), `me.earned` (aUEC seit Spielstart bzw. Hub-Start, auch Ausgaben), `me.earned_h` (je Stunde, ab zehn Minuten) |
| Umgebung | `env.temp`, `env.rad`, `env.air` |
| Auftrag | `contract.title`, `contract.goal`, `contract.done`, `contract.total`, `contract.ends` (UTC ms) |

`ev`: Ereignisse seit der letzten Nachricht (`spawn`, `dead`, `enter_seat`, `leave_seat`, `respawn`, `downed`).

## Was fehlt

Munition und eigene Raketen meldet das Spiel nicht.

Nicht in der Telemetrie (SDK 5.0.4): die Energieverteilung (Stufen je System), Reaktorleistung und Verbrauch (nur
Strom an/aus je Systemgruppe), die Liste aller Aufträge (nur der verfolgte), Ladung und Handelswerte sowie
Positionskoordinaten. Das Panel zeigt dafür keine geschätzten Werte; bei neuen SDK-Versionen erneut prüfen.

Geprüft am Spiel (5.0.205, Arena Commander, Constellation Mk V): 83 Werte, Verbindung mit Passphrase aus dem Profil.
Auffällig: `me.temp` war dort 0 (Körpertemperatur im Arena Commander offenbar nicht gefüllt).

## Aktionen

Das Panel löst nur etwas aus, wenn du tippst, nie automatisch aus der Telemetrie. Normalerweise ist das ein Tastendruck nach deiner Belegung.

Aktionen über die Schnittstelle (`trigger()`, getestet im Arena Commander Free Flight, 5.0.205): Das Spiel nimmt
191 Aktionen an (`python -m bridge.sctelemetry --actions`), darunter feste Zustände statt Umschalten
(`v_power_set_shields_on/off`, `v_deploy/retract_landing_system`, `v_master_mode_set_nav/scm`, `v_vtol_on/off`,
`v_set_quantum_mode`, `v_set_mining_mode` …). Nicht dabei: Schildseiten verstärken, Energieverteilung, MFD-Ansichten,
Täuschkörper abfeuern - die bleiben Tastenkürzel.

- Licht an/aus, Master-Mode NAV/SCM, Schilde aus/an: Antwort `ok`, Zustand in der Telemetrie nach < 2 s geändert.
- Fahrwerk: aus- und einfahren dauert etwa 5 s (`deploying`/`retracting`). Ein Befehl während der Bewegung wird
  ignoriert, obwohl das Spiel `ok` antwortet - `ok` heißt nur „angenommen“, die Wirkung zeigt die Telemetrie.
- `v_ifcs_toggle_esp`: `ok`, aber ESP blieb an (in der Belegung `smart_toggle`); Ursache ungeklärt.
- Zwei verschiedene Aktionen im Abstand von 0,3 s: beide `ok` (keine Ratenbegrenzung bemerkt).
- **Aktionen ohne Taste:** Trägt eine Taste in `panels/star-citizen/live.json` das Feld `"api": true` und hat der
  Spieler keine Taste belegt, löst der Hub sie über `TriggerGameAction` aus (`api_action`, `_trigger` in
  `bridge/__main__.py`). Eine Tastaturbelegung geht vor (nur Joystick/Gamepad oder eine
  nicht lesbare Belegung zählt nicht als Taste). Nur Cockpit Live darf das (`API_PANELS`); eigene und beigesteuerte
  Panels nicht. Alle Aktionen mit `api` stehen in der Liste des Spiels (5.0.205, mit `--actions` abgeglichen), ausgelöst sind davon bisher nur
  NAV/SCM. ESP hat das Feld bewusst nicht (ohne Wirkung, siehe oben).
  Lehnt das Spiel ab (`map_inactive`, `filtered` …), zeigt die Seite den Grund.
- In der Liste stehen auch (5.0.205, noch nicht ausgelöst): `v_set_mining_mode`, `v_set_salvage_mode`, `v_set_scan_mode`,
  `v_toggle_mining_laser_type`, `v_inc/dec_scan_focus_level`, `v_salvage_toggle_beam_spacing_axis`,
  `v_salvage_cycle_modifiers_focused`, `v_salvage_focus_disintegrate`. Nicht in der Liste, also nur als Tastenkürzel:
  `v_weapon_gimbals_unlocked_cycle_source` (Gimbal-Ziel Blick/Zeiger), `v_salvage_toggle_fire_left`, `v_toggle_refuel_mode`, `v_ui_prev_contact`, `foip_pushtotalk_proximity`,
  `ui_notification_accept/decline`, `ship_recall`, `downedRevivalRequest`, `force_respawn`.

## Neue Spielversion

Die Protos (`bridge/sctelemetry/proto/`) sind Kopien aus dem offiziellen SDK
(github.com/cig-oss/starcitizen-sdk, Stand SDK 5.0.4). Neue Fassung hineinkopieren und
`python scripts/gen_sc_proto.py` ausführen (braucht `pip install grpcio-tools`). Lizenz: `proto/LICENSE`
(Star Citizen Developer Terms): kostenlos, nicht kommerziell, nur für Star Citizen; Aktionen nur auf ausdrücklichen
Tastendruck, nie automatisch aus der Telemetrie heraus.
