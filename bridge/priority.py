"""Prozess-Priorität für Hub und adb-Server: unter Volllast (Spiel, lokales KI-Modell auf allen Kernen) bekam der
Hub mit normaler Priorität sekundenlang keinen Prozessor. Dann blieben Pings unbeantwortet und das Tablet trennte.
"Höher als normal" reicht dafür; der Hub rechnet selbst kaum etwas, nimmt dem Spiel also nichts weg."""
import logging
import os
import sys

log = logging.getLogger("priority")
ABOVE_NORMAL = 0x8000
# Klassen, die mindestens so hoch sind - nie absenken (Nutzer hat z. B. "Hoch" eingestellt)
AT_LEAST = {ABOVE_NORMAL, 0x80, 0x100}   # höher als normal, hoch, Echtzeit


def _k32():
    import ctypes
    from ctypes import wintypes
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    k.OpenProcess.restype = wintypes.HANDLE
    k.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.GetPriorityClass.argtypes = [wintypes.HANDLE]
    k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    return k


def raise_handle(k, h):
    """Priorität eines offenen Prozesses auf "höher als normal" heben, falls niedriger. True = geändert."""
    if k.GetPriorityClass(h) in AT_LEAST:
        return False
    return bool(k.SetPriorityClass(h, ABOVE_NORMAL))


def raise_self():
    """Eigenen Prozess anheben (beim Start des Hubs)."""
    if sys.platform != "win32":
        return False
    try:
        k = _k32()
        if raise_handle(k, k.GetCurrentProcess()):
            log.info("Hub-Priorität: höher als normal (bleibt unter Volllast erreichbar)")
            return True
    except Exception as e:  # noqa: BLE001 - nur eine Verbesserung, der Hub läuft auch ohne
        log.warning("Hub-Priorität nicht änderbar: %s", e)
    return False


def same_exe(a, b):
    """Gleiche Datei? realpath löst Junctions und 8.3-Kurznamen auf (Tools-Ordner kann eine Junction sein)."""
    return bool(a and b) and os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def raise_adb(adb_path, procs=None):
    """Laufenden adb-Server (genau diese adb.exe) anheben - er trägt den USB-Tunnel zum Tablet. Der Server startet
    bei Bedarf neu (mit normaler Priorität), deshalb regelmäßig aufrufen. Gibt die Zahl geänderter Prozesse zurück."""
    if sys.platform != "win32" or not adb_path:
        return 0
    if procs is None:
        import psutil
        procs = psutil.process_iter(["pid", "name", "exe"])
    k = _k32()
    n = 0
    for p in procs:
        info = p.info
        if (info.get("name") or "").lower() != "adb.exe" or not same_exe(info.get("exe"), adb_path):
            continue
        h = k.OpenProcess(0x0200 | 0x1000, False, info["pid"])   # SET_INFORMATION | QUERY_LIMITED_INFORMATION
        if not h:
            continue
        try:
            if raise_handle(k, h):
                n += 1
        finally:
            k.CloseHandle(h)
    if n:
        log.info("adb-Server: Priorität höher als normal (USB-Tunnel zum Tablet)")
    return n
