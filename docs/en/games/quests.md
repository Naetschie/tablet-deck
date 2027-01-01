# Quests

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

**Hints** (need an [AI key](../use/ai.md)): **Give me a nudge** searches the web and shows only a small hint. **More** and **Show solution** reveal
one step more per tap; until then the rest stays on the PC. The sources are listed below. If the AI finds no source for the quest, it says
so. Only the name of the game and the journal entry go to the provider. You pay once per quest, 10 to 20 US cents in our test with Claude;
after that all three steps are stored. If the journal says more later, the quest offers to search again.
