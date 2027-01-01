# WLAN statt Kabel

Touchpad, Ton-Feld, Panel, PC-Werte und die Web-Kachel laufen auch über WLAN. PC-Werte laufen über den Hub (Seite `/stats/`). spacedesk hat ein
eigenes WLAN in seiner App.

## Einrichten

1. Tablet einmal ins WLAN bringen: Kachel „Android“ → Netzwerk & Internet → WLAN. Das Passwort gibst du
   am Tablet selbst ein.
2. Tablet einmal per USB anstecken: Die Bridge teilt dem Launcher dabei die WLAN-Adresse des PCs mit.
3. Kabel ab: Nach etwa 9 s wechselt der Launcher auf WLAN, der Statuspunkt wird **blau** (grün = USB,
   rot = getrennt). Kabel wieder dran: zurück auf USB.
4. Empfehlung: Im Router dem PC eine feste IP geben (DHCP-Reservierung). Der Launcher erfährt die
   Adresse nur per USB. Ändert sie sich, findet er den PC erst nach dem nächsten Anstecken wieder.

## Sicherheit

- Verschlüsselt mit TLS. Die Bridge erzeugt dafür einmalig eine eigene CA in `tls/` (nicht im Git). Die
  APK enthält sie nicht (eine APK für alle PCs): Bei jedem Anstecken per USB schickt der Hub die öffentlichen
  Zertifikate (Wurzel und Zwischen-CA, nie einen Schlüssel) per ADB an den Launcher. Nur die ADB-Shell darf
  diesen Empfänger aufrufen. Wird `tls/` gelöscht, entsteht eine neue CA; das Tablet bekommt sie beim
  nächsten Anstecken.
- Jeder PC, dem du am Tablet USB-Debugging erlaubst, kann seine eigene CA setzen (er steuert das Tablet per
  ADB ohnehin). USB-Debugging deshalb nur für den eigenen PC bestätigen.
- Der Launcher prüft die Kette nur für die WLAN-Adresse des Hubs (Wurzel, Zwischen-CA, IP-Adresse im
  Zertifikat). Die Web-Kachel und alle anderen Verbindungen vertrauen nur den System-CAs.
- Die Zwischen-CA darf nur private IP-Adressen beglaubigen (auf dem Tablet geprüft). Selbst mit ihrem
  Schlüssel lassen sich keine fremden Webseiten fälschen.
- Ohne Kopplungsgeheimnis nimmt die Bridge über WLAN keine Steuerverbindung an. Editor und Senden bleiben
  nur am PC selbst erreichbar.
- Bilder und Texte, die der Hub vom Bildschirm liest, gehen im WLAN nur verschlüsselt an gekoppelte Geräte. Abschalten am PC:
  Taskleisten-Symbol → „Spiel-Ansicht auch im WLAN“, dann gibt es sie nur noch per USB.
- Im WLAN geht die Web-Kachel direkt ins Internet. Geräte im Heimnetz (Router, NAS, der PC) sind für
  den Launcher gesperrt, ausgenommen der Hub-Port 8767 (Modul `hardening`).

## Windows-Firewall

Der WLAN-Zugang lauscht auf TCP 8767. Er muss nur im **privaten** Netz erreichbar sein. Eine passende
Regel (PowerShell als Administrator):

```powershell
New-NetFirewallRule -DisplayName "Tablet Deck (WLAN)" -Direction Inbound -Action Allow -Protocol TCP `
  -LocalPort 8767 -Profile Private -RemoteAddress LocalSubnet -Program "C:\Python313\pythonw.exe"
```

`-Program` muss das pythonw sein, mit dem die Bridge läuft (siehe geplante Aufgabe „Tablet Deck
Bridge“). Alternativ `-Program` weglassen, Port, `Private` und `LocalSubnet` grenzen bereits ein.

Hast du früher den Windows-Dialog „python.exe zulassen“ bestätigt, gibt es schon Regeln namens
„Python“. Sie erlauben **jeden** Port, auch in öffentlichen Netzen. Prüfen und auf „Privat“ beschränken
(oder löschen und die Regel oben verwenden). Solange sie gelten, ist die eingeschränkte Regel oben
wirkungslos:

```powershell
Get-NetFirewallRule -DisplayName Python | Format-Table DisplayName, Profile, Action
Get-NetFirewallRule -DisplayName Python | Set-NetFirewallRule -Profile Private
```
