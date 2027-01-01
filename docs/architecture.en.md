# Architecture

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](architecture.md)

The picture in the [README](../README.md) gives an overview. This page goes one level deeper: which processes run, which
ports they talk over and which file does what.

![Architecture in detail: the launcher app at the top, below it the channels with their ports, the hub with its modules and the other processes on the PC](bilder/en/architektur-detail.svg)

## Path of a key press

1. On touch, the page on the tablet sends `down` with the button and panel over `/ws`, and `up` on release. Guarded buttons
   only send after holding or the second tap.
2. The hub looks up the button in the panel and remembers its key until release, even if the panel is changed meanwhile.
3. Normal buttons are pressed for 80 ms, no matter how long the finger stays down. Buttons with `hold` are held as long as
   the finger. If the game only reacts to long presses (`press_ms`), both are held at least that long.
4. Windows gets the press through `SendInput` as a scan code; the active window receives it as if from a keyboard.
5. If the connection drops, the hub releases everything this tablet holds. When the view changes it releases everything
   that is held, when the game ends the keys of the panels.

## What the hub reads from the screen

Except for Star Citizen there is no interface to the game. The hub therefore reads from the screen. By itself it only captures
the window of the game, and only while it is in front. After a tap on the tablet it brings the game to the front for this; if no known game
is running, it takes the window in front. It does not read the memory of the game and changes nothing in it.

| What | When | How |
|---|---|---|
| Map position | when you press the map key | image comparison (OpenCV) with the Map Genie map read earlier |
| Chests (needs OpenCV) | by itself, for survival games | grid, icons and amounts in the image, names through text recognition |
| Quests, recipes, kept pictures | after a tap on the tablet | Windows text recognition, without internet |

Images taken for reading are discarded afterwards. What stays in the `gemerkt` folder are the texts and lists, the pictures you keep
yourself and the icons of the things. Everything reaches the tablet over USB or Wi-Fi, over Wi-Fi encrypted and only on paired tablets. You can turn that off at the PC; then only the position goes over Wi-Fi. Something only goes to the
internet when you ask the AI (hints, places): then the name of the game, the text of the quest or
the materials of the recipe and the categories of the map, never an image. Separately, the hub asks Steam once per game for its tags
(`bridge/steamkind.py`, can be turned off): with the AppID, or with the name of the game if there is none. **Report a problem** (`bridge/report.py`, off by default)
sends logs, details about the PC, the list of chests, your own text and, if you want, a picture to the co-op server, but only after a preview and a tap on **Send**.
The exception is **Send crashes automatically** (a switch of its own, off by default): after a crash, the cleaned logs and the details about the PC go there without asking, without a picture or the
list of chests, at most once a day. **Share with friends** (`bridge/koop.py`, `bridge/share.py`,
off by default) sends the heading and contents of the shared chests and the icons and names of the things in them there, also places on the map with their note if you share them, and your backpack
as long as you show it (off by default). The hub keeps the state of a round separately in `gemerkt/<game>/runde/`, your own list stays as it is.

## Ports

Apart from 8767, Tablet Deck only opens ports on 127.0.0.1, so only for the PC itself. Over the
cable (`adb reverse`) the tablet reaches 8765, 8766 and 8769 of these, plus the ports of your own tiles
(`launcher.json`), but not the sensor helper. 2942 belongs to the game, 4242 to opentrack. If 8765 or 8766 is in use
on the PC, `install.ps1` enters other ports in `config.json` (`bridge/portcheck.py`); on the tablet they stay the same, `adb reverse` redirects.

| Port | Service | Protection |
|---|---|---|
| 8765 | Hub: pages, `/ws`, `/ctl`, `/edit`, `/send`, `/pc/` | `/ws`, `/ctl`: pairing cookie and origin; `/edit`, `/send`: their own key; reading pages and panels: open on the PC and over the cable |
| 8766 | Web proxy for the tablet | public addresses only, ports 80 and 443 |
| 8767 | Hub on Wi-Fi (can be turned off) | TLS with its own certificate; data and keys only with the pairing cookie |
| 8768 | Sensor helper | token |
| 8769 | Camera images for head tracking | token per camera start, USB only |
| 2942 | Star Citizen telemetry (from the game) | passphrase of the game |
| 4242 (UDP) | opentrack | none by Tablet Deck |

On Wi-Fi the tablet goes straight to the internet for web and maps; the web proxy is not used then.

**Window on the PC** (`/pc/`, `bridge/pcview.py`): the tray opens it with a key that works once and for one minute. The hub exchanges it for a cookie of
its own that is only valid on the PC itself and only for the device "gamingPC"; the pairing secret never reaches the browser. Browsers send a
cookie to every port of 127.0.0.1, so another service on this PC could use it for whatever the window can do: read and change the game view
(including deleting entries and capturing pictures of the game), assign games, change bookmarks and the web history, set callouts, read in maps and control the sound, but not press any game keys.
A new `secret.key` makes it invalid. From this device the hub only
accepts display, game choice, game view, map pictures and sound, never keys, macros, mouse or text.

The map window is controlled by the extension `extension-map/`. Edge loads it into a profile of its own when the window opens (`fenster/`, never in Git: your
Map Genie sign-in is stored there too). It only talks to the window on the PC, not to the hub, and may only access `127.0.0.1` and `mapgenie.io`. The map
script is the same as on the tablet (`mapfollow.js`).

The pictures are generated in both languages by `python scripts/architecture.py`.
