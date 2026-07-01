# J.A.R.V.I.S. (Just A Rather Very Intelligent System)
### Personal AI Assistant & System Controller for Linux Fedora 44

Welcome to J.A.R.V.I.S., a premium, high-performance personal AI system controller designed specifically for **Linux Fedora 44** (GNOME/Wayland). J.A.R.V.I.S. merges a futuristic, glassmorphic HUD dashboard with real-time hardware diagnostics telemetry, semantic natural language command interpretation via the **Gemini 2.5 Flash** model, and a fully interactive local voice engine.

---

## 🏛️ Core Principles & Architecture

J.A.R.V.I.S. is built on a modular, decoupled architecture separating the **Visual HUD Layer (Frontend)**, the **System Orchestrator (Backend)**, and the **Semantic Core (Gemini AI)**.

```
       +-------------------------------------------------------------+
       |                  FRONTEND HUD LAYER (Browser)               |
       |  - Speech-To-Text (SpeechRecognition)                       |
       |  - Text-To-Speech (SpeechSynthesis with Pitch/Rate/Voice)   |
       |  - Arc Reactor Animation Controller (Idle/Listening/Speaking)|
       |  - Diagnostics Visualization (SVG Progress Rings)           |
       |  - Manual Control Panel & Log Console                       |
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
       +------------------------------+------------------------------+
                                      |
                        Python        | Subprocess Shell Calls
                        psutil API    | (Safe Environment)
                                      v
       +------------------------------+------------------------------+
       |                 FEDORA 44 OPERATING SYSTEM                  |
       |  - Audio Gateway: WirePlumber / PipeWire (wpctl)            |
       |  - Backlight Controller: sysfs (brightnessctl)              |
       |  - Media Daemon: MPRIS Interface (playerctl)                |
       |  - Lock & Sleep: systemd / D-Bus (loginctl / org.gnome)     |
       |  - App Launcher: Shell Path Resolver (xdg-open)             |
       +-------------------------------------------------------------+
```

### 1. Dual Control Paths (Semantic vs. Direct)
To optimize performance and minimize API latency:
* **Direct Control Path**: Button presses, sliders, and standard shortcuts in the HUD bypass the Gemini API entirely. They call direct REST endpoints on the FastAPI server, executing commands in milliseconds.
* **Semantic Command Path**: Natural language queries (voice or text input) are routed through the Gemini 2.5 Flash API. Gemini returns structured JSON mapping the user's intent to specific, safe operating system commands or voice responses.

### 2. Event-Driven Telemetry
A dedicated FastAPI WebSocket loop queries hardware metrics every 1.5 seconds and streams them directly to the client. This keeps the HUD updated with CPU, RAM, Disk, Temperature, Volume, and Brightness data without repetitive AJAX pulling.

### 3. Sandbox Shell Commands & Security
To safeguard your system:
* All command runs use Python’s `subprocess.run` with a mandatory **5-second timeout** to prevent process hanging.
* Command parameters are validated, and custom commands are limited to safe, non-elevated operations. Root commands requiring `sudo` are blocked by default for system integrity.

---

## 🎙️ Voice & Communication Engine

J.A.R.V.I.S. features a local voice engine requiring zero external weights or speech-model hosting.

### 1. Speech-to-Text (STT)
Powered by the browser's native **Web Speech API** (`SpeechRecognition`):
* **Triggering**: Click the central **Arc Reactor Core** or hold the **[SPACEBAR]** to open the voice channel.
* **Telemetry Sync**: Upon activation, the core pulses neon orange/red, updates the header status to `MIC LISTENING`, and plays an audio ping.
* **Processing**: Captures spoken words locally, compiles them to text, logs the transcript in the HUD, and submits it to the semantic execution pipeline.

### 2. Text-to-Speech (TTS)
Powered by the browser's `SpeechSynthesis` engine:
* **Custom Jarvis Voice Profiles**: The settings gear menu scans and lists all available voice synthesis profiles installed on your Fedora system. You can choose a preferred voice (such as Google UK English Male, Microsoft David, etc.).
* **Speed & Pitch Controls**: Includes dedicated GUI sliders to configure Jarvis's speech rate (0.5x to 2.0x) and pitch (0.5x to 1.5x) to customize his vocal signature. Settings are persisted locally in browser `localStorage`.
* **Visualizer Linkage**: When Jarvis speaks, the Arc Reactor scales up and down mimicking vocal breathing.

---

## 🛠️ Codebase Structure & Function Mapping

### 1. `system_control.py` (Linux Utility Connector)
This file handles low-level interactions with the Fedora system using `psutil` and subprocess calls.

| Class / Function | Type | Core Principle / Command | Description |
| :--- | :--- | :--- | :--- |
| `run_command(command_args)` | Helper | `subprocess.run` (timeout=5s) | Executes list or string shell commands safely, returning stdout, stderr, and success status. |
| `SystemController.get_volume()` | Method | `wpctl get-volume @DEFAULT_AUDIO_SINK@` | Parses PipeWire output to retrieve volume levels (0-100%) and mute status. |
| `SystemController.set_volume(action)` | Method | `wpctl set-volume` / `set-mute` | Adjusts volume relatively (`+5%`, `-10%`), absolutely (`50%`), or toggles mute. |
| `SystemController.get_brightness()` | Method | `brightnessctl get` & `brightnessctl max` | Gets display brightness using percentage mathematics. |
| `SystemController.set_brightness(action)`| Method | `brightnessctl set <level>%` | Sets backlight brightness relatively or absolutely. |
| `SystemController.media_control(action)` | Method | `playerctl <play/pause/next/prev/stop>` | Controls active MPRIS media players (Firefox, Spotify, VLC). |
| `SystemController.lock_screen()` | Method | D-Bus `/org/gnome/ScreenSaver` | Locks the desktop environment session using GNOME's ScreenSaver D-Bus interface. |
| `SystemController.suspend_system()` | Method | `loginctl suspend` | Puts the computer into sleep mode safely without requiring root access. |
| `SystemController.launch_app(app)` | Method | `subprocess.Popen` & `xdg-open` | Launches terminal/browser in the background, or opens URLs without blocking the main thread. |
| `SystemController.get_system_stats()` | Method | `psutil` & `/sys/class/` | Aggregates real-time stats: CPU loads, RAM memory, disk space, CPU sensor temperature, and uptime. |

---

### 2. `ai_agent.py` (Gemini Semantic Parser)
Integrates with the Google GenAI SDK to route user input through an LLM and parse it into actionable system schema.

* **Core Schema (`JarvisAction`)**: Inherits from Pydantic `BaseModel`. Forces Gemini to return structured, standard JSON matching:
  ```json
  {
    "response": "Concise vocal speech response",
    "explanation": "Brief description of changes",
    "commands": ["optional", "shell", "commands"],
    "volume_change": "+10% / -10% / mute / unmute / null",
    "brightness_change": "+10% / -10% / 50% / null",
    "media_action": "play-pause / next / prev / null",
    "app_to_launch": "firefox / gnome-terminal / URL / null",
    "lock_screen": false,
    "suspend_system": false
  }
  ```
* **System Instruction**: Injects Jarvis's digital butler identity, rules for Fedora 44 environment command mappings, and lists safe command limitations.
* **Contextual Queries**: Appends real-time system stats to the LLM prompt. This allows Jarvis to answer contextual questions like *"Am I running out of memory?"* or *"Is the computer hot?"*.

---

### 3. `main.py` (FastAPI Web Server)
Acts as the central server serving static assets, direct control REST API endpoints, and WebSocket connections.

* **REST Routes**:
  - `GET /api/settings`: Checks if a Gemini API Key is configured in `config.json`.
  - `POST /api/settings`: Updates and stores the Gemini API key locally.
  - `POST /api/control/volume`: Intercepts direct volume slide events.
  - `POST /api/control/brightness`: Intercepts direct brightness adjustments.
  - `POST /api/control/media`: Intercepts play/pause/skip buttons.
  - `POST /api/control/app`: Launches quick apps (Browser, Terminal, Files).
  - `POST /api/control/lock`: Locks screen instantly.
  - `POST /api/control/suspend`: Puts PC to sleep.
  - `POST /api/command`: Routes conversational query inputs through `ai_agent.py` and executes any returned structured actions sequentially.
* **WebSocket Route (`/ws/stats`)**: Sets up an infinite asyncio loop to stream metrics from `SystemController.get_system_stats()` to the client at 1.5-second intervals. Disconnects cleanly when the tab is closed.

---

### 4. `static/app.js` (HUD Controller)
Manages browser events, Web Speech API integration, visual states, and backend transactions.

* **State Variables**:
  - `isMuted`, `isListening`, `isSpeaking`: Manages audio-visual loops.
  - `selectedVoiceURI`, `selectedRate`, `selectedPitch`: Stores voice configurations in browser `localStorage`.
* **Telemetry Receiver (`connectWebSocket()`)**: Connects to backend WS. Parses JSON stats to scale SVG circle rings (`cpu-ring`, `mem-ring`, `disk-ring`), write numbers, check temperature thresholds, and update slider positions.
* **Vocal Core Coordinator**:
  - Sets up `window.webkitSpeechRecognition` to fire when the Arc Reactor is clicked or spacebar is pressed.
  - Manages `SpeechSynthesisUtterance` parameters, mapping rate and pitch dynamically.
  - Controls Arc Reactor CSS classes (`listening`, `speaking`) to trigger animations.

---

## ⚡ Capabilities & Use Cases

Here are commands you can speak or type to Jarvis, along with what happens under the hood:

### 1. Hardware Queries
* **Command**: *"Jarvis, how are my system resources looking?"* or *"Is my CPU hot?"*
* **Gemini Parsing**: Read system stats in its prompt, notice `cpu_pct` or `temperature`, and respond conversationally: *"Sir, your CPU is running comfortably at 42 degrees Celsius with a minimal load of 12 percent."*

### 2. Audio Control
* **Command**: *"Turn it down slightly, I can't hear you."*
* **Action**: Gemini sets `volume_change` to `"-10%"`. Backend triggers `wpctl set-volume @DEFAULT_AUDIO_SINK@ 10%-`. The volume widget automatically shifts to the new value.

### 3. Application Orchestration
* **Command**: *"Launch a terminal and open Google search for Fedora Linux documentation."*
* **Action**: Gemini sets `app_to_launch` to `gnome-terminal` and adds `xdg-open https://google.com/search?q=Fedora+Linux+documentation` to the `commands` list. The backend runs both concurrently, opening your terminal and loading the browser.

### 4. Power & Sleep Management
* **Command**: *"I'm heading out, lock my system."*
* **Action**: Gemini sets `lock_screen: true`. The backend sends a D-Bus signal to `org.gnome.ScreenSaver` to lock the session immediately.

---

## ⚙️ Fedora Setup & Troubleshooting

### 1. Requirements & System Tools
Make sure the necessary command utilities are installed in Fedora:
```bash
sudo dnf install -y playerctl brightnessctl wireplumber python3-pip
```

### 2. Brightness Permissions (`brightnessctl`)
On Fedora, write access to backlights under `/sys/class/backlight` is restricted to users in the `video` or `input` groups. If brightness control fails:
1. Add your user to the `video` group:
   ```bash
   sudo usermod -aG video $USER
   ```
2. Reboot or log out and log back in for changes to apply.

### 3. Running J.A.R.V.I.S.
1. Run the startup launcher:
   ```bash
   ./run.sh
   ```
2. Navigate to `http://127.0.0.1:8000` (if it does not open automatically).
3. Open the settings menu (⚙️) to save your Gemini API Key and calibrate your voice synthesis parameters!
