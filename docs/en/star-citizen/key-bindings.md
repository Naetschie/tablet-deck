# Key bindings

Run `install.ps1 -StarCitizen` once (or answer the question in `einrichten.bat`), after that the hub keeps everything
up to date by itself:

| When | What |
|---|---|
| `install.ps1`, every later run too | download StarBreaker in the pinned version (SHA-256 checked), check the bindings |
| Hub start, game start, after the game ends | New game version? Then read the default bindings from the game again |
| Hub start, game start, after the game ends | New game version? Then also read the ship manufacturers' colors again |
| Binding changed in the game | Panels pick it up within seconds |
| After the game ends (only with `-BindKeys`) | Cockpit Live actions with no key at all get a free combination |

## Missing keys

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

## Where the bindings come from

- Default bindings: `Data.p4k → Data/Libs/Config/defaultProfile.xml`, stored under `tools/sc/`. The file comes from the
  game files and is therefore not in the repo.
- Your own changes: `<Star Citizen folder>\LIVE\user\client\0\Profiles\default\actionmaps.xml`
  (only `kb1_…` entries count). The folder is found through the game library; otherwise `--user <path>`.

## Pulse or hold

Many actions in SC are "tap": they only trigger on a short press (under about 0.25 s). Panel buttons therefore send a
**pulse of 80 ms** by default, no matter how long the finger stays down. Actions that the game expects to be held
(`activationMode` hold/smart_toggle among others, e.g. ping) get `"hold": true` from the script `scripts/sc_bindings.py`. Then the key is
pressed for as long as the finger is down. Horn is set to `hold` by hand.
The panel cannot reproduce bindings with a double tap (`multiTap="2"` or `double_tap`). The script reports them; please
bind such actions to a combination of your own.

Actions that the game only triggers after a hold time (`delayed_press`, e.g. autoland, self-destruct) are held by the
hub for as long as the default profile says (`pressTriggerThreshold` + 100 ms, from 0.5 s + 300 ms) - one tap on the
tablet is enough.

## Your own panels

Cockpit Live is the only bundled Star Citizen panel and deliberately contains little that is already on a HOTAS. The
panel buttons refer to the game action via the `sc` field. The key combination (`key`) is **derived from the game**:

```
python scripts/sc_bindings.py                                   # report (default: Cockpit Live)
python scripts/sc_bindings.py --layout profiles/star-citizen/x.json --write   # update your own panel
```

**Bundled panels** (`panels/star-citizen/*.json`) are not written by the script: when loading, the hub sets `key` (and
`hold`) of buttons with `sc` from the same source (default profile + your own `actionmaps.xml`) and reloads when one of
the files changes. Actions without a keyboard binding or unknown actions keep what is in the panel file. The script
remains for your own panels in `profiles/`.

### Bind missing keys for your own panel

For Cockpit Live the hub does this (see [Missing keys](#missing-keys)). For another panel, by hand, with the game closed:

```
python scripts/sc_bindings.py --apply-game --layout profiles/star-citizen/x.json
```

Every action without a **keyboard** key counts as missing, even if it is only on the mouse (`mouse1` …); the mouse
binding stays, the key is added.

Quantum jump deliberately has no panel button: you jump in quantum mode with the fire button on the HOTAS, the panel
only switches the mode.

To undo: copy the backup back (with the game closed) or delete the entries in the game.

## Known duplicate bindings

- `SPACE` (horn) is "thrust up" in the spaceship. The key only makes sense in the ground vehicle.
- `LALT+1..3` (mining modules) also pin targets in the combat context (`v_target_toggle_pin_index_*`).
- `F11` (contacts) also toggles cursor mode in the vehicle.
- `]` (decline) held = ignore notification (ruled out by the pulse).
- Digits `4`-`7` (target cycles): check in the game, they are also the `*_reset` of the same cycles.

## The numpad no longer controls shields

In SC 4.x the shield actions (`v_shield_raise_level_*`, `v_shield_reset_level`) **no longer** have a default keyboard
binding. Numpad 1-6 are now emotes (`emote_cs_*`). The earlier assumption "numpad 8/2/4/6/7/1/5 = shields" no longer
holds.
