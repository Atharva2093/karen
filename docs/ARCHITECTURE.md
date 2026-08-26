# KAREN Technical Architecture

**Version**: 1.0  
**Last Updated**: August 24, 2026

This document describes the technical design, system components, data flow, and integration points for KAREN

---

## 🏗️ System Overview

```
┌─────────────────────────────────────────────────────────────┐
│                    BROWSER (Firefox/Chrome)                 │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │          Frontend HUD (static/hud.html)               │  │
│  │  • Arc Reactor Core (voice trigger)                   │  │
│  │  • Diagnostics Display (CPU, RAM, Disk, Temp)        │  │
│  │  • Control Panel (volume, brightness, media)         │  │
│  │  • WebSocket Telemetry Receiver                      │  │
│  │  • Voice Settings (TTS profile, rate, pitch)         │  │
│  │  • Activity Log Console                              │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                              │
│  ┌───────────────────────────────────────────────────────┐  │
│  │       Frontend Controller (static/app.js)             │  │
│  │  • WebSocket Connection Manager                      │  │
│  │  • Web Speech API Integration (STT)                  │  │
│  │  • Voice output integration (ElevenLabs primary; local espeak-ng fallback)             │  │
│  │  • REST API Client                                   │  │
│  │  • State Management                                  │  │
│  │  • UI Event Handlers                                 │  │
│  └───────────────────────────────────────────────────────┘  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                REST   │ WebSocket
                JSON   │ Telemetry
                       ↓
┌──────────────────────────────────────────────────────────────┐
│           FastAPI Server (main.py)                           │
│           Listening: 127.0.0.1:8002                          │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ REST API Endpoints                                  │   │
│  │  POST /api/control/volume    → system_control      │   │
│  │  POST /api/control/brightness → system_control     │   │
│  │  POST /api/control/media     → system_control      │   │
│  │  POST /api/control/app       → system_control      │   │
│  │  POST /api/control/lock      → system_control      │   │
│  │  POST /api/control/suspend   → system_control      │   │
│  │  POST /api/command           → ai_provider         │   │
│  │  POST /api/settings          → config.json         │   │
│  │  GET /api/settings           → config.json         │   │
│  │  POST /api/browser/start     → browser_agent       │   │
│  │  GET /api/browser/status     → browser_agent       │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ WebSocket Endpoint (/ws/stats)                      │   │
│  │  • 1.5-second telemetry stream                      │   │
│  │  • system_control.get_system_stats()                │   │
│  │  • Streams: CPU, RAM, Disk, Temp, Volume, etc.     │   │
│  │  • Live browser task update broadcasts              │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ Core Processing                                     │   │
│  │  • ai_provider.py (LocalOllama / Gemini Abstraction)│   │
│  │  • ai_agent.py (KarenAction schema & routing)     │   │
│  │  • browser_agent.py (Playwright automation)        │   │
│  │  • system_control.py (OS command execution)        │   │
│  └─────────────────────────────────────────────────────┘   │
└──────────────────────┬──────────────────────────────────────┘
                       │
      Subprocess Calls │ System APIs
             D-Bus     │
                       ↓
┌──────────────────────────────────────────────────────────────┐
│         System Control Layer (system_control.py)             │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                │
│  │ Audio Control    │  │ Display Control  │                │
│  │  • wpctl         │  │  • brightnessctl │                │
│  │  • PipeWire      │  │  • /sys/class/   │                │
│  │  • Volume        │  │  • Brightness    │                │
│  │  • Mute          │  │  • Monitors      │                │
│  └──────────────────┘  └──────────────────┘                │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                │
│  │ Media Control    │  │ Power Management │                │
│  │  • playerctl     │  │  • loginctl      │                │
│  │  • Play/Pause    │  │  • D-Bus         │                │
│  │  • Next/Prev     │  │  • Lock screen   │                │
│  │  • Stop          │  │  • Suspend       │                │
│  └──────────────────┘  └──────────────────┘                │
│                                                              │
│  ┌──────────────────┐  ┌──────────────────┐                │
│  │ System Telemetry │  │ Utilities        │                │
│  │  • psutil        │  │  • xdg-open      │                │
│  │  • CPU/RAM/Disk  │  │  • wl-copy/paste │                │
│  │  • Temperature   │  │  • notify-send   │                │
│  │  • Processes     │  │  • Screenshots   │                │
│  └──────────────────┘  └──────────────────┘                │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ↓
┌──────────────────────────────────────────────────────────────┐
│         Fedora 44 Operating System (GNOME/Wayland)           │
│                                                              │
│  • WirePlumber / PipeWire (audio daemon)                    │
│  • brightnessctl utility                                    │
│  • playerctl (MPRIS media daemon)                           │
│  • loginctl (systemd session management)                    │
│  • D-Bus (inter-process communication)                      │
│  • Chromium Browser (/usr/bin/chromium-browser)             │
│  • XDG Desktop Portal (screenshots, file dialogs)           │
│  • Wayland display server                                   │
│  • GNOME Shell (desktop environment)                        │
└──────────────────────────────────────────────────────────────┘
```

---

## 🔀 Data Flow Patterns

### Pattern 1: Direct Control (Fastest Path)

Used for volume, brightness, media, app launch, lock, suspend.

```
Browser Button Click
        ↓
static/app.js (onVolumeChange)
        ↓
REST POST /api/control/volume { action: "10%" }
        ↓
main.py route handler
        ↓
system_control.set_volume("+10%")
        ↓
subprocess.run("wpctl set-volume @DEFAULT_AUDIO_SINK@ 10%+")
        ↓
Fedora OS (WirePlumber)
        ↓
Audio hardware
        ↓
Response 200 OK
        ↓
Browser updates UI
```

**Latency**: ~50-100ms (direct subprocess call, no LLM)

### Pattern 2: Semantic Command (AI Path)

Used for natural language voice/text commands.

```
User speaks "Turn the volume down"
        ↓
static/app.js (onSpeechResult)
        ↓
REST POST /api/command { input: "turn the volume down" }
        ↓
main.py (route /api/command)
        ↓
ai_agent.parse_command(input, system_stats)
        ↓
Google Gemini 2.5 Flash API (with system context)
        ↓
Returns KarenAction JSON:
{
  "response": "Lowering volume",
  "volume_change": "-10%",
  "media_action": null,
  ...
}
        ↓
main.py validates against schema
        ↓
Execute actions: system_control.set_volume("-10%")
        ↓
Response with action results
        ↓
Browser receives response
        ↓
TTS response: ElevenLabs synthesis when configured; local espeak-ng fallback when unavailable
```

**Latency**: ~1-2 seconds (includes Gemini API round-trip)

### Pattern 3: WebSocket Telemetry (Continuous Stream)

Used for real-time hardware metrics.

```
Browser opens WebSocket /ws/stats
        ↓
main.py (WebSocket route handler)
        ↓
Async loop every 1.5 seconds:
  system_control.get_system_stats()
  → psutil queries (CPU, RAM, disk)
  → read /sys/class/thermal (temperature)
  → wpctl get-volume (current volume)
  → brightnessctl get (current brightness)
        ↓
Serialize stats to JSON
        ↓
WebSocket.send(stats_json)
        ↓
static/app.js receives via onmessage handler
        ↓
Update DOM elements:
  • cpu-ring scale
  • mem-ring scale
  • disk-ring scale
  • temp-text innerHTML
  • volume-slider value
  • brightness-slider value
        ↓
CSS animations smoothly scale SVG rings
```

**Latency**: ~1.5s update interval (by design, batched)

### Pattern 4: Browser Automation (Phase 11 & Local-First)

Used for web task automation with Playwright.

```
User speaks "Fill out the feedback form"
        ↓
REST POST /api/command with browser task
        ↓
main.py (starts browser automation sequence)
        ↓
browser_agent.py starts Playwright session:
  → launch_persistent_context(
    executable_path="/usr/bin/chromium-browser",
    user_data_dir="~/.config/chromium"
  )
        ↓
browser_agent.read_page_state()
  → Query DOM for interactive elements
  → Assign data-karen-id / data-jarvis-id to interactable items
  → Extract labels, types, values
  → Capture page screenshot for HUD
        ↓
ai_provider.get_ai_provider().generate_browser_action()
  → DOM-First Local Reasoning (LocalOllamaProvider default, $0.00 cost)
  → Evaluates goal, URL, page title, profile data, and interactive elements list
  → Generates BrowserAction JSON
        ↓
browser_agent.execute_action()
  → Fill text input / type
  → Click button / option
  → Press enter
  → Scroll
        ↓
Classify action as SAFE or GATED
        ↓
If GATED (submit, delete, pay):
  → Pause execution
  → Return visual confirmation prompt
  → Wait for user manual approval in HUD modal
        ↓
If user approves:
  → Resume and execute gated action
  → Return completion status
        ↓
Check 25-step execution ceiling:
  → If current_step > 25: halt cleanly, close browser context, prevent runaway cost
        ↓
Broadcast status update to WebSocket clients & REST endpoint
```

**Latency**: ~0.8-2.0s per step (Local DOM-first inference + Playwright interaction)

---

## 🧩 Core Components

### 1. main.py (FastAPI Server)

**Responsibility**: HTTP/WebSocket server, request routing, orchestration, telemetry broadcast

**Key Functions**:
- `app` (FastAPI instance) — Server definition
- Routes:
  - `POST /api/control/volume` — Direct volume control
  - `POST /api/control/brightness` — Direct brightness control
  - `POST /api/control/media` — Direct media control
  - `POST /api/control/app` — App launcher (allowlist enforced)
  - `POST /api/control/lock` — Screen lock (confirmation gate)
  - `POST /api/control/suspend` — System suspend (confirmation gate)
  - `POST /api/command` — Semantic command (routed via `ai_provider.py`)
  - `POST /api/settings` — Config save (AI provider, local model/endpoint, API keys)
  - `GET /api/settings` — Config read & provider health
  - `POST /api/browser/start` — Browser automation start
  - `GET /api/browser/status` — Browser automation telemetry
  - `POST /api/browser/confirm` — Browser gate approval/abort
  - `WebSocket /ws/stats` — Real-time telemetry stream
  - `GET /` — Static HTML serve with auth token injection

**Dependencies**:
- `system_control.py` — OS operations
- `ai_provider.py` — Local Ollama / Gemini AI abstraction
- `ai_agent.py` — Action schema definitions
- `browser_agent.py` — Browser automation
- `config.json` — Settings storage

**Key State**:
- `active_browser_task` — Currently running Playwright session & provider-agnostic token/cost tracking
- `pending_destructive_action` — In-flight system lock/suspend confirmation

### 2. ai_provider.py (AI Provider Abstraction Layer)

**Responsibility**: Decoupled AI inference engine with local-first offline default ($0.00 cost) and optional Gemini cloud fallback.

**Classes & Architecture**:
- `BaseAIProvider` (ABC):
  - `generate_action(user_input, system_stats, history)` → KarenAction dict
  - `generate_browser_action(goal, last_url, elements, history, page_title, personal_profile, screenshot_b64)` → BrowserAction dict
  - `health_check()` → Health and reachability status
  - `get_info()` → Provider metadata and pricing structure

- `LocalOllamaProvider` (Default):
  - Incurs **$0.00** mandatory cloud/API cost (100% offline).
  - Connects to local Ollama daemon at `http://127.0.0.1:11434`.
  - Default tested model: `qwen3:1.7b` (configurable to `qwen2.5:3b`, `llama3.2:3b`, etc.).
  - Enforces Pydantic schema constraints (`format='json'`).
  - Implements DOM-first browser action selection.
  - Returns structured `_usage` telemetry (`estimated_cost_usd = 0.0`).

- `GeminiProvider` (Optional):
  - Cloud compatibility provider using Google GenAI SDK (`gemini-2.5-flash`).
  - User opt-in only; requires `GEMINI_API_KEY`.
  - Never silently called when local provider is active.
  - Extracts exact `response.usage_metadata` and calculates official cloud pricing.

- `get_ai_provider(provider_type, config)`:
  - Dynamic factory instantiating the configured active provider.

### 3. ai_agent.py (Action Schemas & System Guidelines)

**Responsibility**: Pydantic schema validation, system instructions, and Butler persona.

**Key Classes**:
- `KarenAction` (Pydantic model) — Structured system command schema
- `ApprovedAction` (Pydantic model) — Pre-approved safe system action schema
- `SYSTEM_INSTRUCTION` — Butler personality, Fedora Linux guidelines, and schema enforcement prompt
- `query_karen(user_input, ...)` — Backward-compatible dispatcher delegating to `get_ai_provider()`

### 4. browser_agent.py (Playwright Automation & DOM Scanner)

**Responsibility**: Web task automation with Playwright

**Key Functions**:
- `launch_browser()` → Persistent context
  - Executable: `/usr/bin/chromium-browser` (dynamic fallback to detected browsers)
  - User data dir: `~/.config/chromium`
  - Headless: False (visible window)
  - Wayland: Native support

- `read_page_state()` → Structured DOM element inventory
  - Injects `data-karen-id / data-jarvis-id` attributes into interactive elements (inputs, buttons, select, links)
  - Returns structured list of tag, type, label, value, and options
  - Captures screenshot for HUD visual feed

- `execute_action(action_spec)` → Result
  - Types text, clicks elements, selects options, scrolls, presses enter

- `classify_action(action)` → SAFE | GATED
  - SAFE: Text input, non-destructive navigation/clicks
  - GATED: Submit, delete, pay, checkout, send (pauses for user confirmation)

**Personal Profile Vault**:
- Reads `personal_profile.json` (chmod 600) for autofilling standard user details (name, email, address).

### 5. system_control.py (OS Interface)

**Responsibility**: Low-level OS interaction via subprocess, D-Bus, and system utilities with 5-second timeout enforcement.

---

## 🔌 External & Local Integrations

### Local Ollama Daemon (Primary AI Engine)

**Integration Point**: `ai_provider.py` → HTTP REST (`http://127.0.0.1:11434`)

**Flow**:
1. Connects to `http://127.0.0.1:11434/api/chat`
2. Passes system prompt, user request, and system statistics
3. Requests JSON format adhering to Pydantic schema
4. Validates output with Pydantic (`KarenAction` or `BrowserAction`)
5. Extracts token counts (`prompt_eval_count`, `eval_count`)
6. Reports **$0.00** estimated cloud cost

### Google Gemini API (Optional Cloud Fallback)

**Integration Point**: `ai_provider.py` → `google.genai` SDK

**Flow**:
1. Active only when user explicitly selects `"gemini"` in Settings and configures an API key
2. Calls `generate_content()` with schema configuration
3. Extracts exact token usage from `response.usage_metadata`
4. Calculates official per-million token rates into `estimated_cost_usd`

### ElevenLabs TTS API

**Integration Point**: `static/app.js` → Fetch to ElevenLabs endpoint

**Flow**:
1. Check ElevenLabs API key in config
2. Prepare voice ID and text
3. Call ElevenLabs API
4. Receive audio stream
5. Play via `<audio>` tag

**Fallback**: If ElevenLabs is unavailable or not configured, use local espeak-ng

### Playwright (Browser Automation)

**Integration Point**: `main.py` + `browser_agent.py`

**Setup**:
```python
browser = await playwright.chromium.launch_persistent_context(
  executable_path="/usr/bin/chromium-browser",
  user_data_dir="~/.config/chromium",
  headless=False
)
```

**Capabilities**:
- Page navigation
- DOM element interaction
- Form filling
- Screenshot capture
- JavaScript evaluation
- Network interception (rate limit handling)

---

## 🔐 Security Boundaries

### Boundary 1: Network Access

**Design**: Localhost-only binding

```
FastAPI → bind_to = 127.0.0.1:8002
         (rejects all non-localhost connections)
```

**Prevents**: Remote attackers from accessing the API

### Boundary 2: Authentication

**Design**: Shared secret in request headers

```
Every REST request requires:
  Authorization: Bearer <shared_secret_from_config.json>

Validated in main.py before route execution
```

**Prevents**: Unauthorized applications from issuing commands

### Boundary 3: Command Validation

**Design**: Action schema validation + allowlist

```
Gemini output must match KarenAction schema
Apps must be in approved_apps.json allowlist
Commands must match safe subsets (no arbitrary shell)
```

**Prevents**: Gemini API compromise from executing arbitrary code

### Boundary 4: Process Timeout

**Design**: 5-second timeout on all shell commands

```python
subprocess.run(cmd, timeout=5)  # Raises TimeoutError if exceeded
```

**Prevents**: Runaway processes hanging the system

### Boundary 5: Confirmation Gates

**Design**: Destructive actions require user approval

```
Browser agent detects GATED actions (submit, delete, pay)
Pauses execution and displays HUD confirmation prompt
Resumes only after user manual approval
```

**Prevents**: Unintended data loss or financial impact

### Boundary 6: File Permissions

**Design**: Sensitive files with restricted permissions

```
personal_profile.json    chmod 600 (owner read/write only)
config.json              chmod 600 (secrets stored here)
```

**Prevents**: Unauthorized data access

---

## 🔄 Error Handling

### HTTP Errors

| Scenario | Response | Handler |
|----------|----------|---------|
| Invalid endpoint | 404 | FastAPI default |
| Missing auth token | 401 | main.py middleware |
| Invalid request body | 400 | FastAPI validation |
| Timeout on command | 500 | system_control.py exception |
| Gemini API error | 500 + retry | ai_agent.py backoff |

### WebSocket Errors

| Scenario | Response | Handler |
|----------|----------|---------|
| Client disconnect | Clean close | FastAPI auto-cleanup |
| Server error in loop | Reconnect with backoff | static/app.js |
| Telemetry parse error | Skip frame, continue | main.py exception handling |

### Voice Errors

| Scenario | Response | Handler |
|----------|----------|---------|
| STT not available | Fallback to text input | static/app.js graceful degrade |
| TTS not available | Fall back to local espeak-ng | ElevenLabs → espeak-ng |
| No API key | Disable ElevenLabs, use browser voice | config.json check |

---

## 📊 Performance Characteristics

| Operation | Typical Latency | Bottleneck |
|-----------|-----------------|-----------|
| Direct volume change | 50-100ms | Subprocess call + OS |
| Direct brightness change | 50-100ms | Subprocess call + OS |
| Direct media control | 30-50ms | playerctl subprocess |
| Semantic command | 1-2 seconds | Gemini API round-trip |
| WebSocket telemetry | 1.5s interval | Design (not bottleneck) |
| Browser automation step | 1-5s | Gemini + Playwright interaction |
| Voice input capture | 2-5s | User speech duration |
| Voice output (TTS) | Varies | ElevenLabs API or espeak-ng |

**Optimization Strategy**:
- Direct controls bypass LLM (fastest path for common operations)
- Telemetry batched to 1.5s interval (reduce network overhead)
- Gemini used only for semantic understanding (necessary latency)
- Browser automation steps parallelized where possible (rate limit controlled)

---

## 🧪 Testing Interfaces

### Backend Testing

```python
# Test direct control
curl -X POST http://127.0.0.1:8002/api/control/volume \
  -H "Authorization: Bearer <token>" \
  -d '{"action": "+10%"}'

# Test semantic command
curl -X POST http://127.0.0.1:8002/api/command \
  -H "Authorization: Bearer <token>" \
  -d '{"input": "turn volume down"}'

# Check settings
curl -X GET http://127.0.0.1:8002/api/settings \
  -H "Authorization: Bearer <token>"
```

### Frontend Testing

```javascript
// Test WebSocket connection
ws = new WebSocket('ws://127.0.0.1:8002/ws/stats');
ws.onmessage = (e) => console.log(JSON.parse(e.data));

// Test REST endpoints
fetch('/api/control/volume', {
  method: 'POST',
  headers: { 'Authorization': 'Bearer <token>' },
  body: JSON.stringify({ action: '+10%' })
});
```

### System Testing

```bash
# Test systemd service
systemctl --user status jarvis.service
systemctl --user restart jarvis.service

# Test CLI triggering
bash trigger_voice.sh

# Test browser automation
python -c "import browser_agent; ..." 
```

---

## 📈 Scalability & Limitations

**Current Design Assumptions**:
- Single user, single session
- Localhost-only access
- One active browser automation task at a time
- 1.5-second telemetry interval
- 5-second command timeout

**Scaling Limitations**:
- Not designed for multi-user (would need sessions)
- Not designed for remote access (security model assumes localhost)
- Not designed for simultaneous browser tasks (would cause conflicts)
- Telemetry stream not optimized for high-frequency updates

**Capacity**:
- Can handle typical user interactions (voice/button clicks)
- Can handle 10+ page visits in browser automation sequence
- Telemetry sustainable indefinitely (low CPU overhead)
- Gemini rate limited by API (built-in backoff)

---

## 🔮 Architecture Evolution

**Planned Changes** (from IMPLEMENTATION_PLAN.md):

- **Phase 5**: UI redesign (visual only, no architecture changes)
- **Phase 7**: Per-app volume control (extends system_control.py)
- **Phase 8**: Local reminders (adds JSON event store)
- **Phase 9**: Contextual alerts (extends telemetry logic)
- **Phase 10**: External data (adds weather/news APIs)

**No Breaking Changes Anticipated**: Architecture is stable and extensible.

---

**This architecture is the documented design baseline for the single-user Fedora 44 target. Individual features are considered production-ready only when their implementation and verification status in PROJECT_STATE.md and VERIFICATION.md supports that claim. Modifications should maintain the separation of concerns (frontend ↔ backend ↔ OS) and security boundaries (localhost, auth, validation).**
