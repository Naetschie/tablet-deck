# Tablet Deck

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](README.de.md)

An Android tablet as an extension for your Windows PC, via USB or Wi-Fi: control panels (Star Citizen and others),
touchpad, media and volume, PC stats, maps and, if you like, a second screen (spacedesk) and head tracking with the tablet camera.
Developed on a Lenovo Tab M10 HD (TB-X505F, rooted, as home screen); other tablets and phones from Android 8 run
without root in [companion mode](docs/install.en.md#companion-mode-without-root).

The interface is available in **English (default) and German**: Editor → Settings → Language.
More languages can be added with one file, see [CONTRIBUTING.en.md](CONTRIBUTING.en.md#languages).

**Installation: [docs/install.en.md](docs/install.en.md)**

Guides: [user guide with pictures](docs/guide.en.md), [Star Citizen](docs/star-citizen.en.md),
[head tracking](docs/headtracking.en.md), [sensors](docs/sensors.en.md), [preparing the Lenovo](docs/tablet-setup.en.md),
[changelog](CHANGELOG.en.md).

![Tablet Deck: the bar on the left, the Star Citizen panel on the right (montage with sample data)](docs/bilder/en/tablet-gesamt.png)

| | |
|---|---|
| ![Web tile](docs/bilder/en/tablet-web.png) **Web** | ![Maps tile with a map from Map Genie](docs/bilder/en/tablet-karten.png) **Maps** (here: Map Genie) |
| ![PC stats](docs/bilder/en/tablet-pc-werte.png) **PC stats** | ![Panel for DayZ](docs/bilder/en/panel-dayz.png) **Panels for other games** (here: DayZ) |

While a game is running, the panel shows the map and what you kept for it: places, quests from the journal, pictures, notes,
a timer, macros and recipes, for survival games also the contents of your chests. Map, quests, recipes and chests
are only ever read from the screen. In supported games the map jumps to your position. Details in the [guide](docs/guide.en.md#pictures-notes-and-timer).
Overview, PC stats and sound are also available as a [window on the PC](docs/guide.en.md#window-on-the-pc), for example on a second screen.
Friends in the same world can [share their chests](docs/guide.en.md#11-sharing-with-friends) through a small server of their own (off by default).
If something does not work, [report a problem](docs/guide.en.md#10-reporting-a-problem) (off by default, you see what will be sent first).

![Game view: the map with your own position on the left, marks and quests on the right (made-up game)](docs/bilder/en/spiel-uebersicht.png)

| | |
|---|---|
| ![Recipes with available and missing material (made-up game)](docs/bilder/en/spiel-rezepte.png) **Recipes:** what you have and what is missing | ![Chests with a popup showing where a thing is (made-up game)](docs/bilder/en/spiel-kisten.png) **Chests:** what is in which chest |

For Star Citizen there is Cockpit Live with live data from the game:

![Tour of the Cockpit Live pages (sample data)](docs/bilder/en/rundgang.gif)

Cockpit Live takes on the colors of the ship manufacturer ([all manufacturers](docs/star-citizen.en.md#ship-manufacturer-colors)):

![Cockpit Live in the manufacturers' colors (sample data)](docs/bilder/en/herstellerfarben.gif)

How the parts work together (blue: the path of a key press). Over Wi-Fi, web and maps go straight to the internet:

![Architecture: the tablet sends key presses to the hub on the PC, which passes them to the game; live data and PC stats come back](docs/bilder/en/architektur.svg)

Processes, ports and modules in detail: [docs/architecture.en.md](docs/architecture.en.md)

## Installation
The easiest way: double-click **`einrichten.bat`** ("set up"). The guided setup asks for the language, explains every
step, checks the connection to the tablet and suggests the operating mode and light mode that suit the device.
`powershell -ExecutionPolicy Bypass -File .\install.ps1` sets up the PC and the (connected) tablet without questions:
Python (if missing), Python packages, adb, autostart, launcher (with `-Spacedesk` also the second screen). The launcher app
(`tablet-deck.apk`) is in the [releases](https://github.com/Naetschie/tablet-deck/releases); the script downloads
it if it is missing, or takes it from `-Apk <path>`. Details and troubleshooting:
[docs/install.en.md](docs/install.en.md).

Update: connect the tablet and double-click **`update.bat`** ([what it does](docs/install.en.md#update)).

Uninstall: double-click **`deinstallieren.bat`**, then delete the folder ([details](docs/install.en.md#uninstall)).

## Start
`start.bat` (or `python -m bridge`). The hub
- serves the tablet pages and accepts input via WebSocket (`/ws`, launcher control `/ctl`),
- sets up `adb reverse` for every connected tablet, keeps it awake, opens the launcher and sets the tablet's
  clock (when connecting and every hour),
- shows a tray icon (choose the mode on the tablet, reload pages, quit),
- switches the tablet mode automatically based on running programs (`auto_modes`).

Safety: connection lost → all held keys and mouse buttons are released. Only pages of the hub (origin check, CSP)
may send input.

## Configuration
`config.json`:

| Field | Meaning |
|---|---|
| `language` | language of editor, tablet and tray menu: `en` (default) or `de`; switch: Editor → Settings → Language |
| `host` / `port` | `127.0.0.1:8765` = USB only; Wi-Fi has its own access (`wlan`, see [docs/install.en.md](docs/install.en.md#wi-fi-without-cable)) |
| `output` | `keyboard` (panel keys via SendInput) |
| `tablet_autostart` | bring the launcher to the front when the tablet is connected |
| `tablet_mode` | `home` (default: the launcher is the home screen, root) or `companion` (normal app without root, `install.ps1 -Companion`; see [companion mode](docs/install.en.md#companion-mode-without-root)) |
| `tablet_lights` | light mode for slow tablets per serial number (`install.ps1 -Light` or Editor → Settings; see [light mode](docs/install.en.md#light-mode-slow-tablets)) |
| `tablet_theme` | color scheme for all devices without a choice of their own, e.g. `{"surface": "schwarz", "accent": "violett"}` (surfaces `standard`, `schwarz` = black, `kontrast` = high contrast, `hud`; accents `blau` = blue, `cyan`, `violett` = violet, `pink`, `weiss` = white; per device: Editor → Settings) |
| `tablet_timezone` | time zone for the tablet (e.g. `Europe/Berlin`) |
| `tray` | tray icon on/off |
| `auto_modes` / `auto_default` | e.g. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `headtracking` | fine-tuning of head tracking, see [docs/headtracking.en.md](docs/headtracking.en.md#fine-tuning) |
| `holo`, `star_citizen` | Star Citizen: holograms (storage, off) and setup, e.g. `{"starbreaker": "<path>"}` if it is not in `tools/`; see [docs/star-citizen.en.md](docs/star-citizen.en.md) |
| `tablet_rotation`, `spacedesk_usb`, `spacedesk_silence`, `audio_output`, `web`, `web_proxy_port`, `tablet_sleep_with_pc` | see [docs/install.en.md](docs/install.en.md#settings-configjson) |

`launcher.json`: tiles of the launcher. `web` with `path` (optionally `port` for another service on the PC, e.g. a
dashboard; the bridge forwards it via adb), `app` with a package name, `browser` for other web pages. `"start": true`
selects the tile at start, `"small": true` shows it only as an icon at the bottom of the bar next to the sound button
(in portrait only if space gets tight). Changes are applied live. The titles of the default tiles follow the language.

`games.json`: games with program names (`exe`, for detection), Steam AppID, order of the panels and map providers.
When a game is running, the panel tile shows the game view over USB and Wi-Fi (the three dots, **Open button panel**, lead to the key panels),
for Star Citizen, and over Wi-Fi if you turn the game view off there in the tray menu, the first button panel if there is one (switching by tab lasts until the next change of game);
`"game_panel": false` in config.json turns off the tile switch. Installed games without an entry (Steam, Epic, GOG
etc.) are looked up on Map Genie in the background and their maps are offered directly in the maps tile (result
cached for 30 days in `mapgenie_cache.json`). For this, the names of the installed games go to mapgenie.io (one
request per game and month).

Whether a game is a survival game (recipes and chests from the start), the hub finds out from the tags on Steam, once per game when it is first
shown or started (result in `gemerkt/spielarten.json`). **For this, the hub sends the game to Steam:** the Steam AppID if it is known, otherwise the name
of the game. To turn it off: Editor → Settings → **Kind of game**, or `"steam_kinds": false` in config.json; then only a built-in list of names counts.

`profiles/<game>/<panel>.json`: a panel (title, pages, buttons), reloaded live. `key` = key combination (e.g.
`"LALT+F"`), `mode: "hold-confirm"` only fires after holding for `holdMs`. Buttons without a key are dashed. An old
`layout.json` (early versions) is imported as `profiles/star-citizen/main.json` on first start; otherwise the bundled
panel **Cockpit Live** is the default for Star Citizen (see `docs/star-citizen.en.md`). Your own panels are never
translated; the examples in `profiles/` are labelled in German.

`panels/<game>/<name>.json`: **bundled** panels (in Git and in the zip, read-only). They appear with a lock in the
editor and on the tablet next to your own (`profiles/`), nothing is hidden; internally they are called
`<game>/std--<name>`. Editing is only possible via "Edit a copy" (saved as `<name>-eigen` in `profiles/`), so updates
never change anything of yours. If a game has panels of your own, your first one stays the default panel; a bundled one is
only the fallback. Buttons with `sc` get the real Star Citizen key binding when loading.

### Star Citizen telemetry (from Star Citizen 5.0)
The panel **Cockpit Live** shows the live state of the game (ship, shields, power, flight, quantum, pilot, tracked
contract). The hub reads it through the game's official local interface (`127.0.0.1:2942`, this PC only); it has to be
turned on in the game (`install.ps1 -StarCitizen` sets up the rest, details in `docs/star-citizen.en.md`).
- **Data:** only for display in the panel - including player name, location, tracked contract, balance (aUEC),
  CrimeStat and body values. The only recipient is your tablet (USB, or encrypted via Wi-Fi). The hub reads along
  while the game is running, even without an open panel. The values only live in the hub's memory; only the list of
  your joysticks is stored (to tell you when one is missing; plus the map data below), nothing leaves the PC and tablet. The system map is
  off by default; once you turn it on, the PC downloads places and distances from uexcorp.space
  (api.uexcorp.uk), keeps them and your last quantum jumps (ship type, distance, duration) locally, and sends nothing from the game. The log only contains
  changes of state, no values. The game's passphrase is never logged or sent to the tablet.
- **Actions:** the panel only triggers something when you tap - never automatically from telemetry. Normally that is a
  key press according to your bindings. If an action has no key (e.g. mining mode, doors), the hub triggers it through
  the same interface of the game; this only works from the bundled panel Cockpit Live.
- **Limits:** the game does not report power levels, ammunition, own missiles, cargo or coordinates.
- The connection uses files from RSI's Star Citizen SDK; they are subject to the Star Citizen Developer Terms (free of
  charge, non-commercial, for Star Citizen only), see `LICENSE-EXCEPTION.md`.
- Tablet Deck is an independent project and is not supported by Cloud Imperium Games or RSI.
- Questions, bugs and privacy: [GitHub issues](https://github.com/Naetschie/tablet-deck/issues). Please do not post
  passphrases, logs with home network data or other confidential information there.

### Head tracking with the tablet camera (optional)
`install.ps1 -HeadTracking`, then the camera button on the tablet: turn your head to look around in Star Citizen.
Images only go to your own PC via USB and are not stored. Details: [docs/headtracking.en.md](docs/headtracking.en.md).

## Sound: volume, mixer, playback
The small speaker button in the bar opens the page `/ton/` on top of the current view (no change of mode, held keys
stay; `SoundPane.java`, shared with the brightness slider `BrightPane.java`: `PopPane.java`). If you prefer a tile: in `launcher.json`
`{"id": "sound", "title": "Sound", "type": "web", "path": "/ton/"}`.
Below the main slider the page shows a slider with a mute button per app (apps with several audio sessions appear
once, system sounds as "System sounds") and the playback devices below; one tap switches the default output.
Messages (`/ws`, details in `bridge/pcinput.py`):
- Tablet → PC: `{"t":"app_volume","k":"1234","v":0.4}`, `{"t":"app_mute","k":"1234","on":true}`,
  `{"t":"output","id":"…"}` (`k` = PID as text or `"sys"`; only device IDs from the current list are valid)
- PC → tablet: `{"t":"mixer","sessions":[{"k","name","v","mute"}],"devices":[{"id","name"}],"default":"id"}`,
  about once a second, only on change; on connect right after `hello`. While a game is running, its process carries the
  name of the game, otherwise the program description of the exe applies.

## Tablet side
- Build and set up the launcher: `python android/build.py`, then `tablet\setup-launcher.ps1`
- Magisk modules: `tablet\install-module.ps1 tablet\<module>\module -Reboot`
  - `chargectl`: keep the battery between 45 and 55 %
  - `hardening`: factory test services off, firewall against incoming connections
  - `selinux-fix`: prepared SELinux rules (the tablet still runs permissive, see docs/tablet-setup.en.md)
- Tools (JDK, Android SDK, platform-tools, firmware) live in `tools/` and are not in Git.

## Tests
`python -m unittest discover -s tests -q`, plus `python tests/smoke_bridge.py` against a running hub (only sends
buttons without a key). Recreate the pictures of the docs: `python scripts/screenshots.py`.
`python scripts/pruefstand.py` records a game window and replays it through the recognition of quests, chests and map (local only).

## License
GNU General Public License v3.0, see `LICENSE`, with an additional permission for the Star Citizen telemetry
(`LICENSE-EXCEPTION.md`): `bridge/sctelemetry/proto/` and the code generated from it are subject to RSI's Star Citizen
Developer Terms, not the GPL. Third-party parts (icons, fonts, dependencies): `THIRD_PARTY.md`.
