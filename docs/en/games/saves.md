# Saved game backup

**Back up saved game** (three dots) copies the saves of the game shown to `sicherungen/<game>/<date-time>/` in the project folder,
for example before a risky moment or in games that delete your save when you die. It does not save inside the game: save
there first. The button shows how old the last copy is. The save is only read. The last 20 copies per game are kept, older ones are removed.
If the game is writing at that moment, the hub tries twice more and reports the error otherwise.

The button only exists for games whose location is listed in `spielstaende.json` and present on this PC:

| Game | Folder |
|---|---|
| Gothic 1 Remake | `%LOCALAPPDATA%\G1R\Saved\SaveGames` |
| Tainted Grail: The Fall of Avalon | `%USERPROFILE%\AppData\LocalLow\Questline\Fall of Avalon` (without `Logs` and `Unity`) |

Add more games there: game id (like the folder under `gemerkt`), `pfad` with environment variables and, if needed, `ohne`
for subfolders to leave out.

**Restoring is manual:** quit the game (for Steam or cloud saves also turn cloud sync off, otherwise it overwrites the files
again), rename or copy away the current save folder to be safe, then copy the content of the copy you want into the folder
from the table.
