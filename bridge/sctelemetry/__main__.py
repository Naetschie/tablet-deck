"""Prüfwerkzeug: Verbindung zur Star-Citizen-Telemetrie testen (Spiel muss laufen, Game Telemetry = Yes).

    python -m bridge.sctelemetry              # Status und Zustand jede Sekunde (Strg+C beendet)
    python -m bridge.sctelemetry --actions    # vom Spiel erlaubte Aktionen auflisten

Die Passphrase wird nie ausgegeben, nur woher sie stammt.
"""
import argparse
import asyncio
import json
import logging

from .client import SCTelemetry, find_roots, passphrases


class _Print:
    """Stellt sich als Abonnent an und gibt jede Nachricht gekürzt aus (höchstens eine je Sekunde)."""

    def __init__(self):
        self.last, self.status = 0.0, None

    async def send(self, data):
        loop = asyncio.get_running_loop()
        m = json.loads(data)
        if loop.time() - self.last < 1.0 and m["status"] == self.status:   # Statuswechsel immer zeigen
            return
        self.last, self.status = loop.time(), m["status"]
        if m["v"].get("me.name"):       # Ausgabe landet leicht in einem Issue: Spielername nicht zeigen
            m["v"]["me.name"] = "***"
        print(f"[{m['status']}] {len(m['v'])} Werte", json.dumps(m["v"], ensure_ascii=False)[:600],
              "Ereignisse: " + ",".join(m["ev"]) if m.get("ev") else "")


async def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--actions", action="store_true", help="erlaubte Aktionen auflisten")
    args = ap.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    roots = find_roots()
    print("Kanalordner:", ", ".join(roots), "| Passphrasen gefunden:", len(passphrases(roots)))
    tm = SCTelemetry()
    if args.actions:
        for name, cat, hold in sorted(await tm.list_actions(), key=lambda a: (a[1], a[0])):
            print(f"{cat:28} {name}{'  (halten)' if hold else ''}")
        return
    tm.set_game("star-citizen")
    tm.subscribe(_Print())
    await tm.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        pass
