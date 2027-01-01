# Cockpit Live

Cockpit Live ist das mitgelieferte Panel für Star Citizen. Es zeigt den Zustand aus dem Spiel und wählt die passende Seite selbst. [Einrichten](setup.md) dauert zwei Schritte.

![Rundgang durch die Seiten von Cockpit Live (Beispieldaten)](../../bilder/rundgang.gif)

## Seiten

Die Reihenfolge der Reiter bleibt fest; ein Reiter von Hand gilt, bis der Spielkontext wechselt („zurück zu …“).

- **Start & Landung:** gelandet, Fahrwerk nicht eingefahren oder (in NAV, ohne Kampf-Meldung) weniger als 300 m über
  Grund; zurück zu Flug erst über 600 m. **Kampf:** nicht gelandet, Fahrwerk eingefahren und SCM oder `me.op` =
  `combat`/`missile` (in SCM meldet das Spiel `combat` auch am Boden).
- **Bodennähe:** In der Luft und unter 5 km über Grund stehen (bei eingeschaltetem Strom und Antrieb) auf
  Start & Landung statt der Startliste groß die Höhe über Grund, dazu Sinkrate, Zeit bis zum
  Boden und Fahrwerk. Orange unter 8 s, rot unter 4 s bis zum Boden, aber erst ab 3 m/s Sinkrate (Startwerte, im Spiel
  noch nicht abgestimmt).
- **Flug** zeigt im Quantum-Modus und beim Ausrichten die Sprungschritte statt der Fluginstrumente, unterwegs die Zeit bis
  zur Ankunft groß, dazu Tempo, Restentfernung und zurückgelegte Strecke mit Startort. Das Spiel meldet nur den Rest; die
  Gesamtstrecke merkt sich der Hub beim Beginn des Sprungs; sie fehlt nur, wenn der Hub erst mittendrin startet oder der
  Beginn in eine Datenlücke fällt. Endet der Sprung mit mehr als 5 s Restzeit, meldet die Warnleiste „Sprung
  abgebrochen“ mit der Restentfernung, sonst „Angekommen“; liegt das Ende in einer Datenlücke, kommt keine Meldung.
- **Waffen:** Ein Tipp auf „Waffen bereit“ öffnet die Liste aller Waffen mit Zustand (bereit, nicht bereit, kein Strom);
  gedämpft sind Waffen außerhalb der gewählten Gruppe. Ist eine nicht bereit, steht ihr Name schon in der Kachel.
- **Geschütz:** Am Geschützplatz (`me.role` = `gunner`) zeigt der Reiter Kampf eine eigene Seite: Waffen einzeln, Schilde
  zum Ablesen und die Tasten des Geschützes. „Geschütz verlassen“ muss gehalten werden. Drehwinkel und Ziel meldet das
  Spiel nicht. Ob dort die Waffen des Geschützes oder die des Piloten stehen, ist am Spiel noch nicht geprüft.
- **Industrie:** `me.op` = `mining` oder `salvage` (geht vor allen anderen Regeln, am Spiel noch nicht geprüft); der Reiter
  ohne aktiven Modus zeigt die Auswahl. Werte zu Gestein oder Wrack liefert die Telemetrie nicht.

Modi ohne eigene Seite (Scannen, Betanken) lassen die Seite stehen - Scannen im Kampf bleibt
auf Kampf.

Der letzte Reiter ist die [Karte](map.md). Im Hochformat zeigt ein Handy eine [eigene Seite](phone.md).

## Immer sichtbar

Oben steht der verfolgte Auftrag, darunter die Warnleiste: Zustand in Worten, zehn Warnlampen und „Fehler n“ für den
Fehlerspeicher (Warnungen mit Uhrzeit). Kurze Meldungen wie „Quantum bereit“ erscheinen in derselben Leiste, eine
kritische Warnung geht vor. Ohne Verbindung oder frische Daten steht das dort, und die alten Werte sind gedämpft. Zu Fuß stehen dort Sauerstoff, Strahlung, Atemluft und CrimeStat statt der Schiffslampen.

Die Spalte links bleibt auf allen Seiten gleich (`web/sc/column.js`): im Schiff Name, Schildring je Seite, Rumpf,
Schild, Köder, Störsender und die eigenen Werte, zu Fuß die eigene Figur, das letzte Schiff und „Schiff rufen“.

Jede Seite hat eine Instrumentenleiste (`web/sc/strip.js`), z. B. Tempo mit Boost-Vorrat, Höhe, Kursband,
Steigrate und G-Last. Die Schildverteilung ist am Tablet ein Quadrat aus vier Dreiecken: Tipp auf eine Seite verstärkt
sie, die Mitte nimmt keinen Tipp an; daneben „Gleich verteilen“ und der Strom der Schilde. Am Handy bleibt das Kreuz.

## Bedienen

- Gefährliche Aktionen (Notausstieg, Schleudersitz, Selbstzerstörung, Respawn) lösen erst nach 1 s Halten aus,
  und nur, wenn der Finger dann noch auf der Taste liegt.
- Strom für Waffen, Antrieb, Schilde und gesamt: Tipp schaltet ein, zum Ausschalten eine Sekunde halten.
- Schiffe mit nur einer Schildfläche (`shield.faces` hat einen Wert, z. B. Cutlass Black) zeigen statt der
  Schildverteilung einen Rundumschild ohne Seitentasten.
- **Gimbal-Ziel** (Kampf und Handy) schaltet entriegelte Waffen zwischen Blick und Zeiger um, **Blick mittig** zentriert das
  Headtracking; beides geht auch mit Tobii und TrackIR ([Headtracking mit der Tablet-Kamera](head-tracking.md)).
- Energiestufen und Reaktorleistung meldet das Spiel nicht: Die Energieverteilung hat Tasten und Strom-Lampen,
  aber keine Balken.
- Eigene Star-Citizen-Panels: Schalter „Panels“ oben rechts (erscheint nur, wenn es welche gibt).

## Vom Hub berechnete Werte

- **Verdienst:** Zu Fuß steht links, wie sich dein Kontostand seit Spielstart (bzw. Hub-Start) verändert hat, nach zehn
  Minuten auch je Stunde. Ausgaben zählen mit. Der Wert liegt nur im Arbeitsspeicher; am Handy wird er nicht angezeigt.
- **Reichweite:** Beim Treibstoff steht, wie lange der Wasserstoff bei diesem Verbrauch noch reicht und für etwa wie viele
  Sprünge der Quantum-Treibstoff. Beides schätzt der Hub aus dem eigenen Verbrauch; ohne genug Daten steht dort nichts
  (am Handy nicht angezeigt).

## Hinweise und Warnungen

- **Hinweise aus dem Spiel-Log:** „Hangar bereit“, „Warteschlange für den Hangar“ und „Quantum-Ziel verdeckt“ erscheinen kurz
  in der Warnleiste (am Handy als Einblendung). Sie stehen nicht in der Telemetrie; der Hub liest dafür `Game.log` mit (nur lesend) und gibt nichts
  anderes daraus weiter. Nur mit englischer Spielsprache.
- **Joystick-Prüfung:** Fehlt beim Spielstart ein Joystick, der sonst da ist, oder hat sich die Reihenfolge geändert, steht
  das (etwa 45 s nach dem Start) in der Warnleiste und im Fehlerspeicher (am Handy nur als kurze Meldung). Das gilt für jedes Gerät. Der Hub liest dafür den
  Anfang von `Game.log` und schreibt nie in Spieldateien. Neue Geräte nimmt er still auf; „Benutze ich nicht mehr“ streicht
  ein fehlendes. Was erst im laufenden Spiel aus- oder eingesteckt wird, sieht er nicht.
