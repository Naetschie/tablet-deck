# Panels bearbeiten

Der Editor läuft im Browser am PC: Taskleisten-Symbol des Hubs → **Panel-Editor öffnen**.
Er öffnet mit [**Layout**](../games/layout.md), den Reitern und Feldern der Spiel-Ansicht. Eigene Tastenseiten baust du unter **⚙ Einstellungen** → **Tasten-Panels bearbeiten**:

![Panel-Editor](../../bilder/editor.png)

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

Der Reiter **Makros** verwaltet die [Makros](../games/macros.md) der Kachel **Panel**: Name, Spiel (oder alle) und Schritte. Der Reiter **Layout** stellt die
[Reiter und Felder](../games/layout.md) derselben Kachel zusammen.

## Eigene Panels teilen

Eigene Panels sind JSON-Dateien in `profiles/<spiel>/`. Wer eins beisteuern möchte: Regeln und Prüfung in
[CONTRIBUTING.md](../../../CONTRIBUTING.md) (`python scripts/check_contrib.py <datei>`).
