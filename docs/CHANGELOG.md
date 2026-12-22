# KAREN Changelog

All notable changes to KAREN are documented here.

The format is based on [Keep a Changelog](https://keepachangelog.com/), and this project adheres to [Semantic Versioning](https://semver.org/).

---

## [Unreleased] - December 2026

### Added
- Follow-up commands, clarification questions, server-side undo and audio/vibration cues
- Per-application volume, keyboard backlight, display listing, cache cleanup and update check
- Reminders, timers, to-dos and notes stored locally, with due-reminder alerts
- System alerts, daily briefing, weather, news and web answers
- Read-only Google Calendar and Gmail
- Display resolution changes with automatic revert
- Fonts and icons bundled, so the dashboard works offline
- `install.sh`, `requirements-dev.txt`

### Fixed
- The browser agent window never showed the Approve/Abort safety gate, logs or screenshot
- Wi-Fi, Bluetooth and DND buttons sent a value the server rejected, and fired twice
- Voice speed, pitch and voice selection in Settings had no effect
- "disable wifi connection" turned Wi-Fi on
- App launching, approval and browser screenshots depended on one machine's folder path

### Security
- Reject foreign Host headers (DNS rebinding could expose the auth token)
- Only installed applications' commands can be allowlisted
- Browser screenshots are no longer publicly served
- Personal and third-party text is kept out of model history and cloud speech
- Page text is no longer rendered as HTML; the browser agent is limited to http(s)

---

## [Unreleased]

### Planned
- Phase 5: UI/UX Aesthetic Redesign (glassmorphic polish, typography, and motion design)

---

## [1.1.0] — August 24, 2026

### Added
- **Local-First AI Provider Abstraction (`ai_provider.py`)**:
  - `LocalOllamaProvider` as default inference backend with **$0.00 mandatory recurring cloud cost**
  - Host Ollama daemon integration (`http://127.0.0.1:11434`, `qwen3:1.7b` tested)
  - DOM-First local browser reasoning for fast, zero-cost web automation
  - Optional `GeminiProvider` cloud fallback (never silently called when local mode is active)
  - Dynamic AI provider switching in Settings (`/api/settings`)
  - Provider-agnostic telemetry in browser task status payloads (`provider`, `model`, `is_local`)
- **Cost Tracking & Reliability Controls (Phase 11.5)**:
  - 25-step execution ceiling in browser agent loop to prevent runaway resource usage
  - Provider-agnostic token and cost tracking ($0.00 for local, exact per-million formula for Gemini)
  - Isolated failed calls / retry counter (`failed_api_calls`)
  - Real-time HUD indicators for goal, step counter (`X/25`), total tokens, API calls, and formatted USD cost (`$0.0000`)
- **Automated Test Suites**:
  - `tests/test_phase11_5.py` (12 unit/integration tests)
  - `tests/test_ai_provider.py` (10 unit/integration tests)

---

## [1.0.0] — August 24, 2026

> 1.0.0 represents the first stable documented baseline.

### Added

- **Browser Automation** (Phase 11): Playwright-based web task automation with user confirmation gates
  - Google Forms auto-fill support
  - DOM element discovery and interaction
  - Multi-step web navigation
  - Personal profile vault for convenient form pre-filling
  - Rate limit resilience (429 error handling)

- **Security Enhancements**
  - Action classification system (SAFE vs. GATED)
  - Confirmation gates for destructive actions (submit, delete, pay)
  - Increased timeout and error handling robustness

- **System Control**
  - Volume, brightness, media playback control
  - Screen lock and system suspend
  - App launcher with dynamic browser detection
  - Hardware telemetry (CPU, RAM, disk, temperature)

- **Voice System**
  - Speech-to-Text via Web Speech API
  - Text-to-Speech with ElevenLabs + local fallback
  - Custom voice profile selection (rate, pitch)
  - Barge-in interruption support

- **Infrastructure**
  - FastAPI backend on localhost:8002
  - WebSocket telemetry streaming (1.5s interval)
  - systemd user service for persistent execution
  - GNOME hardware keybinding integration
  - Gemini semantic command parsing

- **Documentation System** (this changelog)
  - Clean modular documentation structure
  - Single source of truth for each component
  - AI agent workflow guide
  - Architecture reference
  - Implementation plan and verification log

### Fixed

- Port standardization across all components (now consistently 8002)
- Voice trigger hotkey backend routing
- Browser application launcher fallback (chromium, firefox, etc.)
- Power profile graceful degradation
- Chromium profile path resolution (persistent logins and cookies)
- Google Forms ARIA role detection (radio, checkbox, listbox)
- Gemini API 429 rate limit handling
- Unbound local variable errors in browser task execution

### Changed

- Documentation restructured into modular system (PROJECT_STATE, IMPLEMENTATION_PLAN, VERIFICATION, etc.)
- Browser automation now visible (non-headless) with "Agent Active" indicator
- Voice synthesis improved with quality fallback chain

### Security

- Localhost-only binding enforced (127.0.0.1:8002)
- Shared secret token authentication on all API endpoints
- Application allowlist validation (approved_apps.json)
- 5-second timeout on all shell commands
- Confirmation gates for destructive browser actions
- Personal profile vault excludes sensitive data (passwords, cards, accounts)
- File permissions (chmod 600) on sensitive files

---

## [0.9.0] — July 2026

### Added

- **Browser Automation Foundation** (Phase 11)
  - Playwright integration with persistent context
  - DOM element scanning and state reading
  - Action classification and confirmation gates
  - Visual HUD overlay for user approvals
  - Keyboard input support (press_enter)
  - Personal profile vault creation

- **Documentation Consolidation**
  - Master upgrade plan consolidation
  - Archive system for obsolete documents

### Fixed

- Chromium profile blank page issue (now points to system browser)
- ARIA element detection in forms
- Browser session profile persistence

---

## [0.8.0] — June 2026

### Added

- **Reliability & Infrastructure**
  - Gemini API retry with exponential backoff
  - Dynamic app discovery and allowlist matching
  - Wayland native screenshot integration
  - WirePlumber/PipeWire integration
  - Notifications (notify-send)
  - Clipboard interface (wl-copy/wl-paste)

### Fixed

- Screenshot functionality for Wayland
- App discovery fallback chains
- API error handling and resilience

---

## [0.7.0] — May 2026

### Added

- **Voice Quality Improvements** (Phase 4)
  - ElevenLabs TTS integration
  - Local espeak-ng fallback
  - Voice profile customization (rate, pitch)
  - Barge-in interruption support
  - Custom response phrases

### Fixed

- SpeechSynthesis initialization race conditions
- Voice synthesis queue management
- ElevenLabs fallback behavior

---

## [0.6.0] — May-June 2026

### Added

- **System Controls** (Phase 2)
  - Complete volume control (wpctl integration)
  - Display brightness adjustment (brightnessctl)
  - Media playback control (playerctl)
  - Screen lock (GNOME D-Bus)
  - System suspend (loginctl)
  - Hardware telemetry via psutil
  - Power profile awareness

### Fixed

- Audio system integration with PipeWire/WirePlumber
- Brightness permission handling (video group requirement)
- Media player compatibility

---

## [0.5.0] — May-June 2026

### Added

- **Infrastructure & Reliability** (Phase 3)
  - systemd user service (jarvis.service)
  - WebSocket telemetry streaming (1.5s interval)
  - Conversation context retention (8 turns)
  - GNOME voice trigger keybinding
  - Gemini API fallback and retry logic

### Fixed

- Server startup and shutdown behavior
- WebSocket connection management
- Context window management

---

## [0.4.0] — April-May 2026

### Added

- **Security Hardening** (Phase 1)
  - Localhost-only binding (127.0.0.1:8002)
  - Shared secret token authentication
  - Application allowlist (approved_apps.json)
  - Action validation against schema
  - Confirmation gates for destructive actions
  - 5-second subprocess timeout
  - Audit logging (jarvis.log)

### Changed

- Replaced free-form command execution with validated action schema
- Implemented KarenAction Pydantic model for type safety

---

## [0.3.0] — April 2026

### Added

- **Foundation & Setup** (Phase 0)
  - FastAPI server structure
  - Gemini 2.5 Flash integration
  - System control module
  - Frontend HUD dashboard
  - Basic voice interface (Web Speech API)

### Initial Release
- Project initialization
- Core architecture established
- Base security model
- Systemd service configuration

---

## Migration Notes

- **Previous Documentation**: Old KAREN_UPGRADE_PLAN.md, KAREN_PHASE_11_AGENT_PLAN.md, and other historical documents have been consolidated and archived in docs/archive/
- **New Structure**: See docs/README.md for current documentation organization
- **Version Tracking**: KAREN now uses semantic versioning with this changelog

---

## Glossary

- **STT**: Speech-to-Text (voice input via Web Speech API)
- **TTS**: Text-to-Speech (voice output, ElevenLabs primary, espeak-ng fallback)
- **Phase**: Development phase (Phase 0-11, numbered sequentially)
- **SAFE Action**: Non-destructive automation (text input, navigation)
- **GATED Action**: Destructive automation that requires user confirmation (submit, delete, pay)
- **Telemetry**: Real-time system metrics (CPU, RAM, disk, temperature)
- **Gemini**: Google's Gemini 2.5 Flash LLM API
- **Playwright**: Browser automation library (for Phase 11+)

---

**For detailed implementation history, see IMPLEMENTATION_LOG.md**  
**For current status, see PROJECT_STATE.md**  
**For what's planned next, see IMPLEMENTATION_PLAN.md**
