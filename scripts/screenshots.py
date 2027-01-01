"""Bilder für die Doku neu erzeugen, je Sprache: docs/bilder/ (Deutsch) und docs/bilder/en/ (Englisch).

    python scripts/screenshots.py [--lang de|en] [Name ...]     ohne Angabe alle Bilder in allen Sprachen

Braucht Chrome oder Edge (unsichtbar, eigenes Profil), aber keinen laufenden Hub: Das Skript startet einen eigenen in einem
Temp-Ordner auf Port 8799 (ohne Tablet, ohne eigene Panels und Einstellungen). Name „tablet“: nur tablet-*.png (nicht für Deutsch). Die Editor-Bilder
zeigen die Tasten aus der Star-Citizen-Installation dieses PCs, falls vorhanden.

Das Hologramm ist ein hier berechnetes, frei erfundenes Schiff: Modelle aus dem Spiel gehören nie ins Repo. Auch das Spiel in spiel-*.png ist erfunden (demo_game.py). Die
Herstellerfarben kommen aus der eigenen Einrichtung (tools/sc/makers.json, nie im Repo), ohne sie gelten Ersatzfarben.
docs/bilder/tablet-*.png (Deutsch) entstehen von Hand: Bildschirmfotos vom Tablet, Inhalt durch Beispiele ersetzt. Für andere
Sprachen nimmt tablets() daraus nur die Leiste und die Karte und setzt Beschriftung und Seiteninhalt neu ein.
Die Beispiel-Panels in profiles/ sind deutsch beschriftet; ihre Übersetzung nur für die Bilder: scripts/screenshots.<sprache>.json.
"""
import asyncio
import base64
import io
import json
import math
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets
from PIL import Image, ImageDraw, ImageEnhance, ImageFont
from websockets.asyncio.server import serve as ws_serve

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bridge import __main__ as hub, i18n, keep, starcitizen, themes  # noqa: E402
from bridge.generate import draft  # noqa: E402
import demo_game  # noqa: E402

OUT = ROOT / "docs" / "bilder"
HUB_PORT, PORT = 8799, 9333
HUB = f"http://127.0.0.1:{HUB_PORT}"
NO_COVER = "text/plain", b""      # Spiele-Cover sind fremde Bilder: Initialen zeigen
HUD = {"surface": "hud", "accent": "cyan"}
TABLET, PHONE = (1152, 800, 1), (412, 860, 1.5)
# Name -> (Adresse, Größe, Spiel im Panel-Client, Nummer der Seite dort)
SHOTS = {
    "panel-kampf": ("/sc/?demo=kampf", TABLET),
    "panel-flug": ("/sc/?demo=flug", TABLET),
    "panel-start": ("/sc/?demo=landung", TABLET),
    "panel-industrie": ("/sc/?demo=mining", TABLET),
    "panel-fuss": ("/sc/?demo=fuss", TABLET),
    "panel-handy": ("/sc/?demo=kampf", PHONE),
    "panel-dayz": ("/", TABLET, "dayz", 0),
    "panel-dayz-fahrzeug": ("/", TABLET, "dayz", 2),
    "panel-stalker2": ("/", TABLET, "stalker2", 0),
}
GAME_SIZE = (866, 602, 1.3303)      # Pixeldichte des Tablets
# Spiel-Ansicht mit erfundenem Spiel (demo_game.py): was vor dem Bild angetippt wird
GAME_VIEWS = {
    "spiel-uebersicht": "0",
    "spiel-rezepte": "document.querySelector('[data-tab=craft]').click()",
    "spiel-kisten": "document.querySelector('[data-tab=chest]').click(); document.querySelectorAll('#list .row')[0].click(); setTimeout(() => [...document.querySelectorAll('.thing')].find(x => /Holz|Wood/.test(x.textContent)).click(), 200)",
}
# dasselbe in einer Runde mit ausgedachten Mitspielern (demo_game.coop)
PRESS = "[...document.querySelectorAll('button')].find(x => /^(%s)$/.test(x.textContent)).click()"
COOP_VIEWS = {
    "teilen-kisten": "document.querySelector('[data-tab=chest]').click(); document.querySelectorAll('#list .box')[2].click()",
    "teilen-frueher": "document.querySelector('[data-tab=chest]').click(); document.querySelectorAll('#list .box')[2].click(); " + PRESS % "Früher|Earlier",
    "teilen-rucksaecke": "document.querySelector('[data-tab=chest]').click(); " + PRESS % "Rucksäcke|Backpacks",
    "teilen-verteilen": "document.querySelector('[data-tab=chest]').click(); " + PRESS % "Tauschen|Swap" + "; for (const i of %s) document.querySelector(`.choice img[src$='/kiste-${i}.jpg']`).parentNode.click()" % demo_game.PICKED,
    "teilen-stellen": "document.querySelector('[data-tab=kept]').click()",
}
GAME_VIEWS.update(COOP_VIEWS)
SHOTS.update({name: ("/merken/", GAME_SIZE) for name in GAME_VIEWS})
# Seiteninhalt für tablets(), landet nur im Temp-Ordner
PARTS = {"start": ("/start/", (1152, 737, 1)), "stats": ("/stats/", TABLET), 
         "touchpad": ("/touchpad/", GAME_SIZE), "ton": ("/ton/", (359, 540, 1.33))}
NOW = int(time.time())


def web(lang):
    """Beispiele für die Startseite der Web-Kachel, nie der echte Verlauf."""
    de = lang == "de"
    wiki = f"https://{lang}.wikipedia.org/"
    return {"bookmarks": [{"url": "https://github.com/Naetschie/tablet-deck", "title": "Tablet Deck auf GitHub" if de else "Tablet Deck on GitHub"},
                          {"url": wiki, "title": "Wikipedia"}, {"url": "https://www.openstreetmap.org/", "title": "OpenStreetMap"}],
            "sent": [{"url": "https://github.com/opentrack/opentrack", "title": "opentrack", "time": NOW - 600}],
            "history": [{"url": wiki + "wiki/Head-up-Display", "title": ("Head-up-Display" if de else "Head-up display") + " – Wikipedia",
                         "time": NOW - 1500}, {"url": "https://lucide.dev/", "title": "Lucide Icons", "time": NOW - 7300}]}


def messages(lang):
    """Was der Hub den Seiten Ton und PC-Werte schicken würde: erfundene Namen und Werte."""
    names = ["Browser", "Spiel", "Sprachchat", "Musik"] if lang == "de" else ["Browser", "Game", "Voice chat", "Music"]
    out = [{"t": "volume", "v": .6, "mute": False},
           {"t": "mixer", "sessions": [{"k": str(i), "name": n, "v": v, "mute": False} for i, (n, v) in enumerate(zip(names, (.8, 1, .7, .45)))],
            "devices": [{"id": "a", "name": "Lautsprecher" if lang == "de" else "Speakers"}], "default": "a"}]
    clocks = [4900, 4700, 4700, 4700, 4800, 4800, 3000, 1600, 700, 500, 1100, 900]
    meta = {f"cpu.clock.{i}": {"name": f"{'P' if i < 8 else 'E'}-Kern {i}", "unit": "MHz"} for i in range(12)}
    meta.update({f"fan.{i}": {"name": n, "unit": "U/min"} for i, n in enumerate(["CPU-Lüfter", "Systemlüfter 1", "Systemlüfter 2", "Systemlüfter 3"])})
    meta.update({"ram.used": {"name": "RAM", "unit": "MB", "min": 0, "max": 65536}, "gpu.vram.used": {"name": "VRAM", "unit": "MB", "min": 0, "max": 16384}})
    for i in range(61):
        wave = math.sin(i / 3) + math.sin(i / 1.3) * .6
        out.append({"t": "stats", "sources": {}, "meta": i18n.fields(meta, "name", "unit"), "values": {
            "cpu.load": 34 + 9 * wave, "cpu.temp.package": 58, "cpu.temp.core_max": 61, "cpu.power.package": 74,
            "gpu.load": 71 + 11 * math.sin(i / 4) + 4 * wave, "gpu.temp": 63, "gpu.clock.core": 2520, "gpu.clock.mem": 10501, "gpu.power": 212,
            "gpu.temp.mem": 70, "gpu.vram.used": 7372, "gpu.load.memctl": 38, "gpu.pcie.rx": 1843, "gpu.fan1": 1240, "gpu.fan2": 1235,
            "fps.displayed": 117, "fps.frametime": 8.5, "ram.used": 24166, "ram.total": 65536, "net.down": 2400 + 1500 * wave, "net.up": 310,
            "net.total_down": 1229, "volt.12v": 12.1, "volt.5v": 4.99, "volt.3v3": 3.28, "volt.dram": 1.352,
            "fan.0": 879, "fan.1": 1081, "fan.2": 1140, "fan.3": 1104, **{f"cpu.clock.{n}": c for n, c in enumerate(clocks)}}})
    return out


MAKERS = {
    "RSI": "Roberts Space Industries", "DRAK": "Drake Interplanetary", "AEGS": "Aegis Dynamics", "ANVL": "Anvil Aerospace",
    "ORIG": "Origin Jumpworks", "CRUS": "Crusader Industries", "MISC": "MISC", "ARGO": "Argo Astronautics", "BANU": "Banu",
    "CNOU": "Consolidated Outland", "ESPR": "Esperia", "GAMA": "Gatac Manufacture", "GREY": "Grey's Market",
    "GRIN": "Greycat Industrial", "KRIG": "Kruger Intergalaktik", "MRAI": "Mirai", "TMBL": "Tumbril", "VNCL": "Vanduul",
    "XNAA": "Aopoa",
}
SHOTS.update({f"hersteller/{code.lower()}": (f"/sc/?demo=flug&maker={code}", TABLET) for code in MAKERS})
SHOTS.update({name: ("/editor/", (1600, 1000, 1)) for name in ("editor-layout", "editor", "editor-automatisch")})   # zuletzt, siehe editor_panel


def loft(rings, seg=20, power=2.6):
    """Körper aus Querschnitten: [(z, x, y, halbe Breite, halbe Höhe)], Ecken weich (Superellipse)."""
    v, f = [], []
    for z, x, y, a, b in rings:
        for i in range(seg):
            c, s = math.cos(2 * math.pi * i / seg), math.sin(2 * math.pi * i / seg)
            v.append((x + a * math.copysign(abs(c) ** (2 / power), c), y + b * math.copysign(abs(s) ** (2 / power), s), z))
    for r in range(len(rings) - 1):
        for i in range(seg):
            p, q = r * seg + i, r * seg + (i + 1) % seg
            f += [(p, p + seg, q), (q, p + seg, q + seg)]
    for start, turn in ((0, 1), ((len(rings) - 1) * seg, -1)):
        f += [(start, start + i, start + i + 1)[::turn] for i in range(1, seg - 1)]
    return v, f


def wing(root, tip):
    """Flügel zwischen zwei Profilen (x, y, z hinten, z vorn, Dicke); eigene Punkte je Fläche = harte Kanten."""
    v, f = [], []
    a, b = [[(x, y, z0), (x, y + d, z0 * .6 + z1 * .4), (x, y, z1), (x, y - d, z0 * .6 + z1 * .4)] for x, y, z0, z1, d in (root, tip)]
    for quad in [(a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]) for i in range(4)] + [tuple(b)]:
        n = len(v)
        v += quad
        f += [(n, n + 1, n + 2), (n, n + 2, n + 3)]
    return v, f


def ship():
    parts = [loft([(-.62, 0, 0, .1, .07), (-.5, 0, .01, .17, .11), (-.1, 0, .01, .19, .12), (.25, 0, 0, .14, .1),
                   (.6, 0, -.02, .085, .065), (.95, 0, -.04, .02, .02)]),
             loft([(.1, 0, .1, .05, .02), (.2, 0, .12, .08, .05), (.38, 0, .09, .07, .045), (.55, 0, .04, .03, .02)])]
    for s in (-1, 1):
        parts += [loft([(-.85, s * .3, 0, .06, .06), (-.8, s * .3, 0, .085, .085), (-.4, s * .3, 0, .09, .09),
                        (-.05, s * .3, 0, .065, .07), (.02, s * .3, 0, .04, .045)]),
                  wing((s * .15, 0, -.5, .3, .035), (s * .85, -.06, -.62, -.28, .01)),
                  wing((s * .3, .06, -.8, -.45, .015), (s * .42, .32, -.95, -.75, .006)),
                  wing((s * .1, -.01, .45, .68, .015), (s * .33, -.03, .4, .5, .005)),
                  loft([(-.7, s * .85, -.06, .025, .025), (-.2, s * .85, -.06, .03, .03), (.02, s * .85, -.06, .008, .008)])]
    v, f = [], []
    for pv, pf in parts:
        f += [tuple(i + len(v) for i in t) for t in pf]
        v += pv
    v = [(-x, y, -z) for x, y, z in v]      # Nase links, wie die Modelle aus dem Spiel
    return struct.pack("<II", len(v), len(f)) + b"".join(struct.pack("<3f", *p) for p in v) + b"".join(
        struct.pack("<3I", *t) for t in f)


# Nur in der Seite: Demo-Schiffe bekommen das Hologramm; eine nachgestellte Verbindung statt des Hubs (keine Kopplung
# nötig, nichts wird gesendet).
INJECT = """(() => {
  let live;
  Object.defineProperty(window, "SCLive", { get: () => live, set: v => { live = v;
    for (const s of Object.values(v.scenarios)) if (s.v["ship.name"]) { s.v["ship.class"] = "DEMO"; s.v["ship.holo"] = "demo"; }
    const code = (/hersteller=1&maker=([A-Z]+)/.exec("%s") || [])[1], names = %s;
    if (code) { v.makers[code] = ["%s", names[code]]; setTimeout(() => v.demoMaker(code), 0); } } });
  window.WebSocket = class { constructor() { this.readyState = 1; setTimeout(() => { this.onopen && this.onopen();
      this.onmessage && this.onmessage({ data: '{"t":"hello"}' }); }, 50);
      setTimeout(() => { const now = Date.now, list = %s; let left = list.filter(m => m.t === "stats").length;
        for (const m of list) { if (m.t === "stats") { left--; Date.now = () => now() - left * 1000; } this.onmessage({ data: JSON.stringify(m) }); }
        Date.now = now; }, 1200); }
    send(s) { const a = %s[JSON.parse(s).t]; if (a) this.onmessage({ data: JSON.stringify(a) }); } close() {} };
  const game = %s; if (game) localStorage.setItem("game", game);
  document.addEventListener("DOMContentLoaded", () => { const s = document.createElement("style");
    s.textContent = ".mk-demo-btn{display:none!important}"; document.head.appendChild(s); });
})();"""


TAB = "document.querySelectorAll('#tabs button, #tabs .tab')[%d].click()"


class Page:
    """Kleine DevTools-Verbindung. serve: Funktion(Pfad) -> (Typ, Daten) oder None (dann antwortet der Hub)."""

    def __init__(self, ws, serve):
        self.ws, self.serve, self.n = ws, serve, 0

    async def send(self, method, **params):
        self.n += 1
        await self.ws.send(json.dumps({"id": self.n, "method": method, "params": params}))
        return self.n

    async def __call__(self, method, **params):
        want = await self.send(method, **params)
        while True:
            m = await self.event()
            if m.get("id") == want:
                if "error" in m:
                    raise RuntimeError(f"{method}: {m['error']}")
                return m["result"]

    async def event(self):
        m = json.loads(await self.ws.recv())
        if m.get("method") == "Fetch.requestPaused":
            q = m["params"]
            hit = self.serve(q["request"]["url"][len(HUB):])
            if hit is None:
                await self.send("Fetch.continueRequest", requestId=q["requestId"])
            else:
                await self.send("Fetch.fulfillRequest", requestId=q["requestId"], responseCode=200, body=base64.b64encode(
                    hit[1]).decode(), responseHeaders=[{"name": "Content-Type", "value": hit[0]}])
        return m

    async def wait(self, seconds):
        try:
            async with asyncio.timeout(seconds):
                while True:
                    await self.event()
        except TimeoutError:
            pass


KEYS = i18n.LABELS + ("section",)


def translated(obj, table):
    if isinstance(obj, dict):
        return {k: table.get(v, v) if k in KEYS and isinstance(v, str) else translated(v, table) for k, v in obj.items()}
    return [translated(x, table) for x in obj] if isinstance(obj, list) else obj


def make_hub(root, lang):
    """Eigener Hub in root: nur mitgelieferte Dateien und Beispiel-Panels, keine Einstellungen und Schlüssel dieses PCs."""
    for name in ("panels", "templates", "profiles/dayz", "profiles/stalker2", "tools/sc"):
        if (ROOT / name).is_dir():
            shutil.copytree(ROOT / name, root / name)
    (root / "dashboards").mkdir()
    for name in ("dashboards/deck.json", "games.json", "launcher.example.json"):
        shutil.copyfile(ROOT / name, root / name)
    i18n.set_lang(lang)
    extra = ROOT / "scripts" / f"screenshots.{lang}.json"
    if extra.is_file():
        table = json.loads(extra.read_text(encoding="utf-8"))
        for f in (root / "profiles").glob("*/*.json"):
            f.write_text(json.dumps(i18n.labels(translated(json.loads(f.read_text(encoding="utf-8")), table), KEYS)), encoding="utf-8")
    games = json.loads((root / "games.json").read_text(encoding="utf-8"))
    games["games"].append({"id": "dayz", "name": "DayZ", "exe": ["DayZ_x64.exe"]})
    (root / "games.json").write_text(json.dumps(games), encoding="utf-8")
    hub.ROOT = root
    hub.Keep = lambda bridge: keep.Keep(bridge, root / "gemerkt")       # sonst räumt er beim Start im echten Ordner auf
    b = hub.Bridge({"output": "keyboard", "port": HUB_PORT, "language": lang})
    b.request_theme = lambda request: HUD if "deck" in request.path or "default" in request.path else themes.DEFAULT
    return b


def editor_panel(bridge):
    """Beispiel für den Editor: aus der Vorlage Cockpit. Erst dafür, sonst zeigt Cockpit Live den Knopf „Panels“."""
    f = hub.ROOT / "profiles" / "star-citizen" / "cockpit.json"
    if not f.exists():
        layout, _report, _source = draft(hub.ROOT, bridge.profiles.game("star-citizen"), "cockpit", None, "areas", False)
        f.parent.mkdir()
        f.write_text(json.dumps(i18n.labels(layout)), encoding="utf-8")
        bridge.profiles.scan()


def editor_layout(bridge, lang):
    """Beispiel für den Reiter „Layout“: ein eigener Reiter neben den eingebauten."""
    def lay(*f):
        return {"split": "A", "width": "m", "height": "auto", "fields": list(f), "zoom": [100, 75, 100]}
    bridge.keep.layouts.set("dayz", None, {"tabs": [{"id": "main", "layout": None}, {"id": "kept", "off": True}, {"id": "u1", "name": "Farmen" if lang == "de" else "Farming",
                                                          "icon": "star", "layout": lay("map", "craft", "quests")}]})
    bridge.devices.data["beispiel"] = {"name": "Tablet", "main": True, "size": [866, 602]}


# Editor: eine Taste auswählen (nur im Bild, gesendet wird nichts) bzw. den Dialog öffnen
SELECT = """(() => { const c = document.querySelectorAll(".tv-stage .key, .tv .key, main .key"), b = [...c].find(x => /^(G-Schutz|G-safe)/.test(
  x.textContent.trim())), r = b.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; })()"""
AUTO = "document.getElementById('genPanel').click()"


async def shoot(shots, lang, out_dir, bridge):
    model = ship()
    round_, answers = demo_game.coop(lang)
    msgs = messages(lang)
    pictures = {f"/gemerkt/{demo_game.GAME}/{k}": v for k, v in demo_game.files(lang, font).items()}
    if not starcitizen.load_makers(ROOT):
        print("Hinweis: keine Herstellerfarben aus dem Spiel, es gelten Ersatzfarben")

    def serve(path):
        if path.startswith("/holo/"):
            return "application/octet-stream", model
        if path in pictures:
            return "image/jpeg", pictures[path]
        if path == "/api/web":
            return "application/json", json.dumps(web(lang)).encode()
        if path.startswith("/profiles/star-citizen/"):     # Beispiel ohne Lücken, welche Tasten hier auch belegt sind
            key = path[len("/profiles/"):].split(".json")[0]
            return "application/json", json.dumps(dict(bridge.profiles.get(key)["layout"], unmapped=[], bindings={})).encode()
        if path.startswith("/lib/theme.css"):      # Ersatzfarben aus dem Repo, nicht die aus dem Spiel
            return "text/css", themes.css_for(path, HUD).encode()
        return None

    for name, (path, (w, h, scale), *game) in shots.items():
        edit = path == "/editor/"
        if edit:
            editor_panel(bridge)
            editor_layout(bridge, lang)
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT")
        tab = json.load(urllib.request.urlopen(req, timeout=5))
        async with websockets.connect(tab["webSocketDebuggerUrl"], max_size=None) as ws:
            page = Page(ws, serve if path.startswith(("/sc/", "/start/", "/stats/", "/merken/")) else lambda path: NO_COVER if path.endswith("/cover") else None)
            await page("Page.enable")
            await page("Fetch.enable", patterns=[{"urlPattern": "*/holo/*"}, {"urlPattern": "*/api/web"}, {"urlPattern": "*/lib/theme.css*"}, {"urlPattern": "*/profiles/star-citizen/*"},
                                                {"urlPattern": "*/games/*/cover"}, {"urlPattern": "*/gemerkt/*"}])
            await page("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)
            if path == "/touchpad/":       # wie die Launcher-App, sonst zeigt die Seite den Ton-Knopf für ältere Fassungen
                await page("Emulation.setUserAgentOverride", userAgent="Mozilla/5.0 Android TabletDeck/9.0")
            await page("Emulation.setLocaleOverride", locale={"en": "en-US"}.get(lang, lang))
            if not edit:
                await page("Page.addScriptToEvaluateOnNewDocument", source=INJECT % (
                    "hersteller=1&" + path.split("&")[-1] if name.startswith("hersteller/") else "", json.dumps(dict(MAKERS, KRIG="Kruger Intergalactic") if lang == "en" else MAKERS),
                    "Beispielschiff" if lang == "de" else "Sample ship",
                    json.dumps(msgs if path in ("/stats/", "/ton/") else [round_ if name in COOP_VIEWS else demo_game.state(lang)] if name in GAME_VIEWS else []),
                    json.dumps({"ping": {"t": "pong"}, **answers}), json.dumps(game[0] if game else None)))
            await page.send("Page.navigate", url=HUB + path + (
                f"#k={bridge.editor_token}&tab=" + ("layout&game=dayz" if name == "editor-layout" else "panels") if edit else ""))
            await page.wait(2.5)
            if name == "editor":
                r = await page("Runtime.evaluate", expression=SELECT, returnByValue=True)
                if "exceptionDetails" in r:
                    raise SystemExit("editor: Taste zum Auswählen nicht gefunden")
                x, y = r["result"]["value"]
                for kind in ("mousePressed", "mouseReleased"):
                    await page("Input.dispatchMouseEvent", type=kind, x=x, y=y, button="left", clickCount=1)
                await page.wait(.6)
            if name in GAME_VIEWS:             # die Karte zeichnet am Tablet der Launcher hinter die Seite
                await page("Runtime.evaluate", expression=GAME_VIEWS[name] + f""";
                    document.getElementById("mapbox").textContent = "";
                    document.getElementById("mapbox").style.background = "linear-gradient(to left, var(--bg), transparent 48px), url(/gemerkt/{demo_game.GAME}/karte{"-runde" if name in COOP_VIEWS else ""}.jpg) left top / cover";""")
                await page.wait(1)
            if name == "editor-layout":
                await page("Runtime.evaluate", expression="document.querySelector('#layTabs [data-id=u1]').click()")
                await page.wait(.4)
            if name == "editor-automatisch":
                await page("Runtime.evaluate", expression=AUTO)
                await page.wait(2)
            if len(game) > 1 and game[1]:
                r = await page("Runtime.evaluate", expression=TAB % game[1])
                if "exceptionDetails" in r:
                    raise SystemExit(f"{name}: Seite {game[1]} gibt es nicht")
                await page.wait(.6)
            png = await page("Page.captureScreenshot", format="png")
            out = out_dir / f"{name}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            im = Image.open(io.BytesIO(base64.b64decode(png["data"]))).convert("RGB")
            if name not in ("spiel-uebersicht", "teilen-stellen"):         # die Karte braucht mehr Farben
                im = im.quantize(256, dither=Image.Dither.NONE)
            im.save(out, optimize=True)
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/close/{tab['id']}", timeout=5).read()
        print(lang, name)


HINT = {"en": "Enter an address or send one from the PC"}       # Adresszeile der Web-Kachel, wie Txt.java


def font(size, weight):
    f = ImageFont.truetype(str(ROOT / "web" / "lib" / "fonts" / "inter-latin-var.woff2"), size)
    f.set_variation_by_axes([weight])
    return f


def relabel(im, box, text, size, weight, center=True):
    """Text in box durch text ersetzen; Farben aus dem Bild (Grund = Ecke oben links, Schrift = hellster Punkt)."""
    part = im.crop(box)
    ink = max(part.getcolors(part.width * part.height), key=lambda c: sum(c[1]))[1]
    d = ImageDraw.Draw(im)
    d.rectangle((box[0], box[1], box[2] - 1, box[3] - 1), fill=part.getpixel((0, 0)))
    y = (box[1] + box[3]) / 2
    d.text(((box[0] + box[2]) / 2 if center else box[0], y), text, ink, font(size, weight), anchor="mm" if center else "lm")


def rail(name, first, step, x=0, y=0):
    im = Image.open(OUT / f"tablet-{name}.png").convert("RGB")
    for i, title in enumerate(("Bildschirm", "Web", "Panel", "Karten", "PC-Werte")):
        cy = y + first + i * step
        relabel(im, (x + 14, cy - 10, x + 114, cy + 11), i18n.labels({"title": title})["title"], 15, 520)
    return im


def tablets(lang, out_dir, parts):
    """Tablet-Bilder für eine andere Sprache: Leiste aus dem deutschen Bild, Inhalt neu."""
    def part(name, base=parts):
        return Image.open(base / f"{name}.png").convert("RGB")

    def rounded(size, r):
        m = Image.new("L", size, 0)
        ImageDraw.Draw(m).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), r, fill=255)
        return m

    im = {}
    im["gesamt"] = rail("gesamt", 80, 92, 120, 80)
    panel = part("panel-kampf", out_dir)
    mask = rounded(panel.size, 6)
    mask.paste(255, (0, 0, 20, panel.height))
    im["gesamt"].paste(panel, (248, 80), mask)
    im["web"] = rail("web", 80, 92)
    relabel(im["web"], (355, 18, 900, 47), HINT[lang], 20, 400, center=False)
    im["web"].paste(part("start"), (128, 63))
    im["karten"] = rail("karten", 80, 92)
    im["pc-werte"] = rail("pc-werte", 80, 92)
    im["pc-werte"].paste(part("stats"), (128, 0))
    im["touchpad"] = rail("touchpad", 81, 95)
    im["touchpad"].paste(part("touchpad"), (128, 0))
    im["ton"] = rail("ton", 81, 95)
    ton = part("ton")
    im["ton"].paste(ImageEnhance.Brightness(part("panel-dayz", out_dir)).enhance(.45), (128, 0))
    im["ton"].paste((43, 52, 62), (138, 71, 618, 791), rounded((480, 720), 19))
    im["ton"].paste(ton, (139, 72), rounded(ton.size, 18))
    for name, i in im.items():
        i.quantize(256, dither=Image.Dither.NONE).save(out_dir / f"tablet-{name}.png", optimize=True)
        print(lang, f"tablet-{name}")


def start(out_dir):
    """Großes Bild der Startseite: das Tablet ohne die Nummern aus tablet-gesamt.png. Nur aus fertigen Bildern."""
    im = Image.open(out_dir / "tablet-karten.png").convert("RGB")
    im.paste(Image.open(out_dir / "tablet-gesamt.png").convert("RGB").crop((130, 90, 248, 620)), (10, 10))    # Leiste mit gewählter Kachel Panel
    im.paste(Image.open(out_dir / "panel-kampf.png").convert("RGB"), (128, 0))
    im.quantize(256, dither=Image.Dither.NONE).save(out_dir / "tablet-start.png", optimize=True)
    print("tablet-start")


def gifs(out_dir):
    """Aus den fertigen Bildern: Rundgang durch Cockpit Live und alle Herstellerfarben."""
    for name, shots, seconds in (
            ("rundgang", [s for s, v in SHOTS.items() if v[0].startswith("/sc/") and s.startswith("panel-") and s != "panel-handy"], 6),
            ("herstellerfarben", [s for s in SHOTS if s.startswith("hersteller/")], 4)):
        frames = [Image.open(out_dir / f"{s}.png").convert("RGB").quantize(256, dither=Image.Dither.NONE) for s in shots]
        frames[0].save(out_dir / f"{name}.gif", save_all=True, append_images=frames[1:], duration=seconds * 1000, loop=0)
        print(f"{name}.gif")


async def run(names, langs):
    for lang in langs:
        out = OUT if lang == i18n.SOURCE else OUT / lang
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            root = Path(tmp) / "hub"
            root.mkdir()
            bridge = make_hub(root, lang)
            async with ws_serve(bridge.handler, "127.0.0.1", HUB_PORT, process_request=bridge.http, compression=None):
                await shoot({n: SHOTS[n] for n in names or SHOTS if n in SHOTS}, lang, out, bridge)
                if lang != i18n.SOURCE and (not names or "tablet" in names):
                    await shoot(PARTS, lang, Path(tmp) / "parts", bridge)
                    tablets(lang, out, Path(tmp) / "parts")
        if not names or {"tablet", "panel-kampf"} & set(names):
            start(out)
        if not names or any(n.startswith(("panel-", "hersteller/")) for n in names) and (out / "hersteller" / "xnaa.png").is_file():
            gifs(out)


def main(args):
    langs = list(i18n.LANGS)
    if args[:1] == ["--lang"]:
        langs, args = [args[1]], args[2:]
        if not i18n.valid(langs[0]):
            sys.exit(f"unbekannte Sprache, möglich: {', '.join(i18n.LANGS)}")
    names = args
    unknown = set(names) - set(SHOTS) - {"tablet"}
    if unknown:
        sys.exit(f"unbekannt: {', '.join(sorted(unknown))} - möglich: tablet, {', '.join(SHOTS)}")
    exe = next((p for p in (Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
                            Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")) if p.is_file()), None)
    if exe is None:
        sys.exit("Chrome oder Edge nicht gefunden")
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        browser = subprocess.Popen([str(exe), "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={tmp}",
                                    "--no-first-run", "--hide-scrollbars", "about:blank"], stderr=subprocess.DEVNULL)
        try:
            for _ in range(50):
                try:
                    urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/version", timeout=1)
                    break
                except OSError:
                    asyncio.run(asyncio.sleep(.2))
            asyncio.run(run(names, langs))
        finally:
            browser.terminate()
            browser.wait(10)


if __name__ == "__main__":
    main(sys.argv[1:])
