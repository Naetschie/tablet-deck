"""Bilder für die Doku neu erzeugen (docs/bilder/panel-*.png, docs/bilder/hersteller/, *.gif): Demo-Ansicht von Cockpit Live
und Beispiel-Panels.

    python scripts/screenshots.py [Name ...]     Hub muss laufen; braucht Chrome oder Edge (unsichtbar, eigenes Profil)

Das Hologramm ist ein hier berechnetes, frei erfundenes Schiff: Modelle aus dem Spiel gehören nie ins Repo. Die
Herstellerfarben kommen aus der eigenen Einrichtung (tools/sc/makers.json, nie im Repo), ohne sie gelten Ersatzfarben.
docs/bilder/tablet-*.png entstehen von Hand: Bildschirmfotos vom Tablet, Panel- und Web-Inhalt durch Beispiele ersetzt.
"""
import asyncio
import base64
import io
import json
import math
import struct
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from bridge import starcitizen, themes  # noqa: E402

OUT = ROOT / "docs" / "bilder"
HUB = "http://127.0.0.1:8765"
PORT = 9333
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
    "web-start": ("/start/", (1152, 737, 1)),       # Vorlage für tablet-web.png, nicht im Repo
}
NOW = int(time.time())
WEB = {"bookmarks": [{"url": "https://github.com/Naetschie/tablet-deck", "title": "Tablet Deck auf GitHub"},
                     {"url": "https://de.wikipedia.org/", "title": "Wikipedia"},
                     {"url": "https://www.openstreetmap.org/", "title": "OpenStreetMap"}],
       "sent": [{"url": "https://github.com/opentrack/opentrack", "title": "opentrack", "time": NOW - 600}],
       "history": [{"url": "https://de.wikipedia.org/wiki/Head-up-Display", "title": "Head-up-Display – Wikipedia", "time": NOW - 1500},
                   {"url": "https://lucide.dev/", "title": "Lucide Icons", "time": NOW - 7300}]}   # nie der echte Verlauf
MAKERS = {
    "RSI": "Roberts Space Industries", "DRAK": "Drake Interplanetary", "AEGS": "Aegis Dynamics", "ANVL": "Anvil Aerospace",
    "ORIG": "Origin Jumpworks", "CRUS": "Crusader Industries", "MISC": "MISC", "ARGO": "Argo Astronautics", "BANU": "Banu",
    "CNOU": "Consolidated Outland", "ESPR": "Esperia", "GAMA": "Gatac Manufacture", "GREY": "Grey's Market",
    "GRIN": "Greycat Industrial", "KRIG": "Kruger Intergalaktik", "MRAI": "Mirai", "TMBL": "Tumbril", "VNCL": "Vanduul",
    "XNAA": "Aopoa",
}
SHOTS.update({f"hersteller/{code.lower()}": (f"/sc/?demo=flug&maker={code}", TABLET) for code in MAKERS})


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
    if (code) { v.makers[code] = ["Beispielschiff", names[code]]; setTimeout(() => v.demoMaker(code), 0); } } });
  window.WebSocket = class { constructor() { this.readyState = 1; setTimeout(() => { this.onopen && this.onopen();
      this.onmessage && this.onmessage({ data: '{"t":"hello"}' }); }, 50); }
    send(s) { if (s.includes('"ping"')) this.onmessage({ data: '{"t":"pong"}' }); } close() {} };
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


async def shoot(names):
    model = ship()
    if not starcitizen.load_makers(ROOT):
        print("Hinweis: keine Herstellerfarben aus dem Spiel, es gelten Ersatzfarben")

    def serve(path):
        if path.startswith("/holo/"):
            return "application/octet-stream", model
        if path == "/api/web":
            return "application/json", json.dumps(WEB).encode()
        if path.startswith("/lib/theme.css"):      # Ersatzfarben aus dem Repo, nicht die aus dem Spiel
            return "text/css", themes.css_for(path, HUD).encode()
        return None

    for name in names:
        path, (w, h, scale), *game = SHOTS[name]
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}/json/new?about:blank", method="PUT")
        tab = json.load(urllib.request.urlopen(req, timeout=5))
        async with websockets.connect(tab["webSocketDebuggerUrl"], max_size=None) as ws:
            page = Page(ws, serve if path.startswith(("/sc/", "/start/")) else lambda path: NO_COVER if path.endswith("/cover") else None)
            await page("Page.enable")
            await page("Fetch.enable", patterns=[{"urlPattern": "*/holo/*"}, {"urlPattern": "*/api/web"}, {"urlPattern": "*/lib/theme.css*"},
                                                {"urlPattern": "*/games/*/cover"}])
            await page("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=scale, mobile=False)
            await page("Page.addScriptToEvaluateOnNewDocument", source=INJECT % (
                "hersteller=1&" + path.split("&")[-1] if name.startswith("hersteller/") else "", json.dumps(MAKERS),
                json.dumps(game[0] if game else None)))
            await page.send("Page.navigate", url=HUB + path)
            await page.wait(2.5)
            if len(game) > 1 and game[1]:
                r = await page("Runtime.evaluate", expression=TAB % game[1])
                if "exceptionDetails" in r:
                    raise SystemExit(f"{name}: Seite {game[1]} gibt es nicht")
                await page.wait(.6)
            png = await page("Page.captureScreenshot", format="png")
            out = OUT / f"{name}.png"
            out.parent.mkdir(parents=True, exist_ok=True)
            Image.open(io.BytesIO(base64.b64decode(png["data"]))).convert("RGB").quantize(256, dither=Image.Dither.NONE).save(
                out, optimize=True)
        urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json/close/{tab['id']}", timeout=5).read()
        print(name)


def gifs():
    """Aus den fertigen Bildern: Rundgang durch Cockpit Live und alle Herstellerfarben."""
    for name, shots, seconds in (
            ("rundgang", [s for s, v in SHOTS.items() if v[0].startswith("/sc/") and s.startswith("panel-") and s != "panel-handy"], 6),
            ("herstellerfarben", [s for s in SHOTS if s.startswith("hersteller/")], 4)):
        frames = [Image.open(OUT / f"{s}.png").convert("RGB").quantize(256, dither=Image.Dither.NONE) for s in shots]
        frames[0].save(OUT / f"{name}.gif", save_all=True, append_images=frames[1:], duration=seconds * 1000, loop=0)
        print(f"{name}.gif")


def main(names):
    unknown = set(names) - set(SHOTS)
    if unknown:
        sys.exit(f"unbekannt: {', '.join(sorted(unknown))} - möglich: {', '.join(SHOTS)}")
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
            asyncio.run(shoot(names or list(SHOTS)))
        finally:
            browser.terminate()
            browser.wait(10)
    gifs()


if __name__ == "__main__":
    main(sys.argv[1:])
