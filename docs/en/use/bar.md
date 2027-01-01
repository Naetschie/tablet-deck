# Bar and tiles

![Tablet Deck at a glance (montage with sample data)](../../bilder/en/tablet-gesamt.png)

1. **Tiles:** what is shown on the right
2. **Small icons:** touchpad, sound, settings, camera
3. **Connection** to the PC
4. **Content** of the selected tile, here the Star Citizen panel

The bar with the tiles is on the left of the tablet (configurable in `launcher.json`, created from `launcher.example.json` on first start):

| Tile | What for |
|---|---|
| **Screen** | only with `install.ps1 -Spacedesk`: tablet as a second screen (spacedesk via USB) |
| **Web** | web pages in the tablet browser; pages can be sent from the PC to the tablet |
| **Panel** | panel of the running game |
| **Maps** | game maps (Map Genie first, where available), see [Maps](maps.md) |
| **PC stats** | CPU, GPU, memory, fans, FPS, see [PC stats](pc-stats.md) |

Below are small icons (long press shows the name):

| Icon | What for |
|---|---|
| **Touchpad** | mouse, text and keyboard shortcuts |
| **Speaker** | opens the [sound panel](touchpad-sound.md#sound-panel) |
| **Gear** | Android settings |
| **Camera** | head tracking on/off; only after setup with `-HeadTracking`, see [Head tracking with the tablet camera](../star-citizen/head-tracking.md) |
| **Half circle** | [brightness](touchpad-sound.md#brightness) of the tablet (not on phones) |

`"small": true` in `launcher.json` decides which tiles are small. The dot at the bottom shows the connection (**USB** or
**Wi-Fi**). When a known game is running, the tablet switches to the panel tile by itself (games and program names in `games.json`). Over Wi-Fi, games without
a button panel only do this as long as you don't [turn off the game view there](../setup/wifi.md).
