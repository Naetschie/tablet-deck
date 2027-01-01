# Unlock all PC stats

Core clocks, CPU temperatures and power, mainboard fans and voltages (LibreHardwareMonitor) as well as FPS and frame
time (PresentMon) need admin rights. The hub itself runs without; a separate helper runs as the scheduled task "Tablet
Deck Sensors" with highest privileges. So that no normal process in your session can gain admin rights through it, it
does not start anything that such a process can change:

| Part | Location | Why |
|---|---|---|
| Code (`bridge\sensors`, `run.py`) | `%ProgramFiles%\TabletDeck\sensors\app`, `run.py` | writable by admins only; copied from the project folder |
| Packages (psutil, nvidia-ml-py, HardwareMonitor, pythonnet …) | `…\sensors\lib` | `pip --isolated --require-hashes --no-deps`, only from pypi.org: fixed versions with SHA-256 (`bridge\sensors\requirements.txt`), wheels only; without the user's pip cache, pip configuration and `PIP_*` variables; unpacked in `…\sensors\tmp` instead of the user's `%TEMP%` |
| PresentMon 2.6.0 | `…\sensors\PresentMon.exe` | from the GitHub release, SHA-256 and Intel signature checked (also downloaded to `…\sensors\tmp`); `presentmon_exe` in `config.json` does not apply here |
| Python | your Python (e.g. `C:\Python313`) | is checked: all files, owners and parent folders changeable by admins only, no venv, otherwise it aborts; started with `-I` (without user site-packages and `PYTHON*` variables) |
| Environment | `run.py` | fixed list instead of the inherited user environment (`HKCU\Environment`): no `COR_PROFILER`/`DOTNET_*` for .NET, `PATH` only System32 and Python, `TEMP` in the program folder |
| Data | project folder | read only: `config.json`, `sensors.json`, `secrets\sensors.key` (the token is not created) |
| Log | `…\sensors\logs\sensors.log`, setup: `install.log` | |

Before the UAC prompt `install.ps1` shows the state (last commit) of the files being copied and aborts if there are
uncommitted changes to `bridge\sensors`, `scripts\install-sensors.ps1` or `scripts\sensors-run.py` (to do it anyway:
`-AllowLocalChanges`) - what is in there runs with admin rights afterwards. This protects against accidental changes,
not against malware in your session: the scripts are in the project folder, which any of your processes can change
(including `install.ps1` itself). The UAC prompt during setup is therefore the real boundary - only confirm it if you
have just started `install.ps1` yourself. After setup this no longer applies: the task only starts the checked copy in
the program folder.

Your own PC stats dashboards (editor) are in `dashboards\eigene\`; they are neither in Git nor in the zip package,
updates leave them alone (backup: copy the folder).

If Python is under `%LOCALAPPDATA%` (default for "just for me"), `install.ps1` skips the sensor helper with a note.
Then install Python for all users: `winget install -e --id Python.Python.3.13 --scope machine`, new terminal,
`install.ps1` again. It first looks for a Python under `%ProgramFiles%`, then the one in PATH, then one in the user
profile.

Manually (PowerShell as administrator):
```
.\scripts\install-sensors.ps1 -Python C:\Python313\python.exe -Repo "C:\Users\<name>\TabletDeck"
.\scripts\install-sensors.ps1 -Remove        # remove task and program folder
```
Remove PawnIO: `winget uninstall namazso.PawnIO`. Mapping of the sensors for other mainboards:
[Sensors](../reference/sensors.md) (`python -m bridge.sensors --list`, end the task first:
`Stop-ScheduledTask -TaskName "Tablet Deck Sensors"` as administrator).
