"""Sprache der Oberfläche: config.json "language" ("en" = Standard, "de"). Umschalten im Editor unter Einstellungen.

Der deutsche Text im Quelltext ist der Schlüssel, bridge/lang/<sprache>.json enthält die Übersetzungen; was dort fehlt,
bleibt deutsch. Übersetzt wird erst am Ausgang (Seite, Editor, Launcher, Taskleiste). Logs, Quelltext und gespeicherte
Dateien bleiben deutsch bzw. so, wie der Nutzer sie geschrieben hat. Eigene Panels und Dashboards werden nie übersetzt.
Ausnahme: Ein Name aus sensors.json, der genau wie ein mitgelieferter Sensorname lautet, wird mit übersetzt.

Abschnitte der Datei:
  web     T("…") in web/**/*.js, geht als /lib/lang.js an die Seiten ({0} = Platzhalter, "##…" unterscheidet gleiche Wörter)
  html    Texte in web/**/*.html und content: "…" in Stylesheets ("Mitte##touchpad" gilt nur in web/touchpad/)
  hub     Meldungen, Sensornamen, Taskleiste ({0} passt auf beliebigen Text, der selbst wieder übersetzt wird)
  panels  Beschriftungen mitgelieferter Panels, Vorlagen und Dashboards, Standardkacheln
Neue Sprache: Datei anlegen und in LANGS eintragen. tests/test_i18n.py prüft Vollständigkeit und Platzhalter.
"""
import functools
import json
import logging
import re
from pathlib import Path

log = logging.getLogger("bridge")

DIR = Path(__file__).resolve().parent / "lang"
LANGS = {"en": "English", "de": "Deutsch"}
DEFAULT = "en"
SOURCE = "de"          # Sprache der Texte im Quelltext, braucht keine Datei
SECTIONS = ("web", "html", "hub", "panels")
LABELS = ("title", "label", "group")
_lang = SOURCE         # bis der Hub seine Einstellung setzt (Tests, Skripte): Quelltexte unverändert


def valid(lang):
    return isinstance(lang, str) and lang in LANGS


def from_config(cfg):
    lang = cfg.get("language", DEFAULT)
    if valid(lang):
        return lang
    log.error("config language=%r ungültig (%s) - nehme %s", lang, ", ".join(LANGS), DEFAULT)
    return DEFAULT


def set_lang(lang):
    global _lang
    if not valid(lang):
        raise ValueError("unbekannte Sprache")
    _lang = lang


def lang():
    return _lang


@functools.lru_cache(maxsize=None)
def _load(code):
    if code == SOURCE:
        return {s: {} for s in SECTIONS}
    try:
        data = json.loads((DIR / f"{code}.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        log.error("Sprachdatei %s.json nicht lesbar (%s) - Texte bleiben deutsch", code, e)
        data = {}
    return {s: data.get(s) or {} for s in SECTIONS}


@functools.lru_cache(maxsize=None)
def _patterns(code):
    """Vorlagen mit {0} als Suchmuster, die mit dem meisten festen Text zuerst."""
    out = []
    for key, text in _load(code)["hub"].items():
        parts = re.split(r"\{(\d+)\}", key)
        if len(parts) > 1:
            rx = "".join(re.escape(p) if i % 2 == 0 else f"(?P<a{p}>.+?)" for i, p in enumerate(parts))
            out.append((sum(len(p) for p in parts[::2]), re.compile(rx, re.S), text))
    return [(rx, text) for _n, rx, text in sorted(out, key=lambda x: -x[0])]


def tr(msg, depth=0):
    """Meldung des Hubs übersetzen: genauer Text, sonst passende Vorlage (eingesetzte Teile ebenfalls)."""
    if not isinstance(msg, str) or _lang == SOURCE:
        return msg
    hub = _load(_lang)["hub"]
    if msg in hub:
        return hub[msg]
    if depth < 4:
        for rx, text in _patterns(_lang):
            m = rx.fullmatch(msg)
            if m:
                return re.sub(r"\{(\d+)\}", lambda p: tr(m.group("a" + p.group(1)), depth + 1), text)
    return msg


def fields(obj, *keys):
    """Kopie einer Nachricht, in der die Texte unter diesen Schlüsseln (beliebig tief) übersetzt sind."""
    if _lang == SOURCE:
        return obj
    if isinstance(obj, dict):
        return {k: tr(v) if k in keys and isinstance(v, str) else fields(v, *keys) for k, v in obj.items()}
    return [fields(x, *keys) for x in obj] if isinstance(obj, list) else obj


def labels(obj, keys=LABELS):
    """Kopie eines mitgelieferten Panels, Dashboards oder einer Vorlage mit übersetzten Beschriftungen.
    Makros bleiben unberührt: ihr "text" wird getippt."""
    if _lang == SOURCE:
        return obj
    table = _load(_lang)["panels"]
    if isinstance(obj, dict):
        return {k: v if k == "macro" else table.get(v, v) if k in keys and isinstance(v, str) else labels(v, keys)
                for k, v in obj.items()}
    return [labels(x, keys) for x in obj] if isinstance(obj, list) else obj


_HTML = re.compile(r"(<!--.*?-->|<(script|style)\b.*?</\2>|<[^>]*>)", re.S | re.I)
_CONTENT = re.compile(r'content: "([^"]+)"')
_ATTR = re.compile(r'\b(title|placeholder|aria-label)="([^"]*)"')


def css(text):
    """Texte in Stylesheets (content: "…")."""
    if _lang == SOURCE:
        return text
    table = _load(_lang)["html"]
    return _CONTENT.sub(lambda m: f'content: "{table.get(m.group(1), m.group(1))}"', text)


def html(text, page=""):
    """Seite übersetzen: Texte zwischen den Tags sowie title, placeholder und aria-label. page = Ordner unter web/."""
    if _lang == SOURCE:
        return text
    table = _load(_lang)["html"]

    def look(s):
        key = " ".join(s.split())
        new = table.get(f"{key}##{page}", table.get(key))
        if new is None:
            return s
        return s[:len(s) - len(s.lstrip())] + new + s[len(s.rstrip()):]

    out, pos = [], 0
    for m in _HTML.finditer(text):
        out.append(look(text[pos:m.start()]))
        tag = m.group(0)
        if (m.group(2) or "").lower() == "style":
            tag = css(tag)
        elif not m.group(2) and not tag.startswith("<!"):
            tag = _ATTR.sub(lambda a: f'{a.group(1)}="{look(a.group(2))}"', tag)
            tag = tag.replace(f'lang="{SOURCE}"', f'lang="{_lang}"') if tag.startswith("<html") else tag
        out.append(tag)
        pos = m.end()
    return "".join(out) + look(text[pos:])


def script():
    """Inhalt von /lib/lang.js: Sprache und Wörterbuch für T() (web/lib/i18n.js)."""
    data = json.dumps({"lang": _lang, "dict": _load(_lang)["web"]}, ensure_ascii=False, separators=(",", ":"))
    return "window.I18N=" + data + ";\n"
