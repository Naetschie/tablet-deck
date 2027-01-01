# Hologramm, Ansagen und VoIP

Drei Zusätze zu [Cockpit Live](cockpit-live.md).

## Hologramm

In der Schiffsspalte steht statt der Silhouette das eigene Schiff, fest und
steil von oben (die Lage im Raum meldet das Spiel nicht). Ein Treffer am Rumpf blitzt rot auf. Unter 50 % Rumpf wird es orange und
flackert ab und zu, unter 25 % rot und häufiger. Wo der Schaden sitzt, meldet das Spiel nicht.

Das Modell erzeugt der Hub selbst: Sitzt man in einem neuen Schiff, liest [StarBreaker](https://github.com/diogotr7/StarBreaker)
(MIT) es aus der eigenen Spielinstallation, `bridge/holo/convert.py` verkleinert es auf rund 700 KB. Das läuft einmal je
Schiff im Hintergrund mit niedriger Priorität, bei laufendem Spiel gemessen 40 bis 90 Sekunden, und braucht kurzzeitig gut
1 GB Arbeitsspeicher und 100 MB Platte. Nach einem Spiel-Update wird ein Modell neu erzeugt, sobald man wieder in dem
Schiff sitzt; klappt das nicht, bleibt das alte (Grund im
`bridge.log`, neuer Versuch erst nach einem Hub-Neustart).

Eingerichtet wird es mit `install.ps1 -StarCitizen` ([Star Citizen einrichten](setup.md)). In `config.json` geht außerdem
`"holo": {"cache": "D:\\holo", "enabled": false}`. Die Modelle gehören dem Spielhersteller: nur für den eigenen
Gebrauch, nicht weitergeben.

## Ansagen

Gesprochene Hinweise auf Englisch, ab Werk aus: Höhe, Sinkrate und Fahrwerk beim Landen, Ankunft beim
Quantumsprung, Rakete, Schild, Köder und Treibstoff. Einstellen im Editor unter **⚙ Einstellungen → Star Citizen:
Ansagen**: Ausgabe am PC (Standardgerät von Windows) oder am Tablet (nur Hauptgerät), Lautstärke und Gruppen; solange
Star Citizen läuft, lässt sich der Ort auch im Ton-Feld am Tablet umschalten. Es spricht immer nur ein Ort; ist das Tablet nicht verbunden, bleibt es stumm. Funktioniert auch ohne offenes Panel.

## VoIP

Der VoIP-Knopf zu Fuß rastet ein: Ein Tipp hält `foip_pushtotalk_proximity` gedrückt, der nächste lässt los. Solange es
offen ist, steht „VoIP offen“ rot in der Warnleiste jeder Seite (Tipp schaltet aus). Der Hub lässt von selbst los, wenn
die Seite oder das Tablet wegfällt, die Ansicht am Tablet wechselt, das Spiel endet oder der Hub stoppt. Die Aktion
braucht im Spiel eine einzelne Taste auf „Halten“: Die Standardbelegung `LALT+Num+` geht nicht, weil dauerhaft gedrücktes Alt alle
anderen Tasten verändert (aus `N` Fahrwerk würde `LALT+N` Landeerlaubnis). Gesten stehen zu Fuß am Handy.
