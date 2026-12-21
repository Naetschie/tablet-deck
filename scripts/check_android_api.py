"""Prüft den kompilierten Launcher auf Android-Aufrufe, die neuer sind als minSdkVersion.

Aufruf: python scripts/check_android_api.py     (nach python android/build.py)
Vergleicht jeden Verweis im Bytecode mit api-versions.xml aus dem SDK. Aufrufe, die im Quelltext hinter einer
SDK_INT-Abfrage stehen, sind in GUARDED eingetragen; alles andere ist ein Absturz auf alten Geräten.
Nicht erkannt: Konstanten (javac setzt die Zahl ein), Manifest-Attribute, geändertes Verhalten, und ob die Abfrage
zu einem GUARDED-Eintrag im Quelltext noch steht.
"""
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
API_XML = ROOT / "tools/android-sdk/platforms/android-36/data/api-versions.xml"
CLASSES = ROOT / "android/build/classes"
MANIFEST = ROOT / "android/AndroidManifest.xml"
ANDROID = "{http://schemas.android.com/apk/res/android}"

# (Klasse, Methode im Launcher): hier fragt der Quelltext SDK_INT ab
GUARDED = {
    ("HomeActivity", "onCreate", "setShowWhenLocked"),
    ("HomeActivity", "onCreate", "layoutInDisplayCutoutMode"),
    ("HomeActivity", "checkCtl", "getWebViewRenderProcess"),
    ("HomeActivity", "checkCtl", "terminate"),
    ("HomeActivity", "hideSystemBars", "getInsetsController"),
    ("HomeActivity", "hideSystemBars", "systemBars"),
    ("HomeActivity", "hideSystemBars", "hide"),
    ("HomeActivity", "hideSystemBars", "setSystemBarsBehavior"),
    ("HubTrust", "certOf", "getX509Certificate"),
    ("OverlayService", "onCreate", "startForeground"),
}


UNKNOWN = set()   # android-Verweise, die api-versions.xml nicht kennt


def min_sdk():
    return int(ET.parse(MANIFEST).getroot().find("uses-sdk").get(ANDROID + "minSdkVersion"))


def load_api():
    api = {}
    for c in ET.parse(API_XML).getroot().iter("class"):
        since = int(c.get("since", "1").split(".")[0])
        api[c.get("name")] = (since, [e.get("name") for e in c if e.tag in ("extends", "implements")],
                              {e.get("name"): int(e.get("since", str(since)).split(".")[0])
                               for e in c if e.tag in ("method", "field")})
    return api


def since(api, cls, member):
    """Kleinste API-Stufe, ab der member in cls oder einer Oberklasse da ist; None = unbekannt."""
    if cls not in api:
        return None
    own, parents, members = api[cls]
    found = [max(own, members[member])] if member in members else []
    found += [v for v in (since(api, p, member) for p in parents) if v is not None]
    return min(found) if found else None


def check():
    """Liste (Klasse, Methode, Aufruf, API-Stufe) aller ungeschützten Verweise über minSdkVersion."""
    api, limit = load_api(), min_sdk()
    javap = next((ROOT / "tools/jdk").glob("jdk-17*")) / "bin/javap.exe"
    files = sorted(CLASSES.rglob("*.class"))
    out = subprocess.run([str(javap), "-c", "-p", "-v", *map(str, files)], capture_output=True, text=True,
                         errors="replace", check=True).stdout
    supers = {}
    for m in re.finditer(r"^(?:[\w ]*?)\b(?:class|interface) ([\w.$]+)([^{\n]*)", out, re.M):
        supers[m[1].replace(".", "/")] = [p.replace(".", "/") for p in re.findall(r"[\w.$]+", m[2])
                                          if p not in ("extends", "implements")]

    def resolve(cls, member):
        if cls in supers:   # Klasse des Launchers: Aufruf kann geerbt sein
            found = [v for v in (resolve(p, member) for p in supers[cls]) if v is not None]
            return min(found) if found else None
        return since(api, cls, member)

    hits, cls, method = set(), "", ""
    for line in out.splitlines():
        m = re.match(r"(?:[\w ]*?)\b(?:class|interface) ([\w.$]+)", line)
        if m:
            cls = m[1].replace(".", "/")
            continue
        m = re.match(r"  \S.*?([\w$.]+)\(.*;$", line)
        if m:
            method = m[1]
            continue
        m = re.search(r"// (?:InterfaceMethod|Method|Field|class) (\S+)", line)
        handle = re.search(r"REF_\w+ (\S+:\(\S+)", line)   # Methodenreferenz (Foo::bar)
        if handle:
            m = handle
        if not m:
            continue
        kind = "Method" if handle else line.split("// ")[1].split()[0]
        ref = m[1].replace('"<init>"', "<init>").replace('"', "")
        if kind == "class":
            level, name = api.get(ref, (0,))[0], ref
        else:
            head, desc = ref.split(":", 1)
            owner, name = head.rsplit(".", 1) if "." in head else (cls, head)
            level = resolve(owner, name if kind == "Field" else name + desc)
            if level is None and owner.startswith("android/"):
                UNKNOWN.add(f"{owner}.{name}")
        short = cls.rsplit("/", 1)[-1]
        if level and level > limit and (short, method, name) not in GUARDED:
            hits.add((short, method, name, level))
    return sorted(hits)


if __name__ == "__main__":
    if not API_XML.exists() or not CLASSES.exists():
        sys.exit("Android-SDK oder android/build/classes fehlt (erst python android/build.py)")
    src = max(p.stat().st_mtime for p in [MANIFEST, *(ROOT / "android/src").rglob("*.java")])
    if min((p.stat().st_mtime for p in CLASSES.rglob("*.class")), default=0) < src:
        sys.exit("android/build/classes ist älter als der Quelltext - erst python android/build.py")
    bad = check()
    for u in sorted(UNKNOWN):
        print(f"Warnung: {u} steht nicht in api-versions.xml, bitte von Hand prüfen")
    for c, m, n, v in bad:
        print(f"{c}.{m}: {n} gibt es erst ab API {v} (minSdkVersion {min_sdk()})")
    sys.exit(1 if bad else print(f"OK: keine ungeschützten Aufrufe über API {min_sdk()}"))
