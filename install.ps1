# Tablet Deck - Einrichtung in einem Schritt (PC, optional Tablet). Mehrfach ausführbar.
# Anleitung: docs\install.md
#
#   .\install.ps1                 PC einrichten + Tablet, falls per USB verbunden
#   .\install.ps1 -SkipTablet     nur PC
#   .\install.ps1 -Modules        zusätzlich Magisk-Module aufs Tablet (Akku, Härtung), danach Neustart
#   .\install.ps1 -Companion      Begleit-Modus (Tablet ohne Root): Launcher als normale App, nicht als
#                                 Startbildschirm; setzt tablet_mode in config.json (ohne Schalter unverändert)
#   .\install.ps1 -Spacedesk      Tablet zusätzlich als Zweitbildschirm (spacedesk: Treiber, UAC-Abfrage). Ist es einmal
#                                 eingerichtet, bleibt es bei weiteren Läufen auch ohne den Schalter
#   .\install.ps1 -RemoveSpacedesk  Zweitbildschirm abschalten: Kachel weg, spacedesk-App am Tablet deaktiviert (der
#                                 Treiber am PC bleibt installiert)
#   .\install.ps1 -SkipSpacedesk  nur USB-Umschalten und Dialog-Wächter aus (bis zum nächsten -Spacedesk), Rest bleibt
#   .\install.ps1 -SkipSensors    ohne Sensor-Helfer (PC-Werte dann nur Grundwerte, keine UAC-Abfrage)
#   .\install.ps1 -Check          nur prüfen und melden, was fehlt (ändert nichts)
#   .\install.ps1 -AllowLocalChanges  Sensor-Helfer auch mit nicht eingecheckten Änderungen einrichten
#   .\install.ps1 -Apk <Pfad>     diese Launcher-APK installieren (z. B. tablet-deck.apk aus den GitHub-Releases)
#   .\install.ps1 -StarCitizen    Star Citizen einrichten: StarBreaker laden (feste Version, SHA-256), Standardbelegung
#                                 aus dem Spiel lesen, Pakete für die Schiffs-Hologramme. Ist es einmal eingerichtet,
#                                 hält jeder weitere Lauf (Update) alles aktuell, auch ohne den Schalter
#   .\install.ps1 -StarCitizen -BindKeys  zusätzlich fehlende Tasten im Spiel automatisch belegen (mit Sicherung)
#   .\install.ps1 -StarCitizen -Hud       zusätzlich HUD-Look für alle Geräte ohne eigenes Farbschema
#   .\install.ps1 -MapFollow      Karten-Kachel springt mit: OpenCV nach tools\mapfollow (rund 180 MB)
#   .\install.ps1 -Reader         Quests genauer einlesen: RapidOCR nach tools\reader (rund 310 MB)
#   .\install.ps1 -HeadTracking   Headtracking über die Tablet-Kamera (Star Citizen): opentrack (winget, UAC-Abfrage) und
#                                 eigene Python-Umgebung (400 MB, tools\headtrack). Spätere Läufe halten es aktuell
#   .\install.ps1 -RemoveHeadTracking  Headtracking wieder entfernen (opentrack selbst bleibt)
#   .\install.ps1 -ListDevices    angesteckte Android-Geräte mit Seriennummer und Modell anzeigen (ändert nichts)
#   .\install.ps1 -Serial <Nr>    nur dieses Gerät einrichten (weiteres Gerät, mehrere angesteckt). Sind mehrere
#                                 angesteckt und fehlt -Serial, fragt das Skript, welches. Mit -Companion gilt der
#                                 Begleit-Modus dann nur für dieses Gerät (tablet_modes in config.json)
#   .\install.ps1 -Interactive    geführte Einrichtung mit Erklärungen: prüft Ordner und Tablet-Verbindung Schritt für
#                                 Schritt, liest das Tablet aus und schlägt Begleit-/Light-Modus vor, fragt nach
#                                 Zweitbildschirm und PC-Werten; am Ende Verbindungstest Tablet <-> PC.
#                                 Doppelklick auf install.bat startet genau das.
#   .\install.ps1 -Update         Update ohne Fragen: neuen Stand holen (git, sonst neuestes Release), Pakete und schon
#                                 Eingerichtetes nachziehen, Hub samt Wächter neu starten, Launcher auf allen per USB
#                                 angesteckten Geräten aktualisieren, die ihn schon haben (Betriebsart bleibt).
#                                 Doppelklick auf update.bat startet genau das. Dazu möglich: -SkipDownload (nur den
#                                 Stand im Ordner verteilen), -SkipTablet, -SkipSensors, -Serial, -Apk
#   .\install.ps1 -Light          Light-Modus für das angesteckte Gerät (schwache Tablets: Karte mit geringerer
#                                 Auflösung, verdeckte Seiten freigeben, ohne Unschärfe-Effekte); später im Editor
#                                 unter Einstellungen → Geräte umschaltbar. Standard: aus
#
# Was passiert (PC):
#   1. Python prüfen (>= 3.11; fehlt es: per winget bzw. python.org installieren - für alle Benutzer mit
#      UAC-Abfrage, mit -SkipSensors nur für diesen Benutzer), Abhängigkeiten installieren (pip --user)
#   2. adb (Android platform-tools) nach tools\platform-tools laden, falls nicht vorhanden
#   3. nur mit -Spacedesk: spacedesk-Treiber per winget + "USB Cable Android" einschalten (UAC-Abfrage)
#   4. Autostart (geplante Aufgabe "Tablet Deck Bridge") einrichten und Bridge starten
#   4b. Sensor-Helfer: PawnIO-Treiber (winget), Kopie nach %ProgramFiles%\TabletDeck\sensors, PresentMon,
#       geplante Aufgabe "Tablet Deck Sensors" mit höchsten Rechten (UAC, scripts\install-sensors.ps1)
# Tablet (falls verbunden, USB-Debugging erlaubt):
#   5. Launcher-App: -Apk <Pfad>, sonst bauen (nur wenn JDK/SDK in tools\ liegen), sonst die schon aus dem
#      Release geladene, wenn ihre Version passt, sonst aus dem GitHub-Release der Projektversion laden, sonst
#      (offline) eine vorhandene android\build\tablet-deck.apk mit Warnung; installieren,
#      als Startbildschirm setzen und mit dem PC koppeln (tablet\setup-launcher.ps1)
#   6. optional Magisk-Module
#   7. Smoke-Test gegen die laufende Bridge
param([switch]$SkipTablet, [switch]$Spacedesk, [switch]$SkipSpacedesk, [switch]$SkipAutostart, [switch]$SkipSensors, [switch]$Modules,
      [switch]$Companion, [switch]$Check, [switch]$AllowLocalChanges, [string]$Apk, [string]$Serial,
      [switch]$ListDevices, [switch]$Light, [switch]$Interactive, [switch]$StarCitizen, [switch]$BindKeys, [switch]$Hud,
      [switch]$HeadTracking, [switch]$RemoveSpacedesk, [switch]$RemoveHeadTracking, [switch]$MapFollow, [switch]$Reader,
      [switch]$Update, [switch]$SkipDownload, [string]$UpdateFrom,   # -UpdateFrom: nur intern, zweiter Teil des Updates
      [ValidateSet("", "en", "de")][string]$Language)
$ErrorActionPreference = "Stop"
$root = $PSScriptRoot
. (Join-Path $root "scripts\install-helpers.ps1")
. (Join-Path $root "scripts\lang.ps1")
. (Join-Path $root "scripts\update-helpers.ps1")
# Sprache von Einrichtung und Oberfläche: -Language, sonst config.json, sonst Englisch; geführt wird beim ersten Mal gefragt
if (-not $Language -and $Interactive -and -not $Check -and -not $ListDevices -and
    -not (Select-String -LiteralPath (Join-Path $root "config.json") -Pattern '"language"\s*:' -Quiet -ErrorAction SilentlyContinue)) {
    try { $a = Read-Host "   Language / Sprache: [E]nglish, [D]eutsch" } catch { $a = "" }
    $Language = if ("$a".Trim() -match '^d') { "de" } else { "en" }
}
if ($Language) { Set-DeckLanguage $Language }
# -Apk relativ zum Aufrufort auflösen (gleich danach wechselt das Skript in den Projektordner)
if ($Apk) {
    if (-not (Test-Path -LiteralPath $Apk -PathType Leaf)) { throw (Tr "APK nicht gefunden: $Apk") }
    $Apk = (Resolve-Path -LiteralPath $Apk).Path
}
# Downloads (adb, Python, APK): TLS 1.2 auch unter Windows PowerShell 5.1
[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
# Ausgaben von Python (Smoke-Test) als UTF-8 lesen - sonst "w³rde" statt "würde" (Windows PowerShell 5.1)
$env:PYTHONIOENCODING = "utf-8"
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
Set-Location $root

function Step($t) { Write-Host "`n== $(Tr $t)" -ForegroundColor Cyan }
function Ok($t)   { Write-Host "   ok: $(Tr $t)" -ForegroundColor Green }
function Warn($t) { Write-Host "   !  $(Tr $t)" -ForegroundColor Yellow }

# Zweitbildschirm (spacedesk) nur auf Wunsch. Ohne Schalter gilt, was schon eingerichtet ist: Treiber da und das
# USB-Umschalten in config.json nicht ausgeschaltet. Danach zählt nur noch $SkipSpacedesk.
# -Remove...: eigene Schalter, weil "powershell -File install.ps1 -Spacedesk:$false" unter Windows PowerShell 5.1 abbricht
if ($RemoveHeadTracking) { $HeadTracking = $false; $PSBoundParameters["HeadTracking"] = $false }
if ($RemoveSpacedesk) { $Spacedesk = $false; $PSBoundParameters["Spacedesk"] = $false }
$sdGiven = $PSBoundParameters.ContainsKey("Spacedesk")
$sdRemove = $sdGiven -and -not $Spacedesk
$sdAdd = $sdGiven -and $Spacedesk -and -not $SkipSpacedesk
$sdOpen = -not $sdGiven -and -not $SkipSpacedesk      # nichts vorgegeben: geführt wird gefragt
$sdOrphan = $false                                    # in config.json an, aber der Treiber fehlt: melden, nichts ändern
if ($sdOpen) {
    $c = $null
    try { $c = Get-Content (Join-Path $root "config.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json } catch { }
    $on = [bool]($c -and $c.spacedesk_usb -ne $false)
    $Spacedesk = $on -and [bool](Get-Service spacedeskService -ErrorAction SilentlyContinue)
    $sdOrphan = $on -and -not $Spacedesk
}
$SkipSpacedesk = $SkipSpacedesk -or -not $Spacedesk

# Externe Programme: stderr nicht als Abbruch werten (PS 5.1), Exit-Code selbst prüfen
function Run {
    $ErrorActionPreference = "Continue"
    $exe = $args[0]
    # immer ein Array: "$exe, $rest = $args" macht aus EINEM Argument einen String, den @rest
    # zeichenweise splattet (adb d e v i c e s)
    $rest = @($args | Select-Object -Skip 1)
    $out = & $exe @rest 2>&1
    [pscustomobject]@{ Code = $LASTEXITCODE; Out = ($out | Out-String).Trim() }
}

$sensorsDest = Join-Path $env:ProgramFiles "TabletDeck\sensors"
$callerSerial = $Serial   # -Serial vom Aufruf (der Assistent setzt $Serial später selbst)

# ---------------------------------------------------------------- Geführte Einrichtung (-Interactive)
function Note($t) { Write-Host "   $(Tr $t)" -ForegroundColor Gray }
# Ja/Nein-Frage; ohne Konsole (kein Read-Host möglich) gilt der Vorschlag
function Ask-YesNo($q, $default) {
    $hint = if ($default) { "J/n" } else { "j/N" }
    if ($script:DeckLang -ne "de") { $hint = $hint.Replace("J", "Y").Replace("j", "y") }
    while ($true) {
        try { $a = Read-Host "   $(Tr $q) [$hint]" } catch { return $default }
        if ($null -eq $a -or -not "$a".Trim()) { return $default }
        if ($a -match '^\s*[jy]') { return $true }
        if ($a -match '^\s*n') { return $false }
        Note "Bitte j (ja) oder n (nein) eingeben."
    }
}
# Ende der Eingabe (umgeleitet und leergelesen) bzw. keine Konsole: "s" (überspringen), nie endlos warten
function Wait-Enter($q) {
    try { $a = Read-Host "   $(Tr $q)" } catch { return "s" }
    if ($null -eq $a) { return "s" }
    return $a
}

function Exit-ReadOnlyFolder {
    Note "Dort darf der Hub nicht schreiben (Log, Einstellungen, Kopplung) und startet nicht. Bitte den Ordner"
    Note "z. B. nach C:\Users\<Name>\TabletDeck verschieben und install.bat von dort starten."
    exit 1
}
function Assert-FolderWrite {
    $why = Get-WriteProblem $root
    if ($why) { Warn "In $root lässt sich nichts speichern: $why"; Exit-ReadOnlyFolder }
}

if (-not $Check -and -not $ListDevices) {
    if (Test-AdminStart) {
        Warn "Die Einrichtung läuft als Administrator."
        Note "Der Hub läuft später ohne diese Rechte und darf dann manche Dateien nicht lesen oder ändern. Bitte dieses"
        Note "Fenster schließen und normal starten, per Doppelklick. Wo es die Rechte braucht, fragt Windows danach."
        exit 1
    }
    if (-not $Interactive) { Assert-FolderWrite }
}
if ($Interactive -and -not $Check -and -not $ListDevices) {
    Write-Host ""
    Write-Host (Tr "Tablet Deck - geführte Einrichtung") -ForegroundColor Cyan
    Note "Richtet den PC ein (Python, adb, Hub mit Autostart) und das Tablet (Launcher-App, Kopplung)."
    Note "Jeder Schritt sagt, was er tut; bei Fragen genügt meist Enter (Vorschlag in Großbuchstaben)."
    Note "Abbrechen jederzeit mit Strg+C - das Skript lässt sich gefahrlos erneut starten."

    Step "Ordner"
    $rootSlash = $root.TrimEnd('\') + '\'
    function Test-Under($dirs) {
        [bool](@($dirs) | Where-Object { $_ } | Where-Object { $rootSlash.StartsWith($_.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase) })
    }
    if (Test-Under @($env:ProgramFiles, ${env:ProgramFiles(x86)}, $env:ProgramW6432)) {
        Warn "Tablet Deck liegt unter $root."
        Exit-ReadOnlyFolder
    }
    if ($root -match '^\\\\') {
        Warn "Tablet Deck liegt auf einem Netzlaufwerk ($root)."
        Note "Hub und Autostart brauchen einen lokalen Ordner. Bitte z. B. nach C:\Users\<Name>\TabletDeck kopieren."
        exit 1
    }
    Assert-FolderWrite
    if (Test-Under @((Join-Path $env:USERPROFILE "Downloads"), $env:OneDrive, $env:OneDriveConsumer, $env:OneDriveCommercial)) {
        Warn "Tablet Deck liegt unter $root."
        Note "Downloads/OneDrive sind kein guter Dauerort (wird aufgeräumt bzw. synchronisiert). Der Hub startet"
        Note "später aus genau diesem Ordner. Besser vorher verschieben, z. B. nach C:\Users\<Name>\TabletDeck."
        if (-not (Ask-YesNo "Trotzdem hier einrichten?" $false)) { exit 1 }
    } else { Ok $root }

    Step "Auswahl"
    if ($sdOpen -and $SkipSpacedesk) {
        Note "Zweitbildschirm: Das Tablet kann per USB zusätzlich als Bildschirm dienen (spacedesk, installiert einen"
        Note "Treiber, Windows fragt nach Administratorrechten). Die App belegt am Tablet dauerhaft Speicher (250 MB)."
        $sdAdd = Ask-YesNo "Zweitbildschirm einrichten?" $false
        $SkipSpacedesk = -not $sdAdd
        if ($sdAdd -or $sdOrphan) { $sdOpen = $false }   # beantwortet; Nein bei ausgeschaltetem Stand ändert nichts
        $sdOrphan = $false
    }
    Note "PC-Werte: Temperaturen, Lüfter und Takte brauchen einen kleinen Helfer mit Administratorrechten"
    Note "(einmalige UAC-Abfrage). Ohne ihn zeigt die Kachel nur CPU-Last, RAM, Netz und NVIDIA-GPU."
    if (-not $SkipSensors) { $SkipSensors = -not (Ask-YesNo "Alle PC-Werte einrichten?" $true) }
    if (-not (Test-Path (Join-Path $root "tools\starbreaker\starbreaker.exe"))) {
        Note "Star Citizen: Die Panels brauchen die Tastenbelegung aus deinem Spiel. Dafür wird das Programm StarBreaker"
        Note "geladen (GitHub, MIT-Lizenz, 12 MB); es liest nur. Damit entstehen auch die Schiffs-Hologramme."
        if (-not $StarCitizen) { $StarCitizen = Ask-YesNo "Star Citizen einrichten?" $false }
        if ($StarCitizen -and -not $BindKeys) {
            Note "Einige Aktionen haben im Spiel ab Werk keine Taste (z. B. die Schilde). Tablet Deck kann sie mit freien"
            Note "Kombinationen (rechte Strg + F-Tasten/Ziffernblock) belegen. Vorhandene Tasten bleiben, die Datei wird gesichert."
            $BindKeys = Ask-YesNo "Fehlende Tasten automatisch belegen?" $true
        }
        if ($StarCitizen -and -not $Hud) {
            Note "Der HUD-Look färbt alle Seiten dunkel blaugrün wie eine Cockpit-Anzeige. Später änderbar im Editor unter"
            Note "Einstellungen, Geräte."
            $Hud = Ask-YesNo "HUD-Look verwenden?" $true
        }
    }
    if (-not $MapFollow -and -not (Test-Path (Join-Path $root "tools\mapfollow\cv2"))) {
        Note "Öffnest du im Spiel die Karte, springt die Karten-Kachel zur selben Stelle (Map Genie, Download rund 60 MB)."
        $MapFollow = Ask-YesNo "Karten-Kachel mitspringen lassen?" $true
    }
    if (-not $Reader -and -not (Test-Path (Join-Path $root "tools\reader\rapidocr"))) {
        Note "Quests liest das Tablet Deck mit der Texterkennung von Windows ein. RapidOCR ist genauer, vor allem bei verzierten"
        Note "Schriften (rund 310 MB). Auch damit bleibt alles auf diesem PC."
        $Reader = Ask-YesNo "RapidOCR für Quests verwenden?" $true
    }
    if (-not (Test-Path (Join-Path $root "tools\headtrack\version.json")) -and -not $PSBoundParameters.ContainsKey("HeadTracking")) {
        Note "Headtracking: Die Frontkamera des Tablets verfolgt den Kopf, in Star Citizen schaut man sich damit um."
        Note "Installiert opentrack (Windows fragt nach Administratorrechten) und 400 MB Python-Pakete. Die Kamera geht"
        Note "nur per Knopf am Tablet an, Bilder bleiben auf diesem PC und werden nicht gespeichert."
        $HeadTracking = Ask-YesNo "Headtracking einrichten?" $false
    }
}

# Sensor-Helfer abfragen (Token aus secrets\sensors.key, nie ausgeben). Ergebnis: Quellen-Status oder $null
function Get-SensorSources {
    $key = Join-Path $root "secrets\sensors.key"
    if (-not (Test-Path $key)) { return $null }
    $tok = "$(Get-Content $key -Raw)".Trim()
    if (-not $tok) { return $null }
    try {
        $r = Invoke-RestMethod "http://127.0.0.1:8768/values" -Headers @{ Authorization = "Bearer $tok" } -TimeoutSec 3
        return $r.sources
    } catch { return $null }
}

# Installierte Kopie gleich dem Repo? (sonst install.ps1 erneut ausführen)
function Test-SensorCopy {
    # dieselbe feste Liste wie in scripts\install-sensors.ps1 ($SensorFiles)
    $files = "__init__.py", "__main__.py", "collector.py", "lhm_src.py", "mapping.py", "nvml_src.py",
             "presentmon_src.py", "psutil_src.py", "server.py"
    $pairs = @($files | ForEach-Object {
        ,@((Join-Path $root "bridge\sensors\$_"), (Join-Path $sensorsDest "app\bridge\sensors\$_")) })
    $pairs += ,@((Join-Path $root "scripts\sensors-run.py"), (Join-Path $sensorsDest "run.py"))
    $pairs += ,@((Join-Path $root "bridge\sensors\requirements.txt"), (Join-Path $sensorsDest "requirements.installed.txt"))
    foreach ($p in $pairs) {
        if (-not (Test-Path $p[1])) { return $false }
        if ((Get-FileHash $p[0]).Hash -ne (Get-FileHash $p[1]).Hash) { return $false }
    }
    return $true
}

if ($Check) {
    $missing = 0
    function Need($ok, $good, $bad) { if ($ok) { Ok $good } else { Warn $bad; $script:missing++ } }
    Step "Prüfung (ändert nichts)"
    $py = Find-Python
    if ($py -and (Run $py -c "import websockets, pycaw").Code -ne 0) { $py = $null }
    Need $py "Python mit Abhängigkeiten: $py" "Python >= 3.11 mit requirements.txt fehlt - install.ps1 ausführen"
    Need (Test-Path (Join-Path $root "tools\platform-tools\adb.exe")) "adb vorhanden" "adb fehlt - install.ps1 ausführen"
    Need (Get-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue) "Autostart 'Tablet Deck Bridge'" "Autostart fehlt - install.ps1 ausführen"
    Need (@(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match '-m bridge( |$)').Count -gt 0) "Bridge läuft" "Bridge läuft nicht - Start-ScheduledTask -TaskName 'Tablet Deck Bridge'"
    if (-not $SkipSpacedesk -or $sdOrphan) {
        Need (Get-Service spacedeskService -ErrorAction SilentlyContinue) "spacedesk-Treiber" "spacedesk-Treiber fehlt - install.ps1 -Spacedesk ausführen (nicht mehr gewünscht: -RemoveSpacedesk)"
    }
    if (-not $SkipSensors) {
        Need (Get-CimInstance Win32_SystemDriver -Filter "Name='PawnIO'" -ErrorAction SilentlyContinue) "PawnIO-Treiber" "PawnIO fehlt (Kerntakte/Temperaturen/Mainboard) - install.ps1 ausführen oder: winget install -e --id namazso.PawnIO"
        $task = Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue
        $taskOk = $task -and $task.Principal.RunLevel -eq "Highest" -and $task.Actions.Count -eq 1 -and
            $task.Actions[0].Execute -like "*\pythonw.exe" -and
            $task.Actions[0].Arguments -like "-I `"$sensorsDest\run.py`" --data *"
        Need $taskOk "Aufgabe 'Tablet Deck Sensors' (höchste Rechte, startet $sensorsDest\run.py)" "Sensor-Helfer nicht (richtig) eingerichtet - install.ps1 ausführen (UAC-Abfrage)"
        Need (Test-SensorCopy) "Kopie in $sensorsDest aktuell" "Kopie in $sensorsDest fehlt oder ist veraltet - install.ps1 erneut ausführen"
        $src = Get-SensorSources
        Need $src "Sensor-Helfer antwortet" "Sensor-Helfer antwortet nicht - Log: $sensorsDest\logs\sensors.log"
        if ($src) {
            Need ($src.lhm -eq "ok") "LibreHardwareMonitor: ok" "LibreHardwareMonitor: $($src.lhm)"
            Need ($src.presentmon -ne "nicht installiert") "PresentMon: $($src.presentmon)" "PresentMon: $($src.presentmon)"
        }
        if (-not (Test-Path (Join-Path $root "sensors.json"))) {
            Warn "keine sensors.json - Standardzuordnung (MSI/NCT6687D). Andere Boards: python -m bridge.sensors --list (docs\sensors.md)"
        }
    }
    if (Test-Path (Join-Path $root "tools\starbreaker\starbreaker.exe")) {
        $r = if ($py) { Run $py -m bridge.starcitizen --check } else { $null }
        $lines = @("$($r.Out)" -split "`r?`n" | Where-Object { $_ })
        $lines | Where-Object { $_ -like "Im Spiel noch*" } | ForEach-Object { Warn "Star Citizen: $_" }
        $rest = @($lines | Where-Object { $_ -notlike "Im Spiel noch*" }) -join "; "
        Need ($r -and $r.Code -eq 0) "Star Citizen: $rest" "Star Citizen: $rest - install.ps1 ausführen"
    }
    if (Test-Path (Join-Path $root "tools\headtrack\version.json")) {
        Need ($py -and (Run $py -c "import sys; from bridge.headtrack import find_opentrack; sys.exit(not find_opentrack())").Code -eq 0) "Headtracking mit opentrack" "Headtracking: opentrack fehlt - install.ps1 ausführen"
    }
    if (-not $SkipTablet) {
        $adbExe = Join-Path $root "tools\platform-tools\adb.exe"
        if (Test-Path $adbExe) {
            $dev = @((Run $adbExe devices).Out -split "`r?`n" | Where-Object { $_ -match '^\S+\tdevice$' })
            if ($dev.Count -eq 1) {
                $one = @("-s", ($dev[0] -split "`t")[0])   # daneben evtl. ein Gerät "unauthorized"/"offline"
                Need ((Run $adbExe @one shell pm list packages app.tabletdeck.launcher).Out -match "app.tabletdeck.launcher") "Launcher auf dem Tablet" "Launcher fehlt auf dem Tablet - install.ps1 ausführen"
                Need ((Run $adbExe @one shell appops get app.tabletdeck.launcher WRITE_SETTINGS).Out -match "allow") "Launcher darf die Ausrichtung halten" "WRITE_SETTINGS fehlt - tablet\setup-launcher.ps1 ausführen"
            } else { Warn "kein (oder mehr als ein) Tablet per USB - Tablet-Prüfung übersprungen" }
        }
    }
    Write-Host ""
    if ($missing) { Write-Host (Tr "$missing Punkt(e) offen.") -ForegroundColor Yellow; exit 1 }
    Write-Host (Tr "Alles eingerichtet.") -ForegroundColor Green
    exit 0
}

$adb = Join-Path $root "tools\platform-tools\adb.exe"
# Angesteckte Android-Geräte: Seriennummer, Zustand, Modell, ob der Launcher schon installiert ist
function Get-AdbDevices {
    @((Run $adb devices).Out -split "`r?`n" | Where-Object { $_ -match '^\S+\t(device|unauthorized|offline)$' } |
        ForEach-Object {
            $s, $st = $_ -split "`t"
            $model, $has = "", ""
            if ($st -eq "device") {
                $model = "$((Run $adb -s $s shell getprop ro.product.model).Out)".Trim()
                $has = if ((Run $adb -s $s shell pm path app.tabletdeck.launcher).Out -match "package:") { "ja" } else { "nein" }
            }
            [pscustomobject]@{ Seriennummer = $s; Zustand = $st; Modell = $model; Launcher = $has }
        })
}
function Show-AdbDevices($list) {
    $i = 0
    $list | ForEach-Object {
        $i++
        Write-Host ("   {0}) {1,-20} {2,-12} {3,-22} Launcher: {4}" -f $i, $_.Seriennummer, $_.Zustand, $_.Modell, (Tr $_.Launcher))
    }
}
if ($ListDevices) {
    # nur anzeigen: vor Python/Abhängigkeiten, ändert nichts
    if (-not (Test-Path $adb)) { Warn "adb fehlt noch - erst .\install.ps1 ausführen (lädt die platform-tools)"; exit 1 }
    Step "Angesteckte Geräte"
    $list = Get-AdbDevices
    if (-not $list) { Warn "kein Android-Gerät per USB gefunden (USB-Debugging an? Dialog am Gerät bestätigt?)" }
    else { Show-AdbDevices $list; Write-Host (Tr "`n   Einrichten: .\install.ps1 -Serial <Seriennummer> [-Companion]") }
    exit 0
}

# ---------------------------------------------------------------- Update (-Update, update.bat)
if ($Update) {
    $odd = @($PSBoundParameters.Keys | Where-Object { $_ -notin "Update", "UpdateFrom", "SkipDownload", "SkipTablet", "SkipSensors", "Serial", "Apk", "Language" })
    if ($odd) { throw (Tr "Nicht zusammen mit -Update: -$($odd -join ', -')") }
    if (-not (Test-Path (Join-Path $root "config.json"))) { throw (Tr "Hier ist Tablet Deck noch nicht eingerichtet - erst install.bat starten") }
    $task = Get-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
    $taskDir = if ($task) { "$($task.Actions[0].WorkingDirectory)".TrimEnd('\') }
    if ($taskDir -and $taskDir -ne $root.TrimEnd('\')) { throw (Tr "Der Hub läuft aus einem anderen Ordner - update.bat dort starten: $taskDir") }
    if (-not $PSBoundParameters.ContainsKey("UpdateFrom")) {
        Step "Neuen Stand holen"
        $before = Get-LauncherVersion $root
        if ($SkipDownload) { Ok "übersprungen" }
        elseif (Test-Path (Join-Path $root ".git")) { Update-FromGit $root }
        else { Update-FromRelease $root }
        # ab hier das neue install.ps1 in einem eigenen Prozess (dieser hat noch das alte geladen)
        $rest = @("-Update", "-UpdateFrom", $(if ($before) { $before } else { "?" }))
        if ($SkipTablet) { $rest += "-SkipTablet" }; if ($SkipSensors) { $rest += "-SkipSensors" }
        if ($Serial) { $rest += "-Serial", $Serial }; if ($Apk) { $rest += "-Apk", $Apk }; if ($Language) { $rest += "-Language", $Language }
        & powershell -NoProfile -ExecutionPolicy Bypass -File (Join-Path $root "install.ps1") @rest
        exit $LASTEXITCODE
    }
    # erst hier, nicht vor dem Holen: So fragt schon das neue Skript, auch beim Update von einer älteren Version
    if (-not $SkipTablet -and (Test-Path $adb)) {
        Step "Tablet verbinden"
        if (-not (Wait-UpdateTablet $Serial)) {
            $SkipTablet = $true
            Warn "Ohne Tablet: nur der PC wird aktualisiert. Für die App später anstecken und update.bat erneut starten"
        }
    }
    # nur nachziehen, was es hier schon gibt: nichts Neues einrichten
    if (-not (Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue)) { $SkipSensors = $true }
    if (-not $task -or -not $task.Settings.Enabled) { $SkipAutostart = $true }   # abgeschalteter Autostart bleibt aus
}

# ---------------------------------------------------------------- 1. Python
Step "Python"
$python = Find-Python
if (-not $python) {
    # Der Sensor-Helfer läuft mit Adminrechten und braucht ein Python, das nur Admins ändern können
    Install-Python -Machine:(-not $SkipSensors)
    $python = Find-Python
    if (-not $python) {
        throw (Tr "Python 3.11 oder neuer nicht gefunden. Von Hand: winget install -e --id Python.Python.3.13 - danach neues Terminal öffnen und install.ps1 erneut starten.")
    }
    Ok "Python installiert"
}
Ok $python
$r = Run $python -m pip install --user --disable-pip-version-check -q -r (Join-Path $root "requirements.txt")
if ($r.Code -ne 0) { throw (Tr "pip install fehlgeschlagen:`n$($r.Out)") }
Ok "Abhängigkeiten installiert (requirements.txt)"

# ---------------------------------------------------------------- 2. adb
Step "adb (Android platform-tools)"
$adb = Join-Path $root "tools\platform-tools\adb.exe"
if (-not (Test-Path $adb)) {
    $zip = Join-Path $env:TEMP "platform-tools-windows.zip"
    $ProgressPreference = "SilentlyContinue"
    Invoke-WebRequest "https://dl.google.com/android/repository/platform-tools-latest-windows.zip" -OutFile $zip -UseBasicParsing
    New-Item -ItemType Directory -Force (Join-Path $root "tools") | Out-Null
    Expand-Archive $zip -DestinationPath (Join-Path $root "tools") -Force
    Remove-Item $zip
    $sig = Get-AuthenticodeSignature $adb   # Zip selbst ist nicht signiert - adb.exe darin prüfen
    if ($sig.Status -ne "Valid" -or $sig.SignerCertificate.Subject -notmatch "Google") {
        Remove-Item -Recurse -Force (Join-Path $root "tools\platform-tools")
        throw (Tr "adb.exe ist nicht gültig von Google signiert ($($sig.Status)) - abgebrochen")
    }
}
Ok $adb

if ($Interactive -and -not $SkipTablet) {
    Step "Tablet verbinden"
    Note "Das Tablet per USB-Datenkabel anstecken (reine Ladekabel gehen nicht) und USB-Debugging einschalten."
    $target = $null
    while (-not $target) {
        $all = @(Get-AdbDevices | Where-Object { $_.Seriennummer -notmatch ':|_adb-tls|^adb-' })
        if ($Serial) { $all = @($all | Where-Object Seriennummer -eq $Serial) }
        $ready = @($all | Where-Object Zustand -eq "device")
        if ($ready.Count -eq 1) { $target = $ready[0]; break }
        if ($ready.Count -gt 1) {
            Write-Host (Tr "   Mehrere Geräte angesteckt:")
            Show-AdbDevices $ready
            $pick = Wait-Enter "Welches einrichten? Nummer (s = ohne Tablet weiter)"
            $n = 0
            if ([int]::TryParse("$pick".Trim(), [ref]$n) -and $n -ge 1 -and $n -le $ready.Count) { $target = $ready[$n - 1]; break }
            if ("$pick".Trim() -match '^s') { $SkipTablet = $true; Warn "Tablet übersprungen - später: install.bat erneut starten"; break }
            continue
        }
        if ($all | Where-Object Zustand -eq "unauthorized") {
            Warn "Das Tablet fragt nach der Erlaubnis für diesen PC."
            Note "Am Tablet erscheint 'USB-Debugging zulassen?': Haken bei 'Von diesem Computer immer zulassen', dann OK."
            Note "Kein Dialog zu sehen? Kabel kurz abziehen und wieder anstecken, Bildschirm entsperren."
        } elseif ($all | Where-Object Zustand -eq "offline") {
            Warn "Das Tablet ist angesteckt, antwortet aber nicht (offline)."
            Note "Kabel abziehen und wieder anstecken; hilft das nicht: am Tablet USB-Debugging aus- und wieder einschalten."
        } elseif ($Serial) {
            Warn "Gerät $Serial ist nicht angesteckt (oder antwortet nicht)."
        } else {
            Warn "Kein Tablet gefunden."
            Note "1. Am Tablet: Einstellungen → Über das Tablet (Telefoninfo) → 7-mal auf 'Build-Nummer' tippen."
            Note "   (Samsung: Einstellungen → Telefoninfo → Softwareinformationen → Buildnummer)"
            Note "2. Einstellungen → System → Entwickleroptionen → 'USB-Debugging' einschalten."
            Note "3. Per USB-Datenkabel anstecken, Bildschirm entsperren, die Frage am Tablet mit 'Zulassen' bestätigen."
        }
        $a = Wait-Enter "Enter = erneut prüfen, s = ohne Tablet weiter"
        if ("$a".Trim() -match '^s') { $SkipTablet = $true; Warn "Tablet übersprungen - später: install.bat erneut starten"; break }
    }
    if ($target) {
        $s1 = @("-s", $target.Seriennummer)
        $Serial = $target.Seriennummer
        $andr = "$((Run $adb @s1 shell getprop ro.build.version.release).Out)".Trim()
        $memKb = 0
        if ((Run $adb @s1 shell cat /proc/meminfo).Out -match 'MemTotal:\s+(\d+)') { $memKb = [int64]$Matches[1] }
        $ramGb = [math]::Round($memKb / 1MB, 1)
        $gpu = ""
        if ((Run $adb @s1 shell dumpsys SurfaceFlinger).Out -match 'GLES:\s*([^\r\n]+)') { $gpu = $Matches[1].Trim() }
        $size = ("$((Run $adb @s1 shell wm size).Out)" -split "`n" | Select-Object -Last 1) -replace '.*:\s*', ''
        $hasSu = "$((Run $adb @s1 shell "command -v su").Out)".Trim() -match '^/\S+$'
        Ok "$($target.Modell) (Android $andr, $ramGb GB RAM, $($size.Trim()))"
        if ($gpu) { Note "Grafik: $gpu" }
        if ($target.Launcher -eq "ja") { Note "Die Launcher-App ist schon installiert - sie wird aktualisiert, die Kopplung erneuert." }

        Step "Betriebsart"
        Note "Begleit-Modus: Tablet Deck läuft als normale App (für jedes Tablet, ohne Root). Empfohlen."
        Note "Startbildschirm-Modus: ersetzt den Android-Startbildschirm, schaltet das Tablet mit dem PC (braucht Root"
        Note "und ein eigens vorbereitetes Tablet, siehe docs\tablet-setup.md)."
        if ($hasSu) { Note "Auf dem Tablet gibt es Root (su)." } else { Note "Kein Root gefunden - Startbildschirm-Modus ist hier nicht möglich." }
        if (-not $Companion) {
            $Companion = if ($hasSu) { -not (Ask-YesNo "Als Startbildschirm einrichten (Root)?" $false) } else { $true }
        }
        if ($Companion) { Ok "Begleit-Modus" } else { Ok "Startbildschirm-Modus" }

        Step "Light-Modus"
        Note "Für schwache Tablets: Karten in geringerer Auflösung, verdeckte Seiten werden freigegeben, schwere"
        Note "3D-Karten nicht von selbst gewählt. Später jederzeit im Editor (Einstellungen → Geräte) umschaltbar."
        $parts = @($gpu -split ',')
        $gpuName = if ($parts.Count -gt 1) { $parts[1].Trim() } else { $gpu.Trim() }
        $weak = $gpu -and ($ramGb -gt 0 -and $ramGb -le 3) -and ($gpu -notmatch 'Adreno')
        if ($weak) { Note "Vorschlag: an ($ramGb GB RAM, Grafik $gpuName)." }
        elseif (-not $gpu -or $ramGb -eq 0) { Note "Gerät nicht ganz lesbar - Vorschlag: aus. Hängt die Karten-Kachel später, im Editor einschalten." }
        else { Note "Vorschlag: aus (genug Leistung erkannt)." }
        if (-not $Light) { $Light = Ask-YesNo "Light-Modus einschalten?" $weak }
        if ($Light) { Ok "Light-Modus an" } else { Ok "Light-Modus aus" }
    }
}

# ---------------------------------------------------------------- 3. spacedesk
if (-not $SkipSpacedesk) {
    Step "spacedesk-Treiber (Zweitbildschirm per USB)"
    $svc = Get-Service spacedeskService -ErrorAction SilentlyContinue
    if (-not $svc) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
            Warn "winget fehlt - spacedesk-Treiber von spacedesk.net installieren (oder App Installer aus dem Microsoft Store aktualisieren), dann install.ps1 -Spacedesk erneut ausführen"
        } else {
            Write-Host (Tr "   Installation per winget (Windows fragt nach Administratorrechten) ...")
            $r = Run winget install -e --id Datronicsoft.SpacedeskDriver.Server --silent --accept-package-agreements --accept-source-agreements
            $svc = Get-Service spacedeskService -ErrorAction SilentlyContinue
            if (-not $svc) {
                # z. B. Code 3010 / "Neustart erforderlich": Dienst gibt es erst nach dem Neustart
                Warn "spacedesk-Treiber noch nicht aktiv (winget-Code $($r.Code)) - PC neu starten und install.ps1 -Spacedesk erneut ausführen"
            }
        }
    }
}
if ($sdRemove -and (Get-Service spacedeskService -ErrorAction SilentlyContinue)) {
    Step "Zweitbildschirm abschalten"
    Ok "Der spacedesk-Treiber bleibt installiert - entfernen mit: winget uninstall Datronicsoft.SpacedeskDriver.Server"
}
if (-not $SkipSpacedesk -and $svc) {
    Ok "Treiber installiert"
    $key = "HKLM:\SOFTWARE\datronicsoft\spacedesk\Service"
    $on = (Get-ItemProperty $key -Name AndroidUsbControlEnabled -ErrorAction SilentlyContinue).AndroidUsbControlEnabled
    if ($on -ne 1) {
        Write-Host (Tr "   'USB Cable Android' einschalten (Administratorrechte) ...")
        # New-Item -Force würde einen VORHANDENEN Schlüssel leeren (alle spacedesk-Einstellungen weg)
        $cmd = "if (-not (Test-Path '$key')) { New-Item -Force '$key' | Out-Null }; Set-ItemProperty -Path '$key' -Name AndroidUsbControlEnabled -Value 1 -Type DWord; Restart-Service spacedeskService -Force"
        try {
            Start-Process powershell -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "-NoProfile", "-Command", $cmd
        } catch { Warn "Administratorrechte abgelehnt" }
        $on = (Get-ItemProperty $key -Name AndroidUsbControlEnabled -ErrorAction SilentlyContinue).AndroidUsbControlEnabled
        if ($on -ne 1) { Warn "nicht gesetzt - in der 'spacedesk DRIVER Console' unter COMMUNICATION INTERFACES 'USB Cable Android' anhaken" }
    }
    if ($on -eq 1) { Ok "USB Cable Android an (bleibt der Bildschirm am Tablet schwarz: in der 'spacedesk DRIVER Console' den Haken 'USB Cable Android' einmal von Hand setzen)" }
}

# config.json und launcher.json sind PC-gebunden (nicht im Git): beim ersten Mal aus config.example.json bzw.
# launcher.example.json anlegen, atomar; vorhandene Dateien bleiben unberührt. Nur ein ausdrückliches
# -Spacedesk bzw. -RemoveSpacedesk ändert die Kachel "Bildschirm" auch in einer vorhandenen launcher.json.
$frArgs = @("-m", "bridge.firstrun")
if ($sdRemove) { $frArgs += "--spacedesk=remove" } elseif ($sdAdd) { $frArgs += "--spacedesk=add" } elseif (-not $SkipSpacedesk) { $frArgs += "--spacedesk=new" }
$fr = Run $python @frArgs
if ($fr.Code -ne 0) { throw (Tr "config.json/launcher.json nicht anlegbar: $($fr.Out)") }
if ($fr.Out) { $fr.Out -split "`r?`n" | ForEach-Object { Ok $_ } }

# config.json: ohne Zweitbildschirm beide spacedesk-Schalter aus, sonst das MTP-Umschalten
# an (spacedesk_silence bleibt, wie es ist). Ohne Schalter bleibt ein ausgeschalteter Stand unangetastet (z. B.
# spacedesk nur über WLAN mit eigenem spacedesk_silence). Geschrieben wird nur bei Änderung, atomar.
$cfgPath = Join-Path $root "config.json"
$cfgBefore = [IO.File]::ReadAllText($cfgPath)
if ($sdOrphan) { Warn "spacedesk-Treiber fehlt - install.ps1 -Spacedesk ausführen (nicht mehr gewünscht: -RemoveSpacedesk)" }
if (-not ($sdOpen -and $SkipSpacedesk)) {
    $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath ($(if ($SkipSpacedesk) { "skip" } else { "use" }))
    if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
}
$sdChanged = $cfgBefore -cne [IO.File]::ReadAllText($cfgPath)   # laufende Bridge liest config.json nur beim Start
# -Companion: ohne Tablet (-SkipTablet) gilt der Begleit-Modus für alle (tablet_mode). Mit Tablet entscheidet der
# Tablet-Schritt unten, sobald das Zielgerät feststeht (sonst träfe es bei einer Auswahl auch die anderen).
$firstDevice = -not (Test-Path (Join-Path $root "devices.json"))
if ($Companion -and $SkipTablet) {
    $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath "companion"
    if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
}

if ($Language) {
    $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath "language" $Language
    if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
}

# ---------------------------------------------------------------- 3b. Star Citizen
if ($BindKeys -or $Hud) { $StarCitizen = $true }
if ($StarCitizen -or (Test-Path (Join-Path $root "tools\starbreaker\starbreaker.exe"))) {
    Step "Star Citizen (Tastenbelegung, Hologramme)"
    $r = Run $python -m pip install --user --disable-pip-version-check -q -r (Join-Path $root "requirements-holo.txt")
    if ($r.Code -ne 0) { Warn "Pakete für die Hologramme nicht installiert - die Panels gehen trotzdem" }
    $scArgs = @("-m", "bridge.starcitizen", "--setup"); if ($BindKeys) { $scArgs += "--auto-bind" }; if ($Hud) { $scArgs += "--hud" }
    $r = Run $python @scArgs
    $r.Out -split "`r?`n" | Where-Object { $_ } | ForEach-Object { if ($r.Code -eq 0 -and $_ -notlike "Im Spiel noch*") { Ok $_ } else { Warn $_ } }
}

# ---------------------------------------------------------------- 3b2. Karten-Kachel springt mit (bridge/mapfollow.py)
if ($MapFollow) {
    Step "Karten-Kachel springt mit (Bilderkennung)"
    $mapLib = Join-Path $root "tools\mapfollow"
    if (Test-Path (Join-Path $mapLib "cv2")) { Ok "OpenCV vorhanden: $mapLib" }
    else {
        $r = Run $python -m pip install --target $mapLib --no-cache-dir --disable-pip-version-check -q -r (Join-Path $root "requirements-karte.txt")
        if ($r.Code -ne 0) { Warn "OpenCV nicht installiert - die Karten-Kachel geht trotzdem, springt aber nicht mit" }
        else { Ok "OpenCV installiert: $mapLib" }
    }
}

# ---------------------------------------------------------------- 3b3. Quests genauer einlesen (bridge/reader.py)
if ($Reader) {
    Step "Quests genauer einlesen (RapidOCR)"
    $readLib = Join-Path $root "tools\reader"
    if (Test-Path (Join-Path $readLib "rapidocr")) { Ok "RapidOCR vorhanden: $readLib" }
    else {
        $r = Run $python -m pip install --target $readLib --no-cache-dir --disable-pip-version-check -q -r (Join-Path $root "requirements-lesen.txt")
        if ($r.Code -ne 0) { Warn "RapidOCR nicht installiert - Quests liest weiter die Texterkennung von Windows" }
        else { Ok "RapidOCR installiert: $readLib" }
    }
}

# ---------------------------------------------------------------- 3b4. Leserechte (auch bei -Update: repariert frühere Einrichtungen)
foreach ($lib in "mapfollow", "reader" | ForEach-Object { Join-Path $root "tools\$_" } | Where-Object { Test-Path -LiteralPath $_ }) {
    if (-not (Repair-LibRights $lib)) { Warn "Der Hub darf $lib nicht lesen - siehe docs\install.md, Fehlerbehebung" }
}

# ---------------------------------------------------------------- 3c. Headtracking (Tablet-Kamera)
# Eingerichtet = tools\headtrack\version.json. Der Hub liest das laufend; Knopf und Weiterleitung kommen, sobald sich
# der Launcher neu verbindet (dafür unten der Neustart).
$headMark = Join-Path $root "tools\headtrack\version.json"
$headBefore = Test-Path $headMark
if ($PSBoundParameters.ContainsKey("HeadTracking") -and -not $HeadTracking) {
    Step "Headtracking entfernen"
    $r = Run $python -m bridge.headtrack.setup --remove
    $r.Out -split "`r?`n" | Where-Object { $_ } | ForEach-Object { if ($r.Code -eq 0) { Ok $_ } else { Warn $_ } }
    # beendet den Launcher kurz, im Startbildschirm-Modus startet Android ihn sofort neu
    if ($r.Code -eq 0) { Get-AdbDevices | Where-Object { $_.Launcher -eq "ja" } | ForEach-Object {
        Run $adb -s $_.Seriennummer shell pm revoke app.tabletdeck.launcher android.permission.CAMERA | Out-Null } }
} elseif ($HeadTracking -or $headBefore) {
    Step "Headtracking (Tablet-Kamera)"
    $findOt = { (Run $python -c "import sys; from bridge.headtrack import find_opentrack; sys.exit(not find_opentrack())").Code -eq 0 }
    if (-not (& $findOt)) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Write-Host (Tr "   opentrack per winget (Windows fragt nach Administratorrechten) ...")
            Run winget install -e --id opentrack.opentrack --silent --accept-package-agreements --accept-source-agreements | Out-Null
        }
        if (& $findOt) { Ok "opentrack installiert" }
        else { Warn "opentrack nicht installiert - von https://github.com/opentrack/opentrack/releases laden, sonst geht Headtracking nicht" }
    } else { Ok "opentrack vorhanden" }
    if (-not $headBefore) { Write-Host (Tr "   Python-Pakete und Gesichtsmodell laden (400 MB, dauert einige Minuten) ...") }
    $r = Run $python -m bridge.headtrack.setup
    $r.Out -split "`r?`n" | Where-Object { $_ } | ForEach-Object { if ($r.Code -eq 0 -and $_ -notlike "Hinweis:*") { Ok $_ } else { Warn $_ } }
}
$headChanged = $headBefore -ne (Test-Path $headMark)

# ---------------------------------------------------------------- 4. Autostart + Bridge
Step "Bridge"
$hubOld = $false   # Update: läuft noch der alte Hub?
$bridgeRunning = { @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match '-m bridge( |$)').Count -gt 0 }
$r = Run $python -m bridge.portcheck $cfgPath
$pc = $null
if ($r.Code -eq 0) { try { $pc = ($r.Out.Trim() -split "`r?`n")[-1] | ConvertFrom-Json } catch { } }
if ($null -eq $pc) { Warn "Ports nicht geprüft: $($r.Out)" }
foreach ($p in @($pc.port, $pc.proxy | Where-Object { $_ })) {
    $by = if ($p[2]) { $p[2] } else { "?" }
    if ($p[1]) { Ok "Port $($p[0]) ist belegt oder gesperrt (Programm: $by), Tablet Deck nimmt $($p[1])" }
    else { Warn "Port $($p[0]) ist belegt oder gesperrt (Programm: $by), und kein freier gefunden - siehe docs\install.md, Fehlerbehebung" }
}
if ($pc.port -and $pc.port[1]) { Note "Nutzt du die Browser-Erweiterung zum Senden: in ihren Optionen Port $($pc.port[1]) eintragen." }
if ($pc.wlan) {
    $by = if ($pc.wlan[1]) { $pc.wlan[1] } else { "?" }
    Warn "WLAN-Port $($pc.wlan[0]) ist belegt oder gesperrt (Programm: $by), das Tablet geht nur per USB - siehe docs\install.md, Fehlerbehebung"
}
$portChanged = [bool](($pc.port -and $pc.port[1]) -or ($pc.proxy -and $pc.proxy[1]))   # läuft der Hub, startet er unten neu
if (-not $Update -and $portChanged -and -not (& $bridgeRunning)) {
    # nach Fehlstarts wartet der Wächter bis zu 5 min: beenden, der neue startet den Hub sofort
    Stop-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
    @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match '-m bridge\.supervise( |$)') |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
}
if (-not $SkipAutostart) {
    & (Join-Path $root "scripts\install-autostart.ps1") -Python $python | ForEach-Object { "   $_" }
    # Update: immer über Restart-Hub, auch ohne laufenden Hub - nach Abstürzen wartet sonst der alte Wächter weiter
    if ($Update) { $hubOld = -not (Restart-Hub $root $python) }
    elseif (-not (& $bridgeRunning)) { Start-ScheduledTask -TaskName "Tablet Deck Bridge" }
    elseif ($headChanged -or $sdChanged -or $portChanged) {
        # Aufgabe beenden/starten: Hub liest den neuen Stand (Headtracking, Zweitbildschirm, Ports), das Tablet verbindet sich neu (Kamera-Knopf)
        Stop-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
        @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match '-m bridge(\.supervise)?\s*$') |
            ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
        for ($i = 0; $i -lt 10 -and (& $bridgeRunning); $i++) { Start-Sleep 1 }
        Start-ScheduledTask -TaskName "Tablet Deck Bridge"
    }
} elseif ($Update) { $hubOld = -not (Restart-Hub $root $python) }
elseif (-not (& $bridgeRunning)) {
    Start-Process (Join-Path (Split-Path $python) "pythonw.exe") -ArgumentList "-m", "bridge.supervise" -WorkingDirectory $root
}
$secret = Join-Path $root "secret.key"
for ($i = 0; $i -lt 30 -and -not (Test-Path $secret); $i++) { Start-Sleep 1 }
if (-not (Test-Path $secret)) { throw (Tr "Bridge startet nicht (kein secret.key) - siehe bridge.log / supervise.log") }
Ok "läuft (Taskleisten-Symbol), Log: bridge.log"

# ---------------------------------------------------------------- 4b. Sensor-Helfer
if (-not $SkipSensors) {
    Step "Sensor-Helfer (PC-Werte mit Adminrechten)"
    # Token für Hub <-> Helfer: hier ohne Adminrechte anlegen - der Admin-Helfer liest es nur
    $r = Run $python -c "from pathlib import Path; from bridge.sensors.server import load_or_create_token; load_or_create_token(Path('secrets') / 'sensors.key')"
    if ($r.Code -ne 0) { throw (Tr "Token für den Sensor-Helfer nicht anlegbar: $($r.Out)") }
    # PawnIO: signierter Treiber für LibreHardwareMonitor (Kerntakte, CPU-Temperaturen, Mainboard-Sensoren)
    if (-not (Get-CimInstance Win32_SystemDriver -Filter "Name='PawnIO'" -ErrorAction SilentlyContinue)) {
        if (Get-Command winget -ErrorAction SilentlyContinue) {
            Write-Host (Tr "   PawnIO-Treiber per winget (Windows fragt nach Administratorrechten) ...")
            $r = Run winget install -e --id namazso.PawnIO --silent --accept-package-agreements --accept-source-agreements
            if ($r.Code -ne 0) { Warn "PawnIO nicht installiert - ohne ihn fehlen Kerntakte, CPU-Temperaturen und Mainboard-Werte" }
            else { Ok "PawnIO installiert" }
        } else { Warn "winget fehlt - PawnIO von https://pawnio.eu installieren" }
    } else { Ok "PawnIO-Treiber vorhanden" }
    if ((Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue) -and (Test-SensorCopy)) {
        Ok "Aufgabe 'Tablet Deck Sensors' eingerichtet, Kopie aktuell"
        if (-not (Get-SensorSources)) { Start-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue }
    } elseif (Test-UserPython $python) {
        # install-sensors.ps1 würde nach der UAC-Abfrage abbrechen: ein Python im Benutzerprofil kann jeder
        # Prozess des Nutzers ändern - mit Adminrechten gestartet wäre das eine Rechteausweitung
        Warn "Sensor-Helfer übersprungen: $python ist nur für diesen Benutzer installiert. Python für alle Benutzer: winget install -e --id Python.Python.3.13 --scope machine - dann install.ps1 erneut (oder -SkipSensors)"
    } elseif ($Update -and (Test-SensorEdited $root)) {
        # im Update nicht abbrechen: Das Tablet kommt noch
        Warn "Sensor-Helfer nicht aktualisiert (nicht eingecheckte Änderungen oder git status fehlgeschlagen): prüfen, dann install.ps1 -AllowLocalChanges"
    } else {
        # Was jetzt kopiert wird, läuft danach mit Adminrechten. Lokale (nicht eingecheckte) Änderungen an diesen
        # Dateien nur mit -AllowLocalChanges - so wird eine unbemerkte Änderung nicht per UAC zu Admin-Code.
        $srcPaths = "scripts/install-sensors.ps1", "scripts/sensors-run.py", "bridge/sensors"
        if ((Get-Command git -ErrorAction SilentlyContinue) -and (Run git -C $root rev-parse --git-dir).Code -eq 0) {
            $st = Run git -C $root status --porcelain -- @srcPaths
            if ($st.Code -ne 0) { throw (Tr "git status fehlgeschlagen: $($st.Out)") }
            $dirty = $st.Out
            $rev = (Run git -C $root log -1 --format="%h %s" -- @srcPaths).Out
            if ($rev) { Write-Host (Tr "   Quelle: $rev") }
            if ($dirty -and -not $AllowLocalChanges) {
                $dirty -split "`r?`n" | ForEach-Object { Warn "geändert: $_" }
                throw (Tr "Nicht eingecheckte Änderungen am Sensor-Helfer - prüfen, einchecken oder install.ps1 -AllowLocalChanges")
            }
        } else { Warn "kein git bzw. kein git-Repo - Stand der Quelle nicht prüfbar" }
        Write-Host (Tr "   Kopie nach $sensorsDest und geplante Aufgabe (Administratorrechte) ...")
        # immer Windows PowerShell: install-sensors.ps1 beschränkt PSModulePath auf deren Systemmodule
        $ps = Join-Path $env:windir "System32\WindowsPowerShell\v1.0\powershell.exe"
        $isc = Join-Path $root "scripts\install-sensors.ps1"
        try {
            Start-Process $ps -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass",
                "-File", "`"$isc`"", "-Python", "`"$python`"", "-Repo", "`"$($root.TrimEnd('\'))\.`"",
                "-User", "`"$env:USERDOMAIN\$env:USERNAME`""
        } catch { Warn "Administratorrechte abgelehnt - PC-Werte zeigen nur die Grundwerte" }
        $log = Join-Path $sensorsDest "logs\install.log"
        if (Test-Path $log) {
            Get-Content $log | Where-Object { $_ -match '^\s+(ok|!)|FEHLER' } | ForEach-Object { Write-Host (Tr $_) }
        }
    }
    $src = $null
    for ($i = 0; $i -lt 15 -and -not $src; $i++) { Start-Sleep 1; $src = Get-SensorSources }
    if ($src) {
        Ok ("Helfer antwortet: " + (($src.PSObject.Properties | ForEach-Object { "$($_.Name)=$($_.Value)" }) -join ", "))
    } elseif (Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue) {
        Warn "Helfer antwortet nicht - Log: $sensorsDest\logs\sensors.log"
    }
}

# ---------------------------------------------------------------- 5./6. Tablet
# Launcher-APK nach android\build\tablet-deck.apk: -Apk, bauen, schon geladene oder aus dem Release. $false, wenn keine da ist
$apkPath = Join-Path $root "android\build\tablet-deck.apk"   # setup-launcher.ps1 installiert genau diese Datei
function Update-LauncherApk {
    $apkDir = Join-Path $root "android\build"
    $canBuild = (Test-Path (Join-Path $root "tools\jdk")) -and (Test-Path (Join-Path $root "tools\android-sdk"))
    $ver = Get-LauncherVersion $root
    $verFile = "$apkPath.version"   # Version einer aus dem Release geladenen APK
    $haveVer = if (Test-Path -LiteralPath $verFile) { "$(Get-Content -LiteralPath $verFile -Raw)".Trim() } else { "" }
    if ($Apk) {
        if ($Apk -ne $apkPath) {
            New-Item -ItemType Directory -Force $apkDir | Out-Null
            Copy-Item -Force -LiteralPath $Apk -Destination $apkPath
            Remove-Item -LiteralPath $verFile -Force -ErrorAction SilentlyContinue
        }
        Ok "Launcher-APK: $Apk"
    } elseif ($canBuild) {
        $r = Run $python (Join-Path $root "android\build.py")
        if ($r.Code -ne 0) { throw (Tr "APK-Build fehlgeschlagen:`n$($r.Out)") }
        Ok "Launcher gebaut"
        Remove-Item -LiteralPath $verFile -Force -ErrorAction SilentlyContinue
    } elseif ((Test-Path -LiteralPath $apkPath) -and $ver -and $haveVer -eq $ver) {
        Ok "Launcher-APK $ver aus den Releases: android\build\tablet-deck.apk"
    } elseif (Get-ReleaseApk $root $apkPath) {
        Ok "Launcher-APK $ver aus den GitHub-Releases geladen (Prüfsumme ok, Zertifikat passt)"
    } elseif (Test-Path -LiteralPath $apkPath) {
        # z. B. aus dem Weitergabe-Zip oder offline: nehmen, aber sagen, dass die Version ungeprüft ist
        Warn "nehme vorhandene android\build\tablet-deck.apk (Version nicht geprüft, Projekt ist $ver)"
        $script:tabletOld = $true
    }
    if (Test-Path $apkPath) { return $true }
    Warn "keine Launcher-APK: tablet-deck.apk aus den Releases laden ($ReleasesUrl) und nach android\build\ legen oder angeben: install.ps1 -Apk <Pfad zur tablet-deck.apk>"
    $script:tabletOld = $true
    return $false
}

$tabletOld = $false   # Update: Launcher auf einem angesteckten Gerät womöglich nicht auf dem neuen Stand
if ($Update -and -not $SkipTablet) {
    Step "Tablet"
    # alle per USB angesteckten Geräte mit Launcher, jedes in seiner Betriebsart. Neue Geräte richtet install.bat ein
    $found = @(Get-AdbDevices | Where-Object { $_.Seriennummer -notmatch ':|_adb-tls|^adb-' })
    if ($Serial) { $found = @($found | Where-Object Seriennummer -eq $Serial) }
    $found | Where-Object Zustand -ne "device" | ForEach-Object {
        Warn "$($_.Seriennummer) antwortet nicht ($($_.Zustand)): Kabel neu stecken, Debugging-Frage am Tablet bestätigen, update.bat erneut starten"
        $tabletOld = $true
    }
    $found = @($found | Where-Object Launcher -eq "ja")
    if (-not $found) { Warn "Kein Tablet mit Tablet Deck per USB angesteckt. Ist die Launcher-App neu: Tablet anstecken, update.bat erneut starten" }
    elseif (Update-LauncherApk) {
        Note "Fragt das Tablet (z. B. Google Play Protect), ob die App installiert werden darf: am Tablet bestätigen"
        Note "('Trotzdem installieren' bzw. 'Ohne Scannen installieren') - sonst wartet die Installation."
        foreach ($d in $found) {
            $mode = Get-DeviceMode $python $d.Seriennummer
            if (-not $mode) { Warn "$($d.Modell): Betriebsart nicht lesbar, nicht aktualisiert - config.json und devices.json prüfen"; $tabletOld = $true; continue }
            $setupArgs = @{ Serial = $d.Seriennummer }; if ($mode -eq "companion") { $setupArgs.Companion = $true }
            try {
                & (Join-Path $root "tablet\setup-launcher.ps1") @setupArgs | ForEach-Object { "   $_" }
                Ok "Launcher aktualisiert ($($d.Seriennummer) $($d.Modell))"
            } catch { Warn "$($d.Modell) nicht aktualisiert: $($_.Exception.Message)"; $tabletOld = $true }
        }
    }
}
if (-not $Update -and -not $SkipTablet) {
    Step "Tablet"
    # Zielgerät: -Serial, bei mehreren angesteckten Auswahl per Nummer, sonst das eine
    $all = @(Get-AdbDevices)
    $target = $null
    if ($Serial) {
        $target = $all | Where-Object { $_.Seriennummer -eq $Serial } | Select-Object -First 1
        if (-not $target) { Warn "Gerät $Serial nicht angesteckt. Angesteckt:"; Show-AdbDevices $all }
    } elseif ($all.Count -gt 1) {
        Write-Host (Tr "   Mehrere Android-Geräte angesteckt:")
        Show-AdbDevices $all
        $pick = ""
        try { $pick = Read-Host (Tr "   Welches einrichten? Nummer (Enter = keins)") } catch { }
        $n = 0
        if ([int]::TryParse("$pick".Trim(), [ref]$n) -and $n -ge 1 -and $n -le $all.Count) { $target = $all[$n - 1] }
        else { Warn "kein Gerät gewählt - später: .\install.ps1 -Serial <Seriennummer>" }
    } else { $target = $all | Select-Object -First 1 }
    $companionDone = $false
    $lightDone = $false
    if ($target -and $target.Seriennummer -match ':|_adb-tls|^adb-') {
        # adb über WLAN (IP:Port): keine feste Kennung fürs Gerät - der Hub koppelt nur per USB
        Warn "$($target.Seriennummer) ist per WLAN-adb verbunden - Gerät per USB anstecken und erneut ausführen"
        $target = $null
    }
    # Erstes Gerät überhaupt: nur eins angesteckt, kein -Serial, Hub kennt noch keins (devices.json fehlt)
    $soleFirst = $all.Count -eq 1 -and -not $callerSerial -and $firstDevice
    $dev = if ($target) { "$($target.Seriennummer)`t$($target.Zustand)" } else { $null }
    $adbSel = if ($target) { @("-s", $target.Seriennummer) } else { @() }
    if (($Serial -and -not $target) -or ($all -and -not $target)) {
        # schon gemeldet (nicht angesteckt bzw. keins gewählt)
    } elseif ($dev -match "offline") {
        Warn "Tablet 'offline' - Kabel neu stecken, dann install.ps1 erneut ausführen"
    } elseif (-not $dev) {
        Warn "kein Tablet per USB gefunden - Tablet vorbereiten (docs\tablet-setup.md), anstecken, install.ps1 erneut ausführen"
    } elseif ($dev -match "unauthorized") {
        Warn "USB-Debugging am Tablet erlauben (Dialog am Tablet bestätigen), dann install.ps1 erneut ausführen"
    } else {
        if (Update-LauncherApk) {
            # Hashtable: ein Array würde "-Companion" als Wert statt als Schalter übergeben (PS 5.1)
            $setupArgs = @{ Serial = $target.Seriennummer }; if ($Companion) { $setupArgs.Companion = $true }
            Note "Fragt das Tablet (z. B. Google Play Protect), ob die App installiert werden darf: am Tablet bestätigen"
            Note "('Trotzdem installieren' bzw. 'Ohne Scannen installieren') - sonst wartet die Installation."
            $logFile = Join-Path $root "bridge.log"
            $logStart = if (Test-Path $logFile) { (Get-Item $logFile).Length } else { 0 }
            & (Join-Path $root "tablet\setup-launcher.ps1") @setupArgs | ForEach-Object { "   $_" }
            Ok "Launcher eingerichtet und gekoppelt ($($target.Seriennummer) $($target.Modell))"
            # Begleit-Modus immer für dieses Gerät (tablet_modes); beim allerersten Gerät zusätzlich für alle
            # (tablet_mode, wie bisher). Andere Geräte bleiben unverändert.
            if ($Companion) {
                $companionDone = $true
                $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath "device" $target.Seriennummer "companion"
                if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
                if ($soleFirst) {
                    $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath "companion"
                    if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
                    Ok "Begleit-Modus (erstes Gerät: auch Standard für weitere)"
                } else {
                    Ok "Begleit-Modus nur für $($target.Seriennummer) (tablet_modes in config.json)"
                    Warn "Bridge neu starten (geplante Aufgabe 'Tablet Deck Bridge' beenden und starten), Gerät angesteckt lassen"
                }
            }
        }
        if ($Light) {
            # Die Bridge liest config.json nur beim Start und schreibt devices.json selbst: erst beenden, dann
            # eintragen (config.json tablet_lights und - falls das Gerät schon bekannt ist - devices.json, das Vorrang
            # hat), dann neu starten. Aufgabe beenden/starten setzt auch die Pause des Wächters zurück.
            $task = Get-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
            if ($task) { Stop-ScheduledTask -TaskName "Tablet Deck Bridge" }
            # erst den Wächter (startet die Bridge sonst neu), dann die Bridge
            foreach ($pat in '-m bridge\.supervise( |$)', '-m bridge( |$)') {
                Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match $pat |
                    ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
            }
            for ($i = 0; $i -lt 10 -and (& $bridgeRunning); $i++) { Start-Sleep 1 }
            $r = Run $python (Join-Path $root "scripts\set_config.py") $cfgPath "device" $target.Seriennummer "light" "on"
            if ($logFile -and (Test-Path $logFile)) { $logStart = (Get-Item $logFile).Length }   # nur Meldungen danach
            if ($task) { Start-ScheduledTask -TaskName "Tablet Deck Bridge" }
            else { Start-Process (Join-Path (Split-Path $python) "pythonw.exe") -ArgumentList "-m", "bridge.supervise" -WorkingDirectory $root }
            if ($r.Code -ne 0) { throw (Tr "config.json nicht änderbar: $($r.Out)") }
            $lightDone = $true
            # warten, bis der Hub wieder antwortet (der Smoke-Test folgt)
            $up = $false
            for ($i = 0; $i -lt 30 -and -not $up; $i++) {
                if ((Run $python -c "import sys; from bridge.supervise import bridge_answers as a; sys.exit(not a())").Code -eq 0) { $up = $true } else { Start-Sleep 1 }
            }
            if ($up) { Ok "Light-Modus für $($target.Seriennummer) eingeschaltet, Bridge neu gestartet" }
            else { Warn "Light-Modus eingetragen, aber die Bridge antwortet nach 30 s nicht - siehe bridge.log / supervise.log" }
        }
        if (-not $SkipSpacedesk) {
            $has = (Run $adb @adbSel shell pm list packages ph.spacedesk.beta).Out
            if ($has -notmatch "ph.spacedesk.beta") { Warn "spacedesk-App fehlt auf dem Tablet - siehe docs\install.md (Abschnitt spacedesk)" }
            else {
                # nach -RemoveSpacedesk deaktiviert
                if ((Run $adb @adbSel shell pm list packages -d ph.spacedesk.beta).Out -match "ph.spacedesk.beta") {
                    Run $adb @adbSel shell pm enable --user 0 ph.spacedesk.beta | Out-Null
                }
                Ok "spacedesk-App vorhanden"
            }
        } elseif ($sdRemove -and (Run $adb @adbSel shell pm list packages -e ph.spacedesk.beta).Out -match "ph.spacedesk.beta") {
            $r = Run $adb @adbSel shell pm disable-user --user 0 ph.spacedesk.beta
            if ($r.Out -match "disabled") { Ok "spacedesk-App am Tablet deaktiviert (wieder an: install.ps1 -Spacedesk)" }
            else { Warn "spacedesk-App am Tablet nicht deaktiviert - in den Android-Einstellungen unter Apps abschalten" }
        }
        if ($Modules -and $Companion) {
            Warn "-Modules im Begleit-Modus übersprungen: Die Magisk-Module (hardening, chargectl) brauchen Root."
        } elseif ($Modules) {
            foreach ($m in "chargectl", "hardening") {
                & (Join-Path $root "tablet\install-module.ps1") (Join-Path $root "tablet\$m\module") -Serial $target.Seriennummer | ForEach-Object { "   $_" }
            }
            Write-Host (Tr "   Tablet startet neu (Module werden aktiv) ...")
            Run $adb @adbSel reboot | Out-Null
        }
    }
}

if ($Light -and $SkipTablet) {
    Warn "-Light braucht das Gerät (ohne -SkipTablet ausführen) - oder im Editor unter Einstellungen → Geräte einschalten"
} elseif ($Light -and -not $lightDone) {
    Warn "-Light nicht eingetragen (kein Gerät eingerichtet) - Tablet anstecken und install.ps1 -Light erneut ausführen, oder im Editor unter Einstellungen → Geräte einschalten"
}
if ($Companion -and -not $SkipTablet -and -not $companionDone) {
    Warn "-Companion nicht eingetragen (kein Gerät eingerichtet) - nach Behebung install.ps1 -Companion erneut ausführen"
}

# ---------------------------------------------------------------- 6b. Verbindungstest (geführt)
if ($Interactive -and $target -and $null -eq $logStart -and -not $SkipTablet) {
    Warn "Verbindungstest übersprungen (Launcher nicht eingerichtet, siehe oben)"
}
if ($Interactive -and $target -and $null -ne $logStart -and -not $SkipTablet) {
    Step "Verbindung Tablet <-> PC"
    Note "Warte, bis sich die App am Tablet beim Hub meldet (bis 60 s) ..."
    Run $adb -s $target.Seriennummer shell monkey -p app.tabletdeck.launcher -c android.intent.category.LAUNCHER 1 | Out-Null
    $linked = $false
    for ($i = 0; $i -lt 60 -and -not $linked; $i++) {
        try {
            $fs = [IO.File]::Open($logFile, "Open", "Read", "ReadWrite")
            try {
                if ($fs.Length -lt $logStart) { $logStart = 0 }   # Log wurde zwischendurch gedreht
                [void]$fs.Seek($logStart, "Begin")
                $new = (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd()
            } finally { $fs.Dispose() }
            if ($new -match 'Launcher verbunden') { $linked = $true }
        } catch { }
        if (-not $linked) { Start-Sleep 1 }
    }
    if ($linked) { Ok "Tablet ist mit dem PC verbunden" }
    else {
        Warn "Das Tablet hat sich (noch) nicht gemeldet."
        Note "Tablet entsperren und die App 'Tablet Deck' öffnen. Kommt keine Verbindung: Kabel neu stecken, dann"
        Note "install.bat erneut starten. Details stehen in bridge.log."
    }
}

# ---------------------------------------------------------------- 7. Test
Step "Smoke-Test"
Start-Sleep 2
$r = Run $python (Join-Path $root "tests\smoke_bridge.py")
$r.Out -split "`r?`n" | ForEach-Object { "   $_" }
if ($r.Code -ne 0) { Warn "Smoke-Test meldet Fehler (siehe oben)" } else { Ok "alles grün" }
if ($Update) {
    $now = Get-LauncherVersion $root
    if ($hubOld) { Warn "Es läuft noch der alte Hub (siehe oben)" }
    if ($tabletOld) { Warn "Die Launcher-App ist nicht auf allen angesteckten Tablets sicher aktuell (siehe oben)" }
    if ($UpdateFrom -eq $now) { Write-Host (Tr "`nFertig. Version $now") -ForegroundColor Cyan }
    else { Write-Host (Tr "`nFertig. Version $UpdateFrom -> $now, was neu ist: CHANGELOG.md") -ForegroundColor Cyan }
    exit $(if ($hubOld -or $tabletOld -or $r.Code -ne 0) { 1 } else { 0 })
}
Write-Host (Tr "`nFertig. Panel-Editor: Taskleisten-Symbol -> 'Panel-Editor öffnen'.") -ForegroundColor Cyan
if ($Interactive) {
    Note "Der Hub startet ab jetzt mit Windows (Taskleisten-Symbol). Am Tablet die App 'Tablet Deck' öffnen."
    Note "Spiele, Karten und Panels pflegt der Editor; Light-Modus: Editor → Einstellungen → Geräte."
    Note "Prüfen, ob alles läuft: install.bat erneut starten oder .\install.ps1 -Check."
}
