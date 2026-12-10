@echo off
cd /d "%~dp0"
if not exist ".venv\athena-ready" (
  echo Run start.bat once first to set Athena up.
  pause
  exit /b 1
)
rem Setup skips pip/downloads when fingerprints are unchanged.
".venv\Scripts\python.exe" setup_windows.py
if errorlevel 1 (
  echo Athena setup needs attention. Run start.bat to repair it.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m athena --desktop

