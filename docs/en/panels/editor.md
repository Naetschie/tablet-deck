# Edit panels

The editor runs in the browser on the PC: tray icon of the hub → **Open panel editor**.
It opens with [**Layout**](../games/layout.md), the tabs and fields of the game view. You build button pages of your own under **⚙ Settings** → **Edit button panels**:

![Panel editor](../../bilder/en/editor.png)

- **Top:** choose game and panel, new panel (**+ Panel**), title, save.
- **Bundled panels** (with a lock) are read-only: **Edit a copy** creates a copy of your own. Updates only change the
  original, your copy stays.
- **Left, building blocks:** button, multi-state switch, slider, page link, macro, area, label; click to insert.
- **Left, game actions:** all actions of the game with their key from your bindings, searchable; "in panel" shows what is
  already there.
- **Center, preview:** drag buttons, resize them with the handles, double-click a free cell = new button. Select several
  with a frame or Shift/Ctrl+click, then align and distribute them.
- **Right:** properties of the selected button (label, action, key, look, guard) or of the page (tab, grid).
  **Rearrange** arranges a page by its areas.
- Buttons marked yellow share a key combination. This is only a hint, saving still works.

Panels are saved in `profiles/<game>/<panel>.json`; the tablet applies changes immediately.

The **Macros** tab manages the [macros](../games/macros.md) of the **Panel** tile: name, game (or all) and steps. The **Layout** tab puts together the
[tabs and fields](../games/layout.md) of the same tile.

## Sharing your own panels

Your own panels are JSON files in `profiles/<game>/`. If you want to contribute one: rules and check in
[CONTRIBUTING.en.md](../../../CONTRIBUTING.en.md) (`python scripts/check_contrib.py <file>`).
