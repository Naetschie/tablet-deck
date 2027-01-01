# Dashboards

Datei `<name>.json` (Name: 1 bis 40 Zeichen aus Kleinbuchstaben, Ziffern, `_`, `-`; `default` und Windows-Gerätenamen
wie `con` sind gesperrt). Der Hub prüft sie beim Laden (`bridge/dashboard.py`); eine fehlerhafte Datei erscheint
nicht in der Liste und wird geloggt.

**Mitgeliefert und eigen:** Die mitgelieferten Dashboards (`dashboards/deck.json`, `dashboards/mobro.json`) gehören
zum Projekt, werden bei jedem Update ausgeliefert und sind im Editor schreibgeschützt. „Bearbeiten“ legt eine
eigene Kopie in `dashboards/eigene/` an (Name automatisch frei: `deck-eigen`, `deck-eigen-2`, …). Eigene
Dashboards stehen nicht im Git und nicht im Weitergabe-Paket; Updates überschreiben sie nie. Ein eigener Name darf
nicht wie ein mitgelieferter heißen. Gelöschte eigene Dashboards landen in `dashboards/eigene/.papierkorb/`
(wiederherstellbar: Datei zurückkopieren).

**Standard:** Die Kachel „PC-Werte“ (`/stats/` ohne `?d=`) zeigt das Dashboard `stats_dashboard` aus `config.json`
(vom Editor gesetzt, wirkt ohne Hub-Neustart). Fehlt die Einstellung oder das Dashboard (gelöscht), gilt `deck`;
„zurück zum Standard“ entfernt die Einstellung.

**Editor-Kanal `/edit`** (nach der Token-Anmeldung, Antworten bei Fehlern `{"t":"error","req":…,"msg":…}`):
`dash_list` → `{"t":"dash_list","dashboards":[{name,title,origin}],"default":name}`;
`dash_get {name}` → `{"t":"dash_get",name,origin,dashboard}`; `dash_save {name,dashboard}` (nur eigene, geprüft,
atomar) → `dash_saved`; `dash_create {from?,title?}` (leer 1152×800 oder Kopie) → `dash_created` mit `name`,
`dashboard` und der Liste; `dash_rename {name,to}` → `dash_renamed`; `dash_delete {name}` → `dash_deleted`;
`dash_default {name}` (`name` leer/`null` = zurück auf `deck`) → `dash_default`; `dash_schema` → `{"t":"dash_schema",
"schema":…}` mit Widget-Arten, Feldern, Typen, Grenzen, Auswahlwerten und Pflichtfeldern (dieselbe Quelle wie die
Prüfung, `dashboard.schema()`); `dash_sensors` → `{"t":"dash_sensors","sensors":[{id,name,unit,value}],"sources":…}`
mit den aktuellen Werten. Die Antworten auf Anlegen, Umbenennen, Löschen und Standard enthalten `dashboards` und
`default`.

```json
{"title": "…", "width": 1382, "height": 794, "background": "#323232", "widgets": [ {…}, … ]}
```

`width`/`height` sind die Zeichenfläche in beliebigen Einheiten (100 bis 10000). Die Seite skaliert sie auf die
verfügbare Fläche (Seitenverhältnis bleibt, `meet`). Alle Maße der Widgets liegen in diesen Einheiten.
Widgets werden in Listenreihenfolge gezeichnet (das letzte liegt vorn). Pflicht je Widget: `type`, `x`, `y`,
`w`, `h`; optional `group` (Gruppenname für den Editor, `[a-z0-9_-]{1,20}`, ohne Wirkung auf die Anzeige); bei `value`, `gauge`, `bar`, `line` außerdem `sensor` ([ID des Sensors](sensors.md#ids)), bei `text` `text`.

| `type` | Zeigt | Weitere Felder |
|---|---|---|
| `value` | Beschriftung und Wert mit Einheit (`–` bei fehlendem Wert) | `label`, `label_color`, `unit`, `scale`, `decimals`, `gap` (Abstand Beschriftung–Wert), `size`, `color`, `font`, `weight`, `small_unit` (Einheit klein, fest Gewicht 500 - `weight` gilt dann nur für die Zahl), `align` (ohne `label`: `start`/`center`/`end`) |
| `gauge` | Zeigerbogen (240°) | `min`, `max`, `color`, `track`, `thickness`, `zones`, `ring` (`false`: ohne Außenring, der Bogen färbt sich nach Zone) |
| `bar` | Balken von links | `min`, `max`, `color`, `track`, `radius` |
| `line` | Verlauf der letzten `seconds` (Standard 60) mit Höchst-/Tiefstwert links | `seconds`, `min`/`max` (sonst automatisch), `color`, `area` (Füllfarbe unter der Linie), `axis` (`false`: ohne Achsenwerte), `label_color`, `size`, `thickness`, `unit`, `decimals` |
| `text` | fester Text | `text`, `color`, `size`, `font`, `weight`, `align` |
| `clock` | Uhrzeit | `format` (Standard `HH:mm:ss`), `color`, `size`, `font`, `align` (Standard `center`) |
| `date` | Datum | `format` (Standard `DD-MM-YYYY`), sonst wie `clock` |
| `rect` | Rechteck (Karte) | `fill`, `stroke`, `stroke_width`, `radius` |
| `hline` | waagerechte Linie (mittig in `h`) | `color`, `thickness` |
| `cores` | Raster aller vorhandenen `cpu.clock.<n>`: Beschriftung (`P0`, `E8`, `K0`), Takt, Balken - so viele Zellen wie der Hub meldet. Ohne `sensor` | `columns` (Standard 6; bei vielen Kernen mehr, höchstens 16), `row_h` (52), `gap` (10), `size` (15), `label_size` (12), `scale`, `decimals`, `unit` (Standard leer), `min`/`max` der Balken (0 / 5500), `color` (Balken), `color_e` (Balken der E-Kerne), `track`, `label_color`, `text_color`, `weight` |
| `fans` | Liste aller vorhandenen `fan.*` mit Name (aus dem Helfer) und Drehzahl, Trennlinie zwischen den Zeilen. Ohne `sensor` | `row_h` (48; passen nicht alle in `h`, rücken die Zeilen zusammen), `size` (18), `label_size` (13), `unit` (`U/min`), `decimals`, `color`, `label_color`, `separator`, `weight` |

- **Anzeigewert:** `Wert × scale` (Standard 1), `decimals` Nachkommastellen (ohne Angabe 0 ab 100, sonst 1),
  Einheit `unit`, sonst die des Sensors. Die Werte des Hubs sind schon in MHz, MB, KB/s usw.
- **Grenzen** von `gauge`/`bar`: `min`/`max` des Widgets, sonst `min`/`max` des Sensors (`meta`), sonst 0 bis 100.
- **`zones`** (Zeiger): `[{"from": 0.75, "color": "#ff9a00"}]` - ab diesem Anteil der Skala färbt sich der dünne
  Außenring; ohne Angabe bleibt er in `color`.
- **Farben:** `#rgb`, `#rrggbb`, `#rrggbbaa`, `rgb(…)`/`rgba(…)`, `none`, `transparent`.
- **`font`:** `sans` (Standard), `mono`, `head` (Schriften aus `web/lib`). **`size`** ist die Schrifthöhe.
- **Zeit-`format`:** Platzhalter `YYYY`, `MM`, `DD`, `HH`, `mm`, `ss` (Monat `MM`, Minute `mm`).
- Fehlende oder länger als 4 s nicht aktualisierte Werte erscheinen als `–`. `cores` und `fans` zeigen nur, was
  der Hub gerade meldet; ohne Werte bleiben sie leer.

## Dashboard „deck“

`dashboards/deck.json` (Standard) ist das eigene Design im Stil des Tablet Deck: Karten für CPU, GPU, FPS,
Arbeitsspeicher/Netz und Mainboard, Fläche 1152×800 (Tablet ohne Leiste). Kerntakte (`cores`) und Lüfter (`fans`)
passen sich dem PC an; mehr als 32 Kerne zeigt das Raster nicht. Erzeugt mit
`python scripts/make_deck_dashboard.py` - Änderungen am Layout dort vornehmen und neu erzeugen.

## MoBro-Dashboard übernehmen

`python scripts/mobro_import.py [Dashboard.json] [--info …metric-information.json] [--out dashboards/mobro.json]`
wandelt ein Dashboard aus dem MoBro-Datenordner (`%APPDATA%\mobro-data\dashboards\<uuid>.json`) um. Die
MoBro-IDs sind undurchsichtig; die Beschriftung und den Typ jeder Metrik nennt die Datei
`dashboards-metadata/<uuid>.metric-information.json` (liegt neben dem Dashboard-Ordner, wird automatisch
gefunden). Die Zuordnung (Beschriftung, Typ) → Sensor-ID steht als Tabelle `METRICS` im Skript. Was dort nicht
steht, wird gemeldet und nicht übernommen, ebenso Bilder. Abgelesen aus dem MoBro-Screenshot und daher
geschätzt: Zonen und Farben der Zeiger.
