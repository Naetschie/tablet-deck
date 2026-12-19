"""Erzeugt bridge/sctelemetry/api_pb2.py und types_pb2.py aus den Protos der Star-Citizen-Telemetrie.

Die .proto-Dateien unter bridge/sctelemetry/proto/ sind unveränderte Kopien aus dem offiziellen Star Citizen SDK
(github.com/cig-oss/starcitizen-sdk, crates/sc-telemetry-proto/proto). Nach einem neuen SDK die beiden Dateien
ersetzen und dieses Skript ausführen:

    python -m pip install grpcio-tools     (nur zum Erzeugen nötig, nicht für den Hub)
    python scripts/gen_sc_proto.py

Einzige Änderung am erzeugten Code: der Import von types_pb2 wird relativ (Paket bridge.sctelemetry statt
des Proto-Pakets sc.game.telemetry.v1), damit kein zusätzlicher Suchpfad nötig ist.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "bridge" / "sctelemetry"
PROTO = PKG / "proto"
FILES = ("sc/game/telemetry/v1/types.proto", "sc/game/telemetry/v1/api.proto")
HEADER = ("# Erzeugt von scripts/gen_sc_proto.py aus bridge/sctelemetry/proto (Star Citizen SDK,\n"
          "# Star Citizen Developer Terms, siehe proto/LICENSE). Nicht von Hand ändern.\n"
          "# Geändert gegenüber protoc: diese Kopfzeilen, Import von types_pb2 relativ.\n")


def main():
    try:
        from grpc_tools import protoc
    except ImportError:
        sys.exit("grpcio-tools fehlt: python -m pip install grpcio-tools")
    out = PKG / "_gen"
    out.mkdir(exist_ok=True)
    rc = protoc.main(["protoc", f"-I{PROTO}", f"--python_out={out}", *(str(PROTO / f) for f in FILES)])
    if rc:
        sys.exit(f"protoc fehlgeschlagen ({rc})")
    for name in ("types_pb2.py", "api_pb2.py"):
        src = out / "sc" / "game" / "telemetry" / "v1" / name
        text = src.read_text(encoding="utf-8")
        text = re.sub(r"^from sc\.game\.telemetry\.v1 import types_pb2 as (\w+)$",
                      r"from . import types_pb2 as \1", text, flags=re.M)
        if "from sc." in text:
            sys.exit(f"{name}: unerwarteter absoluter Import, Skript anpassen")
        (PKG / name).write_text(HEADER + text, encoding="utf-8", newline="\n")
        print("geschrieben:", (PKG / name).relative_to(ROOT))
    for p in sorted(out.rglob("*"), reverse=True):
        p.unlink() if p.is_file() else p.rmdir()
    out.rmdir()


if __name__ == "__main__":
    main()
