# Koop-Server

Gleicht Kisten zwischen den Hubs einer Spielrunde ab. **Der Hub kann ihn noch nicht nutzen, die Anbindung folgt.**
Der Server läuft für sich auf einem eigenen Rechner. Die Hubs bauen die Verbindung auf, kein Mitspieler öffnet einen Port.

## Installieren
Gebraucht werden Docker und ein Reverse Proxy mit HTTPS. Diesen Ordner auf den Server kopieren, daneben eine `.env`:

```
KOOP_BIND=<Adresse des Servers im eigenen Netz>
KOOP_URL=wss://<öffentlicher Name>
```

```
docker compose up -d --build
```

Im Reverse Proxy: Name → `<KOOP_BIND>:8770`, WebSockets erlauben, HTTPS erzwingen. Test: `https://<Name>/health` antwortet mit `ok`.
Ohne HTTPS gehen die Schlüssel der Spieler offen durchs Netz.

## Verwalten
Runden lassen sich nur auf dem Server anlegen, nicht über das Netz.

| Befehl | Was |
|---|---|
| `docker exec koop python /app/koop_server.py neu "Unsere Welt" --spiel enshrouded` | Runde anlegen, zeigt die Einladung |
| `docker exec koop python /app/koop_server.py liste` | Runden und Spieler |
| `docker exec koop python /app/koop_server.py einladung <Runde>` | neue Einladung, die alte gilt nicht mehr |
| `docker exec koop python /app/koop_server.py raus <Nummer>` | Spieler entfernen, trennt ihn nach wenigen Sekunden |

Die Einladung ist geheim: Wer sie hat, kann beitreten. Danach hat jeder Spieler einen eigenen Schlüssel.

## Daten
Alles liegt im Volume `koop_data` (SQLite): Spitznamen, Sprache, Kisten, Symbole, Namen der Dinge. Schlüssel nur als Prüfsumme. Im Log stehen
Nummern von Runden und Spielern, keine Namen, Adressen oder Schlüssel. Je Kiste bleiben die letzten zehn Stände.
Das Protokoll steht oben in `koop_server.py`.
