#!/usr/bin/env bash
# JobKite on macOS and Linux:  ./start.sh   (look around with invented jobs first:  ./start.sh --demo)
# The first start installs everything into .venv (a few minutes). Keep the window open while you use it.
cd "$(dirname "$0")" || exit 1
export PYTHONIOENCODING=utf-8

stop() { printf '\n  %s\n\n' "$1"; exit 1; }

py=""
for c in python3 python3.14 python3.13 python3.12 python3.11 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys; sys.exit(sys.version_info < (3, 11))' >/dev/null 2>&1; then py="$c"; break; fi
done

venv=".venv/bin/python"
[ -d .venv/Scripts ] && venv=".venv/Scripts/python.exe"   # Git Bash on Windows
if [ ! -x "$venv" ]; then
  [ -n "$py" ] || stop "Python 3.11 or newer is needed: https://www.python.org/downloads/  (macOS: brew install python, Ubuntu: sudo apt install python3 python3-venv)"
  echo "  First start: preparing JobKite..."
  "$py" -m venv .venv || stop "Python could not make its folder. On Ubuntu or Debian run: sudo apt install python3-venv"
  [ -d .venv/Scripts ] && venv=".venv/Scripts/python.exe"
fi
if ! cmp -s requirements.txt .venv/installed.txt; then
  printf '\n  Installing what it needs. This takes a few minutes, only this once.\n  A lot of text runs by. That is normal.\n\n'
  "$venv" -m pip install --disable-pip-version-check -r requirements.txt || stop "The installation stopped. Check your internet connection and run ./start.sh again."
  cp requirements.txt .venv/installed.txt
fi
printf '\n  Your browser opens JobKite in a moment. Keep this window open, close it to stop.\n\n'
exec "$venv" main.py --open "$@"
