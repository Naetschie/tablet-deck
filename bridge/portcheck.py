"""Belegte Ports: Ursache fürs Log, und für install.ps1 auf freie ausweichen.

Windows verweigert den Port mit 10013, wenn ein anderes Programm ihn exklusiv auf allen Adressen belegt oder Windows ihn in einem
reservierten Bereich hält (Hyper-V, WSL, Docker). Sonst meldet es 10048, auch wenn dort schon der eigene Hub läuft.

Aufruf aus install.ps1:  python -m bridge.portcheck [config.json]
Trägt für Hub und Web-Proxy freie Ports in config.json ein, wenn die eingestellten nicht gehen. Am Tablet bleiben es 8765 und 8766,
der Hub leitet sie um (forwards). Was der laufende Hub selbst belegt, ist in Ordnung. Der WLAN-Port wird nur gemeldet: An ihm hängen Regeln der Firewall am PC und am Tablet.
Ausgabe (JSON): {"port": [alt, neu, Programm], "proxy": [alt, neu, Programm], "wlan": [Port, Programm]}, nur was nicht ging.
"""
import json
import os
import re
import socket
import subprocess
import sys
from pathlib import Path

DENIED, IN_USE = 10013, 10048
NO_WINDOW = 0x08000000
ROOT = Path(__file__).resolve().parent.parent
TABLET_HUB, TABLET_PROXY = 8765, 8766       # fest in der Launcher-App (HomeActivity.HUB_PORT, HubLink.USB_PROXY)
OWN = set(range(8765, 8770))                # docs/architecture.md, Ports
SPARE = [*range(8770, 8800), *range(18765, 18800), *range(28765, 28800)]    # reservierte Bereiche sind oft 100 breit


def forwards(port, proxy_port, extra=()):
    """adb reverse: [(Port am Tablet, Port am PC)]. proxy_port 0: kein Web-Proxy; extra: am Tablet und am PC gleich"""
    fixed = {TABLET_HUB: port, **({TABLET_PROXY: proxy_port} if proxy_port else {})}
    return [*fixed.items(), *((p, p) for p in extra if p not in fixed)]


def denied(e):
    """Hat Windows den Zugriff auf den Port verweigert? asyncio reicht den Windows-Fehler nur als __context__ weiter."""
    return DENIED in _codes(e)


def blocked(e):
    """Verweigert oder schon belegt?"""
    return bool({DENIED, IN_USE} & {*_codes(e), e.errno})


def _codes(e):
    return getattr(e, "winerror", None), getattr(e.__context__, "winerror", None)


def parse_ranges(text):
    """Ausgabe von netsh (in jeder Sprache) -> [(von, bis)]"""
    return [(int(a), int(b)) for a, b in re.findall(r"^\s*(\d+)\s+(\d+)\s*\*?\s*$", text, re.M)]


def reserved(port):
    """Von Windows reservierter Bereich um den Port oder None"""
    try:
        out = subprocess.run(["netsh", "int", "ipv4", "show", "excludedportrange", "protocol=tcp"],
                             capture_output=True, timeout=10, creationflags=NO_WINDOW).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return next((r for r in parse_ranges(out.decode("ascii", "replace")) if r[0] <= port <= r[1]), None)


def _listeners(port):
    """Prozesse, die auf dem Port lauschen, gleich auf welcher Adresse: [(Name, PID, Befehlszeile)]"""
    try:
        import psutil
        pids = {c.pid for c in psutil.net_connections("tcp") if c.status == psutil.CONN_LISTEN and c.laddr.port == port and c.pid}
    except Exception:  # noqa: BLE001 - nicht lesbar: wie ein fremdes Programm ohne Namen
        return []
    out = []
    for pid in sorted(pids):
        try:
            p = psutil.Process(pid)
            name = p.name()
        except psutil.Error:         # gerade beendet
            continue
        try:
            cmd = p.cmdline()
        except psutil.Error:         # Programm eines anderen Benutzers
            cmd = []
        out.append((name, pid, cmd))
    return out


def _hub(cmd):
    return ("-m", "bridge") in zip(cmd, cmd[1:])


def owner(port):
    """Programm, das auf dem Port lauscht, oder None. Ein fremdes geht vor, falls der Hub auf einer anderen Adresse auch dort lauscht"""
    found = sorted(_listeners(port), key=lambda p: _hub(p[2]))
    return f"{found[0][0]} (PID {found[0][1]})" if found else None


def ours(port):
    """Lauscht dort (auch) der Hub selbst (python -m bridge)?"""
    return any(_hub(cmd) for _name, _pid, cmd in _listeners(port))


def reason(port, movable=True):
    """Warum der Port gesperrt ist, als Satz fürs Log. movable: install.ps1 kann auf einen anderen ausweichen"""
    r = reserved(port)
    if r:
        why = f"Windows hat die Ports {r[0]}-{r[1]} reserviert (meist Hyper-V, WSL oder Docker)"
    else:
        who = owner(port)
        why = f"{who} belegt ihn" if who else "vermutlich belegt ihn ein anderes Programm"
    cure = "einrichten.bat erneut starten, es nimmt dann einen freien Port" if movable else "docs/install.md, Fehlerbehebung"
    return f"Port {port} ist gesperrt: {why}. Abhilfe: {cure}"


def usable(port, host="127.0.0.1", alone=False):
    """Kann der Hub hier lauschen? alone: Es darf auch auf keiner anderen Adresse schon jemand lauschen."""
    with socket.socket() as s:
        try:
            if alone:
                s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
            s.bind(("0.0.0.0" if alone else host, port))
            return True
        except (OSError, OverflowError):
            return False


def spare(taken):
    """Freier Port, der auch zu keinem anderen Dienst von Tablet Deck gehört, oder None"""
    return next((p for p in SPARE if p not in taken and usable(p, alone=True)), None)


def tile_ports(root=ROOT):
    """Ports eigener Kacheln: Der Dienst dazu läuft vielleicht gerade nicht"""
    try:
        return {t.get("port") for t in json.loads((root / "launcher.json").read_text(encoding="utf-8"))["tiles"]}
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return set()


def fix(cfg, taken=()):
    """Ports in cfg ersetzen, die nicht gehen -> Meldung (siehe oben)"""
    port, proxy = int(cfg.get("port", 8765)), int(cfg.get("web_proxy_port", 8766))
    wlan = cfg.get("wlan") or {}
    wlan_port = int(wlan.get("port", 8767))
    taken = OWN | set(taken) | {port, proxy, wlan_port, cfg.get("sensors_port"), (cfg.get("headtracking") or {}).get("port")}
    out = {}
    if not usable(port) and not ours(port):
        new = spare(taken)
        out["port"] = [port, new, owner(port)]
        if new:
            cfg["port"] = new
            taken.add(new)
    # auch von Hand auf denselben Port gestellt: Der Hub startet dann, der Web-Proxy nicht
    if cfg.get("web", True) and (proxy == cfg.get("port", 8765) or not usable(proxy) and not ours(proxy)):
        new = spare(taken)
        out["proxy"] = [proxy, new, owner(proxy)]
        if new:
            cfg["web_proxy_port"] = new
    if wlan.get("enabled") and not usable(wlan_port, "0.0.0.0") and not ours(wlan_port):
        out["wlan"] = [wlan_port, owner(wlan_port)]
    return out


def main():
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "config.json"
    cfg = json.loads(path.read_text(encoding="utf-8"))
    old = json.dumps(cfg)
    out = fix(cfg, tile_ports())
    if json.dumps(cfg) != old:
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        os.replace(tmp, path)
    print(json.dumps(out))                   # nur ASCII: PowerShell liest die Ausgabe


if __name__ == "__main__":
    main()
