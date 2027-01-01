# Restart and check the hub

- Tray icon: choose the mode on the tablet, allow the game view over Wi-Fi, open the [window on the PC](../use/pc-window.md) and the panel editor, quit.
- Update: double-click **`update.bat`**, see [Update](update.md).
- Restart the hub (after changes to `config.json` or to the code in `bridge/`): `python -m bridge.restart` in the project folder. The tablet
  is connected again after a few seconds. This only works with autostart, otherwise quit and start it again.
  While an AI request is running the hub refuses; run the command again once the answer is there.
  After an update by hand (without `update.bat`), also end and start the scheduled task "Tablet Deck Bridge" once, so that the supervisor reloads.
- Logs: `bridge.log`, `supervise.log` in the project folder.
- Remove autostart: `scripts\install-autostart.ps1 -Remove`. Remove everything: [Uninstall](uninstall.md).
