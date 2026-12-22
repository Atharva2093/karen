#!/usr/bin/env bash

# Exit immediately if a command exits with a non-zero status
set -e

# Get the script's directory
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "=== KAREN Personal System Control Setup ==="

# Check for Python 3
if ! command -v python3 &> /dev/null; then
    echo "Error: Python 3 is required but not installed." >&2
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "Creating Python virtual environment in $SCRIPT_DIR/venv..."
    # --system-site-packages exposes the distro dbus/gi bindings used for screenshots
    python3 -m venv --system-site-packages venv
fi

# Activate virtual environment
echo "Activating virtual environment..."
source venv/bin/activate

# Upgrade pip
echo "Upgrading pip..."
pip install --upgrade pip

# Install dependencies
echo "Installing dependencies from requirements.txt..."
pip install -r requirements.txt

# Launch browser after a short delay (once server is up)
echo "Starting KAREN Core Dashboard..."
(
    # Wait for uvicorn to start binding to port 8002
    sleep 2.5
    echo "Launching system interface browser session..."
    if command -v xdg-open &> /dev/null; then
        xdg-open "http://127.0.0.1:8002"
    elif command -v firefox &> /dev/null; then
        firefox "http://127.0.0.1:8002" &
    else
        echo "Please open your browser and navigate to: http://127.0.0.1:8002"
    fi
) &

# Run server
# WARNING: The FastAPI backend in main.py is bound to 127.0.0.1 (localhost).
# DO NOT change this host to 0.0.0.0 (public access) unless multi-user authentication is implemented,
# otherwise anyone on your local network could execute arbitrary system controls.
python main.py
