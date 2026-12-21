"""Schiffs-Hologramme: Umwandlung, Zwischenspeicher, Ablauf des Exports (ohne Spiel und StarBreaker)."""
import asyncio
import importlib.util
import json
import struct
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from bridge import holo

HAVE = all(importlib.util.find_spec(m) for m in holo.PACKAGES)


def make_game(d, version="5.0.1"):
    ch = Path(d) / "LIVE"
    ch.mkdir(exist_ok=True)
    (ch / "Data.p4k").write_bytes(b"x")
    (ch / "build_manifest.id").write_text(json.dumps({"Data": {"Version": version}}), encoding="utf-8")
    return ch


class ExportTest(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.dir = Path(t.name)
        self.channel = make_game(self.dir)
        (self.dir / "sb.exe").write_bytes(b"")
        self.calls, self.fail, self.match = [], False, None

    def holo(self, **cfg):
        async def runner(args, timeout, cwd=None):
            self.calls.append(args)
            if self.fail:
                raise RuntimeError("kaputt")
            Path(args[4] if "export" in args else args[-1]).write_bytes(b"daten")
            return f"using shortest match: EntityClassDefinition.{self.match or args[3]}" if "export" in args else "ok"
        with mock.patch.object(holo.importlib.util, "find_spec", return_value=True):
            return holo.Holo(self.dir, {"starbreaker": str(self.dir / "sb.exe"), **cfg},
                             lambda: [str(self.channel)], runner)

    def fly(self, h, cls="AEGS_Gladius"):
        async def go():
            first = h.look(cls)
            await h.task
            return first, h.look(cls)
        return asyncio.run(go())

    def test_export_und_wiederverwendung(self):
        h = self.holo()
        self.assertEqual(self.fly(h), ({}, {"ship.holo": f"5.0.1-{holo.MODEL}"}))
        self.assertEqual(h.file("AEGS_Gladius").read_bytes(), b"daten")
        self.assertEqual(len(self.calls), 2)
        self.assertEqual(sorted(p.name for p in h.dir().iterdir()), ["AEGS_Gladius.bin", "AEGS_Gladius.json"])
        self.assertEqual(self.fly(self.holo())[1], {"ship.holo": f"5.0.1-{holo.MODEL}"})   # neuer Hub: aus dem Zwischenspeicher
        self.assertEqual(len(self.calls), 2)

    def test_reste_werden_entfernt(self):
        rest = self.dir / "holo_cache" / "LIVE" / "RSI_Aurora.tmp.glb"
        rest.parent.mkdir(parents=True)
        rest.write_bytes(b"x")
        self.fly(self.holo())
        self.assertFalse(rest.exists())

    def test_neue_spielversion(self):
        self.fly(self.holo())
        make_game(self.dir, "5.0.2")
        self.fail = True                       # StarBreaker kommt mit dem Patch nicht zurecht: altes Modell bleibt
        h = self.holo()
        with self.assertLogs("holo", "WARNING"):
            self.assertEqual(self.fly(h)[1], {"ship.holo": f"5.0.1-{holo.MODEL}"})
        self.fail = False
        self.assertEqual(self.fly(self.holo())[1], {"ship.holo": f"5.0.2-{holo.MODEL}"})

    def test_neue_umwandlung_erneuert_modelle(self):
        self.fly(self.holo())
        with mock.patch.object(holo, "MODEL", holo.MODEL + 1):
            self.assertEqual(self.fly(self.holo())[1], {"ship.holo": f"5.0.1-{holo.MODEL}"})
        self.assertEqual(len(self.calls), 4)

    def test_fehlschlag_nur_einmal(self):
        h, self.fail = self.holo(), True
        with self.assertLogs("holo", "WARNING"):
            self.assertEqual(self.fly(h)[1], {})
        h.set_game(False)
        self.fly(h)
        self.assertEqual(len(self.calls), 1)

    def test_falsches_schiff(self):            # Suchtext trifft nur eine Variante
        self.match = "AEGS_Gladius_Valiant"
        h = self.holo()
        with self.assertLogs("holo", "WARNING"):
            self.assertEqual(self.fly(h)[1], {})

    def test_namen_und_schalter(self):
        h = self.holo()
        for bad in (None, "", "../x", "A B", "--p4k", "a.b", 5):
            self.assertEqual(h.look(bad), {})
        self.assertIsNone(h.task)
        self.assertIsNone(h.file("AEGS_Gladius"))
        self.assertFalse(self.holo(enabled=False).enabled)
        self.assertFalse(self.holo(starbreaker=str(self.dir / "fehlt.exe")).enabled)


@unittest.skipUnless(HAVE, "numpy/fast-simplification nicht installiert (requirements-holo.txt)")
class ConvertTest(unittest.TestCase):
    def test_fahrwerk(self):
        import numpy as np
        from bridge.holo.convert import triangles
        names = ["hardpoint_lg_front", "Hardpoint_Landing_Gear_Rear", "LG_Front_Foot", "BONE_LandingGear_Rear_hub",
                 "Front_LG_Door_Left", "anim_lg_front_panel_left", "hardpoint_weapon_lgt", "Body"]
        nodes = [{"name": n, "mesh": 0, "translation": [i, 0, 0]} for i, n in enumerate(names)]
        nodes[2]["children"] = [8, 9]          # Teile unter dem Fahrwerk fehlen mit, die Klappe bleibt
        nodes += [{"name": "Toe", "mesh": 0, "translation": [100, 0, 0]},
                  {"name": "gear_door", "mesh": 0, "translation": [200, 0, 0]}]
        blob = np.array([[0, 0, 0], [0, 1, 0], [0, 0, 1]], "<f4").tobytes() + np.array([0, 1, 2], "<u2").tobytes()
        doc = {"scenes": [{"nodes": list(range(8))}], "nodes": nodes,
               "meshes": [{"primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
               "bufferViews": [{"byteOffset": 0, "byteLength": 36}, {"byteOffset": 36, "byteLength": 6}],
               "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                             {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"}]}
        self.assertEqual(sorted(triangles(doc, blob)[:, 0, 0]), [4, 5, 6, 7, 202])

    def test_kiste(self):
        import numpy as np
        from bridge.holo.convert import convert
        v = np.array([[x, y, z] for x in (0, 2) for y in (0, 1) for z in (0, 6)], "<f4")
        f = np.array([[0, 1, 3], [0, 3, 2], [4, 6, 7], [4, 7, 5], [0, 4, 5], [0, 5, 1], [2, 3, 7], [2, 7, 6],
                      [0, 2, 6], [0, 6, 4], [1, 5, 7], [1, 7, 3]], "<u2")
        blob = v.tobytes() + f.tobytes()
        prim = {"attributes": {"POSITION": 0}, "indices": 1}
        doc = {"scenes": [{"nodes": [0, 1]}], "materials": [{"name": "x_mtl_Decal_1"}],
               "nodes": [{"mesh": 0, "translation": [5, 0, 0]},
                         {"name": "hardpoint_landing_gear_front", "mesh": 0, "translation": [90, 0, 0]}],
               "meshes": [{"primitives": [prim, dict(prim, material=0)]}],
               "bufferViews": [{"byteOffset": 0, "byteLength": 96}, {"byteOffset": 96, "byteLength": 72}],
               "accessors": [{"bufferView": 0, "componentType": 5126, "count": 8, "type": "VEC3"},
                             {"bufferView": 1, "componentType": 5123, "count": 36, "type": "SCALAR"}]}
        j = json.dumps(doc).encode()
        with tempfile.TemporaryDirectory() as d:
            src, dst = Path(d) / "a.glb", Path(d) / "a.bin"
            src.write_bytes(struct.pack("<4sII", b"glTF", 2, 0) + struct.pack("<I4s", len(j), b"JSON") + j
                            + struct.pack("<I4s", len(blob), b"BIN\0") + blob)
            convert(src, dst, cells=200, faces=500)
            raw = dst.read_bytes()
        nv, nt = struct.unpack_from("<II", raw)
        self.assertEqual(len(raw), 8 + 12 * nv + 12 * nt)
        self.assertLessEqual(nt, 520)
        p = np.frombuffer(raw, "<f4", nv * 3, 8).reshape(-1, 3)
        i = np.frombuffer(raw, "<u4", nt * 3, 8 + nv * 12).reshape(-1, 3)
        # Fahrwerk (90 m weiter) fehlt: Seitenverhältnis der Kiste, längste Achse z = +-1
        np.testing.assert_allclose(np.abs(p).max(0), [1 / 3, 1 / 6, 1], atol=.04)
        a, b, c = p[i[:, 0]], p[i[:, 1]], p[i[:, 2]]
        n = np.cross(b - a, c - a)
        self.assertGreater(((n * (a + b + c)).sum(1) > 0).mean(), .95)     # Flächen zeigen nach außen
        volume = (a * np.cross(b, c)).sum() / 6
        self.assertAlmostEqual(volume, 8 / 18, delta=.05)                  # gefüllt und geschlossen


if __name__ == "__main__":
    unittest.main()
