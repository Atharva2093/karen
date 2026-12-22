# KAREN
### AI Personal Assistant & System Controller for Linux Fedora 44

Welcome to **KAREN**, a premium, high-performance personal AI system controller and digital assistant designed specifically for **Linux Fedora 44** (GNOME/Wayland). KAREN merges a futuristic glassmorphic HUD dashboard with real-time hardware diagnostics telemetry, local-first semantic natural language command interpretation via **Ollama (qwen3:1.7b)** with $0 mandatory cloud cost, optional Gemini cloud fallback, ElevenLabs & local espeak-ng voice synthesis, and DOM-first browser automation.

---

## 🏛️ Core Principles & Architecture

KAREN operates on a modular, decoupled architecture separating the **Visual HUD Layer (Frontend)**, the **System Orchestrator (Backend)**, the **AI Intelligence Core (Local-First Ollama / Gemini)**, and the **Browser Automation Agent**.

```
       +-------------------------------------------------------------+
       |                  FRONTEND HUD LAYER (Browser)               |
       |  - Speech-To-Text (SpeechRecognition with Karen wake words) |
       |  - Text-To-Speech (SpeechSynthesis with Pitch/Rate/Voice)   |
       |  - Arc Reactor Animation Controller (Idle/Listening/Speaking)|
       |  - Diagnostics Visualization (SVG Progress Rings & Charts)  |
       |  - Manual Control Panel & Live Activity Terminal            |
       +------------------------------+------------------------------+
                                      |
                      HTTP REST /     | Real-Time Diagnostics
                      JSON POST       | (WebSockets Stream)
                                      v
       +------------------------------+------------------------------+
       |                  FASTAPI ORCHESTRATION SERVER               |
       |  - Direct Controls Router (Mute, Volume, Brightness, Apps)   |
       |  - AI Semantic Command Pipeline                             |
       |  - WebSocket Diagnostics Telemetry Loop (1.5s interval)     |
       |  - Local Config Manager (API Key / Local Settings)          |
       +--------------+-------------------------------+--------------+
                      |                               |
                      v                               v
       +------------------------------+  +---------------------------+
       |     LOCAL-FIRST AI CORE      |  |  BROWSER AUTOMATION AGENT |
       |  - Ollama qwen3:1.7b ($0)    |  |  - Playwright Automation  |
       |  - Schema Validation         |  |  - DOM-First Scanning     |
       |  - Optional Gemini Cloud     |  |  - Interactive Safety Gate|
       +------------------------------+  +---------------------------+
```

---

## 🚀 Key Capabilities

- **Local-First & 100% Free**: Default execution powered entirely by local Ollama (`qwen3:1.7b`) at $0.00 cloud cost.
- **Hardware Telemetry**: Real-time streaming of CPU load, memory usage, disk utilization, temperature, and battery telemetry via WebSockets.
- **Native Wayland & GNOME Controls**: Volume, brightness, Wi-Fi toggling, Bluetooth management, Do Not Disturb, screenshot capture via XDG Desktop Portal, and media playback.
- **Application Orchestration**: Allowlist-secured launching for Chrome, Spotify, VS Code, Files/Nautilus, Terminal/Ptyxis, and user-approved desktop applications.
- **Voice Engine**: Multi-tier vocal synthesis pipeline featuring ElevenLabs cloud audio with automatic fallback to local `espeak-ng` WAV generation and browser WebSpeech synthesis.
- **Browser Automation**: Autonomous navigation, form typing, element interaction, and gated confirmation safety gates with real-time screenshot feed and step ceilings.

---

## 🗣️ Assistant Commands

These run locally without calling an AI model:

| Area | Examples |
|------|----------|
| Reminders | `remind me in 10 minutes to stretch`, `set a timer for 5 minutes`, `list my reminders`, `cancel reminder 2` |
| To-dos | `add buy milk to my todo list`, `list my todos`, `complete todo 1` |
| Notes | `take a note call the lab`, `read my notes` |
| Information | `set my city to Pune`, `weather`, `news`, `search the web for Linux`, `daily briefing` |
| System | `spotify volume 40`, `mute firefox`, `keyboard backlight 50`, `display info`, `clean up disk`, `check for updates` |
| Google (read-only) | `my calendar`, `check my email` |
| Display | `list resolutions`, `set resolution 1280x720`, `keep resolution` |
| Follow-ups | `a bit more`, `do that again`, `turn it up`, `open the second one`, `undo` |

Weather (Open-Meteo), news (RSS) and web answers (DuckDuckGo) need an internet connection but no account. Disk cleanup only removes thumbnail and pip cache files older than 7 days, after you confirm. Reminders, to-dos and notes are stored in `data/`.

---

### Connecting Google Calendar and Gmail (optional)

1. In [Google Cloud Console](https://console.cloud.google.com/), create a project and enable the **Google Calendar API** and **Gmail API**.
2. Configure the OAuth consent screen and add your own account as a test user.
3. Create an OAuth client of type **Desktop app**, download its JSON and save it as `google_client.json` in the project folder.
4. Run `python google_services.py` and sign in.

Access is read-only: today's events, and the sender and subject of unread mail (never message bodies). Google expires sign-ins after 7 days while the consent screen is in "Testing"; publish it to "In production" to avoid that.

Email, calendar, news, notes and search results are not added to the AI's conversation history, and are only spoken with the local voice.

### Display resolution

Needs GNOME 48 or later (`gdctl`) and exactly one monitor. The change is temporary and reverts after 20 seconds unless you say `keep resolution`.

---

## 📦 Quick Start & Installation

### Prerequisites
- Fedora 44 (or compatible Linux distribution running GNOME/Wayland)
- Python 3.10+
- System packages: `sudo dnf install playerctl brightnessctl wireplumber pulseaudio-utils espeak-ng wl-clipboard libnotify python3-dbus python3-gobject`
- Ollama (optional but recommended for local $0.00 inference): `ollama run qwen3:1.7b`

### Setup

```bash
# Clone the repository
git clone https://github.com/Atharva2093/karen.git
cd karen

# Launch setup script (creates virtual environment and installs dependencies)
./run.sh
```

Navigate to `http://127.0.0.1:8002` to access the KAREN Mission Control HUD.

To start KAREN automatically at login, run `./install.sh` after the first `./run.sh`. If you already have a `venv` without system packages, delete it first so screenshots can use the system D-Bus bindings.

### Tests

```bash
pip install -r requirements-dev.txt
python -m pytest
```

---

## ⚙️ Configuration

Copy `config.example.json` to `config.json` to customize settings:

```json
{
  "ai_provider": "local",
  "local_model": "qwen3:1.7b",
  "local_endpoint": "http://127.0.0.1:11434",
  "gemini_api_key": "",
  "auth_token": "your_secure_local_token_here",
  "elevenlabs_api_key": "",
  "elevenlabs_voice_id": "nPczCjzI2devNBz1zQrb",
  "elevenlabs_model_id": "eleven_turbo_v2_5"
}
```

---

## 🛡️ Security & Privacy

- **Localhost-Only Binding**: Backend binds strictly to `127.0.0.1:8002`.
- **Token Authentication**: All REST and WebSocket endpoints require authorization headers.
- **Strict Allowlist**: Arbitrary shell execution is completely forbidden. Only pre-approved, sandboxed system controls and allowlisted application binaries may be executed.
- **Safety Confirmation Gates**: Destructive actions (lock, suspend) and sensitive browser automation steps require explicit user authorization before execution.

---

## 📚 Documentation

Detailed documentation is available in the [`docs/`](docs/) directory:
- [`docs/PROJECT_STATE.md`](docs/PROJECT_STATE.md) — Comprehensive system status and capability registry.
- [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) — Architectural design, data flows, and subsystem specifications.
- [`docs/FEATURE_VERIFICATION_MATRIX.md`](docs/FEATURE_VERIFICATION_MATRIX.md) — Feature verification results and evidence.
- [`docs/AI_AGENT_GUIDE.md`](docs/AI_AGENT_GUIDE.md) — Developer and agent contribution guidelines.
- [`docs/CHANGELOG.md`](docs/CHANGELOG.md) — Detailed version history and changelog.
