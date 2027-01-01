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
   KOOP_BIND=<Adresse des Servers im eigenen Netz>
   KOOP_URL=https://<öffentlicher Name>
   KOOP_DISCORD_ID=<Client ID>
   KOOP_DISCORD_SECRET=<Client Secret>
   ```

3. **Starten:** `docker compose up -d --build`
4. **Reverse Proxy einrichten:** Name → `<KOOP_BIND>:8770`, WebSockets erlauben, HTTPS erzwingen und `X-Forwarded-For` setzen.
5. **Prüfen:**
   - `https://<Name>/health` antwortet mit `ok`.
   - `https://<Name>/ip`, von unterwegs geöffnet, zeigt deine eigene öffentliche Adresse. Steht dort eine Adresse aus deinem Netz, fehlt `X-Forwarded-For`: Der Server
     bremst das Anmelden je Adresse, dann zählen alle zusammen, und einer allein kann es blockieren.
6. **Loslegen:** Im Editor die Adresse eintragen und eine [Runde anlegen](../games/share-chests.md#runde-anlegen).

**Ohne HTTPS** gehen die Schlüssel der Spieler offen durchs Netz. Schalte am besten auch das Zugriffslog des Proxys für diesen Namen ab: Darin stehen sonst IP-Adressen und
beim Anmelden die (nur einmal gültigen) Codes von Discord.

## Aktualisieren

Den Inhalt des Ordners `server` durch den neuen ersetzen, die `.env` behalten, dann `docker compose up -d --build`. Die Daten liegen im Volume und bleiben.

**Seit Version 6.7** brauchen geteilte Stellen und Rucksäcke einen aktualisierten Server. Mit einem älteren läuft alles andere weiter, diese Knöpfe fehlen dann am Tablet.

## Daten sichern

Alles liegt im Volume `koop_data`. Halte den Server zum Sichern mit `docker compose stop` an, kopiere das Volume und starte ihn mit `docker compose start` wieder. Solange er steht, spielen alle
mit dem letzten Stand weiter, Neues reicht der Hub nach.

**Nie `docker compose down -v`:** Das löscht das Volume mit allen Runden und Anmeldungen.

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
