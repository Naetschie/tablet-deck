# Tablet Deck von diesem PC entfernen (deinstallieren.bat): beendet alles, was läuft, und entfernt, was außerhalb dieses Ordners
# liegt (Autostart, Sensor-Helfer unter %ProgramFiles%, Profil in opentrack). Den Ordner selbst löscht danach der Nutzer: Darin
# liegen eigene Panels, Kisten und Notizen. Programme wie Python oder spacedesk bleiben, am Ende steht, wie sie weggehen.
#   -Check   nur zeigen, was läuft und eingerichtet ist, nichts ändern
#   -Yes     ohne Rückfrage
param([switch]$Check, [switch]$Yes, [ValidateSet("de", "en")][string]$Language)
$ErrorActionPreference = "Stop"
$root = (Split-Path -Parent $PSScriptRoot).TrimEnd('\')
foreach ($f in "lang", "install-helpers", "update-helpers") { . (Join-Path $PSScriptRoot "$f.ps1") }
if ($Language) { Set-DeckLanguage $Language }
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch { }
$env:PYTHONIOENCODING = "utf-8"   # wie in install.ps1

function Step($t) { Write-Host "`n== $(Tr $t)" -ForegroundColor Cyan }
function Ok($t)   { Write-Host "   ok: $(Tr $t)" -ForegroundColor Green }
function Warn($t) { Write-Host "   !  $(Tr $t)" -ForegroundColor Yellow }
function Note($t) { Write-Host "   $(Tr $t)" -ForegroundColor Gray }

# Programme aus tools\ (adb, StarBreaker, Headtracking), Lesehelfer und das eigene Browserfenster. Nie über den bloßen Ordnernamen
# in der Befehlszeile suchen: Das träfe auch den Editor, in dem jemand bridge.log offen hat.
function Get-FolderProcess($dir, $list = (Get-CimInstance Win32_Process)) {
    $in = [regex]::Escape($dir.TrimEnd('\') + '\')
    @($list | Where-Object {
        $_.ExecutablePath -match "^${in}tools\\" -or
        ($_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match "[ `"]${in}bridge\\readworker\.py") -or
        ($_.Name -match '^(msedge|chrome)\.exe$' -and $_.CommandLine -match "--user-data-dir=`"?${in}fenster\\") })
}

# Prozesse, deren Arbeitsordner in diesem Ordner liegt. "-m bridge" allein sagt nicht, aus welchem Ordner ein Hub läuft.
function Get-WorkingProcess($python, $dir) {
    if (-not $python) { return @() }
    $r = Invoke-Native $python -c @"
import os, sys, psutil
d = os.path.normcase(os.path.realpath(sys.argv[1]))
for p in psutil.process_iter():
    try:
        c = os.path.normcase(os.path.realpath(p.cwd()))
    except (psutil.Error, OSError):
        continue
    if p.pid != os.getpid() and (c == d or c.startswith(d + os.sep)):
        print(p.pid)
"@ $dir
    if ($r.Code -ne 0) { return @() }
    $ids = @($r.Out -split "`r?`n" | Where-Object { $_ -match '^\d+$' })
    @(Get-CimInstance Win32_Process | Where-Object { $ids -contains "$($_.ProcessId)" -and $_.ProcessId -ne $PID })
}
function Get-OwnHub($pattern) { @(Get-WorkingProcess $python $root | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match $pattern }) }

[Environment]::CurrentDirectory = $env:SystemRoot   # sonst hielte dieses Skript den Ordner selbst fest
$hubTask = Get-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
$sensorTask = Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue
$hubDir = if ($hubTask) { "$($hubTask.Actions[0].WorkingDirectory)".TrimEnd('\') } else { $root }
$hubMine = $hubDir -eq $root
$sensorsDest = Join-Path $env:ProgramFiles "TabletDeck\sensors"
$sensorsMine = if ($sensorTask) { "$($sensorTask.Actions[0].Arguments)".TrimEnd('"', '\', '.').EndsWith("--data `"$root", [StringComparison]::OrdinalIgnoreCase) }
    else { [bool]$hubTask -and $hubMine -and (Test-Path -LiteralPath $sensorsDest) }
# Zuerst das Python, mit dem der Hub läuft: Ein später installiertes kennt psutil vielleicht nicht
# (ohne Split-Path und Join-Path: Die brechen ab, wenn es das Laufwerk nicht mehr gibt)
$taskPython = if ($hubMine -and $hubTask) { "$($hubTask.Actions[0].Execute)".Trim('"') -replace 'pythonw\.exe$', 'python.exe' }
$python = @($taskPython, (Find-Python)) |
    Where-Object { $_ -and (Get-Command $_ -ErrorAction SilentlyContinue) -and (Invoke-Native $_ -c "import psutil").Code -eq 0 } | Select-Object -First 1
$any = '-m bridge(\.\w+)?( |$)'; $watch = '-m bridge\.supervise( |$)'

Step "Was auf diesem PC läuft"
if (-not $hubMine) { Warn "Der Hub läuft aus einem anderen Ordner und bleibt unberührt: $hubDir" }
$own = @(Get-OwnHub $any)
$running = $own + @(Get-FolderProcess $root) | Sort-Object ProcessId -Unique
if ($hubMine -and $hubTask) { Note "Autostart: Aufgabe 'Tablet Deck Bridge'" }
if ($sensorsMine) { Note "Sensor-Helfer: $sensorsDest (Administratorrechte)" }
$running | Group-Object Name | ForEach-Object { Note "$($_.Count) x $($_.Name)" }
if (-not $python) { Warn "Nicht zu erkennen, ob hier noch ein Hub läuft (Python oder psutil fehlt): bitte vorher über das Taskleisten-Symbol beenden" }
elseif (-not $running -and -not $sensorsMine -and -not ($hubMine -and $hubTask)) { Ok "nichts mehr" }
if ($Check) { exit 0 }
if ($own -and -not ($own | Where-Object CommandLine -match $watch)) {   # hart beendet könnte eine Taste hängen bleiben
    Warn "Der Hub wurde von Hand gestartet (start.bat): bitte über das Taskleisten-Symbol beenden, dann deinstallieren.bat erneut starten"
    exit 1
}

if (-not $Yes) {
    Write-Host ""
    Note "Das beendet Tablet Deck und entfernt Autostart und Sensor-Helfer. Deine Panels, Kisten und Notizen bleiben in diesem Ordner."
    $key = if ($script:DeckLang -eq "de") { "j" } else { "y" }
    $a = try { Read-Host "   $(Tr 'Tablet Deck von diesem PC entfernen?') [$key/N]" } catch { "" }
    if ("$a" -notmatch '^\s*[jy]') { Note "Nichts geändert."; exit 1 }
}
$left = if ($python) { 0 } else { 1 }

if ($own -or ($hubMine -and $hubTask)) {
    Step "Hub und Autostart"
    if ($own) {   # geordnet: lässt gehaltene Tasten los und sichert eine angefangene Notiz, wie in Restart-Hub
        Push-Location -LiteralPath $root
        $r = Invoke-Native $python -c "import sys; from bridge import restart as r; sys.exit(4 if r.ask() and r.swapped() and r._open(r._k32(), r.NAME) else 0)"
        Pop-Location
        if ($r.Code -eq 4) { Warn "Der Hub ist gerade beschäftigt (läuft eine KI-Anfrage?). Danach deinstallieren.bat erneut starten"; exit 1 }
    }
    if ($hubMine -and $hubTask) {
        Stop-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue
        try { & (Join-Path $PSScriptRoot "install-autostart.ps1") -Remove | ForEach-Object { "   $_" } }
        catch { Warn "Autostart nicht entfernt (PowerShell als Administrator): Unregister-ScheduledTask 'Tablet Deck Bridge'"; $left++ }
    }
    foreach ($pat in $watch, $any) {   # erst der Wächter, er startet den Hub sonst neu
        Get-OwnHub $pat | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
    Ok "beendet"
}

if ($python -and (Test-Path -LiteralPath (Join-Path $root "tools\headtrack\version.json"))) {
    Step "Headtracking entfernen"
    Push-Location -LiteralPath $root
    $r = Invoke-Native $python -m bridge.headtrack.setup --remove
    Pop-Location
    $r.Out -split "`r?`n" | Where-Object { $_ } | ForEach-Object { if ($r.Code -eq 0) { Ok $_ } else { Warn $_ } }
    if ($r.Code -ne 0) { $left++ }
}

if ($sensorsMine) {
    Step "Sensor-Helfer"
    Write-Host (Tr "   Aufgabe und $sensorsDest entfernen (Administratorrechte) ...")
    $ps = Join-Path $env:windir "System32\WindowsPowerShell\v1.0\powershell.exe"
    try {
        Start-Process $ps -Verb RunAs -Wait -WindowStyle Hidden -ArgumentList "-NoProfile", "-ExecutionPolicy", "Bypass",
            "-File", "`"$(Join-Path $PSScriptRoot 'install-sensors.ps1')`"", "-Remove"
    } catch { }   # abgelehnt: die Prüfung sagt es
    if ((Test-Path -LiteralPath $sensorsDest) -or (Get-ScheduledTask -TaskName "Tablet Deck Sensors" -ErrorAction SilentlyContinue)) {
        Warn "Sensor-Helfer nicht entfernt - deinstallieren.bat erneut starten und die Administratorrechte bestätigen"; $left++
    } else { Ok "entfernt" }
}

Step "Programme aus diesem Ordner"
for ($i = 0; $i -lt 10 -and ($p = Get-FolderProcess $root); $i++) {
    $p | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Milliseconds 500
}
if ($p = Get-FolderProcess $root) { Warn "läuft noch: $(@($p | ForEach-Object Name | Sort-Object -Unique) -join ', ')"; $left++ } else { Ok "beendet" }

# Mit Adminrechten eingerichtet: Diese Ordner ließen sich ohne Adminrechte auch nicht löschen
foreach ($lib in "mapfollow", "reader" | ForEach-Object { Join-Path $root "tools\$_" } | Where-Object { Test-Path -LiteralPath $_ }) {
    if (-not (Repair-LibRights $lib)) { Warn "$lib ist gesperrt und lässt sich nur mit Administratorrechten löschen"; $left++ }
}

$hold = @(Get-WorkingProcess $python $root) + @(Get-CimInstance Win32_Process | Where-Object { $_.Name -eq "adb.exe" -and -not $_.ExecutablePath -and $_.ThreadCount -ne 0 })
if ($hold) {   # von einer Kachel oder in diesem Ordner gestartet; adb ohne lesbaren Pfad läuft mit Administratorrechten,
    # ohne Threads ist es schon beendet
    Warn "Das hält den Ordner vielleicht noch fest: $(@($hold | ForEach-Object Name | Sort-Object -Unique) -join ', ')"
    Note "Lässt er sich nicht löschen: diese Programme schließen oder den PC neu starten."
}

Step "Was noch bleibt"
Note "Das hier brauchen vielleicht auch andere Programme, deshalb bleibt es:"
Note "Python und seine Pakete"
$ids = @()
if (Get-Service spacedeskService -ErrorAction SilentlyContinue) { $ids += "Datronicsoft.SpacedeskDriver.Server" }
if (Get-CimInstance Win32_SystemDriver -Filter "Name='PawnIO'" -ErrorAction SilentlyContinue) { $ids += "namazso.PawnIO" }
if (@(${env:ProgramFiles(x86)}, $env:ProgramFiles) | Where-Object { $_ -and (Test-Path (Join-Path $_ "opentrack\opentrack.exe")) }) { $ids += "opentrack.opentrack" }
$ids | ForEach-Object { Note "winget uninstall $_" }
if (Get-NetFirewallRule -DisplayName "Tablet Deck (WLAN)" -ErrorAction SilentlyContinue) {
    Note "Firewall-Regel (PowerShell als Administrator): Remove-NetFirewallRule -DisplayName 'Tablet Deck (WLAN)'"
}
Note "Am Tablet: Einstellungen, Apps, Tablet Deck, Deinstallieren"
Write-Host ""
if ($left) { Write-Host (Tr "$left Punkt(e) offen.") -ForegroundColor Yellow; exit 1 }
Write-Host (Tr "Fertig. Jetzt dieses Fenster schließen und den Ordner löschen: $root") -ForegroundColor Green
Note "Eigene Panels vorher sichern: Ordner profiles"
exit 0
