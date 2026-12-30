"""Gründliches Lesen (bridge/reader.py): Antwort des Prozesses in Zeilen verwandeln, Windows als Ersatz."""
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bridge import ocr, reader  # noqa: E402

# Statt readworker.py: antwortet je Bild mit seiner Prozessnummer
FAKE = """
import json, os, sys
for order in sys.stdin:
    for a in json.loads(order):
        if a.endswith("ende.png"):
            sys.exit(1)
        print("null" if a.endswith("kaputt.png") else json.dumps([[str(os.getpid()), 10, 10, 60, 30, 0.9]]), flush=True)
"""


class Read(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        for p in (mock.patch.object(reader, "COMMAND", [sys.executable, "-c", FAKE]), mock.patch.object(reader, "installed", lambda: True),
                  mock.patch.object(ocr, "read_text", lambda paths: ["Windows"] * len(paths))):
            p.start()
            self.addCleanup(p.stop)
        self.addCleanup(reader.close)

    def picture(self, name="a.png"):
        im = Image.new("RGB", (200, 100), "black")
        for x in (20, 36, 56):                   # drei Striche als Buchstaben
            ImageDraw.Draw(im).rectangle((x, 20, x + 3, 31), "white")
        im.save(self.dir / name)
        return self.dir / name

    def test_one_process_for_all_pictures(self):
        a, broken = reader.read_text([self.picture(), self.picture("kaputt.png")])
        b, = reader.read_text([self.picture()])
        self.assertIsNone(broken)
        self.assertEqual(a[0]["t"], b[0]["t"])
        self.assertEqual(reader.read_text([]), [])

    def test_windows_reads_when_it_fails_or_is_missing(self):
        with self.assertLogs("merken", "WARNING"):
            before = reader.weak
            self.assertEqual(reader.read_text([self.picture("ende.png")]), ["Windows"])
            self.assertEqual(reader.weak, before + 1)                               # das Tablet sagt es
        self.assertNotEqual(reader.read_text([self.picture()]), ["Windows"])        # danach mit einem neuen Prozess
        with mock.patch.object(reader, "installed", lambda: False):
            self.assertEqual(reader.read_text(["x.png"]), ["Windows"])

    def test_end_of_the_hub_does_not_wait_for_a_picture(self):
        with mock.patch.object(reader, "COMMAND", [sys.executable, "-c", "import time; time.sleep(30)"]):
            got, t = [], threading.Thread(target=lambda: got.append(reader.read_text([self.picture()])))
            t.start()
            while not reader.busy:
                time.sleep(0.01)
            start = time.monotonic()
            late = threading.Thread(target=lambda: got.append(reader.read_text([self.picture()])))
            late.start()                                     # wartet auf denselben Prozess
            self.addCleanup(setattr, reader, "over", False)
            reader.stop()
            t.join(5), late.join(5)
        self.assertEqual((got, reader.worker, reader.busy), ([[None], [None]], None, None))
        self.assertLess(time.monotonic() - start, 3)

    def test_box_shrinks_to_the_letters(self):
        z, = reader.lines(self.picture(), [["Quest", 10, 10, 70, 32, 0.9]])
        self.assertEqual([round(z[k] * n) for k, n in (("x", 200), ("y", 100), ("w", 200), ("h", 100))], [20, 20, 40, 12])
        self.assertGreater(z["ink"], 200)

    def test_symbols_are_no_text(self):
        rows = [["恭", 10, 10, 70, 32, 0.9], ["R", 10, 10, 70, 32, 0.4], ["食 Gehe", 10, 10, 70, 32, 0.9]]
        self.assertEqual([z["t"] for z in reader.lines(self.picture(), rows)], ["Gehe"])

    def test_small_capitals(self):
        for a, b in (("BrOTHERS IN ArMS", "BROTHERS IN ARMS"), ("A WORLD To WIN", "A WORLD TO WIN"), ("Der Turm", "Der Turm"), ("GPU", "GPU"),
                     ("800 XP", "800 XP"), ("STRAßE", "STRAßE"), ("Go to NPC", "Go to NPC")):
            self.assertEqual(reader.capitals(a), b)


if __name__ == "__main__":
    unittest.main()
