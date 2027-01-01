# What Tablet Deck reads and sends

Tablet Deck reads the screen, the controls files of your games and, for Star Citizen, its [telemetry](../reference/telemetry.md). Only what is listed here goes to the internet.

## What the hub reads from the screen

Except for Star Citizen there is no interface to the game. The hub therefore reads from the screen. By itself it only captures
the window of the game, and only while it is in front. After a tap on the tablet it brings the game to the front for this; if no known game
is running, it takes the window in front. It does not read the memory of the game and changes nothing in it.

| What | When | How |
|---|---|---|
| Map position | when you press the map key | image comparison (OpenCV) with the Map Genie map read earlier |
| Chests (needs OpenCV) | by itself, for survival games | grid, icons and amounts in the image, names through text recognition |
| Quests, recipes, kept pictures | after a tap on the tablet | Windows text recognition, without internet |

Images taken for reading are discarded afterwards. What stays in the `gemerkt` folder are the texts and lists, the pictures you keep
yourself and the icons of the things. Everything reaches the tablet over USB or Wi-Fi, over Wi-Fi encrypted and only on paired tablets. You can turn that off at the PC; then only the position goes over Wi-Fi. Something only goes to the
internet when you ask the AI (hints, places): then the name of the game, the text of the quest or
the materials of the recipe and the categories of the map, never an image. Separately, the hub asks Steam once per game for its tags
(`bridge/steamkind.py`, can be turned off): with the AppID, or with the name of the game if there is none. **Report a problem** (`bridge/report.py`, off by default)
sends logs, details about the PC, the list of chests, your own text and, if you want, a picture to the co-op server, but only after a preview and a tap on **Send**. Only if you turn on **Send crashes automatically**, the cleaned logs and the details about the PC go there after a crash without asking, without a picture or the list of chests, at most once a day. **Share with friends** (`bridge/koop.py`, `bridge/share.py`,
off by default) sends the heading and contents of the shared chests and the icons and names of the things in them there, also places on the map with their note if you share them, and your backpack as long as you show it (off by default). The hub keeps the state of a round separately in `gemerkt/<game>/runde/`, your own list stays as it is.

## What goes to the internet

| Where | What | When |
|---|---|---|
| mapgenie.io | names of the installed games, one request per game and month | in the background, for the [Maps](../use/maps.md) tile |
| Steam | AppID or name of the game | once per game, can be turned off under **⚙ Settings** → **Kind of game** |
| uexcorp.space (api.uexcorp.uk) | nothing from the game, only the download of places | only with the [system map](../star-citizen/map.md) turned on |
| Anthropic or OpenAI | name of the game and the text in question, never an image. If you look for default keys with **Search with AI**, the hub then downloads up to four pages that the AI found | only with your own [AI key](../use/ai.md) and after a tap |
| magicgameworld.com, allthings.how, space4games.com | name of the game; the hub then downloads the pages found | only if you get default keys from the web when [generating a panel](../panels/generate.md); with an address of your own only that page |
| your co-op server | shared chests and places, icons and names of the things (also corrected ones), your backpack while you show it, plus Discord number, display name, language and when you were there | only with [Share with friends](#what-the-co-op-server-stores) |
| your co-op server | report with logs and details about the PC | only with [Report a problem](../use/report-problem.md); without asking only if you turn that on for crashes |
| GitHub, winget, python.org, pypi.org, Google (adb, face model for head tracking) | only downloads of programs and packages | during setup and update |

What you open in the **Web** and **Maps** tiles is loaded from the internet, as in any browser.

## What the co-op server stores

The co-op server belongs to one of you ([instructions](../coop/server.md)). Tablet Deck does not run one itself.

| What | How long |
|---|---|
| Discord number, display name, last visit | until you delete your account |
| your language and the names of things that you read or corrected | until you leave the round; if you lead it, until it is deleted |
| rounds with their players, invitations only as a checksum | until the round is deleted |
| shared chests with their last ten states, icons of the things | until the round is deleted |
| shared places on the map with their note | title and note until you stop sharing the place. Its position on the map and your number on the server stay until the round is deleted at the latest, the others no longer see it |
| your backpack | while you show it |
| [reports](../use/report-problem.md): logs, details about the PC, the list of your chests, your text and, if you want, a picture of the game | 30 days |

- **Not included:** no e-mail and no Discord token. The server knows the key of your PC only as a checksum.
- **Players in your rounds see** your display name, whether you are online and when you were last there.
- **The operator can read everything** listed here, including the chests of every round and the reports. Backups and reports they downloaded may exist for longer. The log contains numbers of rounds and people, no names, addresses or keys. The server remembers IP addresses only while signing in, for ten
  minutes and only in memory.
- **Delete account** in the settings removes you there together with your reports and the rounds you created. Chests you shared in rounds of others stay there without your name.
