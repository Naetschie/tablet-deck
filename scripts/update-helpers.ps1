# Hilfsfunktionen für install.ps1 -Update (update.bat): neuen Stand holen, Hub neu starten. Per Dot-Sourcing nach
# install-helpers.ps1 und lang.ps1 geladen. Ok, Warn und Note kommen aus install.ps1.

# Git-Klon: nur vorspulen. git selbst bricht ab, bevor es eine lokal geänderte Datei überschreiben müsste; dann ist
# nichts verändert. Autostash aus, sonst könnten eigene Änderungen im Stash verschwinden.
function Update-FromGit($root) {
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
        throw (Tr "Der Ordner ist ein Git-Klon, aber git fehlt. Installieren: winget install -e --id Git.Git - dann update.bat erneut starten")
    }
    $env:GIT_TERMINAL_PROMPT = "0"   # nie auf eine Anmeldung warten
    $up = Invoke-Native git -C $root rev-parse --abbrev-ref --symbolic-full-name "@{u}"
    if ($up.Code -ne 0) { throw (Tr "Der aktuelle Git-Zweig hat keine Quelle zum Aktualisieren: $($up.Out)") }
    $r = Invoke-Native git -C $root fetch
    if ($r.Code -ne 0) { throw (Tr "Neuer Stand nicht abrufbar: $($r.Out)") }
    $n = Invoke-Native git -C $root rev-list --count "HEAD..@{u}"
    if ($n.Code -ne 0) { throw (Tr "Neuer Stand nicht abrufbar: $($n.Out)") }
    if ($n.Out -eq "0") { Ok "Projektordner ist schon aktuell"; return }
    $r = Invoke-Native git -C $root -c merge.autostash=false merge --ff-only --no-overwrite-ignore "@{u}"
    if ($r.Code -ne 0) { throw (Tr "Update abgebrochen, nichts geändert - eigene Änderungen sind im Weg:`n$($r.Out)") }
    Ok "Projektordner aktualisiert ($($n.Out) Commits)"
}

# Ordner ohne Git (entpacktes Zip): neuestes Release von GitHub, wenn es neuer ist als der Stand hier.
function Update-FromRelease($root) {
    $ProgressPreference = "SilentlyContinue"   # PS 5.1: Fortschrittsbalken bremst Downloads stark
    try {
        $rel = Invoke-RestMethod "https://api.github.com/repos/$ReleaseRepo/releases/latest" `
            -Headers @{ "User-Agent" = "tablet-deck-install" } -TimeoutSec 20
    } catch { throw (Tr "Neuer Stand nicht abrufbar: $($_.Exception.Message)") }
    if ("$($rel.tag_name)" -notmatch '^v(\d+(\.\d+){1,3})$') { throw (Tr "Neuer Stand nicht abrufbar: $($rel.tag_name)") }
    $ver = $Matches[1]
    $have = Get-LauncherVersion $root
    if ($have -and [version]$ver -le [version]$have) { Ok "Projektordner ist schon aktuell"; return }
    $work = Join-Path $root "tools\update"
    $new = Join-Path $work "neu"
    if (Test-Path -LiteralPath $new) { Remove-Item -LiteralPath $new -Recurse -Force }
    New-Item -ItemType Directory -Force $new | Out-Null
    try {
        Write-Host (Tr "   lade Version $ver von GitHub ...")
        try { $src = Get-ReleaseTree $ver (Join-Path $new "neu") }
        catch { throw (Tr "Neuer Stand nicht abrufbar: $($_.Exception.Message)") }
        if (-not $src -or (Get-LauncherVersion $src) -ne $ver -or -not (Test-Path -LiteralPath (Join-Path $src "install.ps1")) -or
            -not (Test-Path -LiteralPath (Join-Path $src "bridge\__main__.py"))) {
            throw (Tr "Das geladene Paket ist unvollständig - nichts geändert")
        }
        # Einstellungsdateien, die zum Paket gehören: Nur der Vergleich mit dem alten Paket zeigt, ob der Nutzer sie geändert hat
        $was = $null
        if ($have -and (Get-ChildItem -LiteralPath $src -Recurse -File | Where-Object {
            $rel = $_.FullName.Substring($src.Length + 1)
            (Test-UserEditable $rel) -and -not (Test-SameFile $_.FullName (Join-Path $root $rel)) })) {
            try { $was = Get-ReleaseTree $have (Join-Path $new "alt") }
            catch {
                # Kein Release zu diesem Stand (404): im Zweifel gelten sie als geändert. Sonst (Netz weg) hier aufhören, der
                # nächste Lauf holt es nach - danach fehlte der Vergleich und sie blieben für immer alt.
                if ("$($_.Exception.Response.StatusCode)" -ne "NotFound") { throw (Tr "Neuer Stand nicht abrufbar: $($_.Exception.Message)") }
            }
        }
        $old = Join-Path $work "vorher"
        $n = Copy-UpdateFiles $src $root $old $was
        Ok "Projektordner aktualisiert ($n Dateien, ersetzte liegen in $old)"
    } finally {
        Remove-Item -LiteralPath $new -Recurse -Force -ErrorAction SilentlyContinue
    }
}

# Quelltext eines Releases nach $dir laden und entpacken. Liefert den Ordner darin, $null bei unerwartetem Aufbau
function Get-ReleaseTree($ver, $dir) {
    $ProgressPreference = "SilentlyContinue"
    New-Item -ItemType Directory -Force $dir | Out-Null
    $zip = Join-Path $dir "paket.zip"
    Invoke-WebRequest "https://github.com/$ReleaseRepo/archive/refs/tags/v$ver.zip" -OutFile $zip -UseBasicParsing -TimeoutSec 300
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory($zip, (Join-Path $dir "zip"))
    $sub = @(Get-ChildItem -LiteralPath (Join-Path $dir "zip") -Directory)
    if ($sub.Count -eq 1) { return $sub[0].FullName }
    return $null
}

function Test-SameFile($a, $b) {
    (Test-Path -LiteralPath $a) -and (Test-Path -LiteralPath $b) -and
        (Get-FileHash -LiteralPath $a).Hash -eq (Get-FileHash -LiteralPath $b).Hash
}

# Dateien aus dem Paket, die der Nutzer laut Anleitung von Hand ändern darf (Kartentaste, Speicherorte, Spiele ...)
function Test-UserEditable($rel) {
    $rel -in "games.json", "mapfollow.json", "spielstaende.json" -or $rel -like 'dashboards\*.json'
}

# Neue und geänderte Dateien aus $src nach $root, ersetzte vorher nach $backup (nur das letzte Update bleibt liegen).
# profiles\ bleibt, wie es ist: Dort liegen die Panels des Nutzers, und die Beispiele darin kann er geändert oder
# gelöscht haben. Test-UserEditable: nur ersetzt, wenn die Datei noch so ist wie im alten Paket ($was), sonst liegt die
# neue Fassung daneben in "nicht-uebernommen". Alles andere Eigene (config.json, Schlüssel, maps.json ...) steht nicht
# im Paket. Liefert die Anzahl.
function Copy-UpdateFiles($src, $root, $backup, $was) {
    $src = (Get-Item -LiteralPath $src).FullName.TrimEnd('\')
    $aside = Join-Path (Split-Path $backup) "nicht-uebernommen"
    foreach ($d in $backup, $aside) { if (Test-Path -LiteralPath $d) { Remove-Item -LiteralPath $d -Recurse -Force } }
    $todo = @(foreach ($file in Get-ChildItem -LiteralPath $src -Recurse -File -Force) {
        $rel = $file.FullName.Substring($src.Length + 1)
        $dst = Join-Path $root $rel
        if ($rel -like 'profiles\*' -or (Test-SameFile $file.FullName $dst)) { continue }
        $there = Test-Path -LiteralPath $dst
        if ($there -and (Test-UserEditable $rel) -and -not ($was -and (Test-SameFile $dst (Join-Path $was $rel)))) {
            New-Item -ItemType Directory -Force (Split-Path (Join-Path $aside $rel)) | Out-Null
            Copy-Item -LiteralPath $file.FullName -Destination (Join-Path $aside $rel) -Force
            Warn "$rel hast du geändert, sie bleibt. Die neue Fassung liegt in $aside"
            continue
        }
        [pscustomobject]@{ From = $file.FullName; To = $dst; Old = $(if ($there) { Join-Path $backup $rel }) }
    })
    # Das Manifest trägt die Version und kommt zuletzt: Bricht das Kopieren ab (Fenster zu, PC aus), holt es der nächste Lauf nach
    $last = Join-Path $root "android\AndroidManifest.xml"
    $todo = @($todo | Where-Object To -ne $last) + @($todo | Where-Object To -eq $last)
    foreach ($f in $todo | Where-Object Old) {
        New-Item -ItemType Directory -Force (Split-Path $f.Old) | Out-Null
        Copy-Item -LiteralPath $f.To -Destination $f.Old -Force -ErrorAction Stop
    }
    $done = @()
    try {
        foreach ($f in $todo) {
            $done += $f
            New-Item -ItemType Directory -Force (Split-Path $f.To) | Out-Null
            Copy-Item -LiteralPath $f.From -Destination $f.To -Force -ErrorAction Stop
            (Get-Item -LiteralPath $f.To -Force).LastWriteTime = Get-Date   # sonst gilt das alte Datum aus dem Zip
        }
    } catch {
        # halb kopiert liefe der Hub mit gemischten Ständen: alles zurück
        $why = $_.Exception.Message
        $bad = @(foreach ($f in $done) {
            try {
                if (-not $f.Old) { if (Test-Path -LiteralPath $f.To) { Remove-Item -LiteralPath $f.To -Force -ErrorAction Stop } }
                elseif (-not (Test-SameFile $f.Old $f.To)) { Copy-Item -LiteralPath $f.Old -Destination $f.To -Force -ErrorAction Stop }
            } catch { $f.To }
        })
        if ($bad) { throw (Tr "Update abgebrochen: $why`nNicht zurückgeholt, bitte aus $backup kopieren: $($bad -join ', ')") }
        throw (Tr "Update abgebrochen, alter Stand wiederhergestellt: $why")
    }
    return $todo.Count
}

# Vor dem Verteilen: Hängt ein Tablet mit Launcher am USB? Sonst fragen, bis eins da ist. Die App lässt sich nur per USB
# installieren, auch wenn das Tablet sonst im WLAN läuft. Liefert $false für "ohne Tablet weiter" (auch ohne Konsole).
function Wait-UpdateTablet($serial) {
    while ($true) {
        $all = @(Get-AdbDevices | Where-Object { $_.Seriennummer -notmatch ':|_adb-tls|^adb-' -and (-not $serial -or $_.Seriennummer -eq $serial) })
        $ready = @($all | Where-Object Launcher -eq "ja")
        if ($ready) { Ok "$(@($ready | ForEach-Object { $_.Modell }) -join ', ')"; return $true }
        if ($all | Where-Object Zustand -eq "unauthorized") {
            Warn "Das Tablet fragt nach der Erlaubnis für diesen PC."
            Note "Am Tablet erscheint 'USB-Debugging zulassen?': Haken bei 'Von diesem Computer immer zulassen', dann OK."
        } elseif ($all | Where-Object Zustand -eq "offline") {
            Warn "Das Tablet ist angesteckt, antwortet aber nicht (offline)."
            Note "Kabel abziehen und wieder anstecken; hilft das nicht: am Tablet USB-Debugging aus- und wieder einschalten."
        } elseif ($all) {
            Warn "Auf dem angesteckten Gerät ist Tablet Deck noch nicht eingerichtet - dafür einrichten.bat starten"
            Note "Fährt es gerade hoch? Dann kurz warten und Enter drücken."
        } else {
            Warn "Kein Tablet per USB gefunden."
            Note "Bitte jetzt anstecken, auch wenn es sonst im WLAN läuft: Die App lässt sich nur per USB aktualisieren."
        }
        if ("$(Wait-Enter 'Enter = erneut prüfen, s = ohne Tablet weiter')".Trim() -match '^s') { return $false }
    }
}

# Sensor-Helfer im Git-Klon geändert, aber nicht eingecheckt (oder nicht feststellbar)? Ohne Git-Klon: nein, wie in install.ps1
function Test-SensorEdited($root) {
    if (-not (Test-Path -LiteralPath (Join-Path $root ".git"))) { return $false }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { return $true }
    $st = Invoke-Native git -C $root status --porcelain -- "scripts/install-sensors.ps1" "scripts/sensors-run.py" "bridge/sensors"
    return $st.Code -ne 0 -or [bool]$st.Out
}

# Prozesse von Hub und Wächter
function Get-HubProcess($pattern) {
    @(Get-CimInstance Win32_Process -Filter "Name like 'python%'" | Where-Object CommandLine -match $pattern)
}

# Hub samt Wächter neu starten, damit beide den neuen Code laden. Erst der geordnete Weg (lässt gehaltene Tasten los,
# sichert eine angefangene Notiz), dann der Wächter. Liefert $false, wenn der alte Hub weiterläuft.
function Restart-Hub($root, $python) {
    $watch = '-m bridge\.supervise( |$)'; $hub = '-m bridge( |$)'
    if ((Get-HubProcess $hub) -and -not (Get-HubProcess $watch)) {
        Warn "Der Hub wurde von Hand gestartet (start.bat): bitte beenden und neu starten, bis dahin läuft der alte Stand"
        return $false
    }
    $r = Invoke-Native $python -c "import sys; from bridge import restart as r; sys.exit(4 if r.ask() and r.swapped() and r._open(r._k32(), r.NAME) else 0)"
    if ($r.Code -eq 4) {
        Warn "Der Hub startet gerade nicht neu (läuft eine KI-Anfrage?). Danach update.bat erneut starten"
        return $false
    }
    $task = Get-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue | Where-Object { $_.Settings.Enabled }
    if ($task) { Stop-ScheduledTask -TaskName "Tablet Deck Bridge" -ErrorAction SilentlyContinue }
    foreach ($pat in $watch, $hub) {   # erst der Wächter, er startet den Hub sonst neu
        Get-HubProcess $pat | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    }
    for ($i = 0; $i -lt 10 -and (Get-HubProcess $hub); $i++) { Start-Sleep 1 }
    if ($task) { Start-ScheduledTask -TaskName "Tablet Deck Bridge" }
    else { Start-Process (Join-Path (Split-Path $python) "pythonw.exe") -ArgumentList "-m", "bridge.supervise" -WorkingDirectory $root }
    $r = Invoke-Native $python -c "import sys, time; from bridge.supervise import bridge_answers as a; sys.exit(not any(a() or time.sleep(1) for _ in range(40)))"
    if ($r.Code -ne 0) { Warn "Der Hub antwortet noch nicht - siehe bridge.log und supervise.log"; return $false }
    Ok "Hub und Wächter neu gestartet"
    return $true
}

# Betriebsart, die der Hub für dieses Gerät benutzt (devices.json, sonst config.json), oder $null
function Get-DeviceMode($python, $serial) {
    $r = Invoke-Native $python -c "import json, sys; from bridge.__main__ import ROOT, Devices, device_mode; print(device_mode(json.loads((ROOT / 'config.json').read_text(encoding='utf-8')), sys.argv[1], Devices(ROOT / 'devices.json')))" $serial
    $m = ($r.Out -split "`r?`n")[-1].Trim()
    if ($r.Code -eq 0 -and $m -in "home", "companion") { return $m }
    return $null
}
