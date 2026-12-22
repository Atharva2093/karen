#!/usr/bin/env bash

# Exit on error
set -e

CONFIG_PATH="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")" && pwd)/config.json"

if [ ! -f "$CONFIG_PATH" ]; then
    echo "Error: config.json not found. Run the assistant first to generate configuration." >&2
    exit 1
fi

# Extract auth token using python to avoid extra system tool dependencies (like jq)
TOKEN=$(python3 -c "import json; print(json.load(open('$CONFIG_PATH'))['auth_token'])")

if [ -z "$TOKEN" ]; then
    echo "Error: auth_token is missing from config.json." >&2
    exit 1
fi

# Trigger the voice command microphone on the open frontend
curl -s -o /dev/null -w "%{http_code}" -X POST -H "X-Karen-Token: $TOKEN" -H "X-Jarvis-Token: $TOKEN" http://127.0.0.1:8002/api/trigger-voice
echo "Trigger signal sent."
