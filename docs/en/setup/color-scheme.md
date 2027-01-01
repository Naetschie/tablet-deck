# Choose a color scheme

On the PC, in the editor under **⚙ Settings → Devices**, you choose the **surface** (Default, Black, High contrast, HUD)
and the **accent** (Blue, Cyan, Violet, Pink, White) for each device. It takes effect immediately: bar, panel, touchpad,
sound panel, start page and the bundled PC stats dashboard. Warning, danger and OK colors stay the same in every scheme;
your own dashboards keep their colors. In Star Citizen the colors of the ship manufacturer are added; the checkbox
"Star Citizen: manufacturer colors" turns that off per device. An open map shows the new colors after the next change of tile.

Per device in the editor (**⚙ Settings** → Devices) or manually in `devices.json`:
`"theme": { "surface": "schwarz", "accent": "violett" }`. Default for all: `"tablet_theme"` in `config.json` (values:
[Settings in `config.json`](../reference/config.md)). An older launcher app only colors the pages, not the bar. Restart the hub after
manual changes.
