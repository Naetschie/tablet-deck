# Was Tablet Deck liest und sendet

Tablet Deck liest den Bildschirm, die Steuerungsdateien deiner Spiele und bei Star Citizen dessen [Telemetrie](../reference/telemetry.md). Ins Internet geht nur, was hier steht.

## Was der Hub vom Bildschirm liest

Außer bei Star Citizen gibt es keine Schnittstelle zum Spiel. Der Hub liest deshalb vom Bildschirm ab. Von selbst nimmt er nur das
Fenster des Spiels auf, und nur, wenn es vorn ist. Nach einem Tipp am Tablet holt er das Spiel dafür nach vorn; läuft kein erkanntes
Spiel, nimmt er das vordere Fenster. Er liest dabei nicht im Speicher des Spiels und ändert nichts daran.

| Was | Wann | Wie |
|---|---|---|
| Kartenposition | beim Druck auf die Kartentaste | Bildvergleich (OpenCV) mit der eingelesenen Karte von Map Genie |
| Kisten (braucht OpenCV) | von selbst, bei Survival-Spielen | Raster, Symbole und Mengen im Bild, Namen über die Texterkennung |
| Quests, Rezepte, gemerkte Bilder | nach einem Tipp am Tablet | Texterkennung von Windows, ohne Internet |

Bilder fürs Lesen werden danach verworfen. Auf Dauer bleiben im Ordner `gemerkt` die Texte und Listen, die Bilder, die du selbst
merkst, und die Symbole der Dinge. Alles kommt per USB oder WLAN ans Tablet, im WLAN verschlüsselt und nur auf gekoppelte Tablets. Ausschalten kannst du es dort am PC, dann geht nur noch die Position ins WLAN. Ins Internet geht davon nur etwas, wenn
du die KI fragst (Hinweise, Fundorte): dann der Name des Spiels, der Text der Quest
oder die Materialien des Rezepts und die Kategorien der Karte, nie ein Bild. Davon getrennt fragt der Hub einmal je Spiel bei Steam nach dessen Tags
(`bridge/steamkind.py`, abschaltbar): mit der AppID, ohne sie mit dem Namen des Spiels. **Problem melden** (`bridge/report.py`, ab Werk aus) schickt Logs, Angaben zum PC,
die Kistenliste, den eigenen Text und auf Wunsch ein Bild an den Koop-Server, aber nur nach Vorschau und Tipp auf **Senden**. Nur wenn du **Abstürze automatisch senden** einschaltest, gehen nach einem Absturz die bereinigten Logs und die Angaben zum PC ohne Rückfrage dorthin, ohne Bild und Kistenliste, höchstens einmal am Tag. **Mit Freunden teilen** (`bridge/koop.py`, `bridge/share.py`, ab Werk aus) schickt
Überschrift und Inhalt der geteilten Kisten sowie Symbole und Namen der Dinge darin dorthin, außerdem Stellen auf der Karte mit ihrer Notiz, wenn du sie teilst, und deinen Rucksack, solange du ihn zeigst (ab Werk aus). Den Stand einer Runde legt der Hub getrennt unter `gemerkt/<spiel>/runde/` ab, die eigene Liste bleibt, wie sie ist.

## Was ins Internet geht

| Wohin | Was | Wann |
|---|---|---|
| mapgenie.io | Namen der installierten Spiele, eine Anfrage je Spiel und Monat | im Hintergrund, für die Kachel [Karten](../use/maps.md) |
| Steam | AppID oder Name des Spiels | einmal je Spiel, abschaltbar unter **⚙ Einstellungen** → **Art des Spiels** |
| uexcorp.space (api.uexcorp.uk) | nichts aus dem Spiel, nur der Abruf von Orten | nur mit eingeschalteter [Systemkarte](../star-citizen/map.md) |
| Anthropic oder OpenAI | Name des Spiels und der jeweilige Text, nie ein Bild. Suchst du Standardtasten mit **Mit KI suchen**, lädt der Hub danach bis zu vier Seiten, die die KI gefunden hat | nur mit eigenem [KI-Schlüssel](../use/ai.md) und auf Tipp |
| magicgameworld.com, allthings.how, space4games.com | Name des Spiels; danach lädt der Hub die Trefferseiten | nur, wenn du beim [Erzeugen eines Panels](../panels/generate.md) Standardtasten aus dem Netz holst; mit eigener Adresse nur diese Seite |
| euer Koop-Server | geteilte Kisten und Stellen, Symbole und Namen der Dinge (auch berichtigte), dein Rucksack, solange du ihn zeigst, dazu Discord-Nummer, Anzeigename, Sprache und wann du da warst | nur mit [Mit Freunden teilen](#was-der-koop-server-speichert) |
| euer Koop-Server | Bericht mit Logs und Angaben zum PC | nur mit [Problem melden](../use/report-problem.md); ohne Rückfrage nur, wenn du das für Abstürze einschaltest |
| GitHub, winget, python.org, pypi.org, Google (adb, Gesichtsmodell fürs Headtracking) | nur Abruf von Programmen und Paketen | bei Einrichtung und Update |

Was du in den Kacheln **Web** und **Karten** öffnest, lädt wie in jedem Browser aus dem Internet.

## Was der Koop-Server speichert

Der Koop-Server gehört einem von euch ([Anleitung](../coop/server.md)). Tablet Deck betreibt keinen eigenen.

| Was | Wie lange |
|---|---|
| Discord-Nummer, Anzeigename, letzter Besuch | bis du dein Konto löschst |
| deine Sprache und die Namen der Dinge, die du gelesen oder berichtigt hast | bis du die Runde verlässt; leitest du sie, bis sie gelöscht wird |
| Runden mit ihren Mitspielern, Einladungen nur als Prüfsumme | bis die Runde gelöscht wird |
| geteilte Kisten mit den letzten zehn Ständen, Symbole der Dinge | bis die Runde gelöscht wird |
| geteilte Stellen auf der Karte mit Notiz | Bezeichnung und Notiz, bis du die Stelle nicht mehr teilst. Der Ort auf der Karte und deine Nummer auf dem Server bleiben höchstens, bis die Runde gelöscht wird, die anderen sehen ihn nicht mehr |
| dein Rucksack | solange du ihn zeigst |
| [Meldungen](../use/report-problem.md): Logs, Angaben zum PC, Liste deiner Kisten, dein Text und auf Wunsch ein Bild vom Spiel | 30 Tage |

- **Nicht dabei:** keine E-Mail und kein Discord-Token. Den Schlüssel deines PCs kennt der Server nur als Prüfsumme.
- **Mitspieler deiner Runden sehen** deinen Anzeigenamen, ob du online bist und wann du zuletzt da warst.
- **Der Betreiber kann alles lesen,** was hier steht, auch die Kisten jeder Runde und die Meldungen. Was er gesichert oder heruntergeladen hat, kann länger bestehen. Im Log stehen Nummern von Runden und Personen, keine Namen, Adressen oder Schlüssel. IP-Adressen merkt sich der Server nur beim Anmelden, zehn
  Minuten lang und nur im Arbeitsspeicher.
- **Konto löschen** in den Einstellungen entfernt dich dort samt deinen Meldungen und den Runden, die du angelegt hast. Kisten, die du in Runden anderer geteilt hast, bleiben dort ohne deinen Namen.
