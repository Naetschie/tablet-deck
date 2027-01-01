# Cockpit Live

Cockpit Live is the bundled panel for Star Citizen. It shows the state from the game and picks the matching page by itself. [Setting it up](setup.md) takes two steps.

![Tour of the Cockpit Live pages (sample data)](../../bilder/en/rundgang.gif)

## Pages

The order of the tabs stays fixed; a tab chosen by hand applies until the game context changes ("Manual · back to …").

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
- **Industry:** `me.op` = `mining` or `salvage` (takes precedence over all other rules, not yet tested in the game); the
  tab without an active mode shows the selection. The telemetry does not provide values for rock or wreck.

Modes without a page of their own (scanning, refueling) leave the page as it is - scanning during combat stays on
Combat.

The last tab is the [map](map.md). In portrait, a phone shows [a page of its own](phone.md).

## Always visible

At the top is the tracked contract, below it the warning bar: the state in words, ten warning lamps and "Faults n" for
the fault log (warnings with a time). Short messages such as "Quantum ready" appear in the same bar; a critical warning
takes precedence. Without a connection or fresh data, it says so there and the old values are dimmed. On foot it shows
oxygen, radiation, breathable air and CrimeStat instead of the ship lamps.

The left column stays the same on all pages (`web/sc/column.js`): in the ship the name, shield ring per face, hull,
shield, decoys, noise and your own stats; on foot your own character, the last ship and "Hail ship".

Every page has an instrument strip (`web/sc/strip.js`), e.g. speed with boost reserve, altitude, heading
tape, climb rate and G-force. On the tablet, shield distribution is a square of four triangles: tapping a face boosts
it, the center does not accept a tap; next to it are "Balance" and the power of the shields. On the phone the cross
stays.

## Operating it

- Dangerous actions (emergency exit, eject, self-destruct, respawn) only trigger after holding for 1 s, and only if the
  finger is still on the button by then.
- Power for weapons, engines, shields and main: a tap turns it on, to turn it off hold for one second.
- Ships with only one shield face (`shield.faces` has one value, e.g. Cutlass Black) show a bubble shield without side
  buttons instead of shield distribution.
- **Gimbal target** (Combat and phone) switches unlocked weapons between gaze and cursor, **Center view** centers head
  tracking; both also work with Tobii and TrackIR ([Head tracking with the tablet camera](head-tracking.md)).
- The game does not report power levels and reactor output: power distribution has buttons and power lamps, but no
  bars.
- Your own Star Citizen panels: "Panels" switch at the top right (appears only if there are any).

## Values the hub works out

- **Earnings:** on foot, the left column shows how your balance has changed since the game (or the hub) started, after ten
  minutes also per hour. Spending counts too. The value is only kept in memory; it is not displayed on a phone.
- **Range:** next to the fuel you see how long the hydrogen lasts at the current consumption and for about how many jumps
  the quantum fuel is enough. The hub estimates both from your own consumption; without enough data nothing is shown
  (not displayed on a phone).

## Notes and warnings

- **Notes from the game log:** "Hangar ready", "In the hangar queue" and "Quantum destination obstructed" appear briefly in
  the warning bar (on a phone as an overlay). They are not part of the telemetry; the hub reads along in `Game.log` for this (read only) and passes
  on nothing else from it. Only with the game language set to English.
- **Joystick check:** if a joystick that is usually there is missing when the game starts, or the order has changed, the
  warning bar and the fault log say so (about 45 s after the start; on a phone only as a short message). This works for any device. The hub reads the beginning
  of `Game.log` for this and never writes to game files. New devices are added silently; "I no longer use it" removes a
  missing one. It does not see what is plugged in or out while the game is running.
