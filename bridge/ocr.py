"""Texterkennung von Windows (offline, nichts verlässt den PC) für Bilder aus dem Panel: bridge/ocr.ps1.

Sie liest die Sprachen, die in Windows eingerichtet sind. Verzierte Schriften gehen nicht immer fehlerfrei, deshalb
bleibt das Bild das Original und der Text nur eine Hilfe.
"""
import json
import logging
import re
import subprocess
from pathlib import Path

log = logging.getLogger("merken")
SCRIPT = Path(__file__).with_name("ocr.ps1")
MAX_TITLE = 60
MAX_SIDE = 9900                 # größere Bilder nimmt Windows nicht an (10000)


class Unavailable(Exception):
    """Keine Texterkennung auf diesem PC."""


class Failed(Exception):
    """Diesmal nicht gelesen, später noch einmal versuchen."""


def read(paths, timeout=30):
    """Bilder lesen (blockierend) -> je Bild eine Liste von Zeilen {"t": Text, "x", "y", "w", "h"} oder None, wenn es nicht ging."""
    try:
        r = subprocess.run(["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(SCRIPT),
                            *(str(Path(p).resolve()) for p in paths)],
                           capture_output=True, timeout=timeout, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        out = [json.loads(line)["lines"] for line in r.stdout.decode("utf-8").splitlines() if line.strip()]
        out = [lines and [line(z["words"]) for z in lines] for lines in out]
    except FileNotFoundError as e:
        raise Unavailable("powershell.exe fehlt") from e
    except (OSError, ValueError, KeyError, TypeError, IndexError, subprocess.TimeoutExpired) as e:
        raise Failed(e.__class__.__name__) from e
    if r.returncode == 3:                        # keine Sprache mit Texterkennung eingerichtet
        raise Unavailable("keine Sprache")
    if r.returncode or len(out) != len(paths):
        raise Failed(f"Rückgabe {r.returncode}")
    return out


def line(words):
    """Wörter [Text, x, y, w, h] -> Zeile. Ein Symbol vor dem Text liest Windows als ein bis drei Zeichen mit: Es ist höher als
    die Wörter daneben und fällt weg. rest: die Zeile ohne das erste Wort, wenn es so kurz ist. Ob auch das ein Symbol war,
    zeigt erst der Vergleich mit den anderen Zeilen."""
    first, rest = words[0][0], words[1:]
    short = rest and len(first) <= 3
    if short and words[0][4] >= (2 if first.isalnum() else 1.3) * max(w[4] for w in rest):
        words, short = rest, False
    x, y = min(w[1] for w in words), min(w[2] for w in words)
    z = {"t": " ".join(w[0] for w in words), "x": x, "y": y, "w": max(w[1] + w[3] for w in words) - x, "h": max(w[2] + w[4] for w in words) - y}
    return dict(z, rest=line([["", *rest[0][1:]]] + rest[1:]) | {"t": " ".join(w[0] for w in rest)}) if short else z


def read_best(path):
    return read_all([path])[0]


def read_all(paths):
    """Bilder in zwei Größen lesen und zusammenführen -> je Bild Zeilen oder None. Verzierte Überschriften klappen mal in der
    einen, mal in der anderen Größe. Alle in einem Durchgang: Der Start von PowerShell dauert so lange wie mehrere Bilder."""
    from PIL import Image
    big = {p: Path(p).with_suffix(".gross.png") for p in paths}
    try:
        for p in paths:
            with Image.open(p) as im:
                f = min(2, MAX_SIDE / max(im.size))
                if f < 1.3:
                    big.pop(p)
                else:
                    im.resize((round(im.width * f), round(im.height * f)), Image.LANCZOS).save(big[p], compress_level=1)
        got = iter(read([q for p in paths for q in (p, big.get(p)) if q]))
        return [join(next(got), next(got)) if p in big else next(got) for p in paths]
    finally:
        for p in paths:
            Path(p).with_suffix(".gross.png").unlink(missing_ok=True)


def join(a, b):
    """Zwei Lesungen desselben Bildes: gemeinsame Zeilen in der saubereren Fassung, dazu alles, was nur eine gesehen hat."""
    if not a or not b:
        return a or b
    def over(z, o):
        return min(z["y"] + z["h"], o["y"] + o["h"]) - max(z["y"], o["y"]) > 0.5 * min(z["h"], o["h"]) \
            and min(z["x"] + z["w"], o["x"] + o["w"]) > max(z["x"], o["x"])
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
