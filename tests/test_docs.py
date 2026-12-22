"""Doku in zwei Sprachen: jede Anleitung doppelt, Umschalter, Links, Anker und Bilder stimmen."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAIRS = [("README.de.md", "README.md"), ("CONTRIBUTING.md", "CONTRIBUTING.en.md"), ("CHANGELOG.md", "CHANGELOG.en.md")] + [
    (f"docs/{n}.md", f"docs/{n}.en.md") for n in ("install", "guide", "headtracking", "sensors", "star-citizen",
                                                                 "tablet-setup", "architecture")]
LINK = re.compile(r"\]\(([^)\s]+)\)|<img src=\"([^\"]+)\"")


def text(name):
    return (ROOT / name).read_text(encoding="utf-8")


def plain(name):
    """Ohne Codeblöcke und Code im Satz."""
    return re.sub(r"`[^`\n]*`", "", re.sub(r"^```.*?^```", "", text(name), flags=re.S | re.M))


def anchors(name):
    """Anker wie bei GitHub: klein, ohne Satzzeichen, Leerzeichen werden Striche."""
    out = set()
    for h in re.findall(r"^#+ (.+)$", re.sub(r"^```.*?^```", "", text(name), flags=re.S | re.M), re.M):
        h = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", h).replace("`", "").strip().lower()
        out.add(re.sub(r"[^\w\- ]", "", h).replace(" ", "-"))
    return out


class DocsTest(unittest.TestCase):
    def test_links_and_pictures(self):
        for name in (n for p in PAIRS for n in p):
            for m in LINK.finditer(plain(name)):
                url = m.group(1) or m.group(2)
                if re.match(r"https?:|mailto:", url):
                    continue
                path, _, anchor = url.partition("#")
                target = (ROOT / name).parent / path if path else ROOT / name
                with self.subTest(file=name, link=url):
                    self.assertTrue(target.exists())
                    if anchor:
                        self.assertIn(anchor, anchors(target.resolve().relative_to(ROOT)))

    def test_both_languages(self):
        for de, en in PAIRS:
            with self.subTest(file=en):
                a, b = plain(de), plain(en)
                for own, other, name in ((a, en, de), (b, de, en)):
                    self.assertIn(f"]({Path(other).name})", "\n".join(own.split("\n")[:4]), name)
                    self.assertEqual(own.count("bilder/flaggen/"), 2, name)
                self.assertNotRegex(b, r"\]\((?:docs/)?bilder/(?!en/|flaggen/)")
                self.assertNotIn("bilder/en/", a)
                if "CHANGELOG" not in de:           # ältere Versionen nur deutsch
                    self.assertEqual(len(re.findall(r"^#+ ", a, re.M)), len(re.findall(r"^#+ ", b, re.M)))
                    self.assertEqual(text(de).count("```"), text(en).count("```"))
                    self.assertEqual(len(re.findall(r"^\|", a, re.M)), len(re.findall(r"^\|", b, re.M)))


if __name__ == "__main__":
    unittest.main()
