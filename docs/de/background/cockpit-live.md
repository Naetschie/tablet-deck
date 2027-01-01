# So ist Cockpit Live gebaut

Für alle, die das Panel ändern wollen. Bedienung: [Cockpit Live](../star-citizen/cockpit-live.md).

**Cockpit Live** (`panels/star-citizen/live.json`, Ansicht `web/sc/`) zeigt den Zustand aus dem Spiel
([Telemetrie](../reference/telemetry.md)) und wählt die passende Seite selbst: Kampf, Flug, Start & Landung, Industrie, Zu Fuß.

- Die Panel-Datei hat nur eine Seite mit allen Aktionen (`"view": "sc-live"`); die Anordnung macht die Ansicht.
  Der Panel-Client (`web/app.js`) springt bei diesem Feld nach `/sc/`. Tasten kommen wie bei allen
  mitgelieferten Panels aus der Belegung des Spielers (`sc`, siehe [Tastenbelegung](../star-citizen/key-bindings.md)); unbelegte meldet die Ansicht beim Tipp
  („keine Taste belegt“). Der Test `test_sc_live_view_actions_in_panel` prüft, dass jede Aktion der Ansicht in
  der Panel-Datei steht.
- Entwurfsmaß 1152 × 800 Pixel. Die Tablet-WebView hat Pixeldichte 1,33 (nur 866 × 600 CSS-Pixel), dort wird die
  ganze Ansicht verkleinert (`zoom`) statt umgebrochen.
- Ohne Spiel zeigt die Ansicht den Telemetrie-Status und die zuletzt passende Seite; die Tasten gehen trotzdem.
  `/sc/?demo=kampf` (auch `flug`, `landung`, `quantum`, `fuss` …) zeigt Beispieldaten, Tipps senden dann nichts.
- Alle Spieltasten außer den gefährlichen lösen beim Berühren aus (`SCUI.tap`), nicht über `click`: Der käme erst beim Loslassen, fiele
  beim Rutschen des Fingers weg und käme nur vom ersten Finger. Reiter und Menüs bleiben bei `click`.
- Telemetrie kommt bis zu 5-mal pro Sekunde. Solange ein Finger liegt, baut die Ansicht nichts neu (sonst gingen
  Tipps und Halten verloren), danach holt sie den neuesten Stand nach. Tasten werden nur neu gebaut, wenn sich ihre
  Darstellung ändert. Ohne Verbindung meldet ein Tipp „keine Verbindung zum PC“; nach jedem Neuverbinden lädt die
  Ansicht die Belegung neu.

## Bewusste Entscheidungen

- **Review 12860c3:** Ganzzahlig gerundete Werte bleiben Fließkommazahlen (`1234.0`) - für
  JSON und die Anzeige gleich. Ein NaN aus dem Spiel wird in `shield.faces` zu `null` statt die Liste zu kürzen,
  damit die Reihenfolge vorn/hinten/links/rechts stimmt.
- **Review 0f9de42:** Während ein Finger liegt, fasst Cockpit Live Telemetrie-Updates zusammen.
  Eine Warnung, die in dieser Zeit kommt und wieder geht, fehlt im Fehlerspeicher, und die Uhrzeit ist die des
  Nachholens - dafür kann kein Tipp verloren gehen; ein Finger verfällt nach 3 s, länger hängt die Anzeige nie.
  Für `--apply-game` gibt es keinen Test mit Beispiel-XML; die Ausgabe zählt nur wirklich geschriebene Einträge,
  geprüft wird beim Anwenden über den Vergleich mit der Sicherung.
- **Review ae3721e:** Die Datenliste in der README nennt mit „darunter“ nur die persönlichen Werte
  (Ort, Auftrag, Kontostand, CrimeStat, Körperwerte); die vollständige Liste ist die [Schlüssel-Tabelle](../reference/telemetry.md#werte). Das Log
  nennt beim Statuswechsel einen kurzen Grund (Fehlerart), nie Werte aus dem Spiel.
- **Review 65143f2:** Hochformat heißt immer Handy-Seite, auch bei einem hochkant montierten
  Tablet - ein Schalter lohnt erst, wenn jemand das braucht. Das Handy-Layout ist am Gerät (360 × 709 CSS-Pixel) per
  Screenshot geprüft; nichts abgeschnitten.
- **Review 31619da:** Die Einblendung „Quantum bereit“ prüft weiter nur das Hochfahren. Ob
  `qt.cal` im Spiel verlässlich 1 erreicht, ist noch nicht beobachtet; erst nach dem Test im Spiel angleichen.
