// DOM Elements
const clockEl = document.getElementById('clock');
const wsStatusEl = document.getElementById('ws-status');
const voiceIndicatorEl = document.getElementById('voice-indicator');
const apiKeyBannerEl = document.getElementById('api-key-banner');
const bannerSettingsBtn = document.getElementById('banner-settings-btn');
const openSettingsBtn = document.getElementById('open-settings-btn');
const closeSettingsBtn = document.getElementById('close-settings-modal-btn');
const cancelSettingsBtn = document.getElementById('cancel-settings-btn');
const saveSettingsBtn = document.getElementById('save-settings-btn');
const settingsModalEl = document.getElementById('settings-modal');
const saveStatusEl = document.getElementById('save-status');

// Diagnostics Elements
const cpuValue = document.getElementById('cpu-value');
const cpuDetails = document.getElementById('cpu-details');
const memValue = document.getElementById('mem-value');
const memDetails = document.getElementById('mem-details');
const diskValue = document.getElementById('disk-value');
const diskDetails = document.getElementById('disk-details');
const tempValue = document.getElementById('temp-value');
const tempDetails = document.getElementById('temp-details');
const systemUptime = document.getElementById('system-uptime');
// Arc Reactor and Chat
const arcReactorBtn = document.getElementById('arc-reactor-btn');
const chatForm = document.getElementById('chat-input-form');
const chatInput = document.getElementById('cmd-input');
// Chat elements are dynamically appended using appendTranscript()
const terminalConsole = document.getElementById('terminal-logs');
const clearTermBtn = document.getElementById('clear-term-btn');

// Sliders
const volumeSlider = document.getElementById('vol-slider');
const volumeValSlider = document.getElementById('vol-slider-val');
const volMuteBtn = document.getElementById('vol-mute-btn');
const volMuteIcon = document.getElementById('vol-mute-icon');
const brightnessSlider = document.getElementById('brt-slider');
const brightnessValSlider = document.getElementById('brt-slider-val');

// Sound Effects (generated, so no audio files are needed)
let audioCtx = null;
function playTone(frequency, duration = 0.12) {
    try {
        audioCtx = audioCtx || new (window.AudioContext || window.webkitAudioContext)();
        const osc = audioCtx.createOscillator();
        const gain = audioCtx.createGain();
        osc.frequency.value = frequency;
        gain.gain.setValueAtTime(0.05, audioCtx.currentTime);
        gain.gain.exponentialRampToValueAtTime(0.0001, audioCtx.currentTime + duration);
        osc.connect(gain).connect(audioCtx.destination);
        osc.start();
        osc.stop(audioCtx.currentTime + duration);
    } catch (e) {}
}
const soundPing = { play: () => playTone(880) };
const soundSuccess = { play: () => playTone(1320) };
const soundError = { play: () => playTone(220, 0.3) };

// Voice Control Elements
const voiceSelect = document.getElementById('jarvis-voice-select');
const voiceRate = document.getElementById('voice-rate-slider');
const rateLbl = document.getElementById('voice-rate-val');
const voicePitch = document.getElementById('voice-pitch-slider');
const pitchLbl = document.getElementById('voice-pitch-val');
const testVoiceBtn = document.getElementById('test-voice-btn');

// System state trackers
let isMuted = false;
let ws = null;
let recognition = null;
let speechSynth = window.speechSynthesis;
let karenVoice = null;
let jarvisVoice = null;
let isListening = false;
let isSpeaking = false;
let activeElevenLabsAudio = null;
let selectedVoiceURI = localStorage.getItem('karen_voice_uri') || localStorage.getItem('jarvis_voice_uri') || '';
let selectedRate = parseFloat(localStorage.getItem('karen_voice_rate') || localStorage.getItem('jarvis_voice_rate')) || 1.05;
let selectedPitch = parseFloat(localStorage.getItem('karen_voice_pitch') || localStorage.getItem('jarvis_voice_pitch')) || 0.95;
const BACKEND_URL = window.location.origin;

async function undoLastAction() {
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/undo`, { method: 'POST' });
        const data = await response.json();
        logToTerminal(data.message, data.success ? 'cmd-output' : 'cmd-warning');
    } catch (err) {
        logToTerminal(`Undo failed: ${err.message}`, 'cmd-error');
    }
}

// Sparklines history buffers
const cpuHistory = [];
const memHistory = [];
const tempHistory = [];
const batteryHistory = [];
const MaxHistoryPoints = 60;

// Helper to update slider track filled portion visually (custom property --val)
function updateSliderTrack(slider) {
    if (!slider) return;
    const min = parseFloat(slider.min) || 0;
    const max = parseFloat(slider.max) || 100;
    const val = parseFloat(slider.value) || 0;
    const percent = ((val - min) / (max - min)) * 100;
    slider.style.setProperty('--val', `${percent}%`);
}

// Animate slider value changes (for voice commands / backend updates)
function animateSliderToValue(slider, targetValue, labelEl) {
    if (!slider) return;
    const startValue = parseInt(slider.value) || 0;
    if (startValue === targetValue) {
        updateSliderTrack(slider);
        return;
    }
    
    let duration = 300; // ms
    let startTime = null;
    
    function step(timestamp) {
        if (!startTime) startTime = timestamp;
        const progress = Math.min((timestamp - startTime) / duration, 1);
        const currentVal = Math.round(startValue + progress * (targetValue - startValue));
        slider.value = currentVal;
        updateSliderTrack(slider);
        if (labelEl) {
            labelEl.textContent = `${currentVal}%`;
        }
        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    }
    window.requestAnimationFrame(step);
}

// Helper to update element text with fade/slide-in transition
function updateElementTextWithTransition(el, newText) {
    if (!el) return;
    if (el.textContent === newText) return;
    
    el.classList.remove('val-update-trigger');
    void el.offsetWidth; // Force DOM reflow to restart animation
    el.textContent = newText;
    el.classList.add('val-update-trigger');
}

// 1. Digital Clock
function updateClock() {
    const now = new Date();
    const hours = String(now.getHours()).padStart(2, '0');
    const minutes = String(now.getMinutes()).padStart(2, '0');
    const seconds = String(now.getSeconds()).padStart(2, '0');
    clockEl.textContent = `${hours}:${minutes}:${seconds}`;
}
setInterval(updateClock, 1000);
updateClock();

// 2. Stat card progress bars
function setCardProgress(cardId, percent) {
    const card = document.getElementById(cardId);
    if (card) card.style.setProperty('--progress', `${percent}%`);
}

// 2b. Smooth Numerical Count-Up Animation
function animateValue(el, start, end, duration, suffix = "%") {
    if (!el) return;
    if (start === end) {
        el.textContent = `${end}${suffix}`;
        return;
    }
    if (isNaN(start) || isNaN(end)) {
        el.textContent = `${end}${suffix}`;
        return;
    }
    let startTimestamp = null;
    const step = (timestamp) => {
        if (!startTimestamp) startTimestamp = timestamp;
        const progress = Math.min((timestamp - startTimestamp) / duration, 1);
        const val = Math.floor(progress * (end - start) + start);
        el.textContent = `${val}${suffix}`;
        if (progress < 1) {
            window.requestAnimationFrame(step);
        }
    };
    window.requestAnimationFrame(step);
}

// 2c. Dynamic Chat Transcript Appender
function appendTranscript(speaker, text) {
    const box = document.querySelector('.transcript-box');
    if (!box) return;
    
    const line = document.createElement('div');
    line.className = `speech-bubble ${speaker === 'user' ? 'user-bubble' : 'karen-bubble jarvis-bubble'}`;
    
    const tag = document.createElement('span');
    tag.className = 'speaker-tag';
    tag.innerHTML = speaker === 'user' ? 'YOU' : 'KAREN';
    
    const p = document.createElement('p');
    p.className = 'speech-text';
    p.style.whiteSpace = 'pre-line';
    p.textContent = text;
    
    line.appendChild(tag);
    line.appendChild(p);
    box.appendChild(line);
    
    // Auto scroll
    box.scrollTop = box.scrollHeight;
    
    // Keep only last 10 entries
    while (box.children.length > 10) {
        box.removeChild(box.firstChild);
    }
    return line;
}

// 2d. Bare Sparkline Chart Renderer
function drawSparkline(canvasId, historyArray, value) {
    const canvas = document.getElementById(canvasId);
    if (!canvas) return;
    
    historyArray.push(value);
    if (historyArray.length > MaxHistoryPoints) {
        historyArray.shift();
    }
    
    const rect = canvas.getBoundingClientRect();
    canvas.width = rect.width * (window.devicePixelRatio || 1);
    canvas.height = rect.height * (window.devicePixelRatio || 1);
    
    const ctx = canvas.getContext('2d');
    if (!ctx) return;
    
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    if (historyArray.length < 2) return;
    
    ctx.lineWidth = 1.2 * (window.devicePixelRatio || 1);
    ctx.strokeStyle = '#00c8ff';
    ctx.shadowColor = 'rgba(0, 200, 255, 0.3)';
    ctx.shadowBlur = 3 * (window.devicePixelRatio || 1);
    
    ctx.beginPath();
    const stepX = canvas.width / (MaxHistoryPoints - 1);
    const yMax = 100;
    const yMin = 0;
    const range = yMax - yMin;
    
    for (let i = 0; i < historyArray.length; i++) {
        const val = historyArray[i];
        const x = i * stepX;
        const y = canvas.height - ((val - yMin) / range) * canvas.height;
        
        if (i === 0) {
            ctx.moveTo(x, y);
        } else {
            ctx.lineTo(x, y);
        }
    }
    ctx.stroke();
}

// 3. Log to Futuristic Terminal Console
function logToTerminal(message, type = 'system') {
    const line = document.createElement('div');
    line.className = `term-line ${type}-msg`;
    
    const timestamp = new Date().toLocaleTimeString();
    
    if (type === 'cmd-output') {
        line.className = 'term-line cmd-output';
        line.textContent = message;
    } else if (type === 'cmd-error') {
        line.className = 'term-line cmd-error';
        line.textContent = `[ERROR] ${message}`;
    } else {
        const stamp = document.createElement('span');
        stamp.style.color = type === 'cmd-input' ? 'var(--text-muted)' : 'rgba(0, 210, 255, 0.4)';
        stamp.textContent = `[${timestamp}] `;
        line.append(stamp, type === 'cmd-input' ? `$ ${message}` : String(message));
    }
    
    terminalConsole.appendChild(line);
    terminalConsole.scrollTop = terminalConsole.scrollHeight;
}

// Helper to perform authenticated fetch calls using the dynamic auth token
async function fetchWithAuth(url, options = {}) {
    options.headers = options.headers || {};
    const token = window.KAREN_AUTH_TOKEN || window.JARVIS_AUTH_TOKEN || '';
    options.headers['X-Karen-Token'] = token;
    options.headers['X-Jarvis-Token'] = token;
    return fetch(url, options);
}

// 4. WebSocket setup for real-time diagnostics
function connectWebSocket() {
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const token = window.KAREN_AUTH_TOKEN || window.JARVIS_AUTH_TOKEN || '';
    const wsUrl = `${wsProto}//${window.location.host}/ws/stats?token=${token}`;
    
    logToTerminal('Initializing telemetry link...');
    ws = new WebSocket(wsUrl);
    
    ws.onopen = () => {
        wsStatusEl.classList.add('connected');
        wsStatusEl.querySelector('span').textContent = 'CORE ONLINE';
        logToTerminal('Telemetry handshake complete. System data streaming active.');
    };
    
    ws.onmessage = (event) => {
        const data = JSON.parse(event.data);
        if (data.action === "trigger_listen") {
            logToTerminal("External trigger: Initiating vocal input channels.");
            toggleSpeech();
        } else if (data.type === "alert") {
            soundError.play();
            if (navigator.vibrate) navigator.vibrate([150, 80, 150]);
            appendTranscript('karen', data.message);
            logToTerminal(data.message, 'cmd-warning');
            speak(data.message, true);  // reminders are personal
        } else if (data.type === "browser_update") {
            updateBrowserUI(data.status);
        } else {
            updateDiagnostics(data);
        }
    };
    
    ws.onclose = () => {
        wsStatusEl.classList.remove('connected');
        wsStatusEl.querySelector('span').textContent = 'CORE OFFLINE';
        logToTerminal('Telemetry link disconnected. Retrying in 5 seconds...', 'cmd-error');
        setTimeout(connectWebSocket, 5000);
    };
    
    ws.onerror = (err) => {
        console.error('WS Error:', err);
    };
}

function updateDiagnostics(stats) {
    // CPU
    setCardProgress('stat-cpu', stats.cpu_pct);
    const oldCpu = parseInt(cpuValue.textContent) || 0;
    const newCpu = Math.round(stats.cpu_pct);
    animateValue(cpuValue, oldCpu, newCpu, 400, "%");
    cpuDetails.textContent = `${stats.cpu_cores} Cores`;
    if (stats.cpu_pct !== undefined) {
        drawSparkline('cpu-sparkline', cpuHistory, stats.cpu_pct);
    }
    
    // Memory
    setCardProgress('stat-mem', stats.mem_pct);
    const oldMem = parseInt(memValue.textContent) || 0;
    const newMem = Math.round(stats.mem_pct);
    animateValue(memValue, oldMem, newMem, 400, "%");
    memDetails.textContent = `${stats.mem_used} / ${stats.mem_total}`;
    if (stats.mem_pct !== undefined) {
        drawSparkline('mem-sparkline', memHistory, stats.mem_pct);
    }
    
    // Storage
    setCardProgress('stat-disk', stats.disk_pct);
    const oldDisk = parseInt(diskValue.textContent) || 0;
    const newDisk = Math.round(stats.disk_pct);
    animateValue(diskValue, oldDisk, newDisk, 400, "%");
    diskDetails.textContent = `${stats.disk_used} / ${stats.disk_total}`;
    
    // Temp
    let tempPct = 0;
    const oldTemp = parseInt(tempValue.textContent) || 0;
    if (stats.temperature !== 'N/A') {
        const tVal = parseFloat(stats.temperature);
        tempPct = Math.min(100, Math.max(0, tVal));
        animateValue(tempValue, oldTemp, Math.round(tVal), 400, "°C");
        if (tVal > 75) {
            tempDetails.textContent = 'CRITICAL TEMP';
        } else if (tVal > 60) {
            tempDetails.textContent = 'HIGH TEMP';
        } else {
            tempDetails.textContent = 'STABLE';
        }
        drawSparkline('temp-sparkline', tempHistory, tVal);
    } else {
        tempValue.textContent = 'N/A';
        tempDetails.textContent = 'NO SENSOR';
    }
    tempValue.style.color = '#ffffff';
    tempDetails.style.color = '#666666';
    const tempCard = document.getElementById('stat-temp');
    if (tempCard) {
        tempCard.style.setProperty('--progress', `${tempPct}%`);
    }
    
    // Battery Card
    const batPct = stats.battery_pct || 0;
    const batteryValEl = document.getElementById('battery-value');
    if (batteryValEl) {
        const oldBat = parseInt(batteryValEl.textContent) || 0;
        animateValue(batteryValEl, oldBat, batPct, 400, "%");
    }
    const batteryDetailsEl = document.getElementById('battery-details');
    if (batteryDetailsEl) {
        batteryDetailsEl.textContent = stats.battery_status || 'Unknown';
    }
    const batteryCard = document.getElementById('stat-battery');
    if (batteryCard) {
        batteryCard.style.setProperty('--progress', `${batPct}%`);
    }
    if (stats.battery_pct !== undefined) {
        drawSparkline('battery-sparkline', batteryHistory, stats.battery_pct);
    }
    
    if (systemUptime) systemUptime.textContent = stats.uptime;
    
    // Update newly added 3-column Center Voice Panel Mini-Widgets
    const miniWifiSsid = document.getElementById('mini-wifi-ssid');
    const miniWifiStatus = document.getElementById('mini-wifi-status');
    const isWifiEnabled = stats.wifi_status === 'enabled';
    if (miniWifiSsid) {
        updateElementTextWithTransition(miniWifiSsid, isWifiEnabled ? (stats.wifi_ssid || 'CONNECTED') : 'OFFLINE');
    }
    if (miniWifiStatus) {
        updateElementTextWithTransition(miniWifiStatus, isWifiEnabled ? 'WI-FI: ON' : 'WI-FI: OFF');
    }
    
    const miniMediaWidget = document.getElementById('mini-media-widget');
    const miniMediaTitle = document.getElementById('mini-media-title');
    const miniMediaArtist = document.getElementById('mini-media-artist');
    if (stats.now_playing) {
        const title = stats.now_playing.title || 'IDLE';
        const artist = stats.now_playing.artist || 'NO ACTIVE TRACK';
        if (miniMediaTitle) updateElementTextWithTransition(miniMediaTitle, title.toUpperCase());
        if (miniMediaArtist) updateElementTextWithTransition(miniMediaArtist, artist.toUpperCase());
        
        // Make widget background slightly dynamic based on music state
        if (miniMediaWidget) {
            if (title !== 'IDLE') {
                miniMediaWidget.style.borderColor = 'rgba(0, 240, 255, 0.2)';
            } else {
                miniMediaWidget.style.borderColor = '';
            }
        }
    }
    
    // Set dynamic Date in mini clock widget
    const miniDateVal = document.getElementById('mini-date-val');
    if (miniDateVal) {
        const d = new Date();
        const months = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
        const dayStr = String(d.getDate()).padStart(2, '0');
        const monthStr = months[d.getMonth()];
        const yearStr = d.getFullYear();
        miniDateVal.textContent = `${dayStr} ${monthStr} ${yearStr}`;
    }

    // Quick toggle button states
    const isBtOn = stats.bluetooth_status === 'on' || stats.bluetooth_status === 'enabled';
    for (const [id, on] of [['btn-wifi', isWifiEnabled], ['btn-bluetooth', isBtOn], ['btn-dnd', stats.dnd_active]]) {
        const btn = document.getElementById(id);
        if (btn) btn.classList.toggle('active', Boolean(on));
    }
    
    // Sliders (only update if user is not active dragging)
    if (document.activeElement !== volumeSlider) {
        animateSliderToValue(volumeSlider, stats.volume, volumeValSlider);
        isMuted = stats.muted;
        updateMuteButtonUI();
    }
    if (document.activeElement !== brightnessSlider) {
        animateSliderToValue(brightnessSlider, stats.brightness, brightnessValSlider);
    }
}

function updateMuteButtonUI() {
    if (isMuted) {
        volMuteIcon.className = 'fa-solid fa-volume-xmark';
        volMuteBtn.style.color = 'var(--text-muted)';
        volMuteBtn.style.borderColor = 'var(--border-subtle)';
    } else {
        volMuteIcon.className = 'fa-solid fa-volume-high';
        volMuteBtn.style.color = 'var(--text-primary)';
        volMuteBtn.style.borderColor = 'var(--border-primary)';
    }
}

// 5. Speech Synthesis Setup (KAREN voice)
function initVoices() {
    if (!speechSynth) return;
    
    let retries = 0;
    const loadVoices = () => {
        const voices = speechSynth.getVoices();
        if (voices.length === 0) {
            if (retries < 15) {
                retries++;
                setTimeout(loadVoices, 150);
            }
            return;
        }
        
        // Clear dropdown
        voiceSelect.innerHTML = '';
        
        // Find default selection
        let defaultVoice = voices.find(v => v.name.includes('Google UK English Male') && v.lang.startsWith('en')) || 
                           voices.find(v => v.name.includes('Male') && v.lang.startsWith('en')) ||
                           voices.find(v => v.lang.startsWith('en-GB')) ||
                           voices.find(v => v.lang.startsWith('en-US')) ||
                           voices[0];
                           
        voices.forEach(voice => {
            const option = document.createElement('option');
            option.value = voice.voiceURI;
            option.textContent = `${voice.name} (${voice.lang})`;
            
            // Check if this is our stored voice or default voice
            if (selectedVoiceURI && voice.voiceURI === selectedVoiceURI) {
                option.selected = true;
                karenVoice = voice;
                jarvisVoice = voice;
            } else if (!selectedVoiceURI && defaultVoice && voice.voiceURI === defaultVoice.voiceURI) {
                option.selected = true;
                karenVoice = voice;
                jarvisVoice = voice;
                selectedVoiceURI = voice.voiceURI;
            }
            voiceSelect.appendChild(option);
        });
        
        if (!karenVoice && voices.length > 0) {
            karenVoice = voices[0];
            jarvisVoice = voices[0];
            selectedVoiceURI = voices[0].voiceURI;
        }
    };
    
    loadVoices();
    if (speechSynth.onvoiceschanged !== undefined) {
        speechSynth.onvoiceschanged = loadVoices;
    }
}
initVoices();

// Setup sliders values
voiceRate.value = selectedRate;
rateLbl.textContent = `${selectedRate.toFixed(2)}x`;
voicePitch.value = selectedPitch;
pitchLbl.textContent = `${selectedPitch.toFixed(2)}x`;

// Voice event listeners
voiceSelect.addEventListener('change', (e) => {
    selectedVoiceURI = e.target.value;
    const voices = speechSynth.getVoices();
    karenVoice = voices.find(v => v.voiceURI === selectedVoiceURI);
    jarvisVoice = karenVoice;
    logToTerminal(`Vocal signature updated: ${karenVoice ? karenVoice.name : 'Unknown'}`);
});

voiceRate.addEventListener('input', (e) => {
    selectedRate = parseFloat(e.target.value);
    rateLbl.textContent = `${selectedRate.toFixed(2)}x`;
});

voicePitch.addEventListener('input', (e) => {
    selectedPitch = parseFloat(e.target.value);
    pitchLbl.textContent = `${selectedPitch.toFixed(2)}x`;
});

testVoiceBtn.addEventListener('click', () => {
    speak("Vocal system integration complete. KAREN speech synthesis calibrated, sir.");
});

async function speak(text, isPrivate = false) {
    // Cancel any active audio playback
    if (activeElevenLabsAudio) {
        try {
            activeElevenLabsAudio.pause();
            activeElevenLabsAudio.currentTime = 0;
        } catch (e) {}
        activeElevenLabsAudio = null;
    }
    
    isSpeaking = true;
    setReactorMode('speaking');
    
    // Try Server-side TTS endpoint (ElevenLabs when configured / Free local espeak-ng fallback)
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/tts`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: text, local_only: isPrivate })
        });
        
        if (response.ok) {
            const provider = response.headers.get('X-TTS-Provider') || 'local_espeak';
            const fallbackReason = response.headers.get('X-TTS-Fallback');
            const ttsBadge = document.getElementById('tts-badge-val');
            
            if (provider === 'elevenlabs') {
                logToTerminal(`[TTS] Synthesis active: ELEVENLABS cloud audio`, 'cmd-output');
                if (ttsBadge) ttsBadge.textContent = 'ELEVENLABS';
            } else {
                if (fallbackReason) {
                    logToTerminal(`[TTS] Provider: LOCAL (espeak-ng) [Fallback: ${fallbackReason.substring(0, 60)}]`, 'cmd-output');
                } else {
                    logToTerminal(`[TTS] Synthesis active: LOCAL (espeak-ng)`, 'cmd-output');
                }
                if (ttsBadge) ttsBadge.textContent = 'LOCAL';
            }
            
            const blob = await response.blob();
            const audioUrl = URL.createObjectURL(blob);
            const audio = new Audio(audioUrl);
            activeElevenLabsAudio = audio;
            
            audio.onended = () => {
                isSpeaking = false;
                setReactorMode('idle');
                activeElevenLabsAudio = null;
            };
            
            audio.onerror = (err) => {
                console.warn('Server TTS playback error, falling back to browser synthesis:', err);
                logToTerminal(`[TTS] Audio element playback failed. Falling back to browser SpeechSynthesis.`, 'cmd-warning');
                fallbackToBrowserSpeech(text, false, isPrivate);
            };
            
            try {
                await audio.play();
                return;
            } catch (playErr) {
                console.warn('Audio play() promise rejected (autoplay policy), falling back:', playErr);
                fallbackToBrowserSpeech(text, false, isPrivate);
                return;
            }
        } else {
            console.warn('Server TTS endpoint returned non-OK status. Falling back to browser TTS.');
        }
    } catch (err) {
        console.warn('Server TTS request failed. Falling back to browser TTS:', err);
    }
    
    fallbackToBrowserSpeech(text, false, isPrivate);
}

function fallbackToBrowserSpeech(text, isRetry = false, isPrivate = false) {
    if (!speechSynth || isPrivate) {
        isSpeaking = false;
        setReactorMode('idle');
        return;
    }
    
    const ttsBadge = document.getElementById('tts-badge-val');
    if (ttsBadge) ttsBadge.textContent = 'BROWSER';
    logToTerminal(`[TTS] Synthesis active: BROWSER (WebSpeech API)`, 'cmd-output');
    
    const speakUtterance = () => {
        const utterance = new SpeechSynthesisUtterance(text);
        
        if (isRetry) {
            // Force browser to use system default voice engine
            utterance.voice = null;
            logToTerminal("Retrying vocal synthesis with system default voice...", "cmd-warning");
        } else {
            // Dynamic voice loading fallback if karenVoice was not initialized
            if (!karenVoice && !jarvisVoice) {
                const voices = speechSynth.getVoices();
                if (voices && voices.length > 0) {
                    karenVoice = voices.find(v => v.name.includes('Google UK English Male') && v.lang.startsWith('en')) || 
                                 voices.find(v => v.name.includes('Male') && v.lang.startsWith('en')) ||
                                 voices.find(v => v.lang.startsWith('en')) || 
                                 voices[0];
                    jarvisVoice = karenVoice;
                }
            }
            if (karenVoice || jarvisVoice) {
                utterance.voice = karenVoice || jarvisVoice;
            }
        }
        
        utterance.pitch = selectedPitch;
        utterance.rate = selectedRate;
        
        utterance.onstart = () => {
            isSpeaking = true;
            setReactorMode('speaking');
        };
        
        utterance.onend = () => {
            isSpeaking = false;
            setReactorMode('idle');
        };
        
        utterance.onerror = (e) => {
            console.error('Speech synthesis error:', e);
            logToTerminal(`Speech synthesis error: ${e.error || 'unknown'}`, 'cmd-error');
            
            // Retry with system default voice on failure
            if (!isRetry && (e.error === 'synthesis-failed' || e.error === 'audio-busy')) {
                isSpeaking = false;
                setReactorMode('idle');
                fallbackToBrowserSpeech(text, true);
            } else {
                isSpeaking = false;
                setReactorMode('idle');
            }
        };
        
        speechSynth.speak(utterance);
    };

    // If already speaking, cancel active queue and wait 100ms for browser engine to reset
    if (speechSynth.speaking) {
        speechSynth.cancel();
        setTimeout(speakUtterance, 100);
    } else {
        // Safe play
        speakUtterance();
    }
}

// 6. Speech Recognition Setup
let isContinuousListening = true;
let isActivated = false;

// 7. Panic Interrupt Handler
document.addEventListener('keydown', async (event) => {
    // Panic interrupts: ESC, Ctrl+C, or Space to stop speaking immediately
    if (isSpeaking && (event.key === 'Escape' || 
                      (event.ctrlKey && event.key === 'c') || 
                      event.key === ' ')) {
        event.preventDefault();
        stopSpeaking();
        logToTerminal('Panic interrupt detected: Stopping speech output.', 'cmd-warning');
        isActivated = false;
        setReactorMode('idle');
        voiceIndicatorEl.querySelector('span').textContent = 'MIC STANDBY';
        voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone-lines';
    }
    
    // Undo last action with Ctrl+Z
    if (event.ctrlKey && event.key === 'z') {
        event.preventDefault();
        await undoLastAction();
    }
    
    // Quick activation with Ctrl+Shift+J
    if (event.ctrlKey && event.shiftKey && event.key === 'J') {
        event.preventDefault();
        if (!isSpeaking) {
            isActivated = true;
            setReactorMode('listening');
            voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
            logToTerminal('Manual activation: Listening for command...');
            try {
                soundPing.play();
            } catch(e){}
        }
    }
});

function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
        logToTerminal('Speech recognition not supported in this browser.', 'cmd-error');
        return;
    }
    
    recognition = new SpeechRecognition();
    recognition.continuous = true;
    recognition.interimResults = true;
    recognition.lang = 'en-US';
    
    recognition.onstart = () => {
        isListening = true;
        voiceIndicatorEl.classList.add('active');
        if (isActivated) {
            setReactorMode('listening');
            voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
        } else {
            setReactorMode('idle');
            voiceIndicatorEl.querySelector('span').textContent = 'MIC STANDBY';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone-lines';
        }
    };
    
    recognition.onresult = (event) => {
        let interimTranscript = '';
        let finalTranscript = '';
        
        for (let i = event.resultIndex; i < event.results.length; ++i) {
            if (event.results[i].isFinal) {
                finalTranscript += event.results[i][0].transcript;
            } else {
                interimTranscript += event.results[i][0].transcript;
            }
        }
        
        const fullTranscript = (finalTranscript + ' ' + interimTranscript).toLowerCase().trim();
        
        // 1. Voice-based Barge-In Detection (Stop assistant if speaking)
        if (isSpeaking && fullTranscript.length > 0) {
            const hasStopWord = fullTranscript.includes('stop') || 
                                fullTranscript.includes('cancel') || 
                                fullTranscript.includes('hush') || 
                                fullTranscript.includes('shut up') || 
                                fullTranscript.includes('karen') ||
                                fullTranscript.includes('jarvis');
                                
            if (hasStopWord) {
                stopSpeaking();
                logToTerminal('Voice interrupt detected: Stopping speech output.', 'cmd-warning');
                isActivated = true;
                setReactorMode('listening');
                voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
                voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
                try {
                    soundPing.play();
                } catch(e){}
                return;
            }
        }
        
        // 2. Enhanced Wake Word Detection with Multiple Variations
        if (!isActivated && !isSpeaking) {
            const wakeWords = [
                'hey karen', 'ok karen', 'okay karen', 'karen',
                'hello karen', 'hi karen', 'yo karen',
                'hey there karen', 'listen karen', 'karen listen',
                'hey jarvis', 'ok jarvis', 'okay jarvis', 'jarvis',
                'hey friday', 'friday',
                'hello jarvis', 'hi jarvis', 'yo jarvis',
                'hey there jarvis', 'listen jarvis', 'jarvis listen'
            ];
            
            let hasWakeWord = false;
            for (const word of wakeWords) {
                if (fullTranscript.includes(word)) {
                    hasWakeWord = true;
                    break;
                }
            }
                                
            if (hasWakeWord) {
                isActivated = true;
                setReactorMode('listening');
                voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
                voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
                logToTerminal('Wake word detected. Listening for command...');
                
                try {
                    soundPing.play();
                } catch(e){}
                
                if (recognition.abort) {
                    recognition.abort();
                }
                return;
            }
        }
        
        // 3. Process Active Command
        if (isActivated && finalTranscript.trim().length > 0) {
            let command = finalTranscript.trim();
            logToTerminal(`Voice command detected: "${command}"`);
            
            // Clean up wake words from the beginning of the command
            const prefixes = [
                /^\s*hey\s+karen\s*,?\s*/i,
                /^\s*karen\s*,?\s*/i,
                /^\s*ok\s+karen\s*,?\s*/i,
                /^\s*okay\s+karen\s*,?\s*/i,
                /^\s*hey\s+jarvis\s*,?\s*/i,
                /^\s*jarvis\s*,?\s*/i,
                /^\s*hey\s+friday\s*,?\s*/i,
                /^\s*friday\s*,?\s*/i
            ];
            for (const prefix of prefixes) {
                command = command.replace(prefix, '');
            }
            
            if (command.trim().length > 0) {
                isActivated = false;
                handleUserQuery(command, 'voice');
                
                if (recognition.abort) {
                    recognition.abort();
                }
            }
        }
    };
    
    recognition.onerror = (event) => {
        console.error('Speech error:', event.error);
        if (event.error === 'not-allowed') {
            isContinuousListening = false;
            logToTerminal('Microphone permission denied.', 'cmd-error');
        } else if (event.error !== 'no-speech' && event.error !== 'aborted') {
            logToTerminal(`Speech error: ${event.error}`, 'cmd-error');
        }
        setReactorMode('idle');
    };
    
    recognition.onend = () => {
        isListening = false;
        
        if (isContinuousListening) {
            setTimeout(() => {
                try {
                    recognition.start();
                } catch(e) {}
            }, 50);
        } else {
            if (!isSpeaking) {
                setReactorMode('idle');
            }
            voiceIndicatorEl.classList.remove('active');
            voiceIndicatorEl.querySelector('span').textContent = 'MIC INACTIVE';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone-slash';
        }
    };
}
initSpeechRecognition();

// Start continuous listening on first user interaction (browser restriction bypass)
document.addEventListener('click', () => {
    if (recognition && !isListening) {
        isContinuousListening = true;
        isActivated = false;
        try {
            recognition.start();
        } catch(e) {}
    }
}, { once: true });

function stopSpeaking() {
    if (speechSynth) {
        speechSynth.cancel();
    }
    if (activeElevenLabsAudio) {
        try {
            activeElevenLabsAudio.pause();
            activeElevenLabsAudio.currentTime = 0;
        } catch (e) {}
        activeElevenLabsAudio = null;
    }
    isSpeaking = false;
    setReactorMode('idle');
}

function toggleSpeech() {
    if (!recognition) {
        logToTerminal('Voice Recognition: Web Speech API unavailable in this browser.', 'cmd-warning');
        return;
    }
    
    if (isSpeaking) {
        stopSpeaking();
        isActivated = true;
        setReactorMode('listening');
        if (voiceIndicatorEl) {
            voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
        }
        try {
            soundPing.play();
        } catch(e){}
        return;
    }
    
    if (!isActivated) {
        isActivated = true;
        setReactorMode('listening');
        if (voiceIndicatorEl) {
            voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
        }
        try {
            soundPing.play();
        } catch(e){}
        if (!isListening) {
            try {
                recognition.start();
            } catch (e) {}
        }
    } else {
        isActivated = false;
        setReactorMode('idle');
        if (voiceIndicatorEl) {
            voiceIndicatorEl.querySelector('span').textContent = 'MIC STANDBY';
            voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone-lines';
        }
        if (recognition.stop) {
            try {
                recognition.stop();
            } catch (e) {}
        }
    }
}

// Reactor visuals controller
function setReactorMode(mode) {
    const reactor = arcReactorBtn;
    if (!reactor) return;
    reactor.classList.remove('listening', 'speaking', 'thinking', 'error');
    
    const stateLabel = document.getElementById('reactor-state-label');
    
    if (mode === 'listening') {
        reactor.classList.add('listening');
        if (stateLabel) stateLabel.textContent = 'VOICE RECOGNITION ACTIVE';
    } else if (mode === 'speaking') {
        reactor.classList.add('speaking');
        if (stateLabel) stateLabel.textContent = 'TRANSMITTING SYNTHESIZED RESPONSE';
    } else if (mode === 'thinking') {
        reactor.classList.add('thinking');
        if (stateLabel) stateLabel.textContent = 'PROCESSING NEURAL ACTION...';
    } else if (mode === 'error') {
        reactor.classList.add('error');
        if (stateLabel) stateLabel.textContent = 'SYSTEM ATTENTION REQUIRED';
    } else {
        if (stateLabel) stateLabel.textContent = 'SYSTEM READY · AWAITING INPUT';
    }
}

// Spacebar shortcut for voice commands
document.addEventListener('keydown', (e) => {
    // If they are typing in an input field, do not trigger mic
    if (document.activeElement.tagName === 'INPUT' || document.activeElement.tagName === 'TEXTAREA') {
        return;
    }
    if (e.code === 'Space') {
        e.preventDefault();
        toggleSpeech();
    }
});

arcReactorBtn.addEventListener('click', toggleSpeech);

// 7. Backend Interactions & Real Health Check
async function checkApiKeyConfig() {
    return checkSystemHealth();
}

async function checkSystemHealth() {
    try {
        const res = await fetchWithAuth(`${BACKEND_URL}/api/settings`);
        if (!res.ok) throw new Error('Settings check failed');
        const data = await res.json();
        
        const aiBadge = document.getElementById('ai-badge-val');
        const ttsBadge = document.getElementById('tts-badge-val');
        const bannerTextEl = document.getElementById('banner-text');
        
        // 1. Evaluate AI Provider Status
        if (data.ai_provider === 'local') {
            const isHealthy = data.local_health && data.local_health.available && data.local_health.model_present;
            if (isHealthy) {
                if (aiBadge) {
                    aiBadge.textContent = `LOCAL ● ONLINE (${data.local_model || 'qwen3:1.7b'})`;
                    aiBadge.className = 'badge-value cyan-glow';
                }
                if (apiKeyBannerEl) apiKeyBannerEl.classList.add('hidden');
            } else if (data.local_health && data.local_health.available) {
                if (aiBadge) {
                    aiBadge.textContent = 'LOCAL ● MODEL MISSING';
                    aiBadge.className = 'badge-value';
                }
                if (bannerTextEl) bannerTextEl.textContent = `Notice: Local Ollama model '${data.local_model || 'qwen3:1.7b'}' not found. Run 'ollama pull ${data.local_model || 'qwen3:1.7b'}' to install.`;
                if (apiKeyBannerEl) apiKeyBannerEl.classList.remove('hidden');
            } else {
                if (aiBadge) {
                    aiBadge.textContent = 'LOCAL ● OFFLINE';
                    aiBadge.className = 'badge-value';
                }
                if (bannerTextEl) bannerTextEl.textContent = `Notice: Local Ollama daemon is offline at ${data.local_endpoint || 'http://127.0.0.1:11434'}. Start Ollama service to enable offline AI.`;
                if (apiKeyBannerEl) apiKeyBannerEl.classList.remove('hidden');
            }
        } else if (data.ai_provider === 'gemini') {
            if (data.gemini_configured) {
                if (aiBadge) {
                    aiBadge.textContent = 'GEMINI ● ONLINE';
                    aiBadge.className = 'badge-value cyan-glow';
                }
                if (apiKeyBannerEl) apiKeyBannerEl.classList.add('hidden');
            } else {
                if (aiBadge) {
                    aiBadge.textContent = 'GEMINI ● UNCONFIGURED';
                    aiBadge.className = 'badge-value';
                }
                if (bannerTextEl) bannerTextEl.textContent = 'Notice: Gemini cloud provider selected but personal API key is not configured.';
                if (apiKeyBannerEl) apiKeyBannerEl.classList.remove('hidden');
            }
        }
        
        // 2. Evaluate TTS Status truthfully
        if (data.tts_provider === 'elevenlabs' && data.elevenlabs_configured) {
            if (ttsBadge) {
                ttsBadge.textContent = 'ELEVENLABS ● ACTIVE';
                ttsBadge.className = 'badge-value cyan-glow';
            }
        } else if (data.tts_status === 'fallback') {
            if (ttsBadge) {
                ttsBadge.textContent = 'LOCAL ● ESPEAK (FALLBACK)';
                ttsBadge.className = 'badge-value';
            }
        } else {
            if (ttsBadge) {
                ttsBadge.textContent = 'LOCAL ● ESPEAK-NG';
                ttsBadge.className = 'badge-value';
            }
        }
        
        // Update Modal Health Indicator Pill if open
        const localPill = document.getElementById('local-ollama-health-pill');
        if (localPill) {
            const isHealthy = data.local_health && data.local_health.available && data.local_health.model_present;
            localPill.textContent = isHealthy ? 'ONLINE' : 'OFFLINE';
            localPill.className = `status-pill ${isHealthy ? 'online' : 'offline'}`;
        }
    } catch (err) {
        console.error('System Health Check Error:', err);
    }
}

async function handleUserQuery(queryText, source = 'text') {
    if (!queryText.trim()) return;
    
    stopSpeaking();
    setReactorMode('thinking');
    
    // Update mini-widgets
    const miniLastCmd = document.getElementById('mini-last-cmd');
    const miniLastCmdResp = document.getElementById('mini-last-cmd-resp');
    if (miniLastCmd) {
        updateElementTextWithTransition(miniLastCmd, queryText.toUpperCase());
    }
    if (miniLastCmdResp) {
        updateElementTextWithTransition(miniLastCmdResp, 'PROCESSING...');
    }
    
    // Append User Speech
    appendTranscript('user', queryText);
    logToTerminal(queryText, 'cmd-input');
    
    // Add temporary loading indicator for KAREN
    const transcriptBox = document.querySelector('.transcript-box');
    let karenPlaceholder = document.createElement('div');
    karenPlaceholder.className = 'speech-bubble karen-bubble jarvis-bubble loading-state';
    karenPlaceholder.innerHTML = `
        <span class="speaker-tag">karen &middot;</span>
        <div class="matrix-loader-chat">
            <span class="matrix-char">0</span>
            <span class="matrix-char">1</span>
            <span class="matrix-char">0</span>
            <span class="matrix-char">1</span>
            <span class="matrix-char">0</span>
            <span class="matrix-char">1</span>
        </div>
    `;
    if (transcriptBox) {
        transcriptBox.appendChild(karenPlaceholder);
        transcriptBox.scrollTop = transcriptBox.scrollHeight;
    }
    
    // Start Matrix shuffle interval for this loading state
    const shuffleInterval = setInterval(() => {
        const chars = karenPlaceholder.querySelectorAll('.matrix-char');
        if (chars.length === 0) {
            clearInterval(shuffleInterval);
            return;
        }
        const alphabet = "01ABCDEFGHIJKLMNOPQRSTUVWXYZ@#$%&*";
        chars.forEach(c => {
            c.textContent = alphabet.charAt(Math.floor(Math.random() * alphabet.length));
        });
    }, 60);
    karenPlaceholder.dataset.intervalId = shuffleInterval;
    
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/command`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query: queryText, source: source })
        });
        
        if (!response.ok) {
            throw new Error(`HTTP error! status: ${response.status}`);
        }
        
        const data = await response.json();
        
        // Remove placeholder and append real response
        if (karenPlaceholder) {
            if (karenPlaceholder.dataset.intervalId) {
                clearInterval(parseInt(karenPlaceholder.dataset.intervalId));
            }
            karenPlaceholder.remove();
        }
        appendTranscript('karen', data.response);
        
        // Update response in mini widget
        if (miniLastCmdResp) {
            const cleanResp = data.response.split(/[.?!]/)[0] || data.response;
            updateElementTextWithTransition(miniLastCmdResp, cleanResp.toUpperCase().trim());
        }
        
        // Speak Response
        speak(data.response, data.private);
        
        // Audible (and, on devices that support it, haptic) confirmation
        const failed = (data.logs || []).some(log => !log.success);
        (failed ? soundError : soundSuccess).play();
        if (navigator.vibrate) navigator.vibrate(failed ? [80, 60, 80] : 40);
        
        // Log executions to terminal
        if (data.logs && data.logs.length > 0) {
            data.logs.forEach(log => {
                const status = log.success ? 'SUCCESS' : 'FAILED';
                logToTerminal(`Action: ${log.action} -> Status: ${status}`);
                if (log.output) {
                    logToTerminal(log.output, 'cmd-output');
                }
                if (log.error) {
                    logToTerminal(log.error, 'cmd-error');
                }
            });
        } else {
            logToTerminal('Query processed conversationally. No system actions executed.');
        }

        // Update stats
        if (data.stats) {
            updateDiagnostics(data.stats);
        }
        
    } catch (err) {
        if (karenPlaceholder) {
            if (karenPlaceholder.dataset.intervalId) {
                clearInterval(parseInt(karenPlaceholder.dataset.intervalId));
            }
            karenPlaceholder.remove();
        }
        appendTranscript('karen', 'Apologies, sir. I experienced an interrupt while transmitting your request.');
        logToTerminal(err.message, 'cmd-error');
        if (miniLastCmdResp) {
            updateElementTextWithTransition(miniLastCmdResp, 'EXECUTION ERROR');
        }
    }
}

chatForm.addEventListener('submit', (e) => {
    e.preventDefault();
    const text = chatInput.value;
    if (text.trim()) {
        handleUserQuery(text);
        chatInput.value = '';
    }
});

// 8. Settings Modal Configuration
async function loadSettingsToModal() {
    try {
        const res = await fetchWithAuth(`${BACKEND_URL}/api/settings`);
        const data = await res.json();
        
        // 1. AI Provider Selection
        const providerRadio = document.querySelector(`input[name="ai-provider-select"][value="${data.ai_provider || 'local'}"]`);
        if (providerRadio) {
            providerRadio.checked = true;
            document.querySelectorAll('.provider-card').forEach(c => c.classList.remove('active'));
            const parentCard = providerRadio.closest('.provider-card');
            if (parentCard) parentCard.classList.add('active');
        }
        
        // 2. Health Pill
        const localPill = document.getElementById('local-ollama-health-pill');
        if (localPill) {
            const isHealthy = data.local_health && data.local_health.available && data.local_health.model_present;
            localPill.textContent = isHealthy ? 'ONLINE' : 'OFFLINE';
            localPill.className = `status-pill ${isHealthy ? 'online' : 'offline'}`;
        }
        
        const geminiInput = document.getElementById('gemini-api-key-input');
        if (geminiInput) {
            geminiInput.placeholder = data.gemini_configured ? 'Already configured (Leave blank to keep current)' : 'AIzaSy...';
        }
        
        const elKeyInput = document.getElementById('elevenlabs-api-key-input');
        if (elKeyInput) {
            elKeyInput.placeholder = data.elevenlabs_configured ? 'Already configured (Leave blank to keep current)' : 'sk_...';
        }
        
        const elVoiceInput = document.getElementById('elevenlabs-voice-id-input');
        if (elVoiceInput) {
            elVoiceInput.value = data.elevenlabs_voice_id || '';
        }
        
        const elModelSelect = document.getElementById('elevenlabs-model-select');
        if (elModelSelect) {
            elModelSelect.value = data.elevenlabs_model_id || 'eleven_turbo_v2_5';
        }
    } catch (err) {
        console.error('Failed to load settings:', err);
    }
}

// Provider card click selection
document.querySelectorAll('.provider-card').forEach(card => {
    card.addEventListener('click', () => {
        document.querySelectorAll('.provider-card').forEach(c => c.classList.remove('active'));
        card.classList.add('active');
        const radio = card.querySelector('input[type="radio"]');
        if (radio) radio.checked = true;
    });
});

async function loadDiscoveredApps() {
    const container = document.getElementById('app-approval-list');
    if (!container) return;
    
    container.innerHTML = '<p class="empty-list-notice">Scanning for system applications...</p>';
    
    try {
        const discRes = await fetchWithAuth(`${BACKEND_URL}/api/apps/discovered`);
        const appRes = await fetchWithAuth(`${BACKEND_URL}/api/apps/approved`);
        
        if (discRes.ok && appRes.ok) {
            const discData = await discRes.json();
            const appData = await appRes.json();
            
            const discovered = discData.apps || [];
            const approvedKeys = Object.keys(appData.approved || {}).map(k => k.toLowerCase());
            
            // Filter out already approved apps to only show unapproved ones
            const unapproved = discovered.filter(app => !approvedKeys.includes(app.name.toLowerCase()));
            
            if (unapproved.length === 0) {
                container.innerHTML = '<p class="empty-list-notice" style="color: var(--success-green);">All discovered applications are approved.</p>';
                return;
            }
            
            container.innerHTML = '';
            unapproved.forEach(app => {
                const row = document.createElement('div');
                row.style.display = 'flex';
                row.style.justifyContent = 'space-between';
                row.style.alignItems = 'center';
                row.style.padding = '6px 0';
                row.style.borderBottom = '1px solid rgba(255, 255, 255, 0.05)';
                
                const nameSpan = document.createElement('span');
                nameSpan.style.fontSize = '11px';
                nameSpan.style.fontFamily = 'var(--font-mono)';
                nameSpan.style.color = '#d8dbde';
                nameSpan.textContent = app.name;
                
                const approveBtn = document.createElement('button');
                approveBtn.className = 'approve-btn';
                approveBtn.style.padding = '3px 8px';
                approveBtn.style.fontSize = '10px';
                approveBtn.style.background = 'rgba(0, 200, 255, 0.12)';
                approveBtn.style.border = '1px solid var(--primary-cyan)';
                approveBtn.style.borderRadius = '4px';
                approveBtn.style.color = 'var(--primary-cyan)';
                approveBtn.style.cursor = 'pointer';
                approveBtn.style.fontFamily = 'var(--font-mono)';
                approveBtn.textContent = 'APPROVE';
                
                approveBtn.addEventListener('click', async () => {
                    approveBtn.disabled = true;
                    approveBtn.textContent = 'SAVING...';
                    try {
                        const res = await fetchWithAuth(`${BACKEND_URL}/api/apps/approve`, {
                            method: 'POST',
                            headers: { 'Content-Type': 'application/json' },
                            body: JSON.stringify({ name: app.name, exec: app.exec })
                        });
                        if (res.ok) {
                            logToTerminal(`Application approved: ${app.name}`, 'system');
                            loadDiscoveredApps();
                        } else {
                            approveBtn.disabled = false;
                            approveBtn.textContent = 'APPROVE';
                        }
                    } catch (e) {
                        approveBtn.disabled = false;
                        approveBtn.textContent = 'APPROVE';
                    }
                });
                
                row.appendChild(nameSpan);
                row.appendChild(approveBtn);
                container.appendChild(row);
            });
        } else {
            container.innerHTML = '<p class="empty-list-notice" style="color: var(--danger-red);">Failed to fetch application list.</p>';
        }
    } catch (err) {
        console.error('Failed to load apps:', err);
        container.innerHTML = '<p class="empty-list-notice" style="color: var(--danger-red);">Error loading apps.</p>';
    }
}

const scanAppsBtn = document.getElementById('scan-apps-btn');
if (scanAppsBtn) {
    scanAppsBtn.addEventListener('click', loadDiscoveredApps);
}

openSettingsBtn.addEventListener('click', () => {
    settingsModalEl.classList.remove('hidden');
    loadSettingsToModal();
    loadDiscoveredApps();
});

const closeModal = () => {
    settingsModalEl.classList.add('hidden');
    saveStatusEl.className = 'save-status';
    saveStatusEl.textContent = '';
};

[closeSettingsBtn, cancelSettingsBtn, settingsModalEl].forEach(el => {
    if (!el) return;
    if (el === settingsModalEl) {
        el.addEventListener('click', (e) => {
            if (e.target === settingsModalEl) closeModal();
        });
    } else {
        el.addEventListener('click', closeModal);
    }
});

bannerSettingsBtn.addEventListener('click', () => {
    settingsModalEl.classList.remove('hidden');
    loadSettingsToModal();
    loadDiscoveredApps();
});

saveSettingsBtn.addEventListener('click', async () => {
    // Save voice profiles to localStorage
    localStorage.setItem('karen_voice_uri', selectedVoiceURI);
    localStorage.setItem('karen_voice_rate', selectedRate);
    localStorage.setItem('karen_voice_pitch', selectedPitch);
    localStorage.setItem('jarvis_voice_uri', selectedVoiceURI);
    localStorage.setItem('jarvis_voice_rate', selectedRate);
    localStorage.setItem('jarvis_voice_pitch', selectedPitch);
    
    const providerRadio = document.querySelector('input[name="ai-provider-select"]:checked');
    const geminiInput = document.getElementById('gemini-api-key-input');
    const elKeyInput = document.getElementById('elevenlabs-api-key-input');
    const elVoiceInput = document.getElementById('elevenlabs-voice-id-input');
    const elModelSelect = document.getElementById('elevenlabs-model-select');
    
    const key = geminiInput ? geminiInput.value.trim() : '';
    const elKey = elKeyInput ? elKeyInput.value.trim() : '';
    const elVoice = elVoiceInput ? elVoiceInput.value.trim() : '';
    const elModel = elModelSelect ? elModelSelect.value.trim() : '';
    
    saveStatusEl.className = 'save-status';
    saveStatusEl.textContent = 'Saving configuration...';
    
    const payload = {};
    if (providerRadio) payload.ai_provider = providerRadio.value;
    if (key) payload.gemini_api_key = key;
    if (elKey) payload.elevenlabs_api_key = elKey;
    if (elVoice) payload.elevenlabs_voice_id = elVoice;
    if (elModel) payload.elevenlabs_model_id = elModel;
    
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/settings`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        
        if (response.ok) {
            saveStatusEl.className = 'save-status success';
            saveStatusEl.textContent = 'Configuration saved.';
            logToTerminal('Configuration updated: AI provider and voice parameters stored.');
            setTimeout(() => {
                closeModal();
                checkSystemHealth();
            }, 600);
        } else {
            throw new Error('Save operation rejected by backend.');
        }
    } catch(err) {
        saveStatusEl.className = 'save-status error';
        saveStatusEl.textContent = err.message;
    }
});

// 9. Quick Actions Callbacks (Interfacing with fast direct endpoints)
async function sendDirectControl(endpoint, payload) {
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/control/${endpoint}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });
        const data = await response.json();
        
        if (data.success) {
            logToTerminal(`Direct control executed: ${endpoint} -> ${JSON.stringify(payload)}`);
            if (data.current) {
                // Update specific metrics immediately
                if (endpoint === 'volume') {
                    animateSliderToValue(volumeSlider, data.current.volume, volumeValSlider);
                    isMuted = data.current.muted;
                    updateMuteButtonUI();
                } else if (endpoint === 'brightness') {
                    animateSliderToValue(brightnessSlider, data.current.brightness, brightnessValSlider);
                }
            }
        } else {
            logToTerminal(`Control command rejected: ${data.error}`, 'cmd-error');
        }
    } catch (err) {
        logToTerminal(`Control connection failed: ${err.message}`, 'cmd-error');
    }
}

// Sliders event listeners
volumeSlider.addEventListener('input', (e) => {
    volumeValSlider.textContent = `${e.target.value}%`;
    updateSliderTrack(e.target);
});
volumeSlider.addEventListener('change', (e) => sendDirectControl('volume', { action: e.target.value }));
volMuteBtn.addEventListener('click', () => sendDirectControl('volume', { action: 'toggle' }));

brightnessSlider.addEventListener('input', (e) => {
    brightnessValSlider.textContent = `${e.target.value}%`;
    updateSliderTrack(e.target);
});
brightnessSlider.addEventListener('change', (e) => sendDirectControl('brightness', { action: e.target.value }));

// 9. Quick Actions & Control Center Handlers
async function toggleWiFi() {
    logToTerminal('Toggling Wi-Fi interface...');
    await sendDirectControl('wifi', { action: 'toggle' });
}

async function toggleBluetooth() {
    logToTerminal('Toggling Bluetooth interface...');
    await sendDirectControl('bluetooth', { action: 'toggle' });
}

async function toggleDND() {
    logToTerminal('Toggling Do Not Disturb mode...');
    await sendDirectControl('dnd', { action: 'toggle' });
}

async function takeScreenshot() {
    logToTerminal('Capturing screen screenshot...');
    await sendDirectControl('screenshot', {});
}

async function showTopProcesses() {
    logToTerminal('Querying system core for top processes...');
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/control/processes`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' }
        });
        const data = await response.json();
        if (data.success) {
            logToTerminal(data.output, 'cmd-output');
        } else {
            logToTerminal(`Failed to retrieve processes: ${data.error}`, 'cmd-error');
        }
    } catch (err) {
        logToTerminal(`Connection failed: ${err.message}`, 'cmd-error');
    }
}

async function launchApp(appName) {
    logToTerminal(`Launching application: '${appName}'...`);
    await sendDirectControl('app', { app: appName });
}

async function mediaPrev() {
    logToTerminal('Media: Previous track');
    await sendDirectControl('media', { action: 'previous' });
}

async function mediaPlayPause() {
    logToTerminal('Media: Toggling playback');
    await sendDirectControl('media', { action: 'play-pause' });
}

async function mediaNext() {
    logToTerminal('Media: Next track');
    await sendDirectControl('media', { action: 'next' });
}

async function lockScreen() {
    if (confirm("Sir, are you sure you want to lock the session?")) {
        logToTerminal('Initiating screen lock...');
        await sendDirectControl('lock', {});
    }
}

async function suspendSystem() {
    if (confirm("Sir, are you sure you want to suspend the system?")) {
        logToTerminal('Initiating system suspend...');
        await sendDirectControl('suspend', {});
    }
}

function clearTranscript() {
    const stream = document.getElementById('transcript-stream');
    if (stream) {
        stream.innerHTML = `
            <div class="speech-bubble karen-bubble jarvis-bubble">
                <span class="speaker-tag">KAREN &middot; READY</span>
                <p>Dialogue stream cleared. Standing by for new instructions, sir.</p>
            </div>
        `;
        logToTerminal('Dialogue stream cleared.');
    }
}

function clearTerminal() {
    const logs = document.getElementById('terminal-logs');
    if (logs) {
        logs.innerHTML = '<div class="log-entry log-system"><span class="log-ts">[00:00:00]</span> <span class="log-tag tag-sys">[SYS]</span> Activity log cleared.</div>';
    }
}

// Global functions triggered from HTML buttons
window.toggleWiFi = toggleWiFi;
window.toggleWifi = toggleWiFi;
window.toggleBluetooth = toggleBluetooth;
window.toggleDND = toggleDND;
window.toggleDnd = toggleDND;
window.takeScreenshot = takeScreenshot;
window.triggerScreenshot = takeScreenshot;
window.showTopProcesses = showTopProcesses;
window.triggerTopProcesses = showTopProcesses;
window.launchApp = launchApp;
window.sendQuickApp = launchApp;
window.mediaPrev = mediaPrev;
window.mediaPlayPause = mediaPlayPause;
window.mediaNext = mediaNext;
window.sendMediaAction = (action) => sendDirectControl('media', { action });
window.lockScreen = lockScreen;
window.triggerSystemLock = lockScreen;
window.suspendSystem = suspendSystem;
window.triggerSystemSuspend = suspendSystem;
window.undoLastAction = undoLastAction;
window.clearTranscript = clearTranscript;
window.clearTerminal = clearTerminal;

// Attach explicit click event listeners to visible UI buttons
const bindClick = (id, fn) => {
    const el = document.getElementById(id);
    if (el) el.addEventListener('click', fn);
};

bindClick('btn-undo', undoLastAction);
bindClick('clear-transcript-btn', clearTranscript);
bindClick('clear-term-btn', clearTerminal);

document.querySelectorAll('[data-command]').forEach(button => {
    button.addEventListener('click', () => handleUserQuery(button.dataset.command));
});

function initMatrixBg() {
    const canvas = document.getElementById('matrix-bg');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    
    let width = canvas.width = window.innerWidth;
    let height = canvas.height = window.innerHeight;
    
    window.addEventListener('resize', () => {
        width = canvas.width = window.innerWidth;
        height = canvas.height = window.innerHeight;
    });
    
    const alphabet = "0101010101ABCDEF";
    const fontSize = 14;
    const columns = Math.floor(width / fontSize);
    
    const rainDrops = [];
    for (let x = 0; x < columns; x++) {
        rainDrops[x] = Math.random() * -100;
    }
    
    function draw() {
        ctx.fillStyle = 'rgba(5, 7, 10, 0.06)';
        ctx.fillRect(0, 0, width, height);
        
        ctx.fillStyle = '#00f0ff';
        ctx.font = fontSize + 'px monospace';
        
        for (let i = 0; i < rainDrops.length; i++) {
            const text = alphabet.charAt(Math.floor(Math.random() * alphabet.length));
            ctx.fillText(text, i * fontSize, rainDrops[i] * fontSize);
            
            if (rainDrops[i] * fontSize > height && Math.random() > 0.975) {
                rainDrops[i] = 0;
            }
            rainDrops[i]++;
        }
    }
    setInterval(draw, 33);
}

function initTabs() {
    const tabs = document.querySelectorAll('.hud-tab');
    tabs.forEach(tab => {
        tab.addEventListener('click', () => {
            tabs.forEach(t => t.classList.remove('active'));
            tab.classList.add('active');
            
            const target = tab.dataset.tab;
            const leftPanel = document.querySelector('.system-stats-panel');
            const centerPanel = document.querySelector('.center-panel');
            const rightPanel = document.querySelector('.control-center-panel');
            const logPanel = document.querySelector('.terminal-panel');
            const grid = document.querySelector('.dashboard-grid');
            
            // Reset default styles
            grid.style.display = '';
            grid.style.gridTemplateColumns = '';
            leftPanel.style.display = '';
            centerPanel.style.display = '';
            rightPanel.style.display = '';
            logPanel.style.display = '';
            logPanel.style.maxHeight = '';
            logPanel.style.height = '';
            
            if (target === 'dashboard') {
                // Keep default 3-column + log layout
            } else if (target === 'diagnostics') {
                grid.style.gridTemplateColumns = '1fr';
                centerPanel.style.display = 'none';
                rightPanel.style.display = 'none';
                logPanel.style.display = 'none';
            } else if (target === 'controls') {
                grid.style.gridTemplateColumns = '1fr';
                leftPanel.style.display = 'none';
                centerPanel.style.display = 'none';
                logPanel.style.display = 'none';
            } else if (target === 'logs') {
                grid.style.display = 'none';
                leftPanel.style.display = 'none';
                centerPanel.style.display = 'none';
                rightPanel.style.display = 'none';
                logPanel.style.maxHeight = 'none';
                logPanel.style.height = 'calc(100vh - 120px)';
            }
        });
    });
}

// Initial system check
updateSliderTrack(volumeSlider);
updateSliderTrack(brightnessSlider);
checkSystemHealth();
connectWebSocket();
initMatrixBg();
initTabs();
logToTerminal('KAREN Core Environment initialized.', 'tag-sys');

// ==========================================
// BROWSER AUTOMATION AGENT COMPONENT
// ==========================================
const byId = (id) => document.getElementById(id);
const browserModalEl = byId('browser-agent-modal');
const browserGateBox = byId('browser-confirm-gate');
const browserLogsBox = byId('browser-action-logs');

async function fetchBrowserStatus() {
    const response = await fetchWithAuth(`${BACKEND_URL}/api/browser/status`);
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    return response.json();
}

async function updateBrowserUI(status) {
    if (!status) return;

    let full = status;
    try {
        full = await fetchBrowserStatus();
    } catch (err) {
        console.warn('Browser status refresh failed:', err);
    }

    if (full.is_active) {
        browserModalEl.classList.remove('hidden');
    } else {
        // Stay open long enough to read the outcome
        setTimeout(() => {
            fetchBrowserStatus()
                .then(s => { if (!s.is_active) browserModalEl.classList.add('hidden'); })
                .catch(() => {});
        }, 8000);
    }

    const maxSteps = full.max_steps || 25;
    const tokens = (full.prompt_tokens || 0) + (full.candidate_tokens || 0);
    byId('browser-current-goal').textContent = full.goal || 'None';
    byId('browser-step-badge').textContent = `Step ${full.current_step || 0}/${maxSteps}`;
    byId('browser-cost-badge').textContent = `$${Number(full.estimated_cost_usd || 0).toFixed(4)}`;
    byId('browser-tokens-badge').textContent = tokens.toLocaleString();
    byId('browser-calls-badge').textContent = String(full.api_calls || 0);
    byId('browser-status-url').textContent = full.url || 'about:blank';
    byId('browser-action-status').textContent = full.pending_action ? 'WAITING' : (full.is_active ? 'RUNNING' : 'FINISHED');
    byId('browser-status-text').textContent = full.error || (full.is_active ? 'Working...' : 'Task ended.');

    byId('browser-screenshot-img').src = full.screenshot
        ? `data:image/png;base64,${full.screenshot}`
        : 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';

    if (full.history) {
        browserLogsBox.replaceChildren(...full.history.map(item => {
            const entry = document.createElement('div');
            entry.className = 'action-log-entry';
            const action = String(item.action);
            const tag = document.createElement('strong');
            if (action === 'done') tag.style.color = '#00f0ff';
            else if (action === 'fail') tag.style.color = '#ff5577';
            else if (action.startsWith('gate_waiting')) tag.style.color = '#ffaa00';
            else if (action === 'gate_approved') tag.style.color = '#00ffaa';
            tag.textContent = `[Step ${item.step}] ${action.toUpperCase()}: `;
            entry.append(tag, String(item.explanation || ''));
            return entry;
        }));
        browserLogsBox.scrollTop = browserLogsBox.scrollHeight;
    }

    const pending = full.pending_action;
    browserGateBox.classList.toggle('hidden', !pending);
    if (pending) {
        // Show exactly what will run, not only the model's description of it
        const detail = pending.parameter ? ` "${pending.parameter}"` : '';
        const element = (full.last_elements || []).find(el => el.id === pending.target_id);
        const target = element ? ` on <${element.tag}> "${element.label}"` : '';
        byId('browser-confirm-action-text').textContent = `${pending.action_type}${detail}${target}`;
        byId('browser-confirm-explanation').textContent = pending.explanation || '';
    }
}

async function postBrowser(path, body) {
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/browser/${path}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: body ? JSON.stringify(body) : undefined
        });
        const result = await response.json();
        if (!result.success) logToTerminal(`Browser agent: ${result.error || 'request failed.'}`, 'cmd-error');
        return result.success;
    } catch (err) {
        logToTerminal(`Browser agent network error: ${err.message}`, 'cmd-error');
        return false;
    }
}

async function sendConfirmResponse(approved) {
    if (await postBrowser('confirm', { confirm: approved })) {
        browserGateBox.classList.add('hidden');
        logToTerminal(`KAREN Safety Gate: ${approved ? 'APPROVED' : 'ABORTED'}.`);
    }
}

byId('browser-gate-approve-btn').addEventListener('click', () => sendConfirmResponse(true));
byId('browser-gate-abort-btn').addEventListener('click', () => sendConfirmResponse(false));
byId('close-browser-agent-btn').addEventListener('click', () => browserModalEl.classList.add('hidden'));
byId('browser-abort-btn').addEventListener('click', async () => {
    if (await postBrowser('stop')) {
        logToTerminal('Browser agent automation session terminated.');
        browserModalEl.classList.add('hidden');
    }
});

// Restore the panel if the page is reloaded mid-task
fetchBrowserStatus().then(s => { if (s.is_active) updateBrowserUI(s); }).catch(() => {});
