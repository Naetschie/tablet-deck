# Quests

Der Bereich **Quests** holt die Aufgaben aus dem Tagebuch des Spiels. Das geht in jedem Spiel, weil der Hub nur den Bildschirm liest.

1. Im Spiel das Tagebuch öffnen, am Tablet auf **Einlesen** tippen. Beim ersten Mal ziehst du am PC einen Rahmen um das Tagebuch,
   danach reicht der Tipp. In den Rahmen gehören die Liste und der Text der Quest, nicht der ganze Bildschirm. Fehlen Quests oder steht Falsches in der Liste,
   ziehst du ihn mit **Neuer Rahmen** unter der Liste neu.
2. Ist die Liste länger als der Bildschirm, scrollst du nach dem Tipp im Spiel weiter, mit kurzen Pausen: Der Hub liest mit, bis du am Tablet auf
   **Fertig** tippst, 20 Sekunden nichts änderst, das Tagebuch schließt oder das Fenster wechselst, höchstens 3 Minuten. Zwischenüberschriften wie „Main“ und „Side“
   gliedern die Liste auch am Tablet. Bekanntes wird ergänzt, nicht verdoppelt.
   Hat das Tagebuch mehrere Reiter, wechselst du dabei einfach. Schon Abgeschlossenes kommt nicht in die Liste, eine bekannte Quest wird dadurch abgehakt.
   Graut das Spiel Erledigtes nur aus (Skyrim), wähle es beim Einlesen kurz an, dann erkennt der Hub es.
3. **Texte der Quests:** Während der Hub mitliest, wählst du die Quests im Spiel nacheinander an, ein kurzer Halt je Quest genügt. Zeigt das Spiel die Einzelheiten neben
   der Liste, liest er sie von selbst mit, der Rahmen um die Liste genügt. Öffnet sich die Quest stattdessen an Stelle der Liste,
   tippst du dort noch einmal auf **Einlesen**. Lange Texte: weiterblättern und noch einmal einlesen.
   Überschneiden sich beide Seiten um ein paar Wörter, setzt der Hub sie zusammen.
   Vor den Aufgaben steht ein **Kästchen**, Erledigtes hat ein **Häkchen**, Gescheitertes ein **Kreuz**. Der Hub erkennt das am Zeichen im Spiel (leer oder abgehakt), daran, dass die Aufgabe durchgestrichen ist, oder bei
   Aufzählungspunkten an der Überschrift darüber, etwa „Offene Ziele“. Verrät das Spiel den Stand nicht, bleibt es beim Punkt oder beim reinen Text.
4. Steht eine Quest nicht mehr im Tagebuch, wandert sie beim Einlesen nach **Erledigt (n)**. Das passiert nur, wenn ihre Nachbarn im Bild
   direkt untereinander stehen. Hat das Spiel die Liste umsortiert oder war ein Teil nicht zu sehen, bleibt alles, wie es ist. **Rückgängig** holt sie zurück,
   und taucht sie wieder auf, kommt sie von selbst wieder. Alles andere, auch falsch Gelesenes, nimmst du mit **Erledigt** heraus.
   **Alle löschen** unter der Liste entfernt alle Quests, auch erledigte, etwa für eine andere Figur im selben Spiel.

**Ort setzen** gibt der Quest eine Nummer auf der Karte. Gelesen wird auf dem PC, das Bild wird danach gelöscht: mit RapidOCR, wenn es
eingerichtet ist (`.\install.ps1 -Reader`), sonst mit der Texterkennung von Windows. RapidOCR ist genauer, vor allem bei verzierten Schriften, braucht aber
ein bis zwei Sekunden je Bild. Das läuft im Hintergrund: Nach **Fertig** kannst du sofort weiterspielen, die Liste füllt sich von selbst.

**Hinweise** (brauchen einen [KI-Schlüssel](../use/ai.md)): **Schubs geben** sucht im Netz und zeigt nur einen kleinen Hinweis. **Deutlicher** und
**Lösung zeigen** verraten je Tipp eine Stufe mehr, vorher bleibt der Rest am PC. Darunter stehen die Quellen. Findet die KI keine Quelle zur
Quest, sagt sie das. An den Anbieter gehen nur der Name des Spiels und der Eintrag aus dem Tagebuch. Bezahlt wird einmal je Quest,
im Test mit Claude 10 bis 20 Cent; danach sind alle drei Stufen gespeichert. Steht später mehr im Tagebuch, bietet die
Quest an, neu zu suchen.
