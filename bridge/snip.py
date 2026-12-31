"""Fenster über dem Spiel: Rahmen um etwas ziehen und kleine Eingabe für Notizen.

Eigener Prozess (tkinter braucht den Haupt-Thread), gestartet und gesteuert von bridge/keep.py über stdin/stdout,
je Zeile ein JSON-Objekt. Ausgelöst wird alles am Tablet, hier gibt es keine Tastenkürzel. Aufgenommen wird das
Fenster des laufenden Spiels (ohne Spiel das vordere), gespeichert allein der Ausschnitt.
"""
import ctypes
import json
import queue
import sys
import threading
import time
import tkinter as tk
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes as w
from pathlib import Path

from PIL import Image, ImageChops, ImageEnhance, ImageFilter, ImageGrab, ImageTk

from . import i18n, themes
from .keep import MAX_TEXT, save_draft
from .mapfollow import Grabber, foreground
from .stats import shipping

MIN_PX = 24                     # kleinere Rahmen sind ein versehentlicher Klick
POLL_MS = 15
REST_MS = 240                   # steht die Maus so lange still, ruht sie auf etwas
LOOK_MS = 60                    # Mitlesen beim Scrollen: Pause zwischen zwei Blicken,
LOOK_IDLE, LOOK_MAX = 20, 180   # nach so vielen Sekunden ohne Änderung bzw. insgesamt aufhören,
LOOK_PICS = 160                 # höchstens so viele Bilder,
LOOK_REST = {"list": 0.6, "page": 1.2}      # kommt ein Ausschnitt so viele Sekunden nicht zur Ruhe, trotzdem eines nehmen
C = themes.colors(themes.DEFAULT)
BG, FIELD, TEXT, MUTED, ACCENT = C["bg"], C["s2"], C["tx"], C["dim"], C["ac"]


def norm(x0, y0, x1, y1, width, height):
    """Zwei Ecken -> (links, oben, rechts, unten) innerhalb des Bildes oder None, wenn zu klein."""
    l, r = sorted((min(max(x0, 0), width), min(max(x1, 0), width)))
    t, b = sorted((min(max(y0, 0), height), min(max(y1, 0), height)))
    return (l, t, r, b) if r - l >= MIN_PX and b - t >= MIN_PX else None


def to_share(box, size):
    """Rahmen als Anteil des Fensters: passt auch nach einer anderen Auflösung."""
    return tuple(round(v / size[i % 2], 5) for i, v in enumerate(box))


def from_share(share, size):
    return tuple(round(v * size[i % 2]) for i, v in enumerate(share))


def beside(box, size):
    """Größerer Rest des Fensters links oder rechts neben dem Rahmen, dort stehen oft die Einzelheiten, ihre Überschrift auch höher -> Rahmen oder None"""
    l, t, r, b = box
    x0, x1 = (r, size[0]) if size[0] - r >= l else (0, l)
    return (x0, t // 2, x1, b) if x1 - x0 >= 0.2 * size[0] else None


def moved(a, b, where=None):
    """Zeigen zwei Ausschnitte etwas anderes? Kleine Fassungen vergleichen: Eine andere kurze Überschrift zählt, ein Mauszeiger nicht.
    where: nur an diesen Stellen (Maske)"""
    a, b = (small(i) for i in (a, b))
    return sum(ImageChops.difference(a, b).histogram(where)[16:]) >= 40


def change(a, b):
    """Weiß, wo sich etwas geändert hat."""
    return ImageChops.difference(a, b).point(lambda v: 255 if v >= 16 else 0)


def fields(diff):
    """Je Feld (10 x 10 Punkte) 1, wenn sich dort etwas geändert hat."""
    return diff.resize((32, 20), Image.BOX).point(lambda v: 1 if v else 0)


def often(moves):
    """Weiß, wo sich in mindestens drei Blicken etwas bewegt hat, samt den Feldern daneben."""
    count = moves[0]
    for more in moves[1:]:
        count = ImageChops.add(count, more)
    return count.point(lambda v: 255 if v >= 3 else 0).filter(ImageFilter.MaxFilter(3))


def quiet(moves, twice):
    """Maske ohne den Hintergrund: die Felder, in denen sich bei stehender Seite immer wieder etwas bewegt. None, wenn es mehr als die Hälfte ist
    (dann scrollt der Spieler) oder noch zu wenig zu sehen war. moves: fields() je Blick, twice: davon, was sich auch im Blick davor bewegt hat.
    Hintergrund läuft durch, eine neue Zeile Text ändert sich nur einmal."""
    if len(moves) < 3 or often(moves).histogram()[255] > 0.5 * 32 * 20:
        return None
    return often(twice).point(lambda v: 255 - v).resize((320, 200), Image.NEAREST)


def steady(seen, n):
    """Bewegt sich nur noch so viel wie sonst, wenn die Seite steht? Hinter dem Tagebuch laufen Gras und Wasser immer weiter, beim Umblättern
    ändert sich ein Vielfaches davon. seen: Bewegung je Blick, zuletzt. Ohne die ganz stillen: Der Hintergrund kann jederzeit loslaufen"""
    return len(seen) >= 8 and n <= 2.5 * sorted(seen)[len(seen) // 5] + 40


def turned(now, then, where):
    """Steht dort etwas anderes? now, then: je zwei Blicke nacheinander. Was nur in einem davon war (Funken, Blätter), zählt nicht."""
    diffs = [change(a, b) for a in now for b in then]
    for d in diffs[1:]:
        diffs[0] = ImageChops.darker(diffs[0], d)
    return sum(diffs[0].histogram(where)[1:]) >= 40


def small(im):
    return im if im.mode == "L" else im.resize((320, 200), Image.BOX, reducing_gap=1).convert("L")


def user32():
    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = u.GetAncestor.restype = w.HWND
    u.GetAncestor.argtypes = [w.HWND, w.UINT]
    u.SetForegroundWindow.argtypes = u.IsWindow.argtypes = [w.HWND]
    u.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.c_void_p]
    u.ClipCursor.argtypes = [ctypes.c_void_p]
    u.GetWindowRect.argtypes = [w.HWND, ctypes.c_void_p]
    u.IsWindowVisible.argtypes = u.IsIconic.argtypes = [w.HWND]
    u.ShowWindow.argtypes = [w.HWND, ctypes.c_int]
    return u


def program(hwnd):
    """Dateiname des Programms, dem ein Fenster gehört, auch wenn es minimiert ist."""
    pid = w.DWORD()
    ctypes.windll.user32.GetWindowThreadProcessId(w.HWND(hwnd), ctypes.byref(pid))
    k = ctypes.WinDLL("kernel32")
    k.OpenProcess.restype, k.CloseHandle.argtypes = w.HANDLE, [w.HANDLE]
    k.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR, ctypes.POINTER(w.DWORD)]
    h = k.OpenProcess(0x1000, False, pid.value)          # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return ""
    buf, size = ctypes.create_unicode_buffer(32768), w.DWORD(32768)
    ok = k.QueryFullProcessImageNameW(h, 0, buf, ctypes.byref(size))
    k.CloseHandle(h)
    return Path(buf.value).name if ok else ""


def game_window(u, exe):
    """Größtes sichtbares Fenster dieses Programms -> (Fenster, (links, oben, rechts, unten)) oder None. Minimiert: vorher öffnen."""
    hits, small = [], []

    def its(name):                                       # der Hub kennt manchmal nur das Startprogramm, etwa kurz nach dem Start
        return name.lower() == exe.lower() or shipping(name, exe)

    @ctypes.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
    def each(hwnd, _):
        if u.IsWindowVisible(hwnd) and u.IsIconic(hwnd):
            small.append(hwnd)
        elif u.IsWindowVisible(hwnd):
            win = foreground(hwnd)
            if win and its(Path(win[0]).name):
                x, y, r, b = win[1]
                hits.append(((r - x) * (b - y), hwnd, win[1]))
        return True
    u.EnumWindows(each, 0)
    if not hits:
        for hwnd in [h for h in small if its(program(h))][:1]:
            u.ShowWindow(hwnd, 9)                        # SW_RESTORE
            time.sleep(0.8)
            each(hwnd, 0)
    return max(hits)[1:] if hits else None


class Snip:
    disk = None                                          # Faden zum Speichern: Ein großes Bild hielte die Blicke sonst 0,2 s auf

    def __init__(self, say, place=None):
        self.say, self.place = say, place                # say(dict): Meldung an den Hub; place: fester Bereich statt des Spielfensters (Selbsttest)
        self.share = None                                # letzter Rahmen
        self.win = self.game = self.img = None
        self.u = None if place else user32()
        # Tk holt sein erstes Fenster beim ersten Zeichnen nach vorn, auch wenn es unsichtbar ist: Das Spiel verlöre die
        # Tastatur. Solange sperren (1 = sperren, 2 = freigeben).
        if self.u:
            self.u.LockSetForegroundWindow(1)
        try:
            self.root = tk.Tk()
            self.root.withdraw()
            self.root.update()
        finally:
            if self.u:
                self.u.LockSetForegroundWindow(2)
        self.root.report_callback_exception = self.failed     # sonst verschwindet ein Fehler beim Speichern spurlos
        self.jobs, self.disk = queue.Queue(), ThreadPoolExecutor(1, "speichern")
        self.toasts, self.field, self.store = [], None, None
        self.looking = None                              # laufendes Mitlesen: {"ref", "dir", "parts", "still", "rest", "since", "until", "n"}
        self.grabs = {}                                  # dafür: Ausschnitt -> Grabber
        self.mouse = (0, None, None)                     # letzter Blick: (Zeit, Fenster vorn, Stelle)
        self.rest, self.over = {}, True                  # Fenster -> Stelle, wo die Maus darin zuletzt ruhte; war das Spiel beim Auftrag vorn? Wer am PC auf „Rezept prüfen“ klickt, ist mit ihr schon draußen
        self.ref = None                                  # Kennung des Auftrags, geht mit jeder Meldung zurück

    def tell(self, ev, **more):
        self.say({"ev": ev, "ref": self.ref, **more})

    def failed(self, kind, e, _tb=None):
        self.close()
        self.tell("error", why=f"{kind.__name__}: {e}")

    # -------- Fenster nach vorn und zurück
    # Windows erlaubt das nur dem Programm, das vorn ist oder die letzte Eingabe gemacht hat. Der Hub hängt sich dafür nie an den Thread eines
    # fremden Fensters (AttachThreadInput): Es kann ein Spiel sein, und in dessen Ablauf soll er nicht eingreifen.
    def front(self, win):
        """Eigenes Fenster bekommt die Tastatur."""
        win.update_idletasks()
        if self.place:
            return True
        hwnd = self.u.GetAncestor(win.winfo_id(), 2)
        for wait in (0.05, 0.1, 0.2):
            self.u.keybd_event(0xFF, 0, 0, 0)            # Taste, die es nicht gibt: Damit kam die letzte Eingabe von hier
            self.u.keybd_event(0xFF, 0, 2, 0)
            self.u.SetForegroundWindow(hwnd)
            if self.at_front(hwnd, wait):
                break
        self.u.ClipCursor(None)                          # das Spiel hält die Maus sonst fest
        win.focus_force()
        win.update()
        return self.u.GetForegroundWindow() == hwnd

    def at_front(self, hwnd, secs):
        """Kommt dieses Fenster in der Zeit nach vorn?"""
        end = time.monotonic() + secs
        while (ok := self.u.GetForegroundWindow() == hwnd) is False and time.monotonic() < end:
            time.sleep(0.01)
        return ok

    def raise_(self, hwnd):
        """Fremdes Fenster nach vorn, wie Alt+Tab: erst ein eigenes, unsichtbares, dann darf der Hub weitergeben."""
        self.u.SetForegroundWindow(hwnd)
        if self.at_front(hwnd, 0.05):
            return
        win = tk.Toplevel(self.root)
        try:
            win.overrideredirect(True)
            win.attributes("-alpha", 0.01)
            win.geometry("2x2+0+0")
            self.front(win)
            self.u.SetForegroundWindow(hwnd)
            self.at_front(hwnd, 0.5)
        finally:
            win.destroy()

    def aim(self, exe, only=False):
        """Ziel ist das Fenster des Spiels, auch wenn gerade ein anderes vorn ist (dann nach vorn holen), sonst das vordere.
        only: nur das Spiel. Vom Fenster am PC aus ist das vordere immer dieses selbst."""
        hit = game_window(self.u, exe) if exe else None
        if hit:
            self.game, self.box = hit
            self.over = self.u.GetForegroundWindow() == self.game        # sonst steht die Maus auf dem Knopf im Fenster davor
            if self.u.GetForegroundWindow() != self.game:
                self.raise_(self.game)
                time.sleep(0.3)                          # bis es gezeichnet ist
            return self.u.GetForegroundWindow() == self.game          # sonst käme das Fenster davor aufs Bild
        if only:
            return False
        fg = foreground()
        if fg:
            self.game, self.box, self.over = self.u.GetForegroundWindow(), fg[1], True
        return bool(fg)

    def close(self):
        if self.win:
            self.win.destroy()
            self.win = self.field = None
            self.root.update_idletasks()
            if self.game and self.u and self.u.IsWindow(self.game):
                self.u.SetForegroundWindow(self.game)

    def _window(self, x, y, width, height):
        win = tk.Toplevel(self.root, bg=BG)
        win.withdraw()
        win.overrideredirect(True)
        win.attributes("-topmost", True)
        win.geometry(f"{width}x{height}+{x}+{y}")
        self.win = win
        return win

    # -------- Rahmen
    def capture(self, exe=None, only=False):
        if self.place:
            self.box = self.place
            self.img = Image.effect_mandelbrot((self.box[2] - self.box[0], self.box[3] - self.box[1]),
                                               (-2, -1.5, 1, 1.5), 40).convert("RGB")
            return True
        if not self.aim(exe, only):
            return False
        if self.toasts:                                  # eigene Meldung nicht mit aufnehmen
            self.untoast()
            time.sleep(0.05)
        self.img = ImageGrab.grab(self.box, all_screens=True)
        return True

    def watch_mouse(self):
        """Je Fenster nur die letzte Stelle, nur im Arbeitsspeicher."""
        now = time.monotonic()
        if not self.u or now - self.mouse[0] < REST_MS / 1000:
            return
        p = w.POINT()
        if not self.u.GetCursorPos(ctypes.byref(p)):     # z. B. Bildschirm gesperrt
            return
        seen = self.u.GetForegroundWindow(), (p.x, p.y)
        if seen == self.mouse[1:] and self.rest.get(seen[0]) != seen[1]:
            r = w.RECT()                                 # auf dem Weg zum Knopf ist das Spiel noch vorn, die Maus aber schon draußen
            if self.u.GetWindowRect(seen[0], ctypes.byref(r)) and r.left <= p.x < r.right and r.top <= p.y < r.bottom:
                self.rest.pop(seen[0], None)
                self.rest[seen[0]] = seen[1]
                for old in list(self.rest)[:-4]:
                    del self.rest[old]
        self.mouse = now, *seen

    def pointer(self):
        """Stelle der Maus im Bild des Spiels als Anteil: jetzt, sonst wo sie dort zuletzt ruhte -> [x, y] oder None"""
        x, y, r, b = self.box
        p = w.POINT()
        spots = [(p.x, p.y)] if self.u and self.over and self.u.GetCursorPos(ctypes.byref(p)) else []
        if self.game in self.rest:
            spots.append(self.rest[self.game])
        return next(([round((i - x) / (r - x), 5), round((j - y) / (b - y), 5)] for i, j in spots if x <= i < r and y <= j < b), None)

    def frame(self):
        t0, (x, y, r, b) = time.monotonic(), self.box
        width, height = r - x, b - y
        win = self._window(x, y, width, height)
        c = tk.Canvas(win, width=width, height=height, highlightthickness=0, cursor="crosshair", bg=BG)
        c.pack()
        self.dark = ImageTk.PhotoImage(ImageEnhance.Brightness(self.img).enhance(0.4), master=win)
        c.create_image(0, 0, image=self.dark, anchor="nw")
        clear = c.create_image(0, 0, anchor="nw")
        line = c.create_rectangle(-9, -9, -9, -9, outline=ACCENT, width=3)
        c.create_text(width // 2, height - 40, text=i18n.tr("Rahmen ziehen  ·  Esc = abbrechen"), fill=TEXT,
                      font=("Segoe UI", 16))
        start, last = [], [0.0]

        def draw(box):
            self.light = ImageTk.PhotoImage(self.img.crop(box), master=win)
            c.itemconfigure(clear, image=self.light)
            c.coords(clear, box[0], box[1])
            c.coords(line, *box)

        def press(e):
            start[:] = e.x, e.y

        def move(e):
            box = start and norm(*start, e.x, e.y, width, height)
            if box and time.monotonic() - last[0] > 0.03:
                draw(box)
                last[0] = time.monotonic()

        def release(e):
            box = start and norm(*start, e.x, e.y, width, height)
            start.clear()
            if box:
                self.share = to_share(box, (width, height))
                self.close()
                self.save(box)
        c.bind("<ButtonPress-1>", press)
        c.bind("<B1-Motion>", move)
        c.bind("<ButtonRelease-1>", release)
        c.bind("<ButtonPress-3>", self.cancel)
        win.bind("<Escape>", self.cancel)
        if self.share:
            draw(from_share(self.share, (width, height)))
        win.deiconify()
        ok = self.front(win)
        self.tell("open", what="frame", ms=round((time.monotonic() - t0) * 1000), focus=ok)

    def cancel(self, _=None):
        self.close()
        self.tell("cancel")

    def save(self, box):
        path = Path(self.out)
        path.parent.mkdir(parents=True, exist_ok=True)
        cut, size = self.img.crop(box), self.img.size
        page = beside(box, size) if self.watch and not self.place else None
        opened = self.img.crop(page) if page else None
        cut.save(path, quality=92, subsampling=0)
        self.img = None                                  # das ganze Bild nicht länger behalten
        whole = (self.ref or {}).get("read") == "recipe" and cut.size == size
        self.tell("shot", file=path.name, size=cut.size, share=self.share, **({"mouse": self.pointer()} if whole else {}))
        if self.done:                                    # ein Fenster über dem Spiel, manches Vollbild flackert dabei
            self.toast(self.done, 600 if self.watch else 1200)       # so lange sieht das Mitlesen nichts
        if self.watch and not self.place:
            now = time.monotonic()
            self.looking = {"ref": self.ref, "dir": path.parent, "parts": {"list": [box, small(cut)], "page": [page, small(opened) if page else None]}, "still": {}, "rest": {}, "since": now, "until": now + LOOK_MAX, "n": 0}
            if page:                                     # die Quest, die beim Tipp schon offen ist: Der Spieler klickt gleich weiter
                self.seen(self.looking, "page", opened)
            self.root.after(LOOK_MS, self.look, self.looking)

    def seen(self, job, part, cut):
        path = job["dir"] / f"lesen-{time.time_ns()}.png"

        def keep():
            try:
                cut.save(path, compress_level=1)
            except Exception as e:  # noqa: BLE001 - z. B. Platte voll; im Faden erführe es sonst niemand
                path.unlink(missing_ok=True)
                return self.say({"ev": "error", "ref": job["ref"], "why": e.__class__.__name__})
            self.say({"ev": "look", "ref": job["ref"], "file": path.name, "part": part})
        self.later(keep)

    def later(self, fn):
        """Der Reihe nach im Hintergrund, damit „fertig“ nie vor dem letzten Bild ankommt."""
        self.disk.submit(fn) if self.disk else fn()

    # -------- Mitlesen: neue Bilder der Liste und der Fläche daneben, solange der Spieler scrollt oder Quests anwählt
    def look(self, job):
        if job is not self.looking:
            return
        try:
            now, fg = time.monotonic(), foreground()
            # Nur dieses Fenster: Wechselt der Spieler woandershin, ist sofort Schluss
            if not fg or self.u.GetForegroundWindow() != self.game or fg[1] != self.box or now > job["until"] \
                    or now - job["since"] > LOOK_IDLE or job["n"] >= LOOK_PICS:
                return self.looked()
            if not self.toasts:                          # eigene Meldung nicht mit aufnehmen
                x, y = self.box[:2]
                cuts = {k: self.grab(k, (x + p[0][0], y + p[0][1], x + p[0][2], y + p[0][3])) for k, p in job["parts"].items() if p[0]}
                if self.u.GetForegroundWindow() != self.game:        # gerade gewechselt: vielleicht schon das andere Fenster
                    return self.looked()
                for part, cut in cuts.items():
                    look, last = small(cut), job["parts"][part][1]
                    before, job["still"][part] = job["still"].get(part), look
                    still = before and not moved(look, before)
                    flow = job.setdefault("flow", {}).setdefault(part, {"seen": [], "moves": [], "twice": [], "tiles": None, "then": None, "calm": []})
                    diff = change(look, before) if before else None
                    n = sum(diff.histogram()[1:]) if before else 0
                    rests = steady(flow["seen"], n)
                    if before:
                        flow["calm"] = flow["calm"][-19:] + [still]
                    if before and not still:
                        flow["seen"] = flow["seen"][-79:] + [n]
                    tiles, flow["tiles"] = flow["tiles"], fields(diff) if before else None
                    if rests and not still and tiles:
                        flow["moves"] = flow["moves"][-29:] + [flow["tiles"]]
                        flow["twice"] = flow["twice"][-29:] + [ImageChops.darker(tiles, flow["tiles"])]
                    where = quiet(flow["moves"], flow["twice"]) if rests else None
                    # Erst, wenn es stillsteht: Beim Scrollen und Einblenden ist die Schrift nicht zu lesen
                    if still:
                        job["rest"].pop(part, None)
                    elif where and (not last or turned((look, before), flow["then"] or (last,), where)):       # umgeblättert, und die neue Seite steht
                        job["rest"].pop(part, None)
                    else:
                        since, wait = job["rest"].setdefault(part, (now, LOOK_REST[part]))
                        if now - since < wait:
                            continue
                        # Bewegt sich dort immer etwas: seltener. Ist es nur der Hintergrund, noch seltener, jedes Bild kostet Lesezeit
                        job["rest"][part] = now, min(wait * 2, 9.6 if where else 2.4)
                    if last and not moved(look, last):
                        continue
                    job["parts"][part][1] = look
                    flow["then"] = (look, before) if still or rests else None      # mitten in einer Bewegung zeigt der Blick davor etwas anderes
                    job.update(since=now, n=job["n"] + 1)
                    self.seen(job, part, cut)
        except Exception:
            self.looked()
            raise
        self.root.after(LOOK_MS, self.look, job)

    def final(self):
        """„Fertig“ am Tablet: Was gerade offen ist, soll nicht fehlen, auch wenn es eben erst aufging."""
        job, fg = self.looking, foreground()
        if not job or not fg or self.u.GetForegroundWindow() != self.game or fg[1] != self.box:
            return
        if self.toasts:
            self.untoast()
            time.sleep(0.05)                             # bis sie vom Bildschirm ist
        for part, (box, last) in job["parts"].items():
            if box:
                spot = tuple(v + self.box[i % 2] for i, v in enumerate(box))
                before = small(self.grab(part, spot))
                time.sleep(0.06)
                cut = self.grab(part, spot)
                n, flow = sum(change(small(cut), before).histogram()[1:]), job.get("flow", {}).get(part, {"seen": [], "calm": []})
                # Steht der Hintergrund meist still, stammt die gewohnte Bewegung vom Umblättern selbst
                rests = steady(flow["seen"], n) and (n <= 3000 or 2 * sum(flow["calm"]) < len(flow["calm"]))
                if self.u.GetForegroundWindow() == self.game and (n < 40 or rests) and (not last or moved(cut, last)):   # nicht mitten im Umblättern
                    self.seen(job, part, cut)

    def grab(self, part, box):
        """Ausschnitt des Bildschirms. Pillow nimmt dafür jedes Mal alle Bildschirme auf, das dauert zehnmal so lange."""
        if part not in self.grabs:
            self.grabs[part] = Grabber()
        return self.grabs[part].image(box)

    def looked(self):
        job, self.looking = self.looking, None
        while self.grabs:
            self.grabs.popitem()[1].close()
        if job:
            self.later(lambda: self.say({"ev": "looked", "ref": job["ref"]}))

    def toast(self, text, ms=1200):
        """Kurze Meldung, nimmt dem Spiel die Tastatur nicht weg."""
        self.untoast()
        text = i18n.tr(text)
        x, y, r, b = self.box
        t = tk.Toplevel(self.root, bg=ACCENT)
        t.overrideredirect(True)
        t.attributes("-topmost", True, "-disabled", True)
        tk.Label(t, text=text, bg=BG, fg=TEXT, font=("Segoe UI", 14), padx=18, pady=8).pack(padx=2, pady=2)
        t.geometry(f"+{(x + r) // 2 - 130}+{b - 120}")
        self.toasts.append(t)
        self.root.after(ms, lambda: t in self.toasts and self.untoast())

    def untoast(self):
        while self.toasts:
            self.toasts.pop().destroy()
        self.root.update_idletasks()

    # -------- Notiz
    def note(self, text="", title="Notiz", most=MAX_TEXT):
        t0 = time.monotonic()
        x, y, r, b = self.box
        width, height = 720, 190
        win = self._window((x + r - width) // 2, y + (b - y) * 2 // 3, width, height)
        win.configure(highlightbackground=ACCENT, highlightthickness=2)
        tk.Label(win, text=i18n.tr(title), bg=BG, fg=ACCENT, font=("Segoe UI Semibold", 13)).pack(anchor="w", padx=16, pady=(10, 4))
        f = tk.Text(win, height=4, wrap="word", bg=FIELD, fg=TEXT, insertbackground=TEXT, relief="flat", undo=True,
                    font=("Segoe UI", 14), padx=10, pady=6)
        hint = tk.Label(win, text=i18n.tr("Enter = fertig  ·  Umschalt+Enter = neue Zeile  ·  Esc = abbrechen"), bg=BG, fg=MUTED,
                        font=("Segoe UI", 10))
        hint.pack(side="bottom", anchor="w", padx=16, pady=(4, 8))
        f.pack(fill="both", expand=True, padx=14)
        f.insert("1.0", text)
        self.field = f

        def enter(e):
            if e.state & 1:                              # Umschalt: Zeilenumbruch
                return None
            value = f.get("1.0", "end").strip()
            if len(value) > most:                    # nichts still abschneiden
                hint.configure(text=i18n.tr(f"Zu lang: {len(value)} von höchstens {most} Zeichen"), fg=ACCENT)
                return "break"
            self.close()
            self.tell("note", text=value)
            return "break"
        f.bind("<Return>", enter)
        win.bind("<Escape>", self.cancel)
        win.deiconify()
        ok = self.front(win)
        f.focus_force()
        self.tell("open", what="note", ms=round((time.monotonic() - t0) * 1000), focus=ok)

    # -------- Befehle vom Hub
    def run(self, job):
        """{"cmd": "shot" | "frame" | "note" | "timer" | "stop" | "inside" (Text steht im Rahmen, daneben ist nur das Spiel), "watch": danach mitlesen, "ref": {...}, "out": Pfad, "share": [...] | None, "text": "",
        "title": "", "max": Zeichen, "exe": Programm des Spiels, "only": nur dessen Fenster, nie das vordere}"""
        i18n.set_lang(job.get("lang", i18n.SOURCE))
        if job["cmd"] == "inside":
            if self.looking and self.looking["ref"] == job.get("ref"):
                self.looking["parts"]["page"][0] = None
                if "page" in self.grabs:
                    self.grabs.pop("page").close()
            return
        try:
            if job["cmd"] == "stop":
                self.final()
        finally:
            if job["cmd"] != "timer":
                self.looked()
        if job["cmd"] == "stop":
            return
        if job["cmd"] == "timer":
            self.ring()
            return
        if self.win and self.field:                      # angefangene Notiz: nur wieder nach vorn holen
            self.tell("open", what="note", ms=0, focus=self.front(self.win))
            return
        self.close()                                     # ein offener Rahmen beginnt neu, vielleicht lag er falsch
        self.ref, self.store = job.get("ref"), job.get("store")
        if job["cmd"] == "note" and not self.place:      # braucht kein Bild, nur einen Platz
            if not self.aim(job.get("exe")):
                self.game, self.box = None, (0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        elif not self.capture(job.get("exe"), job.get("only") is True):
            self.tell("error", why="game_back" if job.get("exe") else "kein Fenster vorn")
            return
        self.out, self.share, self.done = job.get("out"), job.get("share"), job.get("done", "Gemerkt")
        self.watch = job.get("watch") is True
        if job["cmd"] == "note":
            self.note(job.get("text", ""), job.get("title", "Notiz"), job.get("max", MAX_TEXT))
        elif job["cmd"] == "shot" and self.share:
            self.save(from_share(self.share, self.img.size))
        else:
            self.frame()

    def ring(self):
        import winsound
        fg = foreground()
        if fg:
            self.box = fg[1]
        elif not hasattr(self, "box"):
            self.box = 0, 0, self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        winsound.PlaySound("SystemExclamation", winsound.SND_ALIAS | winsound.SND_ASYNC)
        self.toast("Timer abgelaufen", 6000)

    def poll(self):
        try:
            job = self.jobs.get_nowait()
        except queue.Empty:
            job = {}
        if job is None:                                  # Hub beendet: Angefangenes sichern, er holt es beim nächsten Start nach
            text = self.field.get("1.0", "end").strip() if self.field else ""
            try:
                if text and self.store:
                    save_draft(self.store, self.ref, text)
            finally:
                self.root.destroy()
            return
        if job:
            try:
                self.run(job)
            except Exception as e:  # noqa: BLE001 - z. B. Bildschirm gesperrt: melden, weiterlaufen
                self.close()
                self.tell("error", why=f"{e.__class__.__name__}: {e}")
        self.watch_mouse()
        self.root.after(POLL_MS, self.poll)


def main():
    ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))      # echte Pixel

    lock = threading.Lock()

    def say(msg):
        with lock:                                       # auch aus dem Faden zum Speichern
            sys.stdout.write(json.dumps(msg) + "\n")
            sys.stdout.flush()
    s = Snip(say)

    def read():
        for line in sys.stdin:
            s.jobs.put(json.loads(line))
        s.jobs.put(None)
    threading.Thread(target=read, daemon=True).start()
    s.poll()
    say({"ev": "ready"})
    s.root.mainloop()


if __name__ == "__main__":
    main()
