"""Wächter für den asyncio-Loop: hängt der Loop länger als eine Schwelle (ein blockierender Aufruf), wird die
Stelle ins Log geschrieben. Ein hängender Loop beantwortet keine Pings - das Tablet verliert dann die Verbindung."""
import asyncio
import logging
import sys
import threading
import time
import traceback

log = logging.getLogger("loopwatch")


def stack_of(thread_id, limit=6):
    """Letzte Zeilen des Aufrufstapels eines Threads als kurzer Text (innerste Zeile zuletzt)."""
    frame = sys._current_frames().get(thread_id)
    if frame is None:
        return "?"
    lines = traceback.format_stack(frame, limit=limit)
    return " | ".join(l.strip().replace("\n", " ") for l in lines)


async def watch_loop(threshold=1.0, tick=0.25, detail_every=60.0, clock=time.monotonic):
    """Im Loop starten: ein Hilfs-Thread prüft, ob der Loop regelmäßig weiterläuft. Je Hänger eine Logzeile mit
    der blockierenden Stelle, beim Ende die Dauer."""
    beat = [clock()]
    loop_thread = threading.get_ident()
    stop = threading.Event()   # Task beendet: Hilfs-Thread mit beenden (sonst meldet er einen falschen Hänger)

    def watcher():
        stuck_since, detail_at = None, -1e9
        while not stop.wait(tick):
            now = clock()
            lag = now - beat[0]
            if lag > threshold and stuck_since is None:
                stuck_since = beat[0]
                if now - detail_at >= detail_every:   # Stapel höchstens einmal je Minute, sonst nur die Dauer
                    detail_at = now
                    log.warning("Hub-Loop hängt seit %.1f s: %s", lag, stack_of(loop_thread))
                    for t in threading.enumerate():
                        if t.ident not in (loop_thread, threading.get_ident()):
                            log.warning("  Thread %s: %s", t.name, stack_of(t.ident, limit=3))
                else:
                    log.warning("Hub-Loop hängt seit %.1f s", lag)
            elif lag <= threshold and stuck_since is not None:
                log.warning("Hub-Loop hing ca. %.1f s", beat[0] - stuck_since)
                stuck_since = None

    threading.Thread(target=watcher, name="loopwatch", daemon=True).start()
    try:
        while True:
            beat[0] = clock()
            await asyncio.sleep(tick)
    finally:
        stop.set()
