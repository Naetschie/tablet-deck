# Texte der Einrichtung in Deutsch oder Englisch (Standard). Der deutsche Text ist der Schlüssel, scripts\lang.en.json
# die Übersetzung ({0} = eingesetzter Wert, der selbst wieder übersetzt wird); was dort fehlt, bleibt deutsch.
# Sprache: Set-DeckLanguage, sonst "language" aus config.json, sonst Englisch. scripts\install-sensors.ps1 läuft mit
# Administratorrechten und bleibt deutsch - install.ps1 übersetzt dessen Log beim Anzeigen.
$script:DeckLang = "en"
try {
    $c = Get-Content (Join-Path $PSScriptRoot "..\config.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
    if ($c.language -eq "de") { $script:DeckLang = "de" }
} catch { }   # noch keine config.json: Englisch
$script:DeckTexts = $null
$script:DeckPatterns = @()

function Set-DeckLanguage([string]$l) { $script:DeckLang = $l }

function Initialize-DeckTexts {
    $script:DeckTexts = New-Object 'Collections.Generic.Dictionary[string,string]'
    $list = @()
    try {
        $j = Get-Content (Join-Path $PSScriptRoot "lang.en.json") -Raw -Encoding UTF8 -ErrorAction Stop | ConvertFrom-Json
        foreach ($p in $j.PSObject.Properties) {
            $script:DeckTexts[$p.Name] = $p.Value
            if ($p.Name -match '\{\d+\}') {
                $rx = [regex]::Replace([regex]::Escape($p.Name), '\\\{(\d+)}', '(?<a$1>.+?)')
                $list += [pscustomobject]@{ Len = ($p.Name -replace '\{\d+\}', '').Length; To = $p.Value
                                            Rx = New-Object regex("\A$rx\z", "Singleline") }
            }
        }
    } catch { Write-Warning "scripts\lang.en.json: $_" }
    $script:DeckPatterns = @($list | Sort-Object Len -Descending)
}

function Tr([string]$text, [int]$depth = 0) {
    if ($script:DeckLang -eq "de" -or -not $text) { return $text }
    if ($null -eq $script:DeckTexts) { Initialize-DeckTexts }
    $body = $text.TrimStart()
    $pre = $text.Substring(0, $text.Length - $body.Length)   # Einrückung und Leerzeile davor bleiben
    if ($script:DeckTexts.ContainsKey($body)) { return $pre + $script:DeckTexts[$body] }
    if ($depth -lt 6) {
        foreach ($p in $script:DeckPatterns) {
            $m = $p.Rx.Match($body)
            if ($m.Success) {
                $out = $p.To
                # von hinten nach vorn einsetzen: ein eingesetzter Wert darf selbst "{0}" enthalten
                foreach ($h in @([regex]::Matches($p.To, '\{(\d+)\}') | Sort-Object Index -Descending)) {
                    $v = Tr $m.Groups["a" + $h.Groups[1].Value].Value ($depth + 1)
                    $out = $out.Substring(0, $h.Index) + $v + $out.Substring($h.Index + $h.Length)
                }
                return $pre + $out
            }
        }
    }
    return $text
}
