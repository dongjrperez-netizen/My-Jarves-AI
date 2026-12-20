@echo off
REM One-time setup: creates a virtual environment and installs Jarvis.
cd /d "%~dp0"
py -3 -m venv .venv || python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env copy .env.example .env
echo.
echo Setup done. Next: sign in with "ant auth login" or put your API key in .env, then run run.bat
pause
