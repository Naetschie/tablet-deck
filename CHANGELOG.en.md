# Changelog

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](CHANGELOG.md)

Versions before 5.7 are described in German only: [CHANGELOG.md](CHANGELOG.md).

## 6.8.1 – January 2, 2027

A small fix for Enshrouded.

### Chests
- **Backpack on the move:** in Enshrouded the hub now also reads your backpack when you only open the inventory. Until now it only noticed changes while a chest was open next to it. Looking for it takes slightly more processing time while you play.

## 6.8 – January 1, 2027

Sharing with friends is clearer, and the setup goes wrong less easily. Sharing has hardly been tried with real players yet, feedback is welcome.

### Share with friends
- **Chests, Backpacks, Swap:** in a round, the **Chests** tab has three views at the top. Until now the backpacks and **Share evenly** were at the very bottom, below all chests.
- **Backpacks** shows all of them side by side, yours first. A tap on an item tells you who has how many of it, even if you have none yourself.
- **Swap** shows large and with pictures who gives what to whom, and works it out again as soon as a backpack changes.
- **All backpacks** is also available as content for the overview and your own tabs.

### Game view
- **Layout:** single chests can no longer be chosen, with many chests the selection was confusing. Where you have already set one, it stays.

### Setup
- **New names:** `einrichten.bat` is now called `install.bat`, `deinstallieren.bat` is called `uninstall.bat`. If you unpacked the ZIP, the old files are still in the folder after the update. They keep working, you can delete them.
- **Do not start as administrator:** the setup and the update then stop right away and say why. The hub runs without these rights and could not read some files afterwards. Where they are needed, Windows still asks for them. If the update to this version already stops like this, start `update.bat` once more normally.
- **Folder without write access:** if the hub may not save anything in its folder, the setup says so right at the start and names a better place. Before, it stopped halfway through, or the hub did not start.

## 6.7 – January 1, 2027

Share with friends can do more now: places on the map, backpacks, sharing evenly and bringing back earlier states. This, too, has hardly been tried with real players yet, feedback is welcome.

### Share with friends
- **Correct the name:** tap an item in the **Chests** tab if its name is wrong or missing. Your name takes precedence over the one that was read, also for the others in the round.
  **Not sure** below it means you read different names, or two icons have the same one.
- **Earlier states:** on a shared chest, **Earlier** shows what used to be in it and brings it back. If someone removed a chest for everyone, it stays under
  **Removed for everyone** for seven days (at most five) and can be brought back as well.
- **Places on the map:** share a marker or a note with a place via **Share with the round**. The others see it on their map and in the **Kept** tab under **From other players**.
- **Backpacks:** in the **Chests** tab you can show your backpack to the others and look at theirs. By default nobody sees yours, and those of others do not count for you.
- **Share evenly:** if others show their backpack, the hub works out who gives what to whom so that everyone ends up with the same, in as few handovers as possible.
- Places and backpacks need an update of the co-op server by whoever runs it. Everything else also works with the server you have now.
- If the co-op server cannot be reached, the tablet says how old the last state is.

### Report a problem
- **Send crashes automatically:** a new switch under Editor → Settings, off by default. After a crash, the cleaned logs then go to the co-op server without asking.

## 6.6 – January 1, 2027

Share with friends: if you play together in one world, everyone sees the chests of the others. This is new and has hardly been tried with real players yet, feedback is welcome.

### Game view
- **The hub now recognizes survival games from their tags on Steam**, no longer only from a short list of names. No Man's Sky and Satisfactory, for
  example, now have recipes and chests from the start. For this, the hub sends the Steam number or the name of each game to Steam once. To turn it off:
  Editor → Settings → **Kind of game**. Your own choice under **Kind of game** still comes first.
- **Report a problem:** if something does not work, the hub puts together a report with the logs under the **three dots**. You see what is in it first and can add
  a few words. It goes to the operator of your co-op server; if you are not connected to it, it is saved as a ZIP in the `meldungen` folder. Off by default,
  to turn it on: Editor → Settings → **Report a problem**. The hub never sends a report on its own.

### Share with friends
- **Shared chests:** if you play together in one world, everyone sees what is in the chests of the others, and the recipes count it. For this, one of you creates a round
  and invites the others. You need a co-op server that one of you runs, and everyone needs a Discord account. Off by default, to turn it on: Editor → Settings →
  **Share with friends**. More in the [guide](docs/guide.en.md#11-sharing-with-friends).

## 6.5 – December 31, 2026

Conan Exiles is now properly supported: map, chests and recipes. Whatever the hub does not find by itself in a game, you show it once.

### Maps
- **New maps show up at once:** if the running game has no map yet and you add one in the editor, or the hub only finds it after the game has started, the
  panel and the maps tile show it right away. Before, this took a restart of the game. A map you have chosen yourself in the meantime stays.
- **Games with "Enhanced" in their name** are now also found on Map Genie without that addition, for example Conan Exiles Enhanced.
- **Conan Exiles:** the map shows your position and the direction you are facing, even if you are not in the middle of the map in the game.
- **Show my marker:** if the hub cannot find you on the map in the game, there is a button below the map in the panel. Tap your marker on a still picture,
  and the hub knows it for this game. As soon as your position is there, the button is gone.
  If it is in the wrong place, show your marker again with the crosshair at the bottom left of the map. Both also work in the window on the PC.

### Quests
- **Delete all** below the quests empties the list, for when you play a different character in the same game.
- **New frame** is now also below the quests. If the hub reads too little or something wrong, draw the frame around the journal again there.
  Behind the three dots it is now always there, before only after the first reading in the game on display.

### Recipes
- **Conan Exiles:** **Check recipe** reads recipes in the inventory, at the workbench and in the building menu (with the game in English). When crafting, the game only
  shows what is required: there the hub itself counts what is in your backpack and chests, and names the chest.
- **The mouse tells which one:** if several recipes are visible, the one your mouse points at in the game counts.
- **Two areas instead of one frame:** if the hub finds no recipe, you show it once where it is **in the inventory** and **at the workbench**. An earlier frame is kept.

### Window on the PC
- **Games with their own starter program** such as Conan Exiles are now brought to the front. Before, neither recipes nor quests could be read there from the overview.

### Chests
- **Conan Exiles:** chests and the backpack are read. The backpack carries the name of your character there, the hub recognizes it as soon as
  you open your inventory or a chest with `#` in its name.
- **Clear all** in the **Chests** tab forgets all chests, the backpack and the stock from the recipes, for when you play a different
  character in the same game. Learned names and their icons stay.
- **Show my backpack:** if the hub does not recognize your backpack, there is a button in the **Backpack** field and in the **Chests** tab. Tap its heading on a
  still picture, and the hub knows it for this game.
- A single 4 as an amount is read more reliably.

### Setup
- **Maps are not read, chests stay empty:** if you had started the setup with administrator rights, the hub was not allowed to read the image recognition and
  RapidOCR. `update.bat` repairs this, Windows asks for administrator rights once. New installations are no longer affected.
- **Uninstall:** `deinstallieren.bat` stops everything that is running and removes the autostart and the sensor helper. After that the folder can be deleted.

## 6.4 – December 30, 2026

The window on the PC now also shows your position on the map, and a port that is in use no longer stops the hub.

### Window on the PC
- **Your position on the map, even without a tablet:** **Maps** opens Map Genie in a second window that follows the map in the game.
- The window now runs in Edge with a profile of its own, separate from your normal browser. Sign in to Map Genie there once. Without Edge it uses Chrome
  as before, but without the position.

### Choose game
- **Button panels without a game entry** open again, tapping them did nothing. Their layout can be saved in the editor too.
- On the tablet, **Star Citizen** is now listed under "Button panels" only, it has no game view. In the cockpit the selection opens right there.
- On narrow phones the second tab no longer sticks out over the edge.

### Setup
- **Port in use:** if another program already used port 8765, the hub did not start. `einrichten.bat` now takes a free one, nothing has to be changed on the
  tablet. `bridge.log` names the program that is in the way.

### Updating
- Connect the tablet and double-click `update.bat`, it works without a tablet too. Nothing changed in the tablet app except the version number.
- If the hub does not start because its port is in use, `update.bat` finds a free one right away.

## 6.3 – December 30, 2026

The tablet's interface is now also available as a window on the PC, for example on a second screen.

### Window on the PC
- **The tablet's interface on the PC:** right-click the tray icon → **Open overview on the PC**. Game overview, Star Citizen cockpit, PC stats and
  sound in one window, even without a tablet. Needs Chrome or Edge.
- **Its own device in the editor:** "gamingPC" has its own layout, color scheme and light mode, like any tablet.
- Maps and Web open a normal browser tab. There are no buttons or macros, they would not reach the game.
- **Capturing and reading** also work from the window while the game is running. The hub brings it to the front for that.

### Updating
- Connect the tablet and double-click `update.bat`. Nothing changed in the tablet app except the version number.

## 6.2 – December 30, 2026

You now put together the game view yourself, with tabs of your own, and any game can be chosen by hand on the tablet.

### Layout and your own tabs
- **Put together your own overview:** in the editor on the PC, tab **Layout**. One large field and one or two small ones, for example the map on the left,
  the backpack at the top right and the quests at the bottom right. Width, height and content size have fixed buttons with a preview, and every change shows on the tablet at once.
- **Tabs of your own:** for example “Farming” with map, recipes and backpack. You choose name, icon and order, for the built-in tabs too. Hide what
  you do not need. Five tabs fit side by side, **Undo** takes back every step.
- **One field across the full width:** for example just the map or all chests. Tabs and tools then sit in a bar above it, in portrait below it.
- **Size per field:** 60 to 125 %, also for recipes, chests, kept items and macros. Smaller means more icons per row. The map stays as it is.
- **Per game and, if you like, per tablet:** the preview has the shape of the tablet. If one is too small, it picks the next size that fits by itself.
- **Quickly on the tablet:** a tap on the title of a field changes its content and size, there only. The arrow in front of it now folds it away.
- **New default:** survival games show backpack and quests in the overview instead of marks and quests.
- **Tidier editor:** it now opens with **Layout**. You find “Panels” under **⚙ Settings** → **Edit button panels**.
- “No connection to the PC” no longer covers the tabs in the game view.
- Fixed: the game view could stay empty after loading if the connection was up faster than the page.

### Choose game
- **Look at another game:** three dots → **Choose game**, in the Star Citizen cockpit a tap on the name at the top right. Until now there was no way from there to another game.
- **Two tabs:** **Button panels** opens the buttons of a game with one tap, **Function panels** the view with map, quests and chests. Until now the
  only way to the buttons was at the bottom of the game's menu.
- The choice applies per tablet until the next game starts. While another game is running, reading, macros and buttons are locked.
- **Game not recognized?** The list names the program in front on the PC and links it to a game permanently if you like.

### Wi-Fi
- **Game view over Wi-Fi on by default:** Until now you had to turn it on at the PC first. It is still only visible on paired tablets, encrypted.
  **After the update this applies to you too** if you never turned it on, or turned it off again. To turn it off: right-click the tray icon →
  **Game view over Wi-Fi too**.

### Updating
- `update.bat` asks for the USB cable right after the download if no tablet is connected. Until now there was only a note at the end.

## 6.1.1 – December 30, 2026

The game view now works over Wi-Fi too, and the tablet switches to it by itself for every game.

### Game view
- **Over Wi-Fi too:** map, quests, recipes, chests, pictures, notes and macros. Off by default, so nothing from your screen goes over the network unasked.
  Turn it on at the PC: right-click the tray icon → **Game view over Wi-Fi too**. Only paired tablets can see it, encrypted.
- **A note instead of silence:** if it is off, the tablet tells you when a game starts why nothing switches.
- **The tile switches for every game:** until now the panel tile only came to the front for games with button panels, so not for Enshrouded.
- SteamVR and Wallpaper Engine no longer count as games.

### Maps
- **Ads on Map Genie:** the page’s ad script no longer loads, and the ad slots are hidden. This also uncovers the full list of categories on the left.

### Updating
- **Double-click `update.bat`:** gets the new version (Git clone or latest release), updates the PC and the launcher app on all connected
  tablets and restarts hub and supervisor, without setup questions. Settings and your own panels stay untouched.
- **This time still by hand:** with a Git clone, run `git pull`. Otherwise unzip the new version somewhere else and copy the contents of `tablet-deck-6.1.1`
  into your existing project folder, replacing files but leaving out the `profiles` folder (your panels are in there), and `games.json`,
  `mapfollow.json`, `spielstaende.json` and `dashboards` if you changed anything there. Then connect the tablet by
  USB and double-click `update.bat`. From the next version on, the double-click is enough.
- `einrichten.bat` now also runs without errors from a PowerShell 7 window.

## 6.1 – December 30, 2026

Quests, chests and the map are read more reliably, and the game view is tidier. Reading may now take a while without making you wait:
it runs in the background, and the tablet tells you what could not be read.

### Quests
- **More accurate reading:** RapidOCR is the new text recognition, offline on your PC. Set it up once with `.\install.ps1 -Reader` (takes up about 310 MB).
  Without it Windows keeps reading, with more mistakes on ornate fonts.
- **In the background:** after **Done** you play on right away or read the next thing.
- **More journals:** also those of Enshrouded and Hogwarts Legacy, several tabs as in Gothic and greyed-out entries as in Skyrim.
- **Collapse:** a tap on **Quests** or **Marks** collapses that section.

### Chests
- **Your own chests with `#`:** put a `#` in the name in the game, such as `# Weapons 1`. That is how the hub knows your chests, even if other players move
  things around. Chests without `#`, such as looted ones, only appear under **Recently opened**. Chests that were already in the list stay.
- **Faster:** pointing at a thing for about 0.3 seconds is enough. Up to 50 pictures wait to be read.
- Names are misread or missed less often, and the hub merges chests that were created twice.

### The map follows the game
- **Faster:** in Enshrouded usually after a good second instead of almost two.
- **More reliable:** the position is also right when zoomed far out, next to quest diamonds and with another player standing on you.
- The hub also finds maps if Map Genie uses a shorter name for the game ("Skyrim"). It cannot follow Skyrim's tilted 3D map.

### Game view and hub
- **New column:** tabs with icons, at the bottom the clock, **Keep** and a note, plus a soft transition to the map.
- **Restart:** `python -m bridge.restart` restarts the hub without a wait.

### Updating
- Update the project folder (`git pull` or a new zip), then run `.\install.ps1 -Reader` with the tablet on the USB cable: the launcher app is new.
  If you do not use the map position and chests yet, add `-MapFollow`.
- Then restart the PC once, otherwise the old hub keeps running.

## 6.0 – December 29, 2026

While a game is running, the panel tile becomes a companion: map, quests, recipes, chests, pictures and notes in one place. Map,
quests, recipes and chests are only ever read from the screen. Your key panels now open with the three dots at the bottom right
(**Open buttons**), **Kept** leads back. Star Citizen keeps its cockpit.

Checked in Tainted Grail: The Fall of Avalon, Gothic 1 Remake and Enshrouded. Other games draw their journal, map and chests
differently, feedback is welcome as an issue. The game view is only available over USB, over Wi-Fi the key panels stay.

### The map follows the game
- **Position:** when you open the map in the game, Map Genie on the tablet jumps to the same place, with your position and
  viewing direction where the game shows them. Set it up once with `.\install.ps1 -MapFollow` (downloads about 60 MB, takes up 180 MB).
- **Reading maps:** the first time, the tablet reads the maps of the game. The map menu shows missing ones and fetches them at the tap of a button.
- **Maps tile:** the side bars of Map Genie start collapsed. **Reload** also helps when a map fails the certificate check.

### Game view in the panel
- **Overview:** the map with numbers for what you kept and your own marks, next to it the quests.
- **Quests:** read from the journal, with texts and subheadings. Open tasks have a box, completed ones a check mark, failed ones
  a cross, even if the game strikes them through. With an AI key there are hints in three steps.
- **Recipes:** what is there, what is missing? A tap on a material shows only the places on the map where you find it.
- **Chests** (survival games, also needs `-MapFollow`): the hub reads opened chests and the backpack by itself. Everything together
  or per chest, with a search. A tap on a thing shows which chests it is in.
- **Kept:** save books and puzzles from the screen with one tap, plus notes and a timer.
- **Macros:** key sequences with one tap, per game or for all games, created in the editor.
- **Saved game backup:** a copy at the tap of a button, for now for Gothic 1 Remake and Tainted Grail.

Everything that is read stays on your PC in the `gemerkt` folder. Only the hints and the search for places ask the AI, and only when
you tap them. How to use it, with pictures: [guide](docs/guide.en.md#pictures-notes-and-timer).

### Updating
- Update the project folder (`git pull` or a new zip), then run `.\install.ps1` with the tablet on the USB cable: the
  launcher app is new. For the map position and chests, `.\install.ps1 -MapFollow`.

## 5.9 – December 28, 2026

The brightness of the tablet can now be changed directly in the bar.

### Tablet
- **Brightness:** the new half circle at the bottom of the bar opens a slider, even without a connection to the PC. At the
  far left the screen stays dimly lit. The slider turns off automatic brightness. In companion mode it only applies while
  Tablet Deck is in front and leaves the settings of the device unchanged. Phones do not get the button, there is not enough room in the bar.
- **Panels close by themselves:** the brightness 3 seconds after the last touch, the sound panel after 6 seconds. They stay
  open while a finger is down or the device list is open.

### Updating
- Update the project folder (`git pull` or a new zip), then run `.\install.ps1` with the tablet on the USB cable: the
  launcher app is new.

## 5.8 – December 27, 2026

Cockpit Live gets a system map, spoken callouts and new pages for quantum travel, landing and turrets, and it responds
much faster. The second screen (spacedesk) is now optional.

The new Star Citizen features have been checked with test data, but not yet fully in the game. Feedback is welcome as an issue.

### Star Citizen (Cockpit Live)
- **Faster response:** tabs switch on touch (measured on the tablet: 65 to 135 ms instead of about 560 ms), and switch
  states go to the tablet immediately instead of every 200 ms.
- **Quantum travel:** a large time to arrival on the way, plus speed, remaining distance and a progress bar with the
  starting point. At the end it says "Arrived" or "Jump interrupted".
- **Near the ground:** on approach below 5 km, height above ground, sink rate, time to the ground and landing gear, with warning colors.
- **Map** (off by default): a tab of its own with the star system, your location and distances, zoom with two fingers. The
  marker moves along during a jump. When turned on, the PC downloads location data from [UEX](https://uexcorp.space); nothing from the game is sent.
- **Travel time before the jump:** with the map turned on, estimated from your own jumps, per ship.
- **Callouts** (off by default): spoken hints in English for landing, quantum travel and combat, on the PC or on the
  tablet. Set them up in the editor under Settings.
- **Weapons and turrets:** a tap on "Weapons ready" shows every weapon. There is a separate page for the turret seat.
- **Range and earnings:** how long the hydrogen will last, how many jumps the quantum fuel is good for, and how your
  balance has changed since the game started.
- **Joystick check:** a notice if a joystick that is usually there is missing when the game starts, or if the order has changed.
- **Notices from the game log:** "Hangar ready" and "Quantum destination obstructed" (only with the game set to English).
- The hub now reads the telemetry whenever the game is running, even without an open panel. What is stored on the PC is
  described in [docs/star-citizen.en.md](docs/star-citizen.en.md).

### Setup
- **spacedesk only on request:** `install.ps1 -Spacedesk` sets up the second screen, `-RemoveSpacedesk` turns it off and
  disables the app on the tablet (where it uses about 250 MB of memory). If you already use it, you keep it.
- `-RemoveHeadTracking` removes head tracking. The way described until now, `-HeadTracking:$false`, fails when called with
  `powershell -File`.

### Hub
- **Button without effect:** after tapping a button while the PC was locked or the screen saver was running, that button
  could stay dead until the hub was restarted. A rejected key release (e.g. latched VoIP) is now caught up on.
- The hub also starts while Windows is not accepting input.
- Hold buttons with a minimum duration (`press_ms`) no longer get stuck when quickly pressed again.

### Updating
- Update the project folder (`git pull` or a new zip) and restart the hub.
- Apart from the version number, the launcher app is unchanged.

## 5.7.2 – December 26, 2026

Fix for the maps tile: swiping on Map Genie now works in the bottom left as well.

### Maps
- **Map Genie ignored swipes and taps in the bottom left:** with the sidebar collapsed, the page's empty, invisible ad
  slot was lying on top of the map there (about 15% of the area) and caught the touches. It now lets them through to the map.

### Updating
- Install the new launcher app. Nothing changes on the hub.

## 5.7.1 – December 23, 2026

Fixes for Star Citizen (Cockpit Live): buttons respond immediately, and the ship can still turn after NAV/SCM.

### Star Citizen
- **The ship could no longer turn after some buttons (e.g. NAV/SCM, cabin lights):** combinations assigned by the hub
  contained right Shift, which is "lock rotation" in the game. The hub no longer assigns them and replaces existing ones
  once the game is closed (only with automatic binding). A tap on right Shift helps right away.
- Cockpit Live: **buttons fire on touch, not on release.** Until now they arrived late by the length of the press and
  were lost if the finger slipped a little or another finger was already on the glass.
- Cockpit Live: **Flight Ready** also works when the power is already on; it then switches the thrusters on (with
  telemetry enabled in the game). In the game itself, Flight Ready only works while the power is off.

### Docs
- Architecture picture in the README, plus `docs/architecture.en.md` with processes, ports and modules in detail.

### Updating
- Update the project folder (`git pull` or a new zip), close Star Citizen and restart the hub.
- Apart from the version number, the launcher app is unchanged.

## 5.7 – December 21, 2026

Tablet Deck in English and German, with guides and pictures in both languages, and from Android 8.

### Tablet
- **From Android 8:** the app now also runs on Android 8 and 9 (previously from 10), tested with a Huawei MediaPad M5
  Lite 10. `scripts/check_android_api.py` reports calls that are too new for the oldest supported Android.
- Devices with a PIN or pattern: the PIN prompt no longer covers the panel.
- On battery the screen also stays on when the device is locked and when switching from USB to Wi-Fi.

### Language
- **Interface in English and German, English is the default.** This covers the tablet pages, launcher app, panel editor,
  tray icon, messages, bundled panels, templates and dashboards, and the setup. **If you come from an older version, you
  will see English after the update;** back to German: Editor → Settings → Language, or `"language": "de"` in
  `config.json`. Your own panels and dashboards keep their labels.
- The launcher app gets the language from the hub (install the new app for this, an older one stays German). If a game is
  in front or the camera is on, it switches afterwards.
- `install.ps1 -Language en|de`; the guided setup asks the first time. The browser extension (1.3) follows the language of
  the browser.
- Logs stay in German.

### Docs
- **All guides and pictures are available in English and German,** with a flag switch at the top of every page. The German
  README is now `README.de.md`. `scripts/screenshots.py` creates the pictures per language and no longer needs a running hub.
- Overview of the tablet with the bar, pictures of web, maps and PC stats, a second DayZ page; the tour only shows
  Cockpit Live.

### Panels and PC stats
- Example panels for Gears of War: E-Day (keys according to Magic Game World) and Hogwarts Legacy (labelled in German). Neither
  has been checked in the game, please compare them with your own bindings.
- English interface: short core names (`P3`) in the core clocks, source of the templates translated in the "Automatic" dialog.
