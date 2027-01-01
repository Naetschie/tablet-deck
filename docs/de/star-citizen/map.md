# Systemkarte

Der letzte Reiter zeigt das Sternsystem mit deinem Ort und die Entfernungen von dort. Tippe einen Ort an, um
Stationen und Monde zu sehen; beim Sprung wandert die Marke mit. Mit zwei Fingern (oder + und −) zoomst du, mit einem
verschiebst du; „Ganz“ zeigt wieder alles. Ohne bekannten Ort erscheint
das zuletzt gewählte System, sonst Stanton. Ein- und ausschalten direkt auf der Seite (`sc_map` in
`config.json`). Orte und Entfernungen kommen von [UEX](https://uexcorp.space) (ganze Gigameter) und liegen nur lokal in
`sc_map.json`. Die Lage berechnet der Hub daraus: Drehung und Spiegelung sind frei gewählt, der Bereich nahe am Stern ist
vergrößert gezeichnet. Monde und Städte zählen zu ihrem Planeten. Meldet das Spiel keinen bekannten Ort, gilt der letzte
(„zuletzt“). Eine Route setzen kann nur die Sternkarte im Spiel. Mit echten Ortsnamen aus dem Spiel noch nicht geprüft.

## Flugzeit vor dem Sprung

Das Spiel nennt Antrieb und Reisetempo vorab nicht. Bei eingeschalteter Karte misst der Hub
deshalb deine Quantumsprünge und schätzt daraus die Dauer, je Schiff getrennt: in der Liste der Karte und auf der
Quantum-Seite unter „Entfernung“. Nach dem ersten Sprung gilt das nur für ähnlich lange Strecken, mit verschieden langen
Sprüngen für mehr. Nach einem Antriebswechsel beginnt die Messung neu, sobald zwei Sprünge in Folge deutlich in dieselbe Richtung abweichen; ein einzelner
Ausreißer zählt meist nicht. Falsche Werte fallen spätestens nach zwölf weiteren Sprüngen heraus. Gespeichert
werden Schiffstyp, Strecke und Dauer der letzten zwölf Sprünge (`sc_quantum.json`, bleibt am PC). Am Spiel noch nicht geprüft.
