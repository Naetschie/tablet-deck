# Settings in `config.json`

The file is in the project folder and is created on first start. After changing it by hand: `python -m bridge.restart`. Most of it is easier to set in the editor under **⚙ Settings**.

| Field | Default | Meaning |
|---|---|---|
| `language` | `"en"` | language of editor, tablet and tray menu, `en` or `de`. Set it with Editor → ⚙ Settings → Language or `install.ps1 -Language de`, see [Language](../start/install.md#language) |
| `tablet_modes` | – | operating mode per serial number, e.g. `{"ABC123": "companion"}`; overrides `tablet_mode` for this device |
| `tablet_mode` | `"home"` | `"home"` = home screen mode (rooted tablet, the launcher replaces the Android home screen), `"companion"` = companion mode without root. Invalid values count as `home` (with a log entry). Set it with `install.ps1 -Companion` or manually |
| `tablet_rotation` | `1` | fixed orientation (0–3 like Android's `user_rotation`). spacedesk turns on auto-rotation with portrait when it starts: the launcher restores the orientation as soon as it is in front (needs `appops … WRITE_SETTINGS allow`, set by `setup-launcher.ps1`), the bridge also checks every 30 s. `null` = leave alone |
| `spacedesk_usb` | `false` (with `-Spacedesk`: `true`) | switch the tablet to MTP+ADB on connect so the spacedesk driver can take over. The tablet then appears as a device in Explorer |
| `spacedesk_silence` | `false` (with `-Spacedesk`: `true`) | hide the dialog "spacedesk Connection Notification", which otherwise appears in the middle of the main monitor every time the tablet is connected |
| `web` / `web_proxy_port` | `true` / `8766` | web tile: internet for the tablet through a proxy of the bridge (via USB). Only the public internet is reachable, not the home network or the PC |
| `wlan` | `{"enabled": true, "port": 8767}` | Wi-Fi access with TLS, see [Wi-Fi](../setup/wifi.md) |
| `wlan_games` | `true` | Game view (map, quests, chests, pictures) over Wi-Fi too, on by default. `false` = only over USB. Switch: tray icon → "Game view over Wi-Fi too" (takes effect at once) |
| `game_exes` | – | programs you linked to a game on the tablet (**Choose game** → **Assign …**), e.g. `{"mygame.exe": "gothic-1-remake"}` |
| `auto_modes` / `auto_default` | `[]` / `null` | switch the tablet mode based on running programs, e.g. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `tablet_sleep_with_pc` | `true` | turn off the tablet's screen when Windows shuts down or you sign out. It is woken on the next connection |
| `audio_output` | `{"avoid": "spacedesk", "prefer": null}` | if spacedesk makes its virtual speaker the default, the bridge switches back to `prefer` (without `prefer` it stays as it is), e.g. `"Speakers (Realtek USB Audio)"`. You find the device name in Windows Settings → Sound. If you switch to another device yourself, that is left alone |
| `headtracking` | – | fine-tuning, see [Head tracking with the tablet camera](../star-citizen/head-tracking.md#fine-tuning) |
| `host` / `port` | `"127.0.0.1"` / `8765` | `127.0.0.1:8765` = USB only; Wi-Fi has its own access (`wlan`, see [Wi-Fi](../setup/wifi.md)) |
| `output` | `"keyboard"` | `keyboard` (panel keys via SendInput) |
| `tablet_autostart` | `true` | bring the launcher to the front when the tablet is connected |
| `tablet_lights` | – | light mode for slow tablets per serial number (`install.ps1 -Light` or Editor → Settings; see [light mode](../setup/light-mode.md)) |
| `tablet_theme` | – | color scheme for all devices without a choice of their own, e.g. `{"surface": "schwarz", "accent": "violett"}` (surfaces `standard`, `schwarz` = black, `kontrast` = high contrast, `hud`; accents `blau` = blue, `cyan`, `violett` = violet, `pink`, `weiss` = white; per device: Editor → Settings) |
| `tablet_timezone` | `"Europe/Berlin"` | time zone for the tablet (e.g. `Europe/Berlin`) |
| `tray` | `true` | tray icon on/off |
| `holo`, `star_citizen` | – | Star Citizen: holograms (storage, off) and setup, e.g. `{"starbreaker": "<path>"}` if it is not in `tools/`; see [Set up Star Citizen](../star-citizen/setup.md) |
