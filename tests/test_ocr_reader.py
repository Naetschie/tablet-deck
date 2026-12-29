"""Die Texterkennung läuft weiter (bridge/ocr.py Reader): derselbe Prozess für das nächste Bild, und kein hängender bleibt übrig."""
import os
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from bridge import ocr  # noqa: E402

# Statt ocr.ps1: antwortet je Bild mit seiner Prozessnummer und dem Dateinamen
FAKE = """
import json, os, sys, time
for order in sys.stdin:
    for a in json.loads(order):
        if a.startswith("lang:"):
            lang = a[5:]
        elif a.endswith("haengt"):
            time.sleep(60)
        elif a.endswith("ende"):
            sys.exit(1)
        else:
            words = [[t, 0, 0, 0.1, 0.1] for t in (str(os.getpid()), os.path.basename(a), "in:" + lang)]
            print(json.dumps({"lines": None if a.endswith("kaputt") else [{"t": "", "words": words}]}), flush=True)
"""


class Readers(unittest.TestCase):
    def setUp(self):
        ocr.close()
        p = mock.patch.object(ocr, "COMMAND", [sys.executable, "-c", FAKE])
        p.start()
        self.addCleanup(p.stop)
        self.addCleanup(ocr.close)

    def ask(self, *names, langs=None):
        """-> je Bild [Prozessnummer, Dateiname, Sprache]"""
        return [z and z[0]["t"].split() for z in ocr.run(list(names), langs or [None] * len(names), 10)]

    def test_next_picture_uses_the_same_process(self):
        a, b = self.ask("ä.png", "b.png", langs=["en", None])
        c, = self.ask("c.png")
        self.assertEqual((a[1:], b[1:], c[1:]), (["ä.png", "in:en"], ["b.png", "in:"], ["c.png", "in:"]))
        self.assertEqual({a[0], b[0], c[0]}, {a[0]})
        self.assertEqual(self.ask(), [])

    def test_hanging_process_is_ended(self):
        self.ask("a")
        reader, start = ocr.waiting[0], time.monotonic()
        with self.assertRaises(ocr.Failed):
            ocr.run(["haengt"], [None], 0.5)
        self.assertLess(time.monotonic() - start, 5)
        self.assertIsNotNone(reader.p.poll())
        self.assertEqual(ocr.waiting, [])
        self.assertEqual(self.ask("b")[0][1], "b")                      # danach geht es weiter

    def test_after_trouble_a_new_process_reads(self):
        first = self.ask("a")[0][0]
        with self.assertRaises(ocr.Failed):
            self.ask("ende")
        second = self.ask("a")[0][0]
        self.assertEqual(self.ask("a", "kaputt")[1], None)
        third = self.ask("a")[0][0]
        ocr.waiting[0].p.kill()                                          # von außen beendet, während er wartet
        ocr.waiting[0].p.wait()
        self.assertEqual(len({first, second, third, self.ask("a")[0][0]}), 4)

    def test_answer_in_the_last_moment(self):
        """Die Zeit läuft ab, wenn die Antwort gerade da ist: Der beendete Prozess darf nicht auf das nächste Bild warten."""
        class Late(threading.Timer):
            def cancel(self):
                self.function()
                super().cancel()
        with mock.patch.object(ocr.threading, "Timer", Late), self.assertRaises(ocr.Failed):
            ocr.run(["a"], [None], 10)
        self.assertEqual(ocr.waiting, [])

    def test_ends_without_work(self):
        with mock.patch.object(ocr, "IDLE", 0.2):
            self.ask("a")
            reader = ocr.waiting[0]
            reader.p.wait(5)
        self.assertEqual(ocr.waiting, [])

    def test_side_by_side_only_some_stay(self):
        gate, got, made = threading.Barrier(4), [], []

        class Seen(ocr.Reader):
            def __init__(self):
                super().__init__()
                made.append(self)

        def one(i):
            gate.wait()
            got.append(self.ask(*[f"{i}-{n}" for n in range(20)]))
        threads = [threading.Thread(target=one, args=(i,)) for i in range(4)]
        with mock.patch.object(ocr, "Reader", Seen):
            for t in threads:
                t.start()
            for t in threads:
                t.join()
        self.assertEqual(sorted([z[1] for z in part] for part in got), [[f"{i}-{n}" for n in range(20)] for i in range(4)])
        self.assertLessEqual(len(ocr.waiting), ocr.KEEP)
        self.assertEqual([r for r in made if r not in ocr.waiting and r.p.poll() is None], [])       # die übrigen sind beendet


@unittest.skipUnless(os.name == "nt", "nur Windows")
class Windows(unittest.TestCase):
    def test_real_script(self):
        """Das echte Skript: zweites Bild im selben Prozess, Umlaute im Pfad, Fehler bei nur einem Bild."""
        from PIL import Image, ImageDraw, ImageFont
        ocr.close()
        self.addCleanup(ocr.close)
        with tempfile.TemporaryDirectory() as t:
            p, im = Path(t) / "Prüfung ö.png", Image.new("RGB", (700, 120), "white")
            ImageDraw.Draw(im).text((20, 30), "Hello World 42", fill="black", font=ImageFont.load_default(48))
            im.save(p)
            try:
                first = ocr.run([p], [None], 30)
            except ocr.Unavailable as e:
                self.skipTest(str(e))
            reader = ocr.waiting[0]
            self.assertEqual(ocr.run([p], [None], 30), first)
            self.assertIs(ocr.waiting[0], reader)
            self.assertEqual(first[0][0]["t"], "Hello World 42")
            self.assertEqual(ocr.run([Path(t) / "fehlt.png", p], [None, None], 30), [None, first[0]])


if __name__ == "__main__":
    unittest.main()
