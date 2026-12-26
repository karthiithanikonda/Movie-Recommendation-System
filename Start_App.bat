@echo off
title Movie Recommendation System
cd /d "%~dp0"
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 (
  echo Python 3.11 or newer is needed. Get it from https://www.python.org/downloads/
  echo Tick "Add Python to PATH" when you install it, then open this file again.
  pause
  exit /b 1
)
if not exist ".venv\ready.txt" (
  echo First start: installing packages. This takes a few minutes.
  %PY% -m venv .venv || goto failed
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
  echo ok> ".venv\ready.txt"
)
".venv\Scripts\python.exe" -m backend --open
if errorlevel 1 goto failed
exit /b 0
:failed
echo.
echo The app did not start. The message above says why.
pause
exit /b 1
