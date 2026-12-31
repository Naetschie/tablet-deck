@echo off
rem Tablet Deck: von diesem PC entfernen (Doppelklick). Arbeitsordner woanders, sonst haelt dieses Fenster den Ordner fest.
cd /d "%SystemRoot%"
rem aus einem PowerShell-7-Fenster geerbt fehlen sonst Befehle
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\uninstall.ps1" %*
echo.
pause
