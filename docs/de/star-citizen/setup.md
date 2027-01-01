# Star Citizen einrichten

Cockpit Live zeigt den echten Zustand deines Schiffs und drückt deine eigenen Tasten. Dafür braucht es zwei Schritte: einen am PC und einen im Spiel.

## Am PC

```powershell
.\install.ps1 -StarCitizen
```

Oder beantworte in `einrichten.bat` die Fragen zu Star Citizen mit Ja. Das Skript liest deine [Tastenbelegung](key-bindings.md) aus dem Spiel und richtet die [Hologramme](extras.md#hologramm) ein. Mit dem Schalter `-BindKeys` dazu belegt der Hub auch [fehlende Tasten im Spiel](key-bindings.md#fehlende-tasten).

## Im Spiel

Options → *Comms, FOIP, VR & Head Tracking* → **Game Telemetry: Yes** und
**Game Telemetry Actions: Yes** (für Tasten, die das Spiel nur über die Schnittstelle annimmt, z. B. Türen und
Mining-Modus). `install.ps1 -StarCitizen` und `-Check` sagen, was davon noch fehlt.
*Game Telemetry Debug Info: Yes* liefert die `dbg.*`-Werte (FPS, Ping, Shard).
Alternativ in `<Star-Citizen-Ordner>\LIVE\user.cfg`: `server.game.telemetry.enabled = 1`.

## Prüfen

`python -m bridge.sctelemetry` zeigt Status und Werte (Spiel muss laufen),
`python -m bridge.sctelemetry --actions` die Aktionen, die das Spiel annimmt.

Steht am Tablet oben „1 Taste fehlt“, hilft [Tastenbelegung](key-bindings.md).

## Auf einem anderen PC wiederholen

`einrichten.bat`, bei „Star Citizen einrichten?“, „Fehlende Tasten automatisch
belegen?“ und „HUD-Look verwenden?“ jeweils Ja (oder `install.ps1 -StarCitizen -BindKeys -Hud`), dann im Spiel die zwei
Telemetrie-Schalter ([oben](#im-spiel)). Von Hand bleibt nur: VoIP im Spiel auf eine
einzelne Taste mit „Halten“ legen und beim Handy das [Start-Panel](phone.md). Hologramme erzeugt der Hub je Schiff beim
ersten Einsteigen aus der eigenen Spielinstallation.

## Mit einem eigenen Panel starten

Eigene Star-Citizen-Panels stehen vor Cockpit Live; soll ein Gerät trotzdem damit starten: `"panel":
"star-citizen/std--live"` in `devices.json`.
