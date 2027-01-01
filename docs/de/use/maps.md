# Karten

![Karten-Kachel mit einer S.T.A.L.K.E.R.-2-Karte von Map Genie](../../bilder/tablet-karten.png)

Die Kachel **Karten** zeigt Ingame-Karten fremder Anbieter. Oben links wählst du Spiel und Karte, oben rechts
geht es zu Neu laden und Vollbild (eine Berührung der Karte blendet beides ein). Läuft ein Spiel, springt die Kachel auf dessen Karte.
Liegt die Karte im Panel, steht **Neu laden** unten links auf ihr: Tipp darauf, wenn sie hängt oder noch die Karte des vorigen Spiels zeigt.

## Auswahl der Karten

- **Woher die Karten kommen:** mitgelieferte Spiele aus `games.json`; für alle anderen installierten Spiele
  (Steam, Epic, GOG …) sucht der Hub im Hintergrund bei Map Genie und bietet jede Karte direkt an, auch wenn das Spiel dort kürzer heißt („Skyrim“).
- **Eigene Liste:** Im Editor unter **Karten** ein Spiel wählen, Karten hinzufügen, umbenennen, löschen und
  mit ↑/↓ sortieren (die erste wird zuerst gezeigt). **Bei Map Genie suchen** schlägt das Spiel neu nach,
  **Zeigen** öffnet eine gespeicherte Karte sofort am Tablet, **Standard** stellt die mitgelieferte bzw.
  gefundene Liste wieder her. Gespeichert wird in `maps.json` am PC; `games.json` bleibt unverändert und
  darf bei einem Update überschrieben werden.
- **Schwer:** markiert aufwendige 3D-Karten (z. B. die Ark Starmap). Geräte im [Light-Modus](../setup/light-mode.md) wählen sie nicht
  von selbst.
- Werbung und Messdienste lädt die Karten-Kachel nicht.
- **Map Genie:** Die beiden Seitenleisten starten eingeklappt, damit die Karte frei ist. Die kleinen Pfeile oben links
  und rechts klappen sie auf; sie bleiben dann offen, bis die Karte neu lädt.

## Karte springt mit

Öffnest du im Spiel die Karte, springt die Karten-Kachel zur selben Stelle auf Map Genie und zeigt dich als Punkt, wo
das Spiel es hergibt mit Blickrichtung. Einrichten: `.\install.ps1 -MapFollow`.

- **Welche Spiele:** alle mit einer flachen Karte, die bei Map Genie gleich gezeichnet ist. Geprüft sind Tainted Grail:
  The Fall of Avalon (Erkennung), Gothic 1 Remake (im Spiel), Enshrouded und Conan Exiles (an Bildern aus dem Spiel). Drehbare und schräge 3D-Karten (Skyrim) und anders gezeichnete Karten erkennt der PC nicht.
- **Beim ersten Mal** liest das Tablet die Karten des laufenden Spiels einmal ein (je Karte etwa 10 bis 40 Sekunden, bei
  mehr als acht Karten nur die geöffneten; zart gezeichnete Karten wie die von Enshrouded liest es danach noch einmal genauer, das dauert ein paar Minuten). Lass die Karte dabei offen; im Panel füllt sie so lange die ganze Ansicht. Neu einlesen, etwa nach einem großen
  Karten-Update: die Datei des Spiels im Ordner `mapfollow` am PC löschen und den Hub neu starten.
- **Ein kurzer Blick genügt:** Der PC nimmt sofort nach dem Tastendruck eine kurze Bilderserie auf und wertet sie auch
  dann noch aus, wenn die Karte schon wieder zu ist.
- **Was aufgenommen wird:** nur der Bereich des Spielfensters (samt Einblendungen darüber), nur nach einem Druck auf die Kartentaste und nur, wenn das Spiel vorn
  ist. Die Bilder bleiben im Arbeitsspeicher des PCs und werden sofort verworfen. Nur die letzten Bilder jedes Spiels, auf denen die
  Karte zu sehen war (höchstens drei), bleiben dort für **Mein Zeichen zeigen**, bis der Hub neu startet; ans Tablet geht eins davon erst, wenn du auf den Knopf tippst. Im exklusiven Vollbild kann die Aufnahme
  schwarz sein, dann hilft randloses Fenster.

### Fehlende Karten und eigenes Zeichen

- **Fehlen Karten,** steht das in der Auswahl oben links: „1 von 4 Karten eingelesen“. **Fehlende jetzt einlesen** holt sie nach, auch ohne laufendes Spiel.
  Von selbst macht das Tablet weiter, sobald du die Karte im Spiel eine Minute nicht geöffnet hast.
- **Kartentaste und eigene Figur** stehen in `mapfollow.json`: Standard ist **M**. Bei Spielen ohne eigenen Eintrag springt
  die Karte zum sichtbaren Ausschnitt, ohne Punkt.
- **Mein Zeichen zeigen** steht im Panel unter der Karte, solange der Hub dich auf der Karte im Spiel nicht findet (bei Spielen, deren Zeichen er schon kennt, erst nach
  zwei Versuchen). Tipp auf dem Standbild erst ungefähr, dann in der Vergrößerung genau auf dein Zeichen, sieh nach, ob der Kreis richtig sitzt, und tipp auf **Stimmt**.
  Beim nächsten Öffnen der Karte im Spiel gilt es. Findet der Hub dich, aber an der falschen Stelle, zeig dein Zeichen neu: mit dem Fadenkreuz unten links auf der
  Karte im Panel. Am PC steht es genauso im Kartenfenster, ein Klick darauf holt die [Übersicht](pc-window.md) mit dem Standbild nach vorn (ohne Edge: dort
  **Mein Zeichen zeigen** unter dem Eintrag). Beides gibt es, sobald du die Karte im Spiel einmal
  geöffnet hast. Alle gezeigten Zeichen vergisst der Hub, wenn du `eigene.json` im Ordner `mapfollow` am PC löschst und ihn neu startest.
