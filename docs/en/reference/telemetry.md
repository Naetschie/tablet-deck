# Star Citizen telemetry

Star Citizen 5.0 has an official local interface (gRPC on `127.0.0.1:2942`, this PC only). The hub reads the state of the
game through it (ship, shields, power, flight, quantum, pilot, contract) and sends it to the SC panel. Tablet Deck is an
independent project and is not endorsed by Cloud Imperium Games or RSI.
The hub reads along while the game is running, even without an open panel (to turn it off: *Game Telemetry: No* in the
game).

To turn it on: [Set up Star Citizen](../star-citizen/setup.md).

## Data

This includes personal values: player name, location, tracked contract, balance (aUEC), CrimeStat and body values.
The sole purpose is the display in the panel. The only recipient is your tablet (via USB or encrypted over
Wi-Fi). The values exist only in the hub's memory and are gone when it exits; only the list
of your joysticks is stored (name, ID, number; `sc_joysticks.json`, stays on the PC) and, with the map turned on, its data, nothing leaves the PC
and tablet. The only exception is the system map (default: off): once turned on, the PC fetches place data from uexcorp.space
(api.uexcorp.uk) about once a week and keeps it in `sc_map.json`, even after you turn the map off (you can delete the file).
With the map turned on, distance and duration of your last quantum jumps per ship type are also kept on the PC (`sc_quantum.json`). Like any website, UEX then sees the internet address, but nothing from the game. The log only contains status changes (e.g. "live", "wait (UNAVAILABLE)"), no values.
Questions, bugs and privacy: the project's GitHub issues.

## Passphrase

Every access needs it. The hub reads it itself: first `server.game.telemetry.passphrase` from
`user.cfg` (if set), otherwise `GameTelemetryPassphrase` from `LIVE\user\client\*\Profiles\*\attributes.xml`
(newest first; CIG's StarDeck does it the same way). It finds the folder through the running `StarCitizen.exe`. If a
passphrase is rejected, it tries the next one (at most 3 unknown ones per round) and only tries a rejected one again
after 60 s or a restart of the game - the game briefly locks you out after several failed attempts. The one accepted
last always comes first. It is never logged and never sent to the tablet. After "Regenerate" in the game, the hub reads
the new one on the next attempt (after 10 s at the latest), as soon as the game has saved it.

## Status

**Flow in the hub** (`bridge/sctelemetry/client.py`): it stays connected while Star Citizen is running, even without an
open panel page (otherwise it would miss the start of a quantum jump, for example; about 0.1 % of one CPU core). Pages
register with `{"t":"sc_sub"}`. The game sends
about 20 frames per second; the hub condenses them and sends at most 5 messages per second, only on change:
`{"t":"sc","status":…,"v":{…},"ev":[…]}`.

| status | Meaning |
|---|---|
| `off` | no Star Citizen |
| `wait` | service not reachable (game is loading, telemetry off in the game) |
| `nopass` | no passphrase found (telemetry never turned on?) |
| `auth` | all passphrases found were rejected |
| `nodep` | `grpcio`/`protobuf` missing (`pip install -r requirements.txt`), new attempt every 5 min |
| `stale` | connection is up, but no frame for 3 s (after 10 s the hub rebuilds it) |
| `live` | data is coming in |

With `wait`, `stale`, `auth` and `nopass` the last values stay in `v` (only `off` clears them); the panel uses `status`
to decide whether it still shows them. If no frame ever arrives after connecting, the status stays `wait` without a
rebuild (the reconnect after 10 s only takes effect after the first frame; the game also sends frames in the menu, the
case has not been observed so far).

## Values

Values in `v` (if a part is missing in the game, the key is missing; fractions 0…1):

| Group | Keys |
|---|---|
| Game | `game.state` (front_end, loading, in_game), `game.menu`, `game.mode` (SC_Default = universe; Arena Commander e.g. EA_FreeFlight, EA_Duel) |
| Debug | only with *Game Telemetry Debug Info*: `dbg.fps`, `dbg.frame_ms`, `dbg.gpu_ms`, `dbg.vram_mb`, `dbg.vram_budget_mb`, `dbg.ping`, `dbg.loss`, `dbg.server_fps`, `dbg.shard` |
| Ship | `ship.name`, `ship.class` (internal class name, e.g. `RSI_Aurora_MR`), `ship.maker` (manufacturer code from the class name, e.g. `RSI`, `DRAK`), `ship.maker_name`, `ship.type`, `ship.health`, `ship.lights`, `ship.doors_open`, `ship.doors_locked`, `ship.mode` (navigation, scm, stealth), `ship.spooled` |
| Power | `pwr.plant`, `pwr.engines`, `pwr.weapons`, `pwr.shields`, `pwr.emitters`, `pwr.coolers`, `pwr.life`, `pwr.gravity`, `pwr.sensors` |
| Shields | `shield.level`, `shield.faces` (list: front, back, left, right; 1, 2 or 4 entries) |
| Warning lamps | `warn.pwr`, `warn.wpn`, `warn.thr`, `warn.shld`, `warn.cool`, `warn.qdrv`, `warn.radr`, `warn.prox`, `warn.hit`, `warn.misl` (nominal, off, minor_on, minor_flashing, major_on, major_flashing) |
| Flight systems | `ifcs.coupled`, `ifcs.esp`, `ifcs.gsafe`, `ifcs.cruise`, `ifcs.limiter`, `ifcs.prox`, `ifcs.gravcomp`, `ifcs.stability`, `ifcs.core` (only if switchable) |
| Flight | `flight.landed`, `flight.gear`, `flight.vtol`, `flight.transformation` (retracted, deploying, deployed, retracting), `flight.speed` (m/s), `flight.h2`, `flight.qf`, `flight.alt`, `flight.ralt` (m), `flight.vs` (m/s), `flight.heading`, `flight.g`, `flight.boost`, `flight.boosting`, `flight.nightvision` |
| Quantum | `qt.state` (off, idle, aligning, traveling, cooldown), `qt.spool`, `qt.cal`, `qt.dest`, `qt.eta` (s), `qt.dist` (m); derived by the hub (`jump.py`): `qt.from`, `qt.total` (m), and for 10 s after the jump `qt.end` (arrived, aborted), `qt.end_dist`, `qt.end_dest` |
| Map | `map.sys`, `map.at` (place, UEX number), `map.last` (last known only), `map.to` (jump destination), `map.gm` and `map.eta` (distance and estimated duration before the jump), `map.pace` (the ship's flight time); only with the map turned on |
| Weapons | `wpn.preset`, `wpn.gimbals_locked`, `wpn.lag_pips` (aim marker lag instead of lead), `wpn.ready`, `wpn.count`, `wpn.list` (per weapon: name, power, ready, in the selected group), `cm.decoy`, `cm.noise`, `turret.nightvision` |
| Pilot | `me.name` (player name; missing until the server sends it), `me.move` (on_foot, eva, seated), `me.role`, `me.op` (flight, combat, mining, salvage, scanning, quantum_navigation, …), `me.seat`, `me.health`, `me.oxygen`, `me.hunger`, `me.thirst`, `me.temp`, `me.pulse`, `me.drugs`, `me.crime`, `me.uec`, `me.where` (list: system … place), `me.law`, `me.armistice` |
| Estimated by the hub (`trends.py`) | `flight.h2_left` (s, from the consumption of the last 60 s), `flight.qf_jumps` (jumps, from the average of your own jumps with this ship), `me.earned` (aUEC since the game or the hub started, spending included), `me.earned_h` (per hour, after ten minutes) |
| Environment | `env.temp`, `env.rad`, `env.air` |
| Contract | `contract.title`, `contract.goal`, `contract.done`, `contract.total`, `contract.ends` (UTC ms) |

`ev`: events since the last message (`spawn`, `dead`, `enter_seat`, `leave_seat`, `respawn`, `downed`).

## What is missing

The game does not report ammunition or your own missiles.

Not in the telemetry (SDK 5.0.4): power distribution (levels per system), reactor output and consumption (only power
on/off per system group), the list of all contracts (only the tracked one), cargo and trade values, and position
coordinates. The panel shows no estimated values for these; check again with new SDK versions.

Checked in the game (5.0.205, Arena Commander, Constellation Mk V): 83 values, connection with the passphrase from the
profile. Notable: `me.temp` was 0 there (body temperature apparently not filled in Arena Commander).

## Actions

The panel only triggers something when you tap, never automatically from telemetry. Normally that is a key press according to your bindings.

Actions through the interface (`trigger()`, tested in Arena Commander Free Flight, 5.0.205): the game accepts 191
actions (`python -m bridge.sctelemetry --actions`), including fixed states instead of toggling
(`v_power_set_shields_on/off`, `v_deploy/retract_landing_system`, `v_master_mode_set_nav/scm`, `v_vtol_on/off`,
`v_set_quantum_mode`, `v_set_mining_mode` …). Not included: boosting shield faces, power distribution, MFD views,
firing decoys - those stay key shortcuts.

- Lights on/off, master mode NAV/SCM, shields off/on: answer `ok`, state in the telemetry changed after < 2 s.
- Landing gear: extending and retracting takes about 5 s (`deploying`/`retracting`). A command during the movement is
  ignored even though the game answers `ok` - `ok` only means "accepted", the telemetry shows the effect.
- `v_ifcs_toggle_esp`: `ok`, but ESP stayed on (`smart_toggle` in the bindings); cause unclear.
- Two different actions 0.3 s apart: both `ok` (no rate limit noticed).
- **Actions without a key:** if a button in `panels/star-citizen/live.json` has the field `"api": true` and the player
  has no key bound, the hub triggers it through `TriggerGameAction` (`api_action`, `_trigger` in
  `bridge/__main__.py`). A keyboard binding takes precedence (a joystick/gamepad-only binding or an unreadable binding
  does not count as a key). Only Cockpit Live may do this (`API_PANELS`); your own and contributed panels may not. All
  actions with `api` are in the game's list (5.0.205, matched with `--actions`); of these only NAV/SCM have been
  triggered so far. ESP deliberately does not have the field (see above, no effect).
  If the game refuses (`map_inactive`, `filtered` …), the page shows the reason.
- The list also contains (5.0.205, not triggered yet): `v_set_mining_mode`, `v_set_salvage_mode`, `v_set_scan_mode`,
  `v_toggle_mining_laser_type`, `v_inc/dec_scan_focus_level`, `v_salvage_toggle_beam_spacing_axis`,
  `v_salvage_cycle_modifiers_focused`, `v_salvage_focus_disintegrate`. Not in the list, so only as key shortcuts:
  `v_weapon_gimbals_unlocked_cycle_source` (gimbal target gaze/cursor), `v_salvage_toggle_fire_left`,
  `v_toggle_refuel_mode`, `v_ui_prev_contact`, `foip_pushtotalk_proximity`, `ui_notification_accept/decline`,
  `ship_recall`, `downedRevivalRequest`, `force_respawn`.

## New game version

The protos (`bridge/sctelemetry/proto/`) are copies from the official SDK
(github.com/cig-oss/starcitizen-sdk, as of SDK 5.0.4). Copy the new version in and run
`python scripts/gen_sc_proto.py` (needs `pip install grpcio-tools`). License: `proto/LICENSE` (Star Citizen Developer
Terms): free, non-commercial, for Star Citizen only; actions only on an explicit key press, never automatically from the
telemetry.
