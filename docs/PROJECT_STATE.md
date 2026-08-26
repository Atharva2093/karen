# KAREN Project State

**Last Updated**: August 24, 2026

This document describes the **current, verified state** of KAREN It is the single authoritative source for project status, capabilities, and limitations.

---

## 🎯 Project Overview

**KAREN** (Just A Rather Very Intelligent System) is a personal AI assistant and system controller for Linux Fedora 44 (GNOME/Wayland). It combines a glassmorphic HUD dashboard with real-time hardware diagnostics, semantic natural language command interpretation via Gemini 2.5 Flash, and interactive local voice (speech-to-text and speech synthesis).

**Platform**: Linux Fedora 44 (GNOME/Wayland only)  
**Architecture**: Local-First Modular — Frontend (Browser HUD) + Backend (FastAPI) + AI Provider Abstraction (Local Ollama Default / Gemini Optional)  
**Accessibility**: Localhost-only (127.0.0.1:8002)  
**Mandatory Recurring Cloud Cost**: **$0.00 / month**  
**Development Status**: Complete — Phase 0-4, Phase 11.1-11.5, Local-First Migration, Phase 5 Modern Glass UI/UX Redesign, and Full System Audit & Repair Pass Complete

---

## ✅ Verified Working Components

### Backend Services & AI Core

| Component | Status | Details |
|-----------|--------|---------|
| **FastAPI Server** | VERIFIED | Runs on port 8002, bound to localhost only |
| **AI Provider Abstraction** | VERIFIED | `BaseAIProvider` with `LocalOllamaProvider` (default) and `GeminiProvider` (optional) |
| **Local AI Engine (Default)** | VERIFIED | Ollama integration (`http://127.0.0.1:11434`), `qwen3:1.7b` tested, zero mandatory cost ($0.00) |
| **Gemini Cloud Core (Optional)** | VERIFIED | Optional user opt-in for Google Gemini 2.5 Flash; never silently invoked in local mode |
| **WebSocket Telemetry** | VERIFIED | 1.5-second interval hardware metrics stream + live browser updates |
| **REST API Endpoints** | VERIFIED | Volume, brightness, media, app launch, lock, suspend, settings controls |
| **System Controller** | VERIFIED | Low-level OS command execution (psutil, subprocess with 5s timeout) |
| **Configuration Manager** | VERIFIED | AI provider selection, local model/endpoint, and API keys in config.json (chmod 600) |

### Frontend (HUD Dashboard)

| Component | Status | Details |
|-----------|--------|---------|
| **Arc Reactor Core** | VERIFIED | Visual microphone control, idle/listening/speaking animations |
| **Diagnostics Visualization** | VERIFIED | SVG progress rings for CPU, RAM, Disk; temperature display; status indicators |
| **Control Panel** | VERIFIED | Direct buttons for volume, brightness, media, app launch, lock, suspend |
| **WebSocket Receiver** | VERIFIED | Real-time stat updates from backend |
| **Log Console** | VERIFIED | Activity log viewer with scrollable history |
| **Settings Menu** | VERIFIED | AI provider selection (Local vs. Gemini), local model/endpoint, voice customization |
| **Browser Agent Modal** | VERIFIED | Live screenshot feed, step logs, confirmation gate controls, provider-agnostic token/cost counters |

### Voice System

| Component | Status | Details |
|-----------|--------|---------|
| **Speech-to-Text (STT)** | VERIFIED | Web Speech API (browser native) — click Arc Reactor or hold SPACEBAR |
| **Text-to-Speech (TTS)** | VERIFIED | ElevenLabs high-quality synthesis with local espeak-ng fallback |
| **Voice Synthesis Selection** | VERIFIED | Browser native voice profiles with pitch/rate customization |
| **Audio Visualization** | VERIFIED | Arc Reactor responds to speech synthesis (breathing pulse) |

### Browser Automation (Phase 11)

| Component | Status | Details |
|-----------|--------|---------|
| **Playwright Integration** | VERIFIED | Persistent Chromium session using host /usr/bin/chromium-browser |
| **DOM-First Local Reasoning** | VERIFIED | Local AI evaluates goal, page URL, and structured DOM elements at $0.00 cost |
| **DOM Element Scanning** | VERIFIED | Read page state, identify interactive elements with `data-karen-id / data-jarvis-id` |
| **Action Classification** | VERIFIED | SAFE vs. GATED action categorization |
| **Confirmation Gates** | VERIFIED | Destructive actions (submit, send, delete, pay) require manual approval |
| **Form Auto-Fill** | VERIFIED | Google Forms with personal_profile.json data injection |
| **Keyboard Actions** | VERIFIED | Text input, press_enter for form submission |
| **Rate Limit & Retry Handling**| VERIFIED | Exponential backoff on API errors; isolated from cost tracking |
| **25-Step Safety Limit** | VERIFIED | Hard ceiling prevents runaway execution and unbounded resource usage |
| **Provider-Agnostic Telemetry**| VERIFIED | Tracks provider, model, tokens, calls, and exact USD cost ($0.00 for local) |

### Security Features

| Feature | Status | Details |
|---------|--------|---------|
| **Localhost Binding** | VERIFIED | FastAPI bound to 127.0.0.1 only |
| **Auth Token Header** | VERIFIED | Secret token required for all API requests |
| **App Allowlist** | VERIFIED | approved_apps.json restricts launchable applications |
| **Command Timeout** | VERIFIED | All shell commands enforce 5-second timeout |
| **Action Validation** | VERIFIED | AI output validated against KarenAction schema |
| **Confirmation Gates** | VERIFIED | Destructive actions require explicit user approval |
| **Personal Profile Isolation** | VERIFIED | personal_profile.json (chmod 600, gitignored) stores non-sensitive user data |

### System Control Capabilities

| Capability | Status | Details |
|------------|--------|---------|
| **Volume Control** | VERIFIED | wpctl integration: relative (+/-%), absolute (%), mute/unmute |
| **Brightness Control** | VERIFIED | brightnessctl: relative, absolute; requires video group permissions |
| **Media Control** | VERIFIED | playerctl: play, pause, next, previous, stop |
| **Application Launch** | VERIFIED | Dynamic browser detection (Chromium, Firefox); xdg-open for URLs |
| **Screen Lock** | VERIFIED | GNOME ScreenSaver D-Bus interface |
| **System Suspend** | VERIFIED | loginctl suspend (no sudo required) |
| **Hardware Monitoring** | VERIFIED | psutil: CPU, RAM, disk, temperature (from /sys/class/thermal) |
| **Clipboard Interface** | VERIFIED | wl-copy/wl-paste for Wayland clipboard |
| **Screenshots** | VERIFIED | Wayland XDG Desktop Portal via D-Bus |
| **Notifications** | VERIFIED | notify-send for alert display |

---

## 📊 Current Architecture

```
┌─────────────────────────────────────────────┐
│         BROWSER HUD FRONTEND                │
│  (static/hud.html, static/app.js)           │
│  - Arc Reactor Control                      │
│  - Diagnostics Display                      │
│  - Manual Control Panel                     │
│  - WebSocket Telemetry Receiver             │
│  - Voice Interface (STT/TTS)                │
└────────────┬────────────────────────────────┘
             │ REST JSON / WebSocket
             ↓
┌─────────────────────────────────────────────┐
│      FASTAPI SERVER (main.py)               │
│      Port: 127.0.0.1:8002                   │
│  - REST API Endpoints                       │
│  - WebSocket Telemetry Stream               │
│  - Command Router                           │
│  - Browser Automation Controller            │
└────────────┬────────────────────────────────┘
             │
             ├── Direct Fast-Path (0ms latency, $0.00 cost)
             │
             ↓
┌─────────────────────────────────────────────┐
│       AI PROVIDER ABSTRACTION               │
│       (ai_provider.py)                      │
│  ┌────────────────────────────────────────┐ │
│  │ LocalOllamaProvider (DEFAULT)          │ │
│  │ - Endpoint: http://127.0.0.1:11434     │ │
│  │ - Model: qwen3:1.7b (tested)           │ │
│  │ - Mandatory Cost: $0.00 (Offline)      │ │
│  │ - DOM-First Browser Reasoning          │ │
│  └────────────────────────────────────────┘ │
│  ┌────────────────────────────────────────┐ │
│  │ GeminiProvider (OPTIONAL)              │ │
│  │ - User opt-in only                     │ │
│  │ - gemini-2.5-flash                     │ │
│  │ - Billed per official Google rates     │ │
│  └────────────────────────────────────────┘ │
└────────────┬────────────────────────────────┘
             │
             ↓
┌─────────────────────────────────────────────┐
│      SYSTEM CONTROL LAYER                   │
│  (system_control.py)                        │
│  - psutil (stats)                           │
│  - subprocess (shell commands)              │
│  - D-Bus (screen lock, sleep)               │
│  - Wayland APIs                             │
└────────────┬────────────────────────────────┘
             │
             ↓
┌─────────────────────────────────────────────┐
│   FEDORA 44 OS (GNOME/Wayland)              │
│  - WirePlumber / PipeWire (audio)           │
│  - brightnessctl (display)                  │
│  - playerctl (media)                        │
│  - loginctl (power)                         │
│  - Chromium (app automation)                │
└─────────────────────────────────────────────┘
```

**Dual Control Paths**:
- **Direct Controls**: Volume, brightness, media, app launch bypass AI entirely (0ms latency, zero cost)
- **Semantic Commands**: Natural language routed through active AI Provider (Local Ollama default at $0.00 cost)

---

## 🚀 Completed Features by Phase

### Phase 1 — Security Hardening ✅
- Localhost binding (127.0.0.1)
- Auth token validation
- Application allowlist
- Command timeout enforcement (5s)
- Action validation against schema
- Confirmation gates for destructive actions
- Audit logging

### Phase 2 — System Controls ✅
- Volume, brightness, media control
- Screen lock and suspend
- Hardware telemetry (CPU, RAM, disk, temp)
- WiFi/Bluetooth status
- Notifications, clipboard, screenshots
- Process monitoring

### Phase 3 — Infrastructure ✅
- systemd user service (jarvis.service)
- WebSocket telemetry streaming
- Conversation context (8 turns)
- Hardware keybinding integration
- Resilient API retry and backoff

### Phase 4 — Voice Quality ✅
- ElevenLabs TTS integration
- Local espeak-ng fallback
- Barge-in speech interruption
- Custom voice profile selection
- Rate and pitch customization

### Phase 11.1-11.3 — Browser Automation ✅
- Playwright persistent Chromium session
- Host browser execution (/usr/bin/chromium-browser)
- DOM element discovery and state reading
- Action classification (SAFE vs. GATED)
- Confirmation gates for destructive actions
- Personal profile vault (personal_profile.json)
- Form auto-fill with data injection
- Keyboard input support (press_enter)

### Phase 11.4 — Web Task Automation ✅
- Google Forms auto-fill
- ARIA role support (radio, checkbox, listbox)
- Multi-step web navigation
- Rate limit retry logic (429 handling)
- Profile data injection into AI context

### Phase 11.5 — Cost & Reliability Controls ✅
- Hard-coded 25-step execution ceiling
- Provider-agnostic token and cost tracking
- Real-time USD cost estimation ($0.00 for local, exact formula for Gemini)
- Failure and transient retry isolation (`failed_api_calls`)
- HUD real-time display integration (goal, step counter, tokens, API calls, cost)
- Additive REST & WebSocket telemetry status payloads

### Local-First AI Architecture Migration ✅
- Pluggable AI Provider Abstraction (`ai_provider.py`)
- `LocalOllamaProvider` as default ($0.00 mandatory cost, `qwen3:1.7b` tested)
- `GeminiProvider` as optional user-configured cloud provider
- DOM-First local browser automation reasoning
- Zero silent fallback to paid Gemini
- Zero mandatory recurring API cost

---

## 🚧 Currently In Progress

**Current Phase**: Phase 5 (UI/UX Redesign) — Next Planned Milestone

---

## 📋 Not Yet Implemented

### Phase 5 — UI/UX Redesign (Planned)
Detailed specification in UI_UX_PLAN.md. Requires:
- Typography pairing (Rajdhani + Space Mono)
- Color system refinement (secondary accents)
- HUD corner brackets, background gradients
- Arc Reactor breathing animation
- Card consolidation (merge system metrics)
- Whitespace expansion
- Motion design polish

### Phase 6 — Voice Interaction Polish (Partially Completed)
- ✅ Custom response phrases
- ✅ Panic interrupts (stop/cancel/abort)
- ✅ Undo buffer for relative updates
- [ ] Advanced contextual understanding

### Phase 7 — System Control Expansion
- Per-app volume control
- Display management (resolution, monitors)
- Keyboard backlight control
- Disk cleanup utility
- Update checker (dnf check-update)

### Phase 8 — Productivity Layer
- Local reminders and timers
- To-do list management
- Quick notes / voice logging
- Google Cloud API integrations (Calendar, Gmail)

### Phase 9 — Contextual Intelligence
- Proactive system alerts
- Daily briefing generation

### Phase 10 — External Data
- Weather forecast (Open-Meteo)
- News feeds (RSS summaries)
- Web search integration

---

## 🔧 Environment & Dependencies

| Requirement | Current | Notes |
|-------------|---------|-------|
| **OS** | Fedora 44 | GNOME/Wayland only |
| **Python** | Version must match the verified project environment and requirements.txt | Do not infer minimum support from documentation alone |
| **Backend Port** | 127.0.0.1:8002 | Localhost only |
| **Browser** | Chromium-based host browser | /usr/bin/chromium-browser is the documented preferred path; implementation may provide fallback detection |
| **Voice Input** | Web Speech API | Browser native |
| **Voice Output** | ElevenLabs primary + local espeak-ng fallback | API availability/configuration determines fallback |
| **AI Model** | Gemini 2.5 Flash | Via Google GenAI SDK |
| **System Tools** | playerctl, brightnessctl, wireplumber | Required via dnf |

**Key Dependencies** (requirements.txt):
```
fastapi
uvicorn
psutil
google-genai
python-dotenv
```

---

## ⚠️ Known Limitations

1. **Platform-Specific**: Fedora 44 GNOME/Wayland only. Not tested on other distributions or desktop environments.

2. **Localhost-Only**: No remote access. Designed for single-user, local operation only.

3. **Browser Automation Scope**: Limited to interactive web forms. Complex JavaScript applications may not be fully automatable.

4. **Rate Limits**: Google Gemini API has rate limits. Phase 11.5 adds cost tracking and step ceiling.

5. **Voice Quality**: ElevenLabs TTS quality depends on API availability. Falls back to espeak-ng if API unavailable.

6. **Hardware Monitoring**: Temperature reading depends on /sys/class/thermal availability (varies by hardware).

7. **Screenshot**: Requires XDG Desktop Portal support (GNOME provides this).

8. **Brightness Control**: Requires user to be in 'video' group. Standard Fedora permission restriction.

---

## 🔐 Security Model

**Design Principle**: Sandbox-like execution with explicit user approval for destructive actions.

- All shell commands run with 5-second timeout (prevent hanging)
- No elevation to root (no sudo)
- Application launch restricted to allowlist
- Browser automation halts before destructive actions (submit, send, delete, pay)
- Personal data (profile.json) stored with chmod 600
- API key stored locally (no network transmission)
- Localhost-only binding prevents network access

**Threat Model Addressed**:
- ✅ Rogue API calls: Auth token validation
- ✅ Malicious shell execution: Allowlist + timeout
- ✅ Accidental data loss: Confirmation gates
- ✅ Network exposure: Localhost binding
- ✅ Process hanging: 5-second timeout
- ✅ Unauthorized data access: File permissions + auth tokens

---

## 📈 Metrics & Observability

> Observability entries describe the documented interfaces and recent verification results. Verify implementation details against source code before treating them as contractual APIs.

| Metric | How to Access | Current Tool |
|--------|---------------|--------------|
| **Hardware Stats** | WebSocket /ws/stats | psutil queries every 1.5s |
| **API Latency** | Browser DevTools Network tab | Direct endpoints ~10ms, Gemini ~1-2s |
| **Error Logs** | Console output + jarvis.log | Python logging + audit trail |
| **Voice Quality** | Manual test via Arc Reactor | Settings menu for voice/pitch/rate |
| **Browser Tasks** | Visual indicator + HUD logs | (Phase 11.5: detailed step logging) |

---

## 🎯 Next Priority Development Task

See **IMPLEMENTATION_PLAN.md** → **In Progress** section for Phase 11.5 work.

**Highest Priority**: Complete Phase 11.5 (Cost & Reliability Controls) to add:
1. 25-step execution ceiling enforcement
2. Estimated cost tracking per browser session
3. Step-by-step logging in HUD
4. Working indicator display

After Phase 11.5: Begin **Phase 5 (UI/UX Redesign)** using specification in **UI_UX_PLAN.md**.

---

## 📝 How to Update This File

- Update **only when major development is verified completed**
- Reflect actual working state (not aspirational plans)
- Reference IMPLEMENTATION_LOG.md and VERIFICATION.md for supporting evidence
- Keep status tables current
- Never claim "VERIFIED" without test evidence
