"""Gründliche Texterkennung mit RapidOCR (Modelle von PaddleOCR, offline, install.ps1 -Reader legt sie nach tools/reader).

Sie liest verzierte Schriften und Text vor bewegtem Hintergrund, an denen Windows scheitert, braucht aber ein bis zwei Sekunden je Bild. Deshalb nur
dort, wo niemand darauf wartet: Quests einlesen. Fehlt sie oder scheitert sie, liest Windows (bridge/ocr.py)."""
import atexit
import json
import logging
import re
import subprocess
import sys
import threading
from pathlib import Path

from . import ocr

log = logging.getLogger("merken")
COMMAND = [sys.executable.replace("pythonw.exe", "python.exe"), "-I", "-X", "utf8", str(Path(__file__).with_name("readworker.py"))]
LIB = Path(__file__).resolve().parent.parent / "tools" / "reader"
SURE, CLEAR = 0.6, 0.975        # darunter ist es meist ein Symbol, bei einer langen Zeile gerade eingeblendete Schrift
IDLE = 60                       # so viele Sekunden wartet der Prozess auf das nächste Bild, er belegt rund 400 MB
START, EACH = 60, 20            # höchstens so viele Sekunden für den Start und je Bild
FOREIGN = re.compile(r"[\u2e80-\u9fff\uac00-\ud7ff\uff00-\uffef]+")       # als solche Zeichen liest das Modell Symbole
LOCKED = "Der Hub darf %s nicht lesen, update.bat repariert das"
lock, worker, busy = threading.Lock(), None, None     # busy: liest gerade
over = False                    # Hub endet: nichts mehr lesen
weak = 0                        # so viele Bilder musste Windows lesen, obwohl RapidOCR eingerichtet ist


def locked(package):
    """Bibliothek da, aber für den Hub gesperrt: mit Adminrechten eingerichtet (scripts/install-helpers.ps1, Test-LibRights)."""
    try:
        with open(package / "__init__.py", "rb"):
            return False
    except PermissionError:
        return True
    except OSError:
        return False


def installed():
    return (LIB / "rapidocr").is_dir()


def read_text(paths):
    """Bilder lesen (blockierend) -> je Bild Zeilen wie bei ocr.read_text oder None"""
    global weak
    if not installed():
        return ocr.read_text(paths)
    try:
        pages = ask([str(Path(p).resolve()) for p in paths])
    except (ocr.Failed, ocr.Unavailable) as e:
        if over:
            return [None] * len(paths)
        if locked(LIB / "rapidocr"):
            e = LOCKED % "tools\\reader"
        log.warning("Gründliches Lesen ging nicht (%s), Windows liest", e)
        weak += len(paths)
        return ocr.read_text(paths)
    return [rows if rows is None else lines(p, rows) for p, rows in zip(paths, pages)]


def ask(paths):
    global worker, busy
    if not paths:
        return []
    with lock:                                   # nur ein Prozess, sonst fehlt dem Spiel Rechenzeit
        if over:
            raise ocr.Failed("Hub endet")
        if worker:
            worker.timer.cancel()
            if worker.p.poll() is not None:
                worker.close()
                worker = None
        now, worker = worker or ocr.Reader(COMMAND), None
        busy = now
        try:
            out = now.ask(paths, len(paths), START + EACH * len(paths))
        finally:
            busy = None
        try:
            pages = [json.loads(z) for z in out]
        except ValueError as e:
            now.close()
            raise ocr.Failed(e.__class__.__name__) from e
        now.timer = threading.Timer(IDLE, retire, [now])
        now.timer.daemon = True
        now.timer.start()
        worker = now
        return pages


def retire(old):
    global worker
    with lock:
        if worker is not old:                    # liest gerade wieder
            return
        worker = None
    old.close()


def stop():
    """Hub endet: Auch wer gerade auf den Prozess wartet, liest nicht mehr, sonst dauert das Beenden so lange wie die Bilder."""
    global over
    over = True
    close()


@atexit.register
def close():
    global worker
    now, worker, reading = worker, None, busy
    if now:
        now.timer.cancel()
        now.close()
    if reading:                                  # close() würde auf den Thread warten, der gerade liest: Der räumt danach selbst auf
        reading.p.kill()


def lines(path, rows):
    """Antwort des Prozesses -> Zeilen mit Lage in Anteilen, Kästchen, Strichen und Kräftigkeit der Schrift"""
    from PIL import Image
    from . import glyphs, quests, strikes, ticks
    with Image.open(path) as im:
        gray = im.convert("L")
    out = []
    for text, x, y, w, h, sure in rows:
        text = capitals(FOREIGN.sub("", text).strip())
        if not text or sure < (CLEAR if ocr.letters(text) >= ocr.LONG else SURE):
            continue
        x, y, w, h = tight(gray, x, y, w, h, text)
        z = {"t": text, "x": x / gray.width, "y": y / gray.height, "w": w / gray.width, "h": h / gray.height}
        out.append(dict(z, ink=glyphs.strength(gray, z)))
    out.sort(key=lambda z: (z["y"], z["x"]))
    out = ticks.look(gray, out, lambda t: quests.unmark(t) != t)
    for z in out:                                # Der Kasten reicht oft bis vor das Zeichen, auch wenn es im Text fehlt
        if not z.get("mark") and ocr.letters(z["t"]) >= 3 and re.match(r"\w{2}", z["t"]) and (m := ticks.symbol(gray, z, True)):
            z["mark"] = m
    return strikes.mark(out, strikes.find(gray), gray.size)


def capitals(text):
    """Kapitälchen liest das Modell gemischt: „BrOTHERS IN ArMS“."""
    big, small = sum(c.isupper() for c in text), sum(c.islower() for c in text)
    return text.upper() if small and big >= 2 * small and big >= 4 and "ß" not in text else text


def tight(gray, x, y, w, h, text):
    """Der Kasten des Modells hat ringsum Luft. Auf die Schrift verkleinern: An ihrer Höhe und ihrem linken Rand hängt, was Überschrift ist."""
    x0, y0, x1, y1 = max(0, round(x)), max(0, round(y)), min(gray.width, round(x + w)), min(gray.height, round(y + h))
    if x1 - x0 < 4 or y1 - y0 < 4:
        return x, y, w, h
    cut = gray.crop((x0, y0, x1, y1))
    tones = sorted(cut.tobytes())
    paper = tones[len(tones) // 2]               # Schrift bedeckt weniger als die Hälfte
    ink = max(tones[-1 - len(tones) // 50] - paper, paper - tones[len(tones) // 50])
    mask = cut.point([255 if abs(v - paper) > 0.4 * ink else 0 for v in range(256)])
    data, wide = mask.tobytes(), mask.width
    count = [data[i * wide:(i + 1) * wide].count(255) for i in range(mask.height)]
    flat = not re.search(r"[a-zäöüßÄÖÜ]", text)          # nur Großbuchstaben: gleich hoch, was darüber oder darunter liegt, ist etwa ein Mauszeiger
    # sonst genügt ein Strich: Ein einziges „p“ in einer langen Zeile reicht auch unter die Grundlinie
    rows = [i for i, n in enumerate(count) if n >= max(1, 0.15 * sorted(count)[-3] if flat and len(count) > 3 else min(0.012 * wide, 0.06 * mask.height))]
    box = rows and mask.crop((0, rows[0], wide, rows[-1] + 1)).getbbox()
    return (x0 + box[0], y0 + rows[0], box[2] - box[0], rows[-1] - rows[0] + 1) if box else (x, y, w, h)
