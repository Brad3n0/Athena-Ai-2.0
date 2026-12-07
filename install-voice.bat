@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo First-time setup now includes voice.
  call start.bat
  exit /b %errorlevel%
)
".venv\Scripts\python.exe" setup_windows.py --repair-voice
if errorlevel 1 (
  pause
  exit /b 1
)
echo Voice is ready. Restart Athena to use it.
pause
exit /b 0
