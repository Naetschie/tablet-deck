"""Prüfstand für alles, was der Hub vom Bildschirm liest: Quests, Kisten, Kartenposition.

    python scripts/pruefstand.py aufnehmen quests|kisten|karte [--sekunden 90]     Spielfenster aufnehmen, beginnt mit dem Spiel vorn
    python scripts/pruefstand.py abspielen [Name ...]                              durch die Erkennung schicken, mit dem Soll vergleichen
    python scripts/pruefstand.py annehmen Name                                     letztes Ergebnis als Soll übernehmen (erst prüfen!)

Eine Aufnahme ist ein Ordner in aufnahmen/ (nie im Git: Es sind Bilder aus fremden Spielen):
  <ms>.jpg     das ganze Spielfenster, nur bei Änderung, höchstens 10 Bilder pro Sekunde
  meta.json    {"art", "spiel", "karte": Name des Spiels bei Map Genie, "share": Rahmen ums Tagebuch, "ende": ms,
                "tasten": [ms, zu denen die Kartentaste gedrückt wurde], "weg": [[von, bis] in ms, solange war ein anderes Fenster vorn],
                "start": ms, zu der der Tipp auf „Einlesen“ gilt; ohne Angabe das erste Bild mit mindestens zwei Quests}
  soll.json    was herauskommen muss, ist.json was zuletzt herauskam

Abgespielt wird mit gestellter Uhr durch den echten Code (bridge/snip.py, keep.py, storage.py, mapfollow.py), ohne laufenden Hub und ohne
gemerkt/ zu ändern. Während gelesen wird, läuft die Aufnahme weiter, je Lesung um eine feste Zeit (LIST_S, PAGE_S, CHEST_S): So kommt
bei jedem Lauf dasselbe heraus, auf einem langsameren PC im Spiel aber vielleicht etwas anderes. „abspielen“ endet mit 1, wenn eine Aufnahme schlechter ist als beim letzten „annehmen“.
Was über dem Spiel liegt (Overlay, Windows-Meldung), ist mit auf dem Bild: vor dem Aufnehmen ausschalten.
Neue Regeln in der Erkennung brauchen eine Aufnahme, die vorher fehlschlägt.
"""
import argparse
import asyncio
import contextlib
import difflib
import hashlib
import json
import sys
import tempfile
import threading
import time
import traceback
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
STORE = ROOT / "aufnahmen"
KINDS = "quests", "kisten", "karte"
PAUSE = 0.1                     # Sekunden zwischen zwei Bildern
MAX_MB = 3000
LIST_S, PAGE_S, CHEST_S = 1.2, 1.8, 0.3     # so lange dauert beim Abspielen eine Lesung: Liste, Fläche daneben, Kisten
NEAR = 0.004                    # so weit darf die Position daneben liegen (Anteil an der Kartenbreite)
TURN = 15                       # und die Blickrichtung (Grad)


# ---------------------------------------------------------------- Aufnahme als Zeitstrahl
class Film:
    def __init__(self, folder):
        self.dir = Path(folder)
        self.meta = json.loads((self.dir / "meta.json").read_text(encoding="utf-8"))
        self.times = sorted(int(p.stem) for p in self.dir.glob("*.jpg") if p.stem.isdigit())
        self.end = max(self.meta.get("ende", 0), self.times[-1] if self.times else 0)

    def at(self, ms):
        """Zeit des Bilds, das zu diesem Zeitpunkt zu sehen war."""
        return max((t for t in self.times if t <= ms), default=self.times[0])

    def path(self, ms):
        return self.dir / f"{self.at(ms)}.jpg"

    def ticks(self, start, gap):
        """Zeitpunkte zum Hinsehen: jedes neue Bild einmal, dazwischen alle gap ms. Zweimal dasselbe Bild sähe sonst nach Stillstand aus."""
        out = []
        for t, then in zip(self.times, self.times[1:] + [self.end + 1]):
            out += [t] + list(range(t + max(gap, round(1500 * PAUSE)), then, gap))
        return [t for t in out if t >= start]

    def away(self, ms):
        """War gerade ein anderes Fenster vorn?"""
        return any(a <= ms < b for a, b in self.meta.get("weg", []))


class Show:
    """Gestellte Uhr: Die Aufnahme läuft weiter, während gelesen wird, wie im Spiel."""

    def __init__(self, film, start, gap, look):
        self.film, self.now, self.look, self.todo = film, start, look, film.ticks(start + 1, gap)[::-1]

    def clock(self):
        return self.now / 1000

    def next(self):
        """Bis zum nächsten Blick; False = Aufnahme zu Ende"""
        if not self.todo:
            return False
        self.now = max(self.now, self.todo.pop())
        self.look()
        return True

    def slow(self, read, seconds):
        def reading(*a):
            out, end = read(*a), self.now + 1000 * (seconds(*a) if callable(seconds) else seconds)
            while self.todo and self.todo[-1] <= end:
                self.next()
            self.now = max(self.now, end)
            return out
        return reading

    def time(self):
        """Ersatz für das Modul time in den Dateien, die abgespielt werden"""
        return SimpleNamespace(**{**vars(time), "monotonic": self.clock, "sleep": lambda _s: None})


# ---------------------------------------------------------------- Abspielen
def fake_keep(store, gid):
    from bridge.keep import Keep

    async def nothing(*_a, **_k):
        return None

    async def tell(msg, gid=None):
        if msg.get("why") in ("error", "read_off"):      # der Hub meldet das nur, hier wäre es ein leeres Ergebnis
            raise RuntimeError("Lesen gescheitert, siehe Meldung darüber")
    bridge = SimpleNamespace(
        cfg={}, game=gid, ctl_device={}, device_of=lambda ws: None, ctl_keep=nothing,
        mapfollow=SimpleNamespace(last=None, installed=lambda: True, here=lambda g: None, near=lambda at: None),
        profiles=SimpleNamespace(game=lambda g: {"id": g, "maps": []}, summary=lambda g: {"name": g, "panels": []}))
    keep = Keep(bridge, store)
    keep.tell, keep.store_changed, keep.order, keep.start = tell, nothing, nothing, nothing
    return keep


def quest_start(film, box):
    """Erstes Bild, in dem das Tagebuch offen ist."""
    from bridge import quests, reader
    from PIL import Image
    todo = [t for n, t in enumerate(film.times) if not n or t // 500 != film.times[n - 1] // 500]
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(0, len(todo), 6):
            paths = []
            for t in todo[i:i + 6]:
                paths.append(Path(tmp) / f"{t}.png")
                Image.open(film.path(t)).crop(box).save(paths[-1], compress_level=1)
            for t, lines in zip(todo[i:i + 6], reader.read_text(paths)):
                if len(quests.parse(lines or [])["list"]) >= 2:
                    return t
    raise ValueError("kein Tagebuch gefunden, „start“ in meta.json eintragen")


class Known:
    """Antworten von reader.ask je Bild merken (gelesen.json): Eine geänderte Regel ist dann in Sekunden geprüft. Gilt nur für diese Fassung des Lesers."""

    def __init__(self, folder):
        from bridge import reader
        self.file, self.ask, self.new = folder / "gelesen.json", reader.ask, False
        self.mark = hashlib.md5(Path(reader.COMMAND[-1]).read_bytes() + "".join(sorted(p.name for p in reader.LIB.glob("rapidocr-*"))).encode()).hexdigest()
        old = json.loads(self.file.read_text(encoding="utf-8")) if self.file.is_file() else {}
        self.pages = old["bilder"] if old.get("leser") == self.mark else {}

    def __call__(self, paths):
        keys = [hashlib.md5(Path(p).read_bytes()).hexdigest() for p in paths]
        todo = {k: p for k, p in zip(keys, paths) if k not in self.pages}
        if todo:
            self.pages.update(zip(todo, self.ask(list(todo.values()))))
            self.new = True
        return [self.pages[k] for k in keys]

    def save(self):
        if self.new:
            self.file.write_text(json.dumps({"leser": self.mark, "bilder": self.pages}, ensure_ascii=False), encoding="utf-8")


def play_quests(film, tmp):
    from bridge import reader
    known = Known(film.dir)
    try:
        with mock.patch.object(reader, "ask", known):
            return read_quests(film, tmp)
    finally:
        known.save()
        reader.close()


def read_quests(film, tmp):
    """Einlesen wie am PC (snip.look) und gleichzeitig Lesen wie im Hub (keep.scan)."""
    from bridge import keep as hub
    from bridge import snip
    from PIL import Image
    gid, share, shown, early, until, pages = film.meta["spiel"], film.meta["share"], {}, [], [0.0], set()
    with Image.open(film.path(0)) as im:
        size = im.size
    box = snip.from_share(share, size)
    start = film.meta.get("start")
    if start is None:
        start = film.meta["start"] = quest_start(film, box)
        write(film.dir / "meta.json", film.meta)

    def picture():
        t = film.at(show.now)
        if t not in shown:
            shown.clear()
            shown[t] = Image.open(film.path(t)).convert("RGB")
        return shown[t]

    def look():
        if s.toasts and show.clock() >= until[0]:
            s.untoast()
        if s.looking:
            s.look(s.looking)

    def toast(_text, ms=1200):
        s.toasts, until[0] = [mock.Mock()], show.clock() + ms / 1000

    def deliver(ev):
        """Meldung des Fensters an den Hub. Bei diesen hier wartet er auf nichts."""
        if ev.get("part") == "page":
            pages.add(ev["file"])
        try:
            keep.event(ev).send(None)
        except StopIteration:
            return
        raise RuntimeError(f"{ev['ev']}: der Hub wartet")

    async def order(job):
        if job["cmd"] in ("stop", "inside"):
            s.run(job)
    show = Show(film, start, snip.LOOK_MS, look)
    s = snip.Snip.__new__(snip.Snip)
    s.say, s.toast, s.root, s.share, s.disk, s.place = early.append, toast, mock.Mock(), share, None, None
    s.toasts, s.game, s.box, s.grabs, s.looking, s.win, s.field = [], 7, (0, 0, *size), {}, None, None, None
    s.u = mock.Mock(**{"GetForegroundWindow.side_effect": lambda: 8 if film.away(show.now) else 7})
    s.grab = lambda part, spot: picture().crop(spot)
    s.ref, s.watch, s.done = {"gid": gid, "read": "quests", "id": None}, True, ""
    s.out = str(tmp / gid / "lesen-0.png")

    async def run():
        keep = fake_keep(tmp, gid)                       # vor den Bildern: Beim Start räumt es alte weg
        keep.order = order
        keep.read_first = show.slow(keep.read_first, LIST_S)
        keep.read_all = show.slow(keep.read_all, lambda files: PAGE_S if pages & {Path(f).name for f in files} else LIST_S)
        return keep

    class Wake:
        """Der Hub wartet auf das nächste Bild: weiter abspielen."""
        def clear(self):
            pass
        set = clear

        async def wait(self):
            while keep.trip and not keep.trip["files"] and not keep.trip["over"]:
                if not show.next():
                    s.run({"cmd": "stop"})               # der Tipp auf „Fertig“
                    break

    async def read():
        await keep.event(early[0])                       # das erste Bild; gelesen wird erst beim nächsten await
        keep.trip["wake"], s.say = Wake(), deliver
        for ev in early[1:]:
            deliver(ev)
        await keep.scans["quests"]
    with mock.patch.object(snip, "time", show.time()), mock.patch.object(hub, "time", show.time()), \
            mock.patch.object(snip, "foreground", lambda *_: ("spiel.exe", s.box)):
        keep = asyncio.run(run())
        s.img = picture()
        s.save(box)
        asyncio.run(read())
    return [{k: q.get(k, "") for k in ("title", "group", "text")} for q in keep.load(gid)["quests"] if not q.get("done")]


def play_chests(film, tmp):
    from bridge import mapfollow, storage
    libs = cv, np = mapfollow.libs()
    gid, shown, seen = film.meta["spiel"], {}, [float("-inf")]
    keep = mock.Mock(store=tmp)
    keep.bridge.mapfollow.libs = libs
    keep.bridge.mapfollow._is_game = lambda g, exe: exe == "spiel.exe"
    s = storage.Storage(keep)

    def grab(_box):
        t = film.at(show.now)
        if t not in shown:
            shown.clear()
            shown[t] = cv.cvtColor(cv.imread(str(film.path(t))), cv.COLOR_BGR2BGRA)
        return shown[t]

    def look():
        if show.clock() - seen[0] >= storage.LOOK_S[s.before is not None] - 0.05:
            seen[0] = show.clock()
            s.watch(gid)
    show = Show(film, -1, round(1000 * storage.LOOK_S[1]), look)
    s.read = show.slow(s.read, CHEST_S)
    front = lambda *_: ("anderes.exe" if film.away(show.now) else "spiel.exe", (0, 0, 1, 1))      # noqa: E731
    with mock.patch.object(storage, "foreground", front), mock.patch.object(storage, "time", show.time()), \
            mock.patch.object(storage, "Grabber", lambda _np: mock.Mock(grab=grab)):
        while show.next() or s.frames:
            if s.frames:
                s.digest()
        view = s.view(gid)
    return [{"kiste": b["title"], "dinge": [[i["name"] or "?", f"{i['n']}+" if i["more"] else i["n"]] for i in b["items"]]} for b in view["boxes"] + view["loot"]]


def bursts(film):
    """Bilderserien des Hubs nach der Kartentaste -> [([Zeitpunkte in s], während der Serie noch einmal gedrückt, Beginn in ms)]"""
    from bridge import mapfollow as m
    out, presses = [], film.meta["tasten"]
    for press, then in zip(presses, presses[1:] + [float("inf")]):
        shut, times, t = then < press + 1000 * m.BURST_S, [], 0.0
        while t < m.BURST_S and press + 1000 * t < then and not film.away(press + 1000 * t):
            times.append(t)
            t += m.FRAME_S[t > m.OPEN_S]
        out.append((times, shut, press))
    return out


def play_map(film, _tmp):
    """Je Druck auf die Kartentaste die Position oder None."""
    from bridge import mapfollow as m
    libs = cv, np = m.libs()
    slug = film.meta.get("karte") or film.meta["spiel"]
    rules = m.validate_rules(json.loads((ROOT / "mapfollow.json").read_text(encoding="utf-8")))
    refs = {tuple(p.stem.split("--")): m.Reference.load(cv, np, p) for p in sorted((ROOT / "mapfollow").glob(f"{slug}--*.npz"))}
    if not refs:
        raise ValueError(f"Karte von {slug} ist nicht eingelesen (Ordner mapfollow)")
    player, out = rules.get(slug, rules[None])["player"], []
    for times, shut, press in bursts(film):
        frames = []
        for t in times:
            img = cv.imread(str(film.path(press + 1000 * t)))
            f = min(1.0, m.FRAME_H / img.shape[0])
            frames.append((t, cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA) if f < 1 else img))
        done, closed = threading.Event(), threading.Event()
        done.set()
        if shut:
            closed.set()
        hit = m.evaluate(frames, done, closed, lambda img: m.position(*libs, img, refs, player))
        out.append(None if not hit or "x" not in hit else {
            "karte": hit["map"][1], "x": round(hit["x"], 5), "y": round(hit["y"], 5), "dir": hit["dir"] if hit["dir"] is None else round(hit["dir"]),
            "breite": round(refs[hit["map"]].span(), 5)})
    return out


# ---------------------------------------------------------------- Vergleichen: Treffer, erwartet, Abweichungen als Text
def score_quests(want, got):
    """Ein Punkt je Überschrift, einer je Gruppe, einer je Text (anteilig nach Ähnlichkeit). Erfundene Quests zählen dagegen."""
    points, notes, left = 0.0, [], {}
    for q in got:
        left.setdefault(q["title"], []).append(q)
    for q in want:
        hit = left.get(q["title"]) and left[q["title"]].pop(0)
        if not hit:
            notes.append(f"fehlt: {q['title']}")
            continue
        same = difflib.SequenceMatcher(None, q["text"], hit["text"], autojunk=False).ratio()
        points += 1 + (hit["group"] == q["group"]) + same
        if hit["group"] != q["group"]:
            notes.append(f"Gruppe von {q['title']}: {hit['group']!r} statt {q['group']!r}")
        if same < 1:
            notes.append(f"Text von {q['title']}: {same:.0%}")
    extra = [q["title"] for qs in left.values() for q in qs]
    return points, 3 * (len(want) + len(extra)), notes + [f"zu viel: {t}" for t in extra]


def score_chests(want, got):
    """Ein Punkt je Kiste und je Ding darin mit richtiger Menge. Doppelte zählen doppelt."""
    def flat(boxes):
        return Counter([(b["kiste"], "", 0) for b in boxes] + [(b["kiste"], name, n) for b in boxes for name, n in b["dinge"]])
    a, b = flat(want), flat(got)

    def text(kind, box, name, n):
        return f"{kind}: {box}" + (f" / {name} {n}" if name else "")
    return (a & b).total(), (a | b).total(), [text("fehlt", *x) for x in (a - b).elements()] + [text("zu viel", *x) for x in (b - a).elements()]


def score_map(want, got):
    """Ein Punkt je Druck: richtige Stelle und Blickrichtung oder richtig nichts erkannt."""
    points, notes = 0, []
    for n in range(max(len(want), len(got))):
        a, b = (x[n] if n < len(x) else None for x in (want, got))
        if a and b:
            off = max(abs(a["x"] - b["x"]), abs(a["y"] - b["y"])) / a["breite"]
            turn = 0 if a["dir"] is None else 180 if b["dir"] is None else abs((a["dir"] - b["dir"] + 180) % 360 - 180)
            ok = a["karte"] == b["karte"] and off <= NEAR and turn <= TURN
            why = f"{b['karte']}, {off:.1%} daneben, {turn}° verdreht"
        else:
            ok, why = a is b, "nicht erkannt" if a else "erkannt, obwohl keine Karte zu sehen war"
        points += ok
        if not ok:
            notes.append(f"Druck {n + 1}: {why}")
    return points, max(len(want), len(got)), notes


PLAY = dict(zip(KINDS, (play_quests, play_chests, play_map)))
SCORE = dict(zip(KINDS, (score_quests, score_chests, score_map)))


def compare(kind, want, got):
    points, most, notes = SCORE[kind](want, got)
    return points / most if most else 1.0, notes


def play(name):
    """Eine Aufnahme abspielen -> (Name, Trefferquote oder None ohne Soll, Quote beim Annehmen, Abweichungen, Sekunden)"""
    t0, film = time.monotonic(), Film(STORE / name)
    try:
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
            got = json.loads(json.dumps(PLAY[film.meta["art"]](film, Path(tmp))))
    except (Exception, SystemExit) as e:  # noqa: BLE001 - die übrigen Aufnahmen sollen trotzdem laufen
        (film.dir / "ist.json").unlink(missing_ok=True)
        where = traceback.extract_tb(e.__traceback__)[-1]
        return name, 0.0, 1.0, [f"{e.__class__.__name__}: {e} ({Path(where.filename).name}:{where.lineno})"], time.monotonic() - t0
    write(film.dir / "ist.json", got)
    if not (film.dir / "soll.json").is_file():
        return name, None, None, [] if got else ["nichts erkannt"], time.monotonic() - t0
    want = json.loads((film.dir / "soll.json").read_text(encoding="utf-8"))
    rate, notes = compare(film.meta["art"], want, got)
    return name, rate, film.meta.get("quote", 1.0), notes, time.monotonic() - t0


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")


def replay(names):
    known = sorted(p.parent.name for p in STORE.glob("*/meta.json"))
    if unknown := set(names) - set(known):
        sys.exit(f"unbekannt: {', '.join(sorted(unknown))}")
    if not (names or known):
        sys.exit("noch keine Aufnahmen, siehe: aufnehmen")
    worse = 0
    with ProcessPoolExecutor(3) as pool:                 # neben einem laufenden Spiel nicht alle Kerne
        for name, rate, before, notes, seconds in pool.map(play, names or known):
            bad = rate is not None and rate < before - 1e-6
            worse += bad
            print(f"{'ohne Soll' if rate is None else f'{rate:8.1%}'}  {name}  ({seconds:.0f} s)" + (f"  SCHLECHTER, war {before:.1%}" if bad else ""))
            for note in notes:
                print(f"           {note}")
    return bool(worse)


def accept(name):
    """Das letzte Ergebnis wird zum Soll. Gibt es schon eines, das von Hand stimmt, bleibt es, und nur die erreichte Quote wird gemerkt."""
    folder = STORE / name
    film, got = Film(folder), json.loads((folder / "ist.json").read_text(encoding="utf-8"))
    if (folder / "soll.json").is_file():
        film.meta["quote"] = compare(film.meta["art"], json.loads((folder / "soll.json").read_text(encoding="utf-8")), got)[0]
        write(folder / "meta.json", film.meta)
        print(f"Quote {film.meta['quote']:.1%} gemerkt, soll.json bleibt")
    elif not got:
        sys.exit("Es wurde nichts erkannt. Soll das so sein, soll.json mit [] von Hand anlegen.")
    else:
        write(folder / "soll.json", got)
        print("ist.json ist jetzt soll.json – Fehler darin bitte von Hand verbessern")


# ---------------------------------------------------------------- Aufnehmen
def record(kind, seconds):
    """Nur das Fenster eines installierten Spiels und nur, solange es vorn ist. Tasten: allein die Kartentaste."""
    import winsound
    from bridge import library
    from bridge import mapfollow as m
    from bridge.games import MapFinder
    from bridge.profiles import Profiles
    libs = m.libs()
    if not libs:
        sys.exit("OpenCV fehlt: .\\install.ps1 -MapFollow")
    cv, np = libs
    p, known = Profiles(ROOT / "profiles", ROOT / "games.json"), {}
    p.load_games()
    p.set_library(library.scan_library())
    finder = MapFinder(SimpleNamespace(profiles=p))
    finder.apply(finder.prefill()[0])                    # nur aus dem Zwischenspeicher, ohne Netz

    def game():
        """(Spiel, Fenster), solange ein Spiel vorn ist"""
        win = m.foreground()
        if win and win[0] not in known:
            known[win[0]] = p.detect({Path(win[0]).name.lower()}) or p.match_library([win[0]])
        return (known[win[0]], win[1]) if win and known[win[0]] else None
    print("Warte auf das Spiel (höchstens 10 Minuten) …", flush=True)
    end = time.monotonic() + 600
    while not (first := game()):
        if time.monotonic() > end:
            sys.exit("kein Spiel gesehen")
        time.sleep(0.2)
    time.sleep(0.5)
    STORE.mkdir(exist_ok=True)
    folder = STORE / f"{kind}-{time.strftime('%m%d-%H%M%S')}"
    folder.mkdir()
    gid = first[0]
    slug = next((u[0] for g in (p.game(gid)["maps"] or []) if (u := m.parse_url(g["url"]))), None)
    rules = m.validate_rules(json.loads((ROOT / "mapfollow.json").read_text(encoding="utf-8")))
    vk = m.VK[rules.get(slug, rules[None])["key"]]
    cam, before, presses, size, jobs, gone, lost, end = m.Grabber(np), None, [], [0], [], [], None, 0

    def save(ms, img):
        ok, data = cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 95, cv.IMWRITE_JPEG_SAMPLING_FACTOR, cv.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        (folder / f"{ms}.jpg").write_bytes(data.tobytes())
        size[0] += len(data)

    def watch():
        """Eigener Thread: Während ein großes Bild aufgenommen wird, ginge sonst ein kurzer Druck verloren."""
        was = True
        while not over.wait(0.01):
            down = m.key_down(vk)
            if down and not was and lost is None:
                presses.append(round(1000 * (time.monotonic() - t0)))
            was = down
    over = threading.Event()
    winsound.Beep(880, 120)
    print(f"Aufnahme läuft: {folder.name}", flush=True)
    t0 = time.monotonic()
    keys = threading.Thread(target=watch, daemon=True)
    keys.start()
    try:
        with ThreadPoolExecutor(3) as pool:
            while (now := time.monotonic() - t0) < seconds and size[0] < MAX_MB * 1e6:
                win = game()
                view = cam.grab(win[1]) if win and win[0] == gid else None
                if view is None or game() != win:        # auch wenn es beim Aufnehmen gewechselt hat: vielleicht schon das andere Fenster
                    lost = now if lost is None else lost
                    other = m.foreground()               # Rahmen und Notiz des Hubs gehören zum Einlesen dazu
                    if now - lost > (60 if other and Path(other[0]).stem.lower() in ("python", "pythonw") else 5):
                        break                            # kurz weg ist erlaubt, sonst ist die Aufnahme fertig
                    time.sleep(0.05)
                    continue
                if lost is not None:
                    gone.append([round(1000 * lost), round(1000 * now)])
                    lost = before = None
                end = now
                small = cv.cvtColor(cv.resize(view, None, fx=0.25, fy=0.25, interpolation=cv.INTER_AREA), cv.COLOR_BGRA2GRAY)
                if before is None or before.shape != small.shape or int((cv.absdiff(before, small) > 10).sum()) >= 2:
                    jobs = [j for j in jobs if not j.done() or j.result()]       # ein Fehler beim Speichern bricht hier ab
                    if len(jobs) < 12:                   # Platte zu langsam: später noch einmal, statt den Speicher zu füllen
                        before = small
                        jobs.append(pool.submit(save, round(now * 1000), cv.cvtColor(view, cv.COLOR_BGRA2BGR)))
                time.sleep(max(0.0, now + PAUSE - (time.monotonic() - t0)))
        for j in jobs:
            j.result()
    except KeyboardInterrupt:
        print("abgebrochen, bis hierher ist es eine gültige Aufnahme")
    finally:                                             # auch nach einem Fehler: Ohne meta.json fiele der Ordner nie wieder auf
        over.set()
        keys.join()
        cam.close()
        share = None
        with contextlib.suppress(OSError, ValueError, KeyError):
            share = json.loads((ROOT / "gemerkt" / gid / "liste.json").read_text(encoding="utf-8"))["qshare"]
        write(folder / "meta.json", {"art": kind, "spiel": gid, "karte": slug, "share": share or [0, 0, 1, 1], "tasten": [p for p in presses if p <= 1000 * end], "weg": gone,
                                     "ende": round(1000 * end)})
    winsound.Beep(660, 120)
    winsound.Beep(440, 200)
    print(f"Fertig: {folder.name}, {len(list(folder.glob('*.jpg')))} Bilder, {size[0] / 1e6:.0f} MB, {len(presses)}-mal Kartentaste, Spiel {gid}")
    if kind == "karte" and not presses:
        print("ACHTUNG: Die Kartentaste wurde nie erkannt, damit ist nichts abzuspielen")


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("aufnehmen")
    a.add_argument("art", choices=KINDS)
    a.add_argument("--sekunden", type=int, default=90)
    sub.add_parser("abspielen").add_argument("namen", nargs="*")
    sub.add_parser("annehmen").add_argument("name")
    o = p.parse_args()
    if o.cmd == "aufnehmen":
        return record(o.art, o.sekunden)
    return replay(o.namen) if o.cmd == "abspielen" else accept(o.name)


if __name__ == "__main__":
    sys.exit(main())
