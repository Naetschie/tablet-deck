# Farben der Schiffshersteller

Cockpit Live färbt Rahmen, Überschriften, Hologramm und Hintergrund wie der Hersteller des Schiffs, in dem man sitzt; zu Fuß
gilt das Farbschema des Geräts. Aktive Tasten behalten den Akzent des Geräts, Warnung, Gefahr und OK ihre festen Farben.
Rahmen und Überschriften zeigen nie einen Zustand (Drakes Orange liegt nah an der Warnfarbe). Das Hologramm wird bei
beschädigtem Rumpf weiter orange bzw. rot; bei Drake sieht man das eher am Flackern und am Balken „Rumpf“.
Abschalten je Gerät: Editor → **⚙ Einstellungen → Geräte → „Star Citizen: Herstellerfarben“** (`"maker": false` in
`devices.json`). Ein Browser ohne Kopplung (z. B. am PC) zeigt die Herstellerfarben immer.

![Alle Herstellerfarben nacheinander](../../bilder/herstellerfarben.gif)

<details><summary>Alle Hersteller einzeln (Beispieldaten, erfundenes Schiff, Farbschema HUD/Cyan)</summary>

| | | |
|---|---|---|
| ![Roberts Space Industries](../../bilder/hersteller/rsi.png) Roberts Space Industries | ![Drake Interplanetary](../../bilder/hersteller/drak.png) Drake Interplanetary | ![Aegis Dynamics](../../bilder/hersteller/aegs.png) Aegis Dynamics |
| ![Anvil Aerospace](../../bilder/hersteller/anvl.png) Anvil Aerospace | ![Origin Jumpworks](../../bilder/hersteller/orig.png) Origin Jumpworks | ![Crusader Industries](../../bilder/hersteller/crus.png) Crusader Industries |
| ![MISC](../../bilder/hersteller/misc.png) MISC | ![Argo Astronautics](../../bilder/hersteller/argo.png) Argo Astronautics | ![Banu](../../bilder/hersteller/banu.png) Banu |
| ![Consolidated Outland](../../bilder/hersteller/cnou.png) Consolidated Outland | ![Esperia](../../bilder/hersteller/espr.png) Esperia | ![Gatac Manufacture](../../bilder/hersteller/gama.png) Gatac Manufacture |
| ![Grey's Market](../../bilder/hersteller/grey.png) Grey's Market | ![Greycat Industrial](../../bilder/hersteller/grin.png) Greycat Industrial | ![Kruger Intergalaktik](../../bilder/hersteller/krig.png) Kruger Intergalaktik |
| ![Mirai](../../bilder/hersteller/mrai.png) Mirai | ![Tumbril](../../bilder/hersteller/tmbl.png) Tumbril | ![Vanduul](../../bilder/hersteller/vncl.png) Vanduul |
| ![Aopoa](../../bilder/hersteller/xnaa.png) Aopoa | | |

</details>

- **Quelle:** die HUD-Stile im Spiel (DataCore, `BuildingBlocks_Style.S_<Kürzel>_HUD`, bei mehreren Fassungen die neueste):
  Grundfarbe (`Base`) und Hintergrund (`Background`). Der Hub liest sie mit StarBreaker bei der Einrichtung und nach jedem
  Spiel-Patch neu und legt sie in `tools/sc/makers.json` ab; klappt das nicht, bleiben die bisherigen und der nächste Versuch kommt mit dem
  nächsten Hub-Start. Sie stammen aus den Spieldateien und liegen nicht im Repo.
- **Ohne StarBreaker** gelten nachempfundene Ersatzfarben (`bridge/themes.py`, `MAKERS`: RSI, DRAK, AEGS, ANVL, ORIG, CRUS,
  MISC); unbekannte Kürzel bekommen das normale Farbschema.
- **Technik:** `/lib/theme.css?maker=<Kürzel>` tönt die Flächen des Geräteschemas bei gleicher Helligkeit (alle Kontraste
  bleiben, Test `test_hersteller`) und liefert zusätzlich `--mk`. Zu dunkle Herstellerfarben werden aufgehellt.
