import asyncio
import json
import socket
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from bridge import portcheck
from bridge.__main__ import Bridge, with_port

NETSH = """
Portausschlussbereiche für das Protokoll "tcp"

Startport      Endport
----------    --------
        80          80
      8700        8799
     50000       50059     *

* - Verwaltete Portausschlüsse.
"""


class PortcheckTest(unittest.TestCase):
    def test_ranges(self):
        self.assertEqual(portcheck.parse_ranges(NETSH.replace("\n", "\r\n")), [(80, 80), (8700, 8799), (50000, 50059)])
        self.assertEqual(portcheck.parse_ranges(""), [])

    def test_reserved(self):
        with mock.patch.object(portcheck.subprocess, "run") as run:
            run.return_value.stdout = NETSH.encode("cp850")      # Umlaute in der Codepage der Konsole
            self.assertEqual(portcheck.reserved(8765), (8700, 8799))
            self.assertIsNone(portcheck.reserved(8800))
            run.side_effect = OSError
            self.assertIsNone(portcheck.reserved(8765))

    def test_reason(self):
        with mock.patch.object(portcheck, "reserved", return_value=(8700, 8799)):
            self.assertIn("Windows hat die Ports 8700-8799 reserviert", portcheck.reason(8765))
        with mock.patch.object(portcheck, "reserved", return_value=None):
            with mock.patch.object(portcheck, "owner", return_value="fremd.exe (PID 5)"):
                self.assertIn("fremd.exe (PID 5) belegt ihn", portcheck.reason(8765))
            with mock.patch.object(portcheck, "owner", return_value=None):
                self.assertIn("vermutlich", portcheck.reason(8765))

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_real_error(self):
        """Echter Fehler, wie asyncio ihn meldet: exklusiv auf allen Adressen belegt -> 10013, normal belegt -> 10048"""
        async def start(port):
            await asyncio.start_server(lambda r, w: None, "127.0.0.1", port)
        for addr, want in (("0.0.0.0", True), ("127.0.0.1", False)):
            with self.subTest(addr=addr), socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                s.bind((addr, 0))
                s.listen()
                with self.assertRaises(OSError) as cm:
                    asyncio.run(start(s.getsockname()[1]))
                self.assertEqual(portcheck.denied(cm.exception), want)

    def test_forwards(self):
        self.assertEqual(portcheck.forwards(8765, 8766, [8769]), [(8765, 8765), (8766, 8766), (8769, 8769)])
        self.assertEqual(portcheck.forwards(8770, 8771, [8769, 3000]), [(8765, 8770), (8766, 8771), (8769, 8769), (3000, 3000)])
        self.assertEqual(portcheck.forwards(8770, 0), [(8765, 8770)])

    def test_origin(self):
        """Hub auf 8770: Fenster am PC und Editor kommen von dort, das Tablet weiter von localhost:8765"""
        b = SimpleNamespace(allowed_origins={"http://localhost:8770", "http://127.0.0.1:8770"}, require_secret=True, wlan_tls=None)
        for origin, ok in (("http://127.0.0.1:8770", True), ("http://localhost:8765", True), ("http://127.0.0.1:8765", False),
                           ("http://localhost:8766", False), ("https://localhost:8765", False)):
            self.assertEqual(Bridge.origin_ok(b, origin, ""), ok, origin)
        b.require_secret = False           # ohne Kopplung schützt nur die Herkunft: Dort lauscht am PC ein fremdes Programm
        self.assertFalse(Bridge.origin_ok(b, "http://localhost:8765", ""))

    def fix(self, cfg, blocked=(), taken=(), ours=()):
        with mock.patch.object(portcheck, "usable", side_effect=lambda p, host="", alone=False: p not in blocked), \
                mock.patch.object(portcheck, "owner", return_value=None), mock.patch.object(portcheck, "ours", side_effect=lambda p: p in ours):
            return portcheck.fix(cfg, taken)

    def test_fix(self):
        cfg = {"language": "de"}
        self.assertEqual(self.fix(cfg), {})
        self.assertEqual(cfg, {"language": "de"})                                  # nichts blockiert: nichts eingetragen
        self.assertEqual(self.fix(cfg, {8765}), {"port": [8765, 8770, None]})
        self.assertEqual(cfg, {"language": "de", "port": 8770})
        cfg = {"port": 8765, "wlan": {"enabled": True}}
        out = self.fix(cfg, {8765, 8766, 8767, 8771}, taken={8770})                # 8770 nutzt eine eigene Kachel
        self.assertEqual(out, {"port": [8765, 8772, None], "proxy": [8766, 8773, None], "wlan": [8767, None]})
        self.assertEqual(cfg, {"port": 8772, "web_proxy_port": 8773, "wlan": {"enabled": True}})

    def test_fix_same_port(self):
        """Von Hand 8766 eingetragen: Der Hub geht, der Web-Proxy bekommt einen anderen"""
        cfg = {"port": 8766}
        self.assertEqual(self.fix(cfg), {"proxy": [8766, 8770, None]})
        self.assertEqual(cfg, {"port": 8766, "web_proxy_port": 8770})
        cfg = {"port": 8766, "web": False}
        self.assertEqual(self.fix(cfg), {})

    def test_fix_while_hub_runs(self):
        """Der Hub belegt seine Ports selbst; nur was ihm fehlt, wird ersetzt"""
        cfg = {"port": 8765, "wlan": {"enabled": True}}
        self.assertEqual(self.fix(cfg, {8765, 8766, 8767}, ours={8765, 8766, 8767}), {})
        self.assertEqual(self.fix(cfg, {8765, 8766, 8767}, ours={8765, 8767}), {"proxy": [8766, 8770, None]})
        cfg = {"port": 8766}                                                       # von Hand auf den Port des Web-Proxys gestellt
        self.assertEqual(self.fix(cfg, {8766}, ours={8766}), {"proxy": [8766, 8770, None]})
        self.assertEqual(cfg, {"port": 8766, "web_proxy_port": 8770})
        cfg = {"port": 8765, "sensors_port": 8770, "headtracking": {"port": 8771}}
        self.assertEqual(self.fix(cfg, {8765})["port"], [8765, 8772, None])

    def test_ours(self):
        for cmd, want in ((["pythonw.exe", "-m", "bridge"], True), (["python.exe", "-m", "bridge", "x.json"], True),
                          (["python.exe", "-m", "bridge.supervise"], False), (["python.exe", "-m", "http.server"], False), ([], False)):
            with mock.patch.object(portcheck, "_listeners", return_value=[("x.exe", 4, cmd)]):
                self.assertEqual(portcheck.ours(8765), want, cmd)
        with mock.patch.object(portcheck, "_listeners", return_value=[]):
            self.assertFalse(portcheck.ours(8765))
            self.assertIsNone(portcheck.owner(8765))
        # ein fremdes Programm auf derselben Nummer, aber einer anderen Adresse: Der laufende Hub behält seinen Port
        with mock.patch.object(portcheck, "_listeners", return_value=[("pythonw.exe", 3, ["pythonw", "-m", "bridge"]), ("fremd.exe", 9, [])]):
            self.assertTrue(portcheck.ours(8765))
            self.assertEqual(portcheck.owner(8765), "fremd.exe (PID 9)")

    def test_service_without_port(self):
        """Web-Proxy oder WLAN ohne Port: Ursache ins Log, der Hub läuft weiter. Andere Fehler bleiben Fehler"""
        async def fail(e):
            raise e
        with mock.patch.object(portcheck, "reserved", return_value=(8700, 8799)), self.assertLogs("bridge", "ERROR") as logs:
            asyncio.run(with_port("Web-Proxy", 8766, fail(OSError(10048, "belegt"))))
            asyncio.run(with_port("WLAN-Zugang", 8767, fail(OSError(10048, "belegt")), movable=False))
        self.assertIn("einrichten.bat", logs.output[0])
        self.assertIn("docs/install.md", logs.output[1])
        with self.assertRaises(FileNotFoundError):
            asyncio.run(with_port("WLAN-Zugang", 8767, fail(FileNotFoundError(2, "tls"))))

    def test_fix_nothing_free(self):
        cfg = {"port": 8765}
        self.assertEqual(self.fix(cfg, {8765, *portcheck.SPARE}), {"port": [8765, None, None]})
        self.assertEqual(cfg, {"port": 8765})

    @unittest.skipUnless(sys.platform == "win32", "nur Windows")
    def test_call_from_installer(self):
        with tempfile.TemporaryDirectory() as d, socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("0.0.0.0", 0))
            s.listen()
            port, path = s.getsockname()[1], Path(d) / "config.json"
            path.write_text(json.dumps({"port": port, "web": False, "tablet": "Küche"}), encoding="utf-8")
            r = subprocess.run([sys.executable, "-m", "bridge.portcheck", str(path)], cwd=portcheck.ROOT, capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr)
            old, new, _who = json.loads(r.stdout)["port"]
            cfg = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual((old, cfg), (port, {"port": new, "web": False, "tablet": "Küche"}))
            self.assertIn(new, portcheck.SPARE)


if __name__ == "__main__":
    unittest.main()
