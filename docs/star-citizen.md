# Star-Citizen-Belegung für das Panel

<img src="bilder/flaggen/gb.svg" alt="" width="20"> [English](star-citizen.en.md) · <img src="bilder/flaggen/de.svg" alt="" width="20"> **Deutsch**

**Handy am Throttle:** Cockpit Live hat im Hochformat eine eigene, feste Seite („Cockpit“): Jede Taste bleibt
immer an derselben Stelle, damit man sie neben dem HOTAS ohne Hinschauen trifft. Kein Seitenwechsel, kein Auftrag und
kein Fehlerspeicher (das zeigt das Tablet), oben nur Schild, Rumpf und Quantum; Einblendungen bleiben. Drauf sind nur
Cockpit-Funktionen, die am HOTAS (hier X-56) fehlen oder ungünstig liegen: Schildverteilung, Energie (+/− je System,
gleich verteilen), Abwehr (Köder-Panik, Köder-Salve, Störsender), Entkoppeln, G-Schutz, ESP, Scan-Modus, Gimbal, Gimbal-Ziel,
Vorhalt, Quantum-Modus, Landeerlaubnis, Flight Ready, Autolandung, Andocken, Lichter, Nachtsicht, Türen,
Verriegelung. Fahrwerk, VTOL, Ping und Master-Mode bleiben am HOTAS. Ausgewählt nach der eigenen `actionmaps.xml`
(Joystick-Belegungen `js1_`/`js2_`); wer ein anderes HOTAS hat, ändert `PAGES.handy` in `web/sc/sc.js`.
Einrichten: `devices.json` → `"panel": "star-citizen/std--live"` für das Handy (siehe docs/install.md); die Ansicht
wählt die Handy-Seite selbst, sobald sie höher als breit ist. Zu Fuß wechselt sie auf eine zweite feste Seite
(`PAGES.handyfuss`): Gesten, Helm & Visier, Wege, Notfall, oben Gesundheit, Sauerstoff und Durst.

**Cockpit Live** (`panels/star-citizen/live.json`, Ansicht `web/sc/`) zeigt den Zustand aus dem Spiel
(Telemetrie, unten) und wählt die passende Seite selbst: Kampf, Flug, Start & Landung, Industrie, Zu Fuß.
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
- **Karte:** Der letzte Reiter zeigt das Sternsystem mit deinem Ort und die Entfernungen von dort. Tippe einen Ort an, um
  Stationen und Monde zu sehen; beim Sprung wandert die Marke mit. Mit zwei Fingern (oder + und −) zoomst du, mit einem
  verschiebst du; „Ganz“ zeigt wieder alles. Ohne bekannten Ort erscheint
  das zuletzt gewählte System, sonst Stanton. Ein- und ausschalten direkt auf der Seite (`sc_map` in
  `config.json`). Orte und Entfernungen kommen von [UEX](https://uexcorp.space) (ganze Gigameter) und liegen nur lokal in
  `sc_map.json`. Die Lage berechnet der Hub daraus: Drehung und Spiegelung sind frei gewählt, der Bereich nahe am Stern ist
  vergrößert gezeichnet. Monde und Städte zählen zu ihrem Planeten. Meldet das Spiel keinen bekannten Ort, gilt der letzte
  („zuletzt“). Eine Route setzen kann nur die Sternkarte im Spiel. Mit echten Ortsnamen aus dem Spiel noch nicht geprüft.
- **Flugzeit vor dem Sprung:** Das Spiel nennt Antrieb und Reisetempo vorab nicht. Bei eingeschalteter Karte misst der Hub
  deshalb deine Quantumsprünge und schätzt daraus die Dauer, je Schiff getrennt: in der Liste der Karte und auf der
  Quantum-Seite unter „Entfernung“. Nach dem ersten Sprung gilt das nur für ähnlich lange Strecken, mit verschieden langen
  Sprüngen für mehr. Nach einem Antriebswechsel beginnt die Messung neu, sobald zwei Sprünge in Folge deutlich in dieselbe Richtung abweichen; ein einzelner
  Ausreißer zählt meist nicht. Falsche Werte fallen spätestens nach zwölf weiteren Sprüngen heraus. Gespeichert
  werden Schiffstyp, Strecke und Dauer der letzten zwölf Sprünge (`sc_quantum.json`, bleibt am PC). Am Spiel noch nicht geprüft.
- **Verdienst:** Zu Fuß steht links, wie sich dein Kontostand seit Spielstart (bzw. Hub-Start) verändert hat, nach zehn
  Minuten auch je Stunde. Ausgaben zählen mit. Der Wert liegt nur im Arbeitsspeicher; am Handy wird er nicht angezeigt.
- **Reichweite:** Beim Treibstoff steht, wie lange der Wasserstoff bei diesem Verbrauch noch reicht und für etwa wie viele
  Sprünge der Quantum-Treibstoff. Beides schätzt der Hub aus dem eigenen Verbrauch; ohne genug Daten steht dort nichts
  (am Handy nicht angezeigt).
- **Hinweise aus dem Spiel-Log:** „Hangar bereit“, „Warteschlange für den Hangar“ und „Quantum-Ziel verdeckt“ erscheinen kurz
  in der Warnleiste (am Handy als Einblendung). Sie stehen nicht in der Telemetrie; der Hub liest dafür `Game.log` mit (nur lesend) und gibt nichts
  anderes daraus weiter. Nur mit englischer Spielsprache.
- **Ansagen** (Vorgabe: aus): gesprochene Hinweise auf Englisch - Höhe, Sinkrate und Fahrwerk beim Landen, Ankunft beim
  Quantumsprung, Rakete, Schild, Köder und Treibstoff. Einstellen im Editor unter **⚙ Einstellungen → Star Citizen:
  Ansagen**: Ausgabe am PC (Standardgerät von Windows) oder am Tablet (nur Hauptgerät), Lautstärke und Gruppen; solange
  Star Citizen läuft, lässt sich der Ort auch im Ton-Feld am Tablet umschalten. Es spricht immer nur ein Ort; ist das Tablet nicht verbunden, bleibt es stumm. Funktioniert auch ohne offenes Panel.
- **Joystick-Prüfung:** Fehlt beim Spielstart ein Joystick, der sonst da ist, oder hat sich die Reihenfolge geändert, steht
  das (etwa 45 s nach dem Start) in der Warnleiste und im Fehlerspeicher (am Handy nur als kurze Meldung). Das gilt für jedes Gerät. Der Hub liest dafür den
  Anfang von `Game.log` und schreibt nie in Spieldateien. Neue Geräte nimmt er still auf; „Benutze ich nicht mehr“ streicht
  ein fehlendes. Was erst im laufenden Spiel aus- oder eingesteckt wird, sieht er nicht.

Die Reihenfolge der Reiter bleibt fest; ein Reiter von Hand gilt, bis der Spielkontext wechselt („zurück zu …“).
**Industrie:** `me.op` = `mining` oder `salvage` (geht vor allen anderen Regeln, am Spiel noch nicht geprüft); der Reiter
ohne aktiven Modus zeigt die Auswahl. Werte zu Gestein oder Wrack liefert die Telemetrie nicht.
Modi ohne eigene Seite (Scannen, Betanken) lassen die Seite stehen - Scannen im Kampf bleibt
auf Kampf.
Oben steht der verfolgte Auftrag, darunter die Warnleiste: Zustand in Worten, zehn Warnlampen und „Fehler n“ für den
Fehlerspeicher (Warnungen mit Uhrzeit). Kurze Meldungen wie „Quantum bereit“ erscheinen in derselben Leiste, eine
kritische Warnung geht vor. Ohne Verbindung oder frische Daten steht das dort, und die alten Werte sind gedämpft. Zu Fuß stehen dort Sauerstoff, Strahlung, Atemluft und CrimeStat statt der Schiffslampen.
Die Spalte links bleibt auf allen Seiten gleich (`web/sc/column.js`): im Schiff Name, Schildring je Seite, Rumpf,
Schild, Köder, Störsender und die eigenen Werte, zu Fuß die eigene Figur, das letzte Schiff und „Schiff rufen“.
**Hologramm (optional):** In der Schiffsspalte steht statt der Silhouette das eigene Schiff, fest und
steil von oben (die Lage im Raum meldet das Spiel nicht). Ein Treffer am Rumpf blitzt rot auf. Unter 50 % Rumpf wird es orange und
flackert ab und zu, unter 25 % rot und häufiger. Wo der Schaden sitzt, meldet das Spiel nicht.
Das Modell erzeugt der Hub selbst: Sitzt man in einem neuen Schiff, liest [StarBreaker](https://github.com/diogotr7/StarBreaker)
(MIT) es aus der eigenen Spielinstallation, `bridge/holo/convert.py` verkleinert es auf rund 700 KB. Das läuft einmal je
Schiff im Hintergrund mit niedriger Priorität, bei laufendem Spiel gemessen 40 bis 90 Sekunden, und braucht kurzzeitig gut
1 GB Arbeitsspeicher und 100 MB Platte. Nach einem Spiel-Update wird ein Modell neu erzeugt, sobald man wieder in dem
Schiff sitzt; klappt das nicht, bleibt das alte (Grund im
`bridge.log`, neuer Versuch erst nach einem Hub-Neustart).
Eingerichtet wird es mit `install.ps1 -StarCitizen` (siehe „Tastenbelegung“). In `config.json` geht außerdem
`"holo": {"cache": "D:\\holo", "enabled": false}`. Die Modelle gehören dem Spielhersteller: nur für den eigenen
Gebrauch, nicht weitergeben.
**VoIP (zu Fuß):** rastet ein - ein Tipp hält `foip_pushtotalk_proximity` gedrückt, der nächste lässt los. Solange es
offen ist, steht „VoIP offen“ rot in der Warnleiste jeder Seite (Tipp schaltet aus). Der Hub lässt von selbst los, wenn
die Seite oder das Tablet wegfällt, die Ansicht am Tablet wechselt, das Spiel endet oder der Hub stoppt. Die Aktion
braucht im Spiel eine einzelne Taste auf „Halten“: Die Standardbelegung `LALT+Num+` geht nicht, weil dauerhaft gedrücktes Alt alle
anderen Tasten verändert (aus `N` Fahrwerk würde `LALT+N` Landeerlaubnis). Gesten stehen zu Fuß am Handy.
Darüber hinaus hat jede Seite eine Instrumentenleiste (`web/sc/strip.js`), z. B. Tempo mit Boost-Vorrat, Höhe, Kursband,
Steigrate und G-Last. Die Schildverteilung ist am Tablet ein Quadrat aus vier Dreiecken: Tipp auf eine Seite verstärkt
sie, die Mitte nimmt keinen Tipp an; daneben „Gleich verteilen“ und der Strom der Schilde. Am Handy bleibt das Kreuz.
- Die Panel-Datei hat nur eine Seite mit allen Aktionen (`"view": "sc-live"`); die Anordnung macht die Ansicht.
  Der Panel-Client (`web/app.js`) springt bei diesem Feld nach `/sc/`. Tasten kommen wie bei allen
  mitgelieferten Panels aus der Belegung des Spielers (`sc`, siehe unten); unbelegte meldet die Ansicht beim Tipp
  („keine Taste belegt“). Der Test `test_sc_live_view_actions_in_panel` prüft, dass jede Aktion der Ansicht in
  der Panel-Datei steht.
- Entwurfsmaß 1152 × 800 Pixel. Die Tablet-WebView hat Pixeldichte 1,33 (nur 866 × 600 CSS-Pixel), dort wird die
  ganze Ansicht verkleinert (`zoom`) statt umgebrochen.
- Ohne Spiel zeigt die Ansicht den Telemetrie-Status und die zuletzt passende Seite; die Tasten gehen trotzdem.
  `/sc/?demo=kampf` (auch `flug`, `landung`, `quantum`, `fuss` …) zeigt Beispieldaten, Tipps senden dann nichts.
- Gefährliche Aktionen (Notausstieg, Schleudersitz, Selbstzerstörung, Respawn) lösen erst nach 1 s Halten aus,
  und nur, wenn der Finger dann noch auf der Taste liegt.
- Alle anderen Spieltasten lösen beim Berühren aus (`SCUI.tap`), nicht über `click`: Der käme erst beim Loslassen, fiele
  beim Rutschen des Fingers weg und käme nur vom ersten Finger. Reiter und Menüs bleiben bei `click`.
- Telemetrie kommt bis zu 5-mal pro Sekunde. Solange ein Finger liegt, baut die Ansicht nichts neu (sonst gingen
  Tipps und Halten verloren), danach holt sie den neuesten Stand nach. Tasten werden nur neu gebaut, wenn sich ihre
  Darstellung ändert. Ohne Verbindung meldet ein Tipp „keine Verbindung zum PC“; nach jedem Neuverbinden lädt die
  Ansicht die Belegung neu.
- Schiffe mit nur einer Schildfläche (`shield.faces` hat einen Wert, z. B. Cutlass Black) zeigen statt der
  Schildverteilung einen Rundumschild ohne Seitentasten.
- **Gimbal-Ziel** (Kampf und Handy) schaltet entriegelte Waffen zwischen Blick und Zeiger um, **Blick mittig** zentriert das
  Headtracking; beides geht auch mit Tobii und TrackIR ([headtracking.md](headtracking.md)).
- Strom für Waffen, Antrieb, Schilde und gesamt: Tipp schaltet ein, zum Ausschalten eine Sekunde halten.
- Energiestufen und Reaktorleistung meldet das Spiel nicht: Die Energieverteilung hat Tasten und Strom-Lampen,
  aber keine Balken.
- Eigene Star-Citizen-Panels: Schalter „Panels“ oben rechts (erscheint nur, wenn es welche gibt).

Cockpit Live ist das einzige mitgelieferte Star-Citizen-Panel und enthält bewusst wenig, was ohnehin auf einem HOTAS
liegt. Die Panel-Tasten verweisen über das Feld `sc` auf die Spielaktion. Die
Tastenkombination (`key`) wird **aus dem Spiel abgeleitet**:

```
python scripts/sc_bindings.py                                   # Bericht (Standard: Cockpit Live)
python scripts/sc_bindings.py --layout profiles/star-citizen/x.json --write   # eigenes Panel aktualisieren
```

Aktionen, die das Spiel erst nach einer Haltezeit auslöst (`delayed_press`, z. B. Autolandung,
Selbstzerstörung), hält der Hub so lange wie im Standardprofil angegeben (`pressTriggerThreshold` + 100 ms, ab 0,5 s + 300 ms) -
ein Tipp am Tablet genügt.

**Mitgelieferte Panels** (`panels/star-citizen/*.json`) werden vom Skript nicht beschrieben: Der Hub setzt
`key` (und `hold`) von Tasten mit `sc` beim Laden aus derselben Quelle (Standardprofil + eigene
`actionmaps.xml`) und lädt neu, wenn sich eine der Dateien ändert. Aktionen ohne Tastaturbelegung oder unbekannte
Aktionen behalten, was in der Panel-Datei steht. Das Skript bleibt für eigene Panels in `profiles/`.

## Tastenbelegung: automatisch aktuell
Einmal `install.ps1 -StarCitizen` (oder die Frage in `einrichten.bat`), danach hält der Hub alles selbst aktuell:

| Wann | Was |
|---|---|
| `install.ps1`, auch jeder spätere Lauf | StarBreaker in der festgelegten Version laden (SHA-256 geprüft), Belegung prüfen |
| Hub-Start, Spielstart, nach Spielende | Neue Spielversion? Dann die Standardbelegung neu aus dem Spiel lesen |
| wie oben | Neue Spielversion? Dann auch die Farben der Schiffshersteller neu lesen |
| Belegung im Spiel geändert | Panels übernehmen sie innerhalb von Sekunden |
| Nach Spielende (nur mit `-BindKeys`) | Aktionen von Cockpit Live ganz ohne Taste bekommen eine freie Kombination |

**Dasselbe Ergebnis auf einem anderen PC:** `einrichten.bat`, bei „Star Citizen einrichten?“, „Fehlende Tasten automatisch
belegen?“ und „HUD-Look verwenden?“ jeweils Ja (oder `install.ps1 -StarCitizen -BindKeys -Hud`), dann im Spiel die zwei
Telemetrie-Schalter ([unten](#live-zustand-aus-dem-spiel-telemetrie-ab-sc-50)). Von Hand bleibt nur: VoIP im Spiel auf eine
einzelne Taste mit „Halten“ legen und beim Handy das Start-Panel (oben). Hologramme erzeugt der Hub je Schiff beim
ersten Einsteigen aus der eigenen Spielinstallation.
Eigene Star-Citizen-Panels stehen vor Cockpit Live; soll ein Gerät trotzdem damit starten: `"panel":
"star-citizen/std--live"` in `devices.json`.

Eigene Änderungen gehen immer vor; ersetzt wird nur unsere Kopie der Standardbelegung. Mit `-BindKeys`
(`"star_citizen": {"auto_bind": true}` in `config.json`) schreibt der Hub in die `actionmaps.xml` des Spiels: nur bei
beendetem Spiel, mit Sicherung `actionmaps.backup-<zeit>.xml` daneben, nie über eine vorhandene Taste. Auch eine Aktion, deren Standardtaste man selbst gelöscht hat (z. B. weil sie auf dem
Joystick liegt), bekommt so eine freie Kombination; die gelöschte Taste bleibt gelöscht. Wer eine so
belegte Taste im Spiel wieder entfernt, bekommt sie nicht zurück (`sc_keys.json`). Aktionen, die das Spiel über seine
Schnittstelle annimmt, brauchen keine Taste und werden nicht belegt.
Aktionen mit `keyboard=""` in der Standardbelegung sind gesperrt: Das Spiel wirft einen Eintrag beim Start wieder weg
(am 21.12.2026 mit `toggle_ar_mode` beobachtet; belegbare Aktionen ohne Taste haben dort `" "`). Der Hub lässt sie aus,
in Panels gehören sie nicht.
**Nie Shift rechts:** Bis 5.7 vergab der Hub auch `Strg rechts + Shift rechts + F…`. Das Spiel wertet die rechte
Shift-Taste dabei zusätzlich einzeln, und dort liegt ab Werk „Drehung sperren“ (`v_lock_rotation`, Umschalter): Nach dem
Tastendruck ließ sich das Schiff nicht mehr drehen (22.12.2026, 5.0.205, ein Tipp auf Shift rechts löst es). Mit `auto_bind`
ersetzt der Hub solche Einträge (auch selbst vergebene) bei beendetem Spiel von selbst durch eine freie Kombination
(`replace_old_keys`), die einzige Ausnahme von „nie über eine vorhandene Taste“.
Fehlt trotzdem etwas, ist die Taste auf dem Tablet grau („keine Taste“) und oben steht „1 Taste fehlt“ mit Liste.
Der Hub sieht nur, ob eine Taste belegt ist, nicht ob das Spiel darauf reagiert. Prüfen am PC:
`python -m bridge.starcitizen --check`.

Quellen:
- Standardbelegung: `Data.p4k → Data/Libs/Config/defaultProfile.xml`, abgelegt unter `tools/sc/`. Die Datei stammt aus
  den Spieldateien und liegt deshalb nicht im Repo.
- Eigene Änderungen: `<Star-Citizen-Ordner>\LIVE\user\client\0\Profiles\default\actionmaps.xml`
  (nur `kb1_…`-Einträge zählen). Der Ordner wird über die Spielebibliothek gefunden; sonst `--user <Pfad>`.

## Impuls oder Halten
Viele Aktionen sind in SC „tap“: Sie lösen nur bei einem kurzen Druck aus (unter etwa 0,25 s). Panel-Tasten
senden deshalb standardmäßig einen **Impuls von 80 ms**, egal wie lange der Finger liegt. Aktionen, die
das Spiel gehalten erwartet (`activationMode` hold/smart_toggle u. a., z. B. Ping), bekommen vom Skript
`"hold": true`. Dann ist die Taste so lange gedrückt wie der Finger. Hupe ist von Hand auf `hold` gesetzt.
Belegungen per Doppeltipp (`multiTap="2"` bzw. `double_tap`) kann das Panel nicht nachbilden. Das Skript
meldet sie, solche Aktionen bitte mit einer eigenen Kombination binden.

## Bekannte Doppelbelegungen (Kontext beachten)
- `SPACE` (Hupe) ist im Raumschiff „nach oben schieben“. Die Taste ist nur im Bodenfahrzeug sinnvoll.
- `LALT+1..3` (Mining-Module) pinnt im Kampf-Kontext auch Ziele (`v_target_toggle_pin_index_*`).
- `F11` (Kontakte) schaltet im Fahrzeug zusätzlich den Cursor-Modus.
- `]` (Ablehnen) gehalten = Benachrichtigung ignorieren (durch den Impuls ausgeschlossen).
- Ziffern `4`–`7` (Zielzyklen) im Spiel prüfen: Sie sind zugleich `*_reset` derselben Zyklen.

## Wichtig: Numpad ist nicht mehr Schilde
In SC 4.x haben die Schild-Aktionen (`v_shield_raise_level_*`, `v_shield_reset_level`) **keine**
Standard-Tastaturbelegung mehr. Numpad 1–6 sind jetzt Emotes (`emote_cs_*`). Die frühere Annahme
Eine frühere Annahme „Numpad 8/2/4/6/7/1/5 = Schilde“ gilt nicht mehr. Die Schilde liegen in deinem
Profil auf dem X-56-Throttle (`js2_button20–23`, `js2_button3`).

## Fehlende Belegungen für andere Panels
Für Cockpit Live macht das der Hub (oben). Für ein anderes Panel von Hand, bei beendetem Spiel:
```
python scripts/sc_bindings.py --apply-game --layout profiles/star-citizen/x.json
```
Stand 2026-11-12 (damaliges Panel Cockpit): angewendet, 20 Belegungen eingetragen (Schilde `RCTRL+NUMPAD1–7`, Quantum-/Raketen-Modus
`RCTRL+NUMPAD8/9`, MFD-Ansichten `RCTRL+NUMPAD0`, `RCTRL+F1–F7`, Reparieren `RCTRL+F8`, Gimbal sperren
`RCTRL+F9`, Vorhalt `RCTRL+F10`). Geprüft: 179 → 199 Einträge, keiner entfernt, Joystick unverändert.
Alle 60 Panel-Tasten sind damit belegt.

Als fehlend zählt jede Aktion ohne **Tastatur**taste, auch wenn sie nur auf der Maus liegt (`mouse1` …); die
Mausbelegung bleibt, die Taste kommt dazu.

Quantumsprung hat bewusst keine Panel-Taste: Gesprungen wird im Quantum-Modus mit der Feuertaste am HOTAS,
das Panel schaltet nur den Modus.

Rückgängig: Sicherung zurückkopieren (bei geschlossenem Spiel) oder die Einträge im Spiel löschen.

## Live-Zustand aus dem Spiel (Telemetrie, ab SC 5.0)

Star Citizen 5.0 hat eine offizielle lokale Schnittstelle (gRPC auf `127.0.0.1:2942`, nur dieser PC). Der Hub
liest darüber den Zustand des Spiels (Schiff, Schilde, Energie, Flug, Quantum, Pilot, Auftrag) und schickt ihn ans
SC-Panel. Er liest mit, solange das Spiel läuft, auch ohne offenes Panel (abschalten: im Spiel *Game Telemetry: No*).
Tablet Deck ist ein unabhängiges Projekt und weder von Cloud Imperium Games noch von RSI unterstützt.
**Daten:** Zweck ist allein die Anzeige im Panel. Empfänger ist nur dein Tablet (per USB oder verschlüsselt im
WLAN). Die Werte liegen nur im Arbeitsspeicher des Hubs und sind mit dem Beenden weg; gespeichert wird nur die
Liste deiner Joysticks (Name, Kennung, Nummer; `sc_joysticks.json`, bleibt am PC) und bei eingeschalteter Karte deren Daten (siehe unten), nichts verlässt PC und Tablet.
Einzige Ausnahme ist die Systemkarte (Vorgabe: aus): Eingeschaltet ruft der PC etwa einmal pro Woche Ortsdaten von uexcorp.space
(api.uexcorp.uk) ab und behält sie in `sc_map.json`, auch nach dem Ausschalten (die Datei darfst du löschen).
Mit eingeschalteter Karte liegen auch Strecke und Dauer deiner letzten Quantumsprünge je Schiffstyp am PC (`sc_quantum.json`). Dabei
sieht UEX wie jede Webseite die Internet-Adresse, aber nichts aus dem Spiel. Das Log enthält nur Statuswechsel (z. B. „live“, „wait (UNAVAILABLE)“), keine Werte.
Fragen, Fehler und Datenschutz: GitHub-Issues des Projekts.

**Einrichten (einmal, im Spiel):** Options → *Comms, FOIP, VR & Head Tracking* → **Game Telemetry: Yes** und
**Game Telemetry Actions: Yes** (für Tasten, die das Spiel nur über die Schnittstelle annimmt, z. B. Türen und
Mining-Modus). `install.ps1 -StarCitizen` und `-Check` sagen, was davon noch fehlt.
*Game Telemetry Debug Info: Yes* liefert die `dbg.*`-Werte (FPS, Ping, Shard).
Alternativ in `<Star-Citizen-Ordner>\LIVE\user.cfg`: `server.game.telemetry.enabled = 1`.

**Passphrase:** Jeder Zugriff braucht sie. Der Hub liest sie selbst: zuerst `server.game.telemetry.passphrase` aus
`user.cfg` (falls gesetzt), sonst `GameTelemetryPassphrase` aus `LIVE\user\client\*\Profiles\*\attributes.xml`
(neuestes zuerst; so macht es auch CIGs StarDeck). Den Ordner findet er über die laufende `StarCitizen.exe`. Wird
eine Passphrase abgelehnt, versucht er die nächste (höchstens 3 unbekannte je Runde) und versucht eine abgelehnte
erst nach 60 s oder einem Neustart des Spiels wieder - das Spiel sperrt nach mehreren Fehlversuchen kurz. Die zuletzt
angenommene kommt immer zuerst. Sie wird nie geloggt und nie ans Tablet geschickt. Nach „Regenerate“ im Spiel liest
der Hub die neue beim nächsten Versuch (spätestens nach 10 s), sobald das Spiel sie gespeichert hat.

**Prüfen:** `python -m bridge.sctelemetry` zeigt Status und Werte (Spiel muss laufen),
`python -m bridge.sctelemetry --actions` die Aktionen, die das Spiel annimmt.

**Ablauf im Hub** (`bridge/sctelemetry/client.py`): Verbindung, solange Star Citizen läuft, auch ohne offene Panel-Seite
(sonst fehlte z. B. der Beginn eines Quantumsprungs; Last am PC etwa 0,1 % eines Kerns). Seiten melden sich mit `{"t":"sc_sub"}` an. Das Spiel sendet etwa 20 Frames je Sekunde; der Hub verdichtet sie und schickt
höchstens 5 Nachrichten je Sekunde, nur bei Änderung: `{"t":"sc","status":…,"v":{…},"ev":[…]}`.

| status | Bedeutung |
|---|---|
| `off` | kein Star Citizen |
| `wait` | Dienst nicht erreichbar (Spiel lädt, Telemetrie im Spiel aus) |
| `nopass` | keine Passphrase gefunden (Telemetrie noch nie eingeschaltet?) |
| `auth` | alle gefundenen Passphrasen abgelehnt |
| `nodep` | `grpcio`/`protobuf` fehlen (`pip install -r requirements.txt`), neuer Versuch alle 5 min |
| `stale` | Verbindung steht, aber seit 3 s kein Frame (nach 10 s baut der Hub sie neu auf) |
| `live` | Daten kommen |

Bei `wait`, `stale`, `auth` und `nopass` bleiben die letzten Werte in `v` stehen (nur `off` leert sie); das Panel
entscheidet über `status`, ob es sie noch zeigt. Kommt nach dem Verbindungsaufbau nie ein Frame, bleibt der Status
`wait` ohne Neuaufbau (die Neuverbindung nach 10 s greift erst nach dem ersten Frame; das Spiel schickt auch im Menü Frames, der Fall ist bisher nicht beobachtet).

Werte in `v` (fehlt ein Teil im Spiel, fehlt der Schlüssel; Anteile 0…1):

| Gruppe | Schlüssel |
|---|---|
| Spiel | `game.state` (front_end, loading, in_game), `game.menu`, `game.mode` (SC_Default = Universum; Arena Commander z. B. EA_FreeFlight, EA_Duel) |
| Debug | nur mit *Game Telemetry Debug Info*: `dbg.fps`, `dbg.frame_ms`, `dbg.gpu_ms`, `dbg.vram_mb`, `dbg.vram_budget_mb`, `dbg.ping`, `dbg.loss`, `dbg.server_fps`, `dbg.shard` |
| Schiff | `ship.name`, `ship.class` (interner Klassenname, z. B. `RSI_Aurora_MR`), `ship.maker` (Herstellerkürzel aus dem Klassennamen, z. B. `RSI`, `DRAK`), `ship.maker_name`, `ship.type`, `ship.health`, `ship.lights`, `ship.doors_open`, `ship.doors_locked`, `ship.mode` (navigation, scm, stealth), `ship.spooled` |
| Energie | `pwr.plant`, `pwr.engines`, `pwr.weapons`, `pwr.shields`, `pwr.emitters`, `pwr.coolers`, `pwr.life`, `pwr.gravity`, `pwr.sensors` |
| Schilde | `shield.level`, `shield.faces` (Liste: vorn, hinten, links, rechts; 1, 2 oder 4 Einträge) |
| Warnlampen | `warn.pwr`, `warn.wpn`, `warn.thr`, `warn.shld`, `warn.cool`, `warn.qdrv`, `warn.radr`, `warn.prox`, `warn.hit`, `warn.misl` (nominal, off, minor_on, minor_flashing, major_on, major_flashing) |
| Flugsysteme | `ifcs.coupled`, `ifcs.esp`, `ifcs.gsafe`, `ifcs.cruise`, `ifcs.limiter`, `ifcs.prox`, `ifcs.gravcomp`, `ifcs.stability`, `ifcs.core` (nur wenn umschaltbar) |
| Flug | `flight.landed`, `flight.gear`, `flight.vtol`, `flight.transformation` (retracted, deploying, deployed, retracting), `flight.speed` (m/s), `flight.h2`, `flight.qf`, `flight.alt`, `flight.ralt` (m), `flight.vs` (m/s), `flight.heading`, `flight.g`, `flight.boost`, `flight.boosting`, `flight.nightvision` |
| Quantum | `qt.state` (off, idle, aligning, traveling, cooldown), `qt.spool`, `qt.cal`, `qt.dest`, `qt.eta` (s), `qt.dist` (m); vom Hub abgeleitet (`jump.py`): `qt.from`, `qt.total` (m), nach dem Sprung 10 s lang `qt.end` (arrived, aborted), `qt.end_dist`, `qt.end_dest` |
| Karte | `map.sys`, `map.at` (Ort, Nummer von UEX), `map.last` (nur zuletzt bekannt), `map.to` (Sprungziel), `map.gm` und `map.eta` (Strecke und geschätzte Dauer vor dem Sprung), `map.pace` (Flugzeit des Schiffs); nur bei eingeschalteter Karte |
| Waffen | `wpn.preset`, `wpn.gimbals_locked`, `wpn.lag_pips` (Zielmarke Lag statt Lead), `wpn.ready`, `wpn.count`, `wpn.list` (je Waffe Name, Strom, bereit, in der gewählten Gruppe), `cm.decoy`, `cm.noise`, `turret.nightvision` |
| Pilot | `me.name` (Spielername; fehlt, bis der Server ihn schickt), `me.move` (on_foot, eva, seated), `me.role`, `me.op` (flight, combat, mining, salvage, scanning, quantum_navigation, …), `me.seat`, `me.health`, `me.oxygen`, `me.hunger`, `me.thirst`, `me.temp`, `me.pulse`, `me.drugs`, `me.crime`, `me.uec`, `me.where` (Liste: System … Ort), `me.law`, `me.armistice` |
| Vom Hub geschätzt (`trends.py`) | `flight.h2_left` (s, aus dem Verbrauch der letzten 60 s), `flight.qf_jumps` (Sprünge, aus dem Mittel der eigenen Sprünge mit diesem Schiff), `me.earned` (aUEC seit Spielstart bzw. Hub-Start, auch Ausgaben), `me.earned_h` (je Stunde, ab zehn Minuten) |
| Umgebung | `env.temp`, `env.rad`, `env.air` |
| Auftrag | `contract.title`, `contract.goal`, `contract.done`, `contract.total`, `contract.ends` (UTC ms) |

### Farben des Schiffsherstellers
Cockpit Live färbt Rahmen, Überschriften, Hologramm und Hintergrund wie der Hersteller des Schiffs, in dem man sitzt; zu Fuß
gilt das Farbschema des Geräts. Aktive Tasten behalten den Akzent des Geräts, Warnung, Gefahr und OK ihre festen Farben.
Rahmen und Überschriften zeigen nie einen Zustand (Drakes Orange liegt nah an der Warnfarbe). Das Hologramm wird bei
beschädigtem Rumpf weiter orange bzw. rot; bei Drake sieht man das eher am Flackern und am Balken „Rumpf“.
Abschalten je Gerät: Editor → **⚙ Einstellungen → Geräte → „Star Citizen: Herstellerfarben“** (`"maker": false` in
`devices.json`). Ein Browser ohne Kopplung (z. B. am PC) zeigt die Herstellerfarben immer.

![Alle Herstellerfarben nacheinander](bilder/herstellerfarben.gif)

<details><summary>Alle Hersteller einzeln (Beispieldaten, erfundenes Schiff, Farbschema HUD/Cyan)</summary>

| | | |
|---|---|---|
| ![Roberts Space Industries](bilder/hersteller/rsi.png) Roberts Space Industries | ![Drake Interplanetary](bilder/hersteller/drak.png) Drake Interplanetary | ![Aegis Dynamics](bilder/hersteller/aegs.png) Aegis Dynamics |
| ![Anvil Aerospace](bilder/hersteller/anvl.png) Anvil Aerospace | ![Origin Jumpworks](bilder/hersteller/orig.png) Origin Jumpworks | ![Crusader Industries](bilder/hersteller/crus.png) Crusader Industries |
| ![MISC](bilder/hersteller/misc.png) MISC | ![Argo Astronautics](bilder/hersteller/argo.png) Argo Astronautics | ![Banu](bilder/hersteller/banu.png) Banu |
| ![Consolidated Outland](bilder/hersteller/cnou.png) Consolidated Outland | ![Esperia](bilder/hersteller/espr.png) Esperia | ![Gatac Manufacture](bilder/hersteller/gama.png) Gatac Manufacture |
| ![Grey's Market](bilder/hersteller/grey.png) Grey's Market | ![Greycat Industrial](bilder/hersteller/grin.png) Greycat Industrial | ![Kruger Intergalaktik](bilder/hersteller/krig.png) Kruger Intergalaktik |
| ![Mirai](bilder/hersteller/mrai.png) Mirai | ![Tumbril](bilder/hersteller/tmbl.png) Tumbril | ![Vanduul](bilder/hersteller/vncl.png) Vanduul |
| ![Aopoa](bilder/hersteller/xnaa.png) Aopoa | | |

</details>

- **Quelle:** die HUD-Stile im Spiel (DataCore, `BuildingBlocks_Style.S_<Kürzel>_HUD`, bei mehreren Fassungen die neueste):
  Grundfarbe (`Base`) und Hintergrund (`Background`). Der Hub liest sie mit StarBreaker bei der Einrichtung und nach jedem
  Spiel-Patch neu und legt sie in `tools/sc/makers.json` ab; klappt das nicht, bleiben die bisherigen und der nächste Versuch kommt mit dem
  nächsten Hub-Start. Sie stammen aus den Spieldateien und liegen nicht im Repo.
- **Ohne StarBreaker** gelten nachempfundene Ersatzfarben (`bridge/themes.py`, `MAKERS`: RSI, DRAK, AEGS, ANVL, ORIG, CRUS,
  MISC); unbekannte Kürzel bekommen das normale Farbschema.
- **Technik:** `/lib/theme.css?maker=<Kürzel>` tönt die Flächen des Geräteschemas bei gleicher Helligkeit (alle Kontraste
  bleiben, Test `test_hersteller`) und liefert zusätzlich `--mk`. Zu dunkle Herstellerfarben werden aufgehellt.

`ev`: Ereignisse seit der letzten Nachricht (`spawn`, `dead`, `enter_seat`, `leave_seat`, `respawn`, `downed`).

Nicht in der Telemetrie (SDK 5.0.4): die Energieverteilung (Stufen je System), Reaktorleistung und Verbrauch (nur
Strom an/aus je Systemgruppe), die Liste aller Aufträge (nur der verfolgte), Ladung und Handelswerte sowie
Positionskoordinaten. Das Panel zeigt dafür keine geschätzten Werte; bei neuen SDK-Versionen erneut prüfen.

Geprüft am Spiel (5.0.205, Arena Commander, Constellation Mk V): 83 Werte, Verbindung mit Passphrase aus dem Profil.
Auffällig: `me.temp` war dort 0 (Körpertemperatur im Arena Commander offenbar nicht gefüllt).

Aktionen über die Schnittstelle (`trigger()`, getestet im Arena Commander Free Flight, 5.0.205): Das Spiel nimmt
191 Aktionen an (`python -m bridge.sctelemetry --actions`), darunter feste Zustände statt Umschalten
(`v_power_set_shields_on/off`, `v_deploy/retract_landing_system`, `v_master_mode_set_nav/scm`, `v_vtol_on/off`,
`v_set_quantum_mode`, `v_set_mining_mode` …). Nicht dabei: Schildseiten verstärken, Energieverteilung, MFD-Ansichten,
Täuschkörper abfeuern - die bleiben Tastenkürzel.
- Licht an/aus, Master-Mode NAV/SCM, Schilde aus/an: Antwort `ok`, Zustand in der Telemetrie nach < 2 s geändert.
- Fahrwerk: aus- und einfahren dauert etwa 5 s (`deploying`/`retracting`). Ein Befehl während der Bewegung wird
  ignoriert, obwohl das Spiel `ok` antwortet - `ok` heißt nur „angenommen“, die Wirkung zeigt die Telemetrie.
- `v_ifcs_toggle_esp`: `ok`, aber ESP blieb an (in der Belegung `smart_toggle`); Ursache ungeklärt.
- Zwei verschiedene Aktionen im Abstand von 0,3 s: beide `ok` (keine Ratenbegrenzung bemerkt).
- **Aktionen ohne Taste:** Trägt eine Taste in `panels/star-citizen/live.json` das Feld `"api": true` und hat der
  Spieler keine Taste belegt, löst der Hub sie über `TriggerGameAction` aus (`api_action`, `_trigger` in
  `bridge/__main__.py`). Eine Tastaturbelegung geht vor (nur Joystick/Gamepad oder eine
  nicht lesbare Belegung zählt nicht als Taste). Nur Cockpit Live darf das (`API_PANELS`); eigene und beigesteuerte
  Panels nicht. Alle Aktionen mit `api` stehen in der Liste des Spiels (5.0.205, mit `--actions` abgeglichen), ausgelöst sind davon bisher nur
  NAV/SCM. ESP hat das Feld bewusst nicht (siehe oben, ohne Wirkung).
  Lehnt das Spiel ab (`map_inactive`, `filtered` …), zeigt die Seite den Grund.
- In der Liste stehen auch (5.0.205, noch nicht ausgelöst): `v_set_mining_mode`, `v_set_salvage_mode`, `v_set_scan_mode`,
  `v_toggle_mining_laser_type`, `v_inc/dec_scan_focus_level`, `v_salvage_toggle_beam_spacing_axis`,
  `v_salvage_cycle_modifiers_focused`, `v_salvage_focus_disintegrate`. Nicht in der Liste, also nur als Tastenkürzel:
  `v_weapon_gimbals_unlocked_cycle_source` (Gimbal-Ziel Blick/Zeiger), `v_salvage_toggle_fire_left`, `v_toggle_refuel_mode`, `v_ui_prev_contact`, `foip_pushtotalk_proximity`,
  `ui_notification_accept/decline`, `ship_recall`, `downedRevivalRequest`, `force_respawn`.

Bewusst nicht geändert (Review 12860c3): Ganzzahlig gerundete Werte bleiben Fließkommazahlen (`1234.0`) - für
JSON und die Anzeige gleich. Ein NaN aus dem Spiel wird in `shield.faces` zu `null` statt die Liste zu kürzen,
damit die Reihenfolge vorn/hinten/links/rechts stimmt.

Bewusst nicht geändert (Review 0f9de42): Während ein Finger liegt, fasst Cockpit Live Telemetrie-Updates zusammen.
Eine Warnung, die in dieser Zeit kommt und wieder geht, fehlt im Fehlerspeicher, und die Uhrzeit ist die des
Nachholens - dafür kann kein Tipp verloren gehen; ein Finger verfällt nach 3 s, länger hängt die Anzeige nie.
Für `--apply-game` gibt es keinen Test mit Beispiel-XML; die Ausgabe zählt nur wirklich geschriebene Einträge,
geprüft wird beim Anwenden über den Vergleich mit der Sicherung.

Bewusst nicht geändert (Review ae3721e): Die Datenliste im README nennt mit „darunter“ nur die persönlichen Werte
(Ort, Auftrag, Kontostand, CrimeStat, Körperwerte); die vollständige Liste ist die Schlüssel-Tabelle oben. Das Log
nennt beim Statuswechsel einen kurzen Grund (Fehlerart), nie Werte aus dem Spiel.

**Neue Spielversion:** Die Protos (`bridge/sctelemetry/proto/`) sind Kopien aus dem offiziellen SDK
(github.com/cig-oss/starcitizen-sdk, Stand SDK 5.0.4). Neue Fassung hineinkopieren und
`python scripts/gen_sc_proto.py` ausführen (braucht `pip install grpcio-tools`). Lizenz: `proto/LICENSE`
(Star Citizen Developer Terms): kostenlos, nicht kommerziell, nur für Star Citizen; Aktionen nur auf ausdrücklichen
Tastendruck, nie automatisch aus der Telemetrie heraus.

Bewusst nicht geändert (Review 65143f2): Hochformat heißt immer Handy-Seite, auch bei einem hochkant montierten
Tablet - ein Schalter lohnt erst, wenn jemand das braucht. Das Handy-Layout ist am Gerät (360 × 709 CSS-Pixel) per
Screenshot geprüft; nichts abgeschnitten.
Bewusst nicht geändert (Review 31619da): Die Einblendung „Quantum bereit“ prüft weiter nur das Hochfahren. Ob
`qt.cal` im Spiel verlässlich 1 erreicht, ist noch nicht beobachtet; erst nach dem Test im Spiel angleichen.
