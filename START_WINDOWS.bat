@echo off
cd /d "%~dp0"
where py >nul 2>nul || (echo Install Python 3.11+ from python.org & pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt || (pause & exit /b 1)
set STORY_ENABLE_AI=0
.venv\Scripts\python.exe server.py --open-browser
pause
