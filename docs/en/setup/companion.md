# Companion mode without root

The launcher app also runs as a normal app on a tablet without root and without replacing the home screen. The other
way of running it is called **home screen mode** and stays the default (`tablet_mode` = `home`).

**Requirements:** USB debugging turned on, the PC paired via adb (confirm "Allow USB debugging"), Python and adb
([Install](../start/install.md)). Root, Magisk and SELinux changes are not needed.

## Set up

```
.\install.ps1 -Companion
```
or only the tablet: `python android\build.py`, then `tablet\setup-launcher.ps1 -Companion`, and set
`"tablet_mode": "companion"` in `config.json` (`python scripts\set_config.py config.json companion`; back with
`home`). Without `-Companion` the value in `config.json` stays unchanged. The hub sends the operating mode to the app
when connecting; the app then turns its HOME entry off or on.

## Android 8 to 10 and Huawei

The app runs from Android 8 (in companion mode; tested with Android 8.0 on a
Huawei MediaPad M5 Lite 10 and with Android 10). EMUI only delivers messages from the
PC to the app (pairing, Wi-Fi certificate, operating mode) once it is allowed - otherwise `setup-launcher.ps1` aborts
with "Pairing failed … result=0". Before that, on the device: Settings → Battery → **App launch** → Tablet Deck to
"Manage manually", all three switches on. If the built-in WebView is old (Android 10: often version 83), update
"Android System WebView" in the Play Store (Android 8/9: Chrome, which provides the WebView there).
On Android 8 the PC cannot set the clock (the device gets the time itself when it has internet). On 8 and 9 the app
cannot terminate a hung WebView, it only reloads it.

## PIN or pattern on the device

The app sits in front of the lock screen and works without unlocking, including the
touchpad, web history and signed-in pages in Web and Maps. Everything else on the device stays locked.

## What is different

- The app is not a home screen: no `set-home-activity`, no home screen check, no return handle on top of other apps.
  When the tablet is connected, the hub starts it like a tap on the app icon.
- The script does not touch the lock screen, browser (`org.lineageos.jelly`) or fixed orientation via `settings`. The
  app still keeps the orientation itself (`WRITE_SETTINGS` is granted; also for the brightness slider).
- Without a connection to the PC (neither USB nor Wi-Fi) the app shows a notice after 60 s and closes 10 s later; "Keep
  open" resets the counter.
- The hub's adb part stays: `adb reverse`, proxy, orientation, clock, "stay awake while charging".

## What is missing without root

- The firewall module `hardening` (only outgoing traffic to the PC/internet via the proxy) and the battery module
  `chargectl` (charge limit) - `-Modules` is skipped with a warning in companion mode.
- Sleep and wake: via USB the hub does this through adb (`tablet_sleep_with_pc`). Via Wi-Fi it only works with root
  (module `hardening`); without root the PC's request has no effect (log entry only). The fallback "shut down after 5
  min without PC" is also missing.
- The home screen: the HOME button leads to the normal Android launcher, start the app via its icon.
