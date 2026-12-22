@echo off
rem JobKite: double-click to start. The first start installs everything into .venv (a few minutes).
cd /d "%~dp0"
title JobKite
set PYTHONIOENCODING=utf-8
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=python"
if not exist ".venv\Scripts\python.exe" (
  if not defined PY (
    echo.
    echo  Python 3.11 or newer is needed. Get it from https://www.python.org/downloads/
    echo  While installing, tick "Add python.exe to PATH". Then double-click start.bat again.
    echo.
    pause
    exit /b 1
  )
  echo  First start: preparing JobKite...
  %PY% -m venv .venv || goto failed
)
fc /b requirements.txt ".venv\installed.txt" >nul 2>&1
if errorlevel 1 (
  echo  Installing what it needs. This takes a few minutes, only this once...
  ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt || goto failed
  copy /y requirements.txt ".venv\installed.txt" >nul
)
echo.
echo  JobKite is running at http://localhost:8000
echo  Keep this window open. Close it to stop.
echo.
".venv\Scripts\python.exe" main.py --open
pause
exit /b 0

:failed
echo.
echo  The installation stopped. Check your internet connection, then double-click start.bat again.
echo  Still stuck? Copy the lines above into any AI chat and ask what to do.
echo.
pause
exit /b 1
