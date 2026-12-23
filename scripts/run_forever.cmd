@echo off
rem JobKite supervisor: runs the app and starts it again within 5 s if it ever stops.
rem To end it for good: create logs\supervisor_stop, then close the app.
cd /d "%~dp0.."
set PYTHONIOENCODING=utf-8
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if not exist logs mkdir logs
:loop
if exist logs\supervisor_stop exit /b
"%PY%" main.py >> logs\app_out.txt 2>> logs\app_err.txt
echo [%date% %time%] app exited with code %errorlevel%: restarting in 5 s>> logs\app_restarts.txt
timeout /t 5 /nobreak > nul
goto loop
