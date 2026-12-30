"""Texterkennung von Windows (offline, nichts verlässt den PC) für Bilder aus dem Panel: bridge/ocr.ps1.

Sie liest die Sprachen, die in Windows eingerichtet sind. Verzierte Schriften gehen nicht immer fehlerfrei, deshalb
bleibt das Bild das Original und der Text nur eine Hilfe.
"""
import atexit
import json
import logging
import re
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

log = logging.getLogger("merken")
COMMAND = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(Path(__file__).with_name("ocr.ps1"))]
MAX_TITLE = 60
MAX_SIDE = 9900                 # größere Bilder nimmt Windows nicht an (10000)
AT_ONCE = 4                     # so viele Prozesse lesen höchstens nebeneinander, mit niedriger Priorität: Daneben läuft ein Spiel
KEEP, IDLE = 2, 300             # so viele Prozesse warten höchstens auf das nächste Bild und so viele Sekunden, jeder belegt rund 85 MB
waiting, lock = [], threading.Lock()
SLANTS = [i / 20 for i in range(11)]    # so schräg kann Kursivschrift stehen: Versatz je Zeilenhöhe
SLANTED = 0.1                   # ab hier vor dem Lesen aufrichten
LONG = 26                       # so viele Buchstaben hat eine Zeile Fließtext mindestens
WORDS = {"de": "der die das und ist nicht ein eine ich zu den mit für von auf dem sich", "en": "the and of to is in that it for you with his him was me this are",
         "fr": "le les des et est une dans que pour qui sur pas du je vous", "es": "el los las y es una que para por con del se no su",
         "it": "il gli di e che un una per non con del della sono mi"}


class Unavailable(Exception):
    """Keine Texterkennung auf diesem PC."""


class Failed(Exception):
    """Diesmal nicht gelesen, später noch einmal versuchen."""


def read(paths, langs=None, timeout=30):
    """Bilder lesen (blockierend), langs: je Bild eine Sprache wie "en" oder "" -> je Bild eine Liste von Zeilen {"t": Text, "x", "y", "w", "h"} oder None, wenn es nicht ging."""
    langs, n = langs or [None] * len(paths), min(AT_ONCE, (len(paths) + 1) // 2)        # ein weiterer Prozess lohnt sich erst ab zwei Bildern
    if n < 2:
        return run(paths, langs, timeout)
    with ThreadPoolExecutor(n) as pool:
        parts = list(pool.map(lambda i: run(paths[i::n], langs[i::n], timeout), range(n)))
    return [parts[i % n][i // n] for i in range(len(paths))]


def unthrottled(p):
    """Windows 11 schickt Prozesse ohne Fenster gern auf die Sparkerne, gemessen: 15,7 statt 2,2 s je Bild. Die niedrige Priorität bleibt."""
    try:
        import ctypes
        from ctypes import wintypes as w
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.SetProcessInformation.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
        state = (w.ULONG * 3)(1, 1, 0)           # PROCESS_POWER_THROTTLING_STATE: Version, EXECUTION_SPEED regeln, aus
        ok = k.SetProcessInformation(int(p._handle), 4, ctypes.byref(state), ctypes.sizeof(state))
    except (AttributeError, OSError):            # älteres Windows drosselt nicht
        return False
    return bool(ok)


class Reader:
    """Ein laufendes ocr.ps1. Es bleibt nach dem Lesen offen, denn der Start dauert rund 0,3 s, ein kleiner Ausschnitt danach nur wenige ms."""

    def __init__(self, command=None):
        command = command or COMMAND
        try:
            self.p = subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                      creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        except FileNotFoundError as e:
            raise Unavailable(f"{command[0]} fehlt") from e
        except OSError as e:
            raise Failed(e.__class__.__name__) from e
        unthrottled(self.p)
        self.timer = None

    def ask(self, order, n, timeout):
        """Auftrag schicken -> n Antwortzeilen. Dauert es zu lange, wird der Prozess beendet, dann fehlen Zeilen."""
        over = []

        def end():
            over.append(True)
            self.p.kill()
        late = threading.Timer(timeout, end)
        late.daemon = True
        late.start()
        try:
            self.p.stdin.write(json.dumps(order).encode() + b"\n")      # nur ASCII: Umlaute im Pfad stehen als \u00fc da
            self.p.stdin.flush()
            out = [self.p.stdout.readline() for _ in range(n)]
        except OSError:                          # schon beendet, der Rückgabewert sagt, warum
            out = []
        finally:
            late.cancel()
            late.join()                          # knapp fertig geworden, aber schon beendet: nicht noch einmal benutzen
        if len(out) == n and all(out) and not over:
            return out
        self.close()
        if self.p.returncode == 3:               # keine Sprache mit Texterkennung eingerichtet
            raise Unavailable("keine Sprache")
        raise Failed(f"Rückgabe {self.p.returncode}")

    def close(self):
        """Ohne stdin endet das Skript von selbst."""
        for f in (self.p.stdin, self.p.stdout):
            try:
                f.close()
            except OSError:
                pass
        try:
            self.p.wait(2)
        except subprocess.TimeoutExpired:
            self.p.kill()
            self.p.wait()


def run(paths, langs, timeout):
    """Bilder in einem Prozess lesen: in einem wartenden, wenn es einen gibt."""
    if not paths:
        return []
    reader = None
    while not reader:
        with lock:
            reader = waiting.pop() if waiting else None
        if not reader:
            reader = Reader()
        else:
            reader.timer.cancel()
            if reader.p.poll() is not None:      # von außen beendet
                reader.close()
                reader = None
    out = reader.ask([a for p, lang in zip(paths, langs) for a in ("lang:" + (lang or ""), str(Path(p).resolve()))], len(paths), timeout)
    try:
        out = [json.loads(z)["lines"] for z in out]
        lines = [z and [line(x["words"]) for x in z] for z in out]
    except (ValueError, KeyError, TypeError, IndexError) as e:
        reader.close()
        raise Failed(e.__class__.__name__) from e
    if None in out:                              # hängt Windows an einem Bild, soll das nächste nicht darunter leiden
        reader.close()
    else:
        put_back(reader)
    return lines


def put_back(reader):
    """Prozess für das nächste Bild bereithalten, nach IDLE Sekunden ohne Arbeit endet er."""
    reader.timer = threading.Timer(IDLE, retire, [reader])
    reader.timer.daemon = True
    with lock:
        keep = len(waiting) < KEEP
        if keep:
            waiting.append(reader)
            reader.timer.start()
    if not keep:
        reader.close()


def retire(reader):
    with lock:
        if reader not in waiting:                # liest gerade wieder
            return
        waiting.remove(reader)
    reader.close()


@atexit.register
def close():
    """Alle wartenden Prozesse beenden."""
    while True:
        with lock:
            if not waiting:
                return
            reader = waiting.pop()
        reader.timer.cancel()
        reader.close()


def line(words):
    """Wörter [Text, x, y, w, h] -> Zeile. Ein Symbol vor dem Text liest Windows als ein bis drei Zeichen mit: Es ist höher als
    die Wörter daneben und fällt weg. rest: die Zeile ohne das erste Wort, wenn es so kurz ist. Ob auch das ein Symbol war,
    zeigt erst der Vergleich mit den anderen Zeilen (box: der Abstand spricht dafür)."""
    first, rest = words[0][0], words[1:]
    short = rest and len(first) <= 3
    if short and not re.search(r"\d", first) and words[0][4] >= (2 if first.isalpha() else 1.3) * max(w[4] for w in rest):
        words, short = rest, False
    x, y = min(w[1] for w in words), min(w[2] for w in words)
    text = re.sub(r" (?=['’](?:s|t|re|ll|ve|d|m)\b)", "", " ".join(w[0] for w in words))
    z = {"t": text, "x": x, "y": y, "w": max(w[1] + w[3] for w in words) - x, "h": max(w[2] + w[4] for w in words) - y}
    if not short or " " not in text:
        return z
    gaps = sorted(b[1] - a[1] - a[3] for a, b in zip(rest, rest[1:]))
    # Steht das erste Zeichen weit abgesetzt, ist es ein Kästchen zum Abhaken oder ein Aufzählungszeichen
    box = len(first) <= 2 and len(gaps) > 1 and rest[0][1] - words[0][1] - words[0][3] > 2 * max(gaps[len(gaps) // 2], 0.001)
    return dict(z, box=box, rest=line([["Text", *rest[0][1:]]] + rest[1:]) | {"t": text.split(" ", 1)[1]})


def slant(im, z):
    """Wie schräg eine Zeile steht: Aufgerichtet liegen die Striche übereinander, Spalten sind dann ganz hell oder ganz dunkel."""
    from PIL import Image
    x, y, r, b = z["x"] * im.width, z["y"] * im.height, (z["x"] + z["w"]) * im.width, (z["y"] + z["h"]) * im.height
    cut = im.crop((round(x), round(y), round(r), round(b)))
    if cut.width < 20 or cut.height < 8:
        return 0
    paper = sorted(cut.resize((64, 8)).tobytes())[256]

    def sharp(k):
        up = cut.transform((cut.width + int(k * cut.height), cut.height), Image.AFFINE, (1, -k, 0, 0, 1, 0), Image.BILINEAR, fillcolor=paper)
        return sum((v - paper) ** 2 for v in up.resize((up.width, 1), Image.BOX).tobytes())
    return max(SLANTS, key=sharp)


def language(lines):
    """Sprache eines längeren Textes an seinen häufigsten Wörtern -> "en" ... oder "" """
    text = re.findall(r"[^\W\d_]+", " ".join(z["t"] for z in lines).lower())
    hits = sorted(((sum(w in words.split() for w in text), code) for code, words in WORDS.items()), reverse=True)
    return hits[0][1] if hits[0][0] >= 4 and hits[0][0] > 1.5 * hits[1][0] else ""


def read_text(paths):
    """Bilder gründlich lesen -> je Bild Zeilen oder None. Die erste Lesung zeigt, wo etwas steht, die zweite liest nur diese Fläche, alles
    in einem Durchgang: doppelt so groß (verzierte Überschriften klappen mal in der einen, mal in der anderen Größe), kursiven Fließtext
    aufgerichtet (Windows liest ihn sonst ohne Leerzeichen) und in seiner Sprache."""
    from PIL import Image
    from . import glyphs, quests, strikes, ticks         # quests nutzt selbst dieses Modul
    jobs, grays, whole, struck, paths = [], {}, {}, {}, list(paths)
    made = jobs
    try:
        for n, p in enumerate(paths):            # Durchgestrichenes liest Windows nicht
            with Image.open(p) as im:
                whole[n] = im.convert("L")
                if found := strikes.find(whole[n]):
                    struck[n], paths[n] = found, Path(p).with_suffix(".struck.png")
                    strikes.erase(im.convert("RGB"), found).save(paths[n], compress_level=1)
        pages = read(paths)
        for n, (p, lines) in enumerate(zip(paths, pages)):
            with Image.open(p) as im:
                box = area(lines, im.size)
                cut = im.convert("RGB").crop(box)
            long, size = [z for z in lines or [] if letters(z["t"]) >= LONG], im.size
            grays[n] = gray = cut.convert("L")
            place = [box[0] / size[0], box[1] / size[1], cut.width / size[0], cut.height / size[1]]
            tilts = sorted(k for z in long if (k := slant(gray, into(z, place))) >= SLANTED)
            lang = language(lines) if long else ""
            f = min(2, MAX_SIDE / (max(cut.size) * (1.3 if long else 1)))
            for k, lang in ([(0, None)] if f >= 1.3 else []) + [(k, lang) for k in tilts[len(tilts) // 2:][:1] + [0] * bool(lang)]:
                file = Path(p).with_suffix(f".text{len(jobs)}.png")
                src = cut if lang is None else gray
                up = src.transform((src.width + int(k * src.height), src.height), Image.AFFINE, (1, -k, 0, 0, 1, 0), Image.BICUBIC, fillcolor=src.getpixel((0, 0))) if k else src
                jobs.append((file, lang, n, k, place, gray.size, up.width))
                up.resize((round(up.width * f), round(up.height * f)), Image.LANCZOS).save(file, compress_level=1)
        if jobs:
            try:
                again = read([j[0] for j in jobs], [j[1] for j in jobs])
            except Failed as e:                  # die erste Lesung gilt weiter
                log.warning("Zweite Lesung fehlt: %s", e)
                jobs, again = jobs[:0], []
            tilts = {}
            for (_, lang, n, k, place, size, width), lines in zip(jobs, again):
                lines = [out_of(back(z, k, size, width), place) for z in lines or []]
                if lang is None:
                    pages[n] = join(pages[n], lines)
                    continue
                if n not in tilts:
                    tilts[n] = {i: slant(grays[n], into(z, place)) for i, z in enumerate(pages[n]) if letters(z["t"]) >= 3}
                pages[n] = better(pages[n], lines, tilts[n], k)
        pages = [strikes.mark(ticks.look(whole[n], lines, lambda t: quests.unmark(t) != t), struck.get(n, []), whole[n].size) for n, lines in enumerate(pages)]
        return [glyphs.look(whole[n], lines) for n, lines in enumerate(pages)]
    finally:
        for f in [j[0] for j in made] + [paths[n] for n in struck]:
            f.unlink(missing_ok=True)


def area(lines, size):
    """Fläche mit Schrift samt Rand in Pixeln, oben immer bis zum Bildrand (eine verzierte Überschrift fehlt in der ersten Lesung manchmal), ohne erste Lesung das ganze Bild. Daneben ist oft viel leer, Vergrößern und Lesen dauert dort genauso lang."""
    if not lines:
        return 0, 0, *size
    high = max(z["h"] for z in lines)
    l, r, b = min(z["x"] for z in lines) - 0.03, \
        max(z["x"] + z["w"] for z in lines) + 0.05, max(z["y"] + z["h"] for z in lines) + max(4 * high, 0.1)
    return int(max(l, 0) * size[0]), 0, round(min(r, 1) * size[0]), round(min(b, 1) * size[1])


def into(z, place):
    """Lage im ganzen Bild -> Lage im Ausschnitt place (x, y, Breite, Höhe)."""
    x, y, w, h = place
    return dict(z, x=(z["x"] - x) / w, y=(z["y"] - y) / h, w=z["w"] / w, h=z["h"] / h)


def out_of(z, place):
    """Lage im Ausschnitt -> Lage im ganzen Bild."""
    x, y, w, h = place
    out = dict(z, x=x + z["x"] * w, y=y + z["y"] * h, w=z["w"] * w, h=z["h"] * h)
    if "rest" in z:
        out["rest"] = out_of(z["rest"], place)
    return out


def back(z, k, size, width):
    """Lage aus dem aufgerichteten Bild in das ursprüngliche umrechnen."""
    out = dict(z, x=(z["x"] * width - k * (z["y"] + z["h"] / 2) * size[1]) / size[0], w=z["w"] * width / size[0])
    if "rest" in z:
        out["rest"] = back(z["rest"], k, size, width)
    return out


def better(lines, again, tilts, k):
    """Zeilen durch die zweite Lesung ersetzen, soweit sie dafür gemacht war: aufgerichtet nur die schrägen, sonst nur die geraden."""
    out = []
    for i, z in enumerate(lines):
        same = [o for o in again if over(z, o)]
        fits = i in tilts and (tilts[i] >= SLANTED) == (k > 0) and len(same) == 1 and letters(same[0]["t"]) >= 0.9 * letters(z["t"]) \
            and same_numbers(z["t"], same[0]["t"]) and (k > 0 or score(same[0]["t"]) >= score(z["t"]))
        out.append(same[0] if fits else z)
    return out


def same_numbers(old, new):
    """Hat die zweite Lesung dieselben Zahlen? Verschwinden darf nur eine 0 oder 1 mitten im Wort („He1p“), dazukommen nichts."""
    now = re.findall(r"\d+", new)
    return now in (re.findall(r"\d+", old), re.findall(r"\d+", re.sub(r"(?<=[a-zäöüß])[01](?=[a-zäöüß])", "", old)))


def over(z, o):
    """Liegen zwei gelesene Zeilen aufeinander?"""
    return min(z["y"] + z["h"], o["y"] + o["h"]) - max(z["y"], o["y"]) > 0.5 * min(z["h"], o["h"]) \
        and min(z["x"] + z["w"], o["x"] + o["w"]) > max(z["x"], o["x"])


def join(a, b):
    """Zwei Lesungen desselben Bildes: gemeinsame Zeilen in der saubereren Fassung, dazu alles, was nur eine gesehen hat."""
    if not a or not b:
        return a or b
    out, left = [], [o for o in b if sum(over(z, o) for z in a) < 2]        # eine Zeile, die a in zwei Teilen hat, steht dort schon
    for z in a:
        same = [o for o in left if over(z, o)]
        for o in same:
            left.remove(o)
        # Mehr Buchstaben sind besser, fremde Zeichen mitten im Text schlechter. Bei mehreren Treffern ist die Zeile dort zerfallen.
        out.append(max([z] + (same if len(same) == 1 else []), key=lambda e: score(e["t"])))
    return sorted(out + left, key=lambda z: (z["y"], z["x"]))


def score(text):
    """Wie glaubwürdig eine Zeile gelesen ist: viele Buchstaben und Wörter, kaum fremde Zeichen."""
    odd = re.findall(r"[^\w\s,.;:!?'’\"„“()/+&%-]|\w[.]\w|[,.;:]{2}|[a-zäöüß][A-ZÄÖÜ]", text)
    return letters(text) + 2 * len(text.split()) - 4 * len(odd)


def letters(text):
    return len(re.findall(r"[^\W\d_]", text))


def title(lines):
    """Überschrift einer Seite: eine deutlich größere Zeile weit oben, sonst die erste richtige Zeile."""
    real = [z for z in lines if letters(z["t"]) >= 3]
    if not real:
        return ""
    usual = sorted(z["h"] for z in real)[(len(real) - 1) // 2]
    text = " ".join(next((z for z in real[:4] if z["h"] >= 1.3 * usual), real[0])["t"].split())
    return text if len(text) <= MAX_TITLE else text[:MAX_TITLE - 1].rstrip() + "…"
