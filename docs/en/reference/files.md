# Files in the project folder

These files control tiles, games and panels. You can edit all of them by hand.

## `launcher.json`

Tiles of the launcher. `web` with `path` (optionally `port` for another service on the PC, e.g. a
dashboard; the bridge forwards it via adb), `app` with a package name, `browser` for other web pages. `"start": true`
selects the tile at start, `"small": true` shows it only as an icon at the bottom of the bar next to the sound button
(in portrait only if space gets tight). Changes are applied live. The titles of the default tiles follow the language.

## `games.json`

Games with program names (`exe`, for detection), Steam AppID, order of the panels and map providers.
When a game is running, the panel tile shows the game view over USB and Wi-Fi (the three dots, **Open button panel**, lead to the key panels),
for Star Citizen, and over Wi-Fi if you turn the game view off there in the tray menu, the first button panel if there is one (switching by tab lasts until the next change of game);
`"game_panel": false` in config.json turns off the tile switch. Installed games without an entry (Steam, Epic, GOG
etc.) are looked up on Map Genie in the background and their maps are offered directly in the maps tile (result
cached for 30 days in `mapgenie_cache.json`). For this, the names of the installed games go to mapgenie.io (one
request per game and month).

Whether a game is a survival game (recipes and chests from the start), the hub finds out from the tags on Steam, once per game when it is first
shown or started (result in `gemerkt/spielarten.json`). **For this, the hub sends the game to Steam:** the Steam AppID if it is known, otherwise the name
of the game. To turn it off: Editor → Settings → **Kind of game**, or `"steam_kinds": false` in config.json; then only a built-in list of names counts.

## `profiles/<game>/<panel>.json`

A panel (title, pages, buttons), reloaded live. `key` = key combination (e.g.
`"LALT+F"`), `mode: "hold-confirm"` only fires after holding for `holdMs`. Buttons without a key are dashed. An old
`layout.json` (early versions) is imported as `profiles/star-citizen/main.json` on first start; otherwise the bundled
panel **Cockpit Live** is the default for Star Citizen (see [Cockpit Live](../star-citizen/cockpit-live.md)). Your own panels are never
translated; the examples in `profiles/` are labelled in German.

## `panels/<game>/<name>.json`

**Bundled** panels (in Git and in the zip, read-only). They appear with a lock in the
editor and on the tablet next to your own (`profiles/`), nothing is hidden; internally they are called
`<game>/std--<name>`. Editing is only possible via "Edit a copy" (saved as `<name>-eigen` in `profiles/`), so updates
never change anything of yours. If a game has panels of your own, your first one stays the default panel; a bundled one is
only the fallback. Buttons with `sc` get the real Star Citizen key binding when loading.
