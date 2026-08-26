# KAREN Known Issues & Environment Notes

This document describes real environment behaviors, system constraints, and the resilient fallback strategies engineered into KAREN

---

### 1. Browser Profile Locking (Chromium / Chrome Active Instance)
- **Root Cause**: When Google Chrome or Chromium is actively open on the Linux desktop, Chromium places a `SingletonLock` symlink inside `~/.config/chromium/` or `~/.config/google-chrome/`. Attempting to launch Playwright with `launch_persistent_context` on a locked directory causes Playwright to crash with `Process closed`.
- **Engineered Resolution**: `BrowserAgent.start()` tests profile availability. If locked, it logs a clear notice and automatically falls back to an isolated persistent profile directory (`~/.config/jarvis-browser-profile`). The user is never prompted to close active browser windows or lose browsing state.

---

### 2. Flatpak Application Execution on Fedora / Linux
- **Root Cause**: On Fedora Linux and modern distributions, GUI applications (Google Chrome, VS Code, Spotify, WhatsApp) are frequently installed via Flatpak (`com.google.Chrome`, `com.visualstudio.code`, etc.). When the backend runs inside a container or under normal path resolution, standard binary names (`google-chrome`, `code`) may not be in `/usr/bin`.
- **Engineered Resolution**: `SystemController.launch_app()` features a 3-tier resolver:
  1. Checks standard host binary path via `which`.
  2. Resolves mapped Flatpak application identifiers.
  3. Executes commands via `flatpak-spawn --host` when host bridge access is available, ensuring seamless launching of both native RPM and Flatpak software.

---

### 3. ElevenLabs API Key Format & Cloud Failure Fallback
- **Root Cause**: ElevenLabs API requires a Secret Key formatted as `sk_...`. If an API Key ID or invalid credential is configured in `config.json`, ElevenLabs returns HTTP 400 (`invalid_api_key`).
- **Engineered Resolution**: `/api/tts` catches API errors gracefully, logs the exact reason in `X-TTS-Fallback` response headers, and seamlessly routes text through the host `espeak-ng` local TTS engine. The UI receives high-fidelity synthesized WAV audio with zero application downtime and zero mandatory cloud costs.

---

### 4. Local AI Model Initialization State
- **Root Cause**: If the Ollama daemon is offline or the designated model (`qwen3:1.7b`) has not been pulled, naive UIs might report ambiguous or contradictory error messages.
- **Engineered Resolution**: `/api/settings` and `checkSystemHealth()` query Ollama health dynamically via `/api/tags` and provide precise UI badge states:
  - `LOCAL ● ONLINE (qwen3:1.7b)`: Inference ready.
  - `LOCAL ● MODEL MISSING`: Ollama running, prompt to run `ollama pull qwen3:1.7b`.
  - `LOCAL ● OFFLINE`: Ollama daemon unreachable at `http://127.0.0.1:11434`.

---

### 5. Web Speech API in Headless / Automated Testing
- **Root Cause**: In headless Chromium environments without physical microphone hardware, `webkitSpeechRecognition` or `SpeechSynthesis` may emit warning events.
- **Engineered Resolution**: Frontend audio handlers in `static/app.js` catch promise rejections and gracefully degrade without crashing or interrupting visual telemetry.