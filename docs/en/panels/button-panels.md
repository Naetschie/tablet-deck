# Use button panels

![Star Citizen panel Cockpit Live, Combat page (sample data)](../../bilder/en/panel-kampf.png)

- At the top is the game (tap the name = another game), next to it the panels of the game (if
  there are several) and below that the pages as tabs.
- Every button shows its function. A tap sends the **real key** from your bindings in the game to the PC; the game
  cannot tell it from the keyboard. The key combination is shown in the editor; on the tablet it only appears below the
  buttons if you want it: panel tile in `launcher.json` with `"path": "/?keys=1"` (remembered, `?keys=0` = off).
- **Areas** (Power, Systems, Weapons …) group buttons that belong together.
- Arrow buttons (▲ ▼ ◀ ▶) are pairs for more/less or forward/back.
- **Striped buttons** are guarded (e.g. self-destruct) and only fire after holding or a double tap.
- **Shields** in the Star Citizen panel: tap the side of the ship that should get more shield, "Balance" = evenly.
  Power buttons switch on with a tap and off by holding for 1 second.
- Dashed buttons have no key binding in the game; you can add the missing keys there.

## Star Citizen

In Cockpit Live, the page changes by itself with what you are doing in the game. The hologram in the
pictures is an invented ship; in use you see your own.

| | |
|---|---|
| ![Flight](../../bilder/en/panel-flug.png) **Flight** | ![Takeoff & landing](../../bilder/en/panel-start.png) **Takeoff & landing** |
| ![Industry](../../bilder/en/panel-industrie.png) **Industry** | ![On foot](../../bilder/en/panel-fuss.png) **On foot** |

In portrait on a phone, Cockpit Live shows a page of its own, meant to sit next to the HOTAS:

<img src="../../bilder/en/panel-handy.png" alt="Cockpit Live on a phone" width="280">

## Other games

Panels are not just for Star Citizen. For any game you can
[build one yourself](editor.md) or [generate one automatically](generate.md).
Examples in the normal color scheme (the panels in `profiles/` are labelled in German; translated here for the pictures):

| | |
|---|---|
| ![DayZ, Combat page](../../bilder/en/panel-dayz.png) **DayZ**, combat | ![DayZ, Vehicle & menus page](../../bilder/en/panel-dayz-fahrzeug.png) **DayZ**, vehicle & menus |
| ![S.T.A.L.K.E.R. 2](../../bilder/en/panel-stalker2.png) **S.T.A.L.K.E.R. 2** | |

Some games only register a key after a minimum hold time (e.g. autoland in Star Citizen); the panel then holds it long
enough by itself. More about the Star Citizen bindings: [Cockpit Live](../star-citizen/cockpit-live.md).
