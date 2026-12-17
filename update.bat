@echo off
rem Updates Athena to the newest version from GitHub. Your chats, settings and downloads in "data" and ".venv" are kept.
rem It runs a copy of itself from the temp folder, because Windows gets confused if a running .bat file is replaced.
if /i not "%~1"=="--from-temp" (
  copy /y "%~f0" "%TEMP%\athena-update.bat" >nul
  "%TEMP%\athena-update.bat" --from-temp "%~dp0"
)
setlocal
cd /d "%~2"
title Update Athena AI
set "REPO=https://github.com/Brad3n0/Athena-Ai-2.0.git"
set "BRANCH=main"

where git >nul 2>nul
if errorlevel 1 (
  echo Athena uses Git to download updates. Installing Git now, one time only...
  winget install --id Git.Git -e --source winget --accept-package-agreements --accept-source-agreements
  if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
)
where git >nul 2>nul
if errorlevel 1 goto :nogit

if not exist ".git" (
  echo Connecting this folder to GitHub, one time only...
  git init -q || goto :fail
  git remote add origin %REPO%
)
rem Always use the current address (it changes if the GitHub username or repo name changes)
git remote set-url origin %REPO%
echo.
echo Checking GitHub for updates...
echo Downloading the newest version...
git fetch origin %BRANCH% || goto :fail
rem Preserve local code changes in a stash, but do not restore them over the new release.
rem Ignored data and .venv are not touched.
set "SELFCHANGES="
git rev-parse -q --verify HEAD >nul 2>nul && (git diff --quiet HEAD || set "SELFCHANGES=1")
if defined SELFCHANGES (
  git stash push --include-untracked -q -m "Athena local changes before update" || goto :fail
  echo Local code changes saved in Git stash; not reapplied over the update.
)
git reset -q --hard FETCH_HEAD || goto :fail
git diff --quiet FETCH_HEAD -- athena static || goto :fail
echo.
echo Updated! Newest change:
git log -1 --format="   %%h %%s  (%%cr)"
echo.
echo IMPORTANT: Quit Athena from its Windows system tray icon near the clock.
echo Closing the window is not enough; the background server may still be running.
echo Then open Athena again to load the new backend.
pause
exit /b 0

:nogit
echo.
echo Couldn't install Git automatically. Get it from https://git-scm.com/download/win
echo (the default options are fine), then double-click update again.
pause
exit /b 1

:fail
echo.
echo The update didn't finish. Check your internet connection and that you signed in to GitHub,
echo then double-click update again. Your chats and settings are safe.
pause
exit /b 1

