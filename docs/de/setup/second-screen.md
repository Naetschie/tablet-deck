# Tablet als Zweitbildschirm

Mit [spacedesk](https://www.spacedesk.net) wird das Tablet per Kabel zum zusätzlichen Windows-Monitor. Das richtet den Treiber am PC und die
Kachel **Bildschirm** ein:

```powershell
.\install.ps1 -Spacedesk
```

Windows fragt nach Administratorrechten. Die spacedesk-App belegt am Tablet dauerhaft rund 250 MB Arbeitsspeicher. Wieder abschalten:
`.\install.ps1 -RemoveSpacedesk`. Bleibt der Bildschirm schwarz, hilft [Fehler beheben](troubleshooting.md).

## spacedesk-App am Tablet

Die Android-App `ph.spacedesk.beta` gibt es ohne Play Store nur als XAPK (z. B. APKPure). Entpacken und
die Teile gemeinsam installieren:

```powershell
tools\platform-tools\adb.exe install-multiple base.apk split_*.apk
```

Vorher die Signatur jedes Teils prüfen (`apksigner verify --print-certs`), erwartet ist das Zertifikat mit
SHA-256 `69572e37…aa8c48`. Beim ersten Verbinden fragt Android einmal nach der USB-Berechtigung, dabei
„Immer“ wählen.
