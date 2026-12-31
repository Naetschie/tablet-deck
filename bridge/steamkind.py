"""Art eines Spiels über die Tags bei Steam: Survival, Aufbau/Strategie oder Rollenspiel.

Jedes Spiel wird einmal nachgeschlagen, sobald Keep.kind() seine Art zum ersten Mal braucht; bis zur Antwort und ohne Netz gilt die Namensliste in
keep.py. Bei Steam-Spielen geht nur die App-ID hinaus, sonst der Name. Abschalten: config.json "steam_kinds": false (Editor, Einstellungen).
Ablage: gemerkt/spielarten.json {"<spiel>": {"name", "appid", "kind", "tags", "t"}}, "kind": null = bei Steam nicht gefunden oder ohne Tags.
Im Netz ist nur run() unterwegs (Task des Hubs), lookup() blockiert und läuft deshalb im Hilfs-Thread."""
import asyncio
import http.client
import json
import logging
import os
import time
import unicodedata
import urllib.request
from pathlib import Path
from urllib.parse import urlencode

from .mapgenie import EDITION

log = logging.getLogger("spielart")
SEARCH = "https://store.steampowered.com/api/storesearch/"
ITEMS = "https://api.steampowered.com/IStoreBrowseService/GetItems/v1/"
TAGS = "https://store.steampowered.com/tagdata/populartags/english"
KINDS = "strategy", "survival", "rpg"
BUILD = {"Strategy", "City Builder", "Colony Sim"}
CRAFT, SURVIVE = "Open World Survival Craft", "Survival"
FIRST = 5                       # so viele der stärksten Tags zählen
MAX_BODY = 4 * 1024 * 1024
RETRY_S = 1800                  # ohne Netz: so lange ruht die Suche
BAD_S = 86400                   # unverständliche Antwort: so lange ruht nur dieses Spiel, sonst hielte es alle anderen auf
PAUSE_S = 2                     # zwischen zwei Spielen


def rule(tags):
    """Tags (der stärkste zuerst) -> Art. Aufbau zuerst, denn Frostpunk hat auch Survival."""
    top = set(tags[:FIRST])
    return "strategy" if top & BUILD else "survival" if CRAFT in tags or SURVIVE in top else "rpg"


def short(name):
    """Name ohne ™ und ohne Zusatz wie „PC Edition“."""
    name = "".join(c for c in name if c not in "™®©").strip()
    return EDITION.sub("", name).strip() or name


def key(name):
    """Zum Vergleichen: ohne Zusatz, Sonderzeichen, Akzente und Großschreibung."""
    return "".join(c for c in unicodedata.normalize("NFKD", short(name)).casefold() if c.isalnum())


def fetch(url, params=None, urlopen=urllib.request.urlopen):
    with urlopen(urllib.request.Request(url + ("?" + urlencode(params) if params else ""), headers={"User-Agent": "Mozilla/5.0"}), timeout=10) as r:
        return json.loads(r.read(MAX_BODY))


def search(name, get=fetch):
    """App-ID des Spiels mit genau diesem Namen oder None: Ähnliche gelten nicht, sonst wird aus Minecraft „Minecraft Dungeons II“."""
    want = key(name)
    for term in dict.fromkeys((name, short(name))) if want else ():
        for x in get(SEARCH, {"term": term, "l": "english", "cc": "DE"})["items"]:
            if x["type"] == "app" and key(x["name"]) == want:
                return int(x["id"])
    return None


def tag_names(get=fetch):
    names = {t["tagid"]: t["name"] for t in get(TAGS)}
    if missing := (BUILD | {CRAFT, SURVIVE}) - set(names.values()):      # umbenannt: Sonst wäre still alles ein Rollenspiel
        raise ValueError(f"Tags fehlen: {sorted(missing)}")
    return names


def tags_of(appid, names, get=fetch):
    """Tags eines Spiels, der stärkste zuerst; leer, wenn Steam es nicht (mehr) kennt."""
    ask = {"ids": [{"appid": appid}], "context": {"language": "english", "country_code": "DE"}, "data_request": {"include_tag_count": 20}}
    items = get(ITEMS, {"input_json": json.dumps(ask)})["response"]["store_items"]
    tags = next((x.get("tags", []) for x in items if x.get("appid") == appid), [])
    return [names.get(t["tagid"], f"#{t['tagid']}") for t in sorted(tags, key=lambda t: -t["weight"])]


class SteamKinds:
    def __init__(self, bridge, path, get=fetch, pause=PAUSE_S, clock=time.monotonic):
        self.bridge, self.path, self.get, self.pause, self.clock = bridge, Path(path), get, pause, clock
        self.on_change = None    # async (spiel): Antwort ist da
        self.queue, self.wake = [], asyncio.Event()
        self.quiet = float("-inf")               # nach einem Fehler bis dahin nichts fragen
        self.bad = {}            # Spiel -> bis dahin nicht fragen
        self.names = None        # Tag-Nummer -> Name, einmal je Lauf des Hubs
        self.data = self.load()

    def load(self):
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
            return {g: e for g, e in d.items() if isinstance(e, dict) and e.get("kind", "") in (None, *KINDS)}
        except FileNotFoundError:
            pass
        except (OSError, ValueError, AttributeError) as e:
            log.warning("spielarten.json nicht lesbar (%s), die Spiele werden neu nachgeschlagen", e.__class__.__name__)
        return {}

    def save(self):
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            log.warning("spielarten.json nicht gespeichert (%s), nach dem nächsten Start wird neu gefragt", e.__class__.__name__)

    def on(self):
        """Ab Werk an. Steht etwas Unverständliches in der config.json, bleibt es aus."""
        return self.bridge.cfg.get("steam_kinds") in (None, True)

    def of(self, gid):
        """Art laut Steam oder None (unbekannt, aus). Fehlt die Antwort noch, wird sie im Hintergrund geholt."""
        g = self.bridge.profiles.game(gid) if self.on() else None
        if not g:
            return None
        e, appid = self.data.get(gid), g.get("steam")
        if e and (not appid or appid == e.get("appid")):
            return e["kind"]
        if gid not in self.queue and self.clock() >= max(self.quiet, self.bad.get(gid, self.quiet)):
            self.queue.append(gid)
            self.wake.set()
        return e["kind"] if e else None

    def lookup(self, name, appid):
        """Blockiert. Netzfehler werfen, dann wird nichts gespeichert."""
        appid = appid or search(name, self.get)
        if appid and not self.names:
            self.names = tag_names(self.get)
        tags = tags_of(appid, self.names, self.get) if appid else []
        return {"name": name, "appid": appid, "kind": rule(tags) if tags else None, "tags": tags, "t": int(time.time())}

    async def run(self):
        while True:
            await self.wake.wait()
            await self.step()
            if self.queue:
                await asyncio.sleep(self.pause)
            else:
                self.wake.clear()

    async def step(self):
        """Ein Spiel nachschlagen. Es bleibt bis zur Antwort in der Schlange, damit es nicht doppelt hineinkommt."""
        gid = self.queue[0] if self.queue else None
        g = self.bridge.profiles.game(gid) if gid and self.on() else None
        try:
            if g:
                e = await asyncio.get_running_loop().run_in_executor(None, self.lookup, g["name"], g.get("steam"))
                self.data[gid] = e
                self.save()
                log.info("Spielart %s: %s", gid, e["kind"] or "bei Steam nicht gefunden")
        except (OSError, http.client.HTTPException, json.JSONDecodeError, UnicodeDecodeError) as e:      # kein Netz, Anmeldeseite im WLAN, Wartung
            log.info("Steam (%s): %s, nächster Versuch in %d min", gid, e.__class__.__name__, RETRY_S // 60)
            self.quiet = self.clock() + RETRY_S
            self.queue.clear()
            return
        except Exception as e:  # noqa: BLE001 - Antwort anders als erwartet
            log.warning("Steam (%s): Antwort nicht verstanden (%s)", gid, e.__class__.__name__)
            self.bad[gid], g = self.clock() + BAD_S, None
        self.queue[:1] = []
        if g and self.on_change:
            try:
                await self.on_change(gid)
            except Exception as e:  # noqa: BLE001 - z. B. Liste gerade gesperrt; die nächste Änderung zeigt es
                log.warning("Spielart nicht angezeigt: %s", e.__class__.__name__)

    def retry(self):
        """Gerade eingeschaltet: nicht auf das Ende der Ruhezeit warten."""
        self.quiet = float("-inf")
        self.bad.clear()
