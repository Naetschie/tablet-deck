"""Kisten einer Runde abgleichen: verbindet die Liste der Kisten (storage.py) mit dem Koop-Server (koop.py), der Stand liegt in rounds.py.

Gesendet wird nur, was gelesen wurde, während die Runde für das Spiel eingeschaltet war, und was der Spieler ausdrücklich dazugibt (give). Eine Solo-Welt bleibt so
draußen. Hat jemand den Schalter vergessen, passen Kisten gleichen Namens nicht zum Stand der Runde: Ab der zweiten hält der Hub an und fragt (hold).
Fällt das Netz weg, geht alles wie ohne Runde weiter, Gelesenes wird nachgereicht."""
import asyncio
import base64
import json
import logging
import re
import shutil
import threading
import time
import zlib

from . import i18n, trade
from .koop import Refused
from .quests import key as plain
from .rounds import FULL, PIC, ROUND, Round, number, sound, text
from .storage import shape

log = logging.getLogger("koop")
ENTER_S = 180                   # so lange darf der erste Abgleich dauern
TICK_S = 5
AGAIN_S = 30                    # nach einem Fehler
MAX_AGE = 29 * 24 * 3600 * 1000 # ältere Lesungen nimmt der Server nicht an (30 Tage), sie gelten als so alt
PART = {"bad_age", "bad_key", "bad_title", "bad_cells", "bad_icon", "bad_name", "bad_label", "bad_text", "bad_map", "not_yours", "too_many", "full"}      # liegt an dieser einen Kiste, nicht an der Verbindung
GONE_MS = 7 * 24 * 3600 * 1000  # so lange lässt sich eine entfernte Kiste zurückholen
MAX_GONE = 5
TRIES = 5                       # so oft kommt uns ein anderer Hub mit einem neuen Ding zuvor


LATER_S = 600
OLD_MS = 600_000                # Rucksack so lange nicht geöffnet: Im Tauschplan steht „länger her“
MAX_TRADE = 24                  # so viele Sorten verteilt ein Plan


def state_of(cells):
    """Kennung eines früheren Stands: Mehrere sind oft nur Sekunden auseinander."""
    return zlib.crc32(json.dumps(sorted(cells, key=lambda c: c[:2])).encode())


class Share:
    def __init__(self, koop, keep, clock=time.time):
        self.koop, self.keep, self.chests, self.clock = koop, keep, keep.chests, clock
        self.rounds, self.players = {}, {}      # (Spiel, Runde) -> Round; Runde -> {Person: {"name", "lang", "on"}}
        self.goal = self.at = None              # (Spiel, Runde), die gerade betreten wird; und die, in der wir sind
        self.wake, self.fresh = asyncio.Event(), False
        self.pause, self.broken, self.lock = 0, None, threading.Lock()      # nach einem Fehler erst dann weiter; Fehler beim Annehmen; für rounds
        self.told = {}                          # (Runde, Ding) -> zuletzt genannter Name
        self.shown = None                       # was die Tablets zuletzt über ihre Runden erfuhren
        self.later = {}                         # (Runde, Stelle oder None für den Rucksack) -> ab wann wieder versucht wird, es zurückzunehmen
        self.placed = {}                        # Spiel -> Stellen der Mitspieler, die auf der Karte sind
        self.said = None                        # zuletzt geloggter Fehler
        koop.share = self.chests.share = self

    # -------- für storage.py, auch aus anderen Threads
    def round(self, gid, rid):
        with self.lock:
            if (gid, rid) not in self.rounds:
                self.rounds[gid, rid] = Round(self.chests.folder(gid) / "runde" / rid, self.clock)
            return self.rounds[gid, rid]

    def wanted(self):
        """{(Spiel, Runde)}, die eingeschaltet sind"""
        s = self.koop.setting()
        return {(g, r) for g, r in s["active"].items() if ROUND.fullmatch(r)} if s["on"] else set()

    def turn(self):
        """Runden ein- und ausschalten, wie es in den Einstellungen steht."""
        active = self.wanted()
        with self.lock:
            there = set(self.rounds)
        for at in active | there:
            try:
                self.round(*at).switch(at in active)
            except OSError as e:
                log.warning("Koop: Stand der Runde nicht gespeichert (%s)", e.__class__.__name__)
        self.pause = 0
        self.later.clear()
        self.wake.set()

    def active(self, gid):
        """Eingeschaltete Runde dieses Spiels -> Round oder None"""
        s = self.koop.setting()
        rid = s["active"].get(gid) if s["on"] else None
        return self.round(gid, rid) if rid and ROUND.fullmatch(rid) else None

    def merge(self, gid, d):
        """Liste fürs Anzeigen und Rechnen: die eigene (d, eine Kopie) mit der Runde."""
        r = self.active(gid)
        if not r:
            return d
        people = self.players.get(r.dir.name)
        d = r.merged(d, self.lang(), self.speak(r.dir.name))
        for b in d["boxes"]:
            if b.get("by"):
                b["who"] = (people or {}).get(b["by"], {}).get("name", "") if b["by"] != r.me else ""
        return d

    def looked(self, gid, title, at):
        if r := self.active(gid):
            try:
                r.look(title, at)
            except OSError as e:
                log.warning("Koop: Stand der Runde nicht gespeichert (%s)", e.__class__.__name__)

    def bagged(self, gid, at, whole):
        """Der Rucksack war gerade offen. whole: kein Platz verdeckt -> zählt er erst jetzt beim Tauschen mit? Das Tablet weiß es sonst nicht, wenn darin alles beim Alten ist."""
        r = self.active(gid)
        if not r:
            return False
        was = r.bag_known()
        r.bag_seen = at
        r.bag_full = at if whole else r.bag_full
        return r.bag_known() and not was

    def foreign(self, gid, box, cells, same):
        """Siehe Round.foreign"""
        r = self.active(gid)
        return bool(r and r.foreign(box, cells, same))

    def count(self, gid, title, cell):
        r = self.active(gid)
        return r and r.count(title, cell)

    def when(self, gid, began, now):
        """Zeit einer Lesung. War die Kiste schon offen, als die Runde eingeschaltet wurde, gilt der Anfang: Vielleicht war das noch die andere Welt."""
        r = self.active(gid)
        return began if r and r.start and began < r.start else now

    def every(self, gid):
        """Alle Runden dieses Spiels, auch ausgeschaltete"""
        return [self.round(gid, f.name) for f in (self.chests.folder(gid) / "runde").glob("*") if ROUND.fullmatch(f.name)]

    def bag_gone(self, gid):
        for r in self.every(gid):
            r.void()
        self.poke()

    def dropped(self, gid, own=None, box=None):
        """Aus der Liste genommen -> gilt es auch für die Runde? Siehe Round.reaches."""
        if own and own.get("own"):
            self.bag_gone(gid)
        r = self.active(gid)
        how = r.drop(own, box) if r else None
        if how:
            self.poke()
        return how

    def image(self, gid, name):
        r = self.active(gid)
        f = r.dir / name if r and PIC.fullmatch(name) else None
        return f.read_bytes() if f and f.is_file() else None

    def poke(self):
        """Es gibt etwas zu tun. Auch aus einem anderen Thread."""
        try:
            asyncio.get_running_loop()
            self.wake.set()
        except RuntimeError:
            if self.chests.loop:
                self.chests.loop.call_soon_threadsafe(self.wake.set)

    def lang(self):
        return self.koop.setting().get("lang") or i18n.lang()

    # -------- vom Server, der Reihe nach
    async def on(self, m):
        t, rid = m.get("t"), m.get("round")
        if not self.goal or rid != self.goal[1]:
            return
        r = self.round(*self.goal)
        try:
            await self.take(r, t, rid, m)
        except OSError as e:                    # Platte voll, Datei gesperrt: Was hier fehlt, holt der nächste Abgleich. Die Verbindung bleibt
            self.broken, self.goal, self.at = e, None, None
        self.wake.set()

    async def take(self, r, t, rid, m):
        if t == "welcome":
            r.can = sorted({x for x in m["can"] if isinstance(x, str)}) if isinstance(m.get("can"), list) else []
            r.welcome(m.get("full") is True)
            if m.get("full") is True:
                self.told = {k: v for k, v in self.told.items() if k[0] != rid}
        elif t == "state":
            if isinstance(m.get("players"), list):
                self.players[rid] = {p["id"]: {"name": text(p.get("name"), 80), "lang": text(p.get("lang"), 2), "on": p.get("on") is True}
                                     for p in m["players"][:50] if isinstance(p, dict) and number(p.get("id"), 1, 2 ** 53)}
            await asyncio.to_thread(r.state, *self.keep.bridge.mapfollow.libs, m)
            if isinstance(m.get("players"), list) and not r.new:
                await asyncio.to_thread(r.stay, set(self.players[rid]))
            self.fresh = not r.new
        elif t == "ready":
            await asyncio.to_thread(r.ready, m.get("rev"), m.get("epoch"))
            self.fresh = True
        elif t == "closed":
            self.goal = self.at = None

    def gone(self):
        """Verbindung weg."""
        if self.at:
            try:
                self.round(*self.at).lost()
            except OSError as e:
                log.warning("Koop: Stand der Runde nicht gespeichert (%s)", e.__class__.__name__)
        self.goal = self.at = self.broken = None
        self.pause = 0
        for p in (p for there in self.players.values() for p in there.values()):
            p["on"] = False
        self.fresh = True
        self.wake.set()

    # -------- Arbeit
    async def run(self):
        while True:
            try:
                await asyncio.wait_for(self.wake.wait(), TICK_S)
            except TimeoutError:
                pass
            self.wake.clear()
            try:
                if time.monotonic() >= self.pause:
                    await self.step()
                    self.said = None
            except Exception as e:              # noqa: BLE001 - der Abgleich darf den Hub nie stören
                why = getattr(e, "why", None) or str(e) or e.__class__.__name__
                if why != self.said and self.koop.account:
                    self.said = why
                    log.warning("Koop: Kisten gerade nicht abgeglichen (%s)", why, exc_info=not isinstance(e, (ValueError, OSError)))
                self.pause = time.monotonic() + AGAIN_S if self.koop.account else 0
            info = {g: self.info(g) for g in {*self.koop.setting()["active"], *(x["game"] for x in self.koop.known), *(self.shown or ())}}
            if self.fresh or info != self.shown:
                self.fresh, self.shown = False, info
                placed = {g: p for g in info if (p := self.places(g))}
                if placed != self.placed:
                    self.placed = placed
                    await self.keep.store_changed()      # auch auf der Karte
                else:
                    await self.keep.refresh()

    async def step(self):
        active = self.wanted()
        for at in active | set(self.rounds):
            self.round(*at).switch(at in active)
        if self.broken:
            e, self.broken = self.broken, None
            raise e
        if not self.koop.account:
            return
        await self.tidy()
        for at, r in list(self.rounds.items()):
            if at != self.at:
                await self.recall(r)
        if not active and not self.at:
            return
        follow = self.keep.bridge.mapfollow
        if not follow.libs and not await follow.work(follow._libs):
            return
        if not self.koop.account:               # inzwischen weg
            return
        want = next((at for at in active if at[0] == self.keep.bridge.game), self.at if self.at in active else next(iter(sorted(active)), None))
        if want != self.at or want and self.round(*want).lang != self.lang():
            if self.at and self.at != want:
                self.round(*self.at).lost()     # ab jetzt erfahren wir dort nichts mehr
            self.at, self.goal = None, want
            if not want:
                await self.koop.ask("away")
                return
            r = self.round(*want)
            r.me = self.koop.account["person"]
            lang = self.lang()
            if r.lang != lang:
                self.told = {k: v for k, v in self.told.items() if k[0] != want[1]}
            r.speaks(lang)
            r.refused, r.nothing = {}, {}
            await self.koop.ask("enter", ENTER_S, round=want[1], lang=lang, since=r.rev, epoch=r.epoch)
            if self.goal != want:               # dabei ging etwas schief, oder die Runde wurde gerade gelöscht
                self.wake.set()
                return
            self.at = want
        if at := self.at:
            if "pins" in self.round(*at).can:
                await self.push_pins(*at)
            if self.at == at:                   # unterwegs kann die Verbindung weg sein
                await self.push(at[0], self.round(*at))

    async def recall(self, r):
        """Zurücknehmen geht auch in einer ausgeschalteten Runde: Sonst sähen es die anderen, bis er sie wieder einschaltet."""
        def due(key):                           # eben abgelehnt: erst später wieder, Neues aber sofort
            return time.monotonic() >= self.later.get((r.dir.name, key), 0)
        keys = [k for k, p in list(r.todo.items()) if p is None and due(k)] if "pins" in r.can else []
        bag = "bags" in r.can and r.bag_off() and due(None)
        for key in keys:
            try:
                await self.koop.ask("unpin", key=key, round=r.dir.name)
            except Refused as e:
                if e.why not in PART:           # bleibt vorgemerkt und hält die übrigen Runden nicht auf
                    self.later[r.dir.name, key] = time.monotonic() + LATER_S
                    log.warning("Koop: Zurücknehmen ging nicht (%s)", e.why)
                    continue
            with r.lock:
                if r.todo.get(key, False) is None:
                    del r.todo[key]
        if bag:
            try:
                await self.unbag(r)
            except Refused as e:
                self.later[r.dir.name, None] = time.monotonic() + LATER_S
                log.warning("Koop: Zurücknehmen ging nicht (%s)", e.why)
        if keys or bag:
            await asyncio.to_thread(r.save)

    async def unbag(self, r):
        await self.koop.ask("bag", cells=None, round=r.dir.name)
        r.bag_sent, r.bag_out, r.bag_void = 0, False, False

    async def show(self, r, bag):
        """Rucksack an die Runde. Abgebrochen wird, wenn er inzwischen zu vergessen ist: andere Figur, oder es war das falsche Fenster."""
        def off():
            return not r.start or r.hold or r.odd or not r.bag or r.bag_void or bag["voids"] != r.voids
        if off():
            return
        r.bag_out = True                        # schon vorher gemerkt: Geht die Antwort verloren, haben ihn die anderen trotzdem
        await asyncio.to_thread(r.save)
        if off():
            return
        try:
            await self.koop.ask("bag", cells=[[c, w, r.map[t], n] for c, w, t, n in bag["cells"] if t in r.map], age=self.age(r, bag["at"]))
        except Refused as e:
            if e.why not in PART:
                raise
            log.warning("Koop: Der Rucksack passt nicht in die Runde (%s)", e.why)
        r.bag_sent = bag["at"]

    async def push_pins(self, gid, rid):
        r = self.round(gid, rid)
        for key in list(r.todo):
            if key not in r.todo:
                continue
            at = r.todo[key]                    # jetzt erst: Inzwischen ist sie vielleicht zurückgenommen
            try:
                await (self.koop.ask("pin", key=key, **{k: at[k] for k in ("label", "text", "map", "lng", "lat", "new")}) if at else self.koop.ask("unpin", key=key))
            except Refused as e:
                if e.why not in PART:
                    raise
                log.warning("Koop: Eine Stelle auf der Karte passt nicht in die Runde (%s)", e.why)
                await self.keep.tell({"t": "keep_info", "why": "pin_refused"}, gid)
            with r.lock:
                if r.todo.get(key, False) == at:    # inzwischen nicht noch einmal geändert
                    del r.todo[key]
            self.fresh = True
        await asyncio.to_thread(r.save)

    async def tidy(self):
        """Runden, in denen wir nicht mehr sind: weg damit."""
        mine = {r["id"] for r in self.koop.account["rounds"]}

        def work():
            for f in self.chests.folder("x").parent.glob("*/runde/*"):
                if f.name not in mine:
                    shutil.rmtree(f, ignore_errors=True)
        if getattr(self, "tidied", None) != mine:
            self.tidied = mine
            with self.lock:
                for at in [at for at in self.rounds if at[1] not in mine]:
                    del self.rounds[at]
            await asyncio.to_thread(work)
            for f in self.chests.folder("x").parent.glob("*/runde/*"):        # auch ausgeschaltete: Vielleicht ist dort noch etwas zurückzunehmen
                if f.name in mine and ROUND.fullmatch(f.name):
                    self.round(f.parent.parent.name, f.name)

    def gather(self, gid, r):
        """Was ist zu senden? (blockierend) -> None: erst neu abgleichen, sonst (Kisten, Dinge ohne Entsprechung, Paare zum Nachfragen, Namen)"""
        (cv, np), lang = self.keep.bridge.mapfollow.libs, self.lang()
        with self.chests.lock:
            d, own = json.loads(json.dumps(self.chests.load(gid))), dict(self.chests.known(cv, np, gid))
        with r.lock:                                # bis zum Schluss: Ein Ding, das nach dem Vergleich dazukommt, gälte sonst als verglichen
            got = r.match(cv, np, own)
            if got is None:
                return None
            return r.unsent(d["boxes"]), set(got[0]) - set(r.nothing), got[1], {t["id"]: (t["name"], t.get("hand") in (True, lang)) for t in d["things"] if t["name"]}, set(r.things), r.own_bag(d["boxes"]) if "bags" in r.can else None

    async def push(self, gid, r):
        """Was der Server an einer Kiste oder einem Ding nicht annimmt, hält die übrigen nicht auf (PART). Alles andere betrifft jede Anfrage: später noch einmal."""
        stale = 0
        while r.start:
            got = await asyncio.to_thread(self.gather, gid, r)
            if got is None:
                self.at = None
                self.wake.set()
                return
            boxes, new, ask, names, known, bag = got
            missing = [t for t in dict.fromkeys(c[2] for b in [*boxes, *([bag] if bag else [])] for c in b["cells"]) if t in new]
            if not missing:
                break
            for t in missing:
                top = r.unchanged(known)
                if top is None or not r.start:      # inzwischen kam ein fremdes Ding dazu, vielleicht dasselbe: erst vergleichen
                    break
                icon = await asyncio.to_thread((self.chests.folder(gid) / f"kiste-{t}.jpg").read_bytes)
                try:
                    m = await self.koop.ask("thing", icon=base64.b64encode(icon).decode(), seen=top)
                except Refused as e:
                    if e.why not in PART:
                        raise
                    log.warning("Koop: Ein Ding passt nicht in die Runde (%s)", e.why)
                    r.nothing[t] = e.why, r.now()
                    continue
                if m.get("t") == "stale":           # jemand war schneller, vielleicht mit demselben Ding: erst vergleichen
                    stale += 1
                    if stale > TRIES:
                        raise ValueError("Dinge ändern sich gerade zu schnell")
                    await asyncio.to_thread(r.state, *self.keep.bridge.mapfollow.libs, m)
                    break
                if not number(m.get("id"), 1, 2 ** 53):
                    raise ValueError("Der Koop-Server antwortet nicht")
                known.add(m["id"])
                r.learn(t, m["id"], next((b for a, b in ask if a == t), None))
        if not r.start:
            return
        for b in boxes:
            key = shape(b["title"])
            if any(r.nothing.get(c[2], ("",))[0] in FULL and c[2] not in r.map for c in b["cells"]):       # für ein Ding darin ist kein Platz: Ohne es wäre die Kiste für die anderen falsch
                continue
            try:
                await self.koop.ask("box", key=key, title=b["title"], cells=[[c, w, r.map[t], n] for c, w, t, n in b["cells"] if t in r.map], age=self.age(r, b["at"]))
            except Refused as e:
                if e.why == "bad_thing":            # unsere Nummern stimmen nicht mehr
                    r.rev, self.at = 0, None
                if e.why not in PART:
                    raise
                log.warning("Koop: Eine Kiste passt nicht in die Runde (%s)", e.why)
                r.refused[key] = b["at"], e.why, r.now()
                continue
            r.sent[key] = r.given[key] = b["at"]
            r.refused.pop(key, None)
            r.sure.pop(key, None)
        if "bags" in r.can and r.bag_off():
            await self.unbag(r)
        elif bag:
            await self.show(r, bag)
        for key, at in list(r.drops.items()) if not r.hold else ():
            try:
                await self.koop.ask("drop", key=key, age=self.age(r, at))
            except Refused as e:
                if e.why not in PART:
                    raise
            if r.drops.get(key) == at:
                del r.drops[key]
        lang = r.lang
        for own, (name, hand) in names.items() if not r.hold else ():
            thing, name = r.map.get(own), text(name, 80).strip()
            was = r.votes.get(thing, {}).get(r.me, {})
            if not r.start or not thing or not name or self.told.get((r.dir.name, thing)) == (name, hand) or (was.get("name"), was.get("lang")) == (name, lang) and was["hand"] >= hand:
                continue
            try:
                await self.koop.ask("vote", thing=thing, name=name, hand=hand)
            except Refused as e:
                if e.why not in PART:
                    raise
            self.told[r.dir.name, thing] = name, hand
        await asyncio.to_thread(r.save)

    @staticmethod
    def age(r, at):
        return min(MAX_AGE, max(0, r.now() - at))

    # -------- am Tablet
    def offer(self, gid, r):
        """Kisten mit #, die es vor der Runde schon gab und dort fehlen -> {Überschrift: wann gelesen}"""
        with self.chests.lock:
            out = {}
            for b in self.chests.calm(gid)["boxes"]:
                if r.mine(b) and r.start and shape(b["title"]) not in r.boxes and not r.belongs(b):
                    out[b["title"]] = max(out.get(b["title"], 0), r.seen(b))
            return out

    def speak(self, rid):
        """{Person: Sprache} oder None, solange noch niemand bekannt ist"""
        return {p: v["lang"] for p, v in self.players[rid].items()} if self.players.get(rid) else None

    def info(self, gid):
        """Fürs Tablet: Runden dieses Spiels, die eingeschaltete und was dazu zu fragen ist. None: nichts zu teilen."""
        if not self.koop.setting()["on"]:
            return None
        r = self.active(gid)
        rounds = [{"id": x["id"], "name": x["name"]} for x in self.koop.known if x["game"] == gid]
        if r and not any(x["id"] == r.dir.name for x in rounds):
            rounds.append({"id": r.dir.name, "name": ""})        # gerade erst gestartet und noch ohne Netz
        if not rounds:
            return None
        out = {"rounds": rounds, "active": r.dir.name if r else None}
        if r:
            at = gid, r.dir.name
            how = "on" if self.at == at else "off" if not self.koop.account or self.said else "rest" if self.at else "wait"      # rest: gerade läuft ein anderes Spiel
            out |= {"state": how, "hold": r.hold, "odd": r.strange(), "full": r.full(), "offer": sorted(self.offer(gid, r)),
                    "still": r.still, "asks": r.doubts(self.lang(), self.speak(r.dir.name)),
                    "heard": r.heard, "gone": [{**b, "by": self.who(r, b["by"])} for b in r.removed(r.now() - GONE_MS)[:MAX_GONE]] if r.start else [],
                    "can": r.can, "lead": any(x["id"] == r.dir.name and x.get("lead") for x in self.koop.known), "bag": r.bag, "seen": r.bag_known(), "bags": self.bags(r),
                    "with": sorted(p["name"] for i, p in self.players.get(r.dir.name, {}).items() if p["on"] and i != r.me)}
        return out

    def pinned(self, gid, kind, nid):
        """Teilt er diese Marke oder Notiz mit der Runde?"""
        r = self.active(gid)
        return bool(r and r.pinned(f"{r.tag}-{kind}{nid}"))

    def pin(self, gid, kind, nid, at):
        """at: {"label", "text", "map", "lng", "lat"}, None = nicht mehr teilen -> war es geteilt?"""
        r = self.active(gid)
        if not r:
            return False
        key = f"{r.tag}-{kind}{nid}"
        was = r.pinned(key)
        if at or was:
            if at:
                self.later.pop((r.dir.name, key), None)     # nimmt er sie danach wieder zurück, gilt das sofort
            r.pin(key, at)
            self.poke()
        return was

    def unpin(self, gid, kind, nid):
        """In keiner Runde dieses Spiels mehr teilen -> Kennung der eingeschalteten, wenn es dort geteilt war"""
        on = self.active(gid)
        was = bool(on) and on.pinned(f"{on.tag}-{kind}{nid}")
        self.edited(gid, {(kind, nid): None})
        return on.dir.name if was else None

    def edited(self, gid, entries):
        """Gespeichert: Was geteilt ist und sich geändert hat, geht noch einmal hinaus, in eine ausgeschaltete Runde, sobald sie wieder an ist.
        entries: {(Art, Nummer): Stelle, None = soll keiner mehr sehen}"""
        for r in self.every(gid) if entries else ():
            for (kind, nid), at in entries.items() if r.pins or r.todo else ():
                key = f"{r.tag}-{kind}{nid}"
                now = r.todo.get(key) or r.pins.get(key)
                if r.pinned(key) and now and (not at or any(now[k] != v for k, v in at.items())):
                    r.pin(key, at)
                    self.poke()

    def places(self, gid):
        """Geteilte Stellen auf der Karte, neueste zuerst. "own": von diesem PC, Art und Nummer"""
        r = self.active(gid)
        out = [{"id": k, "own": k[len(r.tag) + 1:] if k.startswith(r.tag + "-") else "", "who": self.who(r, p["by"]), "mine": p["by"] == r.me, **p} for k, p in r.places().items()] if r else []
        return sorted(out, key=lambda p: (-p["ts"], p["id"]))           # bei allen dieselbe Reihenfolge

    def bags(self, r):
        """Rucksäcke, die Mitspieler zeigen"""
        there = self.players.get(r.dir.name, {})
        return [{"id": f"bag:{p}", "title": there[p]["name"], "ts": b["ts"], "items": r.items(b["cells"], self.lang(), self.speak(r.dir.name))}
                for p, b in sorted(r.bags.items()) if p in there and p != r.me]

    def trade(self, gid, r, who, things):
        """Tauschplan: wer dabei sein kann, was sich verteilen lässt und, wenn beides gewählt ist, die Übergaben. Alles nur zum Ansehen."""
        there, now = self.players.get(r.dir.name, {}), r.now()
        with self.chests.lock:
            own = next((b for b in self.chests.load(gid)["boxes"] if b.get("own") and not b.get("loot")), None)
            at = max(own["ts"], r.bag_seen) if own and not own.get("half") else 0
            mine = {t["id"]: (t["name"], f"kiste-{t['id']}.jpg") for t in self.chests.load(gid)["things"]}
        seen = r.bag_known() and at and not r.hold and not r.odd       # sonst ist es vielleicht der aus einer anderen Welt
        people = [{"id": r.me, "name": "", "ts": at if seen else None, "items": r.goods(own["cells"], self.lang(), self.speak(r.dir.name), mine) if seen else {}, "on": True}]
        people += [{"id": p, "name": there[p]["name"], "ts": b["ts"], "items": r.goods(b["cells"], self.lang(), self.speak(r.dir.name)), "on": there[p]["on"]}
                   for p, b in sorted(r.bags.items()) if p in there and p != r.me]
        for p in people:
            p["old"] = p["ts"] is not None and now - p["ts"] > OLD_MS
        on = [p for p in people if p["ts"] is not None and (p["on"] if who is None else p["id"] in who)][:trade.MAX_PEOPLE]
        for k in [k for k in people[0]["items"] if k[0] == "="]:          # noch nicht in der Runde: über den Namen, wenn er eindeutig ist
            same = {o for p in on for o, i in p["items"].items() if o[0] != "=" and "=" + plain(i["name"]) == k}
            if len(same) == 1 and not same & set(people[0]["items"]):
                people[0]["items"][same.pop()] = people[0]["items"].pop(k)
        ware = {}
        for p in on if len(on) > 1 else ():
            for k, i in p["items"].items():
                w = ware.setdefault(k, {"key": k, "name": i["name"], "img": i["img"], "n": 0, "more": False, "stack": False})
                w["n"], w["more"], w["stack"] = w["n"] + i["n"], w["more"] or i["more"], w["stack"] or i["stack"]
        ware = {k: w for k, w in sorted(ware.items(), key=lambda e: e[1]["name"].casefold()) if w.pop("stack")}      # Ausrüstung bleibt außen vor
        picked = [k for k in ware if k in things and not ware[k]["more"]][:MAX_TRADE]
        goods = lambda f, sign: [{**{k: ware[t][k] for k in ("name", "img")}, "n": abs(n)} for t, n in f.items() if n * sign > 0]
        steps = trade.plan([{k: i["n"] for k, i in p["items"].items()} for p in on], picked) if picked else []
        return {"t": "keep_trade", "round": r.dir.name, "most": [trade.MAX_PEOPLE, MAX_TRADE], "people": [{k: p[k] for k in ("id", "name", "ts", "old")} for p in people], "who": [p["id"] for p in on],
                "things": list(ware.values()), "picked": picked, "steps": [{"a": on[a]["id"], "b": on[b]["id"], "give": goods(f, 1), "take": goods(f, -1)} for a, b, f in steps]}

    def who(self, r, person):
        return self.players.get(r.dir.name, {}).get(person, {}).get("name", "") if person != r.me else ""

    async def rename(self, gid, thing, name):
        """Name für ein Ding, das es nur in der Runde gibt -> hat es geklappt?"""
        r = self.active(gid)
        if not r or thing not in r.things or self.at != (gid, r.dir.name):
            return False
        try:
            await self.koop.ask("vote", thing=thing, name=name, hand=True)
        except (ValueError, OSError) as e:
            log.warning("Koop: Name ging gerade nicht (%s)", e)
            return False
        return True

    async def past(self, gid, r, msg):
        """Frühere Stände einer Kiste -> [(Inhalt, von wem, wann)], neueste zuerst, ohne die leeren nach dem Entfernen"""
        box = msg.get("id")
        with self.chests.lock:
            own = next((b["title"] for b in self.chests.calm(gid)["boxes"] if b["id"] == box), None)
        key = r.key(box, own) if self.at == (gid, r.dir.name) else None
        if not key:
            return None, []
        m = await self.koop.ask("history", key=key)
        rows = [b for b in m.get("boxes") or [] if isinstance(b, dict) and b.get("gone") is not True and isinstance(b.get("cells"), list) and number(b.get("age"), 0, 2 ** 53)]
        return key, [(sound(b["cells"]), b.get("by"), r.now() - b["age"]) for b in rows]

    async def command(self, gid, t, msg):
        """Tipp auf der Seite -> hat es geklappt? Sie nennt die Runde, die sie zeigt: Ist inzwischen eine andere eingeschaltet, gilt der Tipp nicht ihr."""
        r = self.active(gid)
        try:
            if t == "keep_round":
                await self.koop.choose(gid, msg.get("round"))
            elif not r or msg.get("round") != r.dir.name:
                return False
            elif t == "keep_round_give":
                titles = msg.get("titles") if isinstance(msg.get("titles"), list) else []       # nur, was die Seite gezeigt hat
                r.give({shape(x): at for x, at in self.offer(gid, r).items() if x in titles})
            elif t == "keep_round_rest":
                r.rest()
            elif t == "keep_round_world":
                r.trust()
            elif t == "keep_round_bag":
                self.later.pop((r.dir.name, None), None)
                r.show_bag(msg.get("on") is True)
            elif t == "keep_round_unpin":               # eine fremde: Der Server prüft, ob er die Runde leitet
                if isinstance(msg.get("id"), str) and msg["id"] in r.places():
                    r.pin(msg["id"], None)
            elif t == "keep_round_trade":
                who, things = (msg.get(k) if isinstance(msg.get(k), list) else None for k in ("who", "things"))
                return await asyncio.to_thread(self.trade, gid, r, who, things or [])
            elif t == "keep_round_past":
                key, rows = await self.past(gid, r, msg)
                return bool(key) and {"t": "keep_past", "id": msg.get("id"), "round": r.dir.name, "title": r.boxes[key]["title"],
                                      "past": [{"state": state_of(cells), "ts": at, "by": self.who(r, by), "items": r.items(cells, self.lang(), self.speak(r.dir.name))} for cells, by, at in rows]}
            elif t == "keep_round_back":                # zurückholen: ein früherer Stand ist wieder der neueste, für alle
                key, rows = await self.past(gid, r, msg)
                state = msg.get("state")            # ohne: eine für alle entfernte. Gibt es sie wieder, war der Tipp von vorhin
                cells = next((c for c, _, _ in rows if state is None or state_of(c) == state), None)
                if cells is None or state is None and not r.boxes[key]["gone"]:
                    return False
                await self.koop.ask("box", key=key, title=r.boxes[key]["title"], cells=cells, age=0)
                r.drops.pop(key, None)
            elif t == "keep_round_same" and r.asked(a := msg.get("a"), b := msg.get("b")):
                if msg.get("yes") is True:
                    if self.at != (gid, r.dir.name):
                        return False
                    await self.koop.ask("same", a=a, b=b)
                r.settle(a, b)
        except (ValueError, OSError) as e:
            log.warning("Koop: „%s“ ging gerade nicht (%s)", t, e)
            return False
        self.poke()
        return True
