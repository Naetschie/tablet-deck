"""Mit Freunden teilen: Verbindung des Hubs zum Koop-Server (server/koop_server.py, dort steht das Protokoll). Ab Werk aus.

Dieser Teil meldet den PC mit Discord an, hält die Verbindung und verwaltet Runden (Editor, ⚙ Einstellungen).
Einstellung in config.json: "koop": {"on": true, "server": "https://...", "active": {"<spiel>": "<runde>"}}.
Der Schlüssel dieses PCs liegt in secrets/koop.json, je Server einer: nie ins Log, nie an eine Seite.
Alles vom Server gilt als fremd: Typen und Längen werden geprüft, Texte zeigen die Seiten nur als Text an.
"""
import asyncio
import json
import logging
import os
import random
import re
import secrets
import urllib.parse
import webbrowser
from pathlib import Path

from websockets.asyncio.client import connect
from websockets.exceptions import ConnectionClosed, InvalidHandshake

log = logging.getLogger("koop")
PROTO = 1
ANSWER_S = 15                   # so lange darf eine Antwort dauern
OPEN_S = 15
WAIT_S = (2, 5, 15, 30, 60)     # Pausen zwischen den Versuchen, die letzte wiederholt sich
MAX_MSG = 1024 * 1024           # der Server bleibt unter 1 MB
REPLACED = 4001
INVITE = re.compile(r"([\w-]{1,40})\.([\w-]{1,80})", re.A)
DO = ("create", "join", "leave", "rename", "invite", "kick", "delete", "logout", "logout_others", "forget_me")
FIELDS = ("name", "game", "round", "person")
STOP = ("denied", "blocked", "version", "replaced")     # von selbst noch einmal zu versuchen hilft nicht
WHY = {
    "offline": "Der Koop-Server ist nicht erreichbar.",
    "broken": "Bei der Verbindung mit dem Koop-Server ist etwas schiefgegangen. Näheres steht in bridge.log.",
    "unsaved": "Der Zugang lässt sich nicht speichern (secrets/koop.json).",
    "unreadable": "Der Zugang lässt sich gerade nicht lesen (secrets/koop.json).",
    "devices": "Mit diesem Konto sind schon zu viele PCs gleichzeitig verbunden.",
    "strange": "Unter dieser Adresse antwortet kein richtiger Koop-Server.",
    "denied": "Dieser PC ist nicht mehr angemeldet. Melde dich noch einmal an.",
    "blocked": "Dieses Konto ist auf dem Server gesperrt.",
    "version": "Hub und Server passen nicht zusammen. Bitte Tablet Deck aktualisieren.",
    "replaced": "Derselbe Zugang ist noch auf einem anderen PC verbunden. Melde diesen PC neu an.",
    "full": "Der Server ist voll.",
    "no_login": "Der Server kann gerade niemanden anmelden, dort fehlen die Daten für Discord.",
    "login_no": "Anmeldung abgebrochen.",
    "login_down": "Discord hat die Anmeldung nicht bestätigt. Versuch es noch einmal.",
    "login_blocked": "Dieses Konto ist auf dem Server gesperrt.",
    "login_full": "Der Server ist voll.",
    "login_late": "Die Anmeldung hat zu lange gedauert. Starte sie noch einmal.",
    "too_fast": "Zu viele Versuche. Warte ein paar Minuten.",
    "reports": "Du hast heute schon genug Probleme gemeldet, morgen geht es wieder.",
    "reports_full": "Beim Betreiber liegen schon viele Meldungen von dir.",
    "limit": "Du hast schon so viele eigene Runden, wie erlaubt sind.",
    "too_many": "Du bist schon in zu vielen Runden.",
    "round_full": "Diese Runde ist voll.",
    "bad_invite": "Diese Einladung gilt nicht (mehr).",
    "no_round": "Diese Runde gibt es nicht mehr.",
    "not_lead": "Das darf nur, wer die Runde angelegt hat.",
    "lead_stays": "Du leitest diese Runde. Du kannst sie nur löschen.",
    "bad_name": "Der Name ist leer, zu lang oder enthält unerlaubte Zeichen.",
}


class Refused(ValueError):
    """Der Server lehnt ab. why ist sein Kurzwort, der Text ist für den Nutzer."""
    def __init__(self, why):
        super().__init__(WHY.get(why) or "Der Server lehnt das ab.")
        self.why = why


def server_url(text):
    """Eingabe -> https://name[:port]. Ohne HTTPS nur auf dem eigenen PC (Entwicklung): Sonst ginge der Schlüssel offen durchs Netz."""
    text = text.strip() if isinstance(text, str) else ""
    if not text or len(text) > 200:
        raise ValueError("Adresse des Servers fehlt")
    if "://" not in text:
        text = "https://" + text
    try:
        u = urllib.parse.urlsplit(text)
        host, port = u.hostname, u.port
    except ValueError:
        host = None
    if not host or u.username or not re.fullmatch(r"[A-Za-z0-9-]{1,63}(\.[A-Za-z0-9-]{1,63})*", host):
        raise ValueError("Das ist keine gültige Adresse")
    if u.scheme != "https" and not (u.scheme == "http" and host in ("127.0.0.1", "localhost")):
        raise ValueError("Der Server braucht https")
    return f"{u.scheme}://{host}{f':{port}' if port else ''}"


def split_invite(text):
    """Einladung -> (Server oder None, Code für den Server)"""
    where, _, code = text.strip().rpartition("#") if isinstance(text, str) and len(text) < 400 else ("", "", "")
    if not INVITE.fullmatch(code):
        raise ValueError("Das ist keine Einladung. Sie sieht so aus: https://…/#…")
    return server_url(where.rstrip("/")) if where else None, code


def line(v, limit=80):
    """Text vom Server: eine Zeile ohne Steuerzeichen."""
    return "".join(c for c in v if c.isprintable())[:limit] if isinstance(v, str) else ""


def count(v):
    return v if type(v) is int and 0 <= v < 2 ** 53 else 0


def account(m):
    """Nachricht account -> nur das, was wir kennen, in den erwarteten Typen."""
    rounds = []
    for r in m["rounds"][:100] if isinstance(m.get("rounds"), list) else []:         # erst kürzen, dann ansehen
        if isinstance(r, dict) and isinstance(r.get("id"), str) and re.fullmatch(r"[\w-]{1,40}", r["id"], re.A):
            there = [p for p in r["players"][:50] if isinstance(p, dict)] if isinstance(r.get("players"), list) else []
            rounds.append({"id": r["id"], "name": line(r.get("name")), "game": line(r.get("game"), 60), "lead": r.get("lead") is True,
                           "players": [{"id": count(p.get("id")), "name": line(p.get("name")), "on": p.get("on") is True, "age": count(p.get("age"))} for p in there]})
    return {"name": line(m.get("name")), "person": count(m.get("person")), "devices": count(m.get("devices")), "limit": count(m.get("limit")),
            "own": count(m.get("own")), "rounds": rounds}


class Koop:
    def __init__(self, root, cfg, save, browser=webbrowser.open, wait=WAIT_S):
        self.path, self.cfg, self.save = Path(root) / "secrets" / "koop.json", cfg, save       # save(Schlüssel, Wert) schreibt config.json
        self.browser, self.wait = browser, wait
        self.on_change = None           # async (): Der Stand für die Einstellungen ist neu
        self.ws, self.account, self.code, self.url, self.why = None, None, None, None, None
        self.asked, self.n = {}, 0      # Nummer -> Future auf die Antwort
        self.invite, self.note = None, None     # Einladung, die auf die Anmeldung wartet; was dabei schiefging
        self.jobs = set()
        self.known = []                 # Runden, zuletzt vom Server genannt: Umschalten geht auch ohne Netz
        self.share = None               # Abgleich der Kisten (share.py)
        self.unread = None              # zuletzt gemeldeter Lesefehler
        self.signing = False            # gerade läuft eine Anmeldung
        self.wake = asyncio.Event()     # Einstellung geändert: Verbindung neu aufbauen

    # ---- Einstellungen
    def setting(self):
        c = self.cfg.get("koop")
        c = c if isinstance(c, dict) else {}
        try:
            server = server_url(c.get("server"))
        except ValueError:
            server = None
        active = c.get("active") if isinstance(c.get("active"), dict) else {}
        return {"on": c.get("on") is True, "server": server, "active": {g: r for g, r in active.items() if isinstance(r, str)},
                "lang": c["lang"] if isinstance(c.get("lang"), str) and re.fullmatch(r"[a-z]{2}", c["lang"]) else None}

    def change(self, **new):
        c = {**self.setting(), **new}
        self.save("koop", {k: v for k, v in c.items() if v} or None)
        if self.share:
            self.share.turn()           # sofort, nicht erst beim nächsten Abgleich: Danach Gelesenes gehört nicht mehr in die Runde

    def keys(self, strict=False):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            self.unread = None
            return {s: k for s, k in d.items() if isinstance(k, str)} if isinstance(d, dict) else {}
        except FileNotFoundError:
            return {}
        except (OSError, ValueError) as e:
            if self.unread != e.__class__:              # sonst alle paar Sekunden dieselbe Zeile
                self.unread = e.__class__
                log.error("secrets/koop.json nicht lesbar: %s", e.__class__.__name__)
            if strict and isinstance(e, OSError):       # vielleicht nur kurz gesperrt: nichts daraus schließen und nichts überschreiben
                raise
            return {}

    def key_for(self, server):
        """None: nicht angemeldet. Leer: gerade nicht lesbar, also später noch einmal versuchen."""
        try:
            return self.keys(strict=True).get(server)
        except OSError:
            return ""

    def set_key(self, server, key):
        keys = self.keys(strict=True)
        if key:
            keys[server] = key
        else:
            keys.pop(server, None)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(f".{os.getpid()}.tmp")
        try:
            tmp.write_text(json.dumps(keys, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        finally:
            tmp.unlink(missing_ok=True)

    def info(self):
        """Stand für den Editor. Nie der Schlüssel."""
        s = self.setting()
        known = bool(s["server"] and self.keys().get(s["server"]))
        state = ("off" if not s["on"] else "login" if self.signing else "online" if self.account else "out" if not known and self.why != "unreadable" else
                 "stopped" if self.why in STOP else "connecting")
        return {"t": "koop", "state": state, "on": s["on"], "server": s["server"] or "", "active": s["active"],
                **({"code": self.code, "url": self.url} if state == "login" else {"code": None, "url": None}),
                "why": self.note or WHY.get(self.why, ""), "account": self.account}

    async def tell(self):
        if self.on_change:
            await self.on_change()

    # ---- Befehle aus den Einstellungen
    async def switch(self, on=None, server=None):
        new = {}
        if isinstance(on, bool):
            new["on"] = on
        if server is not None:
            new["server"] = server_url(server)
            if new["server"] != self.setting()["server"]:
                new["active"], self.known = {}, []              # die Runden gehören zum alten Server
        self.change(**new)
        self.again()

    def again(self):
        self.why, self.note, self.signing, self.invite = None, None, False, None
        self.wake.set()

    async def sign_in(self):
        s = self.setting()
        if not s["server"]:
            raise ValueError("Adresse des Servers fehlt")
        if not s["on"]:
            self.change(on=True)
        if self.why not in STOP:        # sonst wartete eine Einladung auf einen Zugang, der nicht mehr gilt: Ihr folgen wir nach dem Anmelden
            self.invite = None
        self.why, self.note, self.signing = None, None, True
        self.wake.set()

    async def choose(self, game, rnd):
        """Aktive Runde für ein Spiel, rnd leer: keine."""
        s = self.setting()
        if not isinstance(game, str) or rnd and not any(r["id"] == rnd and r["game"] == game for r in self.known):
            raise ValueError(WHY["no_round"])
        s["active"].pop(game, None)
        self.change(active={**s["active"], **({game: rnd} if rnd else {})})

    async def do(self, what, msg):
        """Runde verwalten -> Antwort für den Editor; Einladungen kommen mit der Adresse des Servers davor."""
        if what not in DO:
            raise ValueError("Unbekannter Befehl")
        self.note = None
        send, server = {k: msg[k] for k in FIELDS if k in msg}, self.setting()["server"]        # gemerkt: Er kann wechseln, während die Antwort unterwegs ist
        if what == "join":
            where, code = split_invite(msg.get("invite"))
            send, s = {"invite": code}, self.setting()
            if where and server and where != server:
                raise ValueError("Diese Einladung gehört zu einem anderen Server. Trag zuerst dessen Adresse ein.")
            if not self.account:                # eine Einladung reicht: Server übernehmen, anmelden, beitreten
                if where and not server:
                    self.change(server=where)
                    s = self.setting()
                if s["on"] and s["server"] in self.keys() and not self.signing and self.why not in STOP:      # verbindet sich gerade von selbst
                    self.again()
                else:
                    await self.sign_in()
                self.invite = code
                return {"invite": None}
        got = await self.ask(what, **send)
        rnd = got.get("round")
        if what in ("create", "join") and isinstance(rnd, str):
            await self.first(rnd)
        if what in ("logout", "forget_me"):
            self.set_key(server, None)
            if self.setting()["server"] == server:
                self.known = []
                self.change(active={})
            self.again()
        invite = got.get("invite")
        return {"round": rnd if isinstance(rnd, str) else send.get("round"), "invite": f"{server}/#{invite}" if isinstance(invite, str) and INVITE.fullmatch(invite) else None}

    async def accept(self):
        """Nach dem Anmelden der Einladung folgen, mit der es losging."""
        code, self.invite = self.invite, None
        try:
            await self.do("join", {"invite": code})
        except (ValueError, OSError) as e:
            self.note = str(e) if isinstance(e, ValueError) else "Einstellung nicht gespeichert"
        await self.tell()

    async def first(self, rnd):
        """Neue Runde gleich benutzen, wenn für das Spiel noch keine gewählt ist."""
        for _ in range(20):             # der neue Stand kommt kurz nach der Antwort
            r = next((r for r in (self.account or {}).get("rounds", []) if r["id"] == rnd), None)
            if r:
                if r["game"] not in self.setting()["active"]:
                    try:
                        await self.choose(r["game"], rnd)
                    except (OSError, ValueError) as e:  # die Runde gibt es trotzdem, und die Einladung darf nicht verloren gehen
                        log.warning("Koop: Auswahl der Runde nicht gespeichert (%s)", e.__class__.__name__)
                return
            await asyncio.sleep(0.1)

    async def ask(self, t, seconds=ANSWER_S, **msg):
        """Eine Anfrage an den Server -> Antwort. Refused, wenn er ablehnt."""
        ws = self.ws
        if not ws or not self.account:
            raise ValueError("Nicht mit dem Koop-Server verbunden")
        self.n += 1
        n, answer = self.n, asyncio.get_running_loop().create_future()
        self.asked[n] = answer
        try:
            await ws.send(json.dumps({"t": t, "ref": n, **msg}))
            m = await asyncio.wait_for(answer, seconds)
        except (ConnectionClosed, asyncio.TimeoutError):
            raise ValueError("Der Koop-Server antwortet nicht") from None
        finally:
            self.asked.pop(n, None)
            if answer.done() and not answer.cancelled():
                answer.exception()              # beim Senden abgerissen: Das holt sonst niemand ab, und Python meldet es
        if m.get("t") == "error":
            raise Refused(m.get("why") if isinstance(m.get("why"), str) else "")
        return m

    # ---- Verbindung
    async def run(self):
        """Läuft, solange der Hub läuft: verbinden, solange es eingeschaltet und angemeldet ist."""
        tries = 0
        while True:
            self.wake.clear()
            s = self.setting()
            key = s["on"] and s["server"] and self.key_for(s["server"])
            if key == "":
                self.why, tries = "unreadable", tries + 1
            elif self.why == "unreadable":
                self.why = None
            if s["on"] and s["server"] and (self.signing or key and self.why not in STOP):
                talk, wake = asyncio.ensure_future(self.talk(s["server"], key)), asyncio.ensure_future(self.wake.wait())
                try:
                    await asyncio.wait([talk, wake], return_when=asyncio.FIRST_COMPLETED)
                finally:
                    for t in (talk, wake):
                        t.cancel()
                    await asyncio.gather(talk, wake, return_exceptions=True)
                was_on = not talk.cancelled() and not talk.exception() and talk.result()
                tries = 0 if was_on else tries + 1
            await self.tell()
            pause = None
            s = self.setting()
            if s["on"] and s["server"] and self.key_for(s["server"]) is not None and self.why not in STOP:
                pause = self.wait[min(tries, len(self.wait) - 1)] * random.uniform(0.8, 1.2)       # nach einem Neustart des Servers nicht alle auf einmal
            try:
                await asyncio.wait_for(self.wake.wait(), pause)
                tries = 0
            except asyncio.TimeoutError:
                pass

    async def talk(self, server, key):
        """Eine Verbindung von Anfang bis Ende -> War sie angemeldet?"""
        signing, online, asked = self.signing, False, False
        if signing:
            key = secrets.token_urlsafe(32)
        try:
            async with connect("ws" + server[4:] + "/", max_size=MAX_MSG, compression=None, open_timeout=OPEN_S, close_timeout=2) as ws:
                await ws.send(json.dumps({"t": "login" if signing else "hello", "v": PROTO, "key": key}))
                self.ws = ws
                async for raw in ws:
                    try:
                        m = json.loads(raw)
                    except (ValueError, RecursionError):
                        continue
                    if not isinstance(m, dict):
                        continue
                    if m.get("t") == "account":
                        if signing and not asked:       # anmelden kann nur, wer vorher im Browser war
                            self.why = "strange"
                            break
                        if signing:             # erst jetzt: Eine abgebrochene Anmeldung lässt den alten Zugang in Ruhe
                            try:
                                self.set_key(server, key)
                            except OSError as e:
                                log.error("Koop: Zugang nicht gespeichert (%s)", e.__class__.__name__)
                                self.why = "unsaved"
                                break
                            signing = self.signing = False      # nur hier: Sonst schluckt eine Nachricht auf der alten Verbindung den nächsten Klick auf Anmelden
                            log.info("Koop: angemeldet")
                        elif not online:
                            log.info("Koop: verbunden")
                        online, self.code, self.url, self.why = True, None, None, None
                        self.account = account(m)
                        self.known = self.account["rounds"]
                        self.keep_active()
                        await self.tell()
                        if self.invite:         # nicht hier warten: Die Antwort liest diese Schleife
                            job = asyncio.create_task(self.accept())
                            self.jobs.add(job)
                            job.add_done_callback(self.jobs.discard)
                        if self.share:
                            self.share.wake.set()
                    elif online and self.share and m.get("t") in ("welcome", "state", "ready", "closed"):
                        await self.share.on(m)
                    elif m.get("t") == "login" and signing and not asked:       # je Anmeldung nur ein Browserfenster
                        asked = True
                        if not await self.open_browser(server, m):
                            self.why = "strange"        # nichts mehr lesen: Sonst könnte er die Anmeldung trotzdem noch abschließen
                            break
                    elif type(m.get("ref")) is int and m["ref"] in self.asked:
                        if not self.asked[m["ref"]].done():
                            self.asked[m["ref"]].set_result(m)
                    elif m.get("t") == "error":
                        self.why = m.get("why") if isinstance(m.get("why"), str) else None
                if ws.close_code == REPLACED:
                    self.why = "replaced"
        except (OSError, asyncio.TimeoutError, ConnectionClosed, InvalidHandshake) as e:
            if online or signing:
                log.warning("Koop: Verbindung weg (%s)", e.__class__.__name__)
            if getattr(getattr(e, "rcvd", None), "code", None) == REPLACED:
                self.why = "replaced"
        except Exception:                       # noqa: BLE001 - sonst bliebe die Anmeldung ohne Meldung stehen
            log.exception("Koop: unerwarteter Fehler")
            self.why = "broken"
        finally:
            self.ws = self.account = self.code = self.url = None
            for f in self.asked.values():
                if not f.done():
                    f.set_exception(asyncio.TimeoutError())
            if self.share:
                self.share.gone()
        if not online and not self.why:
            self.why = "offline"
        if signing:                             # gescheitert. Bei einem Abbruch von außen (neu gestartet) kommt es nicht bis hier
            self.signing = False
            self.note = WHY.get(self.why)       # bleibt bis zum nächsten Klick stehen, auch wenn der alte Zugang gleich wieder verbindet
        return online

    async def open_browser(self, server, m):
        url, code = m.get("url"), m.get("code")
        if not (isinstance(url, str) and re.fullmatch(re.escape(server) + r"/login\?s=[\w-]{1,80}", url, re.A) and re.fullmatch(r"[\w-]{4,8}", str(code), re.A)):
            log.error("Koop: Der Server nennt eine fremde Adresse zum Anmelden, sie wird nicht geöffnet")
            return False
        self.url, self.code = url, str(code)
        await self.tell()                       # erst die Zahl zeigen, dann den Browser davor
        try:
            await asyncio.to_thread(self.browser, url)
        except Exception as e:                  # noqa: BLE001 - kein Browser: Der Link steht in den Einstellungen
            log.warning("Koop: Browser lässt sich nicht öffnen (%s)", e.__class__.__name__)
        return True

    def keep_active(self):
        """Gewählte Runden, die es nicht mehr gibt, abwählen."""
        there, s = {r["id"] for r in self.account["rounds"]}, self.setting()
        left = {g: r for g, r in s["active"].items() if r in there}
        if left != s["active"]:
            try:
                self.change(active=left)
            except (OSError, ValueError) as e:
                log.warning("Koop: Einstellung nicht gespeichert (%s)", e.__class__.__name__)
