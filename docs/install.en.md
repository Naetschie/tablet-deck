# Installation

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](install.md)

Two ways, depending on the tablet:

- **Companion mode** (quick start): any Android tablet, without root. The launcher app runs as a normal app.
- **Home screen mode** (optional): rooted tablet (Lenovo TB-X505F with Magisk), the app replaces the Android home
  screen. See [Tablet as home screen / root](#tablet-as-home-screen--root-optional).

## Quick start
Requirements: Windows 10/11, the tablet connected to the PC via USB, **USB debugging** turned on in the tablet's
developer options (confirm the dialog "Allow USB debugging" when connecting for the first time). If Python (3.11 or
newer) is missing, `install.ps1` installs it (winget, otherwise python.org): for all users with one UAC prompt,
because the sensor helper needs that; with `-SkipSensors` only for the current user.

The launcher app is available as `tablet-deck.apk` in the
[GitHub releases](https://github.com/Naetschie/tablet-deck/releases). `install.ps1` downloads the APK matching the
version by itself if there are no build tools. It checks the SHA-256 checksum from the GitHub API and the certificate
in the signature block (`android\release-cert.sha256`, catches a wrong key); you are thereby trusting the releases of
this repo. Offline, for a version without a release (e.g. a zip of the current state) or when the GitHub API does not
respond (limit: 60 requests per hour): put the file into `android\build\` or pass it with `-Apk <path>`.

**The easiest way:** put the project folder in a permanent place (e.g. `C:\TabletDeck`, not under `C:\Program Files` -
the hub may not write there) and double-click **`einrichten.bat`** ("set up"). The guided setup first asks for the
language, explains every step, checks the connection to the tablet (developer options, USB debugging, permission
dialog), reads the tablet's data (Android, RAM, graphics, root) and then suggests companion or home screen mode and
[light mode](#light-mode-slow-tablets). It asks whether to set up the second screen, all PC stats, Star Citizen and
head tracking, and finally checks that the tablet contacts the PC. The same in PowerShell:
`.\install.ps1 -Interactive`.

Without questions, in the project folder (or the unpacked zip, see [Sharing as a zip](#sharing-as-a-zip)):

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Companion
```

If the tablet should also serve as a second screen (spacedesk), add `-Spacedesk`. The script can be run as often as you like; it skips what
is already set up. `.\install.ps1 -Check` changes nothing and lists what is missing.

On the first run the script (or the first start of the bridge) creates `config.json` and `launcher.json` from
`config.example.json` and `launcher.example.json`. These two files belong to your PC and are not in Git; existing
files are never overwritten. The "Screen" tile only exists with `-Spacedesk`. The hub sends the Wi-Fi
certificate to the tablet every time it is connected via USB (see [Wi-Fi](#wi-fi-without-cable)).

Afterwards: tray icon on the PC, the app "Tablet Deck" on the tablet. Continue with
[companion mode](#companion-mode-without-root) (what differs from home screen mode), [Wi-Fi](#wi-fi-without-cable) and
the [settings](#settings-configjson).

## Language
The interface is in English by default. Switch to German: Editor → **⚙ Settings** → Language, or
`install.ps1 -Language de`. The editor applies it immediately; after `-Language`, restart the bridge if it was already
running. The setting (`language` in `config.json`) applies to setup, editor, tablet and tray menu;
the browser extension follows the language of the browser. Bundled panels and dashboards are translated, your own keep
the labels you gave them. The launcher app takes the language from the hub (English until the first connection). Log
files are in German.

## Switches of `install.ps1`
| Switch | Effect |
|---|---|
| `-Language en\|de` | language of setup and interface (otherwise `config.json`, otherwise English; the guided setup asks the first time) |
| `-SkipTablet` | only set up the PC |
| `-Spacedesk` | tablet also as a second screen: driver (UAC prompt), "Screen" tile, MTP switching, dialog watcher. Once set up, it stays in later runs without the switch. The Android app permanently uses memory on the tablet (about 250 MB) |
| `-RemoveSpacedesk` | turn the second screen off again: tile removed, spacedesk app disabled on the connected tablet, no MTP switching. The driver on the PC stays installed (`winget uninstall Datronicsoft.SpacedeskDriver.Server`) |
| `-SkipSpacedesk` | turn off MTP switching and the dialog watcher, even if the second screen is already set up; driver, tile and app stay. Applies until you pass `-Spacedesk` again |
| `-SkipAutostart` | only start the bridge now, no scheduled task |
| `-SkipSensors` | without sensor helper: no UAC prompt for it, PC stats only show the basic values (CPU load, RAM, network, NVIDIA GPU) |
| `-AllowLocalChanges` | set up the sensor helper even with uncommitted changes to its files |
| `-Check` | change nothing, only check and list what is missing (exit code 1 if something is open) |
| `-Companion` | companion mode without root: no home screen. Applies to the device being set up (`tablet_modes`); for the very first device also as the default for all (`tablet_mode`), with `-SkipTablet` only as the default (see below) |
| `-Interactive` | guided setup with explanations and connection test (like `einrichten.bat`); switches you pass (`-Companion`, `-Light`, `-Spacedesk`, `-RemoveSpacedesk`, `-SkipSpacedesk`, `-RemoveHeadTracking`, `-SkipSensors`) count as already answered |
| `-Update` | [update](#update) without questions (like `update.bat`); `-SkipDownload` does not get a new version |
| `-Light` | [light mode](#light-mode-slow-tablets) for the connected device (slow tablets); restarts the bridge |
| `-StarCitizen` | set up Star Citizen: download StarBreaker, read key bindings from the game, packages for the holograms; later runs keep it up to date without the switch ([details](star-citizen.en.md#key-bindings-automatically-up-to-date)) |
| `-BindKeys` | also bind missing keys in the game automatically (with a backup, never over existing ones) |
| `-Hud` | also the HUD look (surface HUD, accent cyan) for all devices without their own color scheme |
| `-MapFollow` | [maps tile follows the game](guide.en.md#the-map-follows-the-game): image recognition (OpenCV) in `tools\mapfollow`, about 180 MB |
| `-Reader` | read [quests](guide.en.md#quests) more accurately: RapidOCR in `tools\reader`, about 310 MB. Without it Windows reads them |
| `-HeadTracking` | [head tracking with the tablet camera](headtracking.en.md): opentrack (UAC prompt) and its own Python environment in `tools\headtrack` (400 MB); later runs keep it up to date. `-RemoveHeadTracking` removes it |
| `-ListDevices` | show connected Android devices with serial number and model, change nothing |
| `-Serial <no.>` | only set up this device (additional device, several connected; without the switch the script asks) |
| `-Modules` | also the Magisk modules `chargectl` (battery 45–55 %) and `hardening`, then restart the tablet |
| `-Apk <path>` | install this launcher APK (e.g. `tablet-deck.apk` from the GitHub releases), is copied to `android\build\` |

## What the script does

**PC**
1. Find Python 3.11 or newer and install the packages from `requirements.txt` (`pip --user`). If Python is missing, it
   is installed: via winget, without winget using the installer from python.org (locked against replacement until it
   starts, signature of the Python Software Foundation is checked). For all users (UAC prompt), with `-SkipSensors`
   only for the current user. No new terminal needed.
2. Download adb (Android platform-tools) to `tools\platform-tools` if missing. The Google signature of `adb.exe` is
   checked.
3. Only with `-Spacedesk` (or if already set up): install the spacedesk driver via `winget` and turn on "USB Cable Android". Windows asks for administrator rights.
   With `-StarCitizen` or `-HeadTracking` (or if already set up), StarBreaker and key bindings
   ([star-citizen.en.md](star-citizen.en.md#key-bindings-automatically-up-to-date)) or opentrack and head detection
   ([headtracking.en.md](headtracking.en.md)) follow.
4. Set up autostart: scheduled task "Tablet Deck Bridge" at logon, with a supervisor that restarts it after a crash.
   Then start the bridge. On first start it creates `secret.key` (pairing).
5. Sensor helper for the PC stats (without `-SkipSensors`, details below):
   - create the token `secrets\sensors.key` (without admin rights)
   - PawnIO driver via `winget install -e --id namazso.PawnIO` if missing (UAC prompt)
   - `scripts\install-sensors.ps1` with administrator rights (UAC prompt): copy to
     `%ProgramFiles%\TabletDeck\sensors`, packages, PresentMon, scheduled task "Tablet Deck Sensors"
   - if the helper is already running with an up-to-date copy, there is no prompt. After an update of
     `bridge\sensors`, `install.ps1 -Check` reports "outdated" – then run `install.ps1` again.

**Tablet** (only if it is connected via USB and USB debugging is allowed)

6. Launcher app: the file given with `-Apk`, otherwise build it (if JDK and Android SDK are in `tools\`), otherwise the
   release APK already downloaded if its version matches, otherwise download the APK from the GitHub release of the
   matching version (checksum from the GitHub API), otherwise (offline) an existing `android\build\tablet-deck.apk`
   with a warning. If it is still missing, the script shows the release link and `-Apk`. If an app with a different
   signature was installed before (self-built vs. release), it says so and gives the command to remove it. Then
   install, set as home screen, grant the overlay permission, lock screen off, fixed landscape, pair with the PC
   (`tablet\setup-launcher.ps1`).
7. With `-Modules`: install the Magisk modules.
8. Smoke test against the running bridge.

## Sensor helper (PC stats with admin rights)
Core clocks, CPU temperatures and power, mainboard fans and voltages (LibreHardwareMonitor) as well as FPS and frame
time (PresentMon) need admin rights. The hub itself runs without; a separate helper runs as the scheduled task "Tablet
Deck Sensors" with highest privileges. So that no normal process in your session can gain admin rights through it, it
does not start anything that such a process can change:

| Part | Location | Why |
|---|---|---|
| Code (`bridge\sensors`, `run.py`) | `%ProgramFiles%\TabletDeck\sensors\app`, `run.py` | writable by admins only; copied from the project folder |
| Packages (psutil, nvidia-ml-py, HardwareMonitor, pythonnet …) | `…\sensors\lib` | `pip --isolated --require-hashes --no-deps`, only from pypi.org: fixed versions with SHA-256 (`bridge\sensors\requirements.txt`), wheels only; without the user's pip cache, pip configuration and `PIP_*` variables; unpacked in `…\sensors\tmp` instead of the user's `%TEMP%` |
| PresentMon 2.6.0 | `…\sensors\PresentMon.exe` | from the GitHub release, SHA-256 and Intel signature checked (also downloaded to `…\sensors\tmp`); `presentmon_exe` in `config.json` does not apply here |
| Python | your Python (e.g. `C:\Python313`) | is checked: all files, owners and parent folders changeable by admins only, no venv, otherwise it aborts; started with `-I` (without user site-packages and `PYTHON*` variables) |
| Environment | `run.py` | fixed list instead of the inherited user environment (`HKCU\Environment`): no `COR_PROFILER`/`DOTNET_*` for .NET, `PATH` only System32 and Python, `TEMP` in the program folder |
| Data | project folder | read only: `config.json`, `sensors.json`, `secrets\sensors.key` (the token is not created) |
| Log | `…\sensors\logs\sensors.log`, setup: `install.log` | |

Before the UAC prompt `install.ps1` shows the state (last commit) of the files being copied and aborts if there are
uncommitted changes to `bridge\sensors`, `scripts\install-sensors.ps1` or `scripts\sensors-run.py` (to do it anyway:
`-AllowLocalChanges`) - what is in there runs with admin rights afterwards. This protects against accidental changes,
not against malware in your session: the scripts are in the project folder, which any of your processes can change
(including `install.ps1` itself). The UAC prompt during setup is therefore the real boundary - only confirm it if you
have just started `install.ps1` yourself. After setup this no longer applies: the task only starts the checked copy in
the program folder.

Your own PC stats dashboards (editor) are in `dashboards\eigene\`; they are neither in Git nor in the zip package,
updates leave them alone (backup: copy the folder).

If Python is under `%LOCALAPPDATA%` (default for "just for me"), `install.ps1` skips the sensor helper with a note.
Then install Python for all users: `winget install -e --id Python.Python.3.13 --scope machine`, new terminal,
`install.ps1` again. It first looks for a Python under `%ProgramFiles%`, then the one in PATH, then one in the user
profile.

Manually (PowerShell as administrator):
```
.\scripts\install-sensors.ps1 -Python C:\Python313\python.exe -Repo C:\TabletDeck
.\scripts\install-sensors.ps1 -Remove        # remove task and program folder
```
Remove PawnIO: `winget uninstall namazso.PawnIO`. Mapping of the sensors for other mainboards:
[sensors.en.md](sensors.en.md) (`python -m bridge.sensors --list`, end the task first:
`Stop-ScheduledTask -TaskName "Tablet Deck Sensors"` as administrator).

## Companion mode (without root)
The launcher app also runs as a normal app on a tablet without root and without replacing the home screen. The other
way of running it is called **home screen mode** and stays the default (`tablet_mode` = `home`).

**Requirements:** USB debugging turned on, the PC paired via adb (confirm "Allow USB debugging"), Python and adb as
above. Root, Magisk and SELinux changes are not needed.

**Set up:**
```
.\install.ps1 -Companion
```
or only the tablet: `python android\build.py`, then `tablet\setup-launcher.ps1 -Companion`, and set
`"tablet_mode": "companion"` in `config.json` (`python scripts\set_config.py config.json companion`; back with
`home`). Without `-Companion` the value in `config.json` stays unchanged. The hub sends the operating mode to the app
when connecting; the app then turns its HOME entry off or on.

**Additional device** (e.g. a rooted tablet as home screen and a phone in companion mode):
1. Prepare the device: developer options and USB debugging on, connect via USB, confirm the debugging question.
   Huawei/EMUI: allow app launch first (see below).
2. Show the serial number: `.\install.ps1 -ListDevices` lists all connected devices with serial number, model and
   whether the launcher is already installed (changes nothing).
3. Set up: `.\install.ps1 -Serial <serial number> -Companion` (without `-Companion` as home screen, needs root). If
   several devices are connected and `-Serial` is missing, the script asks which one. `-Companion` saves companion
   mode for this device (`tablet_modes` in `config.json`), the others stay as they are. Only for the very first
   device (connected alone, without `-Serial`, the hub knows none yet) it also becomes the default for all
   (`tablet_mode`). The script does not set up devices connected via Wi-Fi adb (`IP:port`, `adb-…`).
4. Restart the bridge (end and start the scheduled task "Tablet Deck Bridge") and keep the device connected until the
   app starts: this is when the hub adds it to the device list (see below). After that it also works via Wi-Fi.

Manually: `tablet\setup-launcher.ps1 -Companion -Serial <serial number>` and in `config.json`
```
"tablet_modes": { "<serial number>": "companion" }
```
The hub sends each tablet its operating mode via ADB when it is connected; a changed mode therefore takes effect the
next time it is connected via USB (or the hub restarts), not via Wi-Fi. The hub does not touch devices **without** the
Tablet Deck launcher (a phone being charged, a new tablet before setup) - no proxy, no keep-awake, no change to
orientation or home screen.

**Device list and main device:** the hub adds every device with the launcher that is paired via USB to `devices.json`
(serial number, model; not in Git). The **first** one becomes the main device. Only the main device receives "Send to
tablet" (browser extension, tray, `bridge.send`); if it is not connected, you get "<name> not connected" - the page
does not go to another device. Change it: tray icon → "Send web pages to" (appears with two or more devices). With only
one device nothing changes. Per device you can also set in `devices.json`: `name`, `mode` (`home`/`companion`, takes
precedence over `tablet_modes`), `rotation` (0-3 like `tablet_rotation`, `null` = leave alone), `tiles` (tile IDs from
`launcher.json` shown on the device; all if the field is missing) and `panel` (start panel, e.g.
`"star-citizen/std--live"`; a manual choice on the device takes precedence until the start panel is tapped again);
effective after a restart of the hub:
```
{"devices": {"<serial number>": {"name": "Phone HOTAS", "main": false, "mode": "companion", "rotation": 0,
                                 "tiles": ["touchpad", "panel"], "panel": "star-citizen/std--live"}}}
```
The [window on the PC](guide.en.md#window-on-the-pc) appears there as `gamingPC` (`"kind": "pc"`) once it has been opened. It never becomes the main device;
`name`, `light`, `theme` and `tiles` apply to it too.
In portrait the launcher's bar is at the bottom instead of on the left.
The launcher receives the serial number when connected via USB and uses it via Wi-Fi as well; so connect a new device
or a new app version via USB once.

**Android 8 to 10 and Huawei/EMUI:** the app runs from Android 8 (in companion mode; tested with Android 8.0 on a
Huawei MediaPad M5 Lite 10 and with Android 10). EMUI only delivers messages from the
PC to the app (pairing, Wi-Fi certificate, operating mode) once it is allowed - otherwise `setup-launcher.ps1` aborts
with "Pairing failed … result=0". Before that, on the device: Settings → Battery → **App launch** → Tablet Deck to
"Manage manually", all three switches on. If the built-in WebView is old (Android 10: often version 83), update
"Android System WebView" in the Play Store (Android 8/9: Chrome, which provides the WebView there).
On Android 8 the PC cannot set the clock (the device gets the time itself when it has internet). On 8 and 9 the app
cannot terminate a hung WebView, it only reloads it.

**PIN or pattern on the device:** the app sits in front of the lock screen and works without unlocking, including the
touchpad, web history and signed-in pages in Web and Maps. Everything else on the device stays locked.

**What is different:**
- The app is not a home screen: no `set-home-activity`, no home screen check, no return handle on top of other apps.
  When the tablet is connected, the hub starts it like a tap on the app icon.
- The script does not touch the lock screen, browser (`org.lineageos.jelly`) or fixed orientation via `settings`. The
  app still keeps the orientation itself (`WRITE_SETTINGS` is granted; also for the brightness slider).
- Without a connection to the PC (neither USB nor Wi-Fi) the app shows a notice after 60 s and closes 10 s later; "Keep
  open" resets the counter.
- The hub's adb part stays: `adb reverse`, proxy, orientation, clock, "stay awake while charging".

**What is missing without root:**
- The firewall module `hardening` (only outgoing traffic to the PC/internet via the proxy) and the battery module
  `chargectl` (charge limit) - `-Modules` is skipped with a warning in companion mode.
- Sleep and wake: via USB the hub does this through adb (`tablet_sleep_with_pc`). Via Wi-Fi it only works with root
  (module `hardening`); without root the PC's request has no effect (log entry only). The fallback "shut down after 5
  min without PC" is also missing.
- The home screen: the HOME button leads to the normal Android launcher, start the app via its icon.

## Light mode (slow tablets)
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

## Color scheme
Per device in the editor (**⚙ Settings** → Devices) or manually in `devices.json`:
`"theme": { "surface": "schwarz", "accent": "violett" }`. Default for all: `"tablet_theme"` in `config.json` (values:
[README](../README.md#configuration)). An older launcher app only colors the pages, not the bar. Restart the hub after
manual changes.

## Tablet as home screen / root (optional)
Only for home screen mode (`tablet_mode` = `home`, default without `-Companion`). The tablet (Lenovo TB-X505F) gets
LineageOS as a GSI with Magisk; the firewall and battery modules (`install.ps1 -Modules`) need root.

### Preparing the tablet once
These steps erase the tablet and are not done automatically; the exact sequence is in
[tablet-setup.en.md](tablet-setup.en.md): unlock the bootloader, vbmeta, flash the GSI, Magisk boot image,
`fastboot oem off-mode-charge 0`. Then turn on USB debugging in the developer options and confirm the PC once on the
tablet.

### spacedesk app (only for the second screen)
Without the Play Store the Android app `ph.spacedesk.beta` is only available as an XAPK (e.g. APKPure). Unpack it and
install the parts together:

```powershell
tools\platform-tools\adb.exe install-multiple base.apk split_*.apk
```

Check the signature of every part first (`apksigner verify --print-certs`); expected is the certificate with SHA-256
`69572e37…aa8c48`. On the first connection Android asks once for the USB permission; choose "Always".

### Building the launcher yourself
`android\build.py` needs JDK 17 in `tools\jdk\jdk-17*` and the Android SDK in `tools\android-sdk` (platform
`android-36`, build-tools `36.0.0`). Neither is in Git. The sources are listed in [tablet-setup.en.md](tablet-setup.en.md).

## The tablet sleeps with the PC
- **Shutdown, restart, sign-out:** the supervisor (or the bridge if there is none) puts the tablet to sleep (screen
  off) through an adb shell kept ready - during shutdown Windows does not start new programs any more. When the PC
  starts again, the bridge wakes it on connect (via Wi-Fi once per start or sleep command, not after every Wi-Fi
  dropout; via Wi-Fi this needs root and module `hardening` from 1.7). It is not switched off: if the PC supplies USB
  power even when off (BIOS "ErP" off, e.g. for Wake on LAN), it would start again by itself after about a minute with
  `off-mode-charge 0`.
- **Fallback on the tablet:** if it has been connected to the PC since it was turned on and then has no connection via
  USB or Wi-Fi for 5 minutes, it shuts down - but only with the screen off (it stays on while in use) and without a
  power source (on power it keeps sleeping and checks again every 30 minutes). Unplugged in standby it therefore turns
  off at the latest 30 minutes after unplugging. While it waits, "stay awake while charging" is off; the bridge sets it
  again on reconnect.
- `tablet_sleep_with_pc: false` in `config.json` turns this off.

## Update
Connect the tablet via USB and double-click **`update.bat`** (or `.\install.ps1 -Update`). USB is required even if the tablet usually runs via
Wi-Fi: the app can only be installed that way. If none is connected, the script asks for it after the download; `s` continues without a tablet. It asks no setup
questions:
1. **Get the new version.** Git clone: fast-forward (`git fetch`, `merge --ff-only`); if one of your own changes is in the way, it stops without
   changing anything. Unpacked zip: the latest GitHub release if it is newer. Replaced files are then in `tools\update\vorher` (only those of the
   last update). Settings, keys and everything in `profiles\` stay untouched. If you have changed `games.json`, `mapfollow.json`,
   `spielstaende.json` or a bundled dashboard, your version stays and the new one is in `tools\update\nicht-uebernommen`. Files the new version no
   longer has are left in place.
2. **PC:** Python packages and whatever is already set up (Star Citizen, head tracking, sensor helper with a UAC prompt if it is new). If you have
   changed the sensor helper's code in a Git clone, the old one stays (then `install.ps1 -AllowLocalChanges`). It sets up nothing new. OpenCV and RapidOCR stay at the installed version;
   if the hub is not allowed to read them, it repairs the permissions (UAC prompt).
3. **Hub and supervisor** are restarted. If an AI request is running, the old hub stays on and you get a note.
4. **Tablets:** the launcher app on all connected devices that already have it, each in its operating mode. If a tablet has been off
   for a while, it first catches up on its Play Store updates; the installation then waits a few minutes.

Also possible: `-SkipDownload` (only roll out what is in the folder), `-SkipTablet`, `-SkipSensors`, `-Serial <no>`, `-Apk <path>`. If the script
reports a different key (self-built app against release), remove the app on the tablet first, then set it up again with `einrichten.bat`.

## After installation
- Tray icon: choose the mode on the tablet, allow the game view over Wi-Fi, open the [window on the PC](guide.en.md#window-on-the-pc) and the panel editor, quit.
- Update: double-click **`update.bat`**, see [Update](#update).
- Restart the hub (after changes to `config.json` or to the code in `bridge/`): `python -m bridge.restart` in the project folder. The tablet
  is connected again after a few seconds. This only works with autostart, otherwise quit and start it again.
  While an AI request is running the hub refuses; run the command again once the answer is there.
  After an update by hand (without `update.bat`), also end and start the scheduled task "Tablet Deck Bridge" once, so that the supervisor reloads.
- Logs: `bridge.log`, `supervise.log` in the project folder.
- Remove autostart: `scripts\install-autostart.ps1 -Remove`. Remove everything: [Uninstall](#uninstall).
- **Generate automatically:** "Automatic …" in the editor builds a panel from a template and your key bindings. You
  can choose the layout (areas in a grid like the cockpit, or simple tiles) and optionally "leave out what is already
  on a joystick/HOTAS or gamepad" (default off).
- **AI (optional, Anthropic/Claude or OpenAI):** provider, key and (for OpenAI) model under ⚙ Settings. "Search with
  AI" finds controls pages on the web; every key is then confirmed on the page by the page reader. "Automatic … →
  Generate with AI" designs a panel for games without a template. The AI only selects and structures actions; it never
  invents keys (they come from your bindings, otherwise you enter them). "View and adjust the prompt" shows the fixed
  part (rules, in German) and an editable design part. Open **⚙ Settings** at the top right of the editor and enter your
  own API key (console.anthropic.com → API Keys; every generation costs a little API credit). "Check" tests it free of
  charge, "Remove" deletes it. It is only stored in `secrets/anthropic.key` or `secrets/openai.key` (not in Git, not in
  the zip, never in the log).

## Settings (`config.json`)

| Field | Default | Meaning |
|---|---|---|
| `language` | `"en"` | language of editor, tablet and tray menu, `en` or `de`. Set it with Editor → ⚙ Settings → Language or `install.ps1 -Language de`, see [Language](#language) |
| `tablet_modes` | – | operating mode per serial number, e.g. `{"ABC123": "companion"}`; overrides `tablet_mode` for this device |
| `tablet_mode` | `"home"` | `"home"` = home screen mode (rooted tablet, the launcher replaces the Android home screen), `"companion"` = companion mode without root. Invalid values count as `home` (with a log entry). Set it with `install.ps1 -Companion` or manually |
| `tablet_rotation` | `1` | fixed orientation (0–3 like Android's `user_rotation`). spacedesk turns on auto-rotation with portrait when it starts: the launcher restores the orientation as soon as it is in front (needs `appops … WRITE_SETTINGS allow`, set by `setup-launcher.ps1`), the bridge also checks every 30 s. `null` = leave alone |
| `spacedesk_usb` | `false` (with `-Spacedesk`: `true`) | switch the tablet to MTP+ADB on connect so the spacedesk driver can take over. The tablet then appears as a device in Explorer |
| `spacedesk_silence` | `false` (with `-Spacedesk`: `true`) | hide the dialog "spacedesk Connection Notification", which otherwise appears in the middle of the main monitor every time the tablet is connected |
| `web` / `web_proxy_port` | `true` / `8766` | web tile: internet for the tablet through a proxy of the bridge (via USB). Only the public internet is reachable, not the home network or the PC |
| `wlan` | `{"enabled": true, "port": 8767}` | Wi-Fi access with TLS, see below |
| `wlan_games` | – | Game view (map, quests, chests, pictures) over Wi-Fi too, on by default. `false` = only over USB. Switch: tray icon → "Game view over Wi-Fi too" (takes effect at once) |
| `game_exes` | – | programs you linked to a game on the tablet (**Choose game** → **Assign …**), e.g. `{"mygame.exe": "gothic-1-remake"}` |
| `auto_modes` / `auto_default` | `[]` / `null` | switch the tablet mode based on running programs, e.g. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `tablet_sleep_with_pc` | `true` | turn off the tablet's screen when Windows shuts down or you sign out. It is woken on the next connection |
| `audio_output` | `{"avoid": "spacedesk", "prefer": null}` | if spacedesk makes its virtual speaker the default, the bridge switches back to `prefer` (without `prefer` it stays as it is), e.g. `"Speakers (Realtek USB Audio)"`. You find the device name in Windows Settings → Sound. If you switch to another device yourself, that is left alone |
| `headtracking` | – | fine-tuning, see [headtracking.en.md](headtracking.en.md#fine-tuning) |

Further fields are in the [README](../README.md#configuration).

## Wi-Fi (without cable)
Touchpad, sound, panel, PC stats and the web tile also work via Wi-Fi. spacedesk has its own Wi-Fi mode in its app.

**Set up**
1. Connect the tablet to Wi-Fi once: tile "Android" → Network & internet → Wi-Fi. You enter the password on the tablet
   yourself.
2. Connect the tablet via USB once: the bridge tells the launcher the PC's Wi-Fi address.
3. Unplug the cable: after about 9 s the launcher switches to Wi-Fi, the status dot turns **blue** (green = USB, red =
   disconnected). Cable back in: back to USB.
4. Recommended: give the PC a fixed IP in the router (DHCP reservation). The launcher only learns the address via USB.
   If it changes, it will not find the PC until the next USB connection.

**Security**
- Encrypted with TLS. For this the bridge creates its own CA in `tls/` once (not in Git). The APK does not contain it
  (one APK for all PCs): every time the tablet is connected via USB, the hub sends the public certificates (root and
  intermediate CA, never a key) to the launcher via ADB. Only the ADB shell may call this receiver. If `tls/` is
  deleted, a new CA is created; the tablet receives it the next time it is connected.
- Any PC for which you allow USB debugging on the tablet can set its own CA (it controls the tablet via ADB anyway). So
  only confirm USB debugging for your own PC.
- The launcher only checks the chain for the hub's Wi-Fi address (root, intermediate CA, IP address in the
  certificate). The web tile and all other connections only trust the system CAs.
- The intermediate CA may only certify private IP addresses (checked on the tablet). Even with its key, no other web
  pages can be forged.
- Without the pairing secret the bridge does not accept a control connection via Wi-Fi. Editor and sending are only
  reachable on the PC itself.
- Over Wi-Fi, pictures and texts the hub reads from the screen only go to paired devices, encrypted. Turn it off at the PC:
  tray icon → "Game view over Wi-Fi too"; they are then only available over USB.
- Via Wi-Fi the web tile goes directly to the internet. Devices in the home network (router, NAS, the PC) are blocked
  for the launcher, except for the hub port 8767 (module `hardening`).

**Windows Firewall**
The Wi-Fi access listens on TCP 8767. It only needs to be reachable in the **private** network. A suitable rule
(PowerShell as administrator):

```powershell
New-NetFirewallRule -DisplayName "Tablet Deck (WLAN)" -Direction Inbound -Action Allow -Protocol TCP `
  -LocalPort 8767 -Profile Private -RemoteAddress LocalSubnet -Program "C:\Python313\pythonw.exe"
```

`-Program` has to be the pythonw that runs the bridge (see the scheduled task "Tablet Deck Bridge"). Alternatively leave
out `-Program`; port, `Private` and `LocalSubnet` already narrow it down.

If you once confirmed the Windows dialog "allow python.exe", there are already rules named "Python". They allow **any**
port, even in public networks. Check them and restrict them to "Private" (or delete them and use the rule above). As
long as they apply, the restricted rule above has no effect:

```powershell
Get-NetFirewallRule -DisplayName Python | Format-Table DisplayName, Profile, Action
Get-NetFirewallRule -DisplayName Python | Set-NetFirewallRule -Profile Private
```

## Sending web pages to the tablet
- Tray icon → "Send URL from clipboard to tablet"
- Command line: `python -m bridge.send https://…`
- Browser extension (Chrome, Edge, Firefox): right-click → "Send page/link/image to tablet" or the icon in the toolbar.
  Set up:
  1. Chrome/Edge: `chrome://extensions` or `edge://extensions` → developer mode on → "Load unpacked" → folder
     `extension`. Firefox: `about:debugging` → "Load Temporary Add-on" → `extension\manifest.json` (only stays until
     Firefox is restarted).
  2. Tray icon → "Copy key for browser extension", paste it into the extension's options. The key (`send.key`) only
     allows sending web pages, no keys or mouse.

The tablet then switches to the "Web" tile. You can also type an address there directly.

## Sharing as a zip
For others who do not clone the repo:

```powershell
python scripts\make_zip.py          # -> dist\TabletDeck-<git describe or date>.zip
```

The package contains all files managed by Git plus `android\build\tablet-deck.apk` (a warning if it is missing; run
`python android\build.py` first). Never included: `secrets\`, `tls\`, `*.key`, logs, caches, signing keys
(`*.keystore`), `tools\`, bookmarks and history (`bookmarks.json`, `web_history.json`), `sensors.json`, the PC-specific
`config.json` and `launcher.json` (the `*.example.json` files are included instead) and local development notes. A
checklist aborts the build if a file with a suspicious name (`*.pem`, `.env` …) or content (private key, `sk-ant-…`)
would end up in the package; only the file name and kind of finding are reported.

Recipient: unpack the zip, quick start above. The pairing secret (`secret.key`) and Wi-Fi certificate are created anew on
the recipient's PC.

## Uninstall
Double-click **`deinstallieren.bat`**, then delete the folder. Your own panels are in `profiles\`, back them up first if you need them. The script
- stops the hub, the supervisor, adb and the window on the PC and removes the autostart,
- removes the sensor helper (`C:\Program Files\TabletDeck\sensors` and its task) and the head tracking profile,
- unlocks folders that could only be deleted with administrator rights. Windows asks for administrator rights for this.

Python, spacedesk, PawnIO and opentrack stay, the commands to remove them are shown at the end. Remove the app on the tablet there under Settings, Apps.
Only look at what is running: `.\scripts\uninstall.ps1 -Check`.

## Troubleshooting
- **The hub does not start, `bridge.log` says `winerror 10013` or "Port 8765 ist gesperrt" (port is blocked):** another program uses the port, or Windows has
  reserved it for Hyper-V, WSL or Docker. This has nothing to do with the tablet. Run `einrichten.bat` again: it looks for a free port and enters it as
  `port` in `config.json`, for the web proxy as `web_proxy_port`. Nothing changes on the tablet, the hub redirects over USB. Only in the options of the
  browser extension for sending you have to enter the new port yourself. By hand: take a port from 8770 up (Tablet Deck itself uses 8765 to 8769), then
  `python -m bridge.restart`, or `Start-ScheduledTask -TaskName "Tablet Deck Bridge"` if the hub is not running.
- **Wi-Fi port 8767 in use or blocked:** the script does not change this one because firewall rules depend on it. Close the other program;
  `Get-NetTCPConnection -LocalPort 8767 -State Listen | % { Get-Process -Id $_.OwningProcess }` shows which one it is. If nothing is shown, Windows has probably
  reserved it (`netsh int ipv4 show excludedportrange protocol=tcp`). Then keep it free permanently in a PowerShell **as administrator**, which briefly cuts the
  network of WSL, Docker and virtual machines: `net stop winnat`, `netsh int ipv4 add excludedportrange protocol=tcp startport=8767 numberofports=1`,
  `net start winnat`.
- **Maps are not read ("0 of 1 maps read"), chests stay empty, `bridge.log` says `Der Hub darf tools\mapfollow nicht lesen` (hub may not read the folder), `Permission denied`
  or `module 'cv2' has no attribute 'setNumThreads'`:** the setup ran with administrator rights, and the hub, which runs without them, may not read the folders. Start
  `update.bat` and confirm the prompt for administrator rights. By hand in a PowerShell **as administrator** in the Tablet Deck folder:
  `icacls tools\mapfollow /reset /T /C /L /Q`, the same for `tools\reader`, then restart the hub.
- **`su` is denied** (`install-module.ps1` aborts): in the Magisk app under "Superuser" allow the entry "Shell".
- **Tablet is not detected:** `tools\platform-tools\adb.exe devices`. If it says `unauthorized`, confirm the dialog on
  the tablet.
- **APK installation: `splice failed: EINVAL`:** newer adb versions transfer via "Streamed Install", which fails on some
  tablets. `setup-launcher.ps1` then retries with `--no-streaming`; manually:
  `tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.
- **"Screen" stays black:** in the "spacedesk DRIVER Console", "USB Cable Android" has to be on under COMMUNICATION
  INTERFACES. Unplug the tablet and plug it in again.
- **PC sound comes out of the tablet:** check `audio_output.prefer`, it has to contain the exact device name.
- **State of the tablet in the log:** every 5 minutes the bridge writes to `bridge.log` how much memory is free and how
  long the tablet has been running, plus new Android events (restart `SYSTEM_BOOT`, crashes, hanging apps `…_anr`,
  system hangs `system_server_pre_watchdog`). On connect, the last three starts are listed there. Search for
  `Tablet <serial number>:`.
- **The tablet shows "disconnected" although `bridge.log` reports "per USB verbunden":** usually the WebView renderer
  hangs (after days of uptime with full memory). From 4.3 the launcher replaces it by itself after 60 s (at most twice
  per outage; visible with `tools\platform-tools\adb.exe logcat -s TabletDeck`: "Renderer wird beendet"). Otherwise
  restart the launcher app or the tablet. If it stays disconnected, it may be the bridge, e.g. if it rejects the control
  connection: check `bridge.log`.
- **The tablet does not go dark with the PC:** the supervisor log (`supervise.log`) says "Tablet … schlafen gelegt" (put
  to sleep). If it says "kein Tablet per USB/adb gefunden" (no tablet found), it was not connected via adb at shutdown.
- **The tablet shows portrait:** the launcher corrects this immediately when it is in front, the bridge after 30 s at
  the latest. Otherwise check `tablet_rotation` and `adb shell appops get app.tabletdeck.launcher WRITE_SETTINGS` (has
  to be `allow`, otherwise run `tablet\setup-launcher.ps1` again).
- **`config.json`/`launcher.json` are missing:** `python -m bridge.firstrun` creates them from the examples (the bridge
  does this at start as well). Broken files: delete them and have them created again.
- **Sensor values are missing:** `.\install.ps1 -Check`, section "Sensor helper"; mapping: [sensors.en.md](sensors.en.md).
- **Logs:** `bridge.log`, `supervise.log` in the project folder.
