# The tablet sleeps with the PC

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
