# Install

Two ways, depending on the tablet:

- [**Companion mode**](../setup/companion.md): any Android tablet, without root. The launcher app runs as a normal app.
- **Home screen mode** (optional): rooted tablet (Lenovo TB-X505F with Magisk), the app replaces the Android home
  screen. See [Tablet as home screen](../setup/home-screen.md).

## Requirements

Windows 10/11, the tablet connected to the PC via USB, **USB debugging** turned on in the tablet's
developer options (confirm the dialog "Allow USB debugging" when connecting for the first time). If Python (3.11 or
newer) is missing, `install.ps1` installs it (winget, otherwise python.org): for all users with one UAC prompt,
because the sensor helper needs that; with `-SkipSensors` only for the current user.

## With the guided setup

This is the easiest way: [download](https://github.com/Naetschie/tablet-deck/releases/latest) Tablet Deck (**Source code (zip)**), unpack it and put the folder that contains `install.bat` in your user folder (e.g. `C:\Users\<name>\TabletDeck`) and double-click
**`install.bat`**, not via **Run as administrator**: the hub later runs without these rights. Where they are needed, Windows asks for them.
If Windows does not show file extensions, it is the file **install** of the type **Windows Batch File**.

In the user folder the hub can always write, under `C:\Program Files` never, and **Downloads** or OneDrive get cleaned up or synced. The guided setup first asks for the
language, explains every step, checks the connection to the tablet (developer options, USB debugging, permission
dialog), reads the tablet's data (Android, RAM, graphics, root) and then suggests companion or home screen mode and
[light mode](../setup/light-mode.md). It asks whether to set up the second screen, all PC stats, Star Citizen and
head tracking, and finally checks that the tablet contacts the PC. The same in PowerShell:
`.\install.ps1 -Interactive`.

Afterwards you see the tray icon on the PC and the app "Tablet Deck" on the tablet. Continue with the [first steps](first-steps.md).

## With one command

Without questions, in PowerShell in the project folder (or the unpacked zip, see [Sharing as a zip](../background/development.md#sharing-as-a-zip)):

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Companion
```

If the tablet should also serve as a second screen (spacedesk), add `-Spacedesk`. The script can be run as often as you like; it skips what
is already set up. `.\install.ps1 -Check` changes nothing and lists what is missing.

On the first run the script (or the first start of the bridge) creates `config.json` and `launcher.json` from
`config.example.json` and `launcher.example.json`. These two files belong to your PC and are not in Git; existing
files are never overwritten. The "Screen" tile only exists with `-Spacedesk`. The hub sends the Wi-Fi
certificate to the tablet every time it is connected via USB (see [Wi-Fi](../setup/wifi.md)).

## Where the app comes from

The launcher app is available as `tablet-deck.apk` in the
[GitHub releases](https://github.com/Naetschie/tablet-deck/releases). `install.ps1` downloads the APK matching the
version by itself if there are no build tools. It checks the SHA-256 checksum from the GitHub API and the certificate
in the signature block (`android\release-cert.sha256`, catches a wrong key); you are thereby trusting the releases of
this repo. Offline, for a version without a release (e.g. a zip of the current state) or when the GitHub API does not
respond (limit: 60 requests per hour): put the file into `android\build\` or pass it with `-Apk <path>`.

## Language

The interface is in English by default. Switch to German: Editor → **⚙ Settings** → Language, or
`install.ps1 -Language de`. The editor applies it immediately; after `-Language`, restart the bridge if it was already
running. The setting (`language` in `config.json`) applies to setup, editor, tablet and tray menu;
the browser extension follows the language of the browser. Bundled panels and dashboards are translated, your own keep
the labels you gave them. The launcher app takes the language from the hub (English until the first connection). Log
files are in German.
