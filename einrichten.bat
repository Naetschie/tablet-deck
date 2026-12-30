@echo off
rem Tablet Deck: gefuehrte Einrichtung (Doppelklick). Umgeht die Ausfuehrungsrichtlinie nur fuer diesen Aufruf.
pushd "%~dp0"
rem aus einem PowerShell-7-Fenster geerbt fehlen sonst Befehle wie Get-FileHash
set "PSModulePath="
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Interactive %*
echo.
pause
