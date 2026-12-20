@echo off
REM Type-only mode: no microphone or voice.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -m jarvis --text
