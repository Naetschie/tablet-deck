# Fehler beheben

## Der Hub startet nicht, Port 8765 gesperrt

In `bridge.log` steht `winerror 10013` oder „Port 8765 ist gesperrt“: Ein anderes Programm belegt den Port, oder Windows
hat ihn für Hyper-V, WSL oder Docker reserviert. Mit dem Tablet hat das nichts zu tun. `einrichten.bat` erneut starten: Es sucht einen freien Port und trägt
ihn als `port` in `config.json` ein, beim Web-Proxy als `web_proxy_port`. Am Tablet ändert sich nichts, der Hub leitet per USB um. Nur in den
Optionen der Browser-Erweiterung zum Senden musst du den neuen Port selbst eintragen. Von Hand: einen Port ab 8770 nehmen (8765 bis 8769 nutzt Tablet Deck
selbst), danach `python -m bridge.restart`, oder `Start-ScheduledTask -TaskName "Tablet Deck Bridge"`, wenn der Hub nicht läuft.

## WLAN-Port 8767 belegt oder gesperrt

Den ändert das Skript nicht, weil Firewall-Regeln daran hängen. Das andere Programm beenden; welches es ist, zeigt
`Get-NetTCPConnection -LocalPort 8767 -State Listen | % { Get-Process -Id $_.OwningProcess }`. Kommt nichts, hat Windows ihn wohl reserviert
(`netsh int ipv4 show excludedportrange protocol=tcp`). Dann in einer PowerShell **als Administrator** dauerhaft freihalten, das trennt kurz das Netz von
WSL, Docker und virtuellen Maschinen: `net stop winnat`, `netsh int ipv4 add excludedportrange protocol=tcp startport=8767 numberofports=1`,
`net start winnat`.

## Karten werden nicht eingelesen, Kisten bleiben leer

Am Tablet steht „0 von 1 Karten eingelesen“, in `bridge.log` `Der Hub darf tools\mapfollow nicht lesen`, `Permission denied`
oder `module 'cv2' has no attribute 'setNumThreads'`. Die Einrichtung lief mit Administratorrechten, der Hub ohne darf die Ordner nicht lesen. `update.bat`
starten und die Abfrage der Administratorrechte bestätigen. Von Hand in einer PowerShell **als Administrator** im Ordner von Tablet Deck:
`icacls tools\mapfollow /reset /T /C /L /Q`, dasselbe für `tools\reader`, danach den Hub neu starten.

## `su` wird verweigert

`install-module.ps1` bricht ab: In der Magisk-App unter „Superuser“ den
Eintrag „Shell“ erlauben.

## Tablet wird nicht erkannt

`tools\platform-tools\adb.exe devices`. Bei `unauthorized` den Dialog am
Tablet bestätigen.

## APK-Installation: `splice failed: EINVAL`

Neuere adb-Versionen übertragen per „Streamed Install“, das
scheitert auf manchen Tablets. `setup-launcher.ps1` versucht es dann selbst mit `--no-streaming`; von Hand:
`tools\platform-tools\adb.exe install -r --no-streaming android\build\tablet-deck.apk`.

## „Bildschirm“ bleibt schwarz

In der „spacedesk DRIVER Console“ muss unter COMMUNICATION INTERFACES
„USB Cable Android“ an sein. Das Tablet einmal ab- und wieder anstecken.

## PC-Ton kommt aus dem Tablet

`audio_output.prefer` prüfen, er muss den Gerätenamen exakt enthalten.

## Zustand des Tablets im Log

Die Bridge schreibt alle 5 Minuten in `bridge.log`, wie viel Speicher frei
ist und wie lange das Tablet läuft, dazu neue Android-Ereignisse (Neustart `SYSTEM_BOOT`, Abstürze, hängende
Apps `…_anr`, System-Hänger `system_server_pre_watchdog`). Beim Anstecken stehen dort die letzten drei Starts.
Suchbegriff: `Tablet <Seriennummer>:`.

## Tablet zeigt „getrennt“, obwohl `bridge.log` „per USB verbunden“ meldet

Meist hängt der
WebView-Renderer (nach Tagen Laufzeit mit vollem Speicher). Ab 4.3 ersetzt der Launcher ihn nach 60 s selbst
(höchstens zweimal je Ausfall; zu sehen mit `tools\platform-tools\adb.exe logcat -s TabletDeck`: „Renderer
wird beendet“). Sonst die Launcher-App oder das Tablet neu starten. Bleibt es dann getrennt, kann es an der
Bridge liegen, z. B. wenn sie die Steuerverbindung ablehnt: `bridge.log` prüfen.

## Tablet wird mit dem PC nicht dunkel

Im Wächter-Log (`supervise.log`) steht „Tablet … schlafen
gelegt“. Steht dort „kein Tablet per USB/adb gefunden“, war es beim Herunterfahren nicht per adb verbunden.

## Tablet zeigt Hochformat

Der Launcher korrigiert das sofort, wenn er vorn ist, die Bridge spätestens nach 30 s. Sonst `tablet_rotation` und `adb shell appops get app.tabletdeck.launcher WRITE_SETTINGS` (muss `allow` sein, sonst `tablet\setup-launcher.ps1` erneut) prüfen.

## `config.json`/`launcher.json` fehlen

`python -m bridge.firstrun` legt sie aus den Beispielen an (die
Bridge tut das beim Start ebenfalls). Kaputte Dateien: löschen und neu anlegen lassen.

## Sensor-Werte fehlen

`.\install.ps1 -Check`, Abschnitt „Sensor-Helfer“; Zuordnung: [Sensoren](../reference/sensors.md).

## Logs

`bridge.log`, `supervise.log` im Projektordner.
