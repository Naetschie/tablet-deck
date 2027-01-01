# Touchpad, sound and brightness

![Touchpad](../../bilder/en/tablet-touchpad.png)

- **Surface:** 1 finger moves, tap = click; 2-finger tap = right click, drag = scroll; 3 fingers = middle click;
  double tap and hold = drag. The hints disappear after the first touch.
- **Text field:** types text on the PC; below it are common shortcuts and arrow keys.

## Sound panel

![Sound panel on top of the game panel](../../bilder/en/tablet-ton.png)

The **speaker** at the bottom of the bar opens the sound panel on top of the current view (panel, map, web …). Tap it
again or tap outside to close it; that tap triggers nothing, and held keys stay held. Otherwise it closes by itself
6 seconds after the last touch; with the device list open it stays. The button is not available in the full-screen map
and on top of other apps (spacedesk).

- **Volume** of the PC and **mixer** per program, each with a mute button. If the PC is muted, the speaker in the bar is
  crossed out in red.
- **Output:** choose the playback device.
- **Playback:** quieter / previous / play or pause / next / louder.

Apps with several audio sessions appear once in the mixer, system sounds as "System sounds". If you prefer a tile, add it to
[`launcher.json`](../reference/files.md):

```json
{"id": "sound", "title": "Sound", "type": "web", "path": "/ton/"}
```

## Brightness

The **half circle** at the bottom of the bar opens a slider for the brightness of the tablet, even without a connection to
the PC. It closes by itself 3 seconds after the last touch, otherwise like the sound panel. At the far left the screen
stays dimly lit. The slider turns off automatic brightness. In companion mode it only applies while Tablet Deck is in
front; the settings of the device (including automatic brightness) stay unchanged.
