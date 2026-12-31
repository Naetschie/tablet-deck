# Koop-Server

Gleicht Kisten zwischen den Hubs einer Spielrunde ab. Anmelden und Runden anlegen geht im Hub
(⚙ Einstellungen, „Mit Freunden teilen“), Kisten teilen am Tablet im Reiter „Kisten“.
Der Server läuft für sich auf einem eigenen Rechner. Die Hubs bauen die Verbindung auf, kein Mitspieler öffnet einen Port.

Angemeldet wird mit Discord. Jeder mit einem Discord-Konto kann sich anmelden und Runden anlegen, ab Werk drei je Person. In eine Runde kommt man
nur mit Einladung. Wer sie anlegt, leitet sie: einladen, entfernen, umbenennen, löschen.

## Installieren
Gebraucht werden Docker und ein Reverse Proxy mit HTTPS.

1. [Discord Developer Portal](https://discord.com/developers/applications): Anwendung anlegen, unter OAuth2 als Redirect
   `https://<öffentlicher Name>/login/discord` eintragen, Client ID und Client Secret kopieren.
2. Diesen Ordner auf den Server kopieren, daneben eine `.env` (nur für dich lesbar: `chmod 600 .env`):

```
KOOP_BIND=<Adresse des Servers im eigenen Netz>
KOOP_URL=https://<öffentlicher Name>
KOOP_DISCORD_ID=<Client ID>
KOOP_DISCORD_SECRET=<Client Secret>
```

3. `docker compose up -d --build`
4. Im Reverse Proxy: Name → `<KOOP_BIND>:8770`, WebSockets erlauben, HTTPS erzwingen. Test: `https://<Name>/health` antwortet mit `ok`.
   Ohne HTTPS gehen die Schlüssel der Spieler offen durchs Netz. Das Zugriffslog des Proxys für diesen Namen am besten abschalten: Darin stehen
   sonst IP-Adressen und beim Anmelden die (nur einmal gültigen) Codes von Discord.

5. Beim Anmelden bremst der Server je Adresse, dafür muss der Proxy `X-Forwarded-For` setzen. Test: `https://<Name>/ip`, von unterwegs geöffnet,
   zeigt die eigene öffentliche Adresse. Steht dort eine Adresse aus deinem Netz, zählen alle zusammen, und einer allein kann das Anmelden blockieren.

## Verwalten
Runden verwalten die Spieler im Hub. Für den Betreiber, jeweils hinter `docker exec koop python /app/koop_server.py`:

| Befehl | Was |
|---|---|
| `personen` | alle Personen mit Zahl der Runden, Datenmenge und letztem Besuch |
| `runden` | alle Runden mit Mitspielern |
| `zeig <Runde>` | Kisten und Namen einer Runde ansehen |
| `grenze standard 3` | so viele eigene Runden darf jeder anlegen |
| `grenze <Person> 10` | Ausnahme für eine Person, zurück mit `grenze <Person> standard` |
| `sperren <Person>`, `entsperren <Person>` | trennt die Person nach wenigen Sekunden, ihre Runden bleiben |
| `abmelden <Person>` | alle Geräte der Person abmelden, sie muss sich neu anmelden |
| `vergessen <Person>` | Person mit allen eigenen Runden löschen |
| `meldungen` | gemeldete Probleme auflisten |
| `meldung <Nummer>` | Meldung als ZIP ausgeben: `docker exec koop python /app/koop_server.py meldung 3 > meldung-3.zip` (ohne `-t`) |
| `meldung-weg <Nummer>` | Meldung löschen |
| `runde-weg <Runde>` | Runde löschen |

Weitere Grenzen stehen oben in `koop_server.py`, zum Beispiel 16 Spieler je Runde und 2 GB Daten insgesamt. Ist der Platz voll, gibt es nichts
Neues mehr, bestehende Kisten bleiben aktuell, bis auch eine Reserve von einem Viertel verbraucht ist.

## Daten
Alles liegt im Volume `koop_data` (SQLite): Discord-Nummer und Anzeigename, Runden, Sprache, Kisten, Symbole, Namen der Dinge. Keine E-Mail, kein
Discord-Token. Schlüssel und Einladungen nur als Prüfsumme. Im Log stehen Nummern von Runden und Personen, keine Namen, Adressen oder Schlüssel.
IP-Adressen merkt sich der Server nur beim Anmelden, zehn Minuten lang und nur im Arbeitsspeicher.
Meldungen („Problem melden“) enthalten Logs und auf Wunsch ein Bild vom Spiel, Namen und Adressen ersetzt der Hub vorher. Lesen kann sie nur der Betreiber, nach 30 Tagen sind sie weg.
Der Server sieht nicht hinein: Behandle ein ZIP von Fremden wie jede fremde Datei.

Je Kiste bleiben die letzten zehn Stände. Mitspieler sehen den Anzeigenamen, an Kisten steht nur die Nummer der Person. Jeder kann sein Konto selbst löschen (`forget_me`), damit verschwinden
auch seine Runden und sein Name.

Das Protokoll steht oben in `koop_server.py`, die Anmeldung in `discord_login.py`.
