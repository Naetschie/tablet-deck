# Architecture

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](architecture.md)

The picture in the [README](../README.md) gives an overview. This page goes one level deeper: which processes run, which
ports they talk over and which file does what.

![Architecture in detail: the launcher app at the top, below it the channels with their ports, the hub with its modules and the other processes on the PC](bilder/en/architektur-detail.svg)

## Path of a key press

1. On touch, the page on the tablet sends `down` with the button and panel over `/ws`, and `up` on release.
2. The hub looks up the button in the panel and remembers its key until release, even if the panel is changed meanwhile.
3. Normal buttons are pressed for 80 ms, no matter how long the finger stays down. Buttons with `hold` are held as long as
   the finger.
4. Windows gets the press through `SendInput` as a scan code; the active window receives it as if from a keyboard.
5. If the connection drops, the view changes or the game ends, the hub releases everything that is held.

## Ports

Apart from 8767, Tablet Deck only opens ports on 127.0.0.1, so only for the PC itself. The tablet reaches them over the
cable (`adb reverse`). 2942 belongs to the game, 4242 to opentrack.

| Port | Service | Protection |
|---|---|---|
| 8765 | Hub: pages, `/ws`, `/ctl`, `/edit`, `/send` | pairing cookie, origin; editor and sending with their own key |
| 8766 | Web proxy for the tablet | public addresses only, ports 80 and 443 |
| 8767 | Hub on Wi-Fi (can be turned off) | TLS with its own certificate, pairing cookie |
| 8768 | Sensor helper | token |
| 8769 | Camera images for head tracking | one-time token, USB only |
| 2942 | Star Citizen telemetry (from the game) | passphrase of the game |
| 4242 (UDP) | opentrack | – |

On Wi-Fi the tablet goes straight to the internet for web and maps; the web proxy is not used then.

The pictures are generated in both languages by `python scripts/architecture.py`.
