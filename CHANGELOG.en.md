# Changelog

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](CHANGELOG.md)

Versions before 5.7 are described in German only: [CHANGELOG.md](CHANGELOG.md).

## 5.7.2 – December 26, 2026

Fix for the maps tile: swiping on Map Genie now works in the bottom left as well.

### Maps
- **Map Genie ignored swipes and taps in the bottom left:** with the sidebar collapsed, the page's empty, invisible ad
  slot was lying on top of the map there (about 15% of the area) and caught the touches. It now lets them through to the map.

### Updating
- Install the new launcher app. Nothing changes on the hub.

## 5.7.1 – December 23, 2026

Fixes for Star Citizen (Cockpit Live): buttons respond immediately, and the ship can still turn after NAV/SCM.

### Star Citizen
- **The ship could no longer turn after some buttons (e.g. NAV/SCM, cabin lights):** combinations assigned by the hub
  contained right Shift, which is "lock rotation" in the game. The hub no longer assigns them and replaces existing ones
  once the game is closed (only with automatic binding). A tap on right Shift helps right away.
- Cockpit Live: **buttons fire on touch, not on release.** Until now they arrived late by the length of the press and
  were lost if the finger slipped a little or another finger was already on the glass.
- Cockpit Live: **Flight Ready** also works when the power is already on; it then switches the thrusters on (with
  telemetry enabled in the game). In the game itself, Flight Ready only works while the power is off.

### Docs
- Architecture picture in the README, plus `docs/architecture.en.md` with processes, ports and modules in detail.

### Updating
- Update the project folder (`git pull` or a new zip), close Star Citizen and restart the hub.
- Apart from the version number, the launcher app is unchanged.

## 5.7 – December 21, 2026

Tablet Deck in English and German, with guides and pictures in both languages, and from Android 8.

### Tablet
- **From Android 8:** the app now also runs on Android 8 and 9 (previously from 10), tested with a Huawei MediaPad M5
  Lite 10. `scripts/check_android_api.py` reports calls that are too new for the oldest supported Android.
- Devices with a PIN or pattern: the PIN prompt no longer covers the panel.
- On battery the screen also stays on when the device is locked and when switching from USB to Wi-Fi.

### Language
- **Interface in English and German, English is the default.** This covers the tablet pages, launcher app, panel editor,
  tray icon, messages, bundled panels, templates and dashboards, and the setup. **If you come from an older version, you
  will see English after the update;** back to German: Editor → Settings → Language, or `"language": "de"` in
  `config.json`. Your own panels and dashboards keep their labels.
- The launcher app gets the language from the hub (install the new app for this, an older one stays German). If a game is
  in front or the camera is on, it switches afterwards.
- `install.ps1 -Language en|de`; the guided setup asks the first time. The browser extension (1.3) follows the language of
  the browser.
- Logs stay in German.

### Docs
- **All guides and pictures are available in English and German,** with a flag switch at the top of every page. The German
  README is now `README.de.md`. `scripts/screenshots.py` creates the pictures per language and no longer needs a running hub.
- Overview of the tablet with the bar, pictures of web, maps and PC stats, a second DayZ page; the tour only shows
  Cockpit Live.

### Panels and PC stats
- Example panels for Gears of War: E-Day (keys according to Magic Game World) and Hogwarts Legacy (labelled in German). Neither
  has been checked in the game, please compare them with your own bindings.
- English interface: short core names (`P3`) in the core clocks, source of the templates translated in the "Automatic" dialog.
