# Update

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
