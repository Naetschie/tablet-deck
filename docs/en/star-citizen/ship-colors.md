# Ship manufacturer colors

Cockpit Live colors frames, headings, hologram and background like the manufacturer of the ship you sit in; on foot the
device's color scheme applies. Active buttons keep the device's accent, warning, danger and OK their fixed colors.
Frames and headings never show a state (Drake's orange is close to the warning color). The hologram still turns orange
or red when the hull is damaged; with Drake you notice this more from the flickering and the "Hull" bar.
Turn it off per device: Editor → **⚙ Settings → Devices → "Star Citizen: manufacturer colors"** (`"maker": false` in
`devices.json`). A browser without pairing (e.g. on the PC) always shows the manufacturer colors.

![All manufacturer colors in turn](../../bilder/en/herstellerfarben.gif)

<details><summary>All manufacturers individually (sample data, made-up ship, HUD/cyan color scheme)</summary>

| | | |
|---|---|---|
| ![Roberts Space Industries](../../bilder/en/hersteller/rsi.png) Roberts Space Industries | ![Drake Interplanetary](../../bilder/en/hersteller/drak.png) Drake Interplanetary | ![Aegis Dynamics](../../bilder/en/hersteller/aegs.png) Aegis Dynamics |
| ![Anvil Aerospace](../../bilder/en/hersteller/anvl.png) Anvil Aerospace | ![Origin Jumpworks](../../bilder/en/hersteller/orig.png) Origin Jumpworks | ![Crusader Industries](../../bilder/en/hersteller/crus.png) Crusader Industries |
| ![MISC](../../bilder/en/hersteller/misc.png) MISC | ![Argo Astronautics](../../bilder/en/hersteller/argo.png) Argo Astronautics | ![Banu](../../bilder/en/hersteller/banu.png) Banu |
| ![Consolidated Outland](../../bilder/en/hersteller/cnou.png) Consolidated Outland | ![Esperia](../../bilder/en/hersteller/espr.png) Esperia | ![Gatac Manufacture](../../bilder/en/hersteller/gama.png) Gatac Manufacture |
| ![Grey's Market](../../bilder/en/hersteller/grey.png) Grey's Market | ![Greycat Industrial](../../bilder/en/hersteller/grin.png) Greycat Industrial | ![Kruger Intergalactic](../../bilder/en/hersteller/krig.png) Kruger Intergalactic |
| ![Mirai](../../bilder/en/hersteller/mrai.png) Mirai | ![Tumbril](../../bilder/en/hersteller/tmbl.png) Tumbril | ![Vanduul](../../bilder/en/hersteller/vncl.png) Vanduul |
| ![Aopoa](../../bilder/en/hersteller/xnaa.png) Aopoa | | |

</details>

- **Source:** the HUD styles in the game (DataCore, `BuildingBlocks_Style.S_<code>_HUD`, the newest if there are several
  versions): base color (`Base`) and background (`Background`). The hub reads them with StarBreaker during setup and
  again after every game patch and stores them in `tools/sc/makers.json`; if that fails, the previous ones stay and the
  next attempt comes with the next hub start. They come from the game files and are not in the repo.
- **Without StarBreaker**, imitated fallback colors apply (`bridge/themes.py`, `MAKERS`: RSI, DRAK, AEGS, ANVL, ORIG,
  CRUS, MISC); unknown codes get the normal color scheme.
- **Technical:** `/lib/theme.css?maker=<code>` tints the surfaces of the device scheme at the same brightness (all
  contrasts stay, test `test_hersteller`) and additionally provides `--mk`. Manufacturer colors that are too dark are
  brightened.
