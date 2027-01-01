# Set up Star Citizen

Cockpit Live shows the real state of your ship and presses your own keys. This takes two steps: one on the PC and one in the game.

## On the PC

```powershell
.\install.ps1 -StarCitizen
```

Or answer the Star Citizen questions in `einrichten.bat` with yes. The script reads your [key bindings](key-bindings.md) from the game and sets up the [holograms](extras.md#hologram). Add the switch `-BindKeys` and the hub also binds [missing keys in the game](key-bindings.md#missing-keys).

## In the game

Options → *Comms, FOIP, VR & Head Tracking* → **Game Telemetry: Yes** and
**Game Telemetry Actions: Yes** (for keys that the game only accepts through the interface, e.g. doors and mining
mode). `install.ps1 -StarCitizen` and `-Check` tell you what is still missing.
*Game Telemetry Debug Info: Yes* provides the `dbg.*` values (FPS, ping, shard).
Alternatively in `<Star Citizen folder>\LIVE\user.cfg`: `server.game.telemetry.enabled = 1`.

## Check

`python -m bridge.sctelemetry` shows status and values (the game has to be running),
`python -m bridge.sctelemetry --actions` the actions the game accepts.

If the top of the tablet says "1 key missing", see [Key bindings](key-bindings.md).

## Repeat on another PC

`einrichten.bat`, answer "Set up Star Citizen?", "Bind missing keys automatically?"
and "Use the HUD look?" each with yes (or `install.ps1 -StarCitizen -BindKeys -Hud`), then the two telemetry switches in
the game ([above](#in-the-game)). Only these stay manual: in the game, put VoIP on a single key
with "Hold", and for the phone the [start panel](phone.md). The hub generates holograms per ship the first time you board,
from your own game installation.

## Start with your own panel

Your own Star Citizen panels come before Cockpit Live; if a device should start with it anyway:
`"panel": "star-citizen/std--live"` in `devices.json`.
