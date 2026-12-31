"""Anmelden mit Discord für den Koop-Server. Der Hub startet, der Browser am PC bestätigt.

1. Hub -> "login" mit seinem selbst erzeugten Schlüssel. Antwort: Adresse für den Browser und eine Zahl.
2. Browser -> /login?s=...: zeigt dieselbe Zahl, dahinter geht es zu Discord. Ab hier gehört die Anmeldung zu diesem Browser (Cookie).
3. Discord -> /login/discord?code=...&state=...: Der Server fragt Discord, wer das ist, und meldet den Hub an.

Zahl und Cookie verhindern, dass jemand einen Anmeldelink verschickt und danach mit dem Konto des anderen angemeldet ist: Ohne die Seite
mit der Zahl fehlt das Cookie, und die Zahl steht nur im Hub, der angemeldet wird.
Gelesen werden nur Nummer und Name (Scope identify, keine E-Mail). Das Token von Discord wird danach gleich zurückgegeben."""
import asyncio
import base64
import hashlib
import hmac
import html
import json
import logging
import re
import secrets
import time
import urllib.error
import urllib.parse
import urllib.request

log = logging.getLogger("koop")
AUTHORIZE = "https://discord.com/oauth2/authorize"
TOKEN = "https://discord.com/api/oauth2/token"
REVOKE = "https://discord.com/api/oauth2/token/revoke"
ME = "https://discord.com/api/v10/users/@me"
ASK_S = 5                       # je Anfrage an Discord
LOGIN_S = 600                   # so lange gilt eine angefangene Anmeldung
MAX_OPEN = 200                  # angefangene Anmeldungen. Wird es enger, fällt die älteste weg
MAX_EACH, MAX_STARTS = 5, 30    # je Adresse: gleichzeitig offen, angefangen in LOGIN_S
MAX_ADDR = 10_000               # so viele Adressen merken
AT_ONCE = 5                     # Anfragen an Discord gleichzeitig

TEXTS = {
    "de": {"title": "Anmelden", "check": "Steht in Tablet Deck gerade diese Zahl?",
           "warn": "Wenn nicht, schließ diese Seite. Hat dir jemand den Link geschickt, würde er sonst mit deinem Konto angemeldet.",
           "go": "Ja, weiter zu Discord", "kept": "Gespeichert werden deine Discord-Nummer und dein Anzeigename, keine E-Mail. Mitspieler deiner Runden sehen den Namen. "
           "In Tablet Deck kannst du alles wieder löschen.",
           "done": "Angemeldet als {0}. Du kannst diese Seite schließen.", "old": "Diese Anmeldung gilt nicht mehr. Starte sie in Tablet Deck noch einmal.",
           "no": "Abgebrochen. Es wurde nichts gespeichert.", "down": "Discord antwortet gerade nicht. Versuch es in ein paar Minuten noch einmal.",
           "blocked": "Dieses Konto ist hier gesperrt.", "full": "Der Server ist voll. Neue Konten gehen gerade nicht."},
    "en": {"title": "Sign in", "check": "Does Tablet Deck show this number right now?",
           "warn": "If not, close this page. If somebody sent you this link, they would be signed in with your account.",
           "go": "Yes, continue to Discord", "kept": "We store your Discord ID and display name, no email. Players in your rounds see the name. "
           "You can delete everything in Tablet Deck.",
           "done": "Signed in as {0}. You can close this page.", "old": "This sign-in is no longer valid. Start it again in Tablet Deck.",
           "no": "Cancelled. Nothing was stored.", "down": "Discord is not responding. Try again in a few minutes.",
           "blocked": "This account is blocked here.", "full": "This server is full. No new accounts right now."}}
PAGE = """<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Tablet Deck</title>
<style>body{{font:18px/1.5 system-ui,sans-serif;max-width:30em;margin:12vh auto;padding:0 1em;background:#12161c;color:#e8edf2}}b{{display:block;font-size:3em;letter-spacing:.15em}}
a{{display:inline-block;margin:1em 0;padding:.6em 1.2em;border-radius:.4em;background:#5865f2;color:#fff;text-decoration:none}}small{{color:#9fb0c0}}</style>
<h1>{title}</h1>{body}</html>"""


class Login:
    def __init__(self, key, addr):
        self.addr, self.key, self.state, self.code = addr, key, secrets.token_urlsafe(24), f"{secrets.randbelow(10000):04d}"
        self.verifier, self.browser, self.at = secrets.token_urlsafe(48), None, time.monotonic()
        self.done = asyncio.get_running_loop().create_future()       # -> was accept() liefert


def ask(url, data=None, bearer=None):
    """Eine Anfrage an Discord (blockierend) -> Antwort als dict."""
    # Ohne eigene Kennung weist Discord Anfragen von urllib ab
    head = {"User-Agent": "TabletDeckKoop (https://github.com/Naetschie/tablet-deck, 1)", "Accept": "application/json", **({"Authorization": "Bearer " + bearer} if bearer else {})}
    req = urllib.request.Request(url, data=urllib.parse.urlencode(data).encode() if data else None, headers=head)
    with urllib.request.urlopen(req, timeout=ASK_S) as r:
        raw = r.read(100_000)
    return json.loads(raw) if raw.strip() else {}


def clean(name):
    """Anzeigename ohne Steuer- und Richtungszeichen."""
    return "".join(c for c in str(name or "") if c.isprintable()).strip()[:32].strip()


class Logins:
    def __init__(self, url, client, secret, accept):
        self.cookie = "__Host-koop_login" if url.startswith("https") else "koop_login"       # __Host-: Kein anderer Name derselben Domain kann es setzen
        self.url, self.client, self.secret, self.accept = url, client, secret, accept        # accept(Discord-Nummer, Name, Schlüssel) -> Ergebnis, wirft bei Ablehnung
        self.starts = {}                         # Adresse -> [Zahl, seit wann]
        self.open, self.gate = {}, asyncio.Semaphore(AT_ONCE)

    @property
    def ready(self):
        return bool(self.client and self.secret)

    def start(self, key, addr=""):
        """-> (Anmeldung, Adresse für den Browser) oder None: von dort kamen zu viele. Einer allein soll nicht alle anderen verdrängen."""
        at = time.monotonic()
        count = self.starts.get(addr)
        if not count or at - count[1] >= LOGIN_S:
            self.starts.pop(addr, None)
            while len(self.starts) >= MAX_ADDR:
                del self.starts[next(iter(self.starts))]
            count = self.starts[addr] = [0, at]
        if count[0] >= MAX_STARTS:
            return None
        count[0] += 1
        same = [o for o in self.open.values() if o.addr == addr]
        if len(same) >= MAX_EACH:
            self.drop(same[0])
        while len(self.open) >= MAX_OPEN:
            self.drop(next(iter(self.open.values())))
        one = Login(key, addr)
        self.open[one.state] = one
        return one, f"{self.url}/login?s={one.state}"

    def tidy(self):
        """Abgelaufene Adressen vergessen, der Server ruft das alle paar Sekunden auf."""
        at = time.monotonic()
        self.starts = {a: s for a, s in self.starts.items() if at - s[1] < LOGIN_S}

    def drop(self, one):
        self.open.pop(one.state, None)
        one.done.cancel()

    def find(self, state):
        one = self.open.get(state or "")
        return one if one and time.monotonic() - one.at < LOGIN_S else None

    # -------- Seiten: -> (Status, Kopfzeilen, HTML)
    async def page(self, path, head):
        lang = "de" if (head.get("Accept-Language") or "").strip().lower().startswith("de") else "en"
        parts = urllib.parse.urlsplit(path)
        q = {k: v[0] for k, v in urllib.parse.parse_qs(parts.query, max_num_fields=10).items()} if len(parts.query) < 4000 else {}
        cookie = next((c.strip()[len(self.cookie) + 1:] for h in head.get_all("Cookie") for c in h.split(";") if c.strip().startswith(self.cookie + "=")), "")
        if parts.path == "/login":
            return self.first(lang, q, cookie)
        return await self.back(lang, q, cookie)

    def show(self, lang, word, *args, status=200, head=()):
        return status, list(head), PAGE.format(lang=lang, title=TEXTS[lang]["title"], body=f"<p>{html.escape(TEXTS[lang][word].format(*args))}</p>")

    def first(self, lang, q, cookie):
        one = self.find(q.get("s"))
        if not one or one.browser and not hmac.compare_digest(one.browser.encode(), cookie.encode()):
            return self.show(lang, "old", status=410)
        one.browser = one.browser or secrets.token_urlsafe(24)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(one.verifier.encode()).digest()).rstrip(b"=").decode()
        to = AUTHORIZE + "?" + urllib.parse.urlencode({"response_type": "code", "client_id": self.client, "scope": "identify", "state": one.state, "prompt": "consent",
                                                       "redirect_uri": self.url + "/login/discord", "code_challenge": challenge, "code_challenge_method": "S256"})
        t = TEXTS[lang]
        body = (f"<p>{html.escape(t['check'])}</p><b>{one.code}</b><p>{html.escape(t['warn'])}</p><a rel=\"noreferrer\" href=\"{html.escape(to)}\">{html.escape(t['go'])}</a>"
                f"<p><small>{html.escape(t['kept'])}</small></p>")
        safe = "; Secure" if self.url.startswith("https") else ""
        return 200, [("Set-Cookie", f"{self.cookie}={one.browser}; Path=/; Max-Age={LOGIN_S}; HttpOnly; SameSite=Lax{safe}")], PAGE.format(lang=lang, title=t["title"], body=body)

    async def back(self, lang, q, cookie):
        one = self.find(q.get("state"))
        if not one or not one.browser or not hmac.compare_digest(one.browser.encode(), cookie.encode()) or q.get("iss", "https://discord.com") != "https://discord.com":
            return self.show(lang, "old", status=410)
        del self.open[one.state]                 # jeder Rückweg gilt nur einmal
        word, name = "down", ""
        try:
            if "code" not in q:
                word = "no"
                raise LookupError
            async with self.gate:
                number, name = await asyncio.to_thread(self.who, q["code"], one.verifier)
            result = self.accept(number, name, one.key)
        except (OSError, ValueError, KeyError, TypeError) as e:      # nie die Adresse oder Antwort ins Log: darin stehen Schlüssel
            log.warning("Discord-Anmeldung gescheitert: %s %s", e.__class__.__name__, getattr(e, "code", ""))
        except LookupError:
            pass                                 # im Browser abgelehnt
        except Exception as e:                   # noqa: BLE001 - abgelehnt (gesperrt, voll) oder unerwartet
            word = str(e) if str(e) in ("blocked", "full") else "down"
            if word == "down":
                log.exception("Anmelden gescheitert")
        else:
            if not one.done.done():
                one.done.set_result(result)
            return self.show(lang, "done", name)
        finally:                                 # auch, wenn der Browser weg ist oder die Zeit um: Der Hub soll nicht weiter warten
            if not one.done.done():
                one.done.set_exception(Failed(word))
                one.done.exception()             # wartet niemand mehr darauf, soll das nicht im Log stehen
        return self.show(lang, word, status=200 if word == "no" else 503)

    def who(self, code, verifier):
        """Blockierend: Code gegen (Discord-Nummer, Name) tauschen."""
        app = {"client_id": self.client, "client_secret": self.secret}
        token = ask(TOKEN, {**app, "grant_type": "authorization_code", "code": code, "redirect_uri": self.url + "/login/discord", "code_verifier": verifier})["access_token"]
        try:
            me = ask(ME, bearer=token)
        finally:
            try:
                ask(REVOKE, {**app, "token": token, "token_type_hint": "access_token"})
            except (OSError, ValueError):
                pass                             # läuft sonst nach ein paar Tagen von selbst ab
        if not re.fullmatch(r"\d{5,25}", str(me["id"])):
            raise ValueError("id")
        return str(me["id"]), clean(me.get("global_name")) or clean(me.get("username")) or "Spieler"


class Failed(Exception):
    """Anmeldung nicht zustande gekommen, der Text ist ein Kurzwort: no, down, blocked, full."""
