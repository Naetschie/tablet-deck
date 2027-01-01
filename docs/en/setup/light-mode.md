# Light mode for slow tablets

For tablets with weak graphics or little memory (e.g. 2 GB RAM and Mali graphics). Typical sign: the maps tile hangs on
demanding maps or Android reports "app isn't responding"; the app then shows the notice "The map slows down this
device" with a button to turn it on. Default is off.

What it changes (only on this device):
- Map pages see a pixel density of 1: at density 1.5 a 3D map only draws about 44 % of the pixels.
- The tile does not choose maps marked as heavy (e.g. the Ark Starmap) by itself; selecting them still works.
- While the map is open, hidden pages (panel, touchpad) are released, and the map itself when you leave it. In return
  they reload the next time they are opened.
- The hub's pages do without shadows and transitions.

Turn it on:
- during setup: `.\install.ps1 -Light` (or together with `-Companion`), for the connected device;
- later: Editor → **⚙ Settings** → Devices → tick "Light" (takes effect immediately);
- manually: `devices.json` → `"light": true` for the device, or in `config.json`
  `"tablet_lights": { "<serial number>": true }` (`devices.json` takes precedence).
