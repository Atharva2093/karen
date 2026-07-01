BUG A - App allowlist mismatch: The frontend buttons send app names like "browser", "terminal", "files", "settings" but the backend APP_ALLOWLIST is rejecting all of them as "not in the allowlist". Check app.js and main.py/system_control.py — the key names sent by the frontend and the key names in the allowlist dict don't match. Make them consistent (same key strings on both sides), don't add a workaround/alias layer.

BUG B - Every single Gemini command returns HTTP 500, both text and voice input, with no exception details in the HUD log:

[1:02:30 AM] Voice input detected: "hey Jarvis what's going on"
[ERROR] HTTP error! status: 500
[1:02:38 AM] Voice input detected: "what's the time right now"
[ERROR] HTTP error! status: 500
[1:04:37 AM] Voice input detected: "hey what's going on"
[ERROR] HTTP error! status: 500
[1:05:24 AM] Voice input detected: "hey Jarvis what's the time right now"
[ERROR] HTTP error! status: 500

Go look at the actual terminal output from ./run.sh where the real Python traceback for these 500 errors is printed, and tell me the actual exception — don't guess. Check if it's related to the ApprovedAction/system_actions schema change from Phase 1, the ElevenLabs config changes from Phase 4 breaking /api/command, or the auth token check on /api/command itself.

After fixing both, test yourself by sending a manual text command through /api/command and confirm you get a real response before telling me it's fixed. Show me the actual root cause of Bug B, not just "fixed it."