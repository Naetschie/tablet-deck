# Dashboards

File `<name>.json` (name: 1 to 40 characters from lowercase letters, digits, `_`, `-`; `default` and Windows device
names like `con` are reserved). The hub checks it on load (`bridge/dashboard.py`); a faulty file does not appear in
the list and is logged.

**Bundled and custom:** The bundled dashboards (`dashboards/deck.json`, `dashboards/mobro.json`) belong to the
project, are delivered with every update and are read-only in the editor. "Edit" creates a custom copy in
`dashboards/eigene/` (name picked automatically: `deck-eigen`, `deck-eigen-2`, …). Custom dashboards are not in Git
and not in the sharing package; updates never overwrite them. A custom name must not be the same as a bundled one.
Deleted custom dashboards end up in `dashboards/eigene/.papierkorb/` (the folder name means "trash"; restorable: copy
the file back).

**Default:** The "PC stats" tile (`/stats/` without `?d=`) shows the dashboard `stats_dashboard` from `config.json`
(set by the editor, takes effect without restarting the hub). If the setting or the dashboard is missing (deleted),
`deck` applies; "back to default" removes the setting.

**Editor channel `/edit`** (after the token login; on errors the replies are `{"t":"error","req":…,"msg":…}`):
`dash_list` → `{"t":"dash_list","dashboards":[{name,title,origin}],"default":name}`;
`dash_get {name}` → `{"t":"dash_get",name,origin,dashboard}`; `dash_save {name,dashboard}` (custom ones only, checked,
atomic) → `dash_saved`; `dash_create {from?,title?}` (empty 1152×800 or a copy) → `dash_created` with `name`,
`dashboard` and the list; `dash_rename {name,to}` → `dash_renamed`; `dash_delete {name}` → `dash_deleted`;
`dash_default {name}` (`name` empty/`null` = back to `deck`) → `dash_default`; `dash_schema` → `{"t":"dash_schema",
"schema":…}` with widget types, fields, types, limits, allowed values and required fields (the same source as the
check, `dashboard.schema()`); `dash_sensors` → `{"t":"dash_sensors","sensors":[{id,name,unit,value}],"sources":…}`
with the current values. The replies to create, rename, delete and default contain `dashboards` and `default`.

```json
{"title": "…", "width": 1382, "height": 794, "background": "#323232", "widgets": [ {…}, … ]}
```

`width`/`height` are the canvas in arbitrary units (100 to 10000). The page scales it to the available area (aspect
ratio stays, `meet`). All widget dimensions are in these units. Widgets are drawn in list order (the last one is in
front). Required for each widget: `type`, `x`, `y`, `w`, `h`; optional `group` (group name for the editor,
`[a-z0-9_-]{1,20}`, no effect on the display); for `value`, `gauge`, `bar`, `line` also `sensor` ([ID of the
sensor](sensors.md#ids)), for `text` `text`.

| `type` | Shows | Further fields |
|---|---|---|
| `value` | label and value with unit (`–` if the value is missing) | `label`, `label_color`, `unit`, `scale`, `decimals`, `gap` (distance label–value), `size`, `color`, `font`, `weight`, `small_unit` (small unit, fixed weight 500 - `weight` then only applies to the number), `align` (without `label`: `start`/`center`/`end`) |
| `gauge` | pointer arc (240°) | `min`, `max`, `color`, `track`, `thickness`, `zones`, `ring` (`false`: without outer ring, the arc takes the color of the zone) |
| `bar` | bar from the left | `min`, `max`, `color`, `track`, `radius` |
| `line` | history of the last `seconds` (default 60) with high/low value on the left | `seconds`, `min`/`max` (otherwise automatic), `color`, `area` (fill color under the line), `axis` (`false`: without axis values), `label_color`, `size`, `thickness`, `unit`, `decimals` |
| `text` | fixed text | `text`, `color`, `size`, `font`, `weight`, `align` |
| `clock` | time of day | `format` (default `HH:mm:ss`), `color`, `size`, `font`, `align` (default `center`) |
| `date` | date | `format` (default `DD-MM-YYYY`), otherwise like `clock` |
| `rect` | rectangle (card) | `fill`, `stroke`, `stroke_width`, `radius` |
| `hline` | horizontal line (centered in `h`) | `color`, `thickness` |
| `cores` | grid of all available `cpu.clock.<n>`: label (`P0`, `E8`, `C0`), clock, bar - as many cells as the hub reports. Without `sensor` | `columns` (default 6; more for many cores, at most 16), `row_h` (52), `gap` (10), `size` (15), `label_size` (12), `scale`, `decimals`, `unit` (default empty), `min`/`max` of the bars (0 / 5500), `color` (bar), `color_e` (bar of the E-cores), `track`, `label_color`, `text_color`, `weight` |
| `fans` | list of all available `fan.*` with name (from the helper) and speed, separator line between the rows. Without `sensor` | `row_h` (48; if they do not all fit in `h`, the rows move closer together), `size` (18), `label_size` (13), `unit` (`U/min`, "rpm" in the English interface), `decimals`, `color`, `label_color`, `separator`, `weight` |

- **Displayed value:** `value × scale` (default 1), `decimals` decimal places (if not given: 0 from 100 up, otherwise
  1), unit `unit`, otherwise that of the sensor. The hub's values are already in MHz, MB, KB/s etc.
- **Limits** of `gauge`/`bar`: `min`/`max` of the widget, otherwise `min`/`max` of the sensor (`meta`), otherwise 0 to
  100.
- **`zones`** (gauge): `[{"from": 0.75, "color": "#ff9a00"}]` - from this fraction of the scale on, the thin outer
  ring changes color; if not given it stays in `color`.
- **Colors:** `#rgb`, `#rrggbb`, `#rrggbbaa`, `rgb(…)`/`rgba(…)`, `none`, `transparent`.
- **`font`:** `sans` (default), `mono`, `head` (fonts from `web/lib`). **`size`** is the font height.
- **Time `format`:** placeholders `YYYY`, `MM`, `DD`, `HH`, `mm`, `ss` (month `MM`, minute `mm`).
- Values that are missing or have not been updated for more than 4 s appear as `–`. `cores` and `fans` only show what
  the hub currently reports; without values they stay empty.

## Dashboard “deck”

`dashboards/deck.json` (default) is the project's own design in the style of Tablet Deck: cards for CPU, GPU, FPS,
memory/network and mainboard, canvas 1152×800 (tablet without the bar). Core clocks (`cores`) and fans (`fans`) adapt
to the PC; the grid does not show more than 32 cores. Generated with `python scripts/make_deck_dashboard.py` - make
changes to the layout there and generate it again.

## Importing a MoBro dashboard

`python scripts/mobro_import.py [Dashboard.json] [--info …metric-information.json] [--out dashboards/mobro.json]`
converts a dashboard from the MoBro data folder (`%APPDATA%\mobro-data\dashboards\<uuid>.json`). The MoBro IDs are
opaque; the label and type of each metric are given in the file `dashboards-metadata/<uuid>.metric-information.json`
(it sits next to the dashboards folder and is found automatically). The mapping (label, type) → sensor ID is the table
`METRICS` in the script. What is not in there is reported and not imported, and neither are images. Read off the MoBro
screenshot and therefore estimated: zones and colors of the gauges.
