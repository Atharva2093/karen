# KAREN Feature Verification Matrix

Verification in a Linux container (no desktop, audio, radios, Ollama or external web access), December 2026.

| Feature | How it was checked | Status |
|---------|--------------------|--------|
| Command parsing, follow-ups, undo | Unit and API tests | Tested |
| Reminders, to-dos, notes | Unit and API tests; a live timer alert over WebSocket | Tested |
| Browser safety gate, to-do panel, Wi-Fi button | Chromium driving the HUD, with a simulated browser task | Tested |
| Host check, app approval, URL restrictions | Unit and API tests | Tested |
| Local espeak-ng speech | Unit tests with espeak-ng installed | Tested |
| Weather, news, web answers | Mocked responses | Needs live check |
| Per-app volume, cleanup, update check | Mocked commands and temporary files | Needs live check |
| Google Calendar and Gmail | Mocked API responses; sign-in flow not exercised | Needs live check |
| Display resolution change and revert | Mocked Mutter state and gdctl | Needs live check |
| Dashboard with no internet | Chromium: no external requests | Tested |
| Keyboard backlight, display listing | Not exercised | Needs live check |
| Volume, brightness, radios, DND, screenshot, lock, suspend | Not exercised | Needs live check |
| Ollama / Gemini responses, real browser automation | Not exercised | Needs live check |
