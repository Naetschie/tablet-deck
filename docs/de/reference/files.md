# Dateien im Projektordner

Diese Dateien steuern Kacheln, Spiele und Panels. Alle lassen sich von Hand ändern.

## `launcher.json`

Kacheln des Launchers. `web` mit `path` (optional `port` für einen anderen Dienst am PC,
z. B. ein Dashboard; die Bridge leitet ihn per adb weiter), `app` mit Paketname, `browser` für
fremde Webseiten. `"start": true` wählt die Kachel beim Start, `"small": true` zeigt sie nur als
Symbol unten in der Leiste neben dem Ton-Knopf (hochkant nur, wenn es sonst eng wird).
Änderungen werden live übernommen.

## `games.json`

Spiele mit Programmnamen (`exe`, für die Erkennung), Steam-AppID, Reihenfolge der Panels
und Kartenanbietern. Läuft ein Spiel, zeigt die Kachel per USB und im WLAN die Spiel-Ansicht (die Tasten-Panels öffnen dort die drei Punkte,
**Tasten-Panel öffnen**), bei Star Citizen, und im WLAN, wenn du sie dort im Taskleisten-Menü ausschaltest, das erste Tasten-Panel, falls es eines gibt (Wechsel per Reiter bleibt bis zum nächsten Spielwechsel); `"game_panel": false` in config.json schaltet den Kachelwechsel ab.
Installierte Spiele ohne Eintrag (Steam, Epic, GOG usw.) schlägt der Hub im Hintergrund bei Map Genie nach und
bietet deren Karten direkt in der Karten-Kachel an (Ergebnis 30 Tage in `mapgenie_cache.json`). Dabei gehen die
Namen der installierten Spiele an mapgenie.io (eine Anfrage je Spiel und Monat).

Ob ein Spiel ein Survival-Spiel ist (Rezepte und Kisten von Anfang an), sieht der Hub an den Tags bei Steam nach, einmal je Spiel, wenn es zum
ersten Mal gezeigt oder gestartet wird (Ergebnis in `gemerkt/spielarten.json`). **Dafür schickt der Hub das Spiel an Steam:** die Steam-AppID, wenn
sie bekannt ist, sonst den Namen des Spiels. Abschalten: Editor → Einstellungen → **Art des Spiels** oder `"steam_kinds": false` in config.json; dann
gilt nur eine eingebaute Namensliste.

## `profiles/<spiel>/<panel>.json`

Ein Panel (Titel, Seiten, Tasten), live neu geladen. `key` =
Tastenkombination (z. B. `"LALT+F"`), `mode: "hold-confirm"` löst erst nach `holdMs` Halten aus. Tasten
ohne Belegung sind gestrichelt. Ein altes `layout.json` (frühe Versionen) wird beim ersten Start als
`profiles/star-citizen/main.json` übernommen; sonst ist für Star Citizen das mitgelieferte Panel **Cockpit Live**
der Standard (siehe [Cockpit Live](../star-citizen/cockpit-live.md)).

## `panels/<spiel>/<name>.json`

**Mitgelieferte** Panels (im Git und im Zip, schreibgeschützt). Sie erscheinen
im Editor und am Tablet mit Schloss neben den eigenen (`profiles/`), nichts wird verdeckt; intern heißen sie
`<spiel>/std--<name>`. Bearbeiten geht nur über „Kopie bearbeiten“ (landet als `<name>-eigen` in `profiles/`),
Updates ändern daher nie etwas Eigenes. Hat ein Spiel eigene Panels, bleibt das erste eigene das Standard-Panel;
ein mitgeliefertes ist nur der Rückfall. Tasten mit `sc` bekommen beim Laden die echte Star-Citizen-Belegung.
