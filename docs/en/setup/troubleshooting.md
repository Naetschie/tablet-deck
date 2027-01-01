# Troubleshooting

## The hub does not start, port 8765 blocked

`bridge.log` says `winerror 10013` or "Port 8765 ist gesperrt" (port is blocked): Another program uses the port, or Windows has
reserved it for Hyper-V, WSL or Docker. This has nothing to do with the tablet. Run `einrichten.bat` again: it looks for a free port and enters it as
`port` in `config.json`, for the web proxy as `web_proxy_port`. Nothing changes on the tablet, the hub redirects over USB. Only in the options of the
browser extension for sending you have to enter the new port yourself. By hand: take a port from 8770 up (Tablet Deck itself uses 8765 to 8769), then
`python -m bridge.restart`, or `Start-ScheduledTask -TaskName "Tablet Deck Bridge"` if the hub is not running.

## Wi-Fi port 8767 in use or blocked

The script does not change this one because firewall rules depend on it. Close the other program;
`Get-NetTCPConnection -LocalPort 8767 -State Listen | % { Get-Process -Id $_.OwningProcess }` shows which one it is. If nothing is shown, Windows has probably
reserved it (`netsh int ipv4 show excludedportrange protocol=tcp`). Then keep it free permanently in a PowerShell **as administrator**, which briefly cuts the
network of WSL, Docker and virtual machines: `net stop winnat`, `netsh int ipv4 add excludedportrange protocol=tcp startport=8767 numberofports=1`,
`net start winnat`.

## Maps are not read, chests stay empty

The tablet says "0 of 1 maps read", `bridge.log` says `Der Hub darf tools\mapfollow nicht lesen` (hub may not read the folder),
`Permission denied` or `module 'cv2' has no attribute 'setNumThreads'`. The setup ran with administrator rights, and the hub, which runs without them, may not read the folders. Start
`update.bat` and confirm the prompt for administrator rights. By hand in a PowerShell **as administrator** in the Tablet Deck folder:
`icacls tools\mapfollow /reset /T /C /L /Q`, the same for `tools\reader`, then restart the hub.

## `su` is denied

`install-module.ps1` aborts: in the Magisk app under "Superuser" allow the entry "Shell".

## Tablet is not detected

`tools\platform-tools\adb.exe devices`. If it says `unauthorized`, confirm the dialog on
the tablet.

## APK installation: `splice failed: EINVAL`

Newer adb versions transfer via "Streamed Install", which fails on some
tablets. `setup-launcher.ps1` then retries with `--no-streaming`; manually:
`tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.

## "Screen" stays black

In the "spacedesk DRIVER Console", "USB Cable Android" has to be on under COMMUNICATION
INTERFACES. Unplug the tablet and plug it in again.

## PC sound comes out of the tablet

Check `audio_output.prefer`, it has to contain the exact device name.

## State of the tablet in the log

Every 5 minutes the bridge writes to `bridge.log` how much memory is free and how
long the tablet has been running, plus new Android events (restart `SYSTEM_BOOT`, crashes, hanging apps `…_anr`,
system hangs `system_server_pre_watchdog`). On connect, the last three starts are listed there. Search for
`Tablet <serial number>:`.

## The tablet shows "disconnected" although `bridge.log` reports "per USB verbunden"

Usually the WebView renderer
hangs (after days of uptime with full memory). From 4.3 the launcher replaces it by itself after 60 s (at most twice
per outage; visible with `tools\platform-tools\adb.exe logcat -s TabletDeck`: "Renderer wird beendet"). Otherwise
restart the launcher app or the tablet. If it stays disconnected, it may be the bridge, e.g. if it rejects the control
connection: check `bridge.log`.

## The tablet does not go dark with the PC

The supervisor log (`supervise.log`) says "Tablet … schlafen gelegt" (put
to sleep). If it says "kein Tablet per USB/adb gefunden" (no tablet found), it was not connected via adb at shutdown.

## The tablet shows portrait

The launcher corrects this immediately when it is in front, the bridge after 30 s at
the latest. Otherwise check `tablet_rotation` and `adb shell appops get app.tabletdeck.launcher WRITE_SETTINGS` (has
to be `allow`, otherwise run `tablet\setup-launcher.ps1` again).

## `config.json`/`launcher.json` are missing

`python -m bridge.firstrun` creates them from the examples (the bridge
does this at start as well). Broken files: delete them and have them created again.

## Sensor values are missing

`.\install.ps1 -Check`, section "Sensor helper"; mapping: [Sensors](../reference/sensors.md).

## Logs

`bridge.log`, `supervise.log` in the project folder.
