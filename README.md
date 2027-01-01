# Tablet Deck

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](README.de.md)

An Android tablet as an extension for your Windows PC, via USB or Wi-Fi: control panels (Star Citizen and others),
touchpad, media and volume, PC stats, maps and, if you like, a second screen (spacedesk) and head tracking with the tablet camera.
Developed on a Lenovo Tab M10 HD (TB-X505F, rooted, as home screen); other tablets and phones from Android 8 run
without root in [companion mode](docs/en/setup/companion.md).

**[Documentation](https://naetschie.github.io/tablet-deck/)** · [Install](docs/en/start/install.md) · [First steps](docs/en/start/first-steps.md) · [Troubleshooting](docs/en/setup/troubleshooting.md) · [Changelog](CHANGELOG.en.md)

![Tablet Deck: the bar on the left, the Star Citizen panel on the right (montage with sample data)](docs/bilder/en/tablet-gesamt.png)

## Install

1. Turn on USB debugging on the tablet and connect it to the PC.
2. Put the folder that contains `install.bat` in your user folder, e.g. `C:\Users\<name>\TabletDeck`.
3. Double-click **`install.bat`**, do not run it as administrator. The guided setup asks for the language, explains every step and checks the connection.

Requirements, switches and other ways: [Install](docs/en/start/install.md). To update, double-click **`update.bat`**, to uninstall **`uninstall.bat`**.
The interface is available in English (default) and German; more languages can be added with one file, see [CONTRIBUTING.en.md](CONTRIBUTING.en.md#languages).

## What it can do

| | |
|---|---|
| ![Game view: the map with your own position on the left, marks and quests on the right (made-up game)](docs/bilder/en/spiel-uebersicht.png) **[Game view](docs/en/games/game-view.md):** map, [quests](docs/en/games/quests.md), pictures, notes and timer next to the game | ![Maps tile with a map from Map Genie](docs/bilder/en/tablet-karten.png) **[Maps](docs/en/use/maps.md):** in supported games the map jumps to your position |
| ![Recipes with available and missing material (made-up game)](docs/bilder/en/spiel-rezepte.png) **[Recipes](docs/en/games/recipes.md):** what you have and what is missing | ![Chests with a popup showing where a thing is (made-up game)](docs/bilder/en/spiel-kisten.png) **[Chests](docs/en/games/chests.md):** what is in which chest, also [shared with friends](docs/en/coop/start.md) |
| ![PC stats](docs/bilder/en/tablet-pc-werte.png) **[PC stats](docs/en/use/pc-stats.md):** load, temperatures, fans, FPS | ![Panel for DayZ](docs/bilder/en/panel-dayz.png) **[Button panels](docs/en/panels/button-panels.md):** build your own or [generate them](docs/en/panels/generate.md) |

Without a tablet, overview, PC stats and sound also run as a [window on the PC](docs/en/use/pc-window.md).

### Star Citizen

[Cockpit Live](docs/en/star-citizen/cockpit-live.md) shows the live state of your ship through the game's official local interface. It only triggers something when you tap.

![Tour of the Cockpit Live pages (sample data)](docs/bilder/en/rundgang.gif)

- **Data:** only for display in the panel - including player name, location, tracked contract, balance (aUEC),
  CrimeStat and body values. The only recipient is your tablet (USB, or encrypted via Wi-Fi). The hub reads along
  while the game is running, even without an open panel. The values only live in the hub's memory; only the list of
  your joysticks is stored (to tell you when one is missing; plus the map data), nothing leaves the PC and tablet. The system map is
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

## Privacy and safety

- Map, quests, recipes and chests are only ever read from the screen. The hub changes nothing in the game's memory.
- What goes to the internet, and when, is listed under [What Tablet Deck reads and sends](docs/en/background/privacy.md).
- If the connection drops, all held keys and mouse buttons are released. Only pages of the hub may send input.
- Questions, bugs and privacy: [GitHub issues](https://github.com/Naetschie/tablet-deck/issues). Please do not post passphrases, logs with home network data
  or other confidential information there.

## How it works

Blue is the path of a key press. Over Wi-Fi, web and maps go straight to the internet.

![Architecture: tablet and PC are connected over USB or Wi-Fi, the hub presses keys in the game and reads it; to share with friends, the hub connects to your own co-op server](docs/bilder/en/architektur.svg)

More: [processes, ports and modules](docs/en/background/how-it-works.md), [settings](docs/en/reference/config.md), [files](docs/en/reference/files.md),
[build it yourself](docs/en/background/development.md), [contribute](CONTRIBUTING.en.md).

## License
GNU General Public License v3.0, see `LICENSE`, with an additional permission for the Star Citizen telemetry
(`LICENSE-EXCEPTION.md`): `bridge/sctelemetry/proto/` and the code generated from it are subject to RSI's Star Citizen
Developer Terms, not the GPL. Third-party parts (icons, fonts, dependencies): `THIRD_PARTY.md`.
