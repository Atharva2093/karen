#!/usr/bin/env bash
# Install KAREN as a systemd user service for this checkout location.
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

[ -x "$DIR/venv/bin/python" ] || { echo "Run ./run.sh once first to create the virtual environment." >&2; exit 1; }

mkdir -p "$HOME/.config/systemd/user"
sed "s|@KAREN_DIR@|$DIR|g" "$DIR/jarvis.service" > "$HOME/.config/systemd/user/jarvis.service"
systemctl --user daemon-reload
systemctl --user enable --now jarvis.service
echo "KAREN service installed. Dashboard: http://127.0.0.1:8002"
