"""Deinstallieren (deinstallieren.bat, scripts/uninstall.ps1). Läuft in einem nachgebauten Ordner mit Attrappen: beendet und entfernt hier nichts.

Aufruf: python -m unittest tests.test_uninstall
"""
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Kommen als letzte Hilfsfunktionen dazu und ersetzen alles, was den echten PC ändern oder dessen Zustand lesen würde
FAKES = r"""
$env:PSModulePath = ""
$env:ProgramFiles = $env:PROGRAMS      # Windows setzt es in jedem neuen Prozess wieder auf den echten Ordner
Write-Host "ATTRAPPEN"
$script:Procs = @(
    [pscustomobject]@{ ProcessId = 1; Name = "pythonw.exe"; ExecutablePath = "C:\Python\pythonw.exe"; CommandLine = "pythonw.exe -m bridge.supervise" }
    [pscustomobject]@{ ProcessId = 2; Name = "pythonw.exe"; ExecutablePath = "C:\Python\pythonw.exe"; CommandLine = "pythonw.exe -m bridge" }
    [pscustomobject]@{ ProcessId = 3; Name = "adb.exe"; ExecutablePath = "$root\tools\platform-tools\adb.exe"; CommandLine = "adb -L tcp:5037 fork-server server" }
    [pscustomobject]@{ ProcessId = 4; Name = "python.exe"; ExecutablePath = "C:\Python\python.exe"; CommandLine = "python.exe -I $root\bridge\readworker.py" }
    [pscustomobject]@{ ProcessId = 5; Name = "msedge.exe"; ExecutablePath = "C:\Edge\msedge.exe"; CommandLine = "msedge.exe --user-data-dir=`"$root\fenster\profil`" --app" }
    [pscustomobject]@{ ProcessId = 90; Name = "msedge.exe"; ExecutablePath = "C:\Edge\msedge.exe"; CommandLine = "msedge.exe" }
    [pscustomobject]@{ ProcessId = 91; Name = "notepad.exe"; ExecutablePath = "C:\Windows\notepad.exe"; CommandLine = "notepad.exe $root\bridge.log" }
    [pscustomobject]@{ ProcessId = 92; Name = "adb.exe"; ExecutablePath = "$root-anders\tools\platform-tools\adb.exe"; CommandLine = "adb" }
    [pscustomobject]@{ ProcessId = 93; Name = "python.exe"; ExecutablePath = "C:\Python\python.exe"; CommandLine = "python.exe -m http.server" }
    [pscustomobject]@{ ProcessId = 94; Name = "pythonw.exe"; ExecutablePath = "C:\Python\pythonw.exe"; CommandLine = "pythonw.exe -m bridge" }
    [pscustomobject]@{ ProcessId = 95; Name = "spiel.exe"; ExecutablePath = "C:\Spiel\spiel.exe"; CommandLine = "spiel.exe" })
$script:Inside = $env:INSIDE -split " "     # Arbeitsordner hier; 94 ist ein Hub aus einem anderen Ordner
if ($env:NOWATCH) { $script:Procs = @($script:Procs | Where-Object ProcessId -ne 1) }
$script:Sensors = $true
function Say($t) { Write-Host "RUF $t" }
function Get-CimInstance($Class, $Filter) { if ($Class -eq "Win32_Process") { $script:Procs | Where-Object { -not $Filter -or $_.Name -like "python*" } } }
function Get-ScheduledTask($TaskName) {
    if ($env:NOTASK) { return }
    if ($TaskName -eq "Tablet Deck Bridge") { [pscustomobject]@{ Actions = @([pscustomobject]@{ WorkingDirectory = $env:HUB; Arguments = ""; Execute = $env:PYTHONW }) } }
    elseif ($script:Sensors) { [pscustomobject]@{ Actions = @([pscustomobject]@{ WorkingDirectory = ""; Arguments = "-I `"run.py`" --data `"$env:HUB`"" }) } }
}
function Stop-ScheduledTask($TaskName) { Say "Aufgabe beenden: $TaskName" }
function Unregister-ScheduledTask { throw "nicht hier" }
function Stop-Process($Id, [switch]$Force) { Say "beenden: $Id"; $script:Procs = @($script:Procs | Where-Object ProcessId -ne $Id) }
function Start-Process($exe, $Verb, [switch]$Wait, $WindowStyle, $ArgumentList) {
    Say "$Verb $ArgumentList"
    if ($env:REFUSE) { throw "nein" }
    $script:Sensors = $false
    [IO.Directory]::Delete("$env:PROGRAMS\TabletDeck\sensors")            # leer, ohne Unterordner
}
function Start-Sleep { }
function Find-Python { "python" }
function Invoke-Native {
    if ("$args" -match "psutil" -and $env:NOPSUTIL) { return [pscustomobject]@{ Code = 1; Out = "No module named 'psutil'" } }
    if ("$args" -match "psutil") { return [pscustomobject]@{ Code = 0; Out = @($script:Procs | Where-Object { $script:Inside -contains "$($_.ProcessId)" } | ForEach-Object ProcessId) -join "`n" } }
    [pscustomobject]@{ Code = [int]$env:HUBCODE; Out = "" } }
function Repair-LibRights($lib) { Say "Rechte: $(Split-Path $lib -Leaf)"; $true }
function Get-Service { }
function Get-NetFirewallRule { }
"""


@unittest.skipUnless(sys.platform == "win32", "Windows PowerShell")
class UninstallTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve() / "mein deck [1]"
        self.programs = Path(tmp.name).resolve() / "programme"
        (self.programs / "TabletDeck" / "sensors").mkdir(parents=True)
        (self.root / "tools" / "mapfollow").mkdir(parents=True)
        (self.root / "profiles").mkdir()
        s = self.root / "scripts"
        s.mkdir()
        for name in ("uninstall.ps1", "lang.ps1", "lang.en.json", "install-helpers.ps1", "update-helpers.ps1"):
            shutil.copy(ROOT / "scripts" / name, s / name)
        with (s / "update-helpers.ps1").open("a", encoding="utf-8") as f:
            f.write(FAKES)
        (s / "install-autostart.ps1").write_text('param([switch]$Remove) "RUF Autostart $Remove"', encoding="utf-8")

        self.assertIn("ATTRAPPEN", self.run_it("-Check")[1])            # sonst träfe -Yes den echten PC

    def run_it(self, *args, hub=None, **env):
        base = {k: v for k, v in os.environ.items() if k.upper() != "PSMODULEPATH"}
        r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.root / "scripts" / "uninstall.ps1"), "-Language", "de", *args],
                           capture_output=True, stdin=subprocess.DEVNULL, env=dict(base, PROGRAMS=str(self.programs), HUB=str(hub or self.root), HUBCODE="0", REFUSE="", NOTASK="", NOWATCH="", NOPSUTIL="", PYTHONW="", INSIDE="1 2") | env)
        out = r.stdout.decode("utf-8", "replace") + r.stderr.decode("utf-8", "replace")
        return r.returncode, out, [ln.strip()[4:] for ln in out.splitlines() if ln.strip().startswith("RUF ")]

    def test_everything_of_ours_ends_and_nothing_else(self):
        code, out, calls = self.run_it("-Yes")
        self.assertEqual(code, 0, out)
        self.assertEqual([c for c in calls if c.startswith("beenden")], [f"beenden: {i}" for i in (1, 2, 3, 4, 5)])     # der Wächter zuerst
        self.assertIn("Autostart True", calls)
        self.assertIn("Rechte: mapfollow", calls)
        self.assertEqual(len([c for c in calls if c.startswith("RunAs") and c.endswith("-Remove")]), 1)
        self.assertTrue((self.root / "profiles").is_dir())
        self.assertIn(f"den Ordner löschen: {self.root}", out)
        self.assertIn(f"Aufgabe und {self.programs}", out)

    def test_nothing_happens_without_a_yes(self):
        for args, want in ((("-Check",), 0), ((), 1)):
            code, out, calls = self.run_it(*args)
            self.assertEqual((code, calls), (want, []), out)
            self.assertIn("Sensor-Helfer", out)

    def test_hub_of_another_folder_stays(self):
        for other in ("anders", "mein deck [1]-neu"):
            code, out, calls = self.run_it("-Yes", hub=self.root.with_name(other), INSIDE="")
            self.assertEqual(code, 0, out)
            self.assertEqual([c for c in calls if not c.startswith("Rechte")], ["beenden: 3", "beenden: 4", "beenden: 5"])

    def test_without_a_task_only_programs_from_here_end(self):
        code, out, calls = self.run_it("-Yes", NOTASK="1", INSIDE="")
        self.assertEqual((code, [c for c in calls if not c.startswith("Rechte")]), (0, ["beenden: 3", "beenden: 4", "beenden: 5"]), out)

    def test_hub_started_by_hand_is_not_killed(self):
        code, out, calls = self.run_it("-Yes", NOTASK="1", NOWATCH="1", INSIDE="2")
        self.assertEqual((code, calls), (1, []), out)
        self.assertIn("von Hand gestartet", out)

    def test_lost_python_of_the_task_does_not_stop_it(self):
        gone = next(f"{c}:\\Python 3\\pythonw.exe" for c in "QRSTUVWXYZBA" if not Path(f"{c}:\\").exists())
        for path in (gone, "pythonw.exe"):
            code, out, calls = self.run_it("-Yes", PYTHONW=path)
            self.assertEqual(code, 0, out)
            self.assertIn("beenden: 1", calls)

    def test_unknown_hub_is_never_called_done(self):
        code, out, _calls = self.run_it("-Check", NOTASK="1", NOPSUTIL="1")
        self.assertIn("ob hier noch ein Hub läuft", out)
        self.assertNotIn("nichts mehr", out)
        code, out, _calls = self.run_it("-Yes", NOTASK="1", NOPSUTIL="1")
        self.assertEqual(code, 1, out)
        self.assertNotIn("Fertig.", out)

    def test_case_of_the_folder_name_does_not_matter(self):
        code, out, calls = self.run_it("-Yes", hub=str(self.root).upper())
        self.assertEqual(code, 0, out)
        self.assertEqual(len([c for c in calls if c.startswith("RunAs")]), 1)

    def test_what_still_holds_the_folder_is_named(self):
        code, out, calls = self.run_it("-Yes", INSIDE="1 2 95")
        self.assertEqual(code, 0, out)
        self.assertNotIn("beenden: 95", calls)
        self.assertRegex(out, "noch fest: spiel.exe")

    def test_refused_rights_and_busy_hub_are_reported(self):
        code, out, _calls = self.run_it("-Yes", REFUSE="1")
        self.assertEqual(code, 1, out)
        self.assertIn("Sensor-Helfer nicht entfernt", out)
        self.assertNotIn("Fertig.", out)
        code, out, calls = self.run_it("-Yes", HUBCODE="4")
        self.assertEqual((code, calls), (1, []), out)


if __name__ == "__main__":
    unittest.main()
