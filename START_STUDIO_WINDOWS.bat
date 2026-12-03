@echo off
setlocal
cd /d "%~dp0"
set STORY_ENABLE_AI=0
if not exist .venv\Scripts\python.exe (
  py -3 -m venv .venv || goto :fail
)
.venv\Scripts\python.exe -m pip install -r requirements.lock || goto :fail
.venv\Scripts\python.exe studio.py --open-browser
exit /b %errorlevel%
:fail
echo Installation failed. Check Python and Internet access.
pause
exit /b 1
