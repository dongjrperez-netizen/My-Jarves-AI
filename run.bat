@echo off
REM Opens the JARVIS desktop HUD (no console window).
cd /d "%~dp0"
start "" ".venv\Scripts\pythonw.exe" -m jarvis --hud
