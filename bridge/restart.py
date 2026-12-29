"""Hub gewollt neu starten: python -m bridge.restart

Der Hub fährt geordnet herunter (lässt gehaltene Tasten los, sichert eine angefangene Notiz) und endet mit EXIT_RESTART.
Der Wächter (supervise.py) startet ihn dann sofort wieder, ohne die Pause nach einem Absturz. Der Weg dahin ist ein
Windows-Ereignis, das nur Programme in derselben Anmeldung erreichen. Ohne Wächter horcht der Hub nicht darauf.
"""
import ctypes
import sys
import threading
import time
from ctypes import wintypes

EXIT_RESTART = 76
NAME = "Local\\TabletDeckRestart"
WAIT_S = 40


def _k32():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.CreateEventW.restype = k32.OpenEventW.restype = wintypes.HANDLE
    k32.CreateEventW.argtypes = [wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR]
    k32.OpenEventW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
    k32.WaitForSingleObject.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k32.SetEvent.argtypes = k32.CloseHandle.argtypes = [wintypes.HANDLE]
    return k32


def listen(asked, name=NAME):
    """Ruft asked() einmal auf (aus einem Hilfs-Thread), sobald jemand den Neustart verlangt."""
    k32 = _k32()
    event = k32.CreateEventW(None, False, False, name)
    if not event:
        raise ctypes.WinError(ctypes.get_last_error())

    def wait():
        got = k32.WaitForSingleObject(event, 0xFFFFFFFF)
        k32.CloseHandle(event)
        if got == 0:
            asked()
    threading.Thread(target=wait, name="restart", daemon=True).start()


def _open(k32, name):
    return k32.OpenEventW(0x0002, False, name)       # EVENT_MODIFY_STATE


def ask(name=NAME):
    """Neustart verlangen -> hat ein Hub darauf gehorcht?"""
    k32 = _k32()
    event = _open(k32, name)
    if not event:
        return False
    try:
        return bool(k32.SetEvent(event))
    finally:
        k32.CloseHandle(event)


def swapped(name=NAME, timeout=WAIT_S):
    """Wartet auf den Wechsel: Der alte Hub gibt das Ereignis sofort frei, der neue legt es wieder an. (Der Port ist nur
    wenige Zehntelsekunden zu, das übersieht man leicht.) -> None, wenn der neue horcht, sonst, woran es hängt"""
    k32, end, gone = _k32(), time.monotonic() + timeout, False
    while time.monotonic() < end:
        event = _open(k32, name)
        if event:
            k32.CloseHandle(event)
            if gone:
                return None
        else:
            gone = True
        time.sleep(0.01)
    return "Der Hub kommt nicht wieder, siehe bridge.log und supervise.log" if gone else "Der alte Hub reagiert nicht, siehe bridge.log"


def main():
    from .supervise import bridge_answers
    start = time.monotonic()
    if not ask():
        sys.exit("Kein Hub unter dem Wächter gefunden. Geplante Aufgabe „Tablet Deck Bridge“ starten.")
    if trouble := swapped():
        sys.exit(trouble)
    while not bridge_answers():                      # horcht schon, nimmt aber noch keine Verbindungen an
        if time.monotonic() - start > WAIT_S:
            sys.exit("Der neue Hub antwortet nicht, siehe bridge.log")
        time.sleep(0.1)
    print(f"Hub läuft wieder nach {time.monotonic() - start:.1f} s")


if __name__ == "__main__":
    main()
