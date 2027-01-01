# Uninstall

Double-click **`deinstallieren.bat`**, then delete the folder. Your own panels are in `profiles\`, back them up first if you need them. The script
- stops the hub, the supervisor, adb and the window on the PC and removes the autostart,
- removes the sensor helper (`C:\Program Files\TabletDeck\sensors` and its task) and the head tracking profile,
- unlocks folders that could only be deleted with administrator rights. Windows asks for administrator rights for this.

Python, spacedesk, PawnIO and opentrack stay, the commands to remove them are shown at the end. Remove the app on the tablet there under Settings, Apps.
Only look at what is running: `.\scripts\uninstall.ps1 -Check`.
