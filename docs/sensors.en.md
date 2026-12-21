# Sensor helper (PC stats)

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](sensors.md)

Its own process next to the hub. It collects readings from free sources (no HWiNFO, no MoBro) and makes them available
to the hub locally. The hub itself stays without admin rights.

```
python -m bridge.sensors            # server on 127.0.0.1:8768
python -m bridge.sensors --list     # list all raw sensors and exit
```

Packages: `pip install nvidia-ml-py HardwareMonitor` (psutil is already there). If one is missing, the rest keeps
running.

**In everyday use** the helper does not run from the project folder but as the scheduled task "Tablet Deck Sensors"
with admin rights from `%ProgramFiles%\TabletDeck\sensors` (set up by `install.ps1`; reasons and structure in
[install.en.md](install.en.md#sensor-helper-pc-stats-with-admin-rights)):
```
pythonw.exe -I run.py --data <project folder>      # run.py adds --installed --presentmon … --log …
```
`--installed` only reads the project folder (config.json, sensors.json, token), takes PresentMon only from
`--presentmon` and aborts without `secrets/sensors.key`. After changes to `bridge/sensors`, renew the copy with
`install.ps1` (`install.ps1 -Check` reports "outdated").

## Sources

| Source | Values | Needs |
|---|---|---|
| `psutil` | CPU load, RAM, network | nothing |
| `nvml` | NVIDIA card: temperature, clocks, fans, power, VRAM, load, PCIe | NVIDIA driver |
| `lhm` | LibreHardwareMonitor (pip package `HardwareMonitor`): core clocks, CPU temperatures and power, mainboard fans and voltages, more GPU values | **admin** and the PawnIO driver |
| `presentmon` | FPS (displayed) and frame time of the game | `PresentMon.exe`; **admin** or the group "Performance Log Users" |

Without admin rights `lhm` reports "kein Admin" (no admin) and only delivers what LHM can read anyway (GPU values, CPU
load per core). Core clocks, CPU temperatures, CPU power and all mainboard sensors are then missing. An error in a
source is logged once (`sensors.log`) and reported under `sources`; the other sources keep running.

**PresentMon** is downloaded by `install-sensors.ps1` (console version 2.6.0, checksum and signature checked). To start
by hand: put `PresentMon-<version>-x64.exe` from <https://github.com/GameTechDev/PresentMon/releases> at
`tools/presentmon/PresentMon.exe` or enter the path in `config.json` under `presentmon_exe` (does not apply in admin
operation). If the file is missing, the source says "nicht installiert" (not installed).
PresentMon is only started once the hub sets a target (`POST /target`).

## Interface

`127.0.0.1` only, port from `config.json` (`sensors_port`, default 8768). Every request needs the header
`Authorization: Bearer <token>`. The token is in `secrets/sensors.key` and is created on first start (to create a new
one: delete the file and restart the helper). Without or with a wrong token: 401.

- `GET /values` → `{"time": …, "values": [{"id", "name", "value", "unit", "min", "max"}, …], "sources": {"psutil": "ok", "lhm": "kein Admin", …}}`.
  Sampling happens roughly every second in the background; the request returns the latest state. IDs without a current
  value are missing from the list. `min`/`max` are scale limits for the display (or `null`), not measured values.
- `POST /target` with `{"pid": 1234}` or `{"exe": "Spiel.exe"}` sets the game for PresentMon, `{}` clears it.
  With `pid`, PresentMon ends with the game; with `exe`, it waits for the process.

## IDs

| ID | Source | Unit |
|---|---|---|
| `cpu.load` | psutil | % |
| `ram.used`, `ram.total` | psutil | MB |
| `net.down`, `net.up` | psutil | KB/s |
| `net.total_down`, `net.total_up` | psutil (since system start) | MB |
| `gpu.temp`, `gpu.load`, `gpu.load.memctl` | nvml, otherwise lhm | °C, % |
| `gpu.clock.core`, `gpu.clock.mem` | nvml, otherwise lhm | MHz |
| `gpu.fan1`, `gpu.fan2` / `gpu.fan1.pct`, `gpu.fan2.pct` | nvml, otherwise lhm | RPM / % |
| `gpu.power` | nvml, otherwise lhm | W |
| `gpu.vram.used`, `gpu.vram.total` | nvml, otherwise lhm | MB |
| `gpu.pcie.rx`, `gpu.pcie.tx` | nvml, otherwise lhm | KB/s |
| `gpu.temp.hotspot`, `gpu.temp.mem`, `gpu.volt.core`, `gpu.load.video` | lhm | °C, V, % |
| `cpu.clock.0` … `cpu.clock.<n-1>` | lhm (admin), generated per CPU (see below) | MHz |
| `cpu.clock.p0` … `cpu.clock.p7`, `cpu.clock.e8` … `cpu.clock.e11` | lhm (admin), aliases for the i7-12700K | MHz |
| `cpu.temp.package`, `cpu.temp.core_max` | lhm (admin) | °C |
| `cpu.power.package` | lhm (admin) | W |
| `fan.cpu`, `fan.sys1` … `fan.sys3` | lhm (admin) | RPM |
| `fan.<chip>_<no.>_<channel>` (e.g. `fan.it8688e_0_3`) | lhm (admin), generated per board | RPM |
| `volt.12v`, `volt.5v`, `volt.3v3`, `volt.dram` | lhm (admin) | V |
| `fps.displayed`, `fps.frametime` | presentmon | FPS, ms |

Network: sum of all connected interfaces without loopback. `gpu.temp.hotspot` only exists if the card reports the
value (the RTX 5080 of this PC does not; it has `gpu.temp.mem` instead).

## Other PCs: generated IDs

The fixed IDs above fit this PC (Intel i7-12700K, MSI board with NCT6687D, NVIDIA). On other PCs the helper derives
additional IDs from the raw sensors on every sampling (`derive()` in `mapping.py`), without having to maintain
`sensors.json`. Source of the LHM names: the LibreHardwareMonitor source code (`IntelCpu.cs`, `Amd17Cpu.cs`,
`Amd10Cpu.cs`, `AmdGpu.cs`, `IntelDiscreteGpu.cs`, `IntelIntegratedGpu.cs`, `SuperIOHardware.cs`).

- **Core clocks `cpu.clock.<i>`:** LHM type Clock under `/intelcpu` or `/amdcpu` with exactly the names `P-Core #n`,
  `E-Core #n` (Intel hybrid) or `Core #n` (classic Intel, AMD; "Core #n (Effective)" and "Cores (Average)" do not
  count). `i` follows the LHM number (stable, even if a clock is briefly missing): `P-Core #n` and `Core #n`
  -> `n-1`, `E-Core #n` -> continues after the highest P-core; at most 64 cores. With an older helper, the grid shows
  the fixed IDs `cpu.clock.p0`/`e8` … instead. Name: `P-core i`, `E-core i`, `Core i`. On the i7-12700K,
  `cpu.clock.0` = `cpu.clock.p0` … `cpu.clock.11` = `cpu.clock.e11`. The old IDs `cpu.clock.p0` … stay as a fixed
  mapping (alias; `sensors.json` and old dashboards keep working).
- **CPU temperature/power:** `cpu.temp.package` = Intel "CPU Package", otherwise AMD "Core (Tctl/Tdie)",
  "Core (Tdie)", "Core (Tctl)" (Tdie before Tctl, because Tctl has an offset on older Ryzen), last "CPU Cores"
  (Amd10). `cpu.temp.core_max` = Intel "Core Max" or AMD "CCDs Max (Tdie)" (only exists on Ryzen with a CCD sensor).
  `cpu.power.package` = Intel "CPU Package" or AMD "Package".
- **Fans:** The fixed IDs (`fan.cpu` = "CPU Fan", `fan.sys1`–`3` = "System Fan #1–#3") take precedence. Every other
  mainboard fan (LHM type Fan under `/lpc`) with a speed > 0 gets `fan.<chip>_<no.>_<channel>` from the LHM path
  (`/lpc/it8688e/0/fan/3` → `fan.it8688e_0_3`); the name comes from LHM ("Chassis Fan #1", "Pump Fan" …). If a fan
  stops, its ID disappears and comes back unchanged. Rename it in `sensors.json`:
  `{"fan.it8688e_0_3": {"label": "Pump"}}` (only `label`, `unit`, `min`, `max`; with `source`/`path` the entry
  replaces the generation). Raw sensors that a fixed or custom ID already uses are not listed twice.
- **Voltages:** unambiguous names only. `volt.12v`: "+12V"; `volt.5v`: "+5V"; `volt.3v3`: "+3.3V",
  "+3.3V (AVCC)", "+3.3V (3VCC)", "3VCC", "VCC3V"; `volt.dram`: "DIMM", "VDIMM", "DRAM". Ambiguous names
  ("AVCC3", "Voltage #n", "DIMM A/B") stay `–`; then assign them in `sensors.json` via `--list`.
- **Graphics card:** NVML first, then LHM `/gpu-nvidia`, `/gpu-amd`, `/gpu-intel` (Arc) and `/gpu-intel-integrated`
  with their names ("GPU Core", "GPU Memory", "GPU Fan" or "GPU Fan n", "GPU Package"; Intel iGPU "GPU Power").
  Not assigned for AMD/Intel: VRAM, PCIe, memory controller (unit of the memory values unclear) - stays `–`.

Your own entries in `sensors.json` always win over generated IDs.

## All values (`lhm.*`)
In addition to the fixed IDs, the helper passes on **every** raw value from LibreHardwareMonitor (at most 600). The ID
is built from the LHM path: `/intelcpu/0/temperature/3` → `lhm.intelcpu.0.temperature.3` (characters other than
`a-z0-9_` become `_`, paths that are too long get a checksum; at most 64 characters). The path is stable in LHM
(component, index, type, number). Name and unit come from LHM, plus the component as the group.

In the dashboard editor they are in the sensor selection under **"All values · <component>"** after the fixed groups.
For dashboards you share, the fixed IDs are better (the same on every PC); `lhm.*` fits when a value is only needed
here (e.g. one particular SSD temperature). Without admin rights, CPU and mainboard values are missing.

## Mapping (`sensors.json`)

The built-in mappings are in `bridge/sensors/mapping.py`. Your own `sensors.json` next to `config.json` (not in Git)
overrides or extends them; template: `sensors.example.json`.

1. Run `python -m bridge.sensors --list` **as administrator**. The table shows for each raw sensor the source, type,
   name, value, unit, the assigned ID and the path; below it the state of the sources and all IDs without a value.
2. Enter missing or wrong IDs in `sensors.json`, either via the path
   (`{"source": "lhm", "path": "/lpc/…/fan/2"}`) or via name and type
   (`{"source": "lhm", "sensor": "System Fan #4", "type": "Fan", "hardware": "/lpc"}`), with `factor` if needed.
3. Restart the helper.

Still to check for the MSI MPG Z690 Edge WiFi DDR4 (Super-I/O NCT6687D), see `sensors.example.json`:
- `fan.sys1`–`fan.sys3` are mapped to the LHM names "System Fan #1–#3". Whether this matches the connectors SYS_FAN1–3
  can only be shown by a test (stop a fan briefly or change its speed).
- `volt.3v3` has no default: for this chip LHM has no sensor "+3.3V". A candidate is "AVCC3"; only enter it once the
  value matches the BIOS.
- If 12 V/5 V only show a fraction, the voltage divider is missing: add `factor`.

## Hub and tablet page

`bridge/stats.py` connects the hub to the helper, `web/stats/` shows the values (`/stats/`, dashboard with
`?d=<name>`; without `?d=` the default dashboard chosen in the editor, otherwise `deck`; the MoBro replica is
`?d=mobro`). `web/stats/render.js` (`StatsView`) is the drawing component shared by `stats.js` and the dashboard
editor (`web/editor/dash.js`, tab "Dashboards"). The preview in the editor gets its live values through the editor
channel (`dash_sensors`, every 2 s, with `min`/`max` of the sensors), not through `/ws` (which needs pairing).

- **Subscription via `/ws`:** The page sends `{"t":"stats_sub"}` (after every connect) and `{"t":"stats_unsub"}`;
  on disconnect the hub unsubscribes it itself. Only while at least one page is subscribed does the hub query
  `GET /values` every second. It reads the token from `secrets/sensors.key` (never into the log).
- **Message to subscribers:** `{"t":"stats", "values": {id: value}, "sources": {…}, "meta": {id: {name, unit, min, max}}}`.
  `meta` is only sent the first time per subscriber and again when it changes.
- **Fallback:** If the token file is missing, the helper is not running or it rejects the token, the hub itself
  delivers `cpu.load`, `ram.*` and `net.*` (psutil) as well as the NVML values of the graphics card (without admin),
  with the same units as the helper. `sources` then shows `sensord: <reason>`. The helper is retried every 5 s; a log
  entry is only written when the state changes.
- **Game for PresentMon:** When the game changes (`bridge.game`), the hub sends `POST /target {"exe": "<name>"}` or
  `{}` without a game. The name comes from `games.json` (`exe`) or from the library (exe path or running program in
  the game folder); a program that is currently running is preferred. An error does not disturb game detection; a
  restarted helper receives the target again.
- `GET /api/dashboards` (list with `name`, `title`, `origin`), `GET /api/dashboards/<name>` (checked dashboard,
  bundled or custom) and `GET /api/dashboards/default` (the chosen default dashboard) are served by the hub on
  loopback or only to paired devices, like the profiles.

## Dashboard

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
`[a-z0-9_-]{1,20}`, no effect on the display); for `value`, `gauge`, `bar`, `line` also `sensor` (ID from the table
above), for `text` `text`.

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

### Dashboard “deck”

`dashboards/deck.json` (default) is the project's own design in the style of Tablet Deck: cards for CPU, GPU, FPS,
memory/network and mainboard, canvas 1152×800 (tablet without the bar). Core clocks (`cores`) and fans (`fans`) adapt
to the PC; the grid does not show more than 32 cores. Generated with `python scripts/make_deck_dashboard.py` - make
changes to the layout there and generate it again.

### Importing a MoBro dashboard

`python scripts/mobro_import.py [Dashboard.json] [--info …metric-information.json] [--out dashboards/mobro.json]`
converts a dashboard from the MoBro data folder (`%APPDATA%\mobro-data\dashboards\<uuid>.json`). The MoBro IDs are
opaque; the label and type of each metric are given in the file `dashboards-metadata/<uuid>.metric-information.json`
(it sits next to the dashboards folder and is found automatically). The mapping (label, type) → sensor ID is the table
`METRICS` in the script. What is not in there is reported and not imported, and neither are images. Read off the MoBro
screenshot and therefore estimated: zones and colors of the gauges.
