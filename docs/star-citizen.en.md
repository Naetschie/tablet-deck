# Star Citizen bindings for the panel

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](star-citizen.md)

**Phone at the throttle:** in portrait, Cockpit Live has its own fixed page ("Cockpit"): every button always stays in
the same place, so you can hit it next to the HOTAS without looking. No page switching, no contract and no fault log
(the tablet shows that), only shield, hull and quantum at the top; overlays stay. It only holds cockpit functions that
are missing on the HOTAS (here an X-56) or badly placed: shield distribution, power (+/- per system, balance),
defense (decoy panic, decoy burst, noise), decouple, G-safe, ESP, scan mode, gimbal, gimbal target, pip, quantum mode,
landing request, Flight Ready, autoland, dock, lights, night vision, doors, door locks. Landing gear, VTOL, ping and
master mode stay on the HOTAS. Chosen from your own `actionmaps.xml` (joystick bindings `js1_`/`js2_`); if you have a
different HOTAS, change `PAGES.handy` in `web/sc/sc.js`. Set up: `devices.json` → `"panel": "star-citizen/std--live"`
for the phone (see [install.en.md](install.en.md)); the view picks the phone page by itself as soon as it is taller
than wide. On foot it switches to a second fixed page (`PAGES.handyfuss`): emotes, helmet & visor, navigation,
emergency, with health, oxygen and thirst at the top.

**Cockpit Live** (`panels/star-citizen/live.json`, view `web/sc/`) shows the state from the game (telemetry, below) and
picks the matching page by itself: Combat, Flight, Takeoff & landing, Industry, On foot.
- **Takeoff & landing:** landed, landing gear not retracted or (in NAV, without a combat message) less than 300 m above
  ground; back to Flight only above 600 m. **Combat:** not landed, landing gear retracted and SCM or `me.op` =
  `combat`/`missile` (in SCM the game also reports `combat` on the ground).
- **Near ground:** in the air, with power and engines on and less than 5 km above ground, Takeoff & landing shows the height above ground in large
  digits instead of the takeoff checklist, plus sink rate, time to the ground and landing gear. Orange below 8 s, red
  below 4 s to the ground, but only from a sink rate of 3 m/s (initial values, not yet tuned in the game).
- **Flight** shows the jump steps instead of the flight instruments in quantum mode and while aligning. During the jump it
  shows the time to arrival in large digits, plus speed, remaining distance and the route covered with its starting point.
  The game only reports what is left; the hub remembers the full route when the jump begins, so it is only missing if the
  hub starts in the middle of a jump or the beginning falls into a gap in the data. If the jump
  ends with more than 5 s to go, the warning bar shows "Jump interrupted" with the remaining distance, otherwise
  "Arrived"; if the jump ends during a gap in the data, nothing is shown.
- **Weapons:** tapping "Weapons ready" opens the list of all weapons with their state (ready, not ready, no power); weapons
  outside the selected group are dimmed. If one is not ready, its name is already shown in the tile.
- **Turret:** in a turret seat (`me.role` = `gunner`) the Combat tab shows its own page: each weapon, the shields as a
  readout and the turret keys. "Exit turret" must be held. The game does not report the turret's angle or target. Whether
  it lists the turret's weapons or the pilot's has not been tested in the game yet.
- **Map:** the last tab shows the star system with your location and the distances from there. Tap a place to see its
  stations and moons; during a jump the marker moves along. Zoom with two fingers (or + and −), move with one;
  "All" shows the whole map again. Without a known
  location, the last chosen system appears, otherwise Stanton. Turn it on and off right on the page (`sc_map` in
  `config.json`). Places and distances come from [UEX](https://uexcorp.space) (whole gigameters) and are only kept locally
  in `sc_map.json`. The hub calculates the positions from them: rotation and mirroring are arbitrary, the area near the star
  is drawn enlarged. Moons and cities count as their planet. If the game reports no known place, the last one applies
  ("last known"). Only the star map in the game can set a route. Not yet tested with real place names from the game.
- **Flight time before the jump:** the game does not report drive or travel speed in advance. With the map turned on, the hub
  therefore measures your quantum jumps and estimates the duration from them, separately per ship: in the map's list and on
  the quantum page under "Distance". After the first jump this only covers similar distances; jumps of different length
  extend the range. After a drive swap, measuring starts over as soon as two jumps in a row deviate clearly in the same direction; a single
  outlier usually does not count. Wrong values drop out after twelve more jumps at the latest. Ship type, distance and
  duration of the last twelve jumps are stored (`sc_quantum.json`, stays on the PC). Not yet tested in the game.
- **Earnings:** on foot, the left column shows how your balance has changed since the game (or the hub) started, after ten
  minutes also per hour. Spending counts too. The value is only kept in memory; it is not displayed on a phone.
- **Range:** next to the fuel you see how long the hydrogen lasts at the current consumption and for about how many jumps
  the quantum fuel is enough. The hub estimates both from your own consumption; without enough data nothing is shown
  (not displayed on a phone).
- **Notes from the game log:** "Hangar ready", "In the hangar queue" and "Quantum destination obstructed" appear briefly in
  the warning bar (on a phone as an overlay). They are not part of the telemetry; the hub reads along in `Game.log` for this (read only) and passes
  on nothing else from it. Only with the game language set to English.
- **Callouts** (default: off): spoken notes - height, sink rate and landing gear when landing, arrival during a quantum
  jump, missile, shields, decoys and fuel. Set them up in the editor under **⚙ Settings → Star Citizen: callouts**: output
  on the PC (Windows default device) or on the tablet (main device only), volume and groups; while Star Citizen is running, you can also
  switch the place in the sound panel on the tablet. Only one place speaks at a time; if the tablet is not connected, it stays silent. Works without an open panel, too.
- **Joystick check:** if a joystick that is usually there is missing when the game starts, or the order has changed, the
  warning bar and the fault log say so (about 45 s after the start; on a phone only as a short message). This works for any device. The hub reads the beginning
  of `Game.log` for this and never writes to game files. New devices are added silently; "I no longer use it" removes a
  missing one. It does not see what is plugged in or out while the game is running.

The order of the tabs stays fixed; a tab chosen by hand applies until the game context changes ("Manual · back to …").
**Industry:** `me.op` = `mining` or `salvage` (takes precedence over all other rules, not yet tested in the game); the
tab without an active mode shows the selection. The telemetry does not provide values for rock or wreck.
Modes without a page of their own (scanning, refueling) leave the page as it is - scanning during combat stays on
Combat.
At the top is the tracked contract, below it the warning bar: the state in words, ten warning lamps and "Faults n" for
the fault log (warnings with a time). Short messages such as "Quantum ready" appear in the same bar; a critical warning
takes precedence. Without a connection or fresh data, it says so there and the old values are dimmed. On foot it shows
oxygen, radiation, breathable air and CrimeStat instead of the ship lamps.
The left column stays the same on all pages (`web/sc/column.js`): in the ship the name, shield ring per face, hull,
shield, decoys, noise and your own stats; on foot your own character, the last ship and "Hail ship".
**Hologram (optional):** in the ship column, your own ship is shown instead of the silhouette, fixed and steeply from
above (the game does not report the attitude in space). A hit on the hull flashes red. Below 50 % hull it turns orange
and flickers now and then, below 25 % red and more often. Where the damage is, the game does not report.
The hub creates the model itself: when you sit in a new ship, [StarBreaker](https://github.com/diogotr7/StarBreaker)
(MIT) reads it from your own game installation and `bridge/holo/convert.py` shrinks it to about 700 KB. This runs once
per ship in the background at low priority, measured at 40 to 90 seconds with the game running, and briefly needs a good
1 GB of RAM and 100 MB of disk space. After a game update a model is regenerated as soon as you sit in that ship again;
if that fails, the old one stays (reason in `bridge.log`, next attempt only after a hub restart).
It is set up with `install.ps1 -StarCitizen` (see "Key bindings: automatically up to date"). In `config.json` you can
also use `"holo": {"cache": "D:\\holo", "enabled": false}`. The models belong to the game's publisher: for your own
use only, do not pass them on.
**VoIP (on foot):** latches - one tap holds `foip_pushtotalk_proximity` pressed, the next releases it. While it is open,
"VoIP open" appears in red in the warning bar of every page (tap to turn off). The hub releases it by itself when the
page or the tablet goes away, the view on the tablet changes, the game ends or the hub stops. In the game the action
needs a single key set to "Hold": the default binding `LALT+Num+` does not work, because a permanently pressed Alt
changes all other keys (`N` landing gear would become `LALT+N` landing request). Emotes are on the phone when on foot.
In addition, every page has an instrument strip (`web/sc/strip.js`), e.g. speed with boost reserve, altitude, heading
tape, climb rate and G-force. On the tablet, shield distribution is a square of four triangles: tapping a face boosts
it, the center does not accept a tap; next to it are "Balance" and the power of the shields. On the phone the cross
stays.
- The panel file has only one page with all actions (`"view": "sc-live"`); the view does the arrangement.
  The panel client (`web/app.js`) jumps to `/sc/` for this field. As with all bundled panels, buttons get their keys
  from the player's bindings (`sc`, see below); the view reports unbound ones on tap ("no key bound"). The test
  `test_sc_live_view_actions_in_panel` checks that every action of the view is in the panel file.
- Design size 1152 × 800 pixels. The tablet WebView has a pixel density of 1.33 (only 866 × 600 CSS pixels), where the
  whole view is scaled down (`zoom`) instead of wrapped.
- Without the game, the view shows the telemetry status and the last matching page; the buttons still work.
  `/sc/?demo=kampf` (also `flug`, `landung`, `quantum`, `fuss` …; German for combat, flight, landing, quantum, on foot)
  shows sample data; taps then send nothing.
- Dangerous actions (emergency exit, eject, self-destruct, respawn) only trigger after holding for 1 s, and only if the
  finger is still on the button by then.
- All other game buttons fire on touch (`SCUI.tap`), not via `click`: that would only come on release, be lost when the
  finger slips, and only come from the first finger. Tabs and menus stay with `click`.
- Telemetry arrives up to 5 times per second. While a finger is down, the view rebuilds nothing (otherwise taps and
  holds would be lost), afterwards it catches up with the latest state. Buttons are only rebuilt when their appearance
  changes. Without a connection a tap reports "no connection to the PC"; after every reconnect the view reloads the
  bindings.
- Ships with only one shield face (`shield.faces` has one value, e.g. Cutlass Black) show a bubble shield without side
  buttons instead of shield distribution.
- **Gimbal target** (Combat and phone) switches unlocked weapons between gaze and cursor, **Center view** centers head
  tracking; both also work with Tobii and TrackIR ([headtracking.en.md](headtracking.en.md)).
- Power for weapons, engines, shields and main: a tap turns it on, to turn it off hold for one second.
- The game does not report power levels and reactor output: power distribution has buttons and power lamps, but no
  bars.
- Your own Star Citizen panels: "Panels" switch at the top right (appears only if there are any).

Cockpit Live is the only bundled Star Citizen panel and deliberately contains little that is already on a HOTAS. The
panel buttons refer to the game action via the `sc` field. The key combination (`key`) is **derived from the game**:

```
python scripts/sc_bindings.py                                   # report (default: Cockpit Live)
python scripts/sc_bindings.py --layout profiles/star-citizen/x.json --write   # update your own panel
```

Actions that the game only triggers after a hold time (`delayed_press`, e.g. autoland, self-destruct) are held by the
hub for as long as the default profile says (`pressTriggerThreshold` + 100 ms, from 0.5 s + 300 ms) - one tap on the
tablet is enough.

**Bundled panels** (`panels/star-citizen/*.json`) are not written by the script: when loading, the hub sets `key` (and
`hold`) of buttons with `sc` from the same source (default profile + your own `actionmaps.xml`) and reloads when one of
the files changes. Actions without a keyboard binding or unknown actions keep what is in the panel file. The script
remains for your own panels in `profiles/`.

## Key bindings: automatically up to date
Run `install.ps1 -StarCitizen` once (or answer the question in `einrichten.bat`), after that the hub keeps everything
up to date by itself:

| When | What |
|---|---|
| `install.ps1`, every later run too | download StarBreaker in the pinned version (SHA-256 checked), check the bindings |
| Hub start, game start, after the game ends | New game version? Then read the default bindings from the game again |
| as above | New game version? Then also read the ship manufacturers' colors again |
| Binding changed in the game | Panels pick it up within seconds |
| After the game ends (only with `-BindKeys`) | Cockpit Live actions with no key at all get a free combination |

**The same result on another PC:** `einrichten.bat`, answer "Set up Star Citizen?", "Bind missing keys automatically?"
and "Use the HUD look?" each with yes (or `install.ps1 -StarCitizen -BindKeys -Hud`), then the two telemetry switches in
the game ([below](#live-game-state-telemetry-from-sc-50)). Only these stay manual: in the game, put VoIP on a single key
with "Hold", and for the phone the start panel (above). The hub generates holograms per ship the first time you board,
from your own game installation.
Your own Star Citizen panels come before Cockpit Live; if a device should start with it anyway:
`"panel": "star-citizen/std--live"` in `devices.json`.

Your own changes always take precedence; only our copy of the default bindings is replaced. With `-BindKeys`
(`"star_citizen": {"auto_bind": true}` in `config.json`) the hub writes to the game's `actionmaps.xml`: only while the
game is closed, with a backup `actionmaps.backup-<time>.xml` next to it, never over an existing key. An action whose
default key you deleted yourself (e.g. because it is on the joystick) also gets a free combination this way; the
deleted key stays deleted. If you remove a key bound this way in the game again, you do not get it back (`sc_keys.json`).
Actions that the game accepts through its interface need no key and are not bound.
Actions with `keyboard=""` in the default bindings are locked: the game discards an entry again at startup (observed on
December 21, 2026 with `toggle_ar_mode`; bindable actions without a key have `" "` there). The hub leaves them out,
they do not belong in panels.
**Never right Shift:** up to 5.7 the hub also assigned `right Ctrl + right Shift + F…`. The game additionally evaluates
the right Shift key on its own, and its factory setting is "lock rotation" (`v_lock_rotation`, a toggle): after pressing
such a button the ship could no longer turn (December 22, 2026, 5.0.205; one tap on right Shift releases it). With
`auto_bind` the hub replaces such entries (including ones you set yourself) with a free combination while the game is
closed (`replace_old_keys`), the only exception to "never over an existing key".
If something is still missing, the button on the tablet is gray ("no key") and the top shows "1 key missing" with a
list. The hub only sees whether a key is bound, not whether the game reacts to it. Check on the PC:
`python -m bridge.starcitizen --check`.

Sources:
- Default bindings: `Data.p4k → Data/Libs/Config/defaultProfile.xml`, stored under `tools/sc/`. The file comes from the
  game files and is therefore not in the repo.
- Your own changes: `<Star Citizen folder>\LIVE\user\client\0\Profiles\default\actionmaps.xml`
  (only `kb1_…` entries count). The folder is found through the game library; otherwise `--user <path>`.

## Pulse or hold
Many actions in SC are "tap": they only trigger on a short press (under about 0.25 s). Panel buttons therefore send a
**pulse of 80 ms** by default, no matter how long the finger stays down. Actions that the game expects to be held
(`activationMode` hold/smart_toggle among others, e.g. ping) get `"hold": true` from the script. Then the key is
pressed for as long as the finger is down. Horn is set to `hold` by hand.
The panel cannot reproduce bindings with a double tap (`multiTap="2"` or `double_tap`). The script reports them; please
bind such actions to a combination of your own.

## Known duplicate bindings (mind the context)
- `SPACE` (horn) is "thrust up" in the spaceship. The key only makes sense in the ground vehicle.
- `LALT+1..3` (mining modules) also pin targets in the combat context (`v_target_toggle_pin_index_*`).
- `F11` (contacts) also toggles cursor mode in the vehicle.
- `]` (decline) held = ignore notification (ruled out by the pulse).
- Digits `4`-`7` (target cycles): check in the game, they are also the `*_reset` of the same cycles.

## Important: the numpad no longer controls shields
In SC 4.x the shield actions (`v_shield_raise_level_*`, `v_shield_reset_level`) **no longer** have a default keyboard
binding. Numpad 1-6 are now emotes (`emote_cs_*`). The earlier assumption "numpad 8/2/4/6/7/1/5 = shields" no longer
holds. In your profile the shields are on the X-56 throttle (`js2_button20-23`, `js2_button3`).

## Missing bindings for other panels
For Cockpit Live the hub does this (above). For another panel, by hand, with the game closed:
```
python scripts/sc_bindings.py --apply-game --layout profiles/star-citizen/x.json
```
As of 2026-11-12 (the then panel Cockpit): applied, 20 bindings entered (shields `RCTRL+NUMPAD1-7`, quantum/missile
mode `RCTRL+NUMPAD8/9`, MFD views `RCTRL+NUMPAD0`, `RCTRL+F1-F7`, repair `RCTRL+F8`, lock gimbal `RCTRL+F9`, pip
`RCTRL+F10`). Checked: 179 → 199 entries, none removed, joystick unchanged. All 60 panel buttons are therefore bound.

Every action without a **keyboard** key counts as missing, even if it is only on the mouse (`mouse1` …); the mouse
binding stays, the key is added.

Quantum jump deliberately has no panel button: you jump in quantum mode with the fire button on the HOTAS, the panel
only switches the mode.

To undo: copy the backup back (with the game closed) or delete the entries in the game.

## Live game state (telemetry, from SC 5.0)

Star Citizen 5.0 has an official local interface (gRPC on `127.0.0.1:2942`, this PC only). The hub reads the state of the
game through it (ship, shields, power, flight, quantum, pilot, contract) and sends it to the SC panel. Tablet Deck is an
independent project and is not endorsed by Cloud Imperium Games or RSI.
The hub reads along while the game is running, even without an open panel (to turn it off: *Game Telemetry: No* in the
game).
**Data:** the sole purpose is the display in the panel. The only recipient is your tablet (via USB or encrypted over
Wi-Fi). The values exist only in the hub's memory and are gone when it exits; only the list
of your joysticks is stored (name, ID, number; `sc_joysticks.json`, stays on the PC) and, with the map turned on, its data (see below), nothing leaves the PC
and tablet. The only exception is the system map (default: off): once turned on, the PC fetches place data from uexcorp.space
(api.uexcorp.uk) about once a week and keeps it in `sc_map.json`, even after you turn the map off (you can delete the file).
With the map turned on, distance and duration of your last quantum jumps per ship type are also kept on the PC (`sc_quantum.json`). Like any website, UEX then sees the internet address, but nothing from the game. The log only contains status changes (e.g. "live", "wait (UNAVAILABLE)"), no values.
Questions, bugs and privacy: the project's GitHub issues.

**Setup (once, in the game):** Options → *Comms, FOIP, VR & Head Tracking* → **Game Telemetry: Yes** and
**Game Telemetry Actions: Yes** (for keys that the game only accepts through the interface, e.g. doors and mining
mode). `install.ps1 -StarCitizen` and `-Check` tell you what is still missing.
*Game Telemetry Debug Info: Yes* provides the `dbg.*` values (FPS, ping, shard).
Alternatively in `<Star Citizen folder>\LIVE\user.cfg`: `server.game.telemetry.enabled = 1`.

**Passphrase:** every access needs it. The hub reads it itself: first `server.game.telemetry.passphrase` from
`user.cfg` (if set), otherwise `GameTelemetryPassphrase` from `LIVE\user\client\*\Profiles\*\attributes.xml`
(newest first; CIG's StarDeck does it the same way). It finds the folder through the running `StarCitizen.exe`. If a
passphrase is rejected, it tries the next one (at most 3 unknown ones per round) and only tries a rejected one again
after 60 s or a restart of the game - the game briefly locks you out after several failed attempts. The one accepted
last always comes first. It is never logged and never sent to the tablet. After "Regenerate" in the game, the hub reads
the new one on the next attempt (after 10 s at the latest), as soon as the game has saved it.

**Check:** `python -m bridge.sctelemetry` shows status and values (the game has to be running),
`python -m bridge.sctelemetry --actions` the actions the game accepts.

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

### Ship manufacturer colors
Cockpit Live colors frames, headings, hologram and background like the manufacturer of the ship you sit in; on foot the
device's color scheme applies. Active buttons keep the device's accent, warning, danger and OK their fixed colors.
Frames and headings never show a state (Drake's orange is close to the warning color). The hologram still turns orange
or red when the hull is damaged; with Drake you notice this more from the flickering and the "Hull" bar.
Turn it off per device: Editor → **⚙ Settings → Devices → "Star Citizen: manufacturer colors"** (`"maker": false` in
`devices.json`). A browser without pairing (e.g. on the PC) always shows the manufacturer colors.

![All manufacturer colors in turn](bilder/en/herstellerfarben.gif)

<details><summary>All manufacturers individually (sample data, made-up ship, HUD/cyan color scheme)</summary>

| | | |
|---|---|---|
| ![Roberts Space Industries](bilder/en/hersteller/rsi.png) Roberts Space Industries | ![Drake Interplanetary](bilder/en/hersteller/drak.png) Drake Interplanetary | ![Aegis Dynamics](bilder/en/hersteller/aegs.png) Aegis Dynamics |
| ![Anvil Aerospace](bilder/en/hersteller/anvl.png) Anvil Aerospace | ![Origin Jumpworks](bilder/en/hersteller/orig.png) Origin Jumpworks | ![Crusader Industries](bilder/en/hersteller/crus.png) Crusader Industries |
| ![MISC](bilder/en/hersteller/misc.png) MISC | ![Argo Astronautics](bilder/en/hersteller/argo.png) Argo Astronautics | ![Banu](bilder/en/hersteller/banu.png) Banu |
| ![Consolidated Outland](bilder/en/hersteller/cnou.png) Consolidated Outland | ![Esperia](bilder/en/hersteller/espr.png) Esperia | ![Gatac Manufacture](bilder/en/hersteller/gama.png) Gatac Manufacture |
| ![Grey's Market](bilder/en/hersteller/grey.png) Grey's Market | ![Greycat Industrial](bilder/en/hersteller/grin.png) Greycat Industrial | ![Kruger Intergalactic](bilder/en/hersteller/krig.png) Kruger Intergalactic |
| ![Mirai](bilder/en/hersteller/mrai.png) Mirai | ![Tumbril](bilder/en/hersteller/tmbl.png) Tumbril | ![Vanduul](bilder/en/hersteller/vncl.png) Vanduul |
| ![Aopoa](bilder/en/hersteller/xnaa.png) Aopoa | | |

</details>

- **Source:** the HUD styles in the game (DataCore, `BuildingBlocks_Style.S_<code>_HUD`, the newest if there are several
  versions): base color (`Base`) and background (`Background`). The hub reads them with StarBreaker during setup and
  again after every game patch and stores them in `tools/sc/makers.json`; if that fails, the previous ones stay and the
  next attempt comes with the next hub start. They come from the game files and are not in the repo.
- **Without StarBreaker**, imitated fallback colors apply (`bridge/themes.py`, `MAKERS`: RSI, DRAK, AEGS, ANVL, ORIG,
  CRUS, MISC); unknown codes get the normal color scheme.
- **Technical:** `/lib/theme.css?maker=<code>` tints the surfaces of the device scheme at the same brightness (all
  contrasts stay, test `test_hersteller`) and additionally provides `--mk`. Manufacturer colors that are too dark are
  brightened.

`ev`: events since the last message (`spawn`, `dead`, `enter_seat`, `leave_seat`, `respawn`, `downed`).

Not in the telemetry (SDK 5.0.4): power distribution (levels per system), reactor output and consumption (only power
on/off per system group), the list of all contracts (only the tracked one), cargo and trade values, and position
coordinates. The panel shows no estimated values for these; check again with new SDK versions.

Checked in the game (5.0.205, Arena Commander, Constellation Mk V): 83 values, connection with the passphrase from the
profile. Notable: `me.temp` was 0 there (body temperature apparently not filled in Arena Commander).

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

Deliberately not changed (review 12860c3): values rounded to whole numbers stay floating-point numbers (`1234.0`) - the
same for JSON and the display. A NaN from the game becomes `null` in `shield.faces` instead of shortening the list, so
that the order front/back/left/right is correct.

Deliberately not changed (review 0f9de42): while a finger is down, Cockpit Live merges telemetry updates. A warning that
comes and goes during that time is missing from the fault log, and the time is that of the catch-up - in return no tap
can be lost; a finger expires after 3 s, the display never hangs longer. There is no test with a sample XML for
`--apply-game`; the output only counts entries actually written, and applying is checked by comparing with the backup.

Deliberately not changed (review ae3721e): with "including" the data list in the README only names the personal values
(location, contract, account balance, CrimeStat, body values); the full list is the key table above. On a status
change the log gives a short reason (kind of error), never values from the game.

**New game version:** the protos (`bridge/sctelemetry/proto/`) are copies from the official SDK
(github.com/cig-oss/starcitizen-sdk, as of SDK 5.0.4). Copy the new version in and run
`python scripts/gen_sc_proto.py` (needs `pip install grpcio-tools`). License: `proto/LICENSE` (Star Citizen Developer
Terms): free, non-commercial, for Star Citizen only; actions only on an explicit key press, never automatically from the
telemetry.

Deliberately not changed (review 65143f2): portrait always means the phone page, even with a tablet mounted upright - a
switch is only worth it once someone needs it. The phone layout was checked on the device (360 × 709 CSS pixels) with a
screenshot; nothing is cut off.
Deliberately not changed (review 31619da): the overlay "Quantum ready" still only checks the spool-up. Whether `qt.cal`
reliably reaches 1 in the game has not been observed yet; only align it after testing in the game.
