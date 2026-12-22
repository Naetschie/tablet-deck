"""Star-Citizen-Belegung: StarBreaker laden, Standardbelegung erneuern, fehlende Tasten eintragen (ohne Spiel)."""
import asyncio
import hashlib
import io
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path
from unittest import mock

from bridge import starcitizen as sc

USER = """<ActionMaps>
 <ActionProfiles version="1" optionsVersion="2" rebindVersion="2" profileName="default">
  <options type="joystick" instance="1"/>
  <actionmap name="ship">
   <action name="light"><rebind input="kb1_k"/></action>
   <action name="shield"><rebind input="js2_button20"/></action>
   <action name="gone"><rebind input="kb1_ "/></action>
   <action name="other"><rebind input="kb1_rctrl+np_1"/></action>
  </actionmap>
 </ActionProfiles>
</ActionMaps>"""


def profile(extra=""):
    acts = {"gear": "n", "light": "t", "shield": " ", "gone": "h", "other": " ", "both": " ", "locked": ""}
    body = "".join(f'<action name="{a}" keyboard="{k}" activationMode="press"/>' for a, k in acts.items())
    return (f'<profile><actionmap name="ship">{body}{extra}</actionmap>'
            '<actionmap name="foot"><action name="both" keyboard=" "/></actionmap></profile>')


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        self.channel = self.root / "game" / "LIVE"
        self.user = self.channel / sc.USER_FILE
        self.user.parent.mkdir(parents=True)
        self.user.write_text(USER, encoding="utf-8")
        (self.channel / "Data.p4k").write_bytes(b"x")
        self.version("5.0.1")
        self.put(sc.PROFILE, profile())
        self.addCleanup(sc.themes.set_game_makers, {})
        self.put(sc.PANEL, json.dumps({"pages": [{"buttons": [
            {"sc": a} for a in ("gear", "light", "shield", "locked", "gone", "other", "both")] + [{"sc": "door", "api": True}]}]}))

    def put(self, rel, text):
        (self.root / rel).parent.mkdir(parents=True, exist_ok=True)
        (self.root / rel).write_text(text, encoding="utf-8")

    def version(self, v):
        (self.channel / "build_manifest.id").write_text(json.dumps({"Data": {"Version": v}}), encoding="utf-8")

    def binds(self):
        return {(m.get("name"), a.get("name")): [r.get("input") for r in a]
                for m in ET.parse(self.user).getroot().iter("actionmap") for a in m}


class BindTest(Base):
    def test_nur_fehlende_werden_belegt(self):
        done = sc.bind_missing(self.root, self.channel, lambda: False)
        self.assertEqual([a for a, _ in done], ["shield", "gone", "both"])
        self.assertEqual(sc.locked(self.root / sc.PROFILE), {"locked"})   # verbraucht keine Kombination
        self.assertNotIn("RCTRL+NUMPAD1", [k for _, k in done])          # schon vom Spieler benutzt
        self.assertEqual(self.binds(), {
            ("ship", "light"): ["kb1_k"], ("ship", "other"): ["kb1_rctrl+np_1"],
            ("ship", "shield"): ["js2_button20", "kb1_rctrl+np_2"], ("ship", "gone"): ["kb1_rctrl+np_3"],
            ("ship", "both"): ["kb1_rctrl+np_4"], ("foot", "both"): ["kb1_rctrl+np_4"]})
        saved = list(self.user.parent.glob("actionmaps.backup-*.xml"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in saved], [USER])
        self.assertEqual(sc.missing(self.root, self.user)[0], ["locked"])   # vom Spiel gesperrt: nie eingetragen

    def test_nur_maus_bekommt_taste(self):
        self.put(sc.PROFILE, profile().replace('name="shield" keyboard=" "', 'name="shield" keyboard="mouse1"'))
        self.assertIn("shield", [a for a, _ in sc.bind_missing(self.root, self.channel, lambda: False)])

    def test_mehrere_bereiche(self):
        # "both" ist zu Fuß gelöscht, im Schiff gilt weiter die Standardtaste: die darf nicht ersetzt werden
        self.put(sc.PROFILE, profile().replace('name="both" keyboard=" "', 'name="both" keyboard="lalt+x"'))
        self.user.write_text(USER.replace(' </ActionProfiles>', '<actionmap name="foot"><action name="both">'
                             '<rebind input="kb1_ "/></action></actionmap></ActionProfiles>'), encoding="utf-8")
        self.assertIn("both", [a for a, _ in sc.bind_missing(self.root, self.channel, lambda: False)])
        self.assertNotIn(("ship", "both"), self.binds())
        self.assertEqual(self.binds()[("foot", "both")], ["kb1_rctrl+np_4"])

    def test_vom_spieler_entfernt_kommt_nicht_wieder(self):
        sc.bind_missing(self.root, self.channel, lambda: False)
        self.user.write_text(USER, encoding="utf-8")
        self.assertEqual(sc.bind_missing(self.root, self.channel, lambda: False), [])
        self.assertEqual(self.user.read_text(encoding="utf-8"), USER)

    def test_alte_kombinationen_ohne_shift_rechts(self):
        old = USER.replace('<action name="gone"><rebind input="kb1_ "/></action>', """
   <action name="gear"><rebind input="kb1_rctrl+rshift+f4"/><rebind input="js2_button18"/></action>
   <action name="light"><rebind input="kb1_rctrl+rshift+f5"/></action>
   <action name="both"><rebind input="kb1_rctrl+rshift+f12"/></action>
   <action name="gone"><rebind input="kb1_rshift+f2"/></action>""").replace(
            '<action name="light"><rebind input="kb1_k"/></action>', "").replace(
            " </ActionProfiles>", '<actionmap name="foot"><action name="both"><rebind input="kb1_rctrl+rshift+f12"/>'
            "</action></actionmap></ActionProfiles>")
        self.user.write_text(old, encoding="utf-8")
        self.put("sc_keys.json", json.dumps({"bound": {"gear": "RCTRL+RSHIFT+F4", "both": "RCTRL+RSHIFT+F12", "x": "RCTRL+F1"}}))
        with self.assertRaises(RuntimeError):
            sc.replace_old_keys(self.root, self.channel, lambda: True)
        self.assertEqual(self.user.read_text(encoding="utf-8"), old)      # Spiel läuft: nichts geändert
        done = sc.replace_old_keys(self.root, self.channel, lambda: False)
        self.assertEqual(dict(done), {"gear": "RCTRL+NUMPAD2", "light": "RCTRL+NUMPAD3", "both": "RCTRL+NUMPAD4"})
        self.assertEqual(self.binds(), {   # gelöschte Standardtasten kommen nicht zurück, Joystick und eigene Tasten bleiben
            ("ship", "gear"): ["kb1_rctrl+np_2", "js2_button18"], ("ship", "light"): ["kb1_rctrl+np_3"], ("ship", "shield"): ["js2_button20"], ("ship", "other"): ["kb1_rctrl+np_1"],
            ("ship", "gone"): ["kb1_rshift+f2"], ("ship", "both"): ["kb1_rctrl+np_4"], ("foot", "both"): ["kb1_rctrl+np_4"]})
        self.assertEqual(sc.read_json(self.root / "sc_keys.json")["bound"],
                         {"gear": "RCTRL+NUMPAD2", "both": "RCTRL+NUMPAD4", "x": "RCTRL+F1"})
        self.assertEqual([p.read_text(encoding="utf-8") for p in self.user.parent.glob("actionmaps.backup-*.xml")], [old])
        self.assertEqual(sc.replace_old_keys(self.root, self.channel, lambda: False), [])   # nur einmal

    def test_alte_kombination_ohne_ersatz(self):
        self.user.write_text(USER.replace("kb1_k", "kb1_rctrl+rshift+f5"), encoding="utf-8")
        self.put("sc_keys.json", json.dumps({"bound": {"light": "RCTRL+RSHIFT+F5"}}))
        with mock.patch.object(sc, "FREE_POOL", []):
            self.assertEqual(sc.replace_old_keys(self.root, self.channel, lambda: False), [("light", "")])
        self.assertEqual(self.binds()[("ship", "light")], ["kb1_ "])
        self.assertIn("light", [a for a, _ in sc.bind_missing(self.root, self.channel, lambda: False)])   # später frei: belegt

    def test_vergibt_nie_shift(self):
        self.assertFalse([k for k in sc.FREE_POOL if "SHIFT" in k])
        self.assertEqual([sc.sc_to_key(sc.key_to_sc(k)) for k in sc.FREE_POOL], sc.FREE_POOL)

    def test_laufendes_spiel_aendert_nichts(self):
        with self.assertRaises(RuntimeError):
            sc.bind_missing(self.root, self.channel, lambda: True)
        self.assertEqual(self.user.read_text(encoding="utf-8"), USER)
        self.assertFalse((self.root / "sc_keys.json").exists())

    def test_unerwartete_datei(self):
        self.user.write_text("<ActionMaps/>", encoding="utf-8")
        with self.assertRaises(RuntimeError):
            sc.bind_missing(self.root, self.channel, lambda: False)
        self.assertEqual(self.user.read_text(encoding="utf-8"), "<ActionMaps/>")


def style(name, base, back, n=17):
    slot = lambda h: {"_Type_": "BuildingBlocks_ColorSolid", "color": dict(zip("rgb", bytes.fromhex(h)), a=255)}
    slots = [slot(base)] + [None] * 8 + [slot(back)] + [None] * (n - 10)
    return f"--- BuildingBlocks_Style.{name}\n" + json.dumps({"_RecordValue_": {"colorStyles": slots}}, indent=1) + "\n"


DUMP = "9 record(s) matched.\n" + "".join([
    style("S_RSI_HUD_2025", "AAAAE0", "060C0C"), style("S_RSI_HUD", "9090D0", "101414"), style("S_DRAK_HUD", "FFA040", "281C0C"),
    style("S_DRAK_HUD_G", "40FF40", "281C0C"), style("S_AEGS_HUD", "70C0D0", "1C1C1C"), style("S_ANVL_HUD", "40FFD0", "0A1420"),
    style("S_CRUS_HUD", "0080E0", "000860"), style("S_MISC_HUD", "C0A050", "1C1C18", 16), "--- BuildingBlocks_Style.S_ORIG_HUD\nkaputt\n"])


class MakerTest(unittest.TestCase):
    def test_lesen(self):
        self.assertEqual(sc.parse_makers(DUMP), {   # neueste Fassung; _G, geänderter Aufbau und Kaputtes fallen weg
            "AEGS": ["#70C0D0", "#1C1C1C"], "ANVL": ["#40FFD0", "#0A1420"], "CRUS": ["#0080E0", "#000860"],
            "DRAK": ["#FFA040", "#281C0C"], "RSI": ["#AAAAE0", "#060C0C"]})
        self.assertEqual(sc.parse_makers(DUMP.replace("\n", "\r\n"))["RSI"], ["#AAAAE0", "#060C0C"])
        self.assertEqual(sc.parse_makers("0 record(s) matched."), {})


class KeeperTest(Base):
    dump = DUMP

    def test_herstellerfarben(self):
        k = self.keeper(profile(), is_running=True)
        told = []

        async def tell():
            told.append(1)
        k.on_makers = tell
        sc.write_atomic(self.root / "tools/sc/version.json", b'{"version": "5.0.1"}')
        asyncio.run(k.check())
        asyncio.run(k.check())
        self.assertEqual(self.styles, 1)                                 # gleiche Version: nicht noch einmal
        self.assertEqual(sc.themes.maker_colors("DRAK")["mk"], "#FFA040")
        self.version("5.0.2")
        sc.write_atomic(self.root / "tools/sc/version.json", b'{"version": "5.0.2"}')
        self.dump = ""
        with self.assertLogs("starcitizen", "WARNING"):
            asyncio.run(k.check())
        asyncio.run(k.check())
        self.assertEqual((self.styles, told), (2, [1]))                  # Fehlschlag: nicht bei jedem Spielstart erneut
        self.assertEqual(sc.themes.maker_colors("DRAK")["mk"], "#FFA040")   # alte Farben bleiben
        sc.themes.set_game_makers({})
        self.keeper(profile())                                           # Hub-Neustart: aus der Datei
        self.assertEqual(sc.themes.maker_colors("DRAK")["mk"], "#FFA040")

    def keeper(self, new, is_running=False, auto=True):
        exe = self.root / "tools/starbreaker/starbreaker.exe"
        exe.parent.mkdir(parents=True, exist_ok=True)
        exe.write_bytes(b"")
        self.calls = self.styles = 0

        async def runner(args, timeout, cwd=None):
            if "dcb" in args:
                self.styles += 1
                return self.dump
            self.calls += 1
            if "convert" in args:
                Path(args[-1]).write_text(new, encoding="utf-8")
        return sc.Keeper(self.root, {"star_citizen": {"auto_bind": auto}}, runner, lambda: self.channel,
                         lambda: is_running, 0)

    def test_neue_spielversion(self):
        many = "".join(f'<action name="a{i}" keyboard=""/>' for i in range(sc.MIN_ACTIONS))
        k = self.keeper(profile(many), is_running=True)
        asyncio.run(k.check())
        self.assertEqual(sc.count_actions(self.root / sc.PROFILE), sc.MIN_ACTIONS + 8)
        self.assertEqual(self.user.read_text(encoding="utf-8"), USER)    # Spiel läuft: nur gelesen
        asyncio.run(k.check())
        self.assertEqual(self.calls, 2)                                  # gleiche Version: nichts zu tun
        self.version("5.0.2")
        asyncio.run(k.check())
        self.assertEqual(self.calls, 4)

    def test_unvollstaendig_behaelt_alte(self):
        with self.assertLogs("starcitizen", "WARNING"):
            asyncio.run(self.keeper("<profile/>", is_running=True).check())
        self.assertEqual((self.root / sc.PROFILE).read_text(encoding="utf-8"), profile())
        self.assertFalse((self.root / "tools/sc/neu").exists())

    def test_belegen_nur_mit_schalter(self):
        with self.assertLogs("starcitizen", "WARNING"):
            asyncio.run(self.keeper("<profile/>", auto=False).check())
        self.assertEqual(self.user.read_text(encoding="utf-8"), USER)
        with self.assertLogs("starcitizen", "INFO"):
            asyncio.run(self.keeper("<profile/>").check())
        self.assertNotEqual(self.user.read_text(encoding="utf-8"), USER)


class StarBreakerTest(Base):
    def test_pruefsumme(self):
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("starbreaker.exe", b"neu")
            z.writestr("../boese.txt", b"x")
        data = buf.getvalue()
        d = sc.starbreaker_dir(self.root)
        with self.assertRaises(ValueError):
            sc.install_starbreaker(self.root, lambda url: data)
        self.assertFalse(d.exists())
        with mock.patch.object(sc, "SB_SHA256", hashlib.sha256(data).hexdigest()):
            self.assertTrue(sc.install_starbreaker(self.root, lambda url: data))
            self.assertFalse(sc.install_starbreaker(self.root, lambda url: self.fail("kein zweiter Download")))
        self.assertEqual(sorted(p.name for p in d.iterdir()), ["starbreaker.exe", "version.json"])
        self.assertEqual((d / "starbreaker.exe").read_bytes(), b"neu")

    def test_kanal_finden(self):
        with mock.patch("bridge.sctelemetry.client.running_exe", return_value=None):
            self.assertEqual(sc.find_channel([{"name": "Star Citizen", "dir": str(self.channel.parent)}]), self.channel)



class SetupTest(Base):
    def attributes(self, body):
        p = self.channel / "user" / "client" / "0" / "Profiles" / "default" / "attributes.xml"
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f"<Attributes>{body}</Attributes>", encoding="utf-8")

    def test_telemetrie_schalter(self):
        both = ["Game Telemetry", "Game Telemetry Actions"]
        self.assertEqual(sc.telemetry_off(self.root / "leer"), both)
        self.attributes('<Attr name="GameTelemetryEnabled" value="1"/><Attr name="GameTelemetryTriggerActions" value="0"/>')
        self.assertEqual(sc.telemetry_off(self.channel), both[1:])
        self.attributes('<Attr name="GameTelemetryTriggerActions" value="1"/>')
        self.assertEqual(sc.telemetry_off(self.channel), both[:1])
        (self.channel / "user.cfg").write_text("server.game.telemetry.enabled = 1\n", encoding="utf-8")
        self.assertEqual(sc.telemetry_off(self.channel), [])
        self.attributes("<kaputt")
        self.assertEqual(sc.telemetry_off(self.channel), both[1:])

    def test_hud_und_belegen_merken(self):
        cfg = self.root / "config.json"
        def run(*args):
            with mock.patch.object(sc, "__file__", str(self.root / "bridge" / "starcitizen.py")), \
                    mock.patch.object(sc, "install_starbreaker", return_value=False), \
                    mock.patch.object(sc, "find_channel", return_value=None), mock.patch("builtins.print"):
                self.assertEqual(sc.main(["--setup", *args]), 0)
            return json.loads(cfg.read_text(encoding="utf-8"))
        with mock.patch.object(sc, "__file__", str(self.root / "bridge" / "starcitizen.py")), \
                mock.patch.object(sc, "install_starbreaker", return_value=False), \
                mock.patch.object(sc, "find_channel", return_value=None), mock.patch("builtins.print"):
            self.assertEqual(sc.main(["--setup", "--hud"]), 1)   # ohne config.json nicht still ins Leere
        cfg.write_text('{"port": 1}', encoding="utf-8")
        self.assertEqual(run(), {"port": 1})
        self.assertEqual(run("--auto-bind", "--hud"), {"port": 1, "star_citizen": {"auto_bind": True}, "tablet_theme": sc.HUD})
        cfg.write_text('{"tablet_theme": {"surface": "schwarz"}}', encoding="utf-8")
        self.assertEqual(run("--hud")["tablet_theme"], {"surface": "schwarz"})


if __name__ == "__main__":
    unittest.main()
