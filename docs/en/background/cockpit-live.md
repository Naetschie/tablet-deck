# How Cockpit Live is built

For anyone who wants to change the panel. How to use it: [Cockpit Live](../star-citizen/cockpit-live.md).

**Cockpit Live** (`panels/star-citizen/live.json`, view `web/sc/`) shows the state from the game ([telemetry](../reference/telemetry.md)) and
picks the matching page by itself: Combat, Flight, Takeoff & landing, Industry, On foot.

- The panel file has only one page with all actions (`"view": "sc-live"`); the view does the arrangement.
  The panel client (`web/app.js`) jumps to `/sc/` for this field. As with all bundled panels, buttons get their keys
  from the player's bindings (`sc`, see [Key bindings](../star-citizen/key-bindings.md)); the view reports unbound ones on tap ("no key bound"). The test
  `test_sc_live_view_actions_in_panel` checks that every action of the view is in the panel file.
- Design size 1152 × 800 pixels. The tablet WebView has a pixel density of 1.33 (only 866 × 600 CSS pixels), where the
  whole view is scaled down (`zoom`) instead of wrapped.
- Without the game, the view shows the telemetry status and the last matching page; the buttons still work.
  `/sc/?demo=kampf` (also `flug`, `landung`, `quantum`, `fuss` …; German for combat, flight, landing, quantum, on foot)
  shows sample data; taps then send nothing.
- All game buttons except the dangerous ones fire on touch (`SCUI.tap`), not via `click`: that would only come on release, be lost when the
  finger slips, and only come from the first finger. Tabs and menus stay with `click`.
- Telemetry arrives up to 5 times per second. While a finger is down, the view rebuilds nothing (otherwise taps and
  holds would be lost), afterwards it catches up with the latest state. Buttons are only rebuilt when their appearance
  changes. Without a connection a tap reports "no connection to the PC"; after every reconnect the view reloads the
  bindings.

## Deliberate decisions

- **Review 12860c3:** Values rounded to whole numbers stay floating-point numbers (`1234.0`) - the
  same for JSON and the display. A NaN from the game becomes `null` in `shield.faces` instead of shortening the list, so
  that the order front/back/left/right is correct.
- **Review 0f9de42:** While a finger is down, Cockpit Live merges telemetry updates. A warning that
  comes and goes during that time is missing from the fault log, and the time is that of the catch-up - in return no tap
  can be lost; a finger expires after 3 s, the display never hangs longer. There is no test with a sample XML for
  `--apply-game`; the output only counts entries actually written, and applying is checked by comparing with the backup.
- **Review ae3721e:** With "including" the data list in the README only names the personal values
  (location, contract, account balance, CrimeStat, body values); the full list is the [key table](../reference/telemetry.md#values). On a status
  change the log gives a short reason (kind of error), never values from the game.
- **Review 65143f2:** Portrait always means the phone page, even with a tablet mounted upright - a
  switch is only worth it once someone needs it. The phone layout was checked on the device (360 × 709 CSS pixels) with a
  screenshot; nothing is cut off.
- **Review 31619da:** The overlay "Quantum ready" still only checks the spool-up. Whether `qt.cal`
  reliably reaches 1 in the game has not been observed yet; only align it after testing in the game.
