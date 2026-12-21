"""Farbschemas fürs Tablet: Fläche x Akzent, beides feste Auswahl (kein freier Farbwähler).

Warnung, Gefahr und OK (Orange, Rot, Grün) gehören nicht dazu: gesicherte Tasten und Zustände sehen in jedem Schema
gleich aus. Deshalb gibt es auch keinen Akzent in deren Nähe (Bernstein, Grün, Rot). Jede Kombination wird in
tests/test_themes.py auf Kontrast geprüft. "standard" + "blau" entspricht web/lib/tokens.css.

Gespeichert pro Gerät in devices.json ("theme": {"surface": "schwarz", "accent": "violett"}), Vorgabe für alle in
config.json ("tablet_theme"). Die Seiten bekommen /lib/theme.css (nur mit Gerätekennung, der Editor am PC bleibt beim
Standard), der Launcher die Farben über /ctl.
"""
import logging
import re

log = logging.getLogger("bridge")
_warned = set()

SURFACES = {
    "standard": ("Standard", {"bg": "#0E1114", "s1": "#161A1F", "s2": "#1E242B", "s3": "#28313B", "line": "#2B343E",
                              "tx": "#E8ECF0", "dim": "#9AA6B2"}),
    "schwarz": ("Schwarz", {"bg": "#000000", "s1": "#0A0C0F", "s2": "#14181D", "s3": "#20272F", "line": "#262E37",
                            "tx": "#E8ECF0", "dim": "#9AA6B2"}),
    "kontrast": ("Hoher Kontrast", {"bg": "#000000", "s1": "#0A0C0F", "s2": "#14181D", "s3": "#20272F",
                                    "line": "#566473", "tx": "#FFFFFF", "dim": "#C9D2DB"}),
    # Blaugrün getönt wie eine Anzeige im Cockpit, gedacht mit Akzent Cyan
    "hud": ("HUD", {"bg": "#070D12", "s1": "#0C161E", "s2": "#112029", "s3": "#183038", "line": "#1E3A44",
                    "tx": "#DDF3F6", "dim": "#86A9B1"}),
}
ACCENTS = {
    "blau": ("Blau", "#4FB3FF"),
    "cyan": ("Cyan", "#2FD3D8"),
    "violett": ("Violett", "#A99BFF"),
    "pink": ("Pink", "#F28BCB"),
    "weiss": ("Weiß", "#D5DCE3"),
}
AC_TEXT = "#04121D"   # Text auf dem Akzent
DEFAULT = {"surface": "standard", "accent": "blau"}

# Star Citizen: Hersteller-Look für das SC-Panel (Kürzel = Anfang des internen Schiffsnamens aus der Telemetrie,
# z. B. "DRAK_Cutlass_Black" -> DRAK). Eigene Farben, angelehnt an den Stil der Hersteller - keine Logos oder
# Artwork von CIG. Der Charakter steckt in den Flächen; der Akzent bleibt fern von Grün/Bernstein/Rot, weil diese
# Farben Zustände bedeuten (OK, Warnung, Gefahr). Geprüft in tests/test_themes.py wie die übrigen Schemas.
MAKERS = {
    "RSI": ("Roberts Space Industries", {"bg": "#0C1015", "s1": "#141A22", "s2": "#1C242E", "s3": "#26303C",
                                          "line": "#2E3947", "tx": "#EAF0F6", "dim": "#9DAAB8"}, "#8CCBFF"),
    "DRAK": ("Drake Interplanetary", {"bg": "#0F110C", "s1": "#171A12", "s2": "#20241A", "s3": "#2A2F22",
                                       "line": "#353B2B", "tx": "#ECEADF", "dim": "#A7A895"}, "#D9CFAE"),
    "AEGS": ("Aegis Dynamics", {"bg": "#0A0E16", "s1": "#111827", "s2": "#182133", "s3": "#212C41",
                                "line": "#2A3750", "tx": "#E6ECF5", "dim": "#98A6BC"}, "#9DB8E8"),
    "ANVL": ("Anvil Aerospace", {"bg": "#0E0F10", "s1": "#16181A", "s2": "#1F2225", "s3": "#292D31",
                                 "line": "#33383D", "tx": "#E9EBED", "dim": "#A2A8AE"}, "#B9C7D4"),
    "ORIG": ("Origin Jumpworks", {"bg": "#12100E", "s1": "#1A1714", "s2": "#23201C", "s3": "#2E2A25",
                                  "line": "#3A352F", "tx": "#F2EEE8", "dim": "#ADA59A"}, "#E8DFF0"),
    "CRUS": ("Crusader Industries", {"bg": "#0C1116", "s1": "#131B22", "s2": "#1A242D", "s3": "#232F3A",
                                     "line": "#2C3A47", "tx": "#E8F0F6", "dim": "#9BABB9"}, "#6EC6FF"),
    "MISC": ("MISC", {"bg": "#0B1112", "s1": "#121A1C", "s2": "#192326", "s3": "#222E32",
                      "line": "#2B3A3E", "tx": "#E6EFF0", "dim": "#98AAAD"}, "#4FD1D9"),
}


def valid(t):
    return (isinstance(t, dict) and set(t) == {"surface", "accent"}
            and isinstance(t["surface"], str) and t["surface"] in SURFACES
            and isinstance(t["accent"], str) and t["accent"] in ACCENTS)


def warn_once(where, value):
    """Ungültiges Schema nur einmal je Wert melden (wird bei jedem Seitenaufruf gelesen)."""
    text = repr(value)[:80]
    if (where, text) not in _warned and len(_warned) < 50:
        _warned.add((where, text))
        log.error("%s: Farbschema %s ungültig - nehme die Vorgabe", where, text)


def rgb(hex_):
    return tuple(int(hex_[i:i + 2], 16) for i in (1, 3, 5))


def _rgba(hex_, a):
    return "rgba(%d, %d, %d, %s)" % (*rgb(hex_), a)


def mix(a, b, p):
    """Anteil p von a über b."""
    return "#%02X%02X%02X" % tuple(round(p * x + (1 - p) * y) for x, y in zip(rgb(a), rgb(b)))


def colors(theme):
    """Alle Rollen eines Schemas: {"bg": "#0E1114", …, "acSoft": "rgba(…)"}. Schlüssel = CSS-Token ohne "--"."""
    t = theme if valid(theme) else DEFAULT
    c = dict(SURFACES[t["surface"]][1])
    c["ac"] = ACCENTS[t["accent"]][1]
    c["acTx"] = AC_TEXT
    c["acSoft"] = _rgba(c["ac"], ".14")
    c["s1Veil"] = _rgba(c["s1"], ".5")
    c["bgVeil"] = _rgba(c["bg"], ".85")
    return c


def maker_colors(code):
    """Alle Rollen des Hersteller-Looks (wie colors()) oder None bei unbekanntem Kürzel."""
    m = MAKERS.get(code) if isinstance(code, str) else None
    if not m:
        return None
    c = dict(m[1])
    c["ac"] = m[2]
    c["acTx"] = AC_TEXT
    c["acSoft"] = _rgba(c["ac"], ".14")
    c["s1Veil"] = _rgba(c["s1"], ".5")
    c["bgVeil"] = _rgba(c["bg"], ".85")
    return c


def maker_css(code):
    c = maker_colors(code)
    return None if c is None else ":root { " + " ".join(f"--{k}: {v};" for k, v in c.items()) + " }\n"


def maker_from_path(full_path):
    """Herstellerkürzel aus "/lib/theme.css?maker=DRAK&v=3" (weitere Parameter stören nicht), sonst None."""
    from urllib.parse import parse_qs, urlsplit
    code = (parse_qs(urlsplit(full_path).query).get("maker") or [""])[0]
    return code if re.fullmatch(r"[A-Z]{2,5}", code) else None


def css_for(full_path, theme):
    """theme.css: Hersteller-Look, wenn ?maker= ein bekanntes Kürzel nennt, sonst das Schema des Geräts."""
    code = maker_from_path(full_path)
    return (code and maker_css(code)) or css(theme)


def css(theme):
    """Überschreibt die Farb-Tokens aus tokens.css (leer beim Standard)."""
    if not valid(theme) or theme == DEFAULT:
        return "/* Standard: web/lib/tokens.css */\n"
    return ":root { " + " ".join(f"--{k}: {v};" for k, v in colors(theme).items()) + " }\n"


def recolor(text, theme):
    """Mitgeliefertes Dashboard (JSON-Text, nutzt die Standardfarben als Hex-Werte) ins Schema übersetzen."""
    if not valid(theme) or theme == DEFAULT:
        return text
    old, new = colors(DEFAULT), colors(theme)
    table = {old[k].upper(): new[k] for k in ("bg", "s1", "s2", "s3", "line", "tx", "dim", "ac")}
    table["#8AC9FF"] = mix(new["ac"], "#FFFFFF", .67)   # hellere Stufe des Akzents (E-Kerne)
    text = re.sub(r'"(#[0-9A-Fa-f]{6})"', lambda m: '"%s"' % table.get(m.group(1).upper(), m.group(1)), text)
    # getönte Flächen im Akzent (z. B. unter der Kurve), Deckkraft bleibt
    r, g, b = rgb(old["ac"])
    return re.sub(r"rgba\(\s*%d\s*,\s*%d\s*,\s*%d\s*," % (r, g, b), "rgba(%d,%d,%d," % rgb(new["ac"]), text)


def choices():
    """Auswahl für den Editor."""
    return {"surfaces": [{"id": k, "label": v[0], "bg": v[1]["bg"], "s2": v[1]["s2"], "line": v[1]["line"],
                          "tx": v[1]["tx"]} for k, v in SURFACES.items()],
            "accents": [{"id": k, "label": v[0], "color": v[1]} for k, v in ACCENTS.items()]}
