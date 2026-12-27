"""Star-Citizen-Telemetrie: Passphrase finden, Frames verdichten, Verbindung gegen einen nachgebauten Dienst."""
import asyncio
import json
import os
import tempfile
import unittest

try:
    import grpc
    from bridge.sctelemetry import api_pb2 as A
    from bridge.sctelemetry import types_pb2 as T
except ImportError:          # alte Installation ohne grpcio/protobuf: überspringen statt Fehler
    grpc = None
from bridge.sctelemetry import client as C

need_grpc = unittest.skipUnless(grpc, "grpcio/protobuf fehlen (pip install -r requirements.txt)")

SECRET = "pilot&vanguard"
ATTR = '<Attributes Version="35">\n <Attr name="Other" value="x"/>\n <Attr name="GameTelemetryPassphrase" value="{}"/>\n</Attributes>\n'


def make_root(tmp, cfg=None, profiles=()):
    root = os.path.join(tmp, "LIVE")
    os.makedirs(root, exist_ok=True)
    if cfg is not None:
        with open(os.path.join(root, "user.cfg"), "w", encoding="utf-8") as f:
            f.write(cfg)
    for i, (client, value) in enumerate(profiles):
        d = os.path.join(root, "user", "client", client, "Profiles", "default")
        os.makedirs(d, exist_ok=True)
        p = os.path.join(d, "attributes.xml")
        with open(p, "w", encoding="utf-8") as f:
            f.write(ATTR.format(value))
        os.utime(p, (1000 + i, 1000 + i))      # später angelegt = neuer
    return root


class PassphraseTest(unittest.TestCase):    # braucht kein grpc
    def test_xml_unescaped(self):
        self.assertEqual(C.passphrase_in_xml(ATTR.format("pilot&amp;vanguard")), SECRET)

    def test_xml_missing_or_broken(self):
        self.assertIsNone(C.passphrase_in_xml('<Attributes><Attr name="Other" value="x"/></Attributes>'))
        self.assertIsNone(C.passphrase_in_xml("<Attributes><Attr"))
        self.assertIsNone(C.passphrase_in_xml(ATTR.format("")))

    def test_cfg(self):
        self.assertEqual(C.passphrase_in_cfg("server.game.telemetry.enabled = 1\nserver.game.telemetry.passphrase = abc 1\n"),
                         "abc 1")
        self.assertIsNone(C.passphrase_in_cfg("; server.game.telemetry.passphrase = abc\n"))
        self.assertIsNone(C.passphrase_in_cfg("server.game.telemetry.passphrase =\n"))
        self.assertIsNone(C.passphrase_in_cfg("server.game.telemetry.passphrase = " + "x" * 129))
        self.assertIsNone(C.passphrase_in_cfg("server.game.telemetry.passphrase2 = x\n"))
        self.assertEqual(C.passphrase_in_cfg("server.game.telemetry.passphrase abc\n"), "abc")

    def test_channel_root(self):
        self.assertEqual(C.channel_root(os.path.join("D:\\", "SC", "LIVE", "Bin64", "StarCitizen.exe")),
                         os.path.join("D:\\", "SC", "LIVE"))

    def test_order_cfg_then_newest_profile_without_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = make_root(tmp, cfg="server.game.telemetry.passphrase = fromcfg\n",
                             profiles=[("0", "old"), ("1", "new"), ("2", "fromcfg")])
            self.assertEqual(C.passphrases([root, os.path.join(tmp, "fehlt")]), ["fromcfg", "new", "old"])


def frame():
    r = A.TelemetryStreamResponse()
    r.header.sequence = 7
    r.game.state = T.GAME_STATE_IN_GAME
    v = r.vehicle.state
    v.name, v.type, v.lights_enabled, v.health = "Aurora", T.VEHICLE_TYPE_SPACESHIP, True, 0.87654
    v.class_name, v.manufacturer = "RSI_Aurora_MR", "Roberts Space Industries"
    v.shields.level = 0.5
    v.shields.faces.extend([1.0, 0.25, 0.5, 0.75])
    v.power.shield_generators = True
    v.master_mode.mode, v.master_mode.spooled = T.VEHICLE_MASTER_MODE_SCM, True
    v.annunciators.misl = T.VehicleAnnunciator.ANNUNCIATOR_STATE_MAJOR_FLASHING
    f = v.flight
    f.state.gear = T.VEHICLE_COMPONENT_DEPLOYMENT_STATE_DEPLOYED
    f.settings.ifcs_esp.enabled, f.settings.ifcs_esp.active = True, True
    f.settings.ifcs_g_safe.enabled = True                       # umschaltbar, gerade aus
    f.settings.ifcs_cruise_mode.active = True                   # nicht umschaltbar: fehlt
    f.instruments.speed, f.instruments.hydrogen_fuel = 123.456, 0.5
    f.instruments.radar_altitude = 3.4028235e38
    v.quantum_travel.state = T.QUANTUM_TRAVEL_STATE_TRAVELING
    v.quantum_travel.destination.display_name = "Hurston"
    v.quantum_travel.eta_seconds = 41.7
    w = r.weapons
    w.settings.gimbals_locked = True
    w.weapons.add(name="Panther", is_powered=True, ready_to_fire=True, contained_in_preset=True)
    w.weapons.add(name="M6A", contained_in_preset=True)
    w.countermeasures.add(type=T.Countermeasures.COUNTERMEASURE_TYPE_DECOY, amount=8)
    w.countermeasures.add(type=T.Countermeasures.COUNTERMEASURE_TYPE_DECOY, amount=4)
    a = r.actor
    a.state.locomotion, a.state.crime_stat = T.ACTOR_LOCOMOTION_STATE_SEATED, 2
    a.state.player_name = "Testpilot"
    a.state.operator_mode = T.ACTOR_OPERATOR_MODE_QUANTUM_NAVIGATION
    a.state.location.hierarchy.add(display_name="Stanton")
    a.state.location.hierarchy.add(id="hurston_rec", display_name="")
    a.vitals.health.current, a.vitals.health.max = 50, 200
    a.state.tracked_contract.revision = 3
    a.state.tracked_contract.details.title = "Lieferung"
    a.state.tracked_contract.details.objectives_total = 2
    r.events.events.add(type=T.GameEvent.GAME_EVENT_TYPE_ACTOR_ENTER_SEAT)
    return r


@need_grpc
class ReduceTest(unittest.TestCase):
    def test_values(self):
        s, ev = C.reduce(frame())
        self.assertEqual(ev, ["enter_seat"])
        expect = {"game.state": "in_game", "ship.name": "Aurora", "ship.type": "spaceship", "ship.lights": True,
                  "ship.health": 0.877, "ship.maker": "RSI", "ship.class": "RSI_Aurora_MR", "me.name": "Testpilot",
                  "ship.maker_name": "Roberts Space Industries", "shield.level": 0.5, "shield.faces": [1.0, 0.25, 0.5, 0.75],
                  "pwr.shields": True, "pwr.engines": False, "ship.mode": "scm", "warn.misl": "major_flashing",
                  "warn.pwr": None, "flight.gear": "deployed", "ifcs.esp": True, "ifcs.gsafe": False,
                  "flight.speed": 123.5, "qt.state": "traveling", "qt.dest": "Hurston", "qt.eta": 42.0,
                  "wpn.ready": 1, "wpn.count": 2, "wpn.list": [["Panther", True, True, True], ["M6A", False, False, True]],
                  "wpn.gimbals_locked": True, "wpn.lag_pips": False, "cm.decoy": 12, "me.move": "seated", "me.op": "quantum_navigation",
                  "me.crime": 2, "me.where": ["Stanton", "hurston_rec"], "me.health": 0.25}
        for k, v in expect.items():
            self.assertEqual(s.get(k), v, k)
        for k in ("ifcs.cruise", "flight.ralt", "flight.alt", "flight.vtol", "turret.nightvision"):
            self.assertNotIn(k, s)
        json.dumps(s)        # nur JSON-Grundtypen

    def test_decoupled(self):
        # Entkoppelt meldet das Spiel ifcs_coupled enabled=false, active=false: trotzdem ifcs.coupled = False
        f = frame()
        c = f.vehicle.state.flight.settings.ifcs_coupled
        c.enabled, c.active = False, False
        s, _ = C.reduce(f)
        self.assertIs(s.get("ifcs.coupled"), False)
        f.vehicle.state.type = T.VEHICLE_TYPE_GROUND   # andere Fahrzeuge: wie alle Schalter nur, wenn umschaltbar
        s, _ = C.reduce(f)
        self.assertNotIn("ifcs.coupled", s)

    def test_maker_missing(self):
        # Klassenname ohne Herstellerpräfix, kein Hersteller: Schlüssel fehlen (kein leerer Text)
        f = frame()
        f.vehicle.state.class_name, f.vehicle.state.manufacturer = "Aurora", ""
        s, _ = C.reduce(f)
        self.assertNotIn("ship.maker", s)
        self.assertNotIn("ship.maker_name", s)

    def test_class_and_player_name_missing(self):
        f = frame()
        f.vehicle.state.class_name, f.actor.state.player_name = "", ""
        s, _ = C.reduce(f)
        self.assertNotIn("ship.class", s)
        self.assertNotIn("me.name", s)

    def test_menu_only(self):
        r = A.TelemetryStreamResponse()
        r.game.state = T.GAME_STATE_FRONT_END
        self.assertEqual(C.reduce(r), ({"game.state": "front_end", "game.menu": False}, []))

    def test_mode_and_debug(self):
        r = A.TelemetryStreamResponse()
        r.game.game_mode = "EA_Duel"
        r.game.debug.fps = 59.6
        r.game.debug.network.ping_ms = 31.2
        r.game.debug.shard_name = "EU 042"
        r.vehicle.state.flight.instruments.heading = 359.7
        s, _ = C.reduce(r)
        self.assertEqual((s["game.mode"], s["dbg.fps"], s["dbg.ping"], s["dbg.shard"], s["flight.heading"]),
                         ("EA_Duel", 60.0, 31.0, "EU 042", 0.0))
        self.assertNotIn("dbg.server_fps", s)
        r.vehicle.state.flight.instruments.heading = float("nan")
        self.assertNotIn("flight.heading", C.reduce(r)[0])


class FakeGame:
    """Nachgebauter Dienst: verlangt "Bearer <pw>", sendet die Frames und hält den Strom dann offen."""

    def __init__(self, pw, frames):
        self.pw, self.frames, self.calls, self.closed = pw, frames, [], asyncio.Event()

    async def stream(self, req, ctx):
        md = dict(ctx.invocation_metadata())
        self.calls.append(md.get("authorization"))
        if md.get("authorization") != "Bearer " + self.pw:
            await ctx.abort(grpc.StatusCode.UNAUTHENTICATED, "wrong passphrase")
        for f in self.frames:
            yield f
        try:
            await asyncio.Event().wait()
        finally:
            self.closed.set()

    async def trigger(self, req, ctx):
        if dict(ctx.invocation_metadata()).get("authorization") != "Bearer " + self.pw:
            await ctx.abort(grpc.StatusCode.UNAUTHENTICATED, "wrong passphrase")
        ok = req.action_name == "v_lights" and not req.HasField("hold_ms")
        return A.TriggerGameActionResponse(status=A.TRIGGER_GAME_ACTION_STATUS_OK if ok else
                                           A.TRIGGER_GAME_ACTION_STATUS_UNKNOWN_ACTION)

    async def start(self):
        self.server = grpc.aio.server()
        self.server.add_generic_rpc_handlers([grpc.method_handlers_generic_handler(
            "sc.game.telemetry.v1.GameTelemetryService", {
                "TelemetryStream": grpc.unary_stream_rpc_method_handler(
                    self.stream, request_deserializer=A.TelemetryStreamRequest.FromString,
                    response_serializer=A.TelemetryStreamResponse.SerializeToString),
                "TriggerGameAction": grpc.unary_unary_rpc_method_handler(
                    self.trigger, request_deserializer=A.TriggerGameActionRequest.FromString,
                    response_serializer=A.TriggerGameActionResponse.SerializeToString)})])
        port = self.server.add_insecure_port("127.0.0.1:0")
        await self.server.start()
        return f"127.0.0.1:{port}"

    async def stop(self):
        await self.server.stop(0)


class Sink:
    def __init__(self):
        self.msgs, self.got = [], asyncio.Event()

    async def send(self, data):
        self.msgs.append(json.loads(data))
        self.got.set()

    async def wait_for(self, pred, timeout=5):
        async def loop():
            while not any(pred(m) for m in self.msgs):
                self.got.clear()
                await self.got.wait()
        await asyncio.wait_for(loop(), timeout)
        return [m for m in self.msgs if pred(m)][-1]


@need_grpc
class ConnectionTest(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = make_root(self.tmp.name, cfg="server.game.telemetry.passphrase = alt\n",
                              profiles=[("0", SECRET.replace("&", "&amp;"))])
        self.game = FakeGame(SECRET, [frame()])
        target = await self.game.start()
        self.tm = C.SCTelemetry(target=target, roots=lambda: [self.root], push=0.02, retry=0.05, auth_retry=0.05)
        self.task = asyncio.ensure_future(self.tm.run())

    async def asyncTearDown(self):
        self.task.cancel()
        try:
            await self.task
        except asyncio.CancelledError:
            pass
        await self.game.stop()
        self.tmp.cleanup()

    async def test_live_after_wrong_first_passphrase_and_off_when_game_ends(self):
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        m = await sink.wait_for(lambda m: m["status"] == "live" and m["v"])
        self.assertEqual(m["v"]["ship.name"], "Aurora")
        self.assertEqual(m["v"]["contract.title"], "Lieferung")
        self.assertEqual(self.game.calls[:2], ["Bearer alt", "Bearer " + SECRET])
        self.assertTrue(any("enter_seat" in x.get("ev", []) for x in sink.msgs))
        self.assertNotIn(SECRET, json.dumps(sink.msgs))
        self.tm.set_game(None)
        await sink.wait_for(lambda m: m["status"] == "off")
        await asyncio.wait_for(self.game.closed.wait(), 5)      # Strom geschlossen
        self.assertEqual(sink.msgs[-1]["v"], {})

    async def test_connection_only_with_game_and_without_subscriber(self):
        self.tm.subscribe(sink := Sink())
        await asyncio.sleep(0.2)
        self.assertEqual(self.game.calls, [])       # Spiel läuft nicht
        self.tm.unsubscribe(sink)
        self.tm.set_game("star-citizen")
        for _ in range(100):
            if self.tm.status == "live":
                break
            await asyncio.sleep(0.05)
        self.assertEqual(self.tm.status, "live")
        self.assertEqual(self.tm.events, [])        # ohne Empfänger sammelt sich nichts an
        self.tm.subscribe(sink)
        m = await sink.wait_for(lambda m: m["v"])   # später geöffnete Seite bekommt den Stand sofort
        self.assertEqual(m["v"]["ship.name"], "Aurora")

    async def test_switches_do_not_wait_for_the_beat(self):
        tm, sink, loop = C.SCTelemetry(push=1), Sink(), asyncio.get_running_loop()
        pub = asyncio.ensure_future(tm._publisher())
        try:
            tm.status, tm.last_frame = "live", tm.clock()
            tm.subscribe(sink)
            await sink.wait_for(lambda m: True, .5)
            await asyncio.sleep(.1)
            sink.msgs.clear()
            f = frame()
            tm.on_frame(f)
            t0 = loop.time()
            await sink.wait_for(lambda m: m["v"].get("ship.name"), .5)
            self.assertLess(loop.time() - t0, .3)               # Takt wäre 1 s
            await asyncio.sleep(.1)
            sink.msgs.clear()
            tm.state = dict(tm.state, **{"flight.speed": 5.0})
            tm.ver += 1
            await asyncio.sleep(.3)
            self.assertEqual(sink.msgs, [])                     # laufende Zahl wartet auf den Takt
            await sink.wait_for(lambda m: m["v"]["flight.speed"] == 5.0, 1.5)
        finally:
            pub.cancel()

    def test_switched(self):
        self.assertFalse(C.switched({"a": 1.0, "b": [1, 2]}, {"a": 2.0, "b": [2, 2]}))
        self.assertTrue(C.switched({"a": True}, {"a": False}))
        self.assertTrue(C.switched({}, {"a": "deployed"}))
        self.assertFalse(C.switched({"a": True}, {"a": True}))

    async def test_jump_values_reach_the_state(self):
        tm = C.SCTelemetry()
        f = frame()
        q = f.vehicle.state.quantum_travel
        q.state = T.QUANTUM_TRAVEL_STATE_IDLE
        tm.on_frame(f)
        q.state, q.remaining_distance_m, q.eta_seconds = T.QUANTUM_TRAVEL_STATE_TRAVELING, 4e10, 60
        tm.on_frame(f)
        q.remaining_distance_m = 1e10
        tm.on_frame(f)
        self.assertEqual((tm.state["qt.total"], tm.state["qt.dist"]), (4e10, 1e10))
        tm._set_status("stale")
        q.state = T.QUANTUM_TRAVEL_STATE_COOLDOWN
        tm.on_frame(f)
        self.assertNotIn("qt.end", tm.state)        # Ende lag in der Lücke
        q.state, q.remaining_distance_m, q.eta_seconds = T.QUANTUM_TRAVEL_STATE_TRAVELING, 1e9, 2
        tm.on_frame(f)
        q.state = T.QUANTUM_TRAVEL_STATE_COOLDOWN
        tm.on_frame(f)
        self.assertEqual(tm.state["qt.end"], "arrived")
        tm._set_status("wait")                      # Frames versiegen: altes Ende nicht stehen lassen
        self.assertFalse([k for k in tm.state if k.startswith("qt.end")])
        self.assertIn("ship.name", tm.state)

    async def test_ship_model_only_with_open_page(self):
        class Holo:
            asked = 0

            def look(self, cls):
                self.asked += 1
                return {"ship.holo": "x"}
        tm = C.SCTelemetry(holo=Holo())
        tm.on_frame(frame())
        self.assertEqual(tm.holo.asked, 0)
        tm.subscribe(Sink())
        self.assertEqual(json.loads(tm.message())["v"]["ship.holo"], "x")   # schon in der ersten Nachricht
        tm.on_frame(frame())
        self.assertEqual(tm.state["ship.holo"], "x")

    async def test_all_rejected_is_auth(self):
        self.game.pw = "anders"
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "auth")

    async def test_rejected_passphrases_are_not_retried(self):
        self.game.pw = "anders"
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "auth")
        await asyncio.sleep(0.3)          # mehrere weitere Runden (auth_retry 0.05 s)
        self.assertEqual(len(self.game.calls), 2)     # jede Passphrase genau einmal
        self.assertEqual(self.tm._logged, ("auth", C.REJECTED))   # ein Text für alle Runden: eine Logzeile
        self.game.pw = "neu123"
        self.game.calls.clear()
        with open(os.path.join(self.root, "user.cfg"), "w", encoding="utf-8") as f:
            f.write("server.game.telemetry.passphrase = neu123\n")    # neue Passphrase im Spiel
        await sink.wait_for(lambda m: m["status"] == "live")
        self.assertEqual(self.game.calls, ["Bearer neu123"])

    async def test_rejected_are_retried_after_game_restart(self):
        self.game.pw = "anders"
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "auth")
        self.tm.set_game(None)
        await sink.wait_for(lambda m: m["status"] == "off")
        self.game.pw = SECRET
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "live")

    async def test_good_passphrase_first_on_reconnect(self):
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "live")
        self.tm.set_game(None)
        await asyncio.wait_for(self.game.closed.wait(), 5)
        self.game.closed.clear()
        self.game.calls.clear()
        sink.msgs.clear()
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "live" and m["v"])
        self.assertEqual(self.game.calls, ["Bearer " + SECRET])   # die abgelehnte "alt" nicht nochmal

    async def test_cancel_closes_stream(self):
        sink = Sink()
        self.tm.subscribe(sink)
        self.tm.set_game("star-citizen")
        await sink.wait_for(lambda m: m["status"] == "live")
        self.task.cancel()
        await asyncio.wait_for(self.game.closed.wait(), 5)

    async def test_unreachable_is_wait(self):
        tm = C.SCTelemetry(target="127.0.0.1:1", roots=lambda: [self.root], push=0.02, retry=0.05)
        task = asyncio.ensure_future(tm.run())
        sink = Sink()
        tm.subscribe(sink)
        tm.set_game("star-citizen")
        try:
            await sink.wait_for(lambda m: m["status"] == "wait")
        finally:
            task.cancel()

    async def test_trigger(self):
        self.game.pw = "x"
        self.assertEqual(await self.tm.trigger("v_lights"), "unauthenticated")
        self.assertEqual(await self.tm.trigger("v_lights"), "unauthenticated")   # alle gesperrt, nicht "nopass"
        self.game.pw = SECRET
        self.tm.clock = lambda: 1e9                                          # Sperre abgelaufen
        self.assertEqual(await self.tm.trigger("v_lights"), "ok")
        self.assertEqual(await self.tm.trigger("v_gibtsnicht"), "unknown_action")


if __name__ == "__main__":
    unittest.main()
