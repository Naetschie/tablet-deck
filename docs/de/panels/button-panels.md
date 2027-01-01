# Tasten-Panels benutzen

![Star-Citizen-Panel Cockpit Live, Seite Kampf (Beispieldaten)](../../bilder/panel-kampf.png)

- Oben stehen das Spiel (Tipp auf den Namen = anderes Spiel), daneben die Panels
  des Spiels (falls es mehrere gibt) und darunter die Seiten als Reiter.
- Jede Taste zeigt ihre Funktion. Ein Tipp schickt die **echte Taste** aus deiner Belegung im Spiel an den PC;
  das Spiel merkt keinen Unterschied zur Tastatur. Die Tastenkombination steht im Editor; am Tablet erscheint sie
  unter den Tasten nur auf Wunsch: Panel-Kachel in `launcher.json` mit `"path": "/?keys=1"` (gemerkt, `?keys=0` aus).
- **Bereiche** (Energie, Systeme, Waffen …) fassen zusammengehörige Tasten zusammen.
- Pfeiltasten (▲ ▼ ◀ ▶) sind Paare für mehr/weniger oder vor/zurück.
- **Gestreifte Tasten** sind gesichert (z. B. Selbstzerstörung) und lösen erst nach Gedrückthalten oder
  Doppeltipp aus.
- **Schilde** im Star-Citizen-Panel: auf die Seite des Schiffs tippen, die mehr Schild bekommen soll,
  „Gleich verteilen“ = gleichmäßig. Strom-Tasten schalten per Tipp ein und durch 1 Sekunde Halten aus.
- Gestrichelte Tasten haben im Spiel keine Belegung; die fehlenden Tasten lassen sich dort nachtragen.

## Star Citizen

Die Seite wechselt von selbst mit dem, was du im Spiel gerade tust. Das Hologramm in den
Bildern ist ein erfundenes Schiff; im Betrieb steht dort dein eigenes.

| | |
|---|---|
| ![Flug](../../bilder/panel-flug.png) **Flug** | ![Start & Landung](../../bilder/panel-start.png) **Start & Landung** |
| ![Industrie](../../bilder/panel-industrie.png) **Industrie** | ![Zu Fuß](../../bilder/panel-fuss.png) **Zu Fuß** |

Hochkant am Handy zeigt Cockpit Live eine eigene Seite, gedacht neben dem HOTAS:

<img src="../../bilder/panel-handy.png" alt="Cockpit Live am Handy" width="280">

## Andere Spiele

Panels gibt es nicht nur für Star Citizen. Für jedes Spiel lässt sich eins
[selbst bauen](editor.md) oder [automatisch erzeugen](generate.md). Beispiele im
normalen Farbschema:

| | |
|---|---|
| ![DayZ, Seite Kampf](../../bilder/panel-dayz.png) **DayZ**, Kampf | ![DayZ, Seite Fahrzeug & Menüs](../../bilder/panel-dayz-fahrzeug.png) **DayZ**, Fahrzeug & Menüs |
| ![S.T.A.L.K.E.R. 2](../../bilder/panel-stalker2.png) **S.T.A.L.K.E.R. 2** | |

Manche Spiele werten eine Taste erst nach einer Mindest-Haltezeit (Star Citizen z. B. Autolandung); das
Panel hält sie dann von selbst lange genug. Mehr zur Star-Citizen-Belegung: [Cockpit Live](../star-citizen/cockpit-live.md).
