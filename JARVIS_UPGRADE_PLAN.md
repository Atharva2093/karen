# J.A.R.V.I.S. Upgrade Plan — Personal Fedora 44 Assistant

**Scope note (read first):** This is for a **single-user, single-laptop, localhost-only** assistant. No multi-user auth, no cloud deployment, no public API. Every recommendation below is scoped to that reality — nothing enterprise-y, nothing you don't need.

Give this whole file to your coding agent (Claude Code, etc.) and tell it: *"Follow this file phase by phase. Do not skip Phase 1. Confirm with me before moving to the next phase."*

---

## Phase 0 — Before You Start (things YOU need to provide/do)

- [ ] Confirm which codebase is canonical going forward: `jarvis-main`, `Mark-XLVII-main`, or this FastAPI+Gemini HUD one. **Pick one.** Don't keep building three in parallel — merge features into a single repo.
- [ ] Gemini API key (already have this) — kept in `config.json`, will be moved to safer storage in Phase 1.
- [ ] Confirm packages installed: `playerctl`, `brightnessctl`, `wireplumber`, `python3-pip`, `wl-clipboard`, `grim`, `libnotify` (for `notify-send`).
- [ ] Confirm you're on GNOME/Wayland (not X11) — this changes which tools work (e.g. `wl-clipboard` not `xclip`, `grim` not `scrot`).
- [ ] Decide: do you want a **wake word** ("Hey Jarvis") eventually, or is click/spacebar-to-talk enough for now? (Affects Phase 4 scope.)
- [ ] Back up your current working version before the agent starts editing (`git commit` everything first, or `cp -r` the project folder).

---

## Phase 1 — Security Hardening (DO THIS FIRST, no exceptions)

Even for a personal single-user project, these are non-negotiable because the LLM is in the execution path.

- [ ] **Kill free-form shell commands from Gemini's output.** Replace the `commands: ["shell", "commands"]` field in `JarvisAction` with a fixed enum of allowed actions only. Gemini should return an *action name* + *validated parameters*, never a raw string that gets passed to `subprocess`.
- [ ] **Allowlist app launching.** `app_to_launch` should map against a Python dict of pre-approved apps (`{"firefox": "/usr/bin/firefox", "terminal": "gnome-terminal", ...}`) — never launch an arbitrary string Gemini returns.
- [ ] **Bind FastAPI to `127.0.0.1` explicitly** in `run.sh`/uvicorn config, not `0.0.0.0`. Add a comment warning never to change this unless you add auth.
- [ ] **Add a simple local auth token** (a random string in `config.json`, sent as a header from `app.js`) so that even a rogue browser tab/extension can't hit your control endpoints. Not enterprise auth — just a shared secret between your own frontend and backend.
- [ ] **`chmod 600 config.json`** so the API key file isn't world-readable.
- [ ] **Confirmation step for destructive actions** — `suspend_system()` and any future `shutdown`/`reboot` should require a second spoken/typed "yes" before executing. (You've already had a build process freeze your system once — don't let Jarvis suspend mid-compile by mistake.)
- [ ] **Add an audit log** — every executed action (timestamp, command, source: voice/manual) appended to a local `jarvis.log`. Cheap insurance, useful for debugging.

**Do not proceed to Phase 2 until this is done and tested.**

---

## Phase 2 — Fill In Missing Laptop Controls

Only add what's genuinely useful for daily driving your machine — skip anything exotic.

- [ ] **Battery/power**: battery %, charging state, and power profile switching via `powerprofilesctl`.
- [ ] **WiFi**: on/off toggle and current connection status via `nmcli`.
- [ ] **Bluetooth**: on/off toggle via `bluetoothctl`.
- [ ] **Clipboard**: read/set clipboard via `wl-copy` / `wl-paste` (Wayland-correct tool, not `xclip`).
- [ ] **Screenshot**: trigger via `grim`, save to `~/Pictures/Screenshots/`.
- [ ] **Notifications**: let Jarvis push a `notify-send` alert, not just speak — useful for silent-mode acknowledgements.
- [ ] **Process check**: "What's eating my CPU?" → top 5 processes by CPU/RAM via `psutil`, spoken back conversationally.
- [ ] **DND toggle** via GNOME's D-Bus notification settings.
- [ ] **Do NOT add**: multi-user profiles, remote/away access, cloud sync, or anything requiring you to open a port to the internet. Not needed for a single personal laptop.

---

## Phase 3 — Reliability Fixes

- [ ] **Run as a systemd user service**, not a browser-tab-dependent process. Closing the Chrome tab currently kills the assistant — create a `jarvis.service` user unit so the backend survives independent of any browser window, and the HUD is just a viewer into it.
- [ ] **Global hotkey via GNOME custom keybinding** instead of in-page spacebar capture (spacebar-in-page only works while the tab has focus; a GNOME keybinding calling a small script that hits your local API works from anywhere).
- [ ] **Fast-path common commands** (volume up/down, mute, lock) so they don't round-trip through Gemini — direct REST call only, saving latency for the 80% of commands that don't need semantic parsing.
- [ ] **Short conversation memory** — keep the last 3–4 exchanges in context so "turn it down a bit" → "a bit more" works without repeating full context each time.
- [ ] **Graceful Gemini-down fallback** — if the API call fails/times out, Jarvis should say so out loud ("Sir, I'm having trouble reaching my language core") rather than hanging silently.

---

## Phase 4 — Voice Quality (optional, do if you have time)

- [ ] Swap browser `SpeechSynthesis` for **ElevenLabs TTS** (you're already testing this in `jarvis-main`) — genuinely better voice quality, worth consolidating here.
- [ ] Add **barge-in handling** — let a new voice command interrupt Jarvis mid-sentence instead of waiting for him to finish.
- [ ] Consider **Whisper.cpp for local STT** instead of the browser's Web Speech API (which sends audio to Google's servers — not actually local, despite what the README currently claims). This also removes your dependency on Chrome's speech recognition entirely.

---

## Phase 5 — UI / Aesthetic Redesign

Current look: dark navy background, thin cyan/electric-blue outlined panels, glowing circular gauges, monospace-ish HUD font, orange accent for temperature warnings, glowing mic core in the center. It's a solid "sci-fi HUD" foundation — the goal is to make it feel more premium and less like a generic Bootstrap-with-neon template.

- [ ] **Typography**: Replace the current default sans-serif labels with a proper **display/monospace pairing** — e.g. `Orbitron` or `Rajdhani` for headers/labels (that HUD, sci-fi feel), paired with `JetBrains Mono` or `IBM Plex Mono` for data readouts (CPU%, temps, times). Keep body/log text in a clean mono like `Space Mono` for that terminal feel. Load via Google Fonts or self-host.
- [ ] **Color depth**: Current palette is a bit flat (pure cyan-on-navy everywhere). Introduce a **secondary accent** (e.g. violet or amber) used sparingly for warnings/highlights only, so cyan stays meaningful instead of being used for everything. Add subtle gradient/glow depth to panel backgrounds instead of flat dark navy — a very slight radial gradient behind the arc reactor, subtle noise/grain texture on panels for a less "flat CSS" feel.
- [ ] **Panel borders**: Replace uniform thin cyan borders with **corner-accent brackets** (like actual HUD/targeting UIs — thin lines only at the corners, not full rectangle outlines) for a more refined tactical-display look instead of "boxes with a neon outline."
- [ ] **Arc reactor core**: Add subtle idle animation (slow breathing pulse) even when not listening, and speed/intensity increase when active — right now it looks static in idle state.
- [ ] **Gauges**: Animate the circular progress rings on value change (smooth transition, not instant snap) and add a soft glow trail on the ring's leading edge.
- [ ] **Spacing/hierarchy**: Increase whitespace between panel sections slightly; current layout is a bit dense. Slightly larger, lighter-weight numerals for primary stats (CPU/RAM %) vs. smaller caption labels below.
- [ ] **Micro-interactions**: Button hover/press states with a quick glow-flash, not just a color change; log console entries fade/slide in individually instead of appearing instantly as a block.
- [ ] **Do NOT** add unnecessary skeuomorphism, excessive animation, or clutter — keep it clean and functional first, cool second.

---

## How to Instruct Your Coding Agent

Paste this at the top of your prompt to the agent:

> Follow `JARVIS_UPGRADE_PLAN.md` phase by phase, in order. Do not skip Phase 1 (security) regardless of how small the project is — the LLM has execution access to my real laptop. After each phase, show me a summary of what changed and wait for my confirmation before starting the next phase. This is a single-user, localhost-only personal project — do not add multi-user auth, cloud deployment, or anything beyond what's listed here.

---

## What only YOU can decide/provide along the way

- Which codebase is canonical (Phase 0).
- Your Gemini API key and any ElevenLabs API key if you do Phase 4.
- Testing each control (volume/brightness/lock/suspend/wifi/bluetooth) actually works on your specific Fedora 44 + GNOME setup, since permissions (`video`/`input` groups, polkit rules) vary by system.
- Approving the fixed allowlist of apps/commands in Phase 1 — the agent shouldn't guess what apps you want launchable; you tell it your actual list (Firefox, terminal, VS Code, file manager, etc.).
- Final say on the font/color choices in Phase 5 — the agent will propose, you pick.
