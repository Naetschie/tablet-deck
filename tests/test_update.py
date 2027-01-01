"""Update (update.bat, install.ps1 -Update): neuen Stand holen, ohne Eigenes anzufassen.

Aufruf: python -m unittest tests.test_update
"""
import ctypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOAD = ("$ErrorActionPreference = 'Stop'; [Console]::OutputEncoding = New-Object Text.UTF8Encoding($false); "
        "foreach ($f in 'install-helpers', 'lang', 'update-helpers') { . (Join-Path $env:DECK \"scripts\\$f.ps1\") }; "
        "Set-DeckLanguage de; function Ok($t) { \"ok: $t\" }; function Warn($t) { Write-Host \"warn: $t\" }; ")


def write(root, files):
    for name, text in files.items():
        p = Path(root) / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8", newline="\n")


def read(root):
    return {p.relative_to(root).as_posix(): p.read_text(encoding="utf-8") for p in Path(root).rglob("*")
            if p.is_file() and ".git" not in p.relative_to(root).parts}


@unittest.skipUnless(sys.platform == "win32", "Windows PowerShell")
class UpdateTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)

    def ps(self, script, **env):
        base = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}      # wie in update.bat
        r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", LOAD + script], capture_output=True,
                           env=dict(base, DECK=str(ROOT), **{k: str(v) for k, v in env.items()}))
        return r.returncode, r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")

    def git(self, where, *args):
        return subprocess.run(["git", "-C", str(where), "-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "core.autocrlf=false",
                               *args], check=True, capture_output=True, text=True).stdout.strip()

    def test_locked_libraries_become_readable(self):
        """Mit Adminrechten eingerichtet: Die Rechte aus %TEMP% wandern mit, der Hub darf nicht lesen."""
        lib = self.tmp / "mit Leerzeichen" / "mapfollow"
        write(lib, {"cv2/__init__.py": "x", "cv2/tief/a.py": "x", "numpy/__init__.py": "x", "lose.py": "x"})
        lock = ("icacls (Join-Path $env:LIB 'cv2') /inheritance:r /grant '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-544:(OI)(CI)F' /Q | Out-Null; "
                "\"vorher: $(Test-LibRights $env:LIB)\"; ")
        ask = "function Start-Process($exe, $Verb, [switch]$Wait, $WindowStyle, $ArgumentList) { \"$Verb $ArgumentList\" | Out-Host; %s }; "
        for name, script, want, asked in (
                ("eigene Rechte reichen", ask % "", "True", 0),
                ("Windows fragt", "function Invoke-Native { }; " + ask % "& cmd /c \"`\"$exe`\" $ArgumentList\" | Out-Null", "True", 1),
                ("abgelehnt", "function Invoke-Native { }; " + ask % "throw 'nein'", "False", 1)):
            with self.subTest(name):
                code, out = self.ps(script + lock + "\"nachher: $(Repair-LibRights $env:LIB)\"", LIB=lib)
                self.assertEqual(code, 0, out)
                self.assertIn("vorher: False", out)
                self.assertIn(f"nachher: {want}", out)
                self.assertEqual(out.count(f'RunAs "{lib}" /reset'), asked, out)
        self.ps("icacls $env:LIB /reset /T /C /Q", LIB=lib)
        self.assertIn("ok True 0", self.ps("function Invoke-Native { throw 'unnötig' }; \"ok $(Repair-LibRights $env:LIB) 0\"", LIB=lib)[1])

    def test_folder_without_write_access_stops_before_anything_happens(self):
        """Ordner gesperrt oder als Administrator gestartet: Jeder Weg hält an und sagt, was zu tun ist. Immer mit -Update und ohne config.json: Griffe der Test nicht, richtete er hier nichts ein."""
        deck = self.tmp / "mit Leerzeichen"
        shutil.copytree(ROOT / "scripts", deck / "scripts", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(ROOT / "install.ps1", deck)
        helpers = deck / "scripts/install-helpers.ps1"
        text = helpers.read_text(encoding="utf-8-sig")
        as_admin = lambda yes: helpers.write_text(f"{text}\nfunction Test-AdminStart {{ ${yes} }}\n", encoding="utf-8-sig")      # die CI läuft mit Adminrechten
        as_admin(False)
        before = sorted(p.name for p in deck.iterdir())
        env = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        deny = lambda right: subprocess.run(["icacls", str(deck), "/deny", f"*S-1-1-0:({right})"], check=True, capture_output=True)
        free = lambda: subprocess.run(["icacls", str(deck), "/remove:d", "*S-1-1-0"], check=True, capture_output=True)
        self.addCleanup(free)
        for right, ways in (("Admin", ([], ["-Interactive"])), (None, ([], ["-Interactive"])), ("WD", ([], ["-Interactive"])), ("AD", ([],))):       # WD: keine Dateien, AD: keine Ordner
            admin = right == "Admin"
            as_admin(admin)
            if right and not admin:
                deny(right)
            for way in ways:
                with self.subTest(right=right, way=way):
                    r = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(deck / "install.ps1"), "-Update", "-Language", "de", *way],
                                       capture_output=True, env=env, stdin=subprocess.DEVNULL)
                    out = (r.stdout + r.stderr).decode("utf-8", "replace")
                    self.assertEqual(r.returncode, 1, out)
                    self.assertEqual("läuft als Administrator" in out, admin, out)
                    self.assertEqual("lässt sich nichts speichern" in out, bool(right) and not admin, out)
                    self.assertEqual("TabletDeck verschieben" in out, bool(right) and not admin, out)
                    self.assertEqual("noch nicht eingerichtet" in out or "Nicht zusammen mit -Update" in out, not right, out)
                    self.assertEqual(sorted(p.name for p in deck.iterdir()), before)
            free()

    def test_normal_start_is_no_admin_start(self):
        if ctypes.windll.shell32.IsUserAnAdmin():
            self.skipTest("läuft mit Adminrechten")
        self.assertEqual(self.ps("\"admin: $(Test-AdminStart)\"")[1].strip(), "admin: False")

    def test_files_are_replaced_but_nothing_of_the_user(self):
        new, root, old = self.tmp / "neu", self.tmp / "deck", self.tmp / "vorher"
        write(new, {"install.ps1": "neu", "gleich.txt": "g", "web/dazu.js": "d", "profiles/spiel/beispiel.json": "neu",
                    "profiles/spiel/geloescht.json": "neu"})
        write(root, {"install.ps1": "alt", "gleich.txt": "g", "config.json": "meins", "secret.key": "k", "profiles/spiel/beispiel.json": "meins",
                     "dashboards/eigene/a.json": "meins"})
        write(old, {"uralt.txt": "x"})
        code, out = self.ps("Copy-UpdateFiles $env:NEW $env:ROOT_ $env:OLD", NEW=new, ROOT_=root, OLD=old)
        self.assertEqual((code, out.strip()), (0, "2"), out)
        self.assertEqual(read(root), {"install.ps1": "neu", "gleich.txt": "g", "web/dazu.js": "d", "config.json": "meins", "secret.key": "k",
                                      "profiles/spiel/beispiel.json": "meins", "dashboards/eigene/a.json": "meins"})
        self.assertEqual(read(old), {"install.ps1": "alt"})

    def test_failed_copy_restores_the_old_files(self):
        new, root = self.tmp / "neu", self.tmp / "deck"
        write(new, {"a.txt": "neu", "b.txt": "neu", "c.txt": "neu"})
        write(root, {"a.txt": "alt", "c.txt": "alt"})
        # c.txt ist nur zum Lesen offen: sichern geht, ersetzen nicht
        code, out = self.ps("$l = [IO.File]::Open((Join-Path $env:ROOT_ 'c.txt'), 'Open', 'Read', 'Read'); "
                            "try { Copy-UpdateFiles $env:NEW $env:ROOT_ $env:OLD } finally { $l.Dispose() }",
                            NEW=new, ROOT_=root, OLD=self.tmp / "vorher")
        self.assertNotEqual(code, 0)
        self.assertIn("alter Stand wiederhergestellt", out)
        self.assertEqual(read(root), {"a.txt": "alt", "c.txt": "alt"})

    def test_changed_settings_of_the_package_stay(self):
        new, root, was = self.tmp / "neu", self.tmp / "deck", self.tmp / "alt"
        names = ("games.json", "mapfollow.json", "dashboards/deck.json", "web/app.js")
        write(new, {n: "neu" for n in names})
        write(was, {n: "alt" for n in names})
        write(root, {"games.json": "alt", "mapfollow.json": "meins", "dashboards/deck.json": "meins", "web/app.js": "meins"})
        code, out = self.ps("Copy-UpdateFiles $env:NEW $env:ROOT_ $env:OLD $env:WAS", NEW=new, ROOT_=root, OLD=self.tmp / "u" / "vorher", WAS=was)
        self.assertEqual(code, 0, out)
        self.assertEqual(read(root), {"games.json": "neu", "mapfollow.json": "meins", "dashboards/deck.json": "meins", "web/app.js": "neu"})
        self.assertEqual(read(self.tmp / "u" / "nicht-uebernommen"), {"mapfollow.json": "neu", "dashboards/deck.json": "neu"})
        self.assertIn("warn: mapfollow.json hast du geändert", out)

    def test_version_is_written_last(self):
        new, root = self.tmp / "neu", self.tmp / "deck"
        write(new, {"android/AndroidManifest.xml": "neu", "web/z.js": "neu"})
        write(root, {"android/AndroidManifest.xml": "alt", "web/z.js": "alt"})
        code, out = self.ps("function Copy-Item($LiteralPath, $Destination, [switch]$Force, $ErrorAction) { Write-Host (Split-Path -Leaf $Destination); "
                            "[IO.File]::Copy($LiteralPath, $Destination, $true) }; $null = Copy-UpdateFiles $env:NEW $env:ROOT_ $env:OLD",
                            NEW=new, ROOT_=root, OLD=self.tmp / "vorher")
        self.assertEqual((code, out.split()[-2:]), (0, ["z.js", "AndroidManifest.xml"]), out)

    def test_git_does_not_overwrite_ignored_files(self):
        src, root = self.clone()
        write(root, {".git/info/exclude": "lokal.json\n", "lokal.json": "meins"})
        write(src, {"lokal.json": "neu"})
        self.git(src, "add", ".")
        self.git(src, "commit", "-qm", "3")
        code, out = self.ps("Update-FromGit $env:ROOT_", ROOT_=root)
        self.assertNotEqual(code, 0, out)
        self.assertEqual(read(root)["lokal.json"], "meins")

    def clone(self):
        src, root = self.tmp / "quelle", self.tmp / "deck"
        src.mkdir()
        self.git(src, "init", "-q", "-b", "main")
        write(src, {"a.txt": "1\n", "b.txt": "1\n"})
        self.git(src, "add", ".")
        self.git(src, "commit", "-qm", "1")
        self.git(self.tmp, "clone", "-q", str(src), str(root))
        write(src, {"a.txt": "2\n"})
        self.git(src, "commit", "-qam", "2")
        return src, root

    def test_git_fast_forward_keeps_own_changes(self):
        _src, root = self.clone()
        write(root, {"b.txt": "meins\n"})
        code, out = self.ps("Update-FromGit $env:ROOT_; Update-FromGit $env:ROOT_", ROOT_=root)
        self.assertEqual(code, 0, out)
        self.assertEqual(out.split("\n")[:2], ["ok: Projektordner aktualisiert (1 Commits)\r", "ok: Projektordner ist schon aktuell\r"])
        self.assertEqual(read(root), {"a.txt": "2\n", "b.txt": "meins\n"})

    def test_git_stops_before_overwriting(self):
        _src, root = self.clone()
        write(root, {"a.txt": "meins\n"})
        self.git(root, "config", "merge.autostash", "true")
        before = self.git(root, "rev-parse", "HEAD")
        code, out = self.ps("Update-FromGit $env:ROOT_", ROOT_=root)
        self.assertNotEqual(code, 0)
        self.assertIn("nichts geändert", out)
        self.assertEqual((self.git(root, "rev-parse", "HEAD"), self.git(root, "stash", "list")), (before, ""))
        self.assertEqual(read(root), {"a.txt": "meins\n", "b.txt": "1\n"})

    def wait(self, *rounds, answers=(), serial=""):
        """Wait-UpdateTablet: je Runde die angesteckten Geräte "Seriennummer,Zustand,Launcher", dazu die Antworten."""
        code, out = self.ps("$script:n = -1; $script:a = -1; function Note($t) { Write-Host \"note: $t\" }; function Ok($t) { Write-Host \"ok: $t\" }; "
                            "function Get-AdbDevices { $script:n++; foreach ($d in ($env:ROUNDS -split '/')[$script:n] -split ' ' | Where-Object { $_ }) { "
                            "$x = $d -split ','; [pscustomobject]@{ Seriennummer = $x[0]; Zustand = $x[1]; Launcher = $x[2]; Modell = \"M$($x[0])\" } } }; "
                            "function Wait-Enter($q) { $script:a++; Write-Host \"frage\"; ($env:ANSWERS -split '/')[$script:a] }; "
                            "\"= $(Wait-UpdateTablet $env:SER)\"", ROUNDS="/".join(rounds), ANSWERS="/".join(answers), SER=serial)
        self.assertEqual(code, 0, out)
        return [ln.strip() for ln in out.splitlines() if ln.strip() and not ln.startswith("note")]

    def test_asks_for_the_cable_only_without_tablet(self):
        self.assertEqual(self.wait("A,device,ja B,device,ja"), ["ok: MA, MB", "= True"])
        missing = "warn: Kein Tablet per USB gefunden."
        # WLAN-adb zählt nicht; nach dem Anstecken fragt das Tablet erst um Erlaubnis
        self.assertEqual(self.wait("192.168.0.5:5555,device,ja", "A,unauthorized,", "A,device,ja", answers=("", "")),
                         [missing, "frage", "warn: Das Tablet fragt nach der Erlaubnis für diesen PC.", "frage", "ok: MA", "= True"])
        self.assertEqual(self.wait("", answers=("s",)), [missing, "frage", "= False"])
        self.assertEqual(self.wait("A,device,ja", answers=("s",), serial="B"), [missing, "frage", "= False"])
        self.assertIn("noch nicht eingerichtet", self.wait("A,device,nein", answers=("s",))[0])

    def test_sensor_helper_edited(self):
        root = self.tmp / "deck"
        write(root, {"bridge/sensors/a.py": "1", "andere.py": "1"})
        ask = lambda: self.ps("Test-SensorEdited $env:ROOT_", ROOT_=root)[1].strip()  # noqa: E731
        with self.subTest("entpacktes Zip, git ist installiert"):
            self.assertEqual(ask(), "False")
        self.git(root, "init", "-q")
        self.git(root, "add", ".")
        self.git(root, "commit", "-qm", "1")
        write(root, {"andere.py": "2"})
        self.assertEqual(ask(), "False")
        write(root, {"bridge/sensors/a.py": "2"})
        self.assertEqual(ask(), "True")
        self.git(root, "commit", "-qam", "2")
        self.assertEqual(ask(), "False")
        with self.subTest("kaputter Klon: nicht feststellbar, also gesperrt"):
            (root / ".git" / "HEAD").unlink()
            self.assertEqual(ask(), "True")

    def test_old_release_not_loadable(self):
        write(self.tmp / "deck", {"games.json": "alt"})
        write(self.tmp / "zip" / "tablet-deck-x", {"games.json": "neu"})
        with self.subTest("Netz weg: nichts ändern, sonst bliebe games.json für immer alt"):
            code, out, files = self.release("v6.10", "6.9", old="throw 'Netz weg'")
            self.assertNotEqual(code, 0, out)
            self.assertEqual((files["games.json"], "install.ps1" in files, "6.9" in files["android/AndroidManifest.xml"]), ("alt", False, True))
        with self.subTest("kein Release zu diesem Stand"):
            code, out, files = self.release("v6.10", "6.9", old="Invoke-Missing")
            self.assertEqual((code, files["games.json"], files.get("install.ps1")), (0, "alt", "neu"), out)
            self.assertEqual(files["tools/update/nicht-uebernommen/games.json"], "neu")

    def release(self, tag, have, old=""):
        """Update-FromRelease mit vorgetäuschtem GitHub: das Zip baut der Test."""
        root = self.tmp / "deck"
        manifest = '<manifest android:versionName="%s">'
        write(root, {"android/AndroidManifest.xml": manifest % have, "config.json": "meins"})
        write(self.tmp / "zip" / "tablet-deck-x", {"android/AndroidManifest.xml": manifest % "6.10", "install.ps1": "neu", "bridge/__main__.py": "neu"})
        code, out = self.ps("Compress-Archive -Force (Join-Path $env:TMP_ 'zip\\*') (Join-Path $env:TMP_ 'x.zip'); "
                            # echte 404-Antwort (WebException) von einem Server auf diesem PC
                            "function Invoke-Missing { $n = 0; do { if (++$n -gt 20) { throw 'kein freier Port' }; $l = New-Object Net.HttpListener; $p = Get-Random -Min 20000 -Max 60000; "
                            "$l.Prefixes.Add(\"http://localhost:$p/\"); try { $l.Start() } catch {} } until ($l.IsListening); $t = $l.GetContextAsync(); "
                            "$r = [Net.WebRequest]::Create(\"http://localhost:$p/x\"); $r.Proxy = $null; $g = $r.GetResponseAsync(); "
                            "$c = $t.Result.Response; $c.StatusCode = 404; $c.Close(); try { $g.GetAwaiter().GetResult() } "
                            "catch { throw $_.Exception.InnerException } finally { $l.Stop() } }; "
                            "function Invoke-RestMethod { [pscustomobject]@{ tag_name = $env:TAG } }; "
                            "function Invoke-WebRequest($u, $OutFile) { if ($u -like '*/v6.9.zip') { " + old + " }; Copy-Item (Join-Path $env:TMP_ 'x.zip') $OutFile }; "
                            "Update-FromRelease $env:ROOT_", TMP_=self.tmp, ROOT_=root, TAG=tag)
        return code, out, read(root)

    def test_newer_release(self):
        code, out, files = self.release("v6.10", "6.9")      # als Version verglichen, nicht als Text
        self.assertEqual(code, 0, out)
        self.assertEqual((files["install.ps1"], files["config.json"]), ("neu", "meins"))
        self.assertIn('"6.9"', files["tools/update/vorher/android/AndroidManifest.xml"])
        self.assertFalse((self.tmp / "deck/tools/update/neu").exists())

    def test_same_release(self):
        code, out, files = self.release("v6.10", "6.10")
        self.assertEqual((code, "schon aktuell" in out, "install.ps1" in files), (0, True, False), out)

    def test_wrong_package_changes_nothing(self):
        code, out, files = self.release("v6.11", "6.9")      # Zip trägt eine andere Version als das Release
        self.assertNotEqual(code, 0)
        self.assertIn("nichts geändert", out)
        self.assertEqual(set(files), {"android/AndroidManifest.xml", "config.json"})


class BatchTest(unittest.TestCase):
    def test_update_bat_survives_its_own_replacement(self):
        # cmd liest eine laufende .bat zeilenweise nach: Alles ab dem Aufruf muss in einer Zeile stehen
        lines = [ln for ln in (ROOT / "update.bat").read_text(encoding="ascii").splitlines() if ln and not re.match(r"@echo|rem ", ln)]
        self.assertEqual(len(lines), 1)
        self.assertTrue(lines[0].endswith("exit /b"))

    def test_module_path_of_powershell_7_is_not_inherited(self):
        for name in ("update.bat", "install.bat"):
            text = (ROOT / name).read_text(encoding="ascii")
            self.assertLess(0, text.find('set "PSModulePath="'), name)
            self.assertLess(text.find('set "PSModulePath="'), text.find("powershell -"), name)


if __name__ == "__main__":
    unittest.main()
