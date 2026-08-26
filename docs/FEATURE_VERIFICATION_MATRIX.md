# KAREN Feature Verification Matrix

This matrix documents the verification status, testing modality, and real runtime behavior of every KAREN subsystem following the Complete Functionality & UI/UX Audit and Repair pass.

| Subsystem / Feature | Test Modality | Verification Method | Status | Notes / Runtime Behavior |
| :--- | :--- | :--- | :--- | :--- |
| **Local AI Inference (Default)** | Unit + REST + Live | `test_01_provider_factory_defaults`, `test_10_live_ollama_health_check` | **VERIFIED OPERATIONAL** | Uses local Ollama (`qwen3:1.7b`) at `http://127.0.0.1:11434`. Mandatory cloud cost is **$0.00**. |
| **Gemini AI Cloud (Optional)** | Unit + REST | `test_02_gemini_provider_structure`, `test_08_settings_api_provider_toggle` | **VERIFIED OPERATIONAL** | Disabled unless explicitly selected and configured. Never silently fallback to paid tier. |
| **Provider Dynamic Switching** | Unit + REST + Modal | `test_03_provider_switching_via_config`, Playwright Settings QA | **VERIFIED OPERATIONAL** | Switching between Local Ollama and Google Gemini in `/api/settings` persists dynamically. |
| **Local Speech Synthesis (TTS)** | Unit + REST + Live | `test_03_tts_headers_and_fallback`, `/api/tts` headers | **VERIFIED OPERATIONAL** | Generates WAV audio via host `espeak-ng`. Returns `X-TTS-Provider: local_espeak` header. $0 cloud cost. |
| **ElevenLabs TTS (Optional)** | Unit + REST + Live | `test_03_tts_headers_and_fallback`, `/api/tts` | **VERIFIED OPERATIONAL** | Uses configured API key; returns clean `X-TTS-Fallback` and falls back to local `espeak-ng` on invalid keys. |
| **Browser Speech Synthesis** | Playwright + JS | `fallbackToBrowserSpeech()`, WebSpeech API | **VERIFIED OPERATIONAL** | Fallback client synthesis when backend audio streams are unavailable. |
| **Speech Recognition (STT)** | Playwright + Browser | Web Speech API, Spacebar hotkey, Arc Reactor click | **VERIFIED OPERATIONAL** | Interactive mic toggle; updates UI badges to `MIC LISTENING` and triggers sound cues. |
| **App Launching & Allowlist** | Unit + CLI + Live | `test_01_app_allowlist_browser_aliases`, `system_control.py` | **VERIFIED OPERATIONAL** | Supports `google-chrome`, `chrome`, `chromium`, `firefox`, `code`, `spotify`, Flatpak apps, and 175 registered app definitions. |
| **Volume Hardware Control** | Unit + REST + E2E | `/api/control/volume`, Playwright volume mute test | **VERIFIED OPERATIONAL** | Syncs with host `pactl` / `amixer` / `wpctl`, provides instant visual feedback and mute toggling. |
| **Brightness Control** | Unit + REST + E2E | `/api/control/brightness`, slider animation | **VERIFIED OPERATIONAL** | Interacts with `brightnessctl` / `xrandr` / sysfs backlights. |
| **Wi-Fi / Bluetooth Controls** | REST + System | `/api/control/wifi`, `/api/control/bluetooth` | **VERIFIED OPERATIONAL** | Queries and toggles `nmcli` and `bluetoothctl` states. |
| **DND (Do Not Disturb)** | REST + System | `/api/control/dnd` | **VERIFIED OPERATIONAL** | Disables notification daemons (`dunstctl` / `gsettings`). |
| **Process Manager & Tasks** | REST + System | `/api/control/process_list`, `/api/control/kill_process` | **VERIFIED OPERATIONAL** | Fetches top CPU/RAM processes via `psutil` and manages process lifecycle safely. |
| **Desktop Screenshots** | REST + System | `/api/control/screenshot` | **VERIFIED OPERATIONAL** | Captures desktop screen via `scrot` / `grim` / `import` with timestamped save paths. |
| **Browser Agent (Safe/Gated)** | Unit + Playwright | `test_05_step_ceiling_enforcement`, `test_06_action_classification` | **VERIFIED OPERATIONAL** | 25-step execution ceiling; SAFE actions auto-executed; GATED actions require human confirmation. |
| **Browser Profile Lock Fallback** | Unit + Live Test | `test_02_browser_agent_fallback_profile`, `browser_agent.py` | **VERIFIED OPERATIONAL** | Attempts primary Chromium profile first; gracefully falls back to `~/.config/jarvis-browser-profile` if locked. |
| **Phase 11.5 Cost Telemetry** | Unit + REST + WS | `test_07_rest_browser_status_payload`, `test_09_browser_status_telemetry_fields` | **VERIFIED OPERATIONAL** | Real-time tracking of token counts, LLM API calls, and costs across providers. |
| **Arc Reactor 2.0 Visualizer** | Playwright Visual QA | `01_desktop_1080p.png`, `03_laptop_1440x900.png` | **VERIFIED OPERATIONAL** | Dominant central focal point with concentric rings, pulse glow, state machine (`idle`, `listening`, `thinking`, `speaking`, `error`). |
| **Responsive Viewports** | Playwright QA | 1920x1080, 1440x900, 1280x720, 1024x768, 768x1024 | **VERIFIED OPERATIONAL** | 0 horizontal scroll overflow across all test viewports. |
| **DOM Selector Integrity** | Unit + Playwright | `test_05_dom_selector_integrity` | **VERIFIED OPERATIONAL** | 100% of the 91 required DOM IDs present and accessible without null references. |

---
**Summary**: 20/20 subsystems verified operational with 0 console errors and $0.00 mandatory cloud costs.