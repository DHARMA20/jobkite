#!/usr/bin/env bash
# Update the server to the newest code and restart it:  bash deploy/update.sh
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
if [ -d "$APP_DIR/.git" ]; then git -C "$APP_DIR" pull --ff-only; fi
"$APP_DIR/.venv/bin/pip" install -q -r "$APP_DIR/requirements.txt"
sudo systemctl restart jobkite
echo "Restarted. Logs: journalctl -u jobkite -f"
