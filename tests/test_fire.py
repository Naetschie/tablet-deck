"""Unit-Tests für Bridge.fire(): Impuls vs. Halten (Attrappen-Ausgabe, keine echten Tasten).

Aufruf: python -m unittest tests.test_fire
"""
import asyncio
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

from bridge.outputs import KeyboardOutput
from bridge.profiles import Profiles
from bridge.__main__ import ROOT, Bridge


class FakeOut:
    name = "keyboard"

    def __init__(self):
        self.events = []

    def can(self, btn):
        return bool(btn.get("key"))

    def press(self, btn):
        self.events.append(("press", btn["id"]))

    def release(self, btn):
        self.events.append(("release", btn["id"]))


def make_bridge():
    b = Bridge.__new__(Bridge)   # ohne __init__ (keine Dateien/Ausgabe nötig)
    b.out, b.macros = FakeOut(), {}
    b.pulse_q, b.pulse_tasks = {}, {}
    b.hold_since, b.late_release = {}, {}
    b.refused, b.stuck = Counter(), False
    return b


def real_out():
    """Echte Zählung, gesendet wird in eine Liste. out.deny: Tasten (scan), die Windows gerade ablehnt; True = alle."""
    out, sent = KeyboardOutput({}), []
    out.deny = ()

    def send(scan, ext, up):
        if out.deny is True or scan in out.deny:
            raise PermissionError(13, "Zugriff verweigert")
        sent.append((scan, "hoch" if up else "runter"))
    out.keys = SimpleNamespace(parse_combo=out.keys.parse_combo, send_scan=send)
    return out, sent


class FireTest(unittest.TestCase):
    def test_start_laesst_eingerastetes_los(self):   # voriger Hub hart beendet: VoIP darf nicht gedrückt bleiben
        out, sent = real_out()
        with tempfile.TemporaryDirectory() as d:      # echtes Panel, damit die Struktur stimmt
            profiles = Profiles(Path(d) / "profiles", ROOT / "games.json", bundled=ROOT / "panels")
            profiles.load_games()
            profiles.scan()
        for p in profiles.get("star-citizen/std--live")["layout"]["pages"]:
            for b in p["buttons"]:
                b["key"] = "K" if b.get("sc") == "foip_pushtotalk_proximity" else "L"
        br = make_bridge()
        br.out, br.profiles = out, profiles
        k = out.keys.parse_combo("K")[0][0]
        br.unstick_latched()
        self.assertEqual((sent, br.stuck), ([(k, "hoch")], False))
        out.deny = True                         # Sperrbildschirm: der Hub muss trotzdem starten ...
        with self.assertLogs("bridge", "WARNING") as logs:
            br.unstick_latched()
            br.settle_keys()
        self.assertEqual((len(logs.records), br.stuck), (1, True))
        out.deny = ()                           # ... und holt es nach
        br.settle_keys()
        self.assertEqual((sent, br.stuck), ([(k, "hoch")] * 2, False))
        br.settle_keys()
        self.assertEqual(len(sent), 2)          # nur einmal

    def test_abgelehnter_druck_macht_die_taste_nicht_tot(self):
        out, sent = real_out()
        ctrl, m = (sc[0] for sc in out.keys.parse_combo("LCTRL+M"))
        out.deny = True
        with self.assertRaises(OSError):
            out.press({"key": "M"})
        out.deny = (m,)                         # Kombination: die erste Taste ging, die zweite nicht
        with self.assertRaises(OSError):
            out.press({"key": "LCTRL+M"})
        self.assertEqual(sent, [(ctrl, "runter"), (ctrl, "hoch")])
        sent.clear()
        out.deny = ()
        out.press({"key": "M"})
        out.release({"key": "M"})
        self.assertEqual(sent, [(m, "runter"), (m, "hoch")])

    def test_abgelehntes_loslassen_wird_nachgeholt(self):   # eingerastetes VoIP, PC gesperrt, dann aus
        out, sent = real_out()
        m = out.keys.parse_combo("M")[0][0]
        out.press({"key": "M"})
        out.deny = True
        with self.assertLogs("out", "WARNING"):
            out.release({"key": "M"})
        self.assertFalse(out.settle())
        out.deny = ()
        out.press({"key": "M"})                 # inzwischen neu gedrückt: nicht dazwischen loslassen
        self.assertTrue(out.settle())
        self.assertEqual(sent, [(m, "runter")] * 2)
        out.release({"key": "M"})
        self.assertEqual(sent[2:], [(m, "hoch")])
        out.press({"key": "M"})
        out.press({"key": "K"})
        out.deny = (m,)
        with self.assertLogs("out", "WARNING"):
            out.release_all()                   # Hub-Ende: wirft nicht
        out.deny = ()
        self.assertTrue(out.settle())
        self.assertEqual({s for s, d in sent[5:] if d == "hoch"}, {m, out.keys.parse_combo("K")[0][0]})

    def test_abgelehntes_halten_nimmt_anderen_die_taste_nicht_weg(self):
        async def run():
            br = make_bridge()
            br.out, sent = real_out()
            b = {"id": "h", "key": "M", "hold": True}
            m = br.out.keys.parse_combo("M")[0][0]
            br.out.deny = True
            with self.assertLogs("bridge", "ERROR"):
                br.fire(b, True)                # erster Finger: abgelehnt
            br.out.deny = ()
            br.fire(b, True)                    # zweiter hält wirklich
            br.fire(b, False)                   # erster geht hoch
            self.assertEqual(sent, [(m, "runter")])
            br.fire(b, False)
            return sent, m
        sent, m = asyncio.run(run())
        self.assertEqual(sent, [(m, "runter"), (m, "hoch")])

    def test_press_ms_zwei_halter_und_abgelehnt(self):
        async def run(deny):
            br = make_bridge()
            br.out, sent = real_out()
            b = {"id": "h", "key": "M", "hold": True, "press_ms": 60}
            br.out.deny = deny
            br.fire(b, True)                        # erster Halter, evtl. abgelehnt
            br.out.deny = ()
            br.fire(b, True)
            br.fire(b, False)
            br.fire(b, False)                       # beide vor Ablauf losgelassen
            await asyncio.sleep(0.1)
            self.assertEqual([d for _, d in sent], ["runter", "hoch"])
            self.assertEqual((+br.out.held, +br.refused), ({}, {}))
            br.out.deny = deny
            br.fire(b, True)
            br.fire(b, False)
            br.out.deny = ()
            br.fire(b, True)                        # innerhalb der Mindestdauer: muss wirklich drücken
            self.assertEqual(sent[-1][1], "runter")
            br.fire(b, False)
            await asyncio.sleep(0.1)
            self.assertEqual(sent[-1][1], "hoch")
            self.assertEqual((+br.out.held, +br.refused), ({}, {}))
        asyncio.run(run(()))
        with self.assertLogs("bridge", "ERROR"):
            asyncio.run(run(True))

    def test_press_ms_erneuter_druck_laesst_am_ende_los(self):
        async def run():
            br = make_bridge()
            br.out, sent = real_out()
            b = {"id": "h", "key": "M", "hold": True, "press_ms": 100}
            br.fire(b, True)
            br.fire(b, False)
            br.fire(b, True)                    # vor dem verzögerten Loslassen wieder gedrückt
            await asyncio.sleep(0.15)
            self.assertEqual(len(sent), 1)
            br.fire(b, False)
            return [d for _, d in sent], +br.out.held
        self.assertEqual(asyncio.run(run()), (["runter", "hoch"], {}))

    def test_spielwechsel_laesst_gehaltenes_los(self):   # eingerastetes VoIP: nie über das Spielende hinaus gedrückt
        async def run():
            br, sent = make_bridge(), []

            async def broadcast(m):
                sent.append(m)
            br.broadcast = broadcast
            btn = {"id": "voip", "key": "F13", "hold": True}
            br.clients = {"ws": {"p/voip": [btn, 1]}}
            br.fire(btn, True)
            await br.game_changed()
            await br.game_changed()                 # nichts mehr gehalten: keine Meldung
            return br.out.events, sent, br.clients
        events, sent, clients = asyncio.run(run())
        self.assertEqual(events, [("press", "voip"), ("release", "voip")])
        self.assertEqual(sent, [{"t": "released"}])
        self.assertEqual(clients, {"ws": {}})

    def test_pulse_ignores_finger_duration(self):
        async def run():
            br = make_bridge()
            btn = {"id": "x", "key": "G"}
            br.fire(btn, True)
            await asyncio.sleep(0.01)               # Impuls läuft in der Warteschlange der Taste
            self.assertEqual(br.out.events, [("press", "x")])
            br.fire(btn, False)                     # Finger hoch: ohne Wirkung
            self.assertEqual(br.out.events, [("press", "x")])
            await asyncio.sleep(0.15)               # Impuls endet von selbst
            return br.out.events
        self.assertEqual(asyncio.run(run()), [("press", "x"), ("release", "x")])

    def test_rapid_pulses_stay_separate(self):
        async def run():
            br = make_bridge()
            btn = {"id": "s", "key": "F1"}
            for _ in range(3):                      # Regler über drei Stufen in einem Zug
                br.fire(btn, True)
                br.fire(btn, False)
            await asyncio.sleep(0.5)
            return br.out.events
        self.assertEqual(asyncio.run(run()), [("press", "s"), ("release", "s")] * 3)

    def test_hold_follows_finger(self):
        async def run():
            br = make_bridge()
            btn = {"id": "h", "key": "TAB", "hold": True}
            br.fire(btn, True)
            await asyncio.sleep(0.15)
            self.assertEqual(br.out.events, [("press", "h")])   # noch gehalten
            br.fire(btn, False)
            return br.out.events
        self.assertEqual(asyncio.run(run()), [("press", "h"), ("release", "h")])

    def test_press_ms_lengthens_pulse(self):
        # Spiel wertet erst lange Drücke (delayed_press): Impuls dauert press_ms statt 80 ms
        async def run():
            br = make_bridge()
            br.fire({"id": "l", "key": "N", "press_ms": 300}, True)
            await asyncio.sleep(0.2)
            mid = list(br.out.events)
            await asyncio.sleep(0.2)
            return mid, br.out.events
        mid, end = asyncio.run(run())
        self.assertEqual(mid, [("press", "l")])
        self.assertEqual(end, [("press", "l"), ("release", "l")])

    def test_press_ms_delays_early_release_of_hold(self):
        async def run():
            br = make_bridge()
            btn = {"id": "h", "key": "M", "hold": True, "press_ms": 300}
            br.fire(btn, True)
            br.fire(btn, False)                     # Finger sofort weg
            await asyncio.sleep(0.15)
            mid = list(br.out.events)
            await asyncio.sleep(0.25)
            return mid, br.out.events
        mid, end = asyncio.run(run())
        self.assertEqual(mid, [("press", "h")])     # noch gehalten
        self.assertEqual(end, [("press", "h"), ("release", "h")])

    def test_press_ms_second_release_and_repress(self):
        # erneuter Druck vor Ablauf hebt den Termin auf
        async def run():
            br = make_bridge()
            btn = {"id": "h", "key": "M", "hold": True, "press_ms": 300}
            br.fire(btn, True)
            br.fire(btn, False)
            br.fire(btn, True)                      # wieder gedrückt: bleibt gedrückt
            await asyncio.sleep(0.4)
            mid = list(br.out.events)
            br.fire(btn, False)                     # jetzt länger als press_ms gehalten: sofort los
            return mid, br.out.events
        mid, end = asyncio.run(run())
        self.assertEqual(mid, [("press", "h")])
        self.assertEqual(end, [("press", "h"), ("release", "h")])

    def test_press_ms_flush_and_no_pileup(self):
        async def run():
            br = make_bridge()
            hold = {"id": "h", "key": "M", "hold": True, "press_ms": 1000}
            br.fire(hold, True)
            br.fire(hold, False)
            self.assertEqual(br.flush_late_releases(), 1)   # Ansichtswechsel: sofort los
            tap = {"id": "t", "key": "N", "press_ms": 200}
            for _ in range(4):                      # hektisches Tippen auf einen langen Druck
                br.fire(tap, True)
            await asyncio.sleep(0.4)
            return br.out.events
        self.assertEqual(asyncio.run(run()), [("press", "h"), ("release", "h"), ("press", "t"), ("release", "t")])

    def test_unmapped_does_nothing(self):
        async def run():
            br = make_bridge()
            br.fire({"id": "u"}, True)
            br.fire({"id": "u"}, False)
            await asyncio.sleep(0.1)
            return br.out.events
        self.assertEqual(asyncio.run(run()), [])


if __name__ == "__main__":
    unittest.main()
