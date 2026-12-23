@echo off
rem Starts JobKite and the Cloudflare Tunnel (see docs\DEPLOY.md). Close both windows to stop them.
cd /d "%~dp0\.."
set PYTHONIOENCODING=utf-8
set "PY=python"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
start "JobKite" "%PY%" main.py
timeout /t 5 /nobreak >nul
cloudflared tunnel run --url http://localhost:8000 jobkite
