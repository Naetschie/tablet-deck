# Farbschema wählen

Am PC im Editor unter **⚙ Einstellungen → Geräte** wählst du je Gerät die **Fläche** (Standard, Schwarz, Hoher Kontrast, HUD)
und den **Akzent** (Blau, Cyan, Violett, Pink, Weiß). Das wirkt sofort: Leiste, Panel, Touchpad, Ton-Feld, Startseite
und das mitgelieferte PC-Werte-Dashboard. Warn-, Gefahr- und OK-Farben bleiben in jedem Schema gleich; eigene
Dashboards behalten ihre Farben. In Star Citizen kommen die Farben des Schiffsherstellers dazu; der Haken
„Star Citizen: Herstellerfarben“ schaltet das je Gerät ab. Eine offene Karte zeigt die neuen Farben nach dem nächsten Wechsel der Kachel.

Pro Gerät im Editor (**⚙ Einstellungen** → Geräte) oder von Hand in `devices.json`:
`"theme": { "surface": "schwarz", "accent": "violett" }`. Vorgabe für alle: `"tablet_theme"` in `config.json`
(Werte: [Einstellungen in `config.json`](../reference/config.md)). Eine ältere Launcher-App färbt nur die Seiten, nicht die Leiste. Nach Änderungen von Hand den Hub
neu starten.
