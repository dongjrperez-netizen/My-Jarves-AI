@echo off
REM Measures your mic, "Hey Jarvis" and claps, and tunes Jarvis to them. Close Jarvis first.
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python -m jarvis --mic-test
pause
