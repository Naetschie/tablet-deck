# Texterkennung von Windows (offline) fuer bridge/ocr.py. Laeuft weiter, bis stdin zu ist: Der Start dauert laenger als das Lesen.
# Auftrag: eine Zeile JSON mit einer Liste von Bilddateien, "lang:en" liest die folgenden Bilder in dieser Sprache, falls
# eingerichtet. Antwort je Bilddatei eine Zeile JSON: {"lines": [{"t", "words": [[Text, x, y, w, h]]}]}
# mit y und h als Anteil der Bildhoehe, x und w als Anteil der Breite, bei einem Fehler {"lines": null}. Braucht Windows PowerShell 5.1 (powershell.exe).
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
[void][Windows.Media.Ocr.OcrEngine, Windows.Foundation, ContentType = WindowsRuntime]
[void][Windows.Storage.StorageFile, Windows.Storage, ContentType = WindowsRuntime]
[void][Windows.Graphics.Imaging.BitmapDecoder, Windows.Graphics, ContentType = WindowsRuntime]
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq "AsTask" -and $_.GetParameters().Count -eq 1 -and
    $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Result($op, $type) {
    $task = $asTask.MakeGenericMethod($type).Invoke($null, @($op))
    if (-not $task.Wait(15000)) { throw "Zeit" }
    $task.Result
}
$usual = [Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if (-not $usual) { exit 3 }
$orders = New-Object System.IO.StreamReader([Console]::OpenStandardInput())
while ($null -ne ($order = $orders.ReadLine())) {
$engine = $usual
foreach ($file in (ConvertFrom-Json $order)) {
    if ($file -like "lang:*") {
        $code = $file.Substring(5)
        $lang = [Windows.Media.Ocr.OcrEngine]::AvailableRecognizerLanguages | Where-Object { $_.LanguageTag -like "$code-*" -or $_.LanguageTag -eq $code } | Select-Object -First 1
        $engine = if ($code -and $lang -and $usual.RecognizerLanguage.LanguageTag -notlike "$code*") { [Windows.Media.Ocr.OcrEngine]::TryCreateFromLanguage($lang) } else { $usual }
        if (-not $engine) { $engine = $usual }
        continue
    }
    $stream = $null; $bitmap = $null; $answer = '{"lines":null}'
    try {
        $sf = Wait-Result ([Windows.Storage.StorageFile]::GetFileFromPathAsync($file)) ([Windows.Storage.StorageFile])
        $stream = Wait-Result ($sf.OpenAsync([Windows.Storage.FileAccessMode]::Read)) ([Windows.Storage.Streams.IRandomAccessStream])
        $decoder = Wait-Result ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($stream)) ([Windows.Graphics.Imaging.BitmapDecoder])
        $bitmap = Wait-Result ($decoder.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
        $result = Wait-Result ($engine.RecognizeAsync($bitmap)) ([Windows.Media.Ocr.OcrResult])
        # Haelt Windows das Bild fuer schief, stehen die Lagen im gerade gedrehten Bild: um die Mitte zurueckdrehen
        $angle = if ($result.TextAngle) { $result.TextAngle * [Math]::PI / 180 } else { 0 }
        $wide = $bitmap.PixelWidth; $high = $bitmap.PixelHeight; $cos = [Math]::Cos($angle); $sin = [Math]::Sin($angle)
        $lines = @($result.Lines | ForEach-Object {
            $words = @($_.Words | ForEach-Object {
                $r = $_.BoundingRect
                $dx = $r.Left + $r.Width / 2 - $wide / 2; $dy = $r.Top + $r.Height / 2 - $high / 2
                $x = $dx * $cos - $dy * $sin + $wide / 2 - $r.Width / 2; $y = $dx * $sin + $dy * $cos + $high / 2 - $r.Height / 2
                ,@($_.Text, [Math]::Round($x / $wide, 4), [Math]::Round($y / $high, 4), [Math]::Round($r.Width / $wide, 4), [Math]::Round($r.Height / $high, 4))
            })
            @{ t = $_.Text; words = $words }
        })
        $answer = ConvertTo-Json -Compress -Depth 6 @{ lines = $lines }
    } catch {
    } finally {                                  # sonst bleibt die Bilddatei gesperrt und der Speicher belegt
        if ($bitmap) { $bitmap.Dispose() }
        if ($stream) { $stream.Dispose() }
    }
    [Console]::Out.WriteLine($answer)
}
}
