"""Sprache der Oberfläche (bridge/i18n.py, bridge/lang/*.json): Vollständigkeit, Platzhalter, Übersetzung am Ausgang."""
import json
import re
import subprocess
import unittest
from html.parser import HTMLParser
from pathlib import Path

from bridge import dashboard, i18n
from bridge.layout import validate_layout
from bridge.profiles import Profiles

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
OTHER = [x for x in i18n.LANGS if x != i18n.SOURCE]
STR = re.compile(r'\bT\(\s*"((?:[^"\\]|\\.)*)"')
LETTER = re.compile(r"[A-Za-zÄÖÜäöüß]{2}")


def web_keys():
    for f in sorted(WEB.rglob("*.js")):
        if f.name == "i18n.js":
            continue
        for m in STR.finditer(f.read_text(encoding="utf-8")):
            yield f, json.loads('"' + m.group(1).replace("\\'", "'") + '"')


def tracked(*pattern):
    """Nur Dateien des Projekts, keine eigenen Vorlagen, Dashboards oder Entwürfe auf diesem PC."""
    out = subprocess.run(["git", "ls-files", "-z", "--", *pattern], cwd=ROOT, capture_output=True, check=True).stdout
    return [ROOT / x for x in out.decode("utf-8").split("\0") if x]


class Texts(HTMLParser):
    """Sichtbare Texte einer Seite, so wie i18n.html() sie sieht."""
    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.out, self.buf, self.skip = [], "", False

    def flush(self):
        if not self.skip and self.buf.strip():
            self.out.append(" ".join(self.buf.split()))
        self.buf = ""

    def handle_starttag(self, tag, attrs):
        self.flush()
        self.skip = tag in ("script", "style")

    def handle_endtag(self, tag):
        self.flush()
        self.skip = False

    def handle_data(self, data):
        self.buf += data

    def handle_entityref(self, name):
        self.buf += f"&{name};"

    def handle_charref(self, name):
        self.buf += f"&#{name};"


class LanguageCase(unittest.TestCase):
    def setUp(self):
        self.addCleanup(i18n.set_lang, i18n.lang())


class Files(unittest.TestCase):
    def test_every_web_text_has_a_translation(self):
        for code in OTHER:
            table = i18n._load(code)["web"]
            missing = sorted({f"{f.relative_to(WEB).as_posix()}: {k}" for f, k in web_keys() if k not in table})
            self.assertEqual(missing, [], code)

    def test_no_unused_web_texts(self):
        source = "\n".join(f.read_text(encoding="utf-8") for f in WEB.rglob("*.js"))
        for code in OTHER:
            unused = [k for k in i18n._load(code)["web"]
                      if json.dumps(k, ensure_ascii=False) not in source and k not in source]
            self.assertEqual(unused, [], code)

    def test_every_html_text_has_a_translation(self):
        same = {"Touchpad", "Tablet Deck", "Star Citizen", "English", "Deutsch", "Panel", "Panels", "Dashboards", "Esc", "Tab",
                "16 px", "4 px", "8 px", "+ Panel", "Alt+Tab", "Anthropic (Claude)", "OpenAI", "Mixer", "SC Panel", "sk-ant-…",
                "Tablet Deck Editor", "Star Citizen · Cockpit Live", "https://… (optional)"}
        for code in OTHER:
            table = i18n._load(code)["html"]
            missing = set()
            for f in tracked("web/*.html"):
                p = Texts()
                raw = f.read_text(encoding="utf-8")
                p.feed(raw)
                p.flush()
                for t in p.out + i18n._CONTENT.findall(raw) + [" ".join(a.split()) for _n, a in i18n._ATTR.findall(raw)]:
                    if (LETTER.search(re.sub(r"&\w+;", "", t)) and t not in same and t not in table
                            and f"{t}##{f.parent.name}" not in table):
                        missing.add(f"{f.parent.name}: {t}")
            for f in tracked("web/*.css"):
                missing |= {t for t in i18n._CONTENT.findall(f.read_text(encoding="utf-8"))
                            if LETTER.search(t) and t not in table}
            self.assertEqual(sorted(missing), [], code)

    def test_placeholders_match(self):
        for code in OTHER:
            for section, table in i18n._load(code).items():
                for key, text in table.items():
                    self.assertEqual(set(re.findall(r"\{\d+\}", key)), set(re.findall(r"\{\d+\}", text)), (code, section, key))
                    self.assertTrue(text, (code, section, key))

    def test_bundled_labels_have_a_translation(self):
        """Umlaut oder typisch deutsches Wort in mitgelieferten Dateien ohne Eintrag: Übersetzung vergessen."""
        german = re.compile(r"[ÄÖÜäöüß]|\b(und|oder|aus|an|auf|zu|mit)\b", re.I)
        found = set()

        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k in dashboard.DASH_LABELS + ("group",) and isinstance(v, str) and german.search(v):
                        found.add(v)
                    elif k != "macro":
                        walk(v)
            elif isinstance(o, list):
                for x in o:
                    walk(x)
        for f in tracked("panels/*.json", "templates/*.json", "dashboards/*.json"):
            walk(json.loads(f.read_text(encoding="utf-8")))
        for code in OTHER:
            self.assertEqual(sorted(found - set(i18n._load(code)["panels"])), [], code)


class Translate(LanguageCase):
    def test_config(self):
        self.assertEqual(i18n.from_config({}), "en")
        self.assertEqual(i18n.from_config({"language": "de"}), "de")
        with self.assertLogs("bridge", "ERROR"):
            self.assertEqual(i18n.from_config({"language": "xx"}), "en")
        for bad in ("xx", None, 1, ["en"]):
            with self.assertRaises(ValueError):
                i18n.set_lang(bad)

    def test_messages(self):
        i18n.set_lang("en")
        self.assertEqual(i18n.tr("Dashboard nicht gefunden"), "Dashboard not found")
        self.assertEqual(i18n.tr("Taste 'x' (Seite home): label fehlt"), "Button 'x' (page home): label missing")
        self.assertEqual(i18n.tr("Dashboard ungültig: title fehlt oder ist zu lang"),
                         "Invalid dashboard: title is missing or too long")
        self.assertEqual(i18n.tr("KI-Vorlage (Claude) + Belegung gelesen"), "AI template (Claude) + Bindings read")
        self.assertEqual(i18n.tr("unbekannt 123"), "unbekannt 123")
        self.assertIsNone(i18n.tr(None))
        i18n.set_lang("de")
        self.assertEqual(i18n.tr("Dashboard nicht gefunden"), "Dashboard nicht gefunden")

    def test_real_errors_are_translated(self):
        """Meldungen, die der Hub wirklich erzeugt, dürfen im englischen Editor nicht deutsch ankommen."""
        i18n.set_lang("en")
        base = {"id": "a", "label": "A", "key": "f1"}
        for change in ({"label": None}, {"mode": "x"}, {"hold": 1}, {"press_ms": 1}, {"style": "x"}, {"key": "nix"},
                       {"states": 1}, {"segment": 1}, {"look": "x"}, {"slider": "x"}, {"macro": []}, {"open": "x"},
                       {"page": "weg"}):
            layout = {"pages": [{"id": "p", "title": "P", "type": "grid", "buttons": [dict(base, **change)]}]}
            with self.assertRaises(ValueError, msg=change) as e:
                validate_layout(layout)
            self.assertNotEqual(i18n.tr(str(e.exception)), str(e.exception))
            self.assertNotRegex(i18n.tr(str(e.exception)), r"[äöüß]|Taste|muss|fehlt|Seite")

    def test_labels_leave_macros_and_ids_alone(self):
        i18n.set_lang("en")
        src = {"title": "Waffen", "id": "Waffen", "buttons": [{"label": "Karten", "macro": [{"text": "Karten", "label": "Karten"}]}]}
        out = i18n.labels(src)
        self.assertEqual((out["title"], out["id"], out["buttons"][0]["label"]), ("Weapons", "Waffen", "Maps"))
        self.assertEqual(out["buttons"][0]["macro"], src["buttons"][0]["macro"])
        self.assertEqual(src["title"], "Waffen")

    def test_html(self):
        i18n.set_lang("en")
        for page, word in (("touchpad", "Middle"), ("editor", "Center")):
            self.assertIn(f"> {word} <", i18n.html('<html lang="de"><b title="Speichern"> Mitte </b>', page))
        out = i18n.html('<html lang="de"><!-- Mitte --><script>"Mitte"</script><b title="Speichern">x</b>')
        self.assertEqual(out, '<html lang="en"><!-- Mitte --><script>"Mitte"</script><b title="Save">x</b>')
        self.assertEqual(i18n.html('<style>a::before { content: "Keine Verbindung zum PC" }</style>'),
                         '<style>a::before { content: "No connection to the PC" }</style>')
        i18n.set_lang("de")
        self.assertEqual(i18n.html("<b>Mitte</b>"), "<b>Mitte</b>")

    def test_script(self):
        i18n.set_lang("en")
        data = json.loads(i18n.script()[len("window.I18N="):-2])
        self.assertEqual((data["lang"], data["dict"]["Geladen"]), ("en", "Loaded"))
        i18n.set_lang("de")
        self.assertIn('"dict":{}', i18n.script())


class Bundled(LanguageCase):
    def test_dashboards(self):
        i18n.set_lang("en")
        d = dashboard.Dashboards(ROOT / "dashboards", ROOT / "tests" / "gibt-es-nicht", {})
        self.assertEqual(d.load("deck")[0]["title"], "PC stats (deck)")

    def test_panels_follow_the_language(self):
        def titles():
            for p in prof.panels.values():
                for page in p["layout"]["pages"]:
                    yield page["title"]
        prof = Profiles(ROOT / "games.json", ROOT / "tests" / "gibt-es-nicht", bundled=ROOT / "panels")
        i18n.set_lang("de")
        prof.scan()
        german = list(titles())
        i18n.set_lang("en")
        prof.scan()
        self.assertTrue(german)
        self.assertNotEqual(german, list(titles()))


if __name__ == "__main__":
    unittest.main()
