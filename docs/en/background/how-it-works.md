# How Tablet Deck works

![Architecture: tablet and PC are connected over USB or Wi-Fi, the hub presses keys in the game and reads it; to share with friends, the hub connects to your own co-op server](../../bilder/en/architektur.svg)

Blue is the path of a key press. The hub on the PC is the centre: the tablet only shows its pages. The co-op server joins in when you [share with friends](../coop/start.md), everything else works without it.

## What the hub does

The hub starts with Windows, by hand with `start.bat` or `python -m bridge`. It

- serves the tablet pages and accepts input via WebSocket (`/ws`, launcher control `/ctl`),
- sets up `adb reverse` for every connected tablet, keeps it awake, opens the launcher and sets the tablet's
  clock (when connecting and every hour),
- shows a tray icon (choose the mode on the tablet, reload pages, quit),
- switches the tablet mode automatically based on running programs (`auto_modes`).

Safety: connection lost → all held keys and mouse buttons are released. Only pages of the hub (origin check, CSP)
may send input.

## Path of a key press

1. On touch, the page on the tablet sends `down` with the button and panel over `/ws`, and `up` on release. Guarded buttons
   only send after holding or the second tap.
2. The hub looks up the button in the panel and remembers its key until release, even if the panel is changed meanwhile.
3. Normal buttons are pressed for 80 ms, no matter how long the finger stays down. Buttons with `hold` are held as long as
   the finger. If the game only reacts to long presses (`press_ms`), both are held at least that long.
4. Windows gets the press through `SendInput` as a scan code; the active window receives it as if from a keyboard.
5. If the connection drops, the hub releases everything this tablet holds. When the view changes it releases everything
   that is held, when the game ends the keys of the panels.

## Path of a shared chest

1. You open a chest in the game. The hub reads it from the screen, just as it does without a round.
2. If a round is turned on, the name contains a `#` and the whole chest was visible, the hub compares it with the state of the round. If it does not fit at all, the chest stays with you and the hub
   asks whether you are [in the shared world right now](../coop/play.md#when-you-play-in-a-different-world).
3. Otherwise heading, slots, amounts and new icons go to your co-op server, encrypted. It is always the hub that opens the connection.
4. The server knows nothing about the game: it stores the change, gives it a number and passes it on to all hubs that are in the round right now.
5. Their hubs check everything that arrives, match the icons with their own and keep the state separate from their own list. Then their tablets show it.
6. If a hub was away, it fetches everything since the last number when it reconnects, and sends what it read in the meantime.

## One level deeper

Which processes run, how they talk to each other and which file does what. The ports are listed one by one under [Ports and messages](../reference/ports.md).

![Architecture in detail: the launcher app at the top, below it the channels with their ports, the hub with its modules and the other processes on the PC](../../bilder/en/architektur-detail.svg)

The picture under [Run a co-op server](../coop/server.md) shows the co-op server from the inside. All pictures are generated in both languages by `python scripts/architecture.py`.
