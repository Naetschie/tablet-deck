# Begleit-Modus ohne Root

Die Launcher-App läuft auch als normale App auf einem Tablet ohne Root und ohne eigenen Startbildschirm. Der
bisherige Betrieb heißt **Startbildschirm-Modus** und bleibt Standard (`tablet_mode` = `home`).

**Voraussetzungen:** USB-Debugging am Tablet an, der PC ist per adb gekoppelt (Dialog „USB-Debugging zulassen“
bestätigen), Python und adb ([Installieren](../start/install.md)). Root, Magisk und SELinux-Änderungen sind nicht nötig.

## Einrichten

```
.\install.ps1 -Companion
```
oder nur das Tablet: `python android\build.py`, dann `tablet\setup-launcher.ps1 -Companion`, und in `config.json`
`"tablet_mode": "companion"` setzen (`python scripts\set_config.py config.json companion`; zurück mit `home`).
Ohne `-Companion` bleibt der Wert in `config.json` unverändert. Der Hub schickt die Betriebsart beim Verbinden an
die App, die danach ihren HOME-Eintrag selbst abschaltet bzw. wieder einschaltet.

## Android 8 bis 10 und Huawei

Die App läuft ab Android 8 (im Begleit-Modus; getestet mit Android 8.0 auf
einem Huawei MediaPad M5 Lite 10 und Android 10). EMUI stellt Nachrichten des
PCs an die App (Kopplung, WLAN-Zertifikat, Betriebsart) erst zu, wenn sie freigegeben ist - sonst bricht
`setup-launcher.ps1` mit „Kopplung fehlgeschlagen … result=0“ ab. Vorher am Gerät: Einstellungen → Akku →
**App-Start** → Tablet Deck auf „manuell verwalten“, alle drei Schalter an. Ist der eingebaute WebView alt
(Android 10: oft Version 83), „Android System WebView“ im Play Store aktualisieren
(Android 8/9: Chrome, das stellt dort den WebView).
Unter Android 8 kann der PC die Uhrzeit nicht stellen (das Gerät holt sie sich selbst, wenn es Internet hat). Unter 8
und 9 kann die App einen hängenden WebView nicht beenden, sondern lädt nur neu.

## PIN oder Muster am Gerät

Die App liegt vor dem Sperrbildschirm und ist ohne Entsperren bedienbar, auch Touchpad,
Web-Verlauf und angemeldete Seiten in Web und Karten. Alles andere am Gerät bleibt gesperrt.

## Was anders ist

- Die App ist kein Startbildschirm: kein `set-home-activity`, keine Prüfung des Startbildschirms, kein
  Rücksprung-Griff über anderen Apps. Beim Anstecken startet der Hub sie wie einen Tipp auf das App-Symbol.
- Das Skript fasst Sperrbildschirm, Browser (`org.lineageos.jelly`) und feste Ausrichtung per `settings` nicht an.
  Die App hält die Ausrichtung weiter selbst (`WRITE_SETTINGS` wird erteilt; auch für den Helligkeits-Regler).
- Ohne Verbindung zum PC (weder USB noch WLAN) blendet die App nach 60 s einen Hinweis ein und schließt sich
  10 s später; „Offen lassen“ setzt den Zähler zurück.
- Adb-Teil des Hubs bleibt: `adb reverse`, Proxy, Ausrichtung, Uhrzeit, „Wach bleiben beim Laden“.

## Was ohne Root fehlt

- Firewall-Modul `hardening` (nur ausgehender Verkehr zum PC/Internet über den Proxy) und Akku-Modul `chargectl`
  (Ladegrenze) - `-Modules` wird im Begleit-Modus mit Warnung übersprungen.
- Schlafen legen und Wecken: per USB erledigt das der Hub über adb (`tablet_sleep_with_pc`). Im WLAN geht es
  nur mit Root (Modul `hardening`), ohne Root bleibt die Anfrage des PCs wirkungslos (nur Logeintrag). Auch
  der Rückfall „nach 5 min ohne PC herunterfahren“ entfällt.
- Der Startbildschirm: HOME-Taste führt zum normalen Android-Launcher, die App startet man über ihr Symbol.
