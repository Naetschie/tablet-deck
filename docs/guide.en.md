# Guide: using Tablet Deck

<img src="bilder/flaggen/gb.svg" alt="" width="20"> **English** · <img src="bilder/flaggen/de.svg" alt="" width="20"> [Deutsch](guide.md)

Tablet Deck turns an Android tablet into an extension for your Windows PC: game panels with large buttons, touchpad,
sound and mixer, PC stats, maps and web pages. This guide covers everyday use; setup and troubleshooting are in
[install.en.md](install.en.md).

## Contents
1. [The bar on the tablet](#1-the-bar-on-the-tablet)
2. [Game panels](#2-game-panels)
3. [Touchpad and sound](#3-touchpad-and-sound)
4. [PC stats](#4-pc-stats)
5. [Editing panels (editor)](#5-editing-panels-editor)
6. [Generating a panel automatically](#6-generating-a-panel-automatically)
7. [AI (optional)](#7-ai-optional)
8. [Sharing your own panels](#8-sharing-your-own-panels)
9. [Maps](#9-maps)
10. [Reporting a problem](#10-reporting-a-problem)
11. [Sharing with friends](#11-sharing-with-friends)

---

## 1. The bar on the tablet
![Tablet Deck at a glance (montage with sample data)](bilder/en/tablet-gesamt.png)

1. **Tiles:** what is shown on the right
2. **Small icons:** touchpad, sound, settings, camera
3. **Connection** to the PC
4. **Content** of the selected tile, here the Star Citizen panel

The bar with the tiles is on the left of the tablet (configurable in `launcher.json`, created from `launcher.example.json` on first start):

| Tile | What for |
|---|---|
| **Screen** | only with `install.ps1 -Spacedesk`: tablet as a second screen (spacedesk via USB) |
| **Web** | web pages in the tablet browser; pages can be sent from the PC to the tablet |
| **Panel** | panel of the running game |
| **Maps** | game maps (Map Genie first, where available), see [Maps](#9-maps) |
| **PC stats** | CPU, GPU, memory, fans, FPS, see [PC stats](#4-pc-stats) |

Below are small icons (long press shows the name):

| Icon | What for |
|---|---|
| **Touchpad** | mouse, text and keyboard shortcuts |
| **Speaker** | opens the [sound panel](#sound-panel) |
| **Gear** | Android settings |
| **Camera** | head tracking on/off; only after setup with `-HeadTracking`, see [headtracking.en.md](headtracking.en.md) |
| **Half circle** | [brightness](#brightness) of the tablet (not on phones) |

`"small": true` in `launcher.json` decides which tiles are small. The dot at the bottom shows the connection (**USB** or
**Wi-Fi**). When a known game is running, the tablet switches to the panel tile by itself (games and program names in `games.json`). Over Wi-Fi, games without
a button panel only do this as long as you don't [turn off the game view there](install.en.md#wi-fi-without-cable).

### Window on the PC
The tablet's interface is also available as a window on the PC, for example on a second screen: right-click the tray icon →
**Open overview on the PC**. You don't need a tablet for it, but you do need Microsoft Edge (part of Windows) or Google Chrome.

- **Panel** shows the [overview](#layout) of the game, for Star Citizen the cockpit. When a game starts, the window switches there by itself.
- **PC stats** and **sound** work as on the tablet.
- **Maps** (↗) opens Map Genie in a second window. When you open the map in the game, it jumps to the same place and shows your
  [position](#9-maps), even without a tablet. It reads a new map once; the window has to be visible for a moment for that. This only works with Edge; with
  Chrome and for other map sites a normal tab opens.
- In the overview, the selected entry takes the place of the map; the button **Open map in browser** shows the map next to it. Numbers and markers only
  exist on the map on the tablet. You can show the hub your [marker](#9-maps) and your backpack here as well.
- **Web** (↗) opens a new tab.
- **Its own Edge profile:** the window shares nothing with your normal browser and does not sign in with your Microsoft account. Sign in to Map Genie there once.
  After an update, close all its windows once, otherwise the old map code stays loaded.
- **No buttons or macros:** a click into the window takes the focus away from the game, so the key would never arrive there. The cockpit is display only.
- **Capturing and reading** (quests, recipes) work while the game is running. The hub brings it to the front for that.

In the editor the window is called **gamingPC**. Set its color scheme and light mode under **⚙ Settings** → Devices, its tabs and fields under
**Layout**. It only runs on the PC itself, not on the network.

### Web
![Web tile with bookmarks, sent pages and history (examples)](bilder/en/tablet-web.png)

The start page shows bookmarks, pages sent from the PC and the history. A tap on ☆ turns an entry into a bookmark,
**Clear all** empties the history after holding for 1 second. You can enter an address at the top.

## 2. Game panels
### Pictures, notes and timer
While a game is running, the **Panel** tile shows the map and what you kept for it; without a running game, the last one
played counts. Star Citizen keeps its cockpit (see below).

![Game view, Overview tab: map with your own position, numbers and marks (made-up game)](bilder/en/spiel-uebersicht.png)

The map is on the left. It is the same one as in the **Maps** tile, and it [follows the game](#the-map-follows-the-game) here too.
The button at the bottom left opens it large, the funnel at the top opens and closes the filters of Map Genie. A tap on an entry opens it
as a popup on top of the map; the **X** or a second tap closes it. If the game has no Map Genie map, the entry fills the left side.

The list is on the right. The tabs above it only change the list:

- **Overview:** the fields you set up under [Layout](#layout). By default: **Backpack** and [quests](#quests) for survival games, otherwise
  quests and your **marks** on the map. The arrow in front of the title folds a field away and gives its space to the other one.
- [**Recipes**](#recipes): always there for survival games, otherwise once you have read a recipe.
- [**Chests**](#chests): only for survival games. Recipes and chests also take the place of the map.
- **Kept:** your pictures and notes, those near you first, **Done (n)** at the very bottom.
- [**Macros**](#macros)
- **Tabs of your own** that you create under [Layout](#layout). You can also change the order, names and size of all tabs there.

If the game has its own button panel, the three dots open it (**Open button panel**).
**Kept** leads back.

**Show another game:** three dots → **Choose game**, in the Star Citizen cockpit and on button panels a tap on the name at the top.
- Tab **Button panels**: a tap opens the buttons of the game. Tab **Function panels**: map, quests, recipes and chests.
- The choice only applies to this tablet and ends as soon as the next game starts.
- While another game is running you can only look: reading, macros and buttons are locked, **Back** leads to the running game.
- If the hub did not recognize your game, bring it to the front on the PC and open **Choose game**. The program is then shown at the top, **Assign …** links it
  to a game from the list. You can remove the link again at the very bottom.

The tools are below the list:

| Symbol | Function |
|---|---|
| Clock | Start a **timer**, the time left is shown next to it |
| **Keep** | Keep a book or puzzle from the screen |
| Pencil | Write a **note** on the PC |
| Three dots | **Choose game**, **New frame** for quests and **Keep**, [saved game backup](#saved-game-backup) |

#### Layout
You choose which tabs there are and what they show for each game in the editor on the PC, tab **Layout** (on the tablet: three dots →
**Set up on the PC**). Every click is saved at once and visible on the tablet, **Undo** takes it back.

![Editor, Layout tab: tab bar, split and preview](bilder/en/editor-layout.png)

**Tabs**
- **+** creates a tab of your own, for example “Farming” with map, recipes and backpack. You can have up to five.
- **Name, icon, ◀ ▶:** for every tab, including the built-in ones. The tile starts with the first one.
- **Hide:** five tabs fit side by side. Hide what you do not need, **Show** brings it back. Only the overview always stays.
- **Recipes, Chests, Kept and Macros** have a fixed arrangement and only a size. You can put their content into tabs of your own, though.

**Fields** in the overview and in your own tabs
- **Split:** one large field and one or two small ones beside it, plus the width and height of the small fields. Or **One field** across the full
  width, with tabs and tools as a bar above it, in portrait below it.
- **Content:** map (large field only), backpack, all chests, one particular chest, recipes, stock, quests, marks, kept items or macros,
  depending on what the game has.
- **Size:** 60, 75, 100 or 125 % per field. Smaller also means more icons per row. The map stays as it is.
- **Per tablet:** the layout applies to all tablets, or you pick a tablet on the left and give it its own. The preview has the shape of that
  tablet; the **Panel** tile must have been open there once. Whatever is locked does not fit there, with the reason next to it.
- **Quickly on the tablet:** a tap on the title of a field changes its content and size, on this tablet only. For the large field with the map:
  three dots → **Large field**; in the four fixed tabs you find the size there. **Back to the PC setting** undoes it, and so does the next change
  to this tab on the PC.
- All of this works the same over USB and Wi-Fi.

#### Places on the map
- **Numbers:** if you had the map open in the game no more than 15 minutes before keeping, the entry gets a number at that
  place and keeps it until it is done. A tap on the number or on the entry opens it.
- **Set place** or **Change place** sets the place by hand: tap the button, then the map. **Go to place** moves the map
  there.
- **Nearby:** if the hub knows your position (at most one hour old), entries around you come first (up to a tenth of the map width). Entries
  without a place follow, the rest is behind **Further away (n)**.
- **Marks** stay on the map in every tab. They are points of your own, for example for resources: tap **+** in the **Overview**, choose a name, then tap the map as often as
  you like and end with **Finish**. With **Custom name …** you tap the map once and type the name on the PC. The names you
  use most come first next time. Every name has its color, on the map and in the list. There, a tap on a name hides or
  shows all marks of that kind; a tap on a mark offers to delete it. On the map every mark is a small colored dot
  with its name. With many marks, the names are hidden while you are zoomed far out.
- Numbers and marks also appear in the **Maps** tile. The map page sees their number, name and place, never the text of
  your notes or your pictures.

#### Keeping and notes
- **Keep:** open a book, puzzle or map in the game and tap **Keep** on the tablet. The first time you draw a frame on the
  PC with the mouse; after that every tap captures the same area right away. **New frame** → **Keep** behind the three dots changes it, Esc cancels. The
  frame is stored per game. The first line of the picture becomes the title: the text recognition of Windows reads it on
  the PC, without internet. It does not always read ornate fonts correctly.
- **+ Page** adds the next page of a book to the entry shown; the list shows the number of pages. Swipe or use the arrows
  at the bottom of the picture to turn pages, use two fingers or a double tap to zoom.
- **Note** opens a small text field on the PC: Enter saves, Shift+Enter starts a new line. A note opens in the popup, long
  texts can be scrolled. **Edit** opens it on the PC again.
- **Done** takes the opened entry off the list, **Undo** brings it right back. Later you find it in **Kept** under
  **Done (n)**, where you can restore or delete it; **‹ Back** returns to the list.
- The **timer** (clock) keeps running on the PC even if the tablet shows something else, and reports with a sound on top of the game.
  Restarting the hub drops a running timer.
- **Over Wi-Fi** the game view works just the same, including macros and **Back up**. Pictures and texts from the screen go
  encrypted, and only to your paired tablets. If you don't want that, turn it off at the PC: right-click the tray icon →
  **Game view over Wi-Fi too**. The tile then only shows the button panels there.
- No keys are taken on the PC. Everything is stored in the `gemerkt` folder on the PC and is only visible on your paired
  tablets. In exclusive full screen the game can minimize while you draw the frame; borderless window helps.

#### Quests
The **Quests** area gets your tasks from the journal of the game. It works in every game, because the hub only reads the screen.

1. Open the journal in the game and tap **Read** on the tablet. The first time you draw a frame around the journal on the PC, after that
   the tap is enough. The frame should hold the quest list and the quest text, not the whole screen. If quests are missing or something wrong is in the list,
   draw it again with **New frame** below the list.
2. The overview in the game fills the list. If it is longer than the screen, tap once and then scroll in the game with short pauses: the hub reads
   along until you tap **Done** on the tablet, change nothing for 20 seconds, close the journal or switch windows, 3 minutes at most. Headings such as “Main” and “Side”
   structure the list on the tablet too. Known quests are completed, not doubled.
   If the journal has several tabs, just switch between them meanwhile. Quests already finished do not enter the list; a known one gets checked off.
   If the game only greys out finished quests (Skyrim), select them briefly while the hub reads, then it recognizes them.
3. **Quest texts:** while the hub reads along, select the quests in the game one after another, a brief stop at each is enough. If the game shows the details beside the
   list, the hub picks them up by itself, the frame around the list is enough. If the quest opens in place of the list, tap **Read** again
   there. Long texts: scroll on and read again. If both pages overlap by a few words, the
   hub joins them.
   Each task has a **checkbox** in front of it, finished ones have a **tick**, failed ones a **cross**. The hub takes this from the sign in the game (empty or ticked), from a struck-through line, and
   for bullet points from the heading above, such as “Active objectives”. If the game does not tell the state, you only get a dot or the plain text.
4. A quest that is no longer in the journal moves to **Done (n)** when you read the list. That only happens if its neighbours stand directly
   below each other in the picture. If the game sorted the list differently or a part was not visible, everything stays as it is. **Undo** brings it back, and if it
   shows up again, it returns by itself. Take everything else, misread entries included, off the list with **Done**.
   **Delete all** below the list removes all quests, completed ones too, for example for a different character in the same game.

**Set place** gives the quest a number on the map. Reading happens on the PC, and the picture is deleted afterwards: with RapidOCR if it is
set up (`.\install.ps1 -Reader`), otherwise with the text recognition of Windows. RapidOCR is more accurate, above all with ornate fonts, but takes one to
two seconds per picture. This happens in the background: after **Done** you can play on right away, the list fills by itself.

**Hints** (need an [AI key](#7-ai-optional)): **Give me a nudge** searches the web and shows only a small hint. **More** and **Show solution** reveal
one step more per tap; until then the rest stays on the PC. The sources are listed below. If the AI finds no source for the quest, it says
so. Only the name of the game and the journal entry go to the provider. You pay once per quest, 10 to 20 US cents in our test with Claude;
after that all three steps are stored. If the journal says more later, the quest offers to search again.

#### Recipes
For games in which you gather materials: what am I missing, and where do I get it? The game has to show **owned/required** as numbers next to
or below each material, for example 3/10. Checked with pictures of the workbench in Enshrouded and the building menu in Conan Exiles.

When crafting, **Conan Exiles** only shows what is required. There the hub itself counts what is in your backpack and your [chests](#chests), as far as
it has last seen them open. Checked in the inventory and at a workbench, with the game in English. A **?** means that this amount could not be read reliably.

Survival games such as Enshrouded, ARK or Project Zomboid have the **Recipes** tab from the start. In others it appears with the first recipe, or you
set **three dots** → **Kind of game** to **Survival**. The hub finds out which games belong to these from the tags on Steam, once per game; the first
time, the tab may therefore appear a few seconds later. You can turn this off on the PC in the editor under **⚙ Settings** → **Kind of game**. What you
choose yourself always comes first.

![Recipes tab: the open recipes on the left, the stock on the right (made-up game)](bilder/en/spiel-rezepte.png)

1. Open the recipe in the game, on the tablet tap **Check recipe** in the **Recipes** tab (or under the **three dots**). If
   several recipes are visible, the one your mouse points at in the game counts. In the window on the PC it is the place where the mouse last rested there.
   If the hub finds nothing, two buttons appear: **In the inventory** and **At the workbench**. Tap the one that fits and draw a frame around the recipe on the
   PC once; after that it reads both areas by itself. To redraw them: **three dots**.
2. On the left are all open recipes with what is missing, on the right the stock. Tapping a material switches to the map, hides everything else there and jumps to the nearest place if none is in view.
   Another tap shows everything again, **To the recipe** takes you back. Nothing changes in your Map Genie account.
3. **Done** takes the recipe off the list.

The **stock** builds up along the way: each recipe you read brings the current amounts, also for older recipes with the same material. If some
of it is in a [chest](#chests), the amount is shown below the material.

Map Genie is in English. If you play in another language, the panel offers **Search by the English name** (needs an [AI key](#7-ai-optional), about
1 US cent per recipe in our test with Claude). If the map still has nothing, **Ask the AI where** searches the web and names its source, which
costs as much as a [hint](#quests). Both are stored. The name of the game, the materials with their origin and the categories of the map go to
the provider.

#### Chests
What do I have, and which chest is it in? Open a chest in the game, that is all: the hub recognises it, reads the contents and keeps up when you move
things around. **Put a `#` in the name of your chests in the game and give each its own name**, such as `# Weapons 1` and `# Weapons 2`: that is how
the hub knows a chest is yours and which one it is. The backpack next to it counts as a chest. Needs [The map follows the game](#the-map-follows-the-game), checked in Enshrouded and Conan Exiles.

![Chests tab: a tap on a thing shows where it is (made-up game)](bilder/en/spiel-kisten.png)

- **Recently opened:** chests without a `#`, such as looted ones, only appear here. They count neither under **Everything** nor for recipes and
  disappear when the game ends. **Keep** makes one of them yours, also in games that have no names for chests. If it resembles one of your chests, the
  tablet asks whether it is that one. Chests that were in the list before stay, even without a `#`.
- **Everything** adds up the same things from all your chests, in alphabetical order and with a search field. Below it is each chest on its own.
- **Tap a thing:** a popup shows which chests hold it and how much. Tapping a chest there opens it.
- **Names** are only shown by the game in its hint window. Point at a thing briefly until the window is there (about 0.3 seconds) and move right on: reading
  happens in the background, the name appears a little later and counts for all chests. Until then you only see the picture.
- **The name decides:** if other players move things around, it is still the same chest. Use a word plus a number if needed (`# Wood 2`), a number alone
  (`# 1`) is usually missed when reading the screen. If two chests share a name, the list only has one of them. When the hub notices, it says **Name used twice**.
- **Renaming** a chest in the game is fine as long as its contents stay the same meanwhile: that is how the hub recognises it under its new name.
- **?** or **+** after an amount means that at least one number could not be read reliably.
- **Remove** deletes a chest that no longer exists in the game.
- **Show my backpack** is in the **Backpack** field and in the **Chests** tab once the hub has seen slots in the game but has never recognized the backpack. Leave your
  inventory open and tap the button, then on the still picture tap roughly on the heading first and exactly on it in the enlarged view. If the hub frames the right window,
  tap **Yes**. If it was the wrong one after all: tap the backpack in the **Chests** tab and **Remove**. The still picture stays in the memory of the PC until the hub
  recognizes the backpack or the game ends.
- **Clear all** below **Everything** forgets all chests, the backpack and the stock from the recipes, for example for a different character in the same game. Learned
  names and their icons stay.
- **Conan Exiles:** the backpack there carries the name of your character. The hub recognizes it as soon as you open your inventory or a chest with `#` in its name. The name label flickers
  in the game, so stay on a thing for about a second.

In Enshrouded the backpack is only read while a chest is open next to it, the action bar and the equipment never. No screenshots are kept, only the icons of the things are stored.
Everything stays on your PC, unless you [share your chests with friends](#11-sharing-with-friends) or [report a problem](#10-reporting-a-problem).

#### Macros
A macro is a sequence of keys, text, pauses and media keys that one tap runs once. The buttons are split into **For this
game** and **For all games**.

- You create, change and delete them on the PC in the [editor](#5-editing-panels-editor), **Macros** tab, with the same
  macro builder as for panel buttons. **Create on the PC** on the tablet opens that tab.
- The tablet only sends which macro to run. If the connection drops or you switch the view, a running macro is aborted;
  nothing stays pressed.
- They are stored in `makros.json` on the PC. Some games forbid macros, especially online.

#### Saved game backup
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

### Button panels
![Star Citizen panel Cockpit Live, Combat page (sample data)](bilder/en/panel-kampf.png)

- At the top is the game (tap the name = another game), next to it the panels of the game (if
  there are several) and below that the pages as tabs.
- Every button shows its function. A tap sends the **real key** from your bindings in the game to the PC; the game
  cannot tell it from the keyboard. The key combination is shown in the editor; on the tablet it only appears below the
  buttons if you want it: panel tile in `launcher.json` with `"path": "/?keys=1"` (remembered, `?keys=0` = off).
- **Areas** (Power, Systems, Weapons …) group buttons that belong together.
- Arrow buttons (▲ ▼ ◀ ▶) are pairs for more/less or forward/back.
- **Striped buttons** are guarded (e.g. self-destruct) and only fire after holding or a double tap.
- **Shields** in the Star Citizen panel: tap the side of the ship that should get more shield, "Balance" = evenly.
  Power buttons switch on with a tap and off by holding for 1 second.
- Dashed buttons have no key binding in the game; you can add the missing keys there.

**Star Citizen, Cockpit Live:** the page changes by itself with what you are doing in the game. The hologram in the
pictures is an invented ship; in use you see your own.

| | |
|---|---|
| ![Flight](bilder/en/panel-flug.png) **Flight** | ![Takeoff & landing](bilder/en/panel-start.png) **Takeoff & landing** |
| ![Industry](bilder/en/panel-industrie.png) **Industry** | ![On foot](bilder/en/panel-fuss.png) **On foot** |

In portrait on a phone, Cockpit Live shows a page of its own, meant to sit next to the HOTAS:

<img src="bilder/en/panel-handy.png" alt="Cockpit Live on a phone" width="280">

**Other games:** panels are not just for Star Citizen. For any game you can
[build one yourself](#5-editing-panels-editor) or [generate one automatically](#6-generating-a-panel-automatically).
Examples in the normal color scheme (the panels in `profiles/` are labelled in German; translated here for the pictures):

| | |
|---|---|
| ![DayZ, Combat page](bilder/en/panel-dayz.png) **DayZ**, combat | ![DayZ, Vehicle & menus page](bilder/en/panel-dayz-fahrzeug.png) **DayZ**, vehicle & menus |
| ![S.T.A.L.K.E.R. 2](bilder/en/panel-stalker2.png) **S.T.A.L.K.E.R. 2** | |

Some games only register a key after a minimum hold time (e.g. autoland in Star Citizen); the panel then holds it long
enough by itself. More about the Star Citizen bindings: [star-citizen.en.md](star-citizen.en.md).

## 3. Touchpad and sound
![Touchpad](bilder/en/tablet-touchpad.png)

- **Surface:** 1 finger moves, tap = click; 2-finger tap = right click, drag = scroll; 3 fingers = middle click;
  double tap and hold = drag. The hints disappear after the first touch.
- **Text field:** types text on the PC; below it are common shortcuts and arrow keys.

### Sound panel
![Sound panel on top of the game panel](bilder/en/tablet-ton.png)

The **speaker** at the bottom of the bar opens the sound panel on top of the current view (panel, map, web …). Tap it
again or tap outside to close it; that tap triggers nothing, and held keys stay held. Otherwise it closes by itself
6 seconds after the last touch; with the device list open it stays. The button is not available in the full-screen map
and on top of other apps (spacedesk).

- **Volume** of the PC and **mixer** per program, each with a mute button. If the PC is muted, the speaker in the bar is
  crossed out in red.
- **Output:** choose the playback device.
- **Playback:** quieter / previous / play or pause / next / louder.

### Brightness
The **half circle** at the bottom of the bar opens a slider for the brightness of the tablet, even without a connection to
the PC. It closes by itself 3 seconds after the last touch, otherwise like the sound panel. At the far left the screen
stays dimly lit. The slider turns off automatic brightness. In companion mode it only applies while Tablet Deck is in
front; the settings of the device (including automatic brightness) stay unchanged.

### Color scheme
On the PC, in the editor under **⚙ Settings → Devices**, you choose the **surface** (Default, Black, High contrast, HUD)
and the **accent** (Blue, Cyan, Violet, Pink, White) for each device. It takes effect immediately: bar, panel, touchpad,
sound panel, start page and the bundled PC stats dashboard. Warning, danger and OK colors stay the same in every scheme;
your own dashboards keep their colors. In Star Citizen the colors of the ship manufacturer are added; the checkbox
"Star Citizen: manufacturer colors" turns that off per device. An open map shows the new colors after the next change of tile.

## 4. PC stats
![PC stats: CPU, GPU, memory, motherboard](bilder/en/tablet-pc-werte.png)

Live values from the PC: load, temperatures, clocks, power, memory, network, fans and voltages, and FPS while gaming. All
sensors need the sensor helper with admin rights ([install.en.md](install.en.md#sensor-helper-pc-stats-with-admin-rights)).
You build your own dashboards in the editor under **Dashboards** ([sensors.en.md](sensors.en.md)).

## 5. Editing panels (editor)
The editor runs in the browser on the PC: tray icon of the hub → **Open panel editor**.
It opens with [**Layout**](#layout), the tabs and fields of the game view. You build button pages of your own under **⚙ Settings** → **Edit button panels**:

![Panel editor](bilder/en/editor.png)

- **Top:** choose game and panel, new panel (**+ Panel**), title, save.
- **Bundled panels** (with a lock) are read-only: **Edit a copy** creates a copy of your own. Updates only change the
  original, your copy stays.
- **Left, building blocks:** button, multi-state switch, slider, page link, macro, area, label; click to insert.
- **Left, game actions:** all actions of the game with their key from your bindings, searchable; "in panel" shows what is
  already there.
- **Center, preview:** drag buttons, resize them with the handles, double-click a free cell = new button. Select several
  with a frame or Shift/Ctrl+click, then align and distribute them.
- **Right:** properties of the selected button (label, action, key, look, guard) or of the page (tab, grid).
  **Rearrange** arranges a page by its areas.
- Buttons marked yellow share a key combination. This is only a hint, saving still works.

Panels are saved in `profiles/<game>/<panel>.json`; the tablet applies changes immediately.

The **Macros** tab manages the [macros](#macros) of the **Panel** tile: name, game (or all) and steps. The **Layout** tab puts together the
[tabs and fields](#layout) of the same tile.

## 6. Generating a panel automatically
**Automatic …** in the editor builds a panel from a template and your real key bindings.

![Dialog for generating a panel automatically](bilder/en/editor-automatisch.png)

1. **Bindings:** the hub finds the controls file of the game itself (game folder, Documents, AppData, Steam Cloud) and
   reports how many actions it has read. If it finds nothing, **Find bindings file (learning mode)** helps: change a key
   in the game and the hub recognizes the changed file. If the file is encrypted, the hub says so; then the keys of the
   template apply.
2. **Template:** choose a game template (which areas and actions) and select or deselect areas. Every template names its
   source.
3. **Get default keys from the web:** if there is no template, the hub looks for a controls page (e.g. Magic Game World,
   All Things How) or reads an address you paste and turns it into a template.
4. **Layout:** *Areas in a grid* (like the cockpit) or *Tiles* (simple, by group).
5. **Leave out joystick/HOTAS/gamepad** (optional): actions that are already on an input device do not go on the panel.
6. **Generate** shows a preview with a report, **Use as new panel** saves it.

Keys are never guessed: they come from your bindings, otherwise from the stated source of the template.

## 7. AI (optional)
Under **⚙ Settings** you can store an API key for **Anthropic (Claude)** or **OpenAI**. It stays on the PC (`secrets/`),
is never shown and costs a little credit with the provider per use.

- **Search with AI** (under "Get default keys from the web"): the AI looks for controls pages on the web. The hub then
  checks every reported key on the page itself; only what is confirmed goes into the template.
- **Create with AI:** the AI designs pages and areas for games without a template. You can adjust the editable part of the
  prompt; the keys still come from your bindings.
- **Hints for quests** in three steps, see [Quests](#quests).
- **Where to find materials**, see [Recipes](#recipes).

Everything else works just the same without a key.

## 8. Sharing your own panels
Your own panels are JSON files in `profiles/<game>/`. If you want to contribute one: rules and check in
[CONTRIBUTING.en.md](../CONTRIBUTING.en.md) (`python scripts/check_contrib.py <file>`).

## 9. Maps
![Maps tile with a S.T.A.L.K.E.R. 2 map from Map Genie](bilder/en/tablet-karten.png)

The **Maps** tile shows in-game maps from other providers. Choose game and map at the top left; reload and full screen are
at the top right (touching the map hides both). When a game is running, the tile jumps to its map.
When the map lies in the panel, **Reload** is at its bottom left: tap it if the map hangs or still shows the previous game.

- **Where the maps come from:** bundled games from `games.json`; for all other installed games (Steam, Epic, GOG …) the
  hub searches Map Genie in the background and offers every map directly, even if the game has a shorter name there (“Skyrim”).
- **Your own list:** in the editor under **Maps**, choose a game, add, rename and delete maps and sort them with ↑/↓ (the
  first one is shown first). **Search Map Genie** looks the game up again, **Show** opens a saved map on the tablet
  immediately, **Default** restores the bundled or found list. The list is saved in `maps.json` on the PC; `games.json`
  stays unchanged and may be overwritten by an update.
- **Heavy:** marks demanding 3D maps (e.g. the Ark Starmap). Devices in
  [light mode](install.en.md#light-mode-slow-tablets) do not choose them by themselves.
- The maps tile does not load ads and tracking services.
- **Map Genie:** both sidebars start collapsed so that the map is not covered. The small arrows at the top left and right
  open them; they then stay open until the map reloads.

### The map follows the game
When you open the map in the game, the maps tile jumps to the same place on Map Genie and shows you as a dot, with your
viewing direction where the game provides it. Setup: `.\install.ps1 -MapFollow`.

- **Which games:** all with a flat map that is drawn the same way on Map Genie. Tested with Tainted Grail: The Fall of
  Avalon (recognition), Gothic 1 Remake (in the game), Enshrouded and Conan Exiles (on pictures from the game). Rotating and tilted 3D maps (Skyrim) and maps drawn differently are not recognized.
- **The first time**, the tablet reads the maps of the running game once (about 10 to 40 seconds per map; with more than
  eight maps only the ones you open; faintly drawn maps like the one of Enshrouded are then read once more in finer detail, which takes a few minutes). Keep the map open while it does; in the panel it fills the whole view for that time. To read a map again, for example after a
  major map update: delete the file of the game in the `mapfollow` folder on the PC and restart the hub.
- **Missing maps** are shown in the selection at the top left: "1 of 4 maps read". **Read missing maps now** catches up, even if the game is not
  running. The tablet also continues by itself once you have not opened the map in the game for a minute.
- **Map key and your character** are set in `mapfollow.json`: the default is **M**. For games without their own entry, the
  map jumps to the visible section, without a dot.
- **Show my marker** is below the map in the panel as long as the hub cannot find you on the map in the game (in games whose marker it already knows, only after two
  attempts). On the still picture, tap roughly on your marker first, then exactly on it in the enlarged view, check that the circle is in the right place, and tap **Yes**.
  It applies the next time you open the map in the game. If the hub finds you, but in the wrong place, show your marker again: with the crosshair at the
  bottom left of the map in the panel. On the PC it is in the map window as well, a click brings the [overview](#window-on-the-pc) with the still picture to the front
  (without Edge: **Show my marker** below the entry there). Both appear once you have opened the
  map in the game. To make the hub forget all markers you have shown, delete `eigene.json` in the `mapfollow` folder on the PC and restart the hub.
- **A quick look is enough:** right after the key press the PC takes a short series of pictures and still evaluates them
  when the map is already closed again.
- **What is captured:** only the area of the game window (including overlays on top of it), only after you press the map key and only while the game is in front. The
  pictures stay in the memory of the PC and are discarded right away. Only the last pictures of each game that showed the map (three at most) stay there for **Show my marker** until the hub
  restarts; one of them is sent to the tablet only when you tap the button. In exclusive full screen they can be black;
  borderless window helps.

## 10. Reporting a problem
If something does not work, the hub puts together a report that helps to find the cause. To turn it on: in the editor under **⚙ Settings** → **Report a problem**.
After that, it is in the game view under the **three dots** → **Something not working?**, on the tablet and in the window on the PC. The Star Citizen cockpit does not have it.

1. Tap **Report a problem** and briefly describe what you did and what went wrong.
2. Below it is everything that will be sent, a tap shows the text. **The hub sends nothing without asking**, unless you turn that on for crashes (see below).
3. **Send**. Without a connection to the co-op server the button is called **Save as ZIP**.

- **It contains** the end of `bridge.log` and `supervise.log`, details about the version, Windows, screen and game, and the list of your chests in this game.
- **Replaced are** your name, the names of your devices, mail and network addresses, serial numbers and keys. **Names from the game stay**, such as those of your character
  or your chests: without them the cause often cannot be found. Look through the preview before you send it.
  What you write yourself is sent unchanged.
- **Picture of the game:** only if you add it, and only while the game is in front. In the window on the PC it is therefore usually missing. Nothing is replaced in the picture,
  it may show chat and names of other players.
- **Where it goes:** to the operator of the [co-op server](#11-sharing-with-friends) you are signed in to, where it is deleted after 30 days. For this, **Share with friends** has to be
  turned on and the server reachable. If that is not possible or the server does not accept it, for example after too many reports in one day, it is saved as a ZIP in the `meldungen`
  folder, and you can pass it on yourself.
- **Send crashes automatically:** a second switch next to it, off by default. If the hub restarts after a crash, it sends `bridge.log`, `supervise.log` and the details about the PC without asking,
  cleaned in the same way, at most once a day. Picture and chests are not included. Crashes from before you turned it on stay with you.

## 11. Sharing with friends
If you play together in one world, the hub keeps your [chests](#chests) in sync: everyone sees what the others have read, and the [recipes](#recipes) count it.
This is off by default.

**You need** a co-op server that one of you runs ([instructions, in German](../server/README.md)), and everyone needs a Discord account to sign in.

1. In the editor, turn it on under **⚙ Settings** → **Share with friends**, enter the address of the co-op server and **Sign in with Discord**. A page opens in the browser:
   it has to show the same number as the editor.
2. One of you creates a **New round** for the game and sends the **invite** to the others. They turn on **Share with friends**, paste it and click **Join**. The invite
   contains the address of the server, and signing in starts by itself.
3. The first round for a game is turned on right away. You can switch in the editor or on the tablet at the top of the **Chests** tab. **Alone** (in the editor **none**) turns it off.

- **Shared are** only chests with `#` in their name that the hub has seen completely while the round was turned on. The backpack and **Recently opened** stay with you.
- **Chests from before** are offered in the **Chests** tab: **Share all** or **Do not ask again**. Later you can share a single one with **Share** at the chest.
  This only covers the contents the hub saw last. What you open without the round after that stays with you, even if the chest has the same name.
- **From whom:** a chest that another player read last shows their name. If a chest has the same name for several of you, the newest contents count.
- **Remove** takes a shared chest off the list for everyone if the tablet asks **Delete for everyone?** first. With **Really delete?** it is only about your own list. **Clear all** only clears your own list, the chests of the round stay.
- **Bring back:** **Earlier** on a shared chest shows up to ten older states. Chests removed for everyone stay under **Removed for everyone** for seven days, five at most. Bringing back applies to
  everyone and only changes the list, not the game. Both need a connection to the co-op server.
- **Correct the name:** tap an item. Your name takes precedence over the one that was read, also for the others with the same game language. What they corrected themselves, they keep. **Not sure** means you read different names, or two
  icons have the same one. A tag such as **DE** means nobody has read it in your language yet.
- **Places on the map:** tap a marker or open a note with a place, then **Share with the round**. The others see it on their map, and with its text and your name in the **Kept** tab under
  **From other players**. If you change the note, it changes there, too. **Done**, deleting or **Stop sharing** removes it, even while the round is
  turned off. If you leave the round, your places and your backpack go with you. Apart from you, only whoever leads the round can remove it.
- **Show your backpack:** by default nobody sees yours. Turn it on in the **Chests** tab under **Backpacks of the round** with **Show**. The others see it as soon as you open your inventory after that with no slot covered, and they can
  only look inside: it does not count in their chests and recipes.
- **Share evenly:** below the backpacks, as soon as another player shows theirs. Choose who takes part and what you want to split: the list says in order who gives how much to whom, in as few handovers
  as possible. All of you open your inventory once before. It only covers things with a name that stack, for up to eight people. The hub does not know whether the other one has room.
- **Full round:** no more than 200 chests fit in. The tablet tells you, then remove some that no longer exist.
- **Is this the same thing?** is what the hub asks when two icons are almost the same. The answer **Yes** counts for everyone in the round.
- **A different world:** turn the round off before you play elsewhere. If a chest has the same name as one in the round but holds something completely different, it stays with you, and the
  tablet asks whether you are in the shared world right now. From two such chests on, the hub sends nothing at all until you answer.
  **It does not notice everything:** chests with new names or with fewer than three different things are sent without asking.
  - **Yes, the same world:** open the chest again, then it is sent. Whatever had not been sent before stays with you: the hub cannot know which world it came from.
    Chests you removed without a network have to be removed again, too.
  - **No, I am playing alone**, or you turn the round off without answering: everything unsent stays with you. If some of it was from the shared world while you had no network, open or remove it
    there again.
- **Covered places:** if a tooltip covers a place, the chest is sometimes sent only once that place has been visible.
- **Without a network** you see the last state of the round and how old it is. The hub sends new contents later.
- **Whoever created the round leads it:** invite, remove players, rename, delete. Everyone else can leave it.

**What the co-op server stores:** your Discord number, display name and language, when you were last there, the rounds, the shared chests with their latest states, shared places on the map with their note, your backpack while you show it, and the icons and
names of the things in them. Also your [reports](#10-reporting-a-problem), for 30 days. No email, and a picture of the game only
if you add one to a report. Players in your rounds see your display name, whether you
are online and when you were last there.

**Delete account** in the settings removes you there together with your reports and the rounds you created. Chests you shared in rounds of others stay there without your name.
