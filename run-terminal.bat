@echo off
REM Terminal mode: talk to Jarvis in this window.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -m jarvis
