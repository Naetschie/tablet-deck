# Guide: Tablet Deck benutzen

<img src="bilder/flaggen/gb.svg" alt="" width="20"> [English](guide.en.md) · <img src="bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

Tablet Deck macht aus einem Android-Tablet eine Erweiterung für den Windows-PC: Spiel-Panels mit großen
Tasten, Touchpad, Ton und Mixer, PC-Messwerte, Karten und Webseiten. Dieser Guide zeigt den
Alltag; Einrichtung und Fehlersuche stehen in [install.md](install.md).

## Inhalt
1. [Die Leiste am Tablet](#1-die-leiste-am-tablet)
2. [Spiel-Panels](#2-spiel-panels)
3. [Touchpad und Ton](#3-touchpad-und-ton)
4. [PC-Werte](#4-pc-werte)
5. [Panels bearbeiten (Editor)](#5-panels-bearbeiten-editor)
6. [Panel automatisch erzeugen](#6-panel-automatisch-erzeugen)
7. [KI (optional)](#7-ki-optional)
8. [Eigene Panels teilen](#8-eigene-panels-teilen)
9. [Karten](#9-karten)
10. [Problem melden](#10-problem-melden)
11. [Mit Freunden teilen](#11-mit-freunden-teilen)

---

## 1. Die Leiste am Tablet
![Tablet Deck im Überblick (Montage mit Beispieldaten)](bilder/tablet-gesamt.png)

1. **Kacheln:** was rechts angezeigt wird
2. **Kleine Symbole:** Touchpad, Ton, Einstellungen, Kamera
3. **Verbindung** zum PC
4. **Inhalt** der gewählten Kachel, hier das Star-Citizen-Panel

Links am Tablet sitzt die Leiste mit den Kacheln (einstellbar in `launcher.json`, beim ersten Start aus `launcher.example.json` angelegt):

| Kachel | Wozu |
|---|---|
| **Bildschirm** | nur mit `install.ps1 -Spacedesk`: Tablet als Zweitbildschirm (spacedesk per USB) |
| **Web** | Webseiten im Tablet-Browser; Seiten lassen sich vom PC ans Tablet schicken |
| **Panel** | Spiel-Panel des laufenden Spiels |
| **Karten** | Spielkarten (Map Genie zuerst, wo vorhanden), siehe [Karten](#9-karten) |
| **PC-Werte** | CPU, GPU, Speicher, Lüfter, FPS, siehe [PC-Werte](#4-pc-werte) |

Darunter sitzen kleine Symbole (langes Drücken zeigt den Namen):

| Symbol | Wozu |
|---|---|
| **Touchpad** | Maus, Text und Tastatur-Kürzel |
| **Lautsprecher** | öffnet das [Ton-Feld](#ton-feld) |
| **Zahnrad** | Android-Einstellungen |
| **Kamera** | Headtracking an/aus; nur nach der Einrichtung mit `-HeadTracking`, siehe [headtracking.md](headtracking.md) |
| **Halbkreis** | [Helligkeit](#helligkeit) des Tablets (nicht auf Handys) |

Welche Kacheln klein sind, legt `"small": true` in `launcher.json` fest. Der Punkt unten zeigt die Verbindung (**USB** oder **WLAN**). Läuft ein bekanntes Spiel, wechselt das
Tablet von selbst auf die Panel-Kachel (Spiele und Programmnamen in `games.json`). Im WLAN gilt das für Spiele ohne Tasten-Panel nur,
solange du die [Spiel-Ansicht dort nicht ausschaltest](install.md#wlan-betrieb-ohne-kabel).

### Fenster am PC
Die Oberfläche des Tablets gibt es auch als Fenster am PC, etwa für den zweiten Bildschirm: Rechtsklick auf das Taskleisten-Symbol →
**Übersicht am PC öffnen**. Ein Tablet braucht es dafür nicht, wohl aber Microsoft Edge (gehört zu Windows) oder Google Chrome.

- **Panel** zeigt die [Übersicht](#layout) des Spiels, bei Star Citizen das Cockpit. Beim Spielstart wechselt das Fenster von selbst dorthin.
- **PC-Werte** und **Ton** funktionieren wie am Tablet.
- **Karten** (↗) öffnet Map Genie in einem zweiten Fenster. Öffnest du im Spiel die Karte, springt es zur selben Stelle und zeigt deine
  [Position](#9-karten), auch ohne Tablet. Eine neue Karte liest es einmal ein, dafür muss das Fenster kurz zu sehen sein. Das geht nur mit Edge; mit
  Chrome und bei anderen Kartenseiten öffnet sich ein normaler Tab.
- In der Übersicht steht an Stelle der Karte der gewählte Eintrag, der Knopf **Karte im Browser öffnen** zeigt sie daneben. Nummern und Marken gibt es
  nur auf der Karte am Tablet. Dein [Zeichen](#9-karten) und deinen Rucksack kannst du dem Hub auch hier zeigen.
- **Web** (↗) öffnet einen neuen Tab.
- **Eigenes Edge-Profil:** Das Fenster teilt sich nichts mit deinem normalen Browser und meldet sich nicht mit deinem Microsoft-Konto an. Bei Map Genie meldest du dich dort einmal neu an.
  Nach einem Update alle seine Fenster einmal schließen, sonst bleibt der alte Stand der Karte geladen.
- **Keine Tasten und Makros:** Ein Klick ins Fenster nimmt dem Spiel den Fokus, die Taste käme dort nie an. Das Cockpit zeigt deshalb nur an.
- **Merken und Einlesen** (Quests, Rezepte) gehen, solange das Spiel läuft. Der Hub holt es dafür nach vorn.

Im Editor heißt das Fenster **gamingPC**. Farbschema und Light-Modus stellst du unter **⚙ Einstellungen** → Geräte ein, Reiter und Felder unter
**Layout**. Es läuft nur auf dem PC selbst, nicht im Netz.

### Web
![Web-Kachel mit Lesezeichen, gesendeten Seiten und Verlauf (Beispiele)](bilder/tablet-web.png)

Die Startseite zeigt Lesezeichen, vom PC gesendete Seiten und den Verlauf. Ein Tipp auf ☆ macht einen Eintrag zum
Lesezeichen, **Alles löschen** leert den Verlauf nach 1 Sekunde Halten. Oben lässt sich eine Adresse eingeben.

## 2. Spiel-Panels
### Bilder, Notizen und Timer
Läuft ein Spiel, zeigt die Kachel **Panel** die Karte und das, was du dir dazu gemerkt hast; ohne laufendes Spiel gilt das
zuletzt gespielte. Star Citizen behält sein Cockpit (siehe unten).

![Spiel-Ansicht, Reiter Übersicht: Karte mit eigener Position, Nummern und Markierungen (erfundenes Spiel)](bilder/spiel-uebersicht.png)

Links steht die Karte, dieselbe wie in der Kachel **Karten**, und sie [springt auch hier mit](#karte-springt-mit). Der Knopf
unten links öffnet sie groß, der Trichter oben öffnet und schließt die Filter von Map Genie. Ein Tipp auf einen Eintrag öffnet ihn als
Popup über der Karte, das **X** oder ein zweiter Tipp schließt es. Hat das Spiel keine Map-Genie-Karte, steht der Eintrag groß links.

Rechts steht die Liste. Die Reiter darüber wechseln nur sie:

- **Übersicht:** die Felder, die du unter [Layout](#layout) einstellst. Ab Werk: bei Survival-Spielen **Rucksack** und [Quests](#quests), sonst
  Quests und deine **Markierungen** auf der Karte. Der Pfeil vor dem Titel klappt ein Feld zu, das andere bekommt den Platz.
- [**Rezepte**](#rezepte): bei Survival-Spielen immer da, sonst sobald du ein Rezept gelesen hast.
- [**Kisten**](#kisten): nur bei Survival-Spielen. Rezepte und Kisten nehmen auch den Platz der Karte.
- **Gemerkt:** deine Bilder und Notizen, in der Nähe Liegendes zuerst, ganz unten **Erledigt (n)**.
- [**Makros**](#makros)
- **Eigene Reiter**, die du unter [Layout](#layout) anlegst. Dort lassen sich auch Reihenfolge, Namen und Größe aller Reiter ändern.

Hat das Spiel ein eigenes Tasten-Panel, öffnen es die drei Punkte (**Tasten-Panel öffnen**).
**Gemerkt** führt wieder zurück.

**Anderes Spiel zeigen:** drei Punkte → **Spiel wählen**, im Star-Citizen-Cockpit und bei den Tasten-Panels ein Tipp auf den Namen oben.
- Reiter **Tasten-Panels**: Ein Tipp öffnet die Tasten des Spiels. Reiter **Funktions-Panels**: Karte, Quests, Rezepte und Kisten.
- Die Wahl gilt nur für dieses Tablet und endet, sobald das nächste Spiel startet.
- Läuft gerade ein anderes Spiel, kannst du nur ansehen: Einlesen, Makros und Tasten sind gesperrt, **Zurück** führt zum laufenden Spiel.
- Hat der Hub dein Spiel nicht erkannt, hol es am PC nach vorn und öffne **Spiel wählen**. Oben steht dann das Programm, **Zuordnen …** verbindet es mit
  einem Spiel aus der Liste. Ganz unten lässt sich die Zuordnung wieder lösen.

Unter der Liste stehen die Werkzeuge:

| Symbol | Funktion |
|---|---|
| Uhr | **Timer** starten, die laufende Zeit steht daneben |
| **Merken** | Buch oder Rätsel vom Bildschirm |
| Stift | **Notiz** am PC schreiben |
| Drei Punkte | **Spiel wählen**, **Neuer Rahmen** für Quests und **Merken**, [Backup vom Spielstand](#backup-vom-spielstand) |

#### Layout
Welche Reiter es gibt und was darin steht, stellst du je Spiel am PC im Editor ein, Reiter **Layout** (am Tablet: drei Punkte → **Am PC
einstellen**). Jeder Klick ist sofort gespeichert und am Tablet zu sehen, **Rückgängig** nimmt ihn zurück.

![Editor, Reiter Layout: Reiterleiste, Aufteilung und Vorschau](bilder/editor-layout.png)

**Reiter**
- **+** legt einen eigenen Reiter an, zum Beispiel „Farmen“ mit Karte, Rezepten und Rucksack. Bis zu fünf eigene gehen.
- **Name, Symbol, ◀ ▶:** gilt für jeden Reiter, auch für die mitgelieferten. Der erste ist der, mit dem die Kachel startet.
- **Ausblenden:** Fünf Reiter passen nebeneinander. Was du nicht brauchst, blendest du aus, **Einblenden** holt es zurück. Nur die Übersicht bleibt
  immer.
- **Rezepte, Kisten, Gemerkt und Makros** haben eine feste Aufteilung und nur eine Größe. Ihren Inhalt kannst du aber in eigene Reiter setzen.

**Felder** in der Übersicht und in eigenen Reitern
- **Aufteilung:** ein großes Feld und daneben ein oder zwei kleine, dazu Breite und Höhe der kleinen Felder. Oder **Ein Feld** über die ganze
  Breite, dann stehen Reiter und Werkzeuge als Leiste darüber, hochkant darunter.
- **Inhalt:** Karte (nur im großen Feld), Rucksack, alle Kisten, eine bestimmte Kiste, Rezepte, Bestand, Quests, Markierungen, Gemerktes oder
  Makros, je nachdem, was es bei dem Spiel gibt.
- **Größe:** 60, 75, 100 oder 125 % je Feld. Kleiner heißt auch mehr Symbole je Reihe. Die Karte bleibt, wie sie ist.
- **Je Tablet:** Das Layout gilt für alle Tablets, oder du wählst links ein Tablet und gibst ihm ein eigenes. Die Vorschau zeigt es im Format
  dieses Tablets; dafür muss die Kachel **Panel** dort einmal offen gewesen sein. Was gesperrt ist, passt dort nicht, der Grund steht dabei.
- **Schnell am Tablet:** Ein Tipp auf den Titel eines Felds wechselt Inhalt und Größe, nur auf diesem Tablet. Für das große Feld mit der Karte:
  drei Punkte → **Großes Feld**; in den vier festen Reitern steht dort die Größe. **Wieder wie am PC eingestellt** nimmt es zurück, ebenso die
  nächste Änderung dieses Reiters am PC.
- Alles gilt über USB und im WLAN gleich.

#### Orte auf der Karte
- **Nummern:** Hattest du höchstens 15 Minuten vor dem Merken die Karte im Spiel offen, bekommt der Eintrag dort eine Nummer.
  Er behält sie, bis er erledigt ist. Ein Tipp auf die Nummer oder auf den Eintrag öffnet ihn.
- **Ort setzen** bzw. **Ort ändern** legt die Stelle von Hand fest: Knopf antippen, dann auf die Karte tippen. **Zum Ort**
  setzt die Karte an die Stelle.
- **In der Nähe:** Kennt der Hub deine Position (höchstens eine Stunde alt), steht das Gemerkte aus deiner Umgebung oben (bis zu einem Zehntel der
  Kartenbreite). Einträge ohne Ort folgen darunter, der Rest steckt hinter **Weiter weg (n)**.
- **Markierungen** bleiben in jedem Reiter auf der Karte. Es sind eigene Punkte, zum Beispiel für Ressourcen: in der **Übersicht** auf **+** tippen, Namen wählen, dann beliebig oft auf die
  Karte tippen und mit **Fertig** beenden. Bei **Eigener Name …** tippst du einmal auf die Karte und schreibst den Namen am PC.
  Deine häufigsten Namen stehen beim nächsten Mal vorn. Jeder Name hat seine Farbe, auf der Karte wie in der Liste. Dort
  blendet ein Tipp auf den Namen alle Markierungen dieser Art aus und wieder ein, ein Tipp auf den Punkt auf der Karte bietet das Löschen an.
  Auf der Karte ist jede Markierung ein kleiner Farbpunkt mit ihrem Namen. Bei vielen Markierungen fehlt der Name, solange du weit herausgezoomt bist.
- Nummern und Markierungen stehen auch in der Kachel **Karten**. Die Kartenseite sieht davon Nummer, Name und Stelle, nie den Text
  deiner Notizen oder Bilder.

#### Merken und Notizen
- **Merken:** Buch, Rätsel oder Karte im Spiel öffnen und am Tablet auf **Merken** tippen. Beim ersten Mal ziehst du am PC
  mit der Maus einen Rahmen, danach nimmt jeder Tipp sofort denselben Ausschnitt. **Neuer Rahmen** → **Merken** hinter den drei Punkten ändert ihn, Esc bricht ab.
  Der Rahmen gilt je Spiel. Als Titel dient die erste Zeile des Bildes: Die Texterkennung von Windows liest sie auf dem PC,
  ohne Internet. Verzierte Schriften liest sie nicht immer fehlerfrei.
- **+ Seite** hängt die nächste Buchseite an den gezeigten Eintrag an; in der Liste steht die Seitenzahl. Wischen oder die Pfeile
  unten im Bild blättern, zwei Finger oder ein Doppeltipp zoomen.
- **Notiz** öffnet am PC ein kleines Eingabefeld: Enter speichert, Umschalt+Enter macht eine neue Zeile. Eine Notiz steht
  dann im Popup, lange Texte lassen sich schieben. **Ändern** öffnet sie wieder am PC.
- **Erledigt** nimmt den geöffneten Eintrag aus der Liste, **Rückgängig** holt ihn gleich wieder. Später findest du ihn in
  **Gemerkt** unter **Erledigt (n)**, kannst ihn zurückholen oder löschen; **‹ Zurück** führt zur Liste.
- Der **Timer** (Uhr) läuft am PC weiter, auch wenn das Tablet etwas anderes zeigt, und meldet sich mit Ton über dem Spiel.
  Startet der Hub neu, ist ein laufender Timer weg.
- **Im WLAN** geht die Spiel-Ansicht genauso, samt Makros und **Sichern**. Bilder und Texte vom Bildschirm gehen dabei verschlüsselt
  und nur an deine gekoppelten Tablets. Willst du das nicht, schalte es am PC ab: Rechtsklick auf das Taskleisten-Symbol →
  **Spiel-Ansicht auch im WLAN**. Dann zeigt die Kachel dort nur noch die Tasten-Panels.
- Am PC werden dafür keine Tasten belegt. Alles liegt im Ordner `gemerkt` am PC und ist nur auf deinen gekoppelten
  Tablets zu sehen. Im exklusiven Vollbild kann das Spiel beim Rahmenziehen minimieren, dann hilft randloses Fenster.

#### Quests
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

**Hinweise** (brauchen einen [KI-Schlüssel](#7-ki-optional)): **Schubs geben** sucht im Netz und zeigt nur einen kleinen Hinweis. **Deutlicher** und
**Lösung zeigen** verraten je Tipp eine Stufe mehr, vorher bleibt der Rest am PC. Darunter stehen die Quellen. Findet die KI keine Quelle zur
Quest, sagt sie das. An den Anbieter gehen nur der Name des Spiels und der Eintrag aus dem Tagebuch. Bezahlt wird einmal je Quest,
im Test mit Claude 10 bis 20 Cent; danach sind alle drei Stufen gespeichert. Steht später mehr im Tagebuch, bietet die
Quest an, neu zu suchen.

#### Rezepte
Für Spiele, in denen du Material sammelst: Was fehlt mir, und wo gibt es das? Voraussetzung ist, dass das Spiel neben oder unter jedem Material
**vorhanden/nötig** als Zahlen zeigt, zum Beispiel 3/10. Geprüft an Bildern der Werkbank in Enshrouded und des Baumenüs in Conan Exiles.

Beim Herstellen zeigt **Conan Exiles** nur, was nötig ist. Dort zählt der Hub selbst, was in deinem Rucksack und deinen [Kisten](#kisten) liegt; das
stimmt so weit, wie er sie zuletzt offen gesehen hat. Geprüft im Inventar und an der Werkbank, mit englischem Spiel. Ein **?** heißt: Diese Menge war nicht sicher zu lesen.

Survival-Spiele wie Enshrouded, ARK oder Project Zomboid haben dafür von Anfang an den Reiter **Rezepte**. Bei anderen kommt er mit dem ersten Rezept,
oder du stellst unter **drei Punkte** → **Art des Spiels** auf **Survival**. Welche Spiele dazugehören, sieht der Hub einmal je Spiel an den Tags bei
Steam nach; beim ersten Mal kann der Reiter deshalb ein paar Sekunden später erscheinen. Abschalten kannst du das am PC im Editor unter **⚙ Einstellungen** → **Art des Spiels**.
Was du selbst wählst, geht immer vor.

![Reiter Rezepte: links die offenen Rezepte, rechts der Bestand (erfundenes Spiel)](bilder/spiel-rezepte.png)

1. Rezept im Spiel öffnen, am Tablet im Reiter **Rezepte** (oder unter **drei Punkte**) auf **Rezept prüfen** tippen. Sind mehrere
   Rezepte zu sehen, gilt das, auf das im Spiel die Maus zeigt. Im Fenster am PC zählt die Stelle, an der sie dort zuletzt ruhte.
   Findet der Hub nichts, erscheinen zwei Knöpfe: **Im Inventar** und **An der Werkbank**. Tipp auf den passenden und zieh am PC einmal einen Rahmen um das Rezept;
   danach liest er beide Bereiche von selbst. Neu ziehen: **drei Punkte**.
2. Links stehen alle offenen Rezepte mit dem, was fehlt, rechts der Bestand. Ein Tipp auf ein Material wechselt zur Karte, blendet dort alles andere aus und springt zur nächsten Stelle, falls keine
   zu sehen ist. Noch ein Tipp zeigt wieder alles, **Zum Rezept** führt zurück. An deinem Konto bei Map Genie ändert das nichts.
3. **Fertig** nimmt das Rezept aus der Liste.

Der **Bestand** entsteht nebenbei: Jedes gelesene Rezept bringt die aktuellen Mengen mit, auch für ältere Rezepte mit demselben Material. Liegt
etwas davon in einer [Kiste](#kisten), steht die Menge unter dem Material.

Map Genie ist englisch. Spielst du auf Deutsch, bietet das Panel **Unter dem englischen Namen suchen** an (braucht einen
[KI-Schlüssel](#7-ki-optional), im Test mit Claude rund 1 Cent je Rezept). Steht auf der Karte trotzdem nichts, sucht **KI fragen, woher** im Netz und
nennt die Quelle, das kostet so viel wie ein [Hinweis](#quests). Beides wird gespeichert. An den Anbieter gehen der Name des Spiels, die Materialien mit
ihrer Herkunft und die Kategorien der Karte.

#### Kisten
Was habe ich, und in welcher Kiste liegt es? Öffne im Spiel eine Kiste, mehr ist nicht zu tun: Der Hub erkennt sie, liest den Inhalt und schreibt mit,
wenn du etwas umräumst. **Schreib im Spiel ein `#` in den Namen deiner Kisten und gib jeder einen eigenen**, etwa `# Waffen 1` und `# Waffen 2`: Daran erkennt
der Hub, dass sie dir gehört und welche es ist. Der Rucksack daneben zählt wie eine Kiste. Braucht [**Karte springt mit**](#karte-springt-mit), geprüft in Enshrouded und Conan Exiles.

![Reiter Kisten: Ein Tipp auf ein Ding zeigt, wo es liegt (erfundenes Spiel)](bilder/spiel-kisten.png)

- **Zuletzt geöffnet:** Kisten ohne `#`, etwa geplünderte Truhen, stehen nur hier. Sie zählen weder unter **Alles zusammen** noch bei den Rezepten mit und
  verschwinden, wenn das Spiel endet. **Behalten** macht eine davon zu deiner, auch in Spielen ohne eigene Kistennamen. Ähnelt sie einer deiner Kisten, fragt das
  Tablet, ob sie es ist. Kisten, die schon vorher in der Liste standen, bleiben auch ohne `#`.
- **Alles zusammen** zählt gleiche Dinge aus allen eigenen Kisten zusammen, nach dem Alphabet und mit Suchfeld. Darunter steht jede Kiste einzeln.
- **Tipp auf ein Ding:** Ein Popup zeigt, in welchen Kisten es liegt und wie viel. Ein Tipp auf die Kiste darin öffnet sie.
- **Namen** zeigt das Spiel nur im Hinweisfenster. Zeig kurz mit der Maus auf ein Ding, bis das Fenster steht (rund 0,3 Sekunden), und fahr gleich weiter: Gelesen wird
  im Hintergrund, der Name erscheint etwas später und gilt für alle Kisten. Bis dahin steht dort nur das Bild.
- **Der Name entscheidet:** Räumen Mitspieler um, bleibt es trotzdem dieselbe Kiste. Nimm ein Wort und bei Bedarf eine Nummer (`# Holz 2`), eine Nummer allein
  (`# 1`) übersieht die Texterkennung meist. Heißen zwei Kisten gleich, hat die Liste nur eine davon. Merkt der Hub es, steht dort **Name doppelt vergeben**.
- **Umbenennen** im Spiel ist kein Problem, solange der Inhalt dabei gleich bleibt: Daran erkennt der Hub die Kiste unter ihrem neuen Namen.
- **?** oder **+** hinter einer Menge heißt: Mindestens eine Zahl war nicht sicher lesbar.
- **Entfernen** löscht eine Kiste, die es im Spiel nicht mehr gibt.
- **Rucksack zeigen** steht im Feld **Rucksack** und im Reiter **Kisten**, sobald der Hub im Spiel Felder gesehen, aber noch nie den Rucksack erkannt hat. Lass dein Inventar
  offen und tipp auf den Knopf, dann auf dem Standbild erst ungefähr und in der Vergrößerung genau auf die Überschrift. Umrahmt der Hub das richtige Fenster, tipp auf
  **Stimmt**. War es doch das falsche: im Reiter **Kisten** den Rucksack antippen und **Entfernen**. Das Standbild bleibt im Arbeitsspeicher des PCs, bis der Hub den
  Rucksack erkennt oder das Spiel endet.
- **Alle leeren** unter **Alles zusammen** vergisst alle Kisten, den Rucksack und den Bestand aus den Rezepten, etwa für eine andere Figur im selben Spiel. Gelernte
  Namen und ihre Bilder bleiben.
- **Conan Exiles:** Der Rucksack heißt dort wie deine Figur. Der Hub erkennt ihn, sobald du dein Inventar oder eine Kiste mit `#` im Namen öffnest. Das Namensschild flackert im Spiel,
  bleib deshalb etwa eine Sekunde auf einem Ding.

Der Rucksack wird in Enshrouded nur gelesen, wenn daneben eine Kiste offen ist, Schnellleiste und Ausrüstung gar nicht. Es entstehen keine Bildschirmfotos auf Dauer, gespeichert
werden nur die Symbole der Dinge. Alles bleibt auf deinem PC, außer du [teilst deine Kisten mit Freunden](#11-mit-freunden-teilen) oder [meldest ein Problem](#10-problem-melden).

#### Makros
Ein Makro ist eine Folge aus Tasten, Text, Pausen und Medientasten, die ein Tipp einmal ablaufen lässt. Die Tasten sind
getrennt in **Für dieses Spiel** und **Für alle Spiele**.

- Anlegen, ändern und löschen kannst du sie am PC im [Editor](#5-panels-bearbeiten-editor), Reiter **Makros**, mit
  demselben Makro-Baukasten wie bei Panel-Tasten. **Am PC anlegen** am Tablet öffnet diesen Reiter.
- Das Tablet schickt nur, welches Makro laufen soll. Trennt die Verbindung oder wechselst du die Ansicht, bricht ein
  laufendes Makro ab; gedrückt bleibt nichts.
- Sie liegen in `makros.json` am PC. Bei manchen Spielen verbieten die Regeln Makros, vor allem online.

#### Backup vom Spielstand
**Backup vom Spielstand** (drei Punkte) kopiert die gespeicherten Spielstände des gezeigten Spiels nach `sicherungen/<spiel>/<Datum-Uhrzeit>/` im Projektordner,
zum Beispiel vor einer riskanten Stelle oder bei Spielen, die deinen Spielstand beim Tod löschen. Es speichert nicht im
Spiel: Speichere vorher selbst. Auf dem Knopf steht, wie alt die letzte Kopie ist. Der Spielstand wird dabei nur gelesen. Je Spiel bleiben die letzten
20 Kopien, ältere werden entfernt. Schreibt das Spiel gerade, versucht es der Hub noch zweimal und meldet sonst den Fehler.

Den Knopf gibt es nur für Spiele, deren Speicherort in `spielstaende.json` steht und auf diesem PC vorhanden ist:

| Spiel | Ordner |
|---|---|
| Gothic 1 Remake | `%LOCALAPPDATA%\G1R\Saved\SaveGames` |
| Tainted Grail: The Fall of Avalon | `%USERPROFILE%\AppData\LocalLow\Questline\Fall of Avalon` (ohne `Logs` und `Unity`) |

Weitere Spiele trägst du dort nach: Spielkennung (wie der Ordner unter `gemerkt`), `pfad` mit Umgebungsvariablen und bei
Bedarf `ohne` für Unterordner, die nicht mit sollen.

**Zurückspielen geht nur von Hand:** Spiel beenden (bei Steam- oder Cloud-Spielständen auch die Cloud-Synchronisierung
ausschalten, sonst überschreibt sie die Dateien wieder), den jetzigen Spielstand-Ordner zur Sicherheit umbenennen oder
wegkopieren, dann den Inhalt der gewünschten Kopie in den Ordner aus der Tabelle kopieren.

### Tasten-Panels
![Star-Citizen-Panel Cockpit Live, Seite Kampf (Beispieldaten)](bilder/panel-kampf.png)

- Oben stehen das Spiel (Tipp auf den Namen = anderes Spiel), daneben die Panels
  des Spiels (falls es mehrere gibt) und darunter die Seiten als Reiter.
- Jede Taste zeigt ihre Funktion. Ein Tipp schickt die **echte Taste** aus deiner Belegung im Spiel an den PC;
  das Spiel merkt keinen Unterschied zur Tastatur. Die Tastenkombination steht im Editor; am Tablet erscheint sie
  unter den Tasten nur auf Wunsch: Panel-Kachel in `launcher.json` mit `"path": "/?keys=1"` (gemerkt, `?keys=0` aus).
- **Bereiche** (Energie, Systeme, Waffen …) fassen zusammengehörige Tasten zusammen.
- Pfeiltasten (▲ ▼ ◀ ▶) sind Paare für mehr/weniger oder vor/zurück.
- **Gestreifte Tasten** sind gesichert (z. B. Selbstzerstörung) und lösen erst nach Gedrückthalten oder
  Doppeltipp aus.
- **Schilde** im Star-Citizen-Panel: auf die Seite des Schiffs tippen, die mehr Schild bekommen soll,
  „Gleich verteilen“ = gleichmäßig. Strom-Tasten schalten per Tipp ein und durch 1 Sekunde Halten aus.
- Gestrichelte Tasten haben im Spiel keine Belegung; die fehlenden Tasten lassen sich dort nachtragen.

**Star Citizen, Cockpit Live:** Die Seite wechselt von selbst mit dem, was du im Spiel gerade tust. Das Hologramm in den
Bildern ist ein erfundenes Schiff; im Betrieb steht dort dein eigenes.

| | |
|---|---|
| ![Flug](bilder/panel-flug.png) **Flug** | ![Start & Landung](bilder/panel-start.png) **Start & Landung** |
| ![Industrie](bilder/panel-industrie.png) **Industrie** | ![Zu Fuß](bilder/panel-fuss.png) **Zu Fuß** |

Hochkant am Handy zeigt Cockpit Live eine eigene Seite, gedacht neben dem HOTAS:

<img src="bilder/panel-handy.png" alt="Cockpit Live am Handy" width="280">

**Andere Spiele:** Panels gibt es nicht nur für Star Citizen. Für jedes Spiel lässt sich eins
[selbst bauen](#5-panels-bearbeiten-editor) oder [automatisch erzeugen](#6-panel-automatisch-erzeugen). Beispiele im
normalen Farbschema:

| | |
|---|---|
| ![DayZ, Seite Kampf](bilder/panel-dayz.png) **DayZ**, Kampf | ![DayZ, Seite Fahrzeug & Menüs](bilder/panel-dayz-fahrzeug.png) **DayZ**, Fahrzeug & Menüs |
| ![S.T.A.L.K.E.R. 2](bilder/panel-stalker2.png) **S.T.A.L.K.E.R. 2** | |

Manche Spiele werten eine Taste erst nach einer Mindest-Haltezeit (Star Citizen z. B. Autolandung); das
Panel hält sie dann von selbst lange genug. Mehr zur Star-Citizen-Belegung: [star-citizen.md](star-citizen.md).

## 3. Touchpad und Ton
![Touchpad](bilder/tablet-touchpad.png)

- **Fläche:** 1 Finger bewegt, Tipp = Klick; 2 Finger Tipp = Rechtsklick, ziehen = scrollen;
  3 Finger = Mittelklick; Doppeltipp halten = ziehen. Die Hinweise dazu verschwinden nach der ersten Berührung.
- **Textfeld:** tippt Text am PC ein; darunter häufige Kürzel und Pfeiltasten.

### Ton-Feld
![Ton-Feld über dem Panel](bilder/tablet-ton.png)

Der **Lautsprecher** unten in der Leiste klappt das Ton-Feld über der aktuellen Ansicht auf (Panel, Karte, Web …).
Noch einmal tippen oder daneben tippen schließt es; dieser Tipp löst nichts aus, gehaltene Tasten bleiben gehalten.
Sonst schließt es sich 6 Sekunden nach der letzten Berührung selbst; bei offener Geräteliste bleibt es stehen.
In der Vollbild-Karte und über anderen Apps (spacedesk) gibt es den Knopf nicht.

- **Lautstärke** des PCs und **Mixer** je Programm, jeweils mit Stumm-Knopf. Ist der PC stumm, ist der Lautsprecher
  in der Leiste rot durchgestrichen.
- **Ausgabe:** Wiedergabegerät wählen.
- **Wiedergabe:** Leiser / Zurück / Abspielen oder Pause / Weiter / Lauter.

### Helligkeit
Der **Halbkreis** unten in der Leiste klappt einen Regler für die Helligkeit des Tablets auf, auch ohne Verbindung zum PC.
Er schließt sich 3 Sekunden nach der letzten Berührung selbst, sonst wie das Ton-Feld. Ganz links bleibt der Bildschirm
schwach an. Eine automatische Helligkeit schaltet der Regler aus. Im Begleit-Modus gilt er nur, solange Tablet Deck
vorn ist; die Einstellungen des Geräts (auch die automatische Helligkeit) bleiben unverändert.

### Farbschema
Am PC im Editor unter **⚙ Einstellungen → Geräte** wählst du je Gerät die **Fläche** (Standard, Schwarz, Hoher Kontrast, HUD)
und den **Akzent** (Blau, Cyan, Violett, Pink, Weiß). Das wirkt sofort: Leiste, Panel, Touchpad, Ton-Feld, Startseite
und das mitgelieferte PC-Werte-Dashboard. Warn-, Gefahr- und OK-Farben bleiben in jedem Schema gleich; eigene
Dashboards behalten ihre Farben. In Star Citizen kommen die Farben des Schiffsherstellers dazu; der Haken
„Star Citizen: Herstellerfarben“ schaltet das je Gerät ab. Eine offene Karte zeigt die neuen Farben nach dem nächsten Wechsel der Kachel.

## 4. PC-Werte
![PC-Werte: CPU, GPU, Speicher, Mainboard](bilder/tablet-pc-werte.png)

Live-Werte vom PC: Auslastung, Temperaturen, Takte, Leistung, Speicher, Netz, Lüfter und Spannungen,
im Spiel auch FPS. Für alle Sensoren braucht es den Sensor-Helfer mit Adminrechten
([install.md](install.md#sensor-helfer-pc-werte-mit-adminrechten)). Eigene Dashboards baut man im Editor
unter **Dashboards** ([sensors.md](sensors.md)).

## 5. Panels bearbeiten (Editor)
Der Editor läuft im Browser am PC: Taskleisten-Symbol des Hubs → **Panel-Editor öffnen**.
Er öffnet mit [**Layout**](#layout), den Reitern und Feldern der Spiel-Ansicht. Eigene Tastenseiten baust du unter **⚙ Einstellungen** → **Tasten-Panels bearbeiten**:

![Panel-Editor](bilder/editor.png)

- **Oben:** Spiel und Panel wählen, neues Panel (**+ Panel**), Titel, Speichern.
- **Mitgelieferte Panels** (mit Schloss) sind schreibgeschützt: **Kopie bearbeiten** legt eine eigene Kopie
  an. Updates ändern nur das Original, deine Kopie bleibt.
- **Links, Bausteine:** Taste, Mehrfach-Schalter, Regler, Seiten-Link, Makro, Bereich, Beschriftung,
  per Klick einfügen.
- **Links, Spielaktionen:** alle Aktionen des Spiels mit ihrer Taste aus deiner Belegung, durchsuchbar;
  „im Panel“ zeigt, was schon drin ist.
- **Mitte, Vorschau:** Tasten ziehen, an den Griffen die Größe ändern, Doppelklick auf eine freie Zelle =
  neue Taste. Mehrere wählen mit Rahmen oder Umschalt-/Strg-Klick, dann ausrichten und verteilen.
- **Rechts:** Eigenschaften der gewählten Taste (Beschriftung, Aktion, Taste, Aussehen, Sicherung) oder der
  Seite (Reiter, Raster). **Neu anordnen** ordnet eine Seite nach ihren Bereichen.
- Gelb markierte Tasten teilen sich eine Tastenkombination. Das ist nur ein Hinweis, Speichern geht trotzdem.

Gespeichert wird in `profiles/<spiel>/<panel>.json`; das Tablet übernimmt Änderungen sofort.

Der Reiter **Makros** verwaltet die [Makros](#makros) der Kachel **Panel**: Name, Spiel (oder alle) und Schritte. Der Reiter **Layout** stellt die
[Reiter und Felder](#layout) derselben Kachel zusammen.

## 6. Panel automatisch erzeugen
**Automatisch …** im Editor baut ein Panel aus einer Vorlage und deiner echten Tastenbelegung.

![Dialog „Panel automatisch erzeugen“](bilder/editor-automatisch.png)

1. **Belegung:** Der Hub sucht die Steuerungsdatei des Spiels selbst (Spielordner, Dokumente, AppData,
   Steam-Cloud) und meldet, wie viele Aktionen er gelesen hat. Findet er nichts, hilft
   **Belegungsdatei finden (Lernmodus):** im Spiel eine Taste ändern, der Hub erkennt die geänderte Datei.
   Ist die Datei verschlüsselt, sagt der Hub das; dann gelten die Tasten der Vorlage.
2. **Vorlage:** eine Spielvorlage wählen (welche Bereiche und Aktionen) und Bereiche an-/abwählen. Jede
   Vorlage nennt ihre Quelle.
3. **Standardtasten aus dem Netz holen:** gibt es keine Vorlage, sucht der Hub eine Steuerungs-Seite
   (z. B. Magic Game World, All Things How) oder liest eine eingefügte Adresse und macht daraus eine Vorlage.
4. **Darstellung:** *Bereiche im Raster* (wie das Cockpit) oder *Kacheln* (einfach, nach Gruppen).
5. **Joystick/HOTAS/Gamepad weglassen** (optional): Aktionen, die schon auf einem Eingabegerät liegen,
   kommen nicht aufs Panel.
6. **Erzeugen** zeigt eine Vorschau mit Bericht, **Als neues Panel übernehmen** speichert sie.

Tasten werden nie geraten: Sie kommen aus deiner Belegung, sonst aus der genannten Quelle der Vorlage.

## 7. KI (optional)
Unter **⚙ Einstellungen** lässt sich ein API-Schlüssel hinterlegen, für **Anthropic (Claude)** oder
**OpenAI**. Er bleibt auf dem PC (`secrets/`), wird nie angezeigt und kostet je Nutzung etwas Guthaben
beim Anbieter.

- **Mit KI suchen** (bei „Standardtasten aus dem Netz“): Die KI sucht Steuerungs-Seiten im Netz. Jede
  gemeldete Taste prüft der Hub danach selbst auf der Seite nach, nur Bestätigtes kommt in die Vorlage.
- **Mit KI erstellen:** Die KI entwirft für Spiele ohne Vorlage die Seiten und Bereiche. Den änderbaren Teil
  der Anweisung kannst du anpassen, die Tasten kommen trotzdem aus deiner Belegung.
- **Hinweise zu Quests** in drei Stufen, siehe [Quests](#quests).
- **Fundorte von Material**, siehe [Rezepte](#rezepte).

Ohne Schlüssel funktioniert alles andere genauso.

## 8. Eigene Panels teilen
Eigene Panels sind JSON-Dateien in `profiles/<spiel>/`. Wer eins beisteuern möchte: Regeln und Prüfung in
[CONTRIBUTING.md](../CONTRIBUTING.md) (`python scripts/check_contrib.py <datei>`).

## 9. Karten
![Karten-Kachel mit einer S.T.A.L.K.E.R.-2-Karte von Map Genie](bilder/tablet-karten.png)

Die Kachel **Karten** zeigt Ingame-Karten fremder Anbieter. Oben links wählst du Spiel und Karte, oben rechts
geht es zu Neu laden und Vollbild (eine Berührung der Karte blendet beides ein). Läuft ein Spiel, springt die Kachel auf dessen Karte.
Liegt die Karte im Panel, steht **Neu laden** unten links auf ihr: Tipp darauf, wenn sie hängt oder noch die Karte des vorigen Spiels zeigt.

- **Woher die Karten kommen:** mitgelieferte Spiele aus `games.json`; für alle anderen installierten Spiele
  (Steam, Epic, GOG …) sucht der Hub im Hintergrund bei Map Genie und bietet jede Karte direkt an, auch wenn das Spiel dort kürzer heißt („Skyrim“).
- **Eigene Liste:** Im Editor unter **Karten** ein Spiel wählen, Karten hinzufügen, umbenennen, löschen und
  mit ↑/↓ sortieren (die erste wird zuerst gezeigt). **Bei Map Genie suchen** schlägt das Spiel neu nach,
  **Zeigen** öffnet eine gespeicherte Karte sofort am Tablet, **Standard** stellt die mitgelieferte bzw.
  gefundene Liste wieder her. Gespeichert wird in `maps.json` am PC; `games.json` bleibt unverändert und
  darf bei einem Update überschrieben werden.
- **Schwer:** markiert aufwendige 3D-Karten (z. B. die Ark Starmap). Geräte im [Light-Modus](install.md#light-modus-schwache-tablets) wählen sie nicht
  von selbst.
- Werbung und Messdienste lädt die Karten-Kachel nicht.
- **Map Genie:** Die beiden Seitenleisten starten eingeklappt, damit die Karte frei ist. Die kleinen Pfeile oben links
  und rechts klappen sie auf; sie bleiben dann offen, bis die Karte neu lädt.

### Karte springt mit
Öffnest du im Spiel die Karte, springt die Karten-Kachel zur selben Stelle auf Map Genie und zeigt dich als Punkt, wo
das Spiel es hergibt mit Blickrichtung. Einrichten: `.\install.ps1 -MapFollow`.

- **Welche Spiele:** alle mit einer flachen Karte, die bei Map Genie gleich gezeichnet ist. Geprüft sind Tainted Grail:
  The Fall of Avalon (Erkennung), Gothic 1 Remake (im Spiel), Enshrouded und Conan Exiles (an Bildern aus dem Spiel). Drehbare und schräge 3D-Karten (Skyrim) und anders gezeichnete Karten erkennt der PC nicht.
- **Beim ersten Mal** liest das Tablet die Karten des laufenden Spiels einmal ein (je Karte etwa 10 bis 40 Sekunden, bei
  mehr als acht Karten nur die geöffneten; zart gezeichnete Karten wie die von Enshrouded liest es danach noch einmal genauer, das dauert ein paar Minuten). Lass die Karte dabei offen; im Panel füllt sie so lange die ganze Ansicht. Neu einlesen, etwa nach einem großen
  Karten-Update: die Datei des Spiels im Ordner `mapfollow` am PC löschen und den Hub neu starten.
- **Fehlen Karten,** steht das in der Auswahl oben links: „1 von 4 Karten eingelesen“. **Fehlende jetzt einlesen** holt sie nach, auch ohne laufendes Spiel.
  Von selbst macht das Tablet weiter, sobald du die Karte im Spiel eine Minute nicht geöffnet hast.
- **Kartentaste und eigene Figur** stehen in `mapfollow.json`: Standard ist **M**. Bei Spielen ohne eigenen Eintrag springt
  die Karte zum sichtbaren Ausschnitt, ohne Punkt.
- **Mein Zeichen zeigen** steht im Panel unter der Karte, solange der Hub dich auf der Karte im Spiel nicht findet (bei Spielen, deren Zeichen er schon kennt, erst nach
  zwei Versuchen). Tipp auf dem Standbild erst ungefähr, dann in der Vergrößerung genau auf dein Zeichen, sieh nach, ob der Kreis richtig sitzt, und tipp auf **Stimmt**.
  Beim nächsten Öffnen der Karte im Spiel gilt es. Findet der Hub dich, aber an der falschen Stelle, zeig dein Zeichen neu: mit dem Fadenkreuz unten links auf der
  Karte im Panel. Am PC steht es genauso im Kartenfenster, ein Klick darauf holt die [Übersicht](#fenster-am-pc) mit dem Standbild nach vorn (ohne Edge: dort
  **Mein Zeichen zeigen** unter dem Eintrag). Beides gibt es, sobald du die Karte im Spiel einmal
  geöffnet hast. Alle gezeigten Zeichen vergisst der Hub, wenn du `eigene.json` im Ordner `mapfollow` am PC löschst und ihn neu startest.
- **Ein kurzer Blick genügt:** Der PC nimmt sofort nach dem Tastendruck eine kurze Bilderserie auf und wertet sie auch
  dann noch aus, wenn die Karte schon wieder zu ist.
- **Was aufgenommen wird:** nur der Bereich des Spielfensters (samt Einblendungen darüber), nur nach einem Druck auf die Kartentaste und nur, wenn das Spiel vorn
  ist. Die Bilder bleiben im Arbeitsspeicher des PCs und werden sofort verworfen. Nur die letzten Bilder jedes Spiels, auf denen die
  Karte zu sehen war (höchstens drei), bleiben dort für **Mein Zeichen zeigen**, bis der Hub neu startet; ans Tablet geht eins davon erst, wenn du auf den Knopf tippst. Im exklusiven Vollbild kann die Aufnahme
  schwarz sein, dann hilft randloses Fenster.

## 10. Problem melden
Geht etwas nicht, stellt der Hub eine Meldung zusammen, mit der sich der Fehler suchen lässt. Einschalten: im Editor unter **⚙ Einstellungen** → **Problem melden**.
Danach steht der Punkt in der Spiel-Ansicht unter **drei Punkte** → **Etwas geht nicht?**, am Tablet und im Fenster am PC. Im Cockpit von Star Citizen gibt es ihn nicht.

1. **Problem melden** antippen und kurz dazuschreiben, was du gemacht hast und was schiefging.
2. Darunter steht alles, was gesendet wird, ein Tipp zeigt den Text. **Ungefragt verschickt der Hub nichts**, außer du schaltest es für Abstürze ein (siehe unten).
3. **Senden**. Ohne Verbindung zum Koop-Server heißt der Knopf **Als ZIP speichern**.

- **Drin sind** das Ende von `bridge.log` und `supervise.log`, Angaben zu Version, Windows, Bildschirm und Spiel, dazu die Liste deiner Kisten in diesem Spiel.
- **Ersetzt werden** dein Name, die Namen deiner Geräte, Mail- und Netzwerkadressen, Seriennummern und Schlüssel. **Namen aus dem Spiel bleiben**, etwa der deiner Figur
  oder deiner Kisten: Ohne sie ist der Fehler oft nicht zu finden. Schau die Vorschau durch, bevor du sendest.
  Was du selbst dazuschreibst, geht unverändert mit.
- **Bild vom Spiel:** nur, wenn du es dazugibst, und nur, wenn das Spiel gerade vorn ist. Im Fenster am PC fehlt es deshalb meist. Im Bild wird nichts ersetzt, darauf können
  Chat und Namen von Mitspielern stehen.
- **Wohin:** an den Betreiber des [Koop-Servers](#11-mit-freunden-teilen), bei dem du angemeldet bist. Dort wird sie nach 30 Tagen gelöscht. Dafür muss **Mit Freunden teilen** eingeschaltet
  und der Server erreichbar sein. Geht das nicht oder nimmt der Server sie nicht an, etwa bei zu vielen Meldungen an einem Tag, liegt sie als ZIP im Ordner `meldungen`, und du
  kannst sie selbst weitergeben.
- **Abstürze automatisch senden:** ein zweiter Schalter daneben, ab Werk aus. Startet der Hub nach einem Absturz neu, schickt er `bridge.log`, `supervise.log` und die Angaben zum PC ohne Rückfrage,
  ebenso bereinigt, höchstens einmal am Tag. Bild und Kisten sind nicht dabei. Abstürze von vor dem Einschalten bleiben bei dir.

## 11. Mit Freunden teilen
Spielt ihr zusammen in einer Welt, gleicht der Hub eure [Kisten](#kisten) ab: Jeder sieht, was die anderen gelesen haben, und die [Rezepte](#rezepte) zählen es mit.
Ab Werk ist das aus.

**Ihr braucht** einen Koop-Server, den einer von euch betreibt ([Anleitung](../server/README.md)), und jeder ein Discord-Konto zum Anmelden.

1. Im Editor unter **⚙ Einstellungen** → **Mit Freunden teilen** einschalten, die Adresse des Koop-Servers eintragen und **Mit Discord anmelden**. Im Browser geht eine Seite
   auf: Dort muss dieselbe Zahl stehen wie im Editor.
2. Einer legt eine **Neue Runde** für das Spiel an und schickt den anderen die **Einladung**. Sie schalten **Mit Freunden teilen** ein, fügen sie ein und klicken auf
   **Beitreten**. Die Adresse des Servers steckt in der Einladung, das Anmelden startet von selbst.
3. Die erste Runde für ein Spiel ist gleich eingeschaltet. Wechseln kannst du im Editor oder am Tablet oben im Reiter **Kisten**. **Allein** (im Editor **keine**) schaltet sie aus.

- **Geteilt werden** nur Kisten mit `#` im Namen, die der Hub ganz gesehen hat, während die Runde eingeschaltet war. Rucksack und **Zuletzt geöffnet** bleiben bei dir.
- **Kisten von früher** bietet der Reiter **Kisten** an: **Alle teilen** oder **Nicht mehr fragen**. Einzeln geht es später über **Teilen** bei der Kiste.
  Das gilt nur für den Inhalt, den der Hub zuletzt gesehen hat. Was du danach ohne Runde öffnest, bleibt bei dir, auch wenn die Kiste gleich heißt.
- **Von wem:** An einer Kiste, die ein Mitspieler zuletzt gelesen hat, steht sein Name. Heißt eine Kiste bei euch gleich, gilt der neueste Stand.
- **Entfernen** nimmt eine geteilte Kiste für alle aus der Liste, wenn das Tablet vorher **Für alle löschen?** fragt. Bei **Wirklich löschen?** geht es nur um deine eigene Liste. **Alle leeren** leert nur deine eigene Liste, die Kisten der Runde bleiben.
- **Zurückholen:** **Früher** an einer geteilten Kiste zeigt bis zu zehn ältere Stände. Für alle entfernte Kisten stehen sieben Tage lang unter **Für alle entfernt**, höchstens fünf. Zurückholen gilt
  für alle und ändert nur die Liste, nicht das Spiel. Beides braucht eine Verbindung zum Koop-Server.
- **Name berichtigen:** Tipp ein Ding an. Dein Name gilt vor dem gelesenen, auch bei den anderen mit derselben Spielsprache. Was sie selbst berichtigt haben, behalten sie. **Unsicher** heißt: Ihr habt Verschiedenes gelesen, oder zwei
  Symbole heißen gleich. Ein Kürzel wie **EN** heißt: In deiner Sprache hat es noch niemand gelesen.
- **Stellen auf der Karte:** Tipp eine Markierung an oder öffne eine Notiz mit Ort, dann **Mit der Runde teilen**. Die anderen sehen sie auf ihrer Karte, mit Text und deinem Namen im Reiter **Gemerkt**
  unter **Von Mitspielern**. Änderst du die Notiz, ändert sie sich auch dort. Mit **Erledigt**, Löschen oder **Nicht mehr teilen** verschwindet sie, auch wenn die Runde gerade
  ausgeschaltet ist. Verlässt du die Runde, gehen deine Stellen und dein Rucksack mit. Entfernen kann sie außer dir nur, wer die Runde leitet.
- **Rucksack zeigen:** Ab Werk sieht deinen niemand. Im Reiter **Kisten** unter **Rucksäcke der Runde** schaltest du es mit **Zeigen** ein. Die anderen sehen ihn, sobald du danach dein Inventar öffnest und kein Platz verdeckt ist, und können
  nur hineinsehen: In ihren Kisten und Rezepten zählt er nicht mit.
- **Gleichmäßig verteilen:** Unter den Rucksäcken, sobald ein Mitspieler seinen zeigt. Wähl, wer dabei ist und was ihr aufteilen wollt: Die Liste sagt der Reihe nach, wer wem wie viel gibt, mit möglichst
  wenigen Übergaben. Öffnet vorher alle einmal euer Inventar. Es geht nur um Dinge mit Namen, die sich stapeln, mit höchstens acht Leuten. Ob beim anderen Platz ist, weiß der Hub nicht.
- **Volle Runde:** Mehr als 200 Kisten passen nicht hinein. Das Tablet sagt es dir, dann entfernt welche, die es nicht mehr gibt.
- **Ist das dasselbe?** fragt der Hub, wenn sich zwei Symbole fast gleichen. Die Antwort **Ja** gilt für alle in der Runde.
- **Andere Welt:** Schalte die Runde aus, bevor du woanders spielst. Heißt eine Kiste wie eine in der Runde, enthält aber etwas ganz anderes, bleibt sie bei dir, und das Tablet fragt,
  ob du gerade in der gemeinsamen Welt bist. Ab zwei solchen Kisten schickt der Hub gar nichts mehr, bis du antwortest.
  **Er merkt nicht alles:** Kisten mit neuen Namen oder mit weniger als drei verschiedenen Dingen gehen ohne Frage hinaus.
  - **Ja, dieselbe Welt:** Öffne die Kiste noch einmal, dann geht sie hinaus. Was vorher nicht gesendet war, bleibt bei dir: Der Hub weiß nicht, aus welcher Welt es stammt.
    Kisten, die du ohne Netz entfernt hast, entfernst du ebenfalls noch einmal.
  - **Nein, ich spiele allein**, oder du schaltest ohne Antwort aus: Alles Ungesendete bleibt bei dir. War ohne Netz etwas aus der gemeinsamen Welt dabei, öffne oder entferne es dort noch einmal.
- **Verdeckte Plätze:** Liegt ein Hinweisfenster über einem Platz, geht die Kiste manchmal erst hinaus, wenn er einmal zu sehen war.
- **Ohne Netz** siehst du den letzten Stand der Runde und von wann er ist. Neues reicht der Hub nach.
- **Die Runde leitet, wer sie angelegt hat:** einladen, Mitspieler entfernen, umbenennen, löschen. Alle anderen können sie verlassen.

**Was der Koop-Server speichert:** deine Discord-Nummer, deinen Anzeigenamen und deine Sprache, wann du zuletzt da warst, die Runden, die geteilten Kisten mit ihren letzten Ständen, geteilte Stellen auf der Karte mit Notiz, deinen Rucksack, solange du ihn zeigst, und
die Symbole und Namen der Dinge darin. Dazu 30 Tage lang deine [Meldungen](#10-problem-melden). Keine E-Mail,
und ein Bild vom Spiel nur, wenn du es einer Meldung beilegst. Mitspieler deiner Runden sehen deinen
Anzeigenamen, ob du online bist und wann du zuletzt da warst.

**Konto löschen** in den Einstellungen entfernt dich dort samt deinen Meldungen und den Runden, die du angelegt hast. Kisten, die du in Runden anderer geteilt hast, bleiben dort ohne deinen Namen.
