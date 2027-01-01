# Build and pass on

## Building the launcher yourself

`android\build.py` needs JDK 17 in `tools\jdk\jdk-17*` and the Android SDK in `tools\android-sdk` (platform
`android-36`, build-tools `36.0.0`). Neither is in Git. The sources are listed in [Convert the Lenovo Tab M10 HD](lenovo.md).

## Tablet side

- Build and set up the launcher: `python android/build.py`, then `tablet\setup-launcher.ps1`
- Magisk modules: `tablet\install-module.ps1 tablet\<module>\module -Reboot`
  - `chargectl`: keep the battery between 45 and 55 %
  - `hardening`: factory test services off, firewall against incoming connections
  - `selinux-fix`: prepared SELinux rules (the tablet still runs permissive, see [Convert the Lenovo Tab M10 HD](lenovo.md))
- Tools (JDK, Android SDK, platform-tools, firmware) live in `tools/` and are not in Git.

## Tests

`python -m unittest discover -s tests -q`, plus `python tests/smoke_bridge.py` against a running hub (only sends
buttons without a key). Recreate the pictures of the docs: `python scripts/screenshots.py`.
`python scripts/pruefstand.py` records a game window and replays it through the recognition of quests, chests and map (local only).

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

Recipient: unpack the zip, [Install](../start/install.md). The pairing secret (`secret.key`) and Wi-Fi certificate are created anew on
the recipient's PC.
