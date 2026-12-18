#!/usr/bin/env bash
set -euo pipefail
export DISPLAY=:99
export XDG_SESSION_TYPE=x11
Xvfb "$DISPLAY" -screen 0 1280x720x24 -nolisten tcp -ac -noreset >/tmp/xvfb.log 2>&1 &
exec python /app/tcp_server.py
