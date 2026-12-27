"""Star-Citizen-Telemetrie: Live-Zustand des Spiels für das SC-Panel (offizielle Schnittstelle ab SC 5.0).

Das Spiel bietet einen gRPC-Dienst auf 127.0.0.1:2942 (unverschlüsselt, nur lokal), wenn im Spiel
Options > Comms, FOIP, VR & Head Tracking > Game Telemetry = Yes gesetzt ist. Jeder Aufruf braucht die Metadaten
"authorization: Bearer <Passphrase>". Die Passphrase liest der Hub selbst: zuerst aus user.cfg
(server.game.telemetry.passphrase), sonst aus dem Spielprofil (user/client/*/Profiles/*/attributes.xml, Attribut
GameTelemetryPassphrase - so macht es auch CIGs StarDeck). Sie wird nie geloggt und nie ans Tablet geschickt.

Ablauf: Solange Star Citizen läuft, hält der Hub den Datenstrom offen, auch ohne offene Seite (sonst fehlt z. B. der
Beginn eines Quantumsprungs, jump.py). Er verdichtet jeden Frame (~20 pro Sekunde, zusammen etwa 0,1 % eines Kerns) mit
reduce() zu einem flachen Zustand. Panel-Seiten melden sich über /ws mit {"t":"sc_sub"} an (und
{"t":"sc_unsub"} ab) und bekommen ihn höchstens alle PUSH_S Sekunden, und nur bei Änderung:
    {"t": "sc", "status": "live", "v": {Schlüssel: Wert}, "ev": ["dead", ...]}
status: off (kein SC), wait (Dienst nicht erreichbar: Spiel lädt, Telemetrie aus), nopass (keine
Passphrase gefunden), auth (Passphrase abgelehnt), stale (Strom steht), live. Schlüssel: docs/star-citizen.md.

Lizenz der Protos: Star Citizen Developer Terms (proto/LICENSE). Daten bleiben auf dem PC; Aktionen nur auf
ausdrücklichen Tastendruck (trigger()), nie automatisch aus der Telemetrie heraus.
"""
import asyncio
import glob
import json
import logging
import os
import re
import time
import xml.etree.ElementTree as ET

from .jump import JumpTracker
from .trends import Trends

log = logging.getLogger("sctelemetry")

GAME_ID = "star-citizen"
TARGET = "127.0.0.1:2942"
SERVICE = "/sc.game.telemetry.v1.GameTelemetryService/"
PASSPHRASE_ATTR = "GameTelemetryPassphrase"
CFG_KEY = "server.game.telemetry.passphrase"
PUSH_S = 0.2            # laufende Zahlen: höchstens 5 Nachrichten je Sekunde ans Tablet
FAST_S = 0.05           # Schaltzustände (Lampen) sofort, mit so viel Abstand
STALE_S = 3.0           # so lange ohne Frame: "stale"
RETRY_S = 3.0           # Dienst nicht erreichbar: erneut versuchen
AUTH_RETRY_S = 10.0     # keine neue Passphrase: so oft die Dateien neu lesen
NODEP_RETRY_S = 300.0   # grpcio/protobuf fehlen: selten neu versuchen
HANG_S = 10.0           # Strom offen, aber so lange kein Frame: neu verbinden
REJECT_S = 60.0         # abgelehnte Passphrase frühestens nach so langer Zeit erneut versuchen
REJECTED = "Passphrase abgelehnt, warte auf neue"   # überall gleich, sonst steht jeder Versuch im Log
MAX_TRIES = 3           # höchstens so viele unbekannte Passphrasen je Runde (Spiel sperrt nach Fehlversuchen)
SEND_TIMEOUT_S = 2.0
DEFAULT_ROOTS = [r"C:\Program Files\Roberts Space Industries\StarCitizen\LIVE",
                 r"C:\Program Files\Roberts Space Industries\StarCitizen\PTU"]
GRPC_OPTIONS = [("grpc.enable_http_proxy", 0)]   # nie über einen Proxy (http_proxy-Variable)
_PRINTABLE = re.compile(r"[\x21-\x7e][\x20-\x7e]{0,126}[\x21-\x7e]|[\x21-\x7e]")


# ---------------- Passphrase ----------------
def _valid(p):
    return isinstance(p, str) and len(p) <= 128 and bool(_PRINTABLE.fullmatch(p))


def channel_root(exe):
    """...\\StarCitizen\\LIVE\\Bin64\\StarCitizen.exe -> ...\\StarCitizen\\LIVE"""
    return os.path.dirname(os.path.dirname(exe)) if exe else None


def passphrase_in_xml(text):
    """Wert des Attributs GameTelemetryPassphrase aus attributes.xml oder None (kaputtes XML zählt als fehlend)."""
    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        return None
    for el in root.iter("Attr"):
        if el.get("name") == PASSPHRASE_ATTR:
            v = (el.get("value") or "").strip()
            return v if _valid(v) else None
    return None


def passphrase_in_cfg(text):
    """server.game.telemetry.passphrase aus user.cfg oder None. Letzte Zeile gilt; Kommentare (; --) zählen nicht."""
    found = None
    for line in text.splitlines():
        line = line.strip()
        if line.startswith((";", "--", "#")):
            continue
        m = re.fullmatch(re.escape(CFG_KEY) + r"(?:\s*=\s*|\s+)(.*)", line, re.IGNORECASE)
        if m:
            v = m.group(1).strip().strip('"')
            found = v if _valid(v) else None
    return found


def _read(path, limit=2_000_000):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except OSError:
        return None


def profile_files(root):
    """attributes.xml aller Profile unter root, neueste zuerst."""
    files = glob.glob(os.path.join(root, "user", "client", "*", "Profiles", "*", "attributes.xml"))
    def mtime(p):
        try:
            return os.path.getmtime(p)
        except OSError:
            return 0
    return sorted(files, key=mtime, reverse=True)


def passphrases(roots):
    """Mögliche Passphrasen in Reihenfolge, ohne Doppelte: je Kanalordner erst user.cfg, dann die Profile."""
    out = []
    for root in roots:
        if not root or not os.path.isdir(root):
            continue
        text = _read(os.path.join(root, "user.cfg"))
        cands = [passphrase_in_cfg(text) if text else None]
        for f in profile_files(root):
            text = _read(f)
            cands.append(passphrase_in_xml(text) if text else None)
        for c in cands:
            if c and c not in out:
                out.append(c)
    return out


def running_exe():
    """Voller Pfad der laufenden StarCitizen.exe oder None."""
    from .. import library
    for p in library.running_game_paths():
        if os.path.basename(p).lower() == "starcitizen.exe":
            return p
    return None


def find_roots():
    root = channel_root(running_exe())
    return [root] if root else list(DEFAULT_ROOTS)


# ---------------- Frame -> Zustand ----------------
def _enum(field_enum, value, prefix):
    """Enum-Wert -> kurzer Text ("VEHICLE_MASTER_MODE_SCM" -> "scm"); UNSPECIFIED/unbekannt -> None."""
    try:
        name = field_enum.Name(value)
    except ValueError:
        return None
    name = name[len(prefix):] if name.startswith(prefix) else name
    return None if name == "UNSPECIFIED" else name.lower()


def _r(v, nd=3):
    v = float(v)
    return round(v, nd) if v == v and abs(v) != float("inf") else None


def _ratio(g):
    """Gauge -> Anteil 0..1 (None ohne Maximum)."""
    return _r(min(1.0, max(0.0, g.current / g.max))) if g.max > 0 else None


def reduce(resp):
    """TelemetryStreamResponse -> (Zustand {Schlüssel: Wert}, Ereignisse [Text]). Fehlende Teile fehlen im Zustand
    (Panel zeigt dann nichts an). Nur JSON-Grundtypen."""
    from . import types_pb2 as T
    s = {}
    if resp.HasField("game"):
        g = resp.game
        s["game.state"] = _enum(T.GameState, g.state, "GAME_STATE_")
        s["game.menu"] = g.menu_open
        if g.game_mode:
            s["game.mode"] = g.game_mode     # z. B. SC_Default (Universum), EA_Duel (Arena Commander)
        if g.HasField("debug"):          # nur mit "Game Telemetry Debug Info", etwa einmal je Sekunde neu
            d = g.debug
            s["dbg.fps"] = _r(d.fps, 0)
            s["dbg.frame_ms"] = _r(d.frame_time_ms, 1)
            if d.HasField("gpu_ms"):
                s["dbg.gpu_ms"] = _r(d.gpu_ms, 1)
            if d.HasField("vram"):
                s["dbg.vram_mb"], s["dbg.vram_budget_mb"] = int(d.vram.used_mb), int(d.vram.budget_mb)
            if d.HasField("network"):
                s["dbg.ping"] = _r(d.network.ping_ms, 0)
                s["dbg.loss"] = _r(d.network.packet_loss_percent, 1)
            if d.HasField("server"):
                s["dbg.server_fps"] = _r(d.server.fps, 0)
            if d.HasField("shard_name") or d.HasField("shard_id"):
                s["dbg.shard"] = d.shard_name if d.HasField("shard_name") else d.shard_id
    if resp.HasField("vehicle") and resp.vehicle.HasField("state"):
        v = resp.vehicle.state
        s["ship.name"] = v.name or v.class_name
        if v.class_name:
            s["ship.class"] = v.class_name            # interner Name, unabhängig von der Spielsprache
        m = re.match(r"([A-Za-z]{2,5})_", v.class_name)
        if m:
            s["ship.maker"] = m.group(1).upper()      # stabiles Kürzel, z. B. DRAK, RSI, AEGS
        if v.manufacturer:
            s["ship.maker_name"] = v.manufacturer
        s["ship.type"] = _enum(T.VehicleType, v.type, "VEHICLE_TYPE_")
        s["ship.lights"] = v.lights_enabled
        if v.HasField("health"):
            s["ship.health"] = _r(v.health)
        if v.HasField("doors"):
            s["ship.doors_open"] = v.doors.open_state == T.VehicleDoorState.DOOR_OPEN_STATE_OPENED
            s["ship.doors_locked"] = v.doors.lock_state == T.VehicleDoorState.DOOR_LOCK_STATE_LOCKED
        if v.HasField("master_mode"):
            s["ship.mode"] = _enum(T.VehicleMasterMode, v.master_mode.mode, "VEHICLE_MASTER_MODE_")
            s["ship.spooled"] = v.master_mode.spooled
        if v.HasField("power"):
            p = v.power
            s.update({"pwr.plant": p.powerplants, "pwr.engines": p.engines, "pwr.weapons": p.weapons,
                      "pwr.coolers": p.coolers, "pwr.life": p.life_support, "pwr.gravity": p.gravity_generators,
                      "pwr.sensors": p.sensors, "pwr.shields": p.shield_generators, "pwr.emitters": p.shield_emitters})
        if v.HasField("shields"):
            s["shield.level"] = _r(v.shields.level)
            s["shield.faces"] = [_r(f) for f in v.shields.faces]
        if v.HasField("annunciators"):
            a = v.annunciators
            for k in ("pwr", "wpn", "thr", "shld", "cool", "qdrv", "radr", "prox", "hit", "misl"):
                s["warn." + k] = _enum(T.VehicleAnnunciator.AnnunciatorState, getattr(a, k), "ANNUNCIATOR_STATE_")
        if v.HasField("flight"):
            f = v.flight
            st, se, ins = f.state, f.settings, f.instruments
            s["flight.landed"] = st.is_landed
            for k in ("gear", "vtol", "transformation"):
                if st.HasField(k):
                    s["flight." + k] = _enum(T.VehicleComponentDeploymentState, getattr(st, k),
                                             "VEHICLE_COMPONENT_DEPLOYMENT_STATE_")
            # Schalter: nur wenn der Pilot sie umschalten kann (enabled); Wert = gerade wirksam (active)
            for key, name in (("coupled", "ifcs_coupled"), ("esp", "ifcs_esp"), ("gsafe", "ifcs_g_safe"),
                              ("cruise", "ifcs_cruise_mode"), ("limiter", "ifcs_speed_limiter"),
                              ("prox", "ifcs_proximity_assist"), ("gravcomp", "ifcs_gravity_compensation"),
                              ("stability", "ifcs_stability"), ("core", "ifcs_core")):
                av = getattr(se, name)
                # Ausnahme gekoppelt: entkoppelt meldet das Spiel enabled=false (am Spiel geprüft, 5.0.205) -
                # bei Raumschiffen trotzdem melden, sonst fehlt genau der entkoppelte Zustand
                if av.enabled or (key == "coupled" and s.get("ship.type") == "spaceship"):
                    s["ifcs." + key] = av.active
            s["flight.nightvision"] = se.flight_light_amplification
            s["flight.speed"] = _r(ins.speed, 1)
            s["flight.h2"] = _r(ins.hydrogen_fuel)
            if ins.HasField("quantum_fuel"):
                s["flight.qf"] = _r(ins.quantum_fuel)
            if ins.HasField("altitude"):
                s["flight.alt"] = _r(ins.altitude, 0)
            if ins.radar_altitude < 1e30:      # 3.4e38 = kein Messwert
                s["flight.ralt"] = _r(ins.radar_altitude, 0)
            s["flight.vs"] = _r(ins.vertical_speed_indicator, 1)
            h = _r(ins.heading, 0)
            if h is not None:                  # NaN/inf vom Spiel: weglassen statt abstürzen
                s["flight.heading"] = h % 360
            s["flight.boost"] = _r(ins.boost.reserves)
            s["flight.boosting"] = ins.boost.engaged
            if ins.HasField("g_meter"):
                s["flight.g"] = _r(ins.g_meter.current, 1)
        if v.HasField("quantum_travel"):
            q = v.quantum_travel
            s["qt.state"] = _enum(T.QuantumTravelState, q.state, "QUANTUM_TRAVEL_STATE_")
            s["qt.spool"] = _r(q.spool_ratio)
            s["qt.cal"] = _r(q.calibration_ratio)
            if q.HasField("destination"):
                s["qt.dest"] = q.destination.display_name or q.destination.id
            if q.HasField("eta_seconds"):
                s["qt.eta"] = _r(q.eta_seconds, 0)
            if q.HasField("remaining_distance_m"):
                s["qt.dist"] = _r(q.remaining_distance_m, 0)
    if resp.HasField("weapons"):
        w = resp.weapons
        s["wpn.preset"] = w.preset_name
        s["wpn.gimbals_locked"] = w.settings.gimbals_locked
        s["wpn.lag_pips"] = w.settings.use_lag_pips   # Zielmarke: true = Lag, false = Lead
        s["wpn.ready"] = sum(1 for x in w.weapons if x.ready_to_fire)
        s["wpn.count"] = len(w.weapons)
        # je Waffe: Name, Strom, bereit, in der gewählten Waffengruppe
        s["wpn.list"] = [[x.name, x.is_powered, x.ready_to_fire, x.contained_in_preset] for x in w.weapons]
        for c in w.countermeasures:
            kind = _enum(T.Countermeasures.CountermeasureType, c.type, "COUNTERMEASURE_TYPE_")
            if kind:
                s["cm." + kind] = s.get("cm." + kind, 0) + c.amount
    if resp.HasField("turret"):
        s["turret.nightvision"] = resp.turret.light_amplification
    if resp.HasField("actor"):
        a = resp.actor
        st, vi, env = a.state, a.vitals, a.environment
        s["me.move"] = _enum(T.ActorLocomotionState, st.locomotion, "ACTOR_LOCOMOTION_STATE_")
        s["me.role"] = _enum(T.ActorCrewRole, st.crew_role, "ACTOR_CREW_ROLE_")
        if st.HasField("operator_mode"):
            s["me.op"] = _enum(T.ActorOperatorMode, st.operator_mode, "ACTOR_OPERATOR_MODE_")
        s["me.seat"] = st.seat_name
        if st.player_name:                            # leer, bis der Server ihn schickt
            s["me.name"] = st.player_name
        s["me.uec"] = int(st.uec_balance)
        s["me.crime"] = int(st.crime_stat)
        if st.HasField("location"):
            loc = st.location
            s["me.where"] = [n.display_name or n.id for n in loc.hierarchy]
            s["me.armistice"] = loc.armistice_zone
            if loc.HasField("jurisdiction"):
                s["me.law"] = loc.jurisdiction.display_name or loc.jurisdiction.id
        for k in ("health", "oxygen", "hunger", "thirst"):
            if vi.HasField(k):
                s["me." + k] = _ratio(getattr(vi, k))
        if vi.HasField("body_temperature"):
            s["me.temp"] = _r(vi.body_temperature.current, 1)
        s["me.pulse"] = _r(vi.heart_rate, 0)
        s["me.drugs"] = int(vi.intoxication_level)
        s["env.temp"] = _r(env.external_temperature, 0)
        s["env.rad"] = _r(env.ambient_radiation_rate, 2)
        s["env.air"] = env.breathable_atmosphere
    events = []
    if resp.HasField("events"):
        for e in resp.events.events:
            n = _enum(T.GameEvent.GameEventType, e.type, "GAME_EVENT_TYPE_ACTOR_")
            if n:
                events.append(n)
    return {k: v for k, v in s.items() if v is not None}, events


def contract(details):
    """ContractDetails -> Zustand (kommt nur einmal je Revision und bleibt dann stehen)."""
    c = {"contract.title": details.title, "contract.done": int(details.objectives_completed),
         "contract.total": int(details.objectives_total)}
    if details.HasField("current_objective"):
        c["contract.goal"] = details.current_objective.text
    if details.HasField("ends_at_unix_ms"):
        c["contract.ends"] = int(details.ends_at_unix_ms)
    return c


# ---------------- Verbindung ----------------
def switched(a, b):
    """Hat sich etwas anderes als laufende Zahlen geändert (Schalter, Betriebsart, Ziel)? Das soll nicht auf den Takt warten."""
    return any(isinstance(a.get(k), (bool, str)) or isinstance(b.get(k), (bool, str))
               for k in a.keys() | b.keys() if a.get(k) != b.get(k))


class SCTelemetry:
    """Hält den Datenstrom, solange Star Citizen läuft, und verteilt den Zustand an die Abonnenten."""

    def __init__(self, target=TARGET, roots=None, clock=time.monotonic, push=PUSH_S, retry=RETRY_S,
                 auth_retry=AUTH_RETRY_S, stale=STALE_S, holo=None):
        self.target = target
        self._roots = roots or find_roots          # () -> Kanalordner (Tests: feste Liste)
        self.clock, self.push, self.retry, self.auth_retry, self.stale = clock, push, retry, auth_retry, stale
        self.holo = holo                # Schiffsmodelle (bridge/holo) oder None
        self.subs = {}                  # ws -> zuletzt gesendete Fassung (None = noch nichts)
        self.game = None
        self.state, self.events, self.ver = {}, [], 0
        self.contract, self.contract_rev = {}, None
        self.status, self.last_frame = "off", 0.0
        self.watch = None               # Funktion(me.move) je Frame (Headtracking)
        self.map = None                 # StarMap (starmap.py), ergänzt den Ort auf der Systemkarte
        self.on_state = None            # Funktion(Zustand) je Frame, None = keine Daten (Ansagen)
        self.jump, self.trends = JumpTracker(clock), Trends(clock)
        self._wake = asyncio.Event()
        self._urgent = asyncio.Event()  # nächste Nachricht nicht erst zum Takt
        self._logged = None
        self._good = None               # zuletzt angenommene Passphrase (nur im Speicher)
        self._rejected = {}             # abgelehnte -> Zeitpunkt; erst nach REJECT_S oder Spielneustart wieder

    # ---- Abos und Spiel ----
    def subscribe(self, ws):
        if not self.subs:
            self._look(self.state)      # sonst zeigte die neue Seite bis zum nächsten Frame die Silhouette
        self.subs[ws] = None
        self._urgent.set()

    def unsubscribe(self, ws):
        self.subs.pop(ws, None)

    def set_game(self, gid):
        if gid != GAME_ID:
            self._rejected.clear()      # Spiel beendet: beim nächsten Start alle Quellen wieder versuchen
        self.game = gid
        if self.holo:
            self.holo.set_game(gid == GAME_ID)
        self._wake.set()

    def wanted(self):
        return self.game == GAME_ID

    # ---- Zustand ----
    def _set_status(self, status, why=None):
        if status != self.status:
            self.status = status
            self.ver += 1
            self._urgent.set()
            if status != "live":
                self.jump.gap()
                self.trends.gap()
                if self.on_state:
                    self.on_state(None)
                # sonst meldete eine später geöffnete Seite das Ende eines alten Sprungs
                self.state = {k: v for k, v in self.state.items() if not k.startswith("qt.end")}
            if status == "off":
                self.state, self.contract, self.contract_rev = {}, {}, None
                self.trends.reset()
        if (status, why) != self._logged and status not in ("off",):
            log.info("SC-Telemetrie: %s%s", status, f" ({why})" if why else "")
        self._logged = (status, why)

    def on_frame(self, resp):
        state, events = reduce(resp)
        if resp.HasField("actor") and resp.actor.state.HasField("tracked_contract"):
            tc = resp.actor.state.tracked_contract
            if tc.HasField("details"):
                self.contract, self.contract_rev = contract(tc.details), tc.revision
        elif resp.HasField("actor"):
            self.contract, self.contract_rev = {}, None       # kein verfolgter Auftrag mehr
        state.update(self.contract)
        state.update(self.jump.update(state))
        state.update(self.trends.update(state))
        if self.map:
            state.update(self.map.update(state, self.jump.done))
        if self.subs:
            self._look(state)
        self.last_frame = self.clock()
        if self.watch:
            self.watch(state.get("me.move"))
        if self.on_state:
            self.on_state(state)
        if self.status != "live":
            self._set_status("live")
        if state != self.state or events:
            if events or switched(self.state, state):
                self._urgent.set()
            self.state = state
            if self.subs:               # ohne Empfänger nicht ansammeln
                self.events += events
            self.ver += 1

    def _look(self, state):
        """Schiffsmodell dazu. Kann eines erzeugen (Minuten auf mehreren Kernen), deshalb nur mit offener Seite."""
        if self.holo and state:
            state.update(self.holo.look(state.get("ship.class")))

    def message(self):
        msg = {"t": "sc", "status": self.status, "v": self.state}
        if self.events:
            msg["ev"] = list(self.events)
        return json.dumps(msg, separators=(",", ":"), ensure_ascii=False)

    async def _send(self, ws, data):
        try:
            await asyncio.wait_for(ws.send(data), SEND_TIMEOUT_S)
        except Exception:  # noqa: BLE001 - getrennt oder zu langsam: abmelden
            self.subs.pop(ws, None)

    async def publish(self):
        """Neuen Stand an alle Abonnenten, die ihn noch nicht haben."""
        if self.status == "live" and self.clock() - self.last_frame > self.stale:
            self._set_status("stale", "keine Frames")
        todo = [ws for ws, ver in self.subs.items() if ver != self.ver]
        if not todo:
            return
        data = self.message()
        for ws in todo:
            self.subs[ws] = self.ver
        self.events = []
        await asyncio.gather(*(self._send(ws, data) for ws in todo))

    # ---- gRPC ----
    def _channel(self):
        import grpc
        return grpc.aio.insecure_channel(self.target, options=GRPC_OPTIONS)

    @staticmethod
    def _meta(passphrase):
        return (("authorization", "Bearer " + passphrase),)

    async def _stream(self, passphrase):
        from . import api_pb2 as A
        async with self._channel() as ch:
            call = ch.unary_stream(SERVICE + "TelemetryStream",
                                   request_serializer=A.TelemetryStreamRequest.SerializeToString,
                                   response_deserializer=A.TelemetryStreamResponse.FromString)
            async for resp in call(A.TelemetryStreamRequest(), metadata=self._meta(passphrase)):
                self._good = passphrase
                self.on_frame(resp)

    def _candidates(self, found):
        """Reihenfolge: zuletzt angenommene zuerst, dann neue; abgelehnte erst nach REJECT_S (begrenzt Fehlversuche)."""
        now = self.clock()
        fresh = [p for p in found if p != self._good and now - self._rejected.get(p, -REJECT_S) >= REJECT_S]
        return ([self._good] if self._good in found else []) + fresh[:MAX_TRIES]

    async def session(self):
        """Ein Verbindungsversuch. Gibt die Wartezeit bis zum nächsten Versuch zurück."""
        try:
            import grpc
            from . import api_pb2  # noqa: F401 - prüft protobuf
        except ImportError as e:
            self._set_status("nodep", f"{e.name} fehlt: pip install -r requirements.txt")
            return NODEP_RETRY_S
        loop = asyncio.get_running_loop()
        roots = await loop.run_in_executor(None, self._roots)
        found = await loop.run_in_executor(None, passphrases, roots)
        if not found:
            self._set_status("nopass", "keine Passphrase in user.cfg oder Spielprofil")
            return self.auth_retry
        cands = self._candidates(found)
        if not cands:
            self._set_status("auth", REJECTED)
            return self.auth_retry
        for pw in cands:
            for attempt in (1, 2):
                try:
                    await self._stream(pw)
                    self._set_status("wait", "Strom beendet")
                    return self.retry
                except grpc.aio.AioRpcError as e:
                    code = e.code()
                    if code == grpc.StatusCode.RESOURCE_EXHAUSTED and attempt == 1:
                        await asyncio.sleep(1.5)     # Spiel sperrt nach Fehlversuchen bis zu 1 s: dieselbe nochmal
                        continue
                    if code == grpc.StatusCode.RESOURCE_EXHAUSTED:
                        self._set_status("wait", "gesperrt nach Fehlversuchen")
                        return self.auth_retry
                    if code == grpc.StatusCode.UNAUTHENTICATED:
                        self._rejected[pw] = self.clock()   # auch die bisher gute: neue Passphrase im Spiel
                        if self._good == pw:
                            self._good = None
                        break                        # nächste Quelle
                    self._set_status("wait", code.name)    # UNAVAILABLE: Spiel lädt oder Telemetrie aus
                    return self.retry
        self._set_status("auth", REJECTED)
        return self.auth_retry

    async def trigger(self, action, hold_ms=None):
        """Spielaktion auslösen (nur auf ausdrücklichen Tastendruck). -> Status-Text, z. B. "ok", "map_inactive"."""
        import grpc
        from . import api_pb2 as A
        roots = await asyncio.get_running_loop().run_in_executor(None, self._roots)
        found = await asyncio.get_running_loop().run_in_executor(None, passphrases, roots)
        cands = self._candidates(found)
        req = A.TriggerGameActionRequest(action_name=action)
        if hold_ms:
            req.hold_ms = int(hold_ms)
        async with self._channel() as ch:
            call = ch.unary_unary(SERVICE + "TriggerGameAction", request_serializer=A.TriggerGameActionRequest.SerializeToString,
                                  response_deserializer=A.TriggerGameActionResponse.FromString)
            for pw in cands:
                try:
                    r = await call(req, metadata=self._meta(pw), timeout=2)
                    self._good = pw
                    return _enum(A.TriggerGameActionStatus, r.status, "TRIGGER_GAME_ACTION_STATUS_") or "unspecified"
                except grpc.aio.AioRpcError as e:
                    if e.code() != grpc.StatusCode.UNAUTHENTICATED:
                        return e.code().name.lower()
                    self._rejected[pw] = self.clock()
                    if self._good == pw:
                        self._good = None
        return "unauthenticated" if found else "nopass"

    async def list_actions(self):
        """Vom Spiel erlaubte Aktionen: [(name, Kategorie, haltbar)]."""
        from . import api_pb2 as A
        roots = await asyncio.get_running_loop().run_in_executor(None, self._roots)
        cands = self._candidates(await asyncio.get_running_loop().run_in_executor(None, passphrases, roots))
        if not cands:
            return []
        import grpc
        async with self._channel() as ch:
            call = ch.unary_unary(SERVICE + "ListTriggerableActions",
                                  request_serializer=A.ListTriggerableActionsRequest.SerializeToString,
                                  response_deserializer=A.ListTriggerableActionsResponse.FromString)
            for pw in cands:
                try:
                    r = await call(A.ListTriggerableActionsRequest(), metadata=self._meta(pw), timeout=3)
                except grpc.aio.AioRpcError as e:
                    if e.code() != grpc.StatusCode.UNAUTHENTICATED:
                        raise
                    self._rejected[pw] = self.clock()
                    continue
                self._good = pw
                return [(a.action_name, a.category, a.holdable) for a in r.actions]
            return []

    # ---- Hintergrundaufgaben ----
    async def run(self):
        """Läuft mit dem Hub: Verbindung nur, solange wanted(); daneben die Verteilung an die Abonnenten."""
        pub = asyncio.ensure_future(self._publisher())
        task = waker = None
        try:
            while True:
                self._wake.clear()
                if not self.wanted():
                    self._set_status("off")
                    await self.publish()
                    await self._wake.wait()
                    continue
                task = asyncio.ensure_future(self.session())
                while not task.done():
                    waker = asyncio.ensure_future(self._wake.wait())
                    await asyncio.wait({task, waker}, timeout=1.0, return_when=asyncio.FIRST_COMPLETED)
                    waker.cancel()
                    self._wake.clear()
                    hung = self.status in ("live", "stale") and self.clock() - self.last_frame > HANG_S
                    if (not self.wanted() or hung) and not task.done():
                        task.cancel()     # Spiel beendet oder Strom hängt: schließen
                        if hung:
                            self._set_status("wait", "Strom hängt, neu verbinden")
                try:
                    wait = await task
                except asyncio.CancelledError:
                    if not task.cancelled():
                        raise             # run() selbst wird beendet
                    if not self.wanted():
                        continue
                    wait = self.retry
                except Exception as e:  # noqa: BLE001 - nie den Hub stören; Text kann keine Passphrase enthalten
                    self._set_status("wait", e.__class__.__name__)
                    wait = self.retry
                try:
                    await asyncio.wait_for(self._until_unwanted(), wait)
                except asyncio.TimeoutError:
                    pass
        finally:
            for t in (pub, task, waker):
                if t is not None:
                    t.cancel()

    async def _until_unwanted(self):
        while self.wanted():
            self._wake.clear()
            await self._wake.wait()

    async def _publisher(self):
        fast = min(FAST_S, self.push)
        while True:
            self._urgent.clear()
            try:
                await self.publish()
            except Exception:  # noqa: BLE001
                log.exception("SC-Telemetrie: Verteilen fehlgeschlagen")
            await asyncio.sleep(fast)
            try:
                await asyncio.wait_for(self._urgent.wait(), self.push - fast)
            except asyncio.TimeoutError:
                pass
