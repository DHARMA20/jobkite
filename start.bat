@echo off
rem JobKite: double-click to start. The first start installs everything into .venv (a few minutes).
rem Look around with invented jobs first:  start.bat --demo
setlocal
cd /d "%~dp0"
title JobKite
set PYTHONIOENCODING=utf-8
call :findpython
if exist ".venv\Scripts\python.exe" goto install
if defined PY goto makevenv

echo.
echo  JobKite needs Python (free, from python.org), and it isn't on this computer yet.
echo.
where winget >nul 2>&1 || goto nopython
choice /c YN /n /m " Install it now? Press Y for yes, N for no: "
if errorlevel 2 goto nopython
winget install -e --id Python.Python.3.13 --scope user --accept-source-agreements --accept-package-agreements
call :findpython
if not defined PY goto nopython

:makevenv
echo.
echo  First start: preparing JobKite...
%PY% -m venv .venv || goto failed

:install
fc /b requirements.txt ".venv\installed.txt" >nul 2>&1
if errorlevel 1 (
  echo.
  echo  Installing what it needs. This takes a few minutes, only this once.
  echo  A lot of text runs by. That's normal.
  echo.
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto failed
  copy /y requirements.txt ".venv\installed.txt" >nul
)
echo.
echo  Your browser opens JobKite in a moment.
echo  Keep this window open. Close it to stop.
echo.
".venv\Scripts\python.exe" main.py --open %*
pause
exit /b 0

rem The first Python that is 3.11 or newer. A fresh install isn't on this window's PATH yet, so its usual folders are tried too.
:findpython
set "PY="
py -3 -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=py -3" && exit /b 0
python -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>&1 && set "PY=python" && exit /b 0
for %%V in (314 313 312 311) do for %%D in ("%LocalAppData%\Programs\Python\Python%%V" "%ProgramFiles%\Python%%V") do if not defined PY if exist "%%~D\python.exe" set PY="%%~D\python.exe"
exit /b 0

:nopython
echo.
echo  Get Python from https://www.python.org/downloads/ (3.11 or newer).
echo  While installing, tick "Add python.exe to PATH". Then double-click start.bat again.
echo.
pause
exit /b 1

:failed
echo.
echo  The installation stopped. Check your internet connection, then double-click start.bat again.
echo  Still stuck? Copy the lines above into any AI chat and ask what to do.
echo.
pause
exit /b 1
