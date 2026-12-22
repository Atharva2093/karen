# KAREN Implementation Plan

**Last Updated**: August 24, 2026

This is the **single authoritative development roadmap** for KAREN All work flows through this plan.

---

## 📊 Status Summary

VERIFIED means covered by automated tests or a browser check. IMPLEMENTED means the code exists but needs checking on the Fedora machine.

| Phase | Status | Notes |
|-------|--------|-------|
| Phase 0-4 | ✅ COMPLETED | |
| Phase 11 (11.1-11.5) | ✅ COMPLETED | Safety gate UI repaired in the audit below |
| Local-First AI Migration | ✅ COMPLETED | |
| Phase 5 (UI Redesign) | ✅ COMPLETED | As recorded in PROJECT_STATE.md |
| Phase 6 (Voice polish) | VERIFIED (logic) | Audio and vibration cues need a real device |
| Phase 7 (System expansion) | IMPLEMENTED | Changing display resolution or layout is not included; KAREN lists displays only |
| Phase 8 (Productivity) | VERIFIED | Google Calendar and Gmail are not included: they need your own OAuth credentials |
| Phase 9 (Contextual intelligence) | VERIFIED (logic) | |
| Phase 10 (External data) | IMPLEMENTED | Tested with mocked responses, not the live services |

---

## ✅ COMPLETED PHASES

### Phase 0 — Setup & Foundation
**Status**: COMPLETED & VERIFIED  
**Completed**: April 2026

**What was done**:
- Selected FastAPI + Web HUD as canonical stack
- Installed system dependencies: playerctl, brightnessctl, wireplumber, python3-pip
- Verified desktop environment: GNOME/Wayland

**Verification**: Manual environment check passed

### Phase 1 — Security Hardening
**Status**: COMPLETED & VERIFIED  
**Completed**: April-May 2026

**What was done**:
- Implemented action schema (KarenAction) to replace free-form shell commands
- Built application allowlist (approved_apps.json)
- Bound FastAPI exclusively to 127.0.0.1:8002
- Added shared secret token validation
- Enforced owner-only file permissions (chmod 600)
- Built confirmation gates for destructive actions
- Created audit logging (jarvis.log)

**Files**: main.py, system_control.py, ai_agent.py, run.sh, config.json, approved_apps.json

**Verification**: Manual security audit passed

### Phase 2 — System Controls
**Status**: COMPLETED & VERIFIED  
**Completed**: May-June 2026

**What was done**:
- Volume control via wpctl (PipeWire)
- Brightness control via brightnessctl
- Media control via playerctl
- Screen lock via GNOME D-Bus ScreenSaver
- System suspend via loginctl
- Hardware telemetry via psutil
- WiFi/Bluetooth status via nmcli, bluetoothctl
- Wayland screenshotting via XDG Portal
- Clipboard interface via wl-copy/wl-paste
- Notifications via notify-send
- Process monitoring via psutil
- Do Not Disturb toggle

**Files**: system_control.py, main.py

**Verification**: All controls tested and working (see VERIFICATION.md)

### Phase 3 — Infrastructure
**Status**: COMPLETED & VERIFIED  
**Completed**: May-June 2026

**What was done**:
- Created systemd user service (jarvis.service)
- Implemented fast-path routing (direct controls bypass LLM)
- Added conversation context retention (8 turns)
- Integrated GNOME voice trigger via trigger_voice.sh
- Implemented resilient API retry with exponential backoff

**Files**: jarvis.service, trigger_voice.sh, main.py, ai_agent.py

**Verification**: Service starts/stops cleanly, voice trigger works

### Phase 4 — Voice Quality
**Status**: COMPLETED & VERIFIED  
**Completed**: May-June 2026

**What was done**:
- Integrated ElevenLabs TTS (turbo_v2_5 model)
- Implemented local espeak-ng fallback
- Added barge-in interruption support
- Resolved SpeechSynthesis loading race conditions
- Implemented queue cancellation on new voice input

**Files**: main.py, static/app.js, config.json

**Verification**: Voice synthesis tested with multiple profiles, fallback confirmed working

### Phase 11 — Browser Automation, Personal Profile & Cost Controls
**Status**: COMPLETED & VERIFIED  
**Completed**: July-August 2026

#### Phase 11.1 — Browser Automation Foundation
**What was done**:
- Implemented Playwright persistent context
- Built DOM element scanning (read_page_state)
- Integrated with host /usr/bin/chromium-browser
- Added action execution framework
- Enabled non-headless (visible) window mode

**Files**: browser_agent.py, main.py

**Verification**: Manual testing of page navigation, element detection passed

#### Phase 11.2 — Action Classification & Confirmation Gates
**What was done**:
- Implemented SAFE vs. GATED action classification
- Built confirmation gate system (pause on destructive actions)
- Added visual HUD overlay for user approval
- Integrated with main.py async execution

**Files**: browser_agent.py, main.py, static/app.js, static/hud.html

**Verification**: Manual testing of form submission gates, approval workflow passed

#### Phase 11.3 — Personal Profile Vault & Keyboard Input
**What was done**:
- Created personal_profile.json (chmod 600, gitignored)
- Implemented profile data injection into AI context
- Added keyboard automation (press_enter action)
- Ensured Chromium profile path correctness

**Files**: personal_profile.json, browser_agent.py, main.py

**Verification**: Google Forms auto-fill tested and working

#### Phase 11.4 — Web Task Automation & Rate Limits
**What was done**:
- Automated Google Forms completion
- Added ARIA role support (radio, checkbox, listbox, option, combobox)
- Implemented rate limit retry logic (429 errors → 15s sleep → retry 5x)
- Fixed UnboundLocalError in execute_command()

**Files**: browser_agent.py, main.py

**Verification**: End-to-end Google Form completion tested and verified

#### Phase 11.5 — Cost & Reliability Controls
**Status**: COMPLETED & VERIFIED  
**Completed**: August 2026

**What was done**:
- Hard enforced 25-step execution ceiling in browser agent loop
- Real-time token tracking extracted directly from usage metadata
- Provider-agnostic pricing model with exact arithmetic calculation
- Error & retry isolation: failed attempts/retries increment `failed_api_calls` without polluting token or cost state
- HUD real-time display integration: goal, step counter (`X/25`), total tokens, API call counts, and formatted USD cost (`$0.0000`)
- Additive REST `/api/browser/status` and WebSocket `browser_update` payloads

**Files**: main.py, static/app.js, static/hud.html, tests/test_phase11_5.py

**Verification**: Automated test suite (12/12 passing) and live browser automation verification (see VERIFICATION.md)

### Local-First AI Architecture & Zero-Cost Migration
**Status**: COMPLETED & VERIFIED  
**Completed**: August 2026

**What was done**:
- Introduced pluggable `BaseAIProvider` abstraction layer in `ai_provider.py`
- Implemented `LocalOllamaProvider` as default inference backend (`http://127.0.0.1:11434`, `qwen3:1.7b` tested)
- Achieved **$0.00 mandatory recurring cloud cost**
- DOM-First local browser reasoning for fast, zero-cost web automation
- Kept `GeminiProvider` as optional user-configured cloud fallback (never silently called)
- Provider switching in Settings (`/api/settings`)
- Provider-agnostic telemetry in browser task status payloads (`provider`, `model`, `is_local`)

**Files**: ai_provider.py, ai_agent.py, main.py, config.json, tests/test_ai_provider.py

**Verification**: Automated test suite (10/10 passing, 22/22 total) and host Ollama daemon validation (see VERIFICATION.md)

---

## 📋 Remaining Work

- Check Phase 7 and 10 features on the Fedora 44 machine
- Google Calendar and Gmail summaries (needs OAuth credentials from the user)
- Changing display resolution and monitor layout (`gdctl`), once it can be tested on real hardware
- Ship Font Awesome and fonts locally so the HUD keeps its icons offline

---

## 📅 Historical Phases (for reference)

### Baseline Fixes (August 24, 2026)
- Port standardization to 8002
- Voice trigger hotkey fix
- Browser application launcher detection
- Power profile graceful fallback

All merged into Phase 3 Infrastructure work.

---

## 📋 Work Item Template

For future development, use this format in IMPLEMENTATION_PLAN.md:

```markdown
### FEATURE-XXX — Feature Title

Status: [NOT STARTED | PLANNED | IN PROGRESS | IMPLEMENTED | VERIFIED]

**Description**: What this feature does

**Files to modify**: 
- file1.py
- file2.js

**Files not modified**: 
- system_control.py (no OS changes)

**Dependencies**: 
- Phase X.Y must complete first

**Acceptance criteria**:
- [ ] Criterion 1
- [ ] Criterion 2

**Verification requirements**:
- Manual test 1
- Regression test

**Timeline**: [When expected to complete]

**Blockers**: [None | List dependencies]

**Notes**: [Any important context]
```

---

## 🔄 How to Update This Plan

1. **When starting work**: Change task status from PLANNED → IN PROGRESS
2. **When completing code**: Change status to IMPLEMENTED (code written, not yet verified)
3. **When verification passed**: Change status to VERIFIED
4. **After verification**: Add entry to IMPLEMENTATION_LOG.md
5. **Never skip steps**: Don't mark VERIFIED without tests, don't mark IMPLEMENTED without code

---

## 🚀 Next Priority

Hardware verification of Phase 7 and 10 on the target machine.
