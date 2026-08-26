# KAREN Test Plan

**Version**: 1.0  
**Last Updated**: August 24, 2026

This document defines what should be tested for KAREN features. Actual test results are recorded in VERIFICATION.md.

---

## 📋 Testing Philosophy

**Principle**: Features are not considered complete until verified through testing.

**Coverage**: 
- Critical paths (core functionality) → Manual + Automated
- Feature paths (normal use) → Manual
- Edge cases (error handling) → Manual
- Regressions (existing features) → Manual after changes

---

## 🔧 Backend Testing

### Backend Startup

| Test | Type | Method | Expected | Acceptance |
|------|------|--------|----------|-----------|
| Server starts without errors | Manual | `python main.py` | Process starts without startup errors and listens on the configured local port | Required |
| All routes registered | Manual | Check FastAPI/OpenAPI routes and WebSocket route | Documented routes are present in the running application | Required |
| Binds to 127.0.0.1:8002 | Manual | `ss -ltnp | grep ':8002'` or equivalent | 127.0.0.1:8002 is listening | Required |
| WebSocket endpoint available | Manual | Connect to `/ws/stats` | Connection accepted and telemetry begins | Required |

### Authentication & Security

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Request without auth token | Manual | `curl -X POST /api/control/volume` | 401 Unauthorized | Token required |
| Request with wrong token | Manual | `curl -H "Authorization: Bearer wrong"` | 401 Unauthorized | Validation working |
| Request with correct token | Manual | `curl -H "Authorization: Bearer <token>"` | 200 OK | Access granted |
| Config file permissions | Manual | `ls -la config.json` | -rw------- (600) | Only owner reads |
| Personal profile permissions | Manual | `ls -la personal_profile.json` | -rw------- (600) | Only owner reads |

### Direct Control Endpoints

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Volume increase | Manual | `POST /api/control/volume {"action":"+10%"}` | System volume +10% | wpctl integration |
| Volume decrease | Manual | `POST /api/control/volume {"action":"-10%"}` | System volume -10% | Works as expected |
| Volume absolute | Manual | `POST /api/control/volume {"action":"50%"}` | System volume = 50% | Precise control |
| Volume mute/unmute | Manual | `POST /api/control/volume {"action":"mute"}` | Toggle mute state | Works bidirectionally |
| Brightness increase | Manual | `POST /api/control/brightness {"action":"+10%"}` | Display brightness +10% | brightnessctl |
| Brightness decrease | Manual | `POST /api/control/brightness {"action":"-10%"}` | Display brightness -10% | Works as expected |
| Brightness absolute | Manual | `POST /api/control/brightness {"action":"50%"}` | Display brightness = 50% | Full range tested |
| Media play/pause | Manual | `POST /api/control/media {"action":"play-pause"}` | Playback toggled | playerctl control |
| Media next | Manual | `POST /api/control/media {"next"}` | Media advances (if supported) | Player-dependent |
| Media previous | Manual | `POST /api/control/media {"prev"}` | Media rewinds (if supported) | Player-dependent |
| App launch (whitelisted) | Manual | `POST /api/control/app {"app":"firefox"}` | Firefox launches | Allowlist enforced |
| App launch (not whitelisted) | Manual | `POST /api/control/app {"app":"sudo"}` | 400 Bad Request | Security working |
| Screen lock | Manual | `POST /api/control/lock` | Screen locked immediately | D-Bus signal sent |
| System suspend | Manual | `POST /api/control/suspend` | System enters sleep | loginctl working |

### Semantic Command Endpoint

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Valid voice query | Manual | `POST /api/command {"input":"turn volume down"}` | KarenAction JSON returned | Schema validated |
| Query with ambiguity | Manual | `POST /api/command {"input":"adjust audio"}` | Gemini disambiguates | Semantic understanding |
| Out-of-scope query | Manual | `POST /api/command {"input":"order pizza"}` | Graceful refusal | Safety working |
| Response includes action | Manual | Check JSON response | volume_change field set | Actions derived |
| Response includes text | Manual | Check JSON response | response field has speech | User feedback |

### Gemini API Resilience

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| API timeout handling | Manual | Simulate slow API | Request succeeds with retry | Backoff active |
| API 500 error | Manual | Simulate server error | Retries up to 3x | Exponential backoff |
| API 429 rate limit | Manual | Trigger rate limit | Sleeps 15s, retries | Rate limit aware |
| Missing API key | Manual | Remove key from config | Graceful error message | Configuration check |

### WebSocket Telemetry

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| WebSocket connection | Manual | Connect to `/ws/stats` | Connection accepted | Stream starts |
| Telemetry interval | Manual | Measure time between packets | ~1.5 seconds | Consistent interval |
| Data validity | Manual | Inspect JSON structure | Valid CPU/RAM/disk/temp | Data correct |
| Data accuracy | Manual | Cross-check with `psutil` | Values match | Correct calculations |
| Connection persistence | Manual | Keep connected 60+ seconds | Stream continues | No timeout |
| Clean disconnect | Manual | Close WebSocket | Graceful cleanup | No errors |

---

## 🎨 Frontend Testing

### HUD Loading & Structure

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Page loads | Manual | Open http://127.0.0.1:8002 | Page renders in <3 seconds | No 404 errors |
| No console errors | Manual | DevTools console | No JavaScript errors | Clean startup |
| CSS loads | Manual | Inspect styles | Dashboard styled correctly | No missing assets |
| All sections render | Manual | Visual inspection | Header/left/center/right/log visible | Layout correct |

### Interactive Controls

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Arc Reactor click | Manual | Click core element | Microphone activates | Voice input starts |
| Volume slider drag | Manual | Drag volume slider | System volume changes in real-time | Bidirectional update |
| Brightness slider drag | Manual | Drag brightness slider | Display brightness changes in real-time | Bidirectional update |
| Media control buttons | Manual | Click play/pause/next/prev | Media playback controlled | playerctl working |
| App launcher buttons | Manual | Click browser/terminal/files | Apps launch | Fast and reliable |
| Lock button | Manual | Click lock button | Screen locks after confirmation | Requires approval |
| Suspend button | Manual | Click suspend button | System suspends after confirmation | Requires approval |

### Settings Panel

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Settings open/close | Manual | Click ⚙️ gear icon | Settings panel toggles | Smooth animation |
| API key input | Manual | Enter Gemini API key | Saved to config.json | Persists |
| Voice profile select | Manual | Select different voice | Dropdown shows available | Voices listed |
| Rate adjustment | Manual | Drag rate slider | TTS rate changes (0.5x-2.0x) | Full range |
| Pitch adjustment | Manual | Drag pitch slider | TTS pitch changes (0.5x-1.5x) | Full range |
| Settings persistence | Manual | Refresh page | Settings restored | localStorage working |

### Telemetry Display

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| CPU ring animation | Manual | Observe CPU usage | Ring scales with CPU % | Visual feedback |
| RAM ring animation | Manual | Observe memory usage | Ring scales with RAM % | Accurate display |
| Disk ring animation | Manual | Observe disk usage | Ring scales with disk % | Full range |
| Temperature display | Manual | Monitor system temp | Temp shows in Celsius | Color indicates status |
| Volume indicator | Manual | Change volume | Slider reflects current level | Synced with system |
| Brightness indicator | Manual | Change brightness | Slider reflects current level | Synced with system |

### Activity Log

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Commands logged | Manual | Issue commands | Entries appear in log | Timestamp included |
| Log scrolling | Manual | Scroll log history | Older entries visible | Sufficient history |
| Log clearing | Manual | Issue many commands | Log doesn't overflow | Manageable size |
| Log persistence | Manual | Refresh page | Log clears (expected) | In-memory only |

---

## 🎤 Voice System Testing

### Speech-to-Text

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Microphone permission | Manual | First voice input | Browser prompts for permission | Standard flow |
| Voice activation | Manual | Click Arc Reactor | Microphone activates, visual feedback | Ready state |
| Speech capture | Manual | Speak "hello" | Transcription appears in log | Accurate STT |
| Multiple sentences | Manual | Speak multi-word command | Full phrase captured | Continuous input |
| Noise handling | Manual | Speak in quiet/noisy room | Transcription quality varies | Depends on audio |
| Stopping input | Manual | Stop speaking | Input ends, sends command | Auto-timeout |

### Text-to-Speech

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| ElevenLabs TTS | Manual | Command with API key | High-quality speech output | premium voice |
| espeak-ng fallback | Manual | Remove API key, command | Local speech output (lower quality) | Fallback working |
| Voice profile apply | Manual | Change voice, issue command | KAREN speaks with selected voice | Persisted settings |
| Rate customization | Manual | Set rate to 0.5x, 1x, 2x | Speech speed matches setting | Full range |
| Pitch customization | Manual | Set pitch to 0.5x, 1x, 1.5x | Speech pitch matches setting | Full range |
| Arc Reactor animation | Manual | Listen to TTS | Core pulses with speech | Visual sync |

---

## 🌐 Browser Automation Testing (Phase 11)

### Session Management

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Browser launch | Manual | Trigger automation | Chromium opens with visible window | /usr/bin/chromium-browser |
| Profile loading | Manual | Check browser history | User's cookies/logins available | Persistent context |
| Window title | Manual | Check window title | "KAREN Agent Active" shown | Clear indicator |
| Session cleanup | Manual | Complete/cancel automation | Chromium closes cleanly | No orphaned processes |

### DOM Element Discovery

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Input detection | Manual | Open form with inputs | Automation finds all input fields | Element inventory |
| Button detection | Manual | Open page with buttons | Automation finds clickable buttons | Interactive elements |
| Link detection | Manual | Open page with links | Automation finds all links | Navigation elements |
| Text extraction | Manual | Analyze page content | Text content readable | Page understanding |
| Element coordinates | Manual | Inspect elements | Positions correctly identified | Click accuracy |

### Form Interaction

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Text input fill | Manual | Fill name field | Text appears in input | Basic interaction |
| Number input | Manual | Fill phone number | Numeric input working | Type-specific handling |
| Textarea fill | Manual | Fill message field | Multi-line text working | Block text input |
| Radio button selection | Manual | Select radio option | Option marked/checked | Single choice |
| Checkbox selection | Manual | Click checkbox | Box checked/unchecked | Toggle state |
| Dropdown selection | Manual | Select from dropdown | Option appears as selected | Select element |
| ARIA radio (custom) | Manual | Fill ARIA radio button | Custom element selected | Modern form element |
| ARIA checkbox (custom) | Manual | Fill ARIA checkbox | Custom element toggled | Modern form element |

### Action Safety & Gates

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Safe action execution | Manual | Text input action | Executes immediately | No confirmation needed |
| Gated action pause | Manual | Submit action detected | Execution pauses | Gate activated |
| Confirmation prompt | Manual | Gated action paused | HUD shows approval request | User control |
| User approval | Manual | User clicks approve | Execution resumes | Gate bypassed |
| User denial | Manual | User clicks deny | Execution aborted | Action prevented |

### Personal Profile Injection

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Profile loading | Manual | Automation starts | personal_profile.json loaded | Profile available |
| Data injection | Manual | Fill form with profile data | Fields pre-filled with profile values | Auto-fill working |
| Name auto-fill | Manual | Check name field | Profile name appears | Field populated |
| Email auto-fill | Manual | Check email field | Profile email appears | Field populated |
| Phone auto-fill | Manual | Check phone field | Profile phone appears | Field populated |
| Address auto-fill | Manual | Check address field | Profile address appears | Field populated |

### Multi-Step Automation

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Multi-page navigation | Manual | Automate sequence of pages | Navigation works across pages | Page-to-page |
| Conditional branching | Manual | Different response based on page | Proper branching | Adaptive |
| Form submission | Manual | Complete and submit form | Form successfully submitted | End-to-end workflow |
| Error recovery | Manual | Encounter missing element | Graceful error handling | Resilient |

### Rate Limiting

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Rate limit detection | Manual | Trigger 429 response | System detects rate limit | API monitoring |
| 15-second sleep | Manual | 429 received | System pauses 15 seconds | Retry delay |
| Retry logic | Manual | After sleep period | Request retried automatically | Automatic recovery |
| Multiple retries | Manual | Sustained 429 errors | Retries up to 5 times | Retry count limit |

---

## ⚙️ System Integration Testing

### systemd Service

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Service start | Manual | `systemctl --user start jarvis.service` | Service active, no errors | Clean startup |
| Service stop | Manual | `systemctl --user stop jarvis.service` | Service stops gracefully | Clean shutdown |
| Service restart | Manual | `systemctl --user restart jarvis.service` | Service restarts cleanly | Recovery |
| Service auto-start | Manual | Reboot system | Service starts on login | User-level autostart |
| Service status | Manual | `systemctl --user status jarvis.service` | Shows "active (running)" | Persistent |

### Hardware Keybinding

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Spacebar binding | Manual | Press spacebar globally | Voice activation triggered | requires GNOME setup |
| Custom hotkey binding | Manual | Press configured hotkey | Voice activation triggered | Configurable |
| Keybinding discovery | Manual | Check GNOME Settings | Binding visible in keyboard settings | User discoverable |

### OS Integration

| Test | Type | Method | Expected | Notes |
|------|------|--------|----------|-------|
| Audio system | Manual | Test volume control | WirePlumber/PipeWire responding | Sound working |
| Display system | Manual | Test brightness control | brightnessctl responding | Screen control |
| Media system | Manual | Test playerctl | MPRIS players responding | Media players found |
| Desktop environment | Manual | Test lock/suspend | GNOME responding | D-Bus signals sent |

---

## 📊 Regression Testing

**Trigger**: After any code change or feature addition

| Component | Tests | Frequency | Notes |
|-----------|-------|-----------|-------|
| Backend | All API endpoints | Post-change | Ensure no broken routes |
| Frontend | All UI controls | Post-change | Check UI still responsive |
| Voice | STT + TTS | Post-change | Voice system stability |
| Browser | Form filling + gates | Post-automation changes | Safety features intact |
| System | Control commands | Post-OS integration changes | System calls still work |

---

## 🧪 Test Execution

### Before Development

```
[ ] Read test plan
[ ] Review VERIFICATION.md for past results
[ ] Identify tests relevant to your change
```

### During Development

```
[ ] Test locally as you code
[ ] Verify specific feature tests pass
[ ] Check for unintended side effects
```

### After Development

```
[ ] Run all relevant feature tests
[ ] Run regression tests for changed components
[ ] Document results in VERIFICATION.md
[ ] Update IMPLEMENTATION_PLAN.md only after the verification evidence supports the new status
```

---

## 📋 Test Environment Requirements

| Requirement | Status | Notes |
|-------------|--------|-------|
| Fedora 44 GNOME | Required | Official platform |
| Python 3.8+ | Required | Runtime |
| Chromium browser | Required | For browser automation |
| Microphone | Recommended | For voice testing |
| Speaker | Recommended | For TTS testing |
| Display | Required | For brightness testing |

---

## 🎯 Success Criteria

The test plan defines required coverage; it does not record pass/fail results. Actual outcomes belong in VERIFICATION.md.

A feature is considered **VERIFIED** when:

1. ✅ All relevant tests in this plan pass
2. ✅ Results documented in VERIFICATION.md
3. ✅ No regressions detected
4. ✅ Error handling tested
5. ✅ Edge cases considered
6. ✅ User feedback collected (if applicable)

---

**For actual test results, see VERIFICATION.md**  
**For test methodology, see AI_AGENT_GUIDE.md**
