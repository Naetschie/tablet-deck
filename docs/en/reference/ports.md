# Ports and messages

For everyone who sets up a firewall or works on the source code. For the overview see [How Tablet Deck works](../background/how-it-works.md).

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

**Co-op server:** for [Share with friends](../coop/start.md) and [Report a problem](../use/report-problem.md) the hub connects outward to your [co-op server](../coop/server.md). It listens on its
own machine on port 8770 behind a reverse proxy; no port is opened on the PC for this.

On Wi-Fi the tablet goes straight to the internet for web and maps; the web proxy is not used then.

## Window on the PC

**Window on the PC** (`/pc/`, `bridge/pcview.py`): the tray opens it with a key that works once and for one minute. The hub exchanges it for a cookie of
its own that is only valid on the PC itself and only for the device "gamingPC"; the pairing secret never reaches the browser. Browsers send a
cookie to every port of 127.0.0.1, so another service on this PC could use it for whatever the window can do: read and change the game view
(including deleting entries and capturing pictures of the game), assign games, change bookmarks and the web history, set callouts, read in maps and control the sound, but not press any game keys.
A new `secret.key` makes it invalid. From this device the hub only
accepts display, game choice, game view, map pictures and sound, never keys, macros, mouse or text.

The map window is controlled by the extension `extension-map/`. Edge loads it into a profile of its own when the window opens (`fenster/`, never in Git: your
Map Genie sign-in is stored there too). It only talks to the window on the PC, not to the hub, and may only access `127.0.0.1` and `mapgenie.io`. The map
script is the same as on the tablet (`mapfollow.js`).

## Messages of the sound panel

Messages (`/ws`, details in `bridge/pcinput.py`):
- Tablet → PC: `{"t":"app_volume","k":"1234","v":0.4}`, `{"t":"app_mute","k":"1234","on":true}`,
  `{"t":"output","id":"…"}` (`k` = PID as text or `"sys"`; only device IDs from the current list are valid)
- PC → tablet: `{"t":"mixer","sessions":[{"k","name","v","mute"}],"devices":[{"id","name"}],"default":"id"}`,
  about once a second, only on change; on connect right after `hello`. While a game is running, its process carries the
  name of the game, otherwise the program description of the exe applies.
