# Run a co-op server

To [share chests, places and backpacks](../games/share-chests.md), one of you runs this server. It runs on its own on a separate machine, for example a small home server or a rented one.
The hubs open the connection, no player has to open a port.

![The players' hubs connect to your own server; a reverse proxy sits in front of it, sign-in is done with Discord](../../bilder/en/koop.svg)

Anyone with a Discord account can sign in and create rounds, three per person by default. You only get into a round with an invitation. The players manage their rounds themselves in the hub.

## Install

You need Docker, a name on the internet (domain) and a reverse proxy with HTTPS.

1. **Set up the sign-in with Discord.** Create an application in the [Discord Developer Portal](https://discord.com/developers/applications), enter
   `https://<public name>/login/discord` as a redirect under **OAuth2**, copy the client ID and the client secret.
2. **Copy the files.** Copy the folder [`server`](../../../server) to the server and create a file `.env` next to them, readable only by you (`chmod 600 .env`):

   ```
   KOOP_BIND=<address at which only the proxy reaches the server>
   KOOP_URL=https://<public name>
   KOOP_DISCORD_ID=<client ID>
   KOOP_DISCORD_SECRET=<client secret>
   ```

   **`KOOP_BIND` is never the public address**, otherwise the server can be reached without HTTPS, past the proxy. If the proxy runs directly on the same machine, use `127.0.0.1`; if it runs
   on another one in your home network, use the server's address in the home network. If the proxy is a container itself, use an address that only it can reach.

3. **Start it:** `docker compose up -d --build`
4. **Set up the reverse proxy:** name → `<KOOP_BIND>:8770`, allow WebSockets, force HTTPS and set `X-Forwarded-For`.
5. **Check it:**
   - `https://<name>/health` answers `ok`.
   - `https://<name>/ip`, opened from outside your network, shows your own public address. If it shows an address from your network, `X-Forwarded-For` is missing: the server
     slows down sign-ins per address, so everyone would count as one, and a single person could block it.
   - `http://<public IP>:8770/health` must **not** answer from outside your network.
6. **Go:** enter the address in the editor and [create a round](../games/share-chests.md#create-a-round).

**Without HTTPS** the players' keys travel through the network in the open. It is also best to turn off the proxy's access log for this name: otherwise it contains IP addresses and, when
signing in, the codes from Discord (valid only once).

Keep the `.env` with the Discord data in a separate place: it is not part of the [backup](#back-up-the-data).

## Update

1. [Back up the data](#back-up-the-data) and keep the old files, that is the way back.
2. Replace the contents of the folder `server` with the new ones, the `.env` stays.
3. `docker compose up -d --build`. Rounds and sign-ins stay, the hubs reconnect by themselves.

Update the server first, then the hubs. **Since version 6.7** shared places and backpacks need an updated server. With an older one the chests keep working, places and backpacks are then
missing on the tablet.

**Never `docker compose down -v`:** that deletes all rounds and sign-ins.

## Back up the data

Everything is in the database `koop.db` in the volume `koop_data`. Do not simply copy this file: the latest changes are stored next to it and would be missing. This works while the server is
running, the output has to be `ok`:

```
docker exec koop python -c "import sqlite3, sys; a=sqlite3.connect('/data/koop.db'); b=sqlite3.connect('/data/sicherung.db'); a.backup(b); r=b.execute('pragma integrity_check').fetchone()[0]; b.close(); print(r); sys.exit(r != 'ok')" &&
docker cp koop:/data/sicherung.db . &&
chmod 600 sicherung.db &&
docker exec koop rm /data/sicherung.db
```

## Restore a backup

In the folder with `compose.yml` and `sicherung.db`. This replaces everything that was added since. On a new machine, [install](#install) first, then restore:

```
docker compose stop &&
docker run --rm --user root --entrypoint sh -v koop_data:/data -v "$PWD":/neu tablet-deck-koop:local -c "test -s /neu/sicherung.db && rm -f /data/koop.db-wal /data/koop.db-shm && cp /neu/sicherung.db /data/koop.db && chown koop /data/koop.db"
docker compose start
```

The second command checks that the backup is there, deletes the remains of the old database and gives the new one to the user that the server runs as.

## Manage

The commands are in German. Each one goes after `docker exec koop python /app/koop_server.py`:

| Command | What |
|---|---|
| `personen` | all people with their number of rounds, amount of data and last visit |
| `runden` | all rounds with their players |
| `zeig <round>` | look at the chests and names of a round |
| `grenze standard 3` | how many rounds of their own everyone may create |
| `grenze <person> 10` | exception for one person, back with `grenze <person> standard` |
| `sperren <person>`, `entsperren <person>` | block or unblock: disconnects the person after a few seconds, their rounds stay |
| `abmelden <person>` | sign out all devices of the person, they have to sign in again |
| `vergessen <person>` | delete the person with all rounds of their own |
| `runde-weg <round>` | delete a round |
| `meldungen` | list the [reported problems](../use/report-problem.md) |
| `meldung <number>` | output a report as a ZIP, redirect it to a file |
| `meldung-weg <number>` | delete a report |

You get a report like this, for example, without `-t`:

```
docker exec koop python /app/koop_server.py meldung 3 > report-3.zip
```

The server does not look into the reports: treat a ZIP from strangers like any other file from strangers.

## Limits

Per round 16 players, 200 chests and 300 places, 2 GB of data in total. When the space is used up, nothing new is accepted. Existing chests stay up to date until a reserve of a quarter is used up
as well. All values are at the top of `koop_server.py`.

## What is stored

- **In the database:** Discord number and display name, language, last visit, rounds, chests with their last ten states, places with their note, backpacks that are shown, icons and names of the things.
  No e-mail, no Discord token. Keys and invitations only as a checksum.
- **Reports:** logs and, if wanted, a picture of the game; the hub replaces names and addresses beforehand. Only you as the operator can read them, after 30 days they are gone.
- **In the log:** numbers of rounds and people, no names, addresses or keys. The server remembers IP addresses only while signing in, for ten minutes and only in memory.

Everyone can delete their own account, which also removes their rounds and their name. The protocol is described at the top of `koop_server.py`, the sign-in in `discord_login.py`.
