# Switches of `install.ps1`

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
| `-Companion` | companion mode without root: no home screen. Applies to the device being set up (`tablet_modes`); for the very first device also as the default for all (`tablet_mode`), with `-SkipTablet` only as the default |
| `-Interactive` | guided setup with explanations and connection test (like `einrichten.bat`); switches you pass (`-Companion`, `-Light`, `-Spacedesk`, `-RemoveSpacedesk`, `-SkipSpacedesk`, `-RemoveHeadTracking`, `-SkipSensors`) count as already answered |
| `-Update` | [update](../setup/update.md) without questions (like `update.bat`); `-SkipDownload` does not get a new version |
| `-Light` | [light mode](../setup/light-mode.md) for the connected device (slow tablets); restarts the bridge |
| `-StarCitizen` | set up Star Citizen: download StarBreaker, read key bindings from the game, packages for the holograms; later runs keep it up to date without the switch ([details](../star-citizen/key-bindings.md)) |
| `-BindKeys` | also bind missing keys in the game automatically (with a backup, never over existing ones) |
| `-Hud` | also the HUD look (surface HUD, accent cyan) for all devices without their own color scheme |
| `-MapFollow` | [maps tile follows the game](../use/maps.md#the-map-follows-the-game): image recognition (OpenCV) in `tools\mapfollow`, about 180 MB |
| `-Reader` | read [quests](../games/quests.md) more accurately: RapidOCR in `tools\reader`, about 310 MB. Without it Windows reads them |
| `-HeadTracking` | [head tracking with the tablet camera](../star-citizen/head-tracking.md): opentrack (UAC prompt) and its own Python environment in `tools\headtrack` (400 MB); later runs keep it up to date. `-RemoveHeadTracking` removes it |
| `-ListDevices` | show connected Android devices with serial number and model, change nothing |
| `-Serial <no.>` | only set up this device (additional device, several connected; without the switch the script asks) |
| `-Modules` | also the Magisk modules `chargectl` (battery 45–55 %) and `hardening`, then restart the tablet |
| `-Apk <path>` | install this launcher APK (e.g. `tablet-deck.apk` from the GitHub releases), is copied to `android\build\` |

## What the script does

## PC

1. Find Python 3.11 or newer and install the packages from `requirements.txt` (`pip --user`). If Python is missing, it
   is installed: via winget, without winget using the installer from python.org (locked against replacement until it
   starts, signature of the Python Software Foundation is checked). For all users (UAC prompt), with `-SkipSensors`
   only for the current user. No new terminal needed.
2. Download adb (Android platform-tools) to `tools\platform-tools` if missing. The Google signature of `adb.exe` is
   checked.
3. Only with `-Spacedesk` (or if already set up): install the spacedesk driver via `winget` and turn on "USB Cable Android". Windows asks for administrator rights.
   With `-StarCitizen` or `-HeadTracking` (or if already set up), StarBreaker and key bindings
   ([Key bindings](../star-citizen/key-bindings.md)) or opentrack and head detection
   ([Head tracking with the tablet camera](../star-citizen/head-tracking.md)) follow.
4. Set up autostart: scheduled task "Tablet Deck Bridge" at logon, with a supervisor that restarts it after a crash.
   Then start the bridge. On first start it creates `secret.key` (pairing).
5. Sensor helper for the PC stats (without `-SkipSensors`, see [Unlock all PC stats](../setup/sensor-helper.md)):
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
