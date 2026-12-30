@echo off
rem Tablet Deck: Update (Doppelklick). Alles in einer Zeile: Das Update darf diese Datei ersetzen, waehrend sie laeuft.
rem PSModulePath leeren: aus einem PowerShell-7-Fenster geerbt fehlen sonst Befehle wie Get-FileHash.
pushd "%~dp0" & set "PSModulePath=" & powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1" -Update %* & echo. & pause & exit /b
