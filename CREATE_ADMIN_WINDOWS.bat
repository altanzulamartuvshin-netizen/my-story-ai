@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo Start START_STUDIO_WINDOWS.bat once to install, then stop the server.
  pause
  exit /b 1
)
set STORY_ENABLE_AI=0
set /p ADMIN_NAME=Admin username: 
.venv\Scripts\python.exe studio.py --init-admin "%ADMIN_NAME%"
pause
