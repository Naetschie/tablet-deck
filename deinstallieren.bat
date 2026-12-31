@echo off
rem Tablet Deck: von diesem PC entfernen (Doppelklick). Arbeitsordner woanders, sonst haelt dieses Fenster den Ordner fest.
set "DECK=%~dp0"
cd /d "%SystemRoot%"
rem aus einem PowerShell-7-Fenster geerbt fehlen sonst Befehle
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%DECK%scripts\uninstall.ps1" %*
echo.
pause
