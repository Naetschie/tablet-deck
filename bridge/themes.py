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
# Eigene Marken auf der Karte (/merken/): je Name eine Farbe, gleich auf Karte und in der Liste, dunkler Text darauf
MARKS = ("#FFB020", "#36D399", "#4CC2FF", "#FF8A7A", "#C792FF", "#F7E463", "#FF8FD0", "#7EE8E0", "#B5E655", "#E0B894",
         "#9FB4FF", "#D5DCE3")
AC_TEXT = "#04121D"   # Text auf dem Akzent
DEFAULT = {"surface": "standard", "accent": "blau"}

# Star Citizen: Hersteller-Look für Cockpit Live (Kürzel = Anfang des internen Schiffsnamens aus der Telemetrie, z. B.
# "DRAK_Cutlass_Black" -> DRAK). Kürzel -> (Herstellerfarbe, Flächenton). Die echten Farben liest der Hub aus der eigenen
# Spielinstallation (starcitizen.py -> tools/sc/makers.json, nie im Repo); hier stehen nur nachempfundene als Ersatz.
# Die Herstellerfarbe (--mk) färbt Rahmen, Überschriften und Hologramm. Sie darf Orange oder Rot sein, deshalb zeigt sie
# nie einen Zustand: aktive Tasten behalten den Akzent des Geräts, Warnung, Gefahr und OK ihre festen Farben.
MAKERS = {
    "RSI": ("#8CCBFF", "#26303C"),
    "DRAK": ("#D9CFAE", "#2A2F22"),
    "AEGS": ("#9DB8E8", "#212C41"),
    "ANVL": ("#B9C7D4", "#292D31"),
    "ORIG": ("#E8DFF0", "#2E2A25"),
    "CRUS": ("#6EC6FF", "#232F3A"),
    "MISC": ("#4FD1D9", "#222E32"),
}
TINT = .6              # Anteil des Herstellertons an den Flächen, der Rest bleibt vom Schema des Geräts
VIVID = 4              # Obergrenze für die Sättigung (stärkster Kanal / Helligkeit): Crusaders Hintergrund ist reines Blau
_game_makers = {}      # aus dem Spiel gelesen, geht vor MAKERS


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


def _lin(hex_):
    return [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in (v / 255 for v in rgb(hex_))]


def _hex(lin):
    return "#%02X%02X%02X" % tuple(round(255 * (x * 12.92 if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055))
                                   for x in (min(1, max(0, x)) for x in lin))


def _lum(lin):
    return .2126 * lin[0] + .7152 * lin[1] + .0722 * lin[2]


def _contrast(a, b):
    a, b = sorted((_lum(_lin(a)), _lum(_lin(b))), reverse=True)
    return (a + .05) / (b + .05)


def tint(surface, tone):
    """Fläche einfärben, ohne ihre Helligkeit zu ändern: Alle Kontraste des Schemas bleiben gültig."""
    s, t = _lin(surface), _lin(tone)
    if _lum(t) < 1e-4:
        return surface
    g, top = _lum(t), max(t) / _lum(t)
    if top > VIVID:                     # zum Grau gleicher Helligkeit hin abschwächen
        t = [g + (x - g) * (VIVID - 1) / (top - 1) for x in t]
    f = _lum(s) / g
    return _hex([(1 - TINT) * a + TINT * f * b for a, b in zip(s, t)])


def set_game_makers(data):
    """Farben aus dem Spiel übernehmen: {"DRAK": ["#FFA040", "#281C0C"], …}. Ungültige Einträge fallen weg."""
    good = {}
    for code, v in (data.items() if isinstance(data, dict) else ()):
        if (re.fullmatch(r"[A-Z]{2,5}", code) and isinstance(v, (list, tuple)) and len(v) == 2
                and all(isinstance(x, str) and re.fullmatch(r"#[0-9A-Fa-f]{6}", x) for x in v)):
            good[code] = tuple(v)
    _game_makers.clear()
    _game_makers.update(good)
    return len(good)


def maker_colors(code, theme=None):
    """Schema des Geräts im Ton des Herstellers, dazu "mk" (Herstellerfarbe). None bei unbekanntem Kürzel."""
    m = (_game_makers.get(code) or MAKERS.get(code)) if isinstance(code, str) else None
    if not m:
        return None
    c = colors(theme)
    for k in ("bg", "s1", "s2", "s3", "line"):
        c[k] = tint(c[k], m[1])
    c["s1Veil"] = _rgba(c["s1"], ".5")
    c["bgVeil"] = _rgba(c["bg"], ".85")
    c["mk"] = m[0].upper()
    for p in range(1, 20):              # dunkle Herstellerfarben aufhellen, bis Überschriften lesbar sind
        if _contrast(c["mk"], c["s2"]) >= 4.5:
            break
        c["mk"] = mix("#FFFFFF", m[0], p * .05)
    return c


def maker_css(code, theme=None):
    c = maker_colors(code, theme)
    return None if c is None else ":root { " + " ".join(f"--{k}: {v};" for k, v in c.items()) + " }\n"


def maker_from_path(full_path):
    """Herstellerkürzel aus "/lib/theme.css?maker=DRAK&v=3" (weitere Parameter stören nicht), sonst None."""
    from urllib.parse import parse_qs, urlsplit
    code = (parse_qs(urlsplit(full_path).query).get("maker") or [""])[0]
    return code if re.fullmatch(r"[A-Z]{2,5}", code) else None


def css_for(full_path, theme, maker=True):
    """theme.css: Hersteller-Look, wenn ?maker= ein bekanntes Kürzel nennt, sonst das Schema des Geräts.
    maker=False: am Gerät abgeschaltet."""
    code = maker_from_path(full_path) if maker else None
    return (code and maker_css(code, theme)) or css(theme)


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
