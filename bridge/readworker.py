"""Eigener Prozess für bridge/reader.py: liest Bilder mit RapidOCR (tools/reader). Läuft ohne den Rest des Hubs.

Je Auftrag eine Zeile JSON mit Pfaden auf stdin, je Bild eine Zeile JSON auf stdout: [[Text, x, y, Breite, Höhe, Sicherheit], ...] in Pixeln oder null."""
import json
import logging
import sys
from pathlib import Path

LIB = Path(__file__).resolve().parent.parent / "tools" / "reader"
THREADS = 4                     # daneben läuft ein Spiel


def main():
    out, sys.stdout = sys.stdout, sys.stderr                 # was die Bibliothek ausgibt, gehört nicht zu den Antworten
    sys.path.insert(0, str(LIB))
    import numpy as np
    from PIL import Image
    from rapidocr import RapidOCR
    logging.disable(logging.CRITICAL)
    engine = RapidOCR(params={"Global.use_cls": False, "Global.log_level": "critical", "EngineConfig.onnxruntime.intra_op_num_threads": THREADS})
    for order in sys.stdin:
        for path in json.loads(order):
            try:
                with Image.open(path) as im:
                    found = engine(np.asarray(im.convert("RGB"))[:, :, ::-1])
                rows = []
                for corners, text, sure in zip(found.boxes if found.boxes is not None else [], found.txts or [], found.scores or []):
                    (x, y), (r, b) = corners.min(axis=0).tolist(), corners.max(axis=0).tolist()
                    rows.append([text, x, y, r - x, b - y, float(sure)])
            except Exception:  # noqa: BLE001 - ein unlesbares Bild hält die übrigen nicht auf
                rows = None
            out.write(json.dumps(rows) + "\n")
            out.flush()


if __name__ == "__main__":
    main()
