@echo off
rem Manual start for the workshop hotkey helper (no console window for the app itself).
rem Double click, or run: start-workshop-hotkey.cmd
setlocal
cd /d "%~dp0"
start "" pythonw -m workshop hotkey
