# Koop-Server betreiben

Damit ihr [Kisten, Stellen und Rucksäcke teilen](../games/share-chests.md) könnt, betreibt einer von euch diesen Server. Er läuft für sich auf einem eigenen Rechner, zum Beispiel einem
kleinen Heimserver oder einem gemieteten. Die Hubs bauen die Verbindung auf, kein Mitspieler öffnet einen Port.

![Die Hubs der Mitspieler verbinden sich mit dem eigenen Server; davor steht ein Reverse Proxy, angemeldet wird mit Discord](../../bilder/koop.svg)

Jeder mit einem Discord-Konto kann sich anmelden und Runden anlegen, ab Werk drei je Person. In eine Runde kommt man nur mit Einladung. Runden verwalten die Spieler selbst im Hub.

## Installieren

Ihr braucht Docker, einen Namen im Internet (Domain) und einen Reverse Proxy mit HTTPS.

1. **Bei Discord anmelden lassen.** Im [Discord Developer Portal](https://discord.com/developers/applications) eine Anwendung anlegen, unter **OAuth2** als Redirect
   `https://<öffentlicher Name>/login/discord` eintragen, Client ID und Client Secret kopieren.
2. **Dateien kopieren.** Den Ordner [`server`](../../../server) auf den Server kopieren, daneben eine Datei `.env` anlegen, nur für dich lesbar (`chmod 600 .env`):

   ```
   KOOP_BIND=<Adresse, unter der nur der Proxy den Server erreicht>
   KOOP_URL=https://<öffentlicher Name>
   KOOP_DISCORD_ID=<Client ID>
   KOOP_DISCORD_SECRET=<Client Secret>
   ```

   **`KOOP_BIND` ist nie die öffentliche Adresse**, sonst ist der Server ohne HTTPS am Proxy vorbei erreichbar. Läuft der Proxy direkt auf demselben Rechner, nimm `127.0.0.1`, läuft er
   im Heimnetz auf einem anderen, die Adresse des Servers im Heimnetz. Ist der Proxy selbst ein Container, nimm eine Adresse, die nur er erreicht.

3. **Starten:** `docker compose up -d --build`
4. **Reverse Proxy einrichten:** Name → `<KOOP_BIND>:8770`, WebSockets erlauben, HTTPS erzwingen und `X-Forwarded-For` setzen.
5. **Prüfen:**
   - `https://<Name>/health` antwortet mit `ok`.
   - `https://<Name>/ip`, von unterwegs geöffnet, zeigt deine eigene öffentliche Adresse. Steht dort eine Adresse aus deinem Netz, fehlt `X-Forwarded-For`: Der Server
     bremst das Anmelden je Adresse, dann zählen alle zusammen, und einer allein kann es blockieren.
   - `http://<öffentliche IP>:8770/health` darf von unterwegs **nicht** antworten.
6. **Loslegen:** Im Editor die Adresse eintragen und eine [Runde anlegen](../games/share-chests.md#runde-anlegen).

**Ohne HTTPS** gehen die Schlüssel der Spieler offen durchs Netz. Schalte am besten auch das Zugriffslog des Proxys für diesen Namen ab: Darin stehen sonst IP-Adressen und
beim Anmelden die (nur einmal gültigen) Codes von Discord.

Heb die `.env` mit den Discord-Daten getrennt auf: Sie steckt nicht in der [Sicherung](#daten-sichern).

## Aktualisieren

1. [Daten sichern](#daten-sichern) und die alten Dateien aufheben, das ist der Weg zurück.
2. Den Inhalt des Ordners `server` durch den neuen ersetzen, die `.env` bleibt liegen.
3. `docker compose up -d --build`. Runden und Anmeldungen bleiben, die Hubs verbinden sich von selbst wieder.

Erst den Server aktualisieren, dann die Hubs. **Seit Version 6.7** brauchen geteilte Stellen und Rucksäcke einen aktualisierten Server. Mit einem älteren laufen die Kisten weiter, Stellen und
Rucksäcke fehlen dann am Tablet.

**Nie `docker compose down -v`:** Das löscht alle Runden und Anmeldungen.

## Daten sichern

Alles liegt in der Datenbank `koop.db` im Volume `koop_data`. Kopiere nicht einfach diese Datei: Die neuesten Änderungen stehen daneben und würden fehlen. So geht es im laufenden Betrieb, die
Ausgabe muss `ok` sein:

```
docker exec koop python -c "import sqlite3, sys; a=sqlite3.connect('/data/koop.db'); b=sqlite3.connect('/data/sicherung.db'); a.backup(b); r=b.execute('pragma integrity_check').fetchone()[0]; b.close(); print(r); sys.exit(r != 'ok')" &&
docker cp koop:/data/sicherung.db . &&
chmod 600 sicherung.db &&
docker exec koop rm /data/sicherung.db
```

## Sicherung zurückspielen

In dem Ordner mit `compose.yml` und `sicherung.db`. Das ersetzt alles, was seitdem dazukam. Auf einem neuen Rechner erst [installieren](#installieren), dann zurückspielen:

```
docker compose stop &&
docker run --rm --user root --entrypoint sh -v koop_data:/data -v "$PWD":/neu tablet-deck-koop:local -c "test -s /neu/sicherung.db && rm -f /data/koop.db-wal /data/koop.db-shm && cp /neu/sicherung.db /data/koop.db && chown koop /data/koop.db"
docker compose start
```

Der zweite Befehl prüft, ob die Sicherung da ist, löscht die Reste der alten Datenbank und gibt die neue dem Benutzer, unter dem der Server läuft.

## Verwalten

Diese Befehle stehen jeweils hinter `docker exec koop python /app/koop_server.py`:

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
| `runde-weg <Runde>` | Runde löschen |
| `meldungen` | [gemeldete Probleme](../use/report-problem.md) auflisten |
| `meldung <Nummer>` | Meldung als ZIP ausgeben, umleiten in eine Datei |
| `meldung-weg <Nummer>` | Meldung löschen |

Eine Meldung holst du zum Beispiel so, ohne `-t`:

```
docker exec koop python /app/koop_server.py meldung 3 > meldung-3.zip
```

Der Server sieht nicht in die Meldungen hinein: Behandle ein ZIP von Fremden wie jede fremde Datei.

## Grenzen

Je Runde 16 Spieler, 200 Kisten und 300 Stellen, insgesamt 2 GB Daten. Ist der Platz voll, gibt es nichts Neues mehr. Bestehende Kisten bleiben aktuell, bis auch eine Reserve von einem Viertel
verbraucht ist. Alle Werte stehen oben in `koop_server.py`.

## Was gespeichert wird

- **In der Datenbank:** Discord-Nummer und Anzeigename, Sprache, letzter Besuch, Runden, Kisten mit den letzten zehn Ständen, Stellen mit Notiz, gezeigte Rucksäcke, Symbole und Namen der Dinge.
  Keine E-Mail, kein Discord-Token. Schlüssel und Einladungen nur als Prüfsumme.
- **Meldungen:** Logs und auf Wunsch ein Bild vom Spiel, Namen und Adressen ersetzt der Hub vorher. Lesen kannst sie nur du als Betreiber, nach 30 Tagen sind sie weg.
- **Im Log:** Nummern von Runden und Personen, keine Namen, Adressen oder Schlüssel. IP-Adressen merkt sich der Server nur beim Anmelden, zehn Minuten lang und nur im Arbeitsspeicher.

Jeder kann sein Konto selbst löschen, damit verschwinden auch seine Runden und sein Name. Das Protokoll steht oben in `koop_server.py`, die Anmeldung in `discord_login.py`.
