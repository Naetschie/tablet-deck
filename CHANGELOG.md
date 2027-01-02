# Änderungen

<img src="docs/bilder/flaggen/gb.svg" alt="" width="20"> [English](CHANGELOG.en.md) · <img src="docs/bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

## 6.8.1 – 02.01.2027

Kleine Korrektur für Enshrouded.

### Kisten
- **Rucksack unterwegs:** In Enshrouded liest der Hub deinen Rucksack jetzt auch, wenn du nur das Inventar öffnest. Bisher kam ein neuer Stand nur an, wenn daneben eine Kiste offen war. Die Suche danach braucht beim Spielen etwas mehr Rechenzeit.

## 6.8 – 01.01.2027

Teilen mit Freunden ist übersichtlicher, und die Einrichtung geht weniger leicht schief. Das Teilen ist mit echten Mitspielern noch kaum erprobt, Rückmeldungen sind willkommen.

### Mit Freunden teilen
- **Kisten, Rucksäcke, Tauschen:** In einer Runde hat der Reiter **Kisten** oben drei Ansichten. Bisher standen die Rucksäcke und **Gleichmäßig verteilen** ganz unten unter allen Kisten.
- **Rucksäcke** zeigt alle nebeneinander, deinen zuerst. Ein Tipp auf ein Ding sagt, wer davon wie viel hat, auch wenn du selbst keins hast.
- **Tauschen** zeigt groß und mit Bildern, wer wem was gibt, und rechnet neu, sobald sich ein Rucksack ändert.
- **Alle Rucksäcke** gibt es auch als Inhalt für die Übersicht und eigene Reiter.

### Spiel-Ansicht
- **Layout:** Einzelne Kisten stehen nicht mehr zur Wahl, die Auswahl war mit vielen Kisten unübersichtlich. Wo du schon eine eingestellt hast, bleibt sie.

### Einrichtung
- **Neue Namen:** `einrichten.bat` heißt jetzt `install.bat`, `deinstallieren.bat` heißt `uninstall.bat`. Hast du das ZIP entpackt, liegen die alten Dateien nach dem Update noch im Ordner. Sie gehen weiter, du kannst sie löschen.
- **Nicht als Administrator starten:** Die Einrichtung und das Update halten dann gleich an und sagen warum. Der Hub läuft ohne diese Rechte und konnte danach manche Dateien nicht lesen. Wo es sie braucht, fragt Windows weiter danach. Hält schon das Update auf diese Version so an, starte `update.bat` noch einmal normal.
- **Ordner ohne Schreibrecht:** Darf der Hub in seinem Ordner nichts speichern, sagt die Einrichtung das gleich am Anfang und nennt einen besseren Ort. Bisher brach sie erst mittendrin ab, oder der Hub startete nicht.

## 6.7 – 01.01.2027

Mit Freunden teilen kann jetzt mehr: Stellen auf der Karte, Rucksäcke, gleichmäßig verteilen und frühere Stände zurückholen. Auch das ist mit echten Mitspielern noch kaum erprobt, Rückmeldungen sind willkommen.

### Mit Freunden teilen
- **Name berichtigen:** Tipp im Reiter **Kisten** ein Ding an, wenn es falsch heißt oder keinen Namen hat. Dein Name gilt vor dem gelesenen, auch bei den anderen in der Runde.
  Steht **unsicher** darunter, habt ihr Verschiedenes gelesen, oder zwei Symbole heißen gleich.
- **Frühere Stände:** An einer gemeinsamen Kiste zeigt **Früher**, was vorher darin lag, und holt es zurück. Hat jemand eine Kiste für alle entfernt, steht sie
  sieben Tage lang unter **Für alle entfernt** (höchstens fünf) und lässt sich ebenfalls zurückholen.
- **Stellen auf der Karte:** Eine Markierung oder eine Notiz mit Ort teilst du über **Mit der Runde teilen**. Die anderen sehen sie auf ihrer Karte und im Reiter **Gemerkt** unter **Von Mitspielern**.
- **Rucksäcke:** Im Reiter **Kisten** kannst du den anderen deinen Rucksack zeigen und ihre ansehen. Ab Werk sieht deinen niemand, und fremde zählen bei dir nicht mit.
- **Gleichmäßig verteilen:** Zeigen andere ihren Rucksack, rechnet der Hub aus, wer wem was gibt, damit am Ende alle gleich viel haben, mit möglichst wenigen Übergaben.
- Für Stellen und Rucksäcke muss der Betreiber den Koop-Server aktualisieren. Alles andere läuft auch mit dem bisherigen.
- Ist der Koop-Server nicht erreichbar, steht dabei, von wann der letzte Stand ist.

### Problem melden
- **Abstürze automatisch senden:** ein neuer Schalter unter Editor → Einstellungen, ab Werk aus. Nach einem Absturz gehen die bereinigten Logs dann ohne Rückfrage an den Koop-Server.

## 6.6 – 01.01.2027

Mit Freunden teilen: Spielt ihr zusammen in einer Welt, sieht jeder die Kisten der anderen. Das ist neu und mit echten Mitspielern noch kaum erprobt, Rückmeldungen sind willkommen.

### Spiel-Ansicht
- **Survival-Spiele erkennt der Hub jetzt an den Tags bei Steam**, nicht mehr nur an einer kurzen Namensliste. No Man's Sky und Satisfactory zum Beispiel
  haben damit von Anfang an Rezepte und Kisten. Dafür schickt der Hub einmal je Spiel dessen Steam-Nummer oder Namen an Steam. Abschalten: Editor →
  Einstellungen → **Art des Spiels**. Deine eigene Wahl unter **Art des Spiels** geht weiter vor.
- **Problem melden:** Geht etwas nicht, stellt der Hub unter **drei Punkte** eine Meldung mit den Logs zusammen. Du siehst vorher, was darin steht, und kannst etwas
  dazuschreiben. Sie geht an den Betreiber deines Koop-Servers, ohne Verbindung dorthin liegt sie als ZIP im Ordner `meldungen`. Ab Werk aus,
  einschalten: Editor → Einstellungen → **Problem melden**. Von selbst verschickt der Hub keine Meldung.

### Mit Freunden teilen
- **Gemeinsame Kisten:** Spielt ihr zusammen in einer Welt, sieht jeder, was in den Kisten der anderen liegt, und die Rezepte rechnen damit. Dafür legt einer eine Runde an und lädt
  die anderen ein. Ihr braucht einen Koop-Server, den einer von euch betreibt, und jeder ein Discord-Konto. Ab Werk aus, einschalten: Editor → Einstellungen →
  **Mit Freunden teilen**. Mehr dazu im [Guide](docs/guide.md#11-mit-freunden-teilen).

## 6.5 – 31.12.2026

Conan Exiles wird jetzt richtig unterstützt: Karte, Kisten und Rezepte. Was der Hub in einem Spiel nicht von selbst findet, zeigst du ihm einmal.

### Karten
- **Neue Karten erscheinen sofort:** Hat das laufende Spiel noch keine Karte und du trägst im Editor eine ein oder der Hub findet sie erst nach dem Spielstart,
  zeigen Panel und Karten-Kachel sie gleich. Bisher erst nach einem Neustart des Spiels. Eine Karte, die du inzwischen selbst gewählt hast, bleibt stehen.
- **Spiele mit „Enhanced“ im Namen** findet die Suche bei Map Genie jetzt auch ohne diesen Zusatz, etwa Conan Exiles Enhanced.
- **Conan Exiles:** Die Karte zeigt deine Position und Blickrichtung, auch wenn du im Spiel nicht in der Mitte der Karte stehst.
- **Mein Zeichen zeigen:** Findet der Hub dich auf der Karte im Spiel nicht, steht im Panel unter der Karte ein Knopf. Tipp auf einem Standbild dein Zeichen an,
  danach kennt der Hub es für dieses Spiel. Sobald deine Position da ist, ist der Knopf weg.
  Steht sie an der falschen Stelle, zeigst du dein Zeichen über das Fadenkreuz unten links auf der Karte neu. Beides geht auch im Fenster am PC.

### Quests
- **Alle löschen** unter den Quests leert die Liste, wenn du im selben Spiel eine andere Figur spielst.
- **Neuer Rahmen** steht jetzt auch unter den Quests. Liest der Hub zu wenig oder Falsches, ziehst du den Rahmen ums Tagebuch dort neu.
  Hinter den drei Punkten steht er jetzt immer, bisher erst nach dem ersten Einlesen im gerade gezeigten Spiel.

### Rezepte
- **Conan Exiles:** **Rezept prüfen** liest Rezepte im Inventar, an der Werkbank und im Baumenü (mit englischem Spiel). Beim Herstellen zeigt das Spiel nur, was nötig ist:
  Dort zählt der Hub selbst, was in Rucksack und Kisten liegt, und nennt die Kiste.
- **Die Maus zeigt, welches:** Sind mehrere Rezepte zu sehen, gilt das, auf das im Spiel die Maus zeigt.
- **Zwei Bereiche statt eines Rahmens:** Findet der Hub kein Rezept, zeigst du ihm einmal, wo es **im Inventar** und **an der Werkbank** steht. Ein früherer Rahmen bleibt erhalten.

### Fenster am PC
- **Spiele mit eigenem Startprogramm** wie Conan Exiles holt der Hub jetzt nach vorn. Bisher ließen sich dort von der Übersicht aus weder Rezepte noch Quests einlesen.

### Kisten
- **Conan Exiles:** Kisten und Rucksack werden gelesen. Der Rucksack heißt dort wie deine Figur, der Hub erkennt ihn, sobald du dein Inventar
  oder eine Kiste mit `#` im Namen öffnest.
- **Alle leeren** im Reiter **Kisten** vergisst alle Kisten, den Rucksack und den Bestand aus den Rezepten, wenn du im selben Spiel eine andere
  Figur spielst. Gelernte Namen und ihre Bilder bleiben.
- **Rucksack zeigen:** Erkennt der Hub deinen Rucksack nicht, steht im Feld **Rucksack** und im Reiter **Kisten** ein Knopf. Tipp auf einem Standbild auf seine
  Überschrift, danach kennt der Hub ihn für dieses Spiel.
- Eine einzelne 4 als Menge wird zuverlässiger gelesen.

### Einrichtung
- **Karten werden nicht eingelesen, Kisten bleiben leer:** Wer die Einrichtung mit Administratorrechten gestartet hatte, bei dem durfte der Hub die
  Bilderkennung und RapidOCR nicht lesen. `update.bat` repariert das, Windows fragt dafür einmal nach Administratorrechten. Neue Einrichtungen sind nicht mehr betroffen.
- **Deinstallieren:** `deinstallieren.bat` beendet alles, was läuft, und entfernt Autostart und Sensor-Helfer. Danach lässt sich der Ordner löschen.

## 6.4 – 30.12.2026

Das Fenster am PC zeigt jetzt auch deine Position auf der Karte, und ein belegter Port hält den Hub nicht mehr auf.

### Fenster am PC
- **Deine Position auf der Karte, auch ohne Tablet:** **Karten** öffnet Map Genie in einem zweiten Fenster, das der Karte im Spiel folgt.
- Das Fenster läuft jetzt in Edge mit eigenem Profil, getrennt von deinem normalen Browser. Bei Map Genie meldest du dich dort einmal neu an. Ohne Edge
  nimmt es Chrome wie bisher, dann ohne Position.

### Spiel wählen
- **Tasten-Panels ohne Spieleintrag** lassen sich wieder öffnen, der Tipp darauf tat nichts. Auch ihr Layout lässt sich im Editor speichern.
- **Star Citizen** steht am Tablet nur noch unter „Tasten-Panels“, eine Spiel-Ansicht hat es nicht. Im Cockpit öffnet sich die Auswahl gleich dort.
- Auf schmalen Handys ragt der zweite Reiter nicht mehr über den Rand.

### Einrichtung
- **Port belegt:** Nutzt ein anderes Programm schon den Port 8765, startete der Hub nicht. `einrichten.bat` nimmt jetzt einen freien, am Tablet ist nichts
  umzustellen. `bridge.log` nennt das Programm, das im Weg ist.

### Aktualisieren
- Tablet anstecken und `update.bat` doppelklicken, ohne Tablet geht es genauso. An der App am Tablet hat sich außer der Versionsnummer nichts geändert.
- Startet der Hub bei dir wegen eines belegten Ports nicht, sucht `update.bat` gleich einen freien.

## 6.3 – 30.12.2026

Die Oberfläche des Tablets gibt es jetzt auch als Fenster am PC, etwa für den zweiten Bildschirm.

### Fenster am PC
- **Oberfläche des Tablets am PC:** Rechtsklick auf das Taskleisten-Symbol → **Übersicht am PC öffnen**. Übersicht des Spiels, Star-Citizen-Cockpit, PC-Werte und
  Ton in einem Fenster, auch ganz ohne Tablet. Braucht Chrome oder Edge.
- **Eigenes Gerät im Editor:** „gamingPC“ hat wie jedes Tablet sein eigenes Layout, Farbschema und seinen Light-Modus.
- Karten und Web öffnen einen normalen Browser-Tab. Tasten und Makros gibt es dort nicht, sie kämen im Spiel nicht an.
- **Merken und Einlesen** gehen auch vom Fenster aus, solange das Spiel läuft. Der Hub holt es dafür nach vorn.

### Aktualisieren
- Tablet anstecken und `update.bat` doppelklicken. An der App am Tablet hat sich außer der Versionsnummer nichts geändert.

## 6.2 – 30.12.2026

Die Spiel-Ansicht stellst du dir jetzt selbst zusammen, auch mit eigenen Reitern, und am Tablet lässt sich jedes Spiel von Hand wählen.

### Layout und eigene Reiter
- **Übersicht selbst zusammenstellen:** im Editor am PC, Reiter **Layout**. Ein großes Feld und ein oder zwei kleine, etwa links die Karte, oben rechts der
  Rucksack, unten rechts die Quests. Breite, Höhe und Größe des Inhalts über feste Knöpfe mit Vorschau, jede Änderung ist sofort am Tablet zu sehen.
- **Eigene Reiter:** etwa „Farmen“ mit Karte, Rezepten und Rucksack. Name, Symbol und Reihenfolge wählst du selbst, auch bei den mitgelieferten
  Reitern. Was du nicht brauchst, blendest du aus. Fünf Reiter passen nebeneinander, **Rückgängig** nimmt jeden Schritt zurück.
- **Ein Feld über die ganze Breite:** zum Beispiel nur die Karte oder alle Kisten. Reiter und Werkzeuge stehen dann als Leiste darüber, hochkant darunter.
- **Größe je Feld:** 60 bis 125 %, auch für Rezepte, Kisten, Gemerkt und Makros. Kleiner heißt mehr Symbole je Reihe. Die Karte bleibt, wie sie ist.
- **Je Spiel und auf Wunsch je Tablet:** Die Vorschau hat das Format des Tablets. Ist eines zu klein, nimmt es von selbst die nächste passende Größe.
- **Schnell am Tablet:** Tipp auf den Titel eines Felds wechselt Inhalt und Größe, nur dort. Zugeklappt wird jetzt mit dem Pfeil davor.
- **Ab Werk neu:** Bei Survival-Spielen stehen Rucksack und Quests in der Übersicht statt Markierungen und Quests.
- **Editor aufgeräumt:** Er öffnet jetzt mit **Layout**. „Panels“ findest du unter **⚙ Einstellungen** → **Tasten-Panels bearbeiten**.
- „Keine Verbindung zum PC“ verdeckt in der Spiel-Ansicht nicht mehr die Reiter.
- Behoben: Die Spiel-Ansicht konnte nach dem Laden leer bleiben, wenn die Verbindung schneller stand als die Seite.

### Spiel wählen
- **Anderes Spiel ansehen:** drei Punkte → **Spiel wählen**, im Star-Citizen-Cockpit ein Tipp auf den Namen oben rechts. Von dort kam man bisher zu keinem anderen Spiel.
- **Zwei Reiter:** **Tasten-Panels** öffnet mit einem Tipp die Tasten eines Spiels, **Funktions-Panels** die Ansicht mit Karte, Quests und Kisten. Bisher
  ging es zu den Tasten nur ganz unten im Menü des Spiels.
- Die Wahl gilt je Tablet bis zum nächsten Spielstart. Läuft ein anderes Spiel, sind Einlesen, Makros und Tasten so lange gesperrt.
- **Spiel nicht erkannt?** Die Auswahl nennt das Programm, das am PC vorn ist, und ordnet es auf Wunsch dauerhaft einem Spiel zu.

### WLAN
- **Spiel-Ansicht im WLAN ab Werk an:** Bisher musstest du sie am PC erst einschalten. Zu sehen ist sie weiter nur auf gekoppelten Tablets, verschlüsselt.
  **Das gilt nach dem Update auch für dich**, wenn du sie nie eingeschaltet oder wieder ausgeschaltet hattest. Ausschalten: Rechtsklick auf das
  Taskleisten-Symbol → **Spiel-Ansicht auch im WLAN**.

### Aktualisieren
- `update.bat` fragt gleich nach dem Download nach dem USB-Kabel, wenn kein Tablet angesteckt ist. Bisher kam nur am Ende ein Hinweis.

## 6.1.1 – 30.12.2026

Die Spiel-Ansicht geht jetzt auch im WLAN, und das Tablet wechselt bei jedem Spiel von selbst dorthin.

### Spiel-Ansicht
- **Auch im WLAN:** Karte, Quests, Rezepte, Kisten, Bilder, Notizen und Makros. Ab Werk aus, damit nichts vom Bildschirm ungefragt ins Netz geht.
  Einschalten am PC: Rechtsklick auf das Taskleisten-Symbol → **Spiel-Ansicht auch im WLAN**. Zu sehen ist sie nur auf gekoppelten Tablets, verschlüsselt.
- **Hinweis statt Stille:** Ist das aus, sagt das Tablet beim Spielstart, warum nichts wechselt.
- **Kachel wechselt bei jedem Spiel:** Bisher kam die Panel-Kachel nur bei Spielen mit Tasten-Panels nach vorn, bei Enshrouded etwa nicht.
- SteamVR und Wallpaper Engine zählen nicht mehr als Spiel.

### Karten
- **Werbung auf Map Genie:** Das Werbeskript der Seite lädt nicht mehr, und die Werbeplätze sind ausgeblendet. Links ist dadurch die ganze Liste der Kategorien zu sehen.

### Aktualisieren
- **`update.bat` doppelklicken:** holt den neuen Stand (Git-Klon oder neuestes Release), aktualisiert den PC und die Launcher-App auf allen
  angesteckten Tablets und startet Hub und Wächter neu, ohne Fragen zur Einrichtung. Einstellungen und eigene Panels bleiben unberührt.
- **Dieses Mal noch von Hand:** Bei einem Git-Klon `git pull`. Sonst das neue Zip an einem anderen Ort entpacken und den Inhalt von `tablet-deck-6.1.1` in den
  bisherigen Projektordner kopieren, Dateien ersetzen, den Ordner `profiles` dabei auslassen (dort liegen deine Panels), ebenso `games.json`,
  `mapfollow.json`, `spielstaende.json` und `dashboards`, falls du dort etwas geändert hast. Dann das Tablet per USB anstecken und `update.bat` doppelklicken. Ab der nächsten Version genügt der Doppelklick.
- `einrichten.bat` läuft auch aus einem PowerShell-7-Fenster fehlerfrei.

## 6.1 – 30.12.2026

Quests, Kisten und Karte werden zuverlässiger gelesen, und die Spiel-Ansicht ist aufgeräumter. Lesen darf jetzt dauern, ohne dass du wartest:
Es läuft im Hintergrund, und was nicht zu lesen war, steht am Tablet.

### Quests
- **Genauer lesen:** Neu ist RapidOCR als Texterkennung, offline auf deinem PC. Einmal einrichten mit `.\install.ps1 -Reader` (belegt rund 310 MB).
  Ohne liest weiter Windows, bei verzierten Schriften mit mehr Fehlern.
- **Im Hintergrund:** Nach **Fertig** spielst du gleich weiter oder liest das Nächste ein.
- **Mehr Tagebücher:** auch die von Enshrouded und Hogwarts Legacy, mehrere Reiter wie in Gothic und ausgegraute Einträge wie in Skyrim.
- **Einklappen:** Ein Tipp auf **Quests** oder **Markierungen** klappt den Bereich zu.

### Kisten
- **Eigene Kisten mit `#`:** Schreib im Spiel ein `#` in den Namen, etwa `# Waffen 1`. Daran erkennt der Hub deine Kisten, auch wenn Mitspieler umräumen.
  Kisten ohne `#`, etwa geplünderte Truhen, stehen nur unter **Zuletzt geöffnet**. Kisten, die schon in der Liste waren, bleiben.
- **Schneller:** Es genügt, rund 0,3 Sekunden auf ein Ding zu zeigen. Bis zu 50 Bilder warten aufs Lesen.
- Namen werden seltener falsch oder gar nicht gelesen, doppelt angelegte Kisten legt der Hub zusammen.

### Karte springt mit
- **Schneller:** in Enshrouded meist nach gut 1 Sekunde statt nach knapp 2.
- **Sicherer:** Die Position stimmt auch weit herausgezoomt, neben Quest-Rauten und wenn ein Mitspieler auf dir steht.
- Der Hub findet Karten auch, wenn das Spiel bei Map Genie kürzer heißt („Skyrim“). Die schräge 3D-Karte von Skyrim kann er nicht verfolgen.

### Spiel-Ansicht und Hub
- **Neue Spalte:** Reiter mit Symbolen, unten Uhr, **Merken** und Notiz, dazu ein weicher Übergang zur Karte.
- **Neu starten:** `python -m bridge.restart` startet den Hub ohne Wartezeit neu.

### Aktualisieren
- Projektordner aktualisieren (`git pull` oder neues Zip), dann `.\install.ps1 -Reader` mit dem Tablet am USB-Kabel: Die Launcher-App ist neu.
  Benutzt du Kartenposition und Kisten noch nicht, kommt `-MapFollow` dazu.
- Danach den PC einmal neu starten, sonst läuft der alte Hub weiter.

## 6.0 – 29.12.2026

Läuft ein Spiel, wird die Panel-Kachel zum Begleiter: Karte, Quests, Rezepte, Kisten, Bilder und Notizen an einer Stelle. Karte,
Quests, Rezepte und Kisten liest der Hub nur vom Bildschirm ab. Deine Tasten-Panels öffnen jetzt die drei Punkte unten rechts
(**Tasten öffnen**), **Gemerkt** führt zurück. Star Citizen behält sein Cockpit.

Geprüft in Tainted Grail: The Fall of Avalon, Gothic 1 Remake und Enshrouded. Andere Spiele zeichnen Tagebuch, Karte und
Kisten anders, Rückmeldungen gern als Issue. Die Spiel-Ansicht gibt es nur per USB, im WLAN bleiben die Tasten-Panels.

### Karte springt mit
- **Position:** Öffnest du im Spiel die Karte, springt Map Genie am Tablet zur selben Stelle, mit deiner Position und
  Blickrichtung, wo das Spiel es hergibt. Einmal einrichten mit `.\install.ps1 -MapFollow` (lädt rund 60 MB, belegt 180 MB).
- **Karten einlesen:** Beim ersten Mal liest das Tablet die Karten des Spiels ein. Fehlende zeigt das Kartenmenü und holt sie auf Knopfdruck nach.
- **Karten-Kachel:** Die Seitenleisten von Map Genie starten eingeklappt. **Neu laden** hilft auch, wenn eine Karte an der Zertifikatsprüfung scheitert.

### Spiel-Ansicht im Panel
- **Übersicht:** die Karte mit Nummern für Gemerktes und eigenen Markierungen, daneben die Quests.
- **Quests:** aus dem Tagebuch eingelesen, mit Texten und Zwischenüberschriften. Offene Aufgaben haben ein Kästchen, erledigte
  ein Häkchen, gescheiterte ein Kreuz, auch wenn das Spiel sie durchstreicht. Mit KI-Schlüssel gibt es Hinweise in drei Stufen.
- **Rezepte:** Was ist da, was fehlt? Ein Tipp auf ein Material zeigt nur dessen Fundorte auf der Karte.
- **Kisten** (Survival-Spiele, braucht ebenfalls `-MapFollow`): Der Hub liest geöffnete Kisten und den Rucksack von selbst mit. Alles
  zusammen oder je Kiste, mit Suche. Ein Tipp auf ein Ding zeigt, in welchen Kisten es liegt.
- **Gemerkt:** Bücher und Rätsel mit einem Tipp vom Bildschirm festhalten, dazu Notizen und ein Timer.
- **Makros:** Tastenfolgen auf einen Tipp, je Spiel oder für alle Spiele, angelegt im Editor.
- **Backup vom Spielstand:** eine Kopie auf Knopfdruck, vorerst für Gothic 1 Remake und Tainted Grail.

Alles Gelesene bleibt auf deinem PC im Ordner `gemerkt`. Nur die Hinweise und die Suche nach Fundorten fragen die KI, und nur, wenn du
darauf tippst. Bedienung mit Bildern: [Guide](docs/guide.md#bilder-notizen-und-timer).

### Aktualisieren
- Projektordner aktualisieren (`git pull` oder neues Zip), dann `.\install.ps1` mit dem Tablet am USB-Kabel: Die
  Launcher-App ist neu. Für Kartenposition und Kisten `.\install.ps1 -MapFollow`.

## 5.9 – 28.12.2026

Die Helligkeit des Tablets lässt sich jetzt direkt in der Leiste verstellen.

### Tablet
- **Helligkeit:** Der neue Halbkreis unten in der Leiste klappt einen Regler auf, auch ohne Verbindung zum PC. Ganz links
  bleibt der Bildschirm schwach an. Eine automatische Helligkeit schaltet der Regler dabei aus. Im Begleit-Modus gilt
  er nur, solange Tablet Deck vorn ist, und lässt die Einstellungen des Geräts unverändert. Auf Handys fehlt der Knopf, dort reicht der Platz in der Leiste nicht.
- **Felder schließen sich selbst:** die Helligkeit 3 Sekunden nach der letzten Berührung, das Ton-Feld nach 6 Sekunden.
  Solange ein Finger aufliegt oder die Geräteliste offen ist, bleiben sie stehen.

### Aktualisieren
- Projektordner aktualisieren (`git pull` oder neues Zip), dann `.\install.ps1` mit dem Tablet am USB-Kabel: Die
  Launcher-App ist neu.

## 5.8 – 27.12.2026

Cockpit Live bekommt eine Systemkarte, gesprochene Ansagen und neue Seiten für Sprung, Landung und Geschütz, und es
reagiert deutlich schneller. Der Zweitbildschirm (spacedesk) ist jetzt optional.

Die neuen Funktionen für Star Citizen sind mit Testdaten geprüft, aber noch nicht vollständig im Spiel. Rückmeldungen gern als Issue.

### Star Citizen (Cockpit Live)
- **Schnellere Reaktion:** Reiter schalten beim Berühren um (am Tablet gemessen 65 bis 135 ms statt rund 560 ms), und
  Schaltzustände gehen sofort ans Tablet statt im Takt von 200 ms.
- **Quantumsprung:** unterwegs die Zeit bis zur Ankunft groß, dazu Tempo, Restentfernung und ein Streckenbalken mit
  Startort. Am Ende steht „Angekommen“ oder „Sprung abgebrochen“.
- **Bodennähe:** beim Anflug unter 5 km Höhe über Grund, Sinkrate, Zeit bis zum Boden und Fahrwerk, mit Warnfarben.
- **Karte** (Vorgabe: aus): eigener Reiter mit Sternsystem, deinem Ort und Entfernungen, Zoom mit zwei Fingern. Beim Sprung
  wandert die Marke mit. Eingeschaltet lädt der PC die Ortsdaten von [UEX](https://uexcorp.space); aus dem Spiel wird nichts gesendet.
- **Flugzeit vor dem Sprung:** bei eingeschalteter Karte aus deinen eigenen Sprüngen geschätzt, je Schiff.
- **Ansagen** (Vorgabe: aus): gesprochene Hinweise auf Englisch bei Landung, Quantumsprung und im Kampf, am PC oder am
  Tablet. Einstellen im Editor unter Einstellungen.
- **Waffen und Geschütz:** Ein Tipp auf „Waffen bereit“ zeigt jede Waffe einzeln. Am Geschützplatz gibt es eine eigene Seite.
- **Reichweite und Verdienst:** wie lange der Wasserstoff noch reicht, für wie viele Sprünge der Quantum-Treibstoff, und
  wie sich dein Kontostand seit Spielstart verändert hat.
- **Joystick-Prüfung:** Hinweis, wenn beim Spielstart ein sonst vorhandener Joystick fehlt oder die Reihenfolge anders ist.
- **Hinweise aus dem Spiel-Log:** „Hangar bereit“ und „Quantum-Ziel verdeckt“ (nur mit englischer Spielsprache).
- Der Hub liest die Telemetrie jetzt mit, solange das Spiel läuft, auch ohne offenes Panel. Was dabei am PC gespeichert
  wird, steht in [docs/star-citizen.md](docs/star-citizen.md).

### Einrichtung
- **spacedesk nur noch auf Wunsch:** `install.ps1 -Spacedesk` richtet den Zweitbildschirm ein, `-RemoveSpacedesk` schaltet
  ihn ab und deaktiviert die App am Tablet (sie belegt dort rund 250 MB Speicher). Wer ihn schon nutzt, behält ihn.
- `-RemoveHeadTracking` entfernt das Headtracking. Der bisher beschriebene Weg `-HeadTracking:$false` bricht beim Aufruf mit
  `powershell -File` ab.

### Hub
- **Taste blieb ohne Wirkung:** Wer bei gesperrtem PC oder laufendem Bildschirmschoner auf eine Taste tippte, konnte sie
  bis zum Neustart des Hubs nicht mehr benutzen. Ein abgelehntes Loslassen (z. B. eingerastetes VoIP) holt der Hub jetzt nach.
- Der Hub startet auch, während Windows keine Eingaben annimmt.
- Halte-Tasten mit Mindestdauer (`press_ms`) bleiben bei schnellem erneutem Druck nicht mehr hängen.

### Aktualisieren
- Projektordner aktualisieren (`git pull` oder neues Zip) und den Hub neu starten.
- Die Launcher-App ist bis auf die Versionsnummer gleich.

## 5.7.2 – 26.12.2026

Korrektur für die Karten-Kachel: Wischen geht bei Map Genie auch unten links.

### Karten
- **Map Genie nahm Wischen und Tippen unten links nicht an:** Über der Karte lag dort bei eingeklappter Seitenleiste
  der leere, unsichtbare Werbeplatz der Seite (etwa 15 % der Fläche) und fing die Berührungen ab. Er lässt sie jetzt zur Karte durch.

### Aktualisieren
- Neue Launcher-App installieren. Am Hub ändert sich nichts.

## 5.7.1 – 23.12.2026

Korrekturen für Star Citizen (Cockpit Live): Tasten reagieren sofort, und das Schiff bleibt nach NAV/SCM drehbar.

### Star Citizen
- **Schiff ließ sich nach manchen Tasten nicht mehr drehen (z. B. NAV/SCM, Kabinenlicht):** Vom Hub vergebene
  Kombinationen enthielten Shift rechts, im Spiel „Drehung sperren“. Der Hub vergibt sie nicht mehr und ersetzt
  vorhandene, sobald das Spiel beendet ist (nur mit automatischer Belegung). Sofort hilft ein Tipp auf Shift rechts.
- Cockpit Live: **Tasten lösen beim Berühren aus, nicht erst beim Loslassen.** Bisher kamen sie um die Dauer des Drucks
  verzögert an und gingen verloren, wenn der Finger dabei etwas rutschte oder schon ein zweiter auf dem Glas lag.
- Cockpit Live: **Flight Ready** wirkt auch, wenn der Strom schon an ist, und schaltet dann die Triebwerke ein (mit
  eingeschalteter Telemetrie im Spiel). Im Spiel selbst geht Flight Ready nur bei ausgeschaltetem Strom.

### Doku
- Architekturbild im README, dazu `docs/architecture.md` mit Prozessen, Ports und Modulen im Detail.

### Aktualisieren
- Projektordner aktualisieren (`git pull` oder neues Zip), Star Citizen beenden und den Hub neu starten.
- Die Launcher-App ist bis auf die Versionsnummer gleich.

## 5.7 – 21.12.2026

Tablet Deck auf Englisch und Deutsch, mit Anleitungen und Bildern in beiden Sprachen, und ab Android 8.

### Tablet
- **Ab Android 8:** Die App läuft jetzt auch unter Android 8 und 9 (bisher ab 10), getestet mit einem Huawei MediaPad
  M5 Lite 10. `scripts/check_android_api.py` meldet Aufrufe, die für das älteste unterstützte Android zu neu sind.
- Geräte mit PIN oder Muster: Die PIN-Abfrage legt sich nicht mehr über das Panel.
- Im Akkubetrieb bleibt der Bildschirm auch bei gesperrtem Gerät und beim Wechsel von USB auf WLAN an.

### Sprache
- **Oberfläche auf Englisch und Deutsch, Standard ist Englisch.** Betrifft Tablet-Seiten, Launcher-App, Panel-Editor,
  Taskleiste, Meldungen, mitgelieferte Panels, Vorlagen und Dashboards sowie die Einrichtung. **Wer von einer älteren
  Version kommt, sieht nach dem Update Englisch;** zurück auf Deutsch: Editor → Settings → Language, oder
  `"language": "de"` in `config.json`. Eigene Panels und Dashboards bleiben, wie sie beschriftet sind.
- Die Launcher-App bekommt die Sprache vom Hub (dafür die neue App installieren, eine ältere bleibt deutsch). Ist gerade
  ein Spiel vorn oder die Kamera an, wechselt sie erst danach.
- `install.ps1 -Language en|de`; die geführte Einrichtung fragt beim ersten Mal. Die Browser-Erweiterung (1.3) folgt der
  Sprache des Browsers.
- Logs bleiben deutsch.

### Doku
- **Alle Anleitungen und Bilder gibt es auf Englisch und Deutsch,** Umschalter mit Flagge oben auf jeder Seite. Die deutsche
  README heißt jetzt `README.de.md`. `scripts/screenshots.py` erzeugt die Bilder je Sprache und braucht keinen laufenden Hub mehr.
- Übersicht des Tablets mit Leiste, Bilder von Web, Karten und PC-Werten, zweite DayZ-Seite; der Rundgang zeigt nur
  noch Cockpit Live.

### Panels und PC-Werte
- Beispiel-Panels für Gears of War: E-Day (Tasten laut Magic Game World) und Hogwarts Legacy. Beide nicht im Spiel geprüft,
  bitte mit der eigenen Belegung vergleichen.
- Englische Oberfläche: kurze Kernnamen (`P3`) in den Kerntakten, Quelle der Vorlagen im Dialog „Automatisch“ übersetzt.

## 5.6 – 21.12.2026

Star Citizen in den Farben des Schiffsherstellers und Headtracking über die Kamera des Tablets.

### Star Citizen
- **Cockpit Live in den Farben des Schiffsherstellers:** Rahmen, Überschriften, Hologramm und Hintergrund wechseln mit
  dem Schiff. Der Hub liest die Farben aus der eigenen Spielinstallation (ohne StarBreaker: Ersatzfarben für sieben
  Hersteller). Zustandsfarben und aktive Tasten bleiben gleich. Je Gerät abschaltbar (Editor → Einstellungen → Geräte).
- **Headtracking über die Tablet-Kamera (optional):** Kopf drehen, umschauen. Einrichten mit `install.ps1 -HeadTracking`
  (auch Frage in `einrichten.bat`, Vorgabe Nein; neu und noch wenig erprobt), einschalten nur per Kamera-Knopf am Tablet. Zu Fuß
  pausiert es von selbst, im Sitz läuft es weiter. Bilder gehen nur per USB an
  den eigenen PC und werden nicht gespeichert. Einzelheiten: `docs/headtracking.md`.
- **Cockpit Live, „Gimbal-Ziel“:** schaltet entriegelte Waffen zwischen Blick und Zeiger um, auch für Tobii und TrackIR.
  Dazu „Blick mittig“ zum Zentrieren.

### Doku
- Neue Bilder aller Seiten von Cockpit Live, ein Rundgang und alle Herstellerfarben als GIF (`scripts/screenshots.py`
  erzeugt sie neu, mit einem erfundenen Schiff). README und Anleitungen durchgesehen und berichtigt.

## 5.5 – 21.12.2026

Star-Citizen-Panel **Cockpit Live** im HUD-Look, mit Schiffs-Hologramm, Industrie- und Handy-Seite; die Einrichtung
übernimmt jetzt auch die Tastenbelegung.

### Star Citizen
- **Cockpit Live am Handy:** Im Hochformat zeigt die Ansicht eine feste Seite für ein Handy neben dem HOTAS, mit
  Schildverteilung, Energie, Abwehr, Flug- und Waffensystemen, Quantum-Modus, Landung, Licht und Türen. Sie enthält
  nur Funktionen, die am HOTAS fehlen oder ungünstig liegen. Start-Panel des Handys: `star-citizen/std--live`.
- **Cockpit Live:** neue Seite **Flug** für den Reiseflug (Instrumente, Energie, Schalter, Treibstoff); die bisherige
  Seite „Reise“ ist darin aufgegangen. Start & Landung erscheint gelandet, mit ausgefahrenem Fahrwerk oder tief über Grund.
- **Cockpit Live, neuer Aufbau:** Warnleiste unter dem Auftrag (Zustand, Warnlampen, Fehlerspeicher als Fenster) und
  feste Spalte links mit Schildring, Rumpf, Schild, Ködern und eigenen Werten, zu Fuß mit der eigenen Figur und
  „Schiff rufen“. Fußleiste und große Einblendung entfallen am Tablet. ESP steht nur noch auf der Handy-Seite.
- **Cockpit Live, Instrumente:** Tempo mit Boost-Bogen, Höhe, Kursband, Steigrate und G-Last je Seite. Schildverteilung
  als Quadrat mit vier Dreiecken, daneben „Gleich verteilen“ und Schilde an/aus.
- **Cockpit Live, Seite Industrie:** Auswahl, Mining (Fraktur/Extraktion, Module, Scan-Fokus, Ladung abwerfen mit
  Halten) und Salvage (Köpfe, Fokus, Gimbal). Mining und Salvage erscheinen von selbst.
- **Star Citizen einrichten:** `install.ps1 -StarCitizen` (auch in `einrichten.bat`) lädt StarBreaker und liest die
  Standardbelegung aus dem Spiel; nach einem Spiel-Patch erneuert der Hub sie selbst. Mit `-BindKeys` belegt er
  Aktionen ohne Taste automatisch. Das Tablet zeigt Tasten ohne Belegung an.
- **Cockpit Live ist jetzt das einzige mitgelieferte Star-Citizen-Panel.** Die älteren Panels „Cockpit“ und „Handy
  (hochkant)“ sind entfernt; wer sie im Editor kopiert hat, behält die Kopie.
- **Einrichtung vollständig:** `install.ps1` fragt nach dem HUD-Look (`-Hud`) und meldet Telemetrie-Schalter, die im
  Spiel noch aus sind.
- **Rundumschild:** Schiffe ohne einzelne Schildseiten zeigen eine Blase statt vier Felder ohne Wirkung.
- **Hologramm bei Schaden:** blitzt bei Treffern rot auf und flackert bei beschädigtem Rumpf.
- **Cockpit Live, Hologramm (optional):** Das eigene Schiff als 3D-Modell im Schildring, vom Hub einmal je Schiff aus
  der eigenen Spielinstallation erzeugt (StarBreaker, siehe `docs/star-citizen.md`).
- **Cockpit Live, zu Fuß:** VoIP zum Einrasten mit deutlicher Anzeige; braucht im Spiel eine einzelne Taste statt
  `LALT+Num+`. Die Gesten sind auf die Handy-Seite umgezogen, die zu Fuß jetzt eigene Tasten zeigt.
- Aktionen ohne Taste im Spiel (Türen, NAV/SCM, G-Schutz, Mining-Modus …) funktionieren in Cockpit Live jetzt ohne
  eigene Belegung: Der Hub löst sie über die Schnittstelle des Spiels aus, nur auf Tipp.
- Cockpit Live am Handy: auf schmalen Displays (360 px) ist rechts nichts mehr abgeschnitten.

### Farbschemas
- Neue Fläche **HUD**: dunkles Blaugrün wie eine Cockpit-Anzeige, passt zum Akzent Cyan.

### Aktualisieren
- `.\install.ps1 -StarCitizen` ausführen (mit `-BindKeys` fehlende Tasten belegen, mit `-Hud` HUD-Look; oder
  `einrichten.bat` mit Fragen), Star Citizen dabei beenden. Danach den Hub neu starten.
- Im Spiel unter Options › Comms, FOIP, VR & Head Tracking zusätzlich **Game Telemetry Actions** einschalten.
- Die Launcher-App ist bis auf die Versionsnummer gleich.

## 5.4 – 19.12.2026

Neues Star-Citizen-Panel **Cockpit Live** mit dem Live-Zustand aus dem Spiel (offizielle Telemetrie ab Star Citizen 5.0).

### Star Citizen
- **Cockpit Live:** Seiten Kampf, Start & Landung, Reise und Zu Fuß; die passende Seite wählt sich selbst, die Reiter
  bleiben in fester Reihenfolge. Oben der verfolgte Auftrag, unten links ein Fehlerspeicher mit Uhrzeit, unten rechts
  Schild, Rumpf und eigene Gesundheit. Einblendungen melden z. B. „Quantum bereit“ oder kritische Treffer.
- Kampf: Energieverteilung wie im MFD (Waffen, Antrieb, Schilde: Max/+/−/Min, Strom gesamt; Ausschalten nur durch Halten), Schildverteilung
  mit Füllstand je Seite (Rundumschild bei Schiffen mit nur einer Schildfläche), Systeme mit Zustand (G-Schutz, ESP,
  Entkoppeln, Gimbal, Vorhalt Lead/Lag), Abwehr mit Restanzahl, NAV/SCM, Ping, Scan, Nachtsicht.
- Start & Landung: Startbereit-Liste mit Strom, Triebwerken, Flight Ready; Landung, Andocken, Licht, Türen, Notfall.
  Reise: Quantumsprung-Ablauf mit Fortschritt, Treibstoff, Ankunft vorbereiten. Zu Fuß: Körper- und Umgebungswerte.
- Tasten kommen wie bisher aus der eigenen Belegung im Spiel. Notausstieg, Schleudersitz, Selbstzerstörung und
  Respawn lösen erst nach 1 s Halten aus.
- Die Telemetrie muss im Spiel eingeschaltet sein (Options › Comms, FOIP, VR & Head Tracking › Game Telemetry);
  Einrichtung, Datenumgang und Grenzen im README und in `docs/star-citizen.md`. Die Anbindung nutzt Dateien aus dem
  Star Citizen SDK unter den Developer Terms von RSI (`LICENSE-EXCEPTION.md`). Tablet Deck ist unabhängig und weder
  von Cloud Imperium Games noch von RSI unterstützt.
- `scripts/sc_bindings.py --apply-game`: Aktionen, die nur auf der Maus liegen, bekommen zusätzlich eine freie Taste.

### Hub unter Volllast
- Läuft ein Spiel oder ein KI-Modell auf allen Kernen, hing der Hub bisher sekundenlang und das Tablet trennte kurz.
  Hub und adb-Server laufen jetzt mit höherer Priorität; Hänger über 1 s stehen mit Ursache im Log.
- Der Sensor-Helfer läuft ebenfalls mit höherer Priorität, PC-Werte fehlen unter Last nicht mehr.

### Aktualisieren
- `.\install.ps1` erneut ausführen: installiert die neuen Python-Pakete für die Telemetrie (`grpcio`, `protobuf`) und
  den Sensor-Helfer mit neuer Priorität (UAC-Abfrage). Danach den Hub neu starten. Die Launcher-App ist bis auf die
  Versionsnummer gleich.

## 5.3.2 – 29.11.2026

### PC-Werte
- Startet der Sensor-Helfer beim Hochfahren vor dem PawnIO-Treiber, fehlten bisher CPU-Temperaturen, CPU-Leistung und
  alle Mainboard-Werte bis zum nächsten Neustart. Der Helfer öffnet die Sensoren jetzt selbst neu, sobald der Treiber
  bereit ist.

### Web- und Karten-Kachel
- Nach einem kurzen Verbindungsabbruch (z. B. USB-Weiterleitung beim Start) blieb die Seite auf
  „ERR_PROXY_CONNECTION_FAILED“ stehen. Sie lädt jetzt von selbst neu (mehrere Versuche über knapp 6 Minuten).

### Aktualisieren
- `.\install.ps1` erneut ausführen: holt die Launcher-App aus dem Release und aktualisiert den Sensor-Helfer
  (UAC-Abfrage). Der Hub selbst ist unverändert.

## 5.3.1 – 24.11.2026

### Spielerkennung
- Xbox-Spiele (Game Pass) werden auch gefunden, wenn der Xbox-Ordner eines Laufwerks nicht `XboxGames` heißt. Der Hub
  liest den Namen aus `.GamingRoot`; `XboxGames` wird weiterhin durchsucht.

### Aktualisieren
- Nur der Hub ist geändert (neu starten). Die Launcher-App ist bis auf die Versionsnummer gleich.

## 5.3 – 24.11.2026

Ton aus jeder Ansicht erreichbar, ein größeres Touchpad, eine ruhigere Leiste und wählbare **Farbschemas**.

### Ton und Touchpad
- **Ton-Feld:** Lautstärke, Mixer, Ausgabegerät und Wiedergabe sitzen nicht mehr auf der Touchpad-Seite, sondern hinter
  einem kleinen Lautsprecher in der Leiste. Das Feld klappt über jeder Ansicht auf (Panel, Karte, Web …); daneben tippen
  schließt es, ohne eine Taste auszulösen. Der Lautsprecher zeigt, ob der PC stumm ist.
- **Touchpad** über die volle Breite; die Gesten-Hinweise verschwinden nach der ersten Berührung.
- Regler (Ton und Panel): Beschriftung jetzt gut lesbar (Kontrast über 6:1 statt 1,9:1). Stumm-Knöpfe zeigen den Zustand,
  Abspielen/Pause ist ein gemeinsames Symbol.

### Leiste
- Zwei Gruppen: oben die Ansichten als Kacheln, unten kleine Symbole für Touchpad, Ton und Android-Einstellungen.
  Einstellbar je Kachel mit `"small": true` in `launcher.json`; vorhandene Dateien bleiben unverändert (Touchpad und
  Android dort bei Bedarf ergänzen). Hochkant mit wenigen Kacheln bleibt alles groß.

### Farbschemas
- Pro Gerät wählbar (Editor → Einstellungen → Geräte): Fläche (Standard, Schwarz, Hoher Kontrast) und Akzent (Blau,
  Cyan, Violett, Pink, Weiß). Wirkt sofort; alle Kombinationen sind auf Lesbarkeit geprüft. Warn-, Gefahr- und
  OK-Farben bleiben gleich, eigene Dashboards unverändert.

### Aktualisieren
- `.\install.ps1` lädt die APK aus dem Release v5.3. Mit einer älteren App fehlt der Lautsprecher; die Touchpad-Seite
  zeigt dann stattdessen einen Knopf zur Ton-Seite.
- Stalker 2: `profiles/stalker2/zone.json` ist durch ein neu angeordnetes Panel ersetzt (gleiche Tasten; die
  Schnellzugriffe ohne Belegung entfallen, die Taschenlampe ist ein einfacher Tipp statt eines Schalters).

## 5.2 – 23.11.2026

**Geführte Einrichtung** für Leute, die Tablet Deck zum ersten Mal einrichten.

### Installation
- **`einrichten.bat` doppelklicken** (oder `.\install.ps1 -Interactive`): erklärt jeden Schritt und umgeht die
  Ausführungsrichtlinie nur für diesen Aufruf.
  - Prüft den Ordner: unter `C:\Program Files` bricht sie mit Erklärung ab (dort darf der Hub nicht schreiben),
    bei Downloads/OneDrive fragt sie nach.
  - Fragt, ob Zweitbildschirm (spacedesk) und alle PC-Werte (Sensor-Helfer, UAC) eingerichtet werden sollen.
  - Prüft die Verbindung zum Tablet Schritt für Schritt: kein Gerät (Entwickleroptionen, USB-Debugging,
    Datenkabel, auch der Samsung-Weg), Freigabe-Dialog am Tablet, „offline“, mehrere Geräte.
  - Liest das Tablet aus (Modell, Android, RAM, Grafik, Auflösung, Root) und schlägt passend vor: Begleit-Modus
    ohne Root, Light-Modus bei höchstens 3 GB RAM ohne Adreno-Grafik.
  - Prüft am Ende, ob sich die App am Tablet beim PC meldet.
- Vor der APK-Installation weist das Skript auf Rückfragen am Tablet hin (z. B. Google Play Protect: „Trotzdem
  installieren“) - sonst wartet die Installation scheinbar ohne Grund.

### Aktualisieren
- Nur Installationsskripte und Doku sind neu; Hub, Webseiten und Launcher-App sind gegenüber 5.1 unverändert
  (nur die Versionsnummer der App). `.\install.ps1` lädt die APK aus dem Release v5.2.

## 5.1 – 23.11.2026

Karten für alle installierten Spiele, ein Karten-Reiter im Editor und ein **Light-Modus** für schwache Tablets.
Anlass war ein Samsung Tab A 10.1 (2 GB, Mali-Grafik) im Begleit-Modus, bei dem die 3D-Sternenkarte die App
sekundenlang blockierte, bis Android „App reagiert nicht“ meldete.

### Karten
- Der Hub schlägt **alle installierten Spiele** (Steam, Epic, GOG …) im Hintergrund bei Map Genie nach, nicht erst
  das laufende. Gefundene Karten stehen sofort im Kartenmenü und bleiben nach einem Hub-Neustart erhalten
  (`mapgenie_cache.json`, 30 Tage). Eine Anfrage nach der anderen, nach einem Netzfehler 30 Minuten Pause.
- Map Genie wird **direkt auf die Karte** verlinkt (z. B. Enshrouded → „Embervale“), bei mehreren Karten je ein
  Eintrag. Bisher landete man auf der Übersichtsseite.
- Die Karten-Kachel lädt keine Werbe- und Messdienste mehr (spart Speicher und Rechenzeit).

### Editor: Reiter „Karten“
- Kartenliste je Spiel bearbeiten: hinzufügen, umbenennen, löschen, sortieren (erste = Standard), als „schwer“
  markieren, **Bei Map Genie suchen**, **Zeigen** (öffnet die Karte sofort am Tablet), **Standard** (eigene Liste
  verwerfen).
- Gespeichert wird in `maps.json` (nicht im Git, nicht im Zip). `games.json` bleibt unverändert und darf beim
  Update überschrieben werden.
- Kartenadressen werden strenger geprüft (nur `https`, Host aus Buchstaben/Ziffern/Punkt/Minus, keine doppelten,
  höchstens 30). Eine eigene `games.json`, die dagegen verstößt, meldet der Hub als fehlerhaft.
- Der Hinweis „Mitgeliefert und schreibgeschützt“ erscheint nur noch im Reiter Panels.

### Light-Modus (schwache Tablets)
- Pro Gerät, Standard aus: Kartenseiten sehen die Pixeldichte 1 (eine 3D-Karte zeichnet bei Dichte 1,5 nur noch
  etwa 44 % der Pixel), schwere Karten (z. B. Ark Starmap) werden nicht von selbst gewählt, verdeckte Seiten
  werden freigegeben, solange die Karte offen ist, Hub-Seiten ohne Schatten und Übergänge.
- Einschalten: `.\install.ps1 -Light`, im Editor unter **⚙ Einstellungen → Geräte**, oder direkt am Tablet: Hängt
  die Karte mehrmals, zeigt die Kachel „Die Karte bremst dieses Gerät“ mit **Light-Modus einschalten**.
- Unabhängig davon gibt die App verdeckte Ansichten frei, wenn Android knappen Speicher meldet.
- Kartenwahl: Eine im Menü (oder per „Zeigen“) gewählte Karte gilt als bewusste Wahl und bleibt, auch im
  Light-Modus. Was vor 5.1 gewählt wurde, zählt als „zuletzt gezeigt“ – im Light-Modus kann daher einmalig eine
  leichte Karte statt einer früher gewählten schweren erscheinen.

### Aktualisieren
- **Hub und Launcher-App gemeinsam aktualisieren:** Light-Modus, Hänger-Hinweis, Werbesperre und „Zeigen“ aus dem
  Editor brauchen die neue App; ältere Apps ignorieren die neuen Nachrichten einfach.
- Launcher-App: `.\install.ps1` (lädt `tablet-deck.apk` aus dem Release v5.1, falls `tools\jdk` und
  `tools\android-sdk` fehlen), oder `python android/build.py`, dann
  `tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.
- Hub: Bridge neu starten (Taskleisten-Symbol → Beenden, dann geplante Aufgabe „Tablet Deck Bridge“ starten).
  Beim ersten Start schlägt er alle installierten Spiele bei Map Genie nach (einige Minuten im Hintergrund).
- Schwaches Tablet: `.\install.ps1 -Light` (mit angestecktem Tablet; bei Bedarf zusammen mit `-Companion`).

## 5.0.1 – 22.11.2026

Fehlerbehebungen aus der ersten Einrichtung auf einem fremden PC.

### Installation
- APK-Installation brach auf manchen Tablets mit `failed to write; splice failed: EINVAL` ab (neuere adb-Versionen
  übertragen per „Streamed Install“). `tablet\setup-launcher.ps1` versucht es dann selbst mit `--no-streaming`.
  Hinweis in `docs/install.md` (Fehlerbehebung).

### Launcher-App
- Begleit-Modus: Die Zurück-Taste schickt die App jetzt in den Hintergrund. Bisher tat sie nichts (richtig nur für
  den Startbildschirm-Modus), und weil die App die Systemleisten ausblendet, kam man je nach Gerät nicht mehr aus
  ihr heraus. Im Startbildschirm-Modus bleibt die Taste ohne Wirkung.

### Aktualisieren
- Launcher-App: `.\install.ps1` (lädt `tablet-deck.apk` aus dem Release v5.0.1, falls `tools\jdk` und
  `tools\android-sdk` fehlen), oder `python android/build.py`, dann
  `tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.
- Hub und Webseiten sind unverändert.

## 5.0 – 21.11.2026

Mit 5.0 ist der Betrieb mit **mehreren Geräten** vollständig: Tablet und Handy (oder zwei Tablets) gleichzeitig,
jedes mit eigener Betriebsart, eigenen Kacheln und eigenem Start-Panel, eins davon Hauptgerät für „An Tablet
senden“. Die Grundlagen kamen mit 4.4, jetzt auch die Einrichtung.

### Installation
- `.\install.ps1 -ListDevices` zeigt alle angesteckten Android-Geräte mit Seriennummer, Modell und ob der
  Launcher schon installiert ist. Ändert nichts und läuft vor der Python-Einrichtung.
- `.\install.ps1 -Serial <Seriennummer>` richtet nur dieses Gerät ein. Sind mehrere angesteckt und fehlt
  `-Serial`, fragt das Skript per Nummer, welches (bisher brach es ab).
- `-Companion` setzt den Begleit-Modus für das eingerichtete Gerät (`tablet_modes` in `config.json`), andere
  Geräte bleiben unverändert. Nur beim allerersten Gerät (allein angesteckt, ohne `-Serial`) wird er zusätzlich
  Standard für alle (`tablet_mode`), mit `-SkipTablet` nur Standard. Wurde kein Gerät eingerichtet, meldet das
  Skript, dass `-Companion` nicht eingetragen ist.
- Spacedesk-Prüfung, Magisk-Module (`tablet\install-module.ps1 -Serial`) und Neustart treffen das gewählte Gerät.
- Per WLAN-adb verbundene Geräte (`IP:Port`, `adb-…`) richtet das Skript nicht ein (der Hub koppelt per USB).
- `-Check` prüft das eine angesteckte Gerät gezielt, auch wenn daneben ein Gerät `unauthorized`/`offline` hängt.
- `docs/install.md`: Abschnitt „Weiteres Gerät“ (Schritt für Schritt), Schalter-Tabelle ergänzt.

### Aktualisieren
- Launcher-App auf jedem Gerät: `.\install.ps1 -Serial <Seriennummer>` (baut die APK, wenn `tools\jdk` und
  `tools\android-sdk` im Projekt liegen, sonst lädt es `tablet-deck.apk` aus dem Release v5.0), oder
  `python android/build.py`, dann `tools\platform-tools\adb.exe -s <Seriennummer> install -r android\build\tablet-deck.apk`. Die App selbst ist
  gegenüber 4.4 unverändert (nur die Versionsnummer).
- Hub und Webseiten sind unverändert.

## 4.4 – 21.11.2026

### Mehrere Geräte
- Der Hub führt eine Geräteliste (`devices.json`, nicht im Git): Jedes per USB gekoppelte Gerät mit Launcher wird
  eingetragen, das erste wird **Hauptgerät**. Der Launcher bekommt dabei seine Kennung und meldet sich damit auch
  im WLAN.
- „An Tablet senden“ geht ab zwei Geräten nur ans Hauptgerät. Ist es nicht verbunden, kommt eine Fehlermeldung,
  die Seite geht nicht an ein anderes Gerät. Umstellen: Taskleisten-Symbol → „Webseiten senden an“.
- Pro Gerät in `devices.json` einstellbar: `name`, `mode` (`home` oder `companion`, geht `tablet_modes` vor),
  `rotation` (0-3, `null` = nicht anfassen), `tiles` (welche Kacheln die Leiste zeigt) und `panel` (Start-Panel).
  Wirksam nach Hub-Neustart, die Betriebsart beim nächsten Anstecken per USB. Ansichtswechsel bekommen nur Geräte
  mit der Kachel. Mit nur einem Gerät ändert sich nichts. Details: `docs/install.md`.
- Ungültige Werte in `devices.json` werden mit Logeintrag ignoriert. Ist die Datei nicht lesbar, überschreibt
  der Hub sie nicht.

### Launcher
- Läuft ab Android 10 (im Begleit-Modus), getestet mit einem Huawei-Handy (EMUI 10). EMUI braucht dafür die
  Freigabe unter Akku → App-Start (siehe `docs/install.md`).
- Hochkant steht die Leiste unten statt links. Handys mit Notch: Inhalt reicht bis in den Kamera-Ausschnitt.

### Panel und Touchpad
- Neues Star-Citizen-Panel **Handy (hochkant)**: Seite „Schilde“ mit großem Schildfeld, Energieverteilung und
  Abwehr, Seite „Komfort“ mit Systemen, Schiff und Pilot.
- Das Schildfeld passt sich der Fläche an, statt fest im Format 3:2 zu zeichnen. Im Cockpit füllt es seinen
  Rahmen.
- Welches Panel ein Gerät zeigt: Wahl von Hand an diesem Gerät, sonst sein Start-Panel, sonst das zuletzt
  gezeigte.
- Touchpad-Seite hochkant: Touchpad oben, Tasten und Medien darunter, die Seite scrollt.

### Aktualisieren
- Launcher-App auf **jedem** Gerät: `python android/build.py`, dann
  `tools\platform-tools\adb.exe -s <Seriennummer> install -r android\build\tablet-deck.apk`, oder `.\install.ps1`
  (lädt `tablet-deck.apk` aus dem Release v4.4). Danach jedes Gerät einmal per USB anstecken (Kennung).
  Huawei/EMUI: vorher die App-Start-Freigabe setzen (`docs/install.md`).
- Hub neu starten (geplante Aufgabe „Tablet Deck Bridge“ beenden und starten).

## 4.3 – 21.11.2026

### Verbindung
- Tablet blieb nach dem PC-Start auf „getrennt“, obwohl die Bridge es per USB erreichte: Der WebView-Renderer
  hing nach Tagen Laufzeit mit vollem Speicher, das Neuladen der Steuerseite half nicht. Der Launcher erkennt
  das jetzt (Hub antwortet, Steuerseite bleibt 60 s getrennt) und ersetzt den Renderer selbst, höchstens
  zweimal je Ausfall. Ohne erreichbaren PC passiert das nie.
- Die Prüfung der Steuerseite alle 20 s lief nicht, solange die Verbindungsversuche schnell scheiterten.
  Sie startet jetzt auch dann.
- Die USB-Prüfung des Launchers nutzt `127.0.0.1` statt `localhost`. Android konnte `localhost` zeitweise nicht
  auflösen, der PC galt dann als weg und der Launcher wechselte unnötig auf WLAN.
- Logcat nennt beim ersten Fehlschlag einer USB-Prüfung den Grund. Die Zeile der Seitenprüfung zeigt, ob der
  Hub erreichbar ist und den wievielten Versuch, bzw. dass die Beendigungen ausgeschöpft sind.

### Installation
- `docs/install.md`, Fehlerbehebung: „Tablet zeigt getrennt, obwohl die Bridge verbunden meldet“.

### Aktualisieren
- Launcher-App: `python android/build.py`, dann
  `tools\platform-tools\adb.exe install -r android\build\tablet-deck.apk`, oder `.\install.ps1` (lädt
  `tablet-deck.apk` aus dem Release v4.3). Hub und Webseiten sind unverändert.

## 4.2 – 19.11.2026

### Panel
- Tastenkürzel stehen nicht mehr unter jeder Taste. Das Panel drückt die Taste selbst, beim Spielen war das
  Kürzel nur zusätzlicher Text. Wer sie sehen will: Panel-Kachel in `launcher.json` mit `"path": "/?keys=1"`
  (wird gemerkt, `?keys=0` schaltet wieder aus). Der Editor zeigt sie wie bisher.
- Tasten erscheinen so, wie sie beschriftet sind („Flight Ready“ statt „FLIGHT READY“). Großbuchstaben nur
  noch für Bereichstitel, Reiter und Hinweise; die Editor-Vorschau zeigt es genauso.
- Gleich große Tasten in einem Bereich haben dieselbe Schriftgröße. Vorher stand z. B. „Entkoppeln“ kleiner
  direkt neben „Quantum“.
- Große Hauptknöpfe („Flight Ready“, „Köder-Panik“) waren im feinen Raster nur 13 px groß, jetzt 18 px.

### Star Citizen
- Schilde: Oben und Unten entfernt (Panel und Vorlagen). Schildgeneratoren haben nur Blase, vorne/hinten oder
  Quadranten; die beiden Aktionen gibt es in der Belegung, sie wirken aber auf keine Schildseite. Die
  Schiffsansicht wird dafür größer.
- Auto-Layout: Ein Schildbereich ohne weitere Tasten füllt seinen Rahmen, auf „Flug & Kampf“ bleibt keine
  Lücke mehr.

### Installation
- `install.ps1` läuft auf einem frischen PC durch: Python wird für alle Benutzer installiert (Anfrage nach
  Administratorrechten; nur mit `-SkipSensors` für den eigenen Benutzer), der python.org-Installer ist bis
  zum Start gegen Austausch gesperrt.
- Launcher-APK aus dem Release: Prüfsumme ist Pflicht, dazu wird das Signaturzertifikat gegen
  `android/release-cert.sha256` geprüft. Eine vorhandene APK wird nur ohne Download genommen, wenn ihre
  Version passt.
- Abgelehnte Administratorrechte und andere Installer-Fehler werden klar gemeldet.
- Wechsel von einer selbst gebauten auf die Release-APK (oder umgekehrt): `tablet/setup-launcher.ps1` meldet
  die andere Signatur jetzt klar und nennt den nötigen `adb uninstall`.

### Aktualisieren
- Launcher-App (nur Versionsnummer neu, keine Funktionsänderung): `python android/build.py`, dann
  `tools\platform-tools\adb.exe install -r android\build\tablet-deck.apk`, oder `tablet-deck.apk` aus dem Release.
- Hub neu starten (geplante Aufgabe „Tablet Deck Bridge“ beenden und starten), die Tablet-Seiten laden dann neu.

## 4.1 – 18.11.2026

### Tablet schläft mit dem PC
- Beim Herunterfahren, beim Neustart und beim Abmelden von Windows wird das Tablet nur noch schlafen gelegt
  (Bildschirm aus), nicht mehr ausgeschaltet. Liefert der PC auch ausgeschaltet USB-Strom (z. B. BIOS „ErP“
  aus, nötig für Wake on LAN), startete ein ausgeschaltetes Tablet wegen `off-mode-charge 0` nach etwa einer
  Minute von selbst wieder. Beim Start des PCs weckt der Hub das Tablet wie bisher.
- Per WLAN verbundene Tablets werden nach dem PC-Start ebenfalls wieder geweckt: einmal pro Start bzw.
  Schlafbefehl, nicht nach jedem WLAN-Aussetzer. Braucht Root und das Modul `hardening` ab 1.7
  (`tablet/install-module.ps1 tablet/hardening/module -Reboot`).
- Rückfall-Abschaltung im Launcher: fährt das Tablet nur noch ohne Stromquelle herunter (mitgenommen, Akku).
  Am Strom schläft es weiter und prüft alle 30 Minuten erneut; abgesteckt geht es so spätestens 30 Minuten nach dem Abstecken aus.
- Begleit-Modus (ohne Root): per USB wird das Gerät beim Herunterfahren ebenfalls nur schlafen gelegt.

### Dokumentation
- `docs/guide.md`: Bedienungsanleitung mit Bildschirmfotos (Leiste, Spiel-Panels, Touchpad, PC-Werte,
  Editor, automatische Erzeugung, KI, Teilen eigener Panels); Link und Titelbild im README.
- `docs/install.md`: Abschnitt „Tablet schläft mit dem PC“ neu gefasst.

### Aktualisieren
- Launcher-App: `python android/build.py`, dann
  `tools\platform-tools\adb.exe install -r android\build\tablet-deck.apk`.
- Modul `hardening` 1.7 (nur für das Wecken per WLAN nötig, Tablet startet dabei neu):
  `tablet\install-module.ps1 tablet\hardening\module -Reboot`.
- Hub neu starten (geplante Aufgabe „Tablet Deck Bridge“ beenden und starten).

## 4.0 – 17.11.2026
- Spiel-Panels (Star-Citizen-Cockpit), automatische Erstellung mit Auto-Layout, generisches Einlesen der
  Spielsteuerung mit Lernmodus, Standardtasten aus dem Netz und per KI-Suche (Anthropic/OpenAI).
- DayZ-Panel „Waffen & Funk“ (Tasten aus der echten Belegung).
