# Contributing

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](CONTRIBUTING.md)

What helps most are **panels for games** and **dashboards for the PC stats**. Both are JSON files that the hub checks – no
programming needed.

## Panel for a game
1. Add the game to `games.json` (if it is not there yet): `id`, `name`, `exe` (program name of the game).
2. Create the panel: the easiest way is the panel editor (tray icon → "Open panel editor" → ⚙ Settings → "Edit button panels") or the generator
   ("Automatic …"; templates in `templates/<game-id>/`, semantic: areas → groups → actions without coordinates, format in
   `bridge/autolayout.py`; the auto layout does the arranging). The file is then in `profiles/<game-id>/<panel>.json`
   (your own panels). Bundled, read-only panels are in `panels/<game-id>/<name>.json` and are only maintained by the
   project; the hub shows them as "bundled" (lock), and they can only be edited as a copy. A contribution that should be
   bundled goes into `panels/`.
3. **Key bindings only from a source** – the default bindings of the game, the manual or the official site. Never guess.
   Please name the source in the pull request.
4. Check: `python scripts/check_contrib.py profiles/<game-id>/<panel>.json` (or `panels/…`)

### What is not allowed in contributed panels
A panel sends key presses to the window that is currently in front on the PC – normally the game. So that a panel from
someone else can do as little harm as possible:
- **no `api`** (actions through the game's interface) – only the bundled Cockpit Live may do that
- **no `open`** (opening programs, paths or web pages) – everyone adds that only for themselves
- **no system shortcuts** (Esc with a modifier, Alt+F4, Alt+Tab, Alt+Space). Buttons that only hold or toggle
  Ctrl/Alt/Shift (e.g. sprinting by holding Shift) are allowed, but are reported as a hint for the manual check
- **macros do not type anything:** at most 12 steps, one `text` step, two single character keys, Enter twice; `text` at
  most 60 characters, only letters, digits, spaces and harmless punctuation, no command names. Chat greetings like "o7"
  are fine, commands are not.

The check runs automatically for every pull request. It is a hurdle, not a guarantee: several buttons that the user presses
one after another can together do more than each one alone, and if another window has the focus (Explorer, browser),
ordinary shortcuts such as Ctrl+L or Del work there too. A pull request can also change code and the check itself.
**That is why every contribution is read by hand**, especially macros, `hold`/`toggle` and everything outside of
`panels/`, `profiles/` and `dashboards/`.

## Dashboard for the PC stats
Files in `dashboards/<name>.json`, structure and widget types in [Dashboards](docs/en/reference/dashboards.md).
Only use IDs that the sensor helper knows (`python -m bridge.sensors --list`). Check:
`python scripts/check_contrib.py dashboards/<name>.json`

## Not in the repo
- files from games (e.g. the Star Citizen default profile) – everyone generates those from their own installation
- your own settings (`config.json`, `launcher.json`, `sensors.json`), keys, logs

## Code
Python (hub), Java (launcher, without Gradle: `python android/build.py`), HTML/JS without frameworks. Before a pull
request: `python -m unittest discover -s tests -q`, for Java changes also `python scripts/check_android_api.py` (after the
build). Comments and logs are in German; issues and pull requests are welcome in German or English.

## Languages
The German text in the source code is the key, the translation is stored next to it; if it is missing, the German text
is shown.
- Pages (`web/**/*.js`): `T("Seite {0} löschen", title)`, entry in `bridge/lang/en.json` under `web`. The hub translates
  texts in the HTML and `content: "…"` in the CSS when serving them (`html`).
- Hub: messages stay German in the code, entry under `hub`; labels of bundled panels, templates and dashboards under
  `panels`.
- Launcher app: `Txt.t("…")` and `Txt.java`. Setup: `scripts/lang.en.json`. Extension: `extension/_locales/`.
- `tests/test_i18n.py` reports missing entries and wrong placeholders.

New language for hub, editor and tablet pages: copy `bridge/lang/en.json` to `bridge/lang/<code>.json`, translate the values
(the German keys stay) and add the code to `LANGS` in `bridge/i18n.py` and to the `langSel` list in
`web/editor/index.html`. The launcher app (`Txt.java`) and the setup script (`install.ps1 -Language`) currently know English
and German only.

Docs: every guide exists twice, `<name>.md` in German and `<name>.en.md` in English (the README the other way round:
`README.md` is English, `README.de.md` German). Please change both. `python scripts/screenshots.py` creates the pictures in
both languages, `tests/test_docs.py` checks links, anchors and pictures.

By contributing you agree that your contribution is licensed under the GPL-3.0 (see `LICENSE`).
