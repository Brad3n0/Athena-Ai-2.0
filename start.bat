@echo off
setlocal
cd /d "%~dp0"
title Athena AI 2.0

rem Find a real Python 3.10+. Prefer the "py" launcher that python.org installs, since it works even
rem when Python isn't on PATH, and skip the Microsoft Store placeholder that only opens the Store.
set "PY="
for %%V in (3.12 3.13 3.11 3.10 3) do (
  if not defined PY (
    py -%%V -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul && set "PY=python"
)

if not exist ".venv\Scripts\python.exe" (
  if not defined PY (
    echo Python 3.10 or newer was not found.
    echo Install Python 3.12 from https://www.python.org/downloads/ and run start.bat again.
    pause
    exit /b 1
  )
  echo Creating Athena's private Python environment...
  %PY% -m venv .venv || goto :venvfail
)

rem One setup includes Studio, offline voice and wake word. No pip/network on unchanged setup.
".venv\Scripts\python.exe" setup_windows.py || goto :fail
rem The built-in AI engine downloads its brain from within the app on first use/setup.

:run
".venv\Scripts\python.exe" -m athena %*
if errorlevel 4 (pause & exit /b 1)
if errorlevel 3 goto :broken
exit /b 0

:broken
rem Athena couldn't load her own code, most likely after a change she made to herself ("fix yourself").
echo.
echo Athena couldn't start. It's most likely because of a change she made to her own code.
if not exist ".git" (
  echo Run update.bat to get a fresh copy, or download Athena again. Your chats and settings in "data" are kept.
  pause
  exit /b 1
)
choice /c YN /m "Undo her changes to her own code and start again (they're kept aside, not deleted)"
if errorlevel 2 (
  pause
  exit /b 1
)
git stash push --include-untracked -q -m "Athena's own changes (undone after she couldn't start)"
if errorlevel 1 (
  echo Couldn't undo automatically. Run update.bat to get a fresh copy; your chats and settings are kept.
  pause
  exit /b 1
)
echo Undone. Starting Athena again...
goto :run

:venvfail
echo Couldn't set up Athena's Python environment with: %PY%
echo Try reinstalling Python 3.12 and run start.bat again.
pause
exit /b 1

:fail
echo Setup failed while downloading Athena's parts. Check your internet connection and run start.bat again.
pause
exit /b 1

