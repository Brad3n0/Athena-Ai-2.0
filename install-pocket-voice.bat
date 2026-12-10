@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Run start.bat first.
  pause
  exit /b 1
)
set "PACK=models\pocket-voice"
if not exist "%PACK%\venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m venv "%PACK%\venv" || goto :fail
)
set "PY=%PACK%\venv\Scripts\python.exe"
del "%PACK%\ready" 2>nul
echo Installing the free CPU voice pack in its own environment...
"%PY%" -m pip install torch --index-url https://download.pytorch.org/whl/cpu || goto :fail
"%PY%" -m pip install pocket-tts==4.0.1 || goto :fail
echo Downloading local model and testing three voices...
"%PY%" athena\pocket_worker.py --prepare || goto :fail
echo Pocket voices ready. Restart Athena and choose Eve, Jane or Mary in Voice settings.
pause
exit /b 0
:fail
echo Voice pack installation failed. Athena's existing offline voices are unchanged.
pause
exit /b 1
