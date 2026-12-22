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

## Ports

Apart from 8767, Tablet Deck only opens ports on 127.0.0.1, so only for the PC itself. Over the
cable (`adb reverse`) the tablet reaches 8765, 8766 and 8769 of these, plus the ports of your own tiles
(`launcher.json`), but not the sensor helper. 2942 belongs to the game, 4242 to opentrack.

| Port | Service | Protection |
|---|---|---|
| 8765 | Hub: pages, `/ws`, `/ctl`, `/edit`, `/send` | `/ws`, `/ctl`: pairing cookie and origin; `/edit`, `/send`: their own key; reading pages and panels: open on the PC and over the cable |
| 8766 | Web proxy for the tablet | public addresses only, ports 80 and 443 |
| 8767 | Hub on Wi-Fi (can be turned off) | TLS with its own certificate; data and keys only with the pairing cookie |
| 8768 | Sensor helper | token |
| 8769 | Camera images for head tracking | token per camera start, USB only |
| 2942 | Star Citizen telemetry (from the game) | passphrase of the game |
| 4242 (UDP) | opentrack | none by Tablet Deck |

On Wi-Fi the tablet goes straight to the internet for web and maps; the web proxy is not used then.

The pictures are generated in both languages by `python scripts/architecture.py`.
