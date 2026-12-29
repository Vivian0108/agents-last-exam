#!/bin/bash
set -eu
Xvfb :0 -screen 0 "${ALE_SCREEN_RESOLUTION:-1024x768}x24" -ac -nolisten tcp >/tmp/xvfb.log 2>&1 &
for _ in $(seq 1 50); do
    [ -S /tmp/.X11-unix/X0 ] && break
    sleep 0.2
done
[ -S /tmp/.X11-unix/X0 ] || { echo "Xvfb did not start" >&2; exit 1; }
exec /opt/cua-server/.venv/bin/python -m computer_server --host 0.0.0.0 --port 5000
