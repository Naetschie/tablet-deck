# Several devices

One hub serves several tablets and phones at the same time, each with its own operating mode, tiles and color scheme.

## Add a device

For example a phone in companion mode next to a rooted tablet as home screen:

1. Prepare the device: developer options and USB debugging on, connect via USB, confirm the debugging question.
   Huawei/EMUI: [allow app launch](companion.md#android-8-to-10-and-huawei) first.
2. Show the serial number: `.\install.ps1 -ListDevices` lists all connected devices with serial number, model and
   whether the launcher is already installed (changes nothing).
3. Set up: `.\install.ps1 -Serial <serial number> -Companion` (without `-Companion` as home screen, needs root). If
   several devices are connected and `-Serial` is missing, the script asks which one. `-Companion` saves companion
   mode for this device (`tablet_modes` in `config.json`), the others stay as they are. Only for the very first
   device (connected alone, without `-Serial`, the hub knows none yet) it also becomes the default for all
   (`tablet_mode`). The script does not set up devices connected via Wi-Fi adb (`IP:port`, `adb-…`).
4. Restart the bridge (end and start the scheduled task "Tablet Deck Bridge") and keep the device connected until the
   app starts: this is when the hub adds it to the [device list](#device-list-and-main-device). After that it also works via Wi-Fi.

Manually: `tablet\setup-launcher.ps1 -Companion -Serial <serial number>` and in `config.json`
```
"tablet_modes": { "<serial number>": "companion" }
```
The hub sends each tablet its operating mode via ADB when it is connected; a changed mode therefore takes effect the
next time it is connected via USB (or the hub restarts), not via Wi-Fi. The hub does not touch devices **without** the
Tablet Deck launcher (a phone being charged, a new tablet before setup) - no proxy, no keep-awake, no change to
orientation or home screen.

## Device list and main device

The hub adds every device with the launcher that is paired via USB to `devices.json`
(serial number, model; not in Git). The **first** one becomes the main device. Only the main device receives "Send to
tablet" (browser extension, tray, `bridge.send`); if it is not connected, you get "&lt;name&gt; not connected" - the page
does not go to another device. Change it: tray icon → "Send web pages to" (appears with two or more devices). With only
one device nothing changes.

## Settings per device

Per device you can also set in `devices.json`: `name`, `mode` (`home`/`companion`, takes
precedence over `tablet_modes`), `rotation` (0-3 like `tablet_rotation`, `null` = leave alone), `tiles` (tile IDs from
`launcher.json` shown on the device; all if the field is missing) and `panel` (start panel, e.g.
`"star-citizen/std--live"`; a manual choice on the device takes precedence until the start panel is tapped again);
effective after a restart of the hub:
```
{"devices": {"<serial number>": {"name": "Phone HOTAS", "main": false, "mode": "companion", "rotation": 0,
                                 "tiles": ["touchpad", "panel"], "panel": "star-citizen/std--live"}}}
```

The [window on the PC](../use/pc-window.md) appears there as `gamingPC` (`"kind": "pc"`) once it has been opened. It never becomes the main device;
`name`, `light`, `theme` and `tiles` apply to it too.

In portrait the launcher's bar is at the bottom instead of on the left.
The launcher receives the serial number when connected via USB and uses it via Wi-Fi as well; so connect a new device
or a new app version via USB once.
