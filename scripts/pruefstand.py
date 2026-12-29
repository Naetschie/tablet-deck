"""Prüfstand für alles, was der Hub vom Bildschirm liest: Quests, Kisten, Kartenposition.

    python scripts/pruefstand.py aufnehmen quests|kisten|karte [--sekunden 90]     Spielfenster aufnehmen, beginnt mit dem Spiel vorn
    python scripts/pruefstand.py abspielen [Name ...]                              durch die Erkennung schicken, mit dem Soll vergleichen
    python scripts/pruefstand.py annehmen Name                                     letztes Ergebnis als Soll übernehmen (erst prüfen!)

Eine Aufnahme ist ein Ordner in aufnahmen/ (nie im Git: Es sind Bilder aus fremden Spielen):
  <ms>.jpg     das ganze Spielfenster, nur bei Änderung, höchstens 10 Bilder pro Sekunde
  meta.json    {"art", "spiel", "share": Rahmen ums Tagebuch, "tasten": [ms, zu denen die Kartentaste gedrückt wurde], "ende": ms,
                "start": ms, zu der der Tipp auf „Einlesen“ gilt; ohne Angabe das erste Bild mit mindestens zwei Quests}
  soll.json    was herauskommen muss, ist.json was zuletzt herauskam

Abgespielt wird mit gestellter Uhr durch den echten Code (bridge/snip.py, keep.py, storage.py, mapfollow.py), ohne laufenden Hub und ohne
gemerkt/ zu ändern. „abspielen“ endet mit 1, wenn eine Aufnahme schlechter ist als beim letzten „annehmen“.
Neue Regeln in der Erkennung brauchen eine Aufnahme, die vorher fehlschlägt.
"""
import argparse
import asyncio
import contextlib
import difflib
import json
import sys
import tempfile
import threading
import time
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
READ_S = 0.6                    # so lange liest der Hub beim Abspielen an einem Kistenbild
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


# ---------------------------------------------------------------- Abspielen
def fake_keep(store, gid):
    from bridge.keep import Keep

    async def nothing(*_a, **_k):
        return None
    bridge = SimpleNamespace(
        game=gid, ctl_device={}, device_of=lambda ws: None, ctl_usb=nothing,
        mapfollow=SimpleNamespace(last=None, installed=lambda: True, here=lambda g: None, near=lambda at: None),
        profiles=SimpleNamespace(game=lambda g: {"id": g, "maps": []}, summary=lambda g: {"name": g, "panels": []}))
    async def tell(msg):
        if msg.get("why") in ("error", "read_off"):      # der Hub meldet das nur, hier wäre es ein leeres Ergebnis
            raise RuntimeError("Lesen gescheitert, siehe Meldung darüber")
    keep = Keep(bridge, store)
    keep.tell, keep.store_changed, keep.order, keep.start = tell, nothing, nothing, nothing
    return keep


def quest_start(film, box):
    """Erstes Bild, in dem das Tagebuch offen ist."""
    from bridge import ocr, quests
    from PIL import Image
    todo = [t for n, t in enumerate(film.times) if not n or t // 500 != film.times[n - 1] // 500]
    with tempfile.TemporaryDirectory() as tmp:
        for i in range(0, len(todo), 6):
            paths = []
            for t in todo[i:i + 6]:
                paths.append(Path(tmp) / f"{t}.png")
                Image.open(film.path(t)).crop(box).save(paths[-1], compress_level=1)
            for t, lines in zip(todo[i:i + 6], ocr.read_text(paths)):
                if len(quests.parse(lines or [])["list"]) >= 2:
                    return t
    raise SystemExit(f"{film.dir.name}: kein Tagebuch gefunden, „start“ in meta.json eintragen")


def play_quests(film, tmp):
    """Einlesen wie am PC (snip.look), danach Lesen wie im Hub (keep.scan)."""
    from bridge import snip
    from PIL import Image
    gid, share = film.meta["spiel"], film.meta["share"]
    size = Image.open(film.path(0)).size
    box = snip.from_share(share, size)
    start = film.meta.get("start")
    if start is None:
        start = film.meta["start"] = quest_start(film, box)
        (film.dir / "meta.json").write_text(json.dumps(film.meta, ensure_ascii=False, indent=1), encoding="utf-8")
    clock, said, shown = [0.0], [], {}

    def picture():
        t = film.at(round(clock[0] * 1000))
        if t not in shown:
            shown.clear()
            shown[t] = Image.open(film.path(t)).convert("RGB")
        return shown[t]
    s = snip.Snip.__new__(snip.Snip)
    s.say = lambda ev: said.append((ev, clock[0]))
    s.toasts, s.game, s.box, s.grabs, s.place, s.share, s.disk, s.looking = [], 7, (0, 0, *size), {}, None, share, None, None
    s.root, s.u, s.toast = mock.Mock(), mock.Mock(**{"GetForegroundWindow.return_value": 7}), lambda *_: None
    s.grab = lambda part, spot: picture().crop(spot)
    s.ref, s.watch, s.done = {"gid": gid, "read": "quests", "id": None}, True, ""
    folder, keep = tmp / gid, fake_keep(tmp, gid)        # vor den Bildern: Beim Start räumt keep alte weg
    s.out = str(folder / "lesen-0.png")
    # Die gestellte Uhr gilt nur in snip.py: Dort heißt das Modul ebenfalls time
    watch = SimpleNamespace(monotonic=lambda: clock[0], time_ns=time.time_ns, sleep=lambda _s: None)
    with mock.patch.object(snip, "time", watch), mock.patch.object(snip, "foreground", lambda *_: ("spiel.exe", s.box)):
        clock[0] = start / 1000
        s.img = picture()
        s.save(box)
        for t in film.ticks(start + 1, snip.LOOK_MS):
            if not s.looking:
                break
            clock[0] = t / 1000
            s.look(s.looking)
        if s.looking:
            s.final()                                    # der Tipp auf „Fertig“
    shot = next(ev for ev, _ in said if ev["ev"] == "shot")
    looks = [(folder / ev["file"], ev["part"] == "page", at, n) for n, (ev, at) in enumerate(((e, a) for e, a in said if e["ev"] == "look"), 1)]

    async def read():
        keep.trip = {"ref": s.ref, "files": looks, "over": True, "wake": asyncio.Event()}
        await keep.scan(s.ref, shot)
    asyncio.run(read())
    return [{k: q.get(k, "") for k in ("title", "group", "text")} for q in keep.load(gid)["quests"] if not q.get("done")]


def play_chests(film, tmp):
    from bridge import mapfollow, storage
    libs = cv, np = mapfollow.libs()
    gid, clock, shown = film.meta["spiel"], [0.0], {}
    keep = mock.Mock(store=tmp)
    keep.bridge.mapfollow.libs = libs
    keep.bridge.mapfollow._is_game = lambda g, exe: True
    s, busy, seen = storage.Storage(keep), 0.0, float("-inf")

    def grab(_box):
        t = film.at(round(clock[0] * 1000))
        if t not in shown:
            shown.clear()
            shown[t] = cv.cvtColor(cv.imread(str(film.path(t))), cv.COLOR_BGR2BGRA)
        return shown[t]
    watch = SimpleNamespace(monotonic=lambda: clock[0], time=lambda: 1e9 + clock[0], sleep=time.sleep)
    with mock.patch.object(storage, "foreground", lambda *_: ("spiel.exe", (0, 0, 1, 1))), mock.patch.object(storage, "time", watch), \
            mock.patch.object(storage, "Grabber", lambda _np: mock.Mock(grab=grab)):
        for t in film.ticks(0, round(1000 * storage.LOOK_S[1])):
            clock[0] = t / 1000
            if clock[0] - seen < storage.LOOK_S[s.before is not None] - 0.05:
                continue
            seen = clock[0]
            s.watch(gid)
            if s.frames and clock[0] >= busy:
                s.digest()
                busy = clock[0] + READ_S
        while s.frames:
            s.digest()
        view = s.view(gid)
    return {b["title"]: {i["name"] or "?": i["n"] for i in b["items"]} for b in view["boxes"]}


def play_map(film, _tmp):
    """Je Druck auf die Kartentaste die Position oder None."""
    from bridge import mapfollow as m
    cv, np = libs = m.libs()
    gid = film.meta["spiel"]
    rules = m.validate_rules(json.loads((ROOT / "mapfollow.json").read_text(encoding="utf-8")))
    refs = {}
    for p in sorted((ROOT / "mapfollow").glob(f"{gid}--*.npz")):
        refs[tuple(p.stem.split("--"))] = m.Reference.load(cv, np, p)
    if not refs:
        raise SystemExit(f"{film.dir.name}: Karte von {gid} ist nicht eingelesen (Ordner mapfollow)")
    player, out, presses = rules.get(gid, rules[None])["player"], [], film.meta["tasten"]
    for n, press in enumerate(presses):
        then = presses[n + 1] if n + 1 < len(presses) else film.end + round(1000 * m.BURST_S)
        frames, t = [], 0.0
        while t < m.BURST_S and press + 1000 * t < then:
            img = cv.imread(str(film.path(round(press + 1000 * t))))
            f = min(1.0, m.FRAME_H / img.shape[0])
            frames.append((t, cv.resize(img, None, fx=f, fy=f, interpolation=cv.INTER_AREA) if f < 1 else img))
            t += m.FRAME_S[t > m.OPEN_S]
        done, closed = threading.Event(), threading.Event()
        done.set()
        if press + 1000 * m.BURST_S > then:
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
    """Ein Punkt je Kiste und je Ding darin mit richtiger Menge."""
    def flat(boxes):
        return Counter([(b, "", 0) for b in boxes] + [(b, name, n) for b, items in boxes.items() for name, n in items.items()])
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
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        got = PLAY[film.meta["art"]](film, Path(tmp))
    write(film.dir / "ist.json", got)
    if not (film.dir / "soll.json").is_file():
        return name, None, None, [], time.monotonic() - t0
    want = json.loads((film.dir / "soll.json").read_text(encoding="utf-8"))
    rate, notes = compare(film.meta["art"], want, json.loads(json.dumps(got)))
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
    else:
        write(folder / "soll.json", got)
        print("ist.json ist jetzt soll.json – Fehler darin bitte von Hand verbessern")


# ---------------------------------------------------------------- Aufnehmen
def record(kind, seconds):
    """Nur das Fenster eines installierten Spiels und nur, solange es vorn ist. Tasten: allein die Kartentaste."""
    import winsound
    from bridge import library
    from bridge import mapfollow as m
    libs = m.libs()
    if not libs:
        sys.exit("OpenCV fehlt: .\\install.ps1 -MapFollow")
    cv, np = libs
    games = {e.lower() for g in json.loads((ROOT / "games.json").read_text(encoding="utf-8"))["games"] for e in g["exe"]}
    installed, known = library.scan_library(), {}

    def game():
        win = m.foreground()
        if not win:
            return None
        if win[0] not in known:
            known[win[0]] = Path(win[0]).name.lower() in games or bool(library.match(installed, [win[0]]))
        return win[1] if known[win[0]] else None
    print("Warte auf das Spiel (höchstens 10 Minuten) …", flush=True)
    end = time.monotonic() + 600
    while not (box := game()):
        if time.monotonic() > end:
            sys.exit("kein Spiel gesehen")
        time.sleep(0.2)
    time.sleep(0.5)
    STORE.mkdir(exist_ok=True)
    folder = STORE / f"{kind}-{time.strftime('%m%d-%H%M%S')}"
    folder.mkdir()
    cam, before, presses, was, bytes_, lost, jobs = m.Grabber(np), None, [], True, [0], None, []
    rules = m.validate_rules(json.loads((ROOT / "mapfollow.json").read_text(encoding="utf-8")))

    def gid():
        with contextlib.suppress(OSError):
            return (ROOT / "gemerkt" / "zuletzt.txt").read_text(encoding="utf-8").strip()
        return ""
    vk = m.VK[rules.get(gid(), rules[None])["key"]]

    def save(ms, img):
        ok, data = cv.imencode(".jpg", img, [cv.IMWRITE_JPEG_QUALITY, 95, cv.IMWRITE_JPEG_SAMPLING_FACTOR, cv.IMWRITE_JPEG_SAMPLING_FACTOR_444])
        (folder / f"{ms}.jpg").write_bytes(data.tobytes())
        bytes_[0] += len(data)
    winsound.Beep(880, 120)
    print(f"Aufnahme läuft: {folder.name}", flush=True)
    t0 = time.monotonic()
    with ThreadPoolExecutor(3) as pool:
        while (now := time.monotonic() - t0) < seconds and bytes_[0] < MAX_MB * 1e6:
            box = game()
            if not box:                                  # kurz weg ist erlaubt, sonst ist die Aufnahme fertig
                lost = lost or now
                if now - lost > 5:
                    break
                time.sleep(0.05)
                continue
            lost = None
            view = cam.grab(box)
            small = cv.cvtColor(cv.resize(view, None, fx=0.25, fy=0.25, interpolation=cv.INTER_AREA), cv.COLOR_BGRA2GRAY)
            if before is None or before.shape != small.shape or int((cv.absdiff(before, small) > 10).sum()) >= 2:
                before = small
                jobs = [j for j in jobs if not j.done() or j.result()]       # ein Fehler beim Speichern bricht hier ab
                if len(jobs) < 12:                       # Platte zu langsam: lieber ein Bild weniger als den Speicher füllen
                    jobs.append(pool.submit(save, round(now * 1000), cv.cvtColor(view, cv.COLOR_BGRA2BGR)))
            while time.monotonic() - t0 < now + PAUSE:   # die Taste öfter ansehen als das Bild
                down = m.key_down(vk)
                if down and not was:
                    presses.append(round(1000 * (time.monotonic() - t0)))
                was = down
                time.sleep(0.01)
    cam.close()
    name, share = gid(), None
    with contextlib.suppress(OSError, ValueError, KeyError):
        share = json.loads((ROOT / "gemerkt" / name / "liste.json").read_text(encoding="utf-8"))["qshare"]
    write(folder / "meta.json", {"art": kind, "spiel": name, "share": share or [0, 0, 1, 1], "tasten": presses,
                                 "ende": round(1000 * (lost or time.monotonic() - t0))})
    winsound.Beep(660, 120)
    winsound.Beep(440, 200)
    print(f"Fertig: {folder.name}, {len(list(folder.glob('*.jpg')))} Bilder, {bytes_[0] / 1e6:.0f} MB, {len(presses)}-mal Kartentaste, Spiel {name}")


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
