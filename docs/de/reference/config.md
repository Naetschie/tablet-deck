# Einstellungen in `config.json`

Die Datei liegt im Projektordner und entsteht beim ersten Start. Nach Änderungen von Hand: `python -m bridge.restart`. Das meiste stellst du bequemer im Editor unter **⚙ Einstellungen** ein.

| Feld | Standard | Bedeutung |
|---|---|---|
| `language` | `"en"` | Sprache von Editor, Tablet und Taskleiste, `en` oder `de`. Setzen: Editor → ⚙ Einstellungen → Sprache (wirkt sofort) oder `install.ps1 -Language de` (läuft die Bridge schon: danach neu starten) |
| `tablet_modes` | – | Betriebsart pro Seriennummer, z. B. `{"ABC123": "companion"}`; überschreibt `tablet_mode` für dieses Gerät (siehe [Mehrere Geräte](../setup/more-devices.md)) |
| `tablet_mode` | `"home"` | `"home"` = Startbildschirm-Modus (gerootetes Tablet, Launcher ersetzt den Android-Startbildschirm), `"companion"` = Begleit-Modus ohne Root, siehe [Begleit-Modus](../setup/companion.md). Ungültige Werte gelten als `home` (mit Logeintrag). Setzen: `install.ps1 -Companion` oder von Hand |
| `tablet_rotation` | `1` | feste Ausrichtung (0–3 wie Android `user_rotation`). spacedesk schaltet beim Start die automatische Drehung mit Hochformat ein: Der Launcher stellt die Ausrichtung wieder her, sobald er vorn ist (braucht `appops … WRITE_SETTINGS allow`, setzt `setup-launcher.ps1`), die Bridge prüft zusätzlich alle 30 s. `null` = nicht anfassen |
| `spacedesk_usb` | `false` (mit `-Spacedesk`: `true`) | Tablet beim Verbinden auf MTP+ADB stellen, damit der spacedesk-Treiber es übernehmen kann. Dadurch erscheint das Tablet im Explorer als Gerät |
| `spacedesk_silence` | `false` (mit `-Spacedesk`: `true`) | den Dialog „spacedesk Connection Notification“ ausblenden, der sonst bei jedem Anstecken mitten auf dem Hauptmonitor erscheint |
| `web` / `web_proxy_port` | `true` / `8766` | Web-Kachel: Internet für das Tablet über einen Proxy der Bridge (per USB). Erreichbar ist nur das öffentliche Internet, nicht das Heimnetz oder der PC |
| `wlan` | `{"enabled": true, "port": 8767}` | WLAN-Zugang mit TLS, siehe [WLAN](../setup/wifi.md) |
| `wlan_games` | `true` | Spiel-Ansicht (Karte, Quests, Kisten, Bilder) auch im WLAN, ab Werk an. `false` = nur per USB. Schalter: Taskleisten-Symbol → „Spiel-Ansicht auch im WLAN“ (wirkt sofort) |
| `game_exes` | – | Programme, die du am Tablet einem Spiel zugeordnet hast (**Spiel wählen** → **Zuordnen …**), z. B. `{"meinspiel.exe": "gothic-1-remake"}` |
| `auto_modes` / `auto_default` | `[]` / `null` | Tablet-Modus nach laufenden Programmen wechseln, z. B. `[{"process": "StarCitizen.exe", "mode": "panel"}]` |
| `tablet_sleep_with_pc` | `true` | Beim Herunterfahren oder Abmelden von Windows den Tablet-Bildschirm ausschalten. Beim nächsten Verbinden wird es wieder geweckt |
| `audio_output` | `{"avoid": "spacedesk", "prefer": null}` | Macht spacedesk seinen virtuellen Lautsprecher zum Standard, stellt die Bridge auf `prefer` zurück (ohne `prefer` bleibt es, wie es ist), z. B. `"Lautsprecher (Realtek USB Audio)"`. Den Gerätenamen findest du unter Windows-Einstellungen → Sound. Wechselst du selbst auf ein anderes Gerät, bleibt das unberührt |
| `headtracking` | – | Feineinstellung, siehe [Headtracking mit der Tablet-Kamera](../star-citizen/head-tracking.md#feineinstellung) |
| `host` / `port` | `"127.0.0.1"` / `8765` | `127.0.0.1:8765` = nur USB; das WLAN hat einen eigenen Zugang (`wlan`, siehe [WLAN](../setup/wifi.md)) |
| `output` | `"keyboard"` | `keyboard` (Panel-Tasten per SendInput) |
| `tablet_autostart` | `true` | beim Anstecken den Launcher in den Vordergrund holen |
| `tablet_lights` | – | Light-Modus für schwache Tablets je Seriennummer (`install.ps1 -Light` oder Editor → Einstellungen; siehe [Light-Modus](../setup/light-mode.md)) |
| `tablet_theme` | – | Farbschema für alle Geräte ohne eigene Wahl, z. B. `{"surface": "schwarz", "accent": "violett"}` (Flächen `standard`, `schwarz`, `kontrast`, `hud`; Akzente `blau`, `cyan`, `violett`, `pink`, `weiss`; pro Gerät: Editor → Einstellungen) |
| `tablet_timezone` | `"Europe/Berlin"` | Zeitzone für das Tablet (z. B. `Europe/Berlin`) |
| `tray` | `true` | Taskleisten-Symbol an/aus |
| `holo`, `star_citizen` | – | Star Citizen: Hologramme (Ablage, aus) und Einrichtung, z. B. `{"starbreaker": "<Pfad>"}`, falls nicht in `tools/`; siehe [Star Citizen einrichten](../star-citizen/setup.md) |
