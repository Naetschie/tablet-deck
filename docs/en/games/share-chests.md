# Share with friends

If you play together in one world, the hub keeps your [chests](chests.md) in sync: everyone sees what the others have read, and the [recipes](recipes.md) count it.
This is off by default.

**You need** a co-op server that one of you runs ([instructions](../setup/koop-server.md)), and everyone needs a Discord account to sign in.

For **places on the map** and **backpacks**, the co-op server has to be at version 6.7 or later ([update](../setup/koop-server.md#update)). Everything else also works with an older one.

## Create a round

1. In the editor, turn it on under **⚙ Settings** → **Share with friends**, enter the address of the co-op server and **Sign in with Discord**. A page opens in the browser:
   it has to show the same number as the editor.
2. One of you creates a **New round** for the game and sends the **invite** to the others. They turn on **Share with friends**, paste it and click **Join**. The invite
   contains the address of the server, and signing in starts by itself.
3. The first round for a game is turned on right away. You can switch in the editor or on the tablet at the top of the **Chests** tab. **Alone** (in the editor **none**) turns it off.

- **Whoever created the round leads it:** invite, remove players, rename, delete. Everyone else can leave it.
- **Full round:** no more than 200 chests fit in. The tablet tells you, then remove some that no longer exist.

While a round is turned on, the **Chests** tab has three views at the top: **Chests**, **Backpacks** and **Swap**. With a co-op server older than version 6.7 there are only the chests.

## Chests

![Shared chests in the Chests tab: the round and who is there at the top, below it the chests with the name of whoever read them last](../../bilder/en/teilen-kisten.png)

- **Shared are** only chests with `#` in their name that the hub has seen completely while the round was turned on. **Recently opened** stays with you, and so does the [backpack](#backpacks) unless you show it.
- **Chests from before** are offered in the **Chests** tab: **Share all** or **Do not ask again**. Later you can share a single one with **Share** at the chest.
  This only covers the contents the hub saw last. What you open without the round after that stays with you, even if the chest has the same name.
- **From whom:** a chest that another player read last shows their name. If a chest has the same name for several of you, the newest contents count.
- **Remove** takes a shared chest off the list for everyone if the tablet asks **Delete for everyone?** first. With **Really delete?** it is only about your own list. **Clear all** only clears your own list, the chests of the round stay.
- **Bring back:** **Earlier** on a shared chest shows up to ten older states. Chests removed for everyone stay under **Removed for everyone** for seven days, five at most. Bringing back applies to
  everyone and only changes the list, not the game. Both need a connection to the co-op server.

  ![Earlier states of a shared chest, each with a button to bring it back](../../bilder/en/teilen-frueher.png)

- **Correct the name:** tap an item. Your name takes precedence over the one that was read, also for the others with the same game language. What they corrected themselves, they keep. **Not sure** means you read different names, or two
  icons have the same one. A tag such as **DE** means nobody has read it in your language yet.
- **Is this the same thing?** is what the hub asks when two icons are almost the same. The answer **Yes** counts for everyone in the round.
- **Covered places:** if a tooltip covers a place, the chest is sometimes sent only once that place has been visible.
- **Without a network** you see the last state of the round and how old it is. The hub sends new contents later.

## Places on the map

![Places from other players on the map and in the Kept tab](../../bilder/en/teilen-stellen.png)

- **Places on the map:** tap a marker or open a note with a place, then **Share with the round**. The others see it on their map, and with its text and your name in the **Kept** tab under
  **From other players**. If you change the note, it changes there, too. **Done**, deleting or **Stop sharing** removes it, even while the round is
  turned off. If you leave the round, your places and your backpack go with you. Apart from you, only whoever leads the round can remove it.

## Backpacks

![All backpacks of the round side by side, yours first, next to them the list to choose from](../../bilder/en/teilen-rucksaecke.png)

- **Look at them:** **Chests** → **Backpacks** shows all of them side by side, yours first, with the time they were last read. A tap on a name shows only that one, the search covers all of them.
  A tap on an item tells you who has how many of it.
- **Show yours:** by default nobody sees yours. Turn it on below your name with **Show the others**. The others see it as soon as you open your inventory after that with no slot covered.
- **They do not count:** only your own backpack counts in your chests and recipes.
- **Next to the map:** in the [overview and in your own tabs](layout.md) there is the content **All backpacks** for this.

## Swap

![Share evenly: on the left the handovers in order, next to them who takes part and what is shared](../../bilder/en/teilen-verteilen.png)

- **Share evenly:** under **Chests** → **Swap**, choose who takes part and what you want to split. On the left you see in order who gives how much to whom, in as few handovers as possible.
  The others have to show their backpacks, and everyone has to have opened their inventory once.
- **All of you open your inventory once before.** If a backpack changes after that, the view works it out again by itself.
- **Limits:** it only covers things with a name that stack, for up to eight people. The hub does not know whether the other one has room.

## When you play in a different world

- **A different world:** turn the round off before you play elsewhere. If a chest has the same name as one in the round but holds something completely different, it stays with you, and the
  tablet asks whether you are in the shared world right now. From two such chests on, the hub sends nothing at all until you answer.
  **It does not notice everything:** chests with new names or with fewer than three different things are sent without asking.
  - **Yes, the same world:** open the chest again, then it is sent. Whatever had not been sent before stays with you: the hub cannot know which world it came from.
    Chests you removed without a network have to be removed again, too.
  - **No, I am playing alone**, or you turn the round off without answering: everything unsent stays with you. If some of it was from the shared world while you had no network, open or remove it
    there again.

## What the co-op server stores

**What the co-op server stores:** your Discord number, display name and language, when you were last there, the rounds, the shared chests with their latest states, shared places on the map with their note, your backpack while you show it, and the icons and
names of the things in them. Also your [reports](../use/report-problem.md), for 30 days. No email, and a picture of the game only
if you add one to a report. Players in your rounds see your display name, whether you
are online and when you were last there.

**Delete account** in the settings removes you there together with your reports and the rounds you created. Chests you shared in rounds of others stay there without your name.
