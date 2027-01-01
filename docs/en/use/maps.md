# Maps

![Maps tile with a S.T.A.L.K.E.R. 2 map from Map Genie](../../bilder/en/tablet-karten.png)

The **Maps** tile shows in-game maps from other providers. Choose game and map at the top left; reload and full screen are
at the top right (touching the map hides both). When a game is running, the tile jumps to its map.
When the map lies in the panel, **Reload** is at its bottom left: tap it if the map hangs or still shows the previous game.

## Choice of maps

- **Where the maps come from:** bundled games from `games.json`; for all other installed games (Steam, Epic, GOG …) the
  hub searches Map Genie in the background and offers every map directly, even if the game has a shorter name there (“Skyrim”).
- **Your own list:** in the editor under **Maps**, choose a game, add, rename and delete maps and sort them with ↑/↓ (the
  first one is shown first). **Search Map Genie** looks the game up again, **Show** opens a saved map on the tablet
  immediately, **Default** restores the bundled or found list. The list is saved in `maps.json` on the PC; `games.json`
  stays unchanged and may be overwritten by an update.
- **Heavy:** marks demanding 3D maps (e.g. the Ark Starmap). Devices in
  [light mode](../setup/light-mode.md) do not choose them by themselves.
- The maps tile does not load ads and tracking services.
- **Map Genie:** both sidebars start collapsed so that the map is not covered. The small arrows at the top left and right
  open them; they then stay open until the map reloads.

## The map follows the game

When you open the map in the game, the maps tile jumps to the same place on Map Genie and shows you as a dot, with your
viewing direction where the game provides it. Setup: `.\install.ps1 -MapFollow`.

- **Which games:** all with a flat map that is drawn the same way on Map Genie. Tested with Tainted Grail: The Fall of
  Avalon (recognition), Gothic 1 Remake (in the game), Enshrouded and Conan Exiles (on pictures from the game). Rotating and tilted 3D maps (Skyrim) and maps drawn differently are not recognized.
- **The first time**, the tablet reads the maps of the running game once (about 10 to 40 seconds per map; with more than
  eight maps only the ones you open; faintly drawn maps like the one of Enshrouded are then read once more in finer detail, which takes a few minutes). Keep the map open while it does; in the panel it fills the whole view for that time. To read a map again, for example after a
  major map update: delete the file of the game in the `mapfollow` folder on the PC and restart the hub.
- **A quick look is enough:** right after the key press the PC takes a short series of pictures and still evaluates them
  when the map is already closed again.
- **What is captured:** only the area of the game window (including overlays on top of it), only after you press the map key and only while the game is in front. The
  pictures stay in the memory of the PC and are discarded right away. Only the last pictures of each game that showed the map (three at most) stay there for **Show my marker** until the hub
  restarts; one of them is sent to the tablet only when you tap the button. In exclusive full screen they can be black;
  borderless window helps.

### Missing maps and your marker

- **Missing maps** are shown in the selection at the top left: "1 of 4 maps read". **Read missing maps now** catches up, even if the game is not
  running. The tablet also continues by itself once you have not opened the map in the game for a minute.
- **Map key and your character** are set in `mapfollow.json`: the default is **M**. For games without their own entry, the
  map jumps to the visible section, without a dot.
- **Show my marker** is below the map in the panel as long as the hub cannot find you on the map in the game (in games whose marker it already knows, only after two
  attempts). On the still picture, tap roughly on your marker first, then exactly on it in the enlarged view, check that the circle is in the right place, and tap **Yes**.
  It applies the next time you open the map in the game. If the hub finds you, but in the wrong place, show your marker again: with the crosshair at the
  bottom left of the map in the panel. On the PC it is in the map window as well, a click brings the [overview](pc-window.md) with the still picture to the front
  (without Edge: **Show my marker** below the entry there). Both appear once you have opened the
  map in the game. To make the hub forget all markers you have shown, delete `eigene.json` in the `mapfollow` folder on the PC and restart the hub.
