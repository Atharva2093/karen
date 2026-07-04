// DOM Elements
const clockEl = document.getElementById('clock');
const wsStatusEl = document.getElementById('ws-status');
const voiceIndicatorEl = document.getElementById('voice-indicator');
const apiKeyBannerEl = document.getElementById('api-key-banner');
const bannerSettingsBtn = document.getElementById('banner-settings-btn');
const openSettingsBtn = document.getElementById('open-settings-btn');
const closeSettingsBtn = document.getElementById('close-settings-btn');
const cancelSettingsBtn = document.getElementById('cancel-settings-btn');
const saveSettingsBtn = document.getElementById('save-settings-btn');
const settingsModalEl = document.getElementById('settings-modal');
const apiKeyInputEl = document.getElementById('api-key-input');
const togglePwdBtn = document.getElementById('toggle-pwd-btn');
const elKeyInputEl = document.getElementById('el-key-input');
const elVoiceInputEl = document.getElementById('el-voice-input');
const elModelInputEl = document.getElementById('el-model-input');
const toggleElPwdBtn = document.getElementById('toggle-el-pwd-btn');
const saveStatusEl = document.getElementById('save-status');

// Diagnostics Elements
const cpuRing = document.getElementById('cpu-ring');
const cpuValue = document.getElementById('cpu-value');
const cpuDetails = document.getElementById('cpu-details');
const memRing = document.getElementById('mem-ring');
const memValue = document.getElementById('mem-value');
const memDetails = document.getElementById('mem-details');
const diskRing = document.getElementById('disk-ring');
const diskValue = document.getElementById('disk-value');
const diskDetails = document.getElementById('disk-details');
const tempValue = document.getElementById('temp-value');
const tempDetails = document.getElementById('temp-details');
const systemUptime = document.getElementById('system-uptime');
const volLevelLbl = document.getElementById('vol-level-lbl');
const brtLevelLbl = document.getElementById('brt-level-lbl');
const batteryLbl = document.getElementById('battery-lbl');
const wifiLbl = document.getElementById('wifi-lbl');
const bluetoothLbl = document.getElementById('bluetooth-lbl');
const dndLbl = document.getElementById('dnd-lbl');

// Arc Reactor and Chat
const arcReactorBtn = document.getElementById('arc-reactor-btn');
const chatForm = document.getElementById('chat-form');
const chatInput = document.getElementById('chat-input');
// Chat elements are dynamically appended using appendTranscript()
const terminalConsole = document.getElementById('terminal-console');
const clearTermBtn = document.getElementById('clear-term-btn');

// Sliders
const volumeSlider = document.getElementById('volume-slider');
const volumeValSlider = document.getElementById('volume-val-slider');
const volMuteBtn = document.getElementById('vol-mute-btn');
const volMuteIcon = document.getElementById('vol-mute-icon');
const brightnessSlider = document.getElementById('brightness-slider');
const brightnessValSlider = document.getElementById('brightness-val-slider');

// Sound Effects
const soundPing = document.getElementById('sound-ping');
const soundSuccess = document.getElementById('sound-success');

// Voice Control Elements
const voiceSelect = document.getElementById('voice-select');
const voiceRate = document.getElementById('voice-rate');
const rateLbl = document.getElementById('rate-lbl');
const voicePitch = document.getElementById('voice-pitch');
const pitchLbl = document.getElementById('pitch-lbl');
const testVoiceBtn = document.getElementById('test-voice-btn');

// System state trackers
let isMuted = false;
let ws = null;
let recognition = null;
let speechSynth = window.speechSynthesis;
let jarvisVoice = null;
let isListening = false;
let isSpeaking = false;
let activeElevenLabsAudio = null;
let selectedVoiceURI = localStorage.getItem('jarvis_voice_uri') || '';
let selectedRate = parseFloat(localStorage.getItem('jarvis_voice_rate')) || 1.05;
let selectedPitch = parseFloat(localStorage.getItem('jarvis_voice_pitch')) || 0.95;
const BACKEND_URL = window.location.origin;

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

// 2. SVG Ring Offset/Tick Progress Calculator
function setRingProgress(ring, percent) {
    if (!ring) return;
    if (ring.r && ring.r.baseVal) {
        const radius = ring.r.baseVal.value;
        const circumference = radius * 2 * Math.PI;
        ring.style.strokeDasharray = `${circumference} ${circumference}`;
        
        // Reverse direction representation
        const offset = circumference - (percent / 100) * circumference;
        ring.style.strokeDashoffset = offset;
    }
    
    // Set the CSS progress property for the ticks progress bar
    let cardId = '';
    if (ring.id === 'cpu-ring') cardId = 'stat-cpu';
    else if (ring.id === 'mem-ring') cardId = 'stat-mem';
    else if (ring.id === 'disk-ring') cardId = 'stat-disk';
    
    if (cardId) {
        const card = document.getElementById(cardId);
        if (card) {
            card.style.setProperty('--progress', `${percent}%`);
        }
    }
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
    line.className = `speech-bubble ${speaker}-bubble`;
    
    const tag = document.createElement('span');
    tag.className = 'speaker-tag';
    tag.innerHTML = speaker === 'user' ? 'YOU' : 'JARVIS';
    
    const p = document.createElement('p');
    p.className = 'speech-text';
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
    ctx.strokeStyle = '#00ffff';
    ctx.shadowColor = 'rgba(0, 255, 255, 0.4)';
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
    
    if (type === 'cmd-input') {
        line.innerHTML = `<span style="color: var(--text-muted)">[${timestamp}]</span> <span style="color: var(--accent-orange)">$</span> ${message}`;
    } else if (type === 'cmd-output') {
        line.className = 'term-line cmd-output';
        line.textContent = message;
    } else if (type === 'cmd-error') {
        line.className = 'term-line cmd-error';
        line.textContent = `[ERROR] ${message}`;
    } else {
        line.innerHTML = `<span style="color: rgba(0, 210, 255, 0.4)">[${timestamp}]</span> ${message}`;
    }
    
    terminalConsole.appendChild(line);
    terminalConsole.scrollTop = terminalConsole.scrollHeight;
}

clearTermBtn.addEventListener('click', () => {
    terminalConsole.innerHTML = '<div class="term-line system-msg">[SYSTEM] Console log buffer cleared. Awaiting logs.</div>';
});

// Helper to perform authenticated fetch calls using the dynamic auth token
async function fetchWithAuth(url, options = {}) {
    options.headers = options.headers || {};
    options.headers['X-Jarvis-Token'] = window.JARVIS_AUTH_TOKEN || '';
    return fetch(url, options);
}

// 4. WebSocket setup for real-time diagnostics
function connectWebSocket() {
    const wsProto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    const wsUrl = `${wsProto}//${window.location.host}/ws/stats?token=${window.JARVIS_AUTH_TOKEN || ''}`;
    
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
    setRingProgress(cpuRing, stats.cpu_pct);
    const oldCpu = parseInt(cpuValue.textContent) || 0;
    const newCpu = Math.round(stats.cpu_pct);
    animateValue(cpuValue, oldCpu, newCpu, 400, "%");
    cpuDetails.textContent = `${stats.cpu_cores} Cores`;
    if (stats.cpu_pct !== undefined) {
        drawSparkline('cpu-sparkline', cpuHistory, stats.cpu_pct);
    }
    
    // Memory
    setRingProgress(memRing, stats.mem_pct);
    const oldMem = parseInt(memValue.textContent) || 0;
    const newMem = Math.round(stats.mem_pct);
    animateValue(memValue, oldMem, newMem, 400, "%");
    memDetails.textContent = `${stats.mem_used} / ${stats.mem_total}`;
    if (stats.mem_pct !== undefined) {
        drawSparkline('mem-sparkline', memHistory, stats.mem_pct);
    }
    
    // Storage
    setRingProgress(diskRing, stats.disk_pct);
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
    
    // Meta / Labels (updates hidden elements so legacy hooks don't break)
    if (systemUptime) systemUptime.textContent = stats.uptime;
    if (volLevelLbl) volLevelLbl.textContent = stats.muted ? 'MUTED' : `${stats.volume}%`;
    if (brtLevelLbl) brtLevelLbl.textContent = `${stats.brightness}%`;
    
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
    
    const miniBatteryVal = document.getElementById('mini-battery-val');
    const miniBatteryStatus = document.getElementById('mini-battery-status');
    if (miniBatteryVal) updateElementTextWithTransition(miniBatteryVal, `${stats.battery_pct || 0}%`);
    if (miniBatteryStatus) updateElementTextWithTransition(miniBatteryStatus, (stats.battery_status || 'UNKNOWN').toUpperCase());
    
    const miniUptimeVal = document.getElementById('mini-uptime-val');
    if (miniUptimeVal) updateElementTextWithTransition(miniUptimeVal, stats.uptime || '0h 0m');
    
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

    // Phase 2 Diagnostics
    if (batteryLbl) batteryLbl.textContent = `${stats.battery_pct}% (${stats.battery_status})`;
    if (wifiLbl) wifiLbl.textContent = isWifiEnabled ? `Connected: ${stats.wifi_ssid}` : 'Disabled';
    if (bluetoothLbl) bluetoothLbl.textContent = stats.bluetooth_status;
    if (dndLbl) dndLbl.textContent = stats.dnd_active ? 'Active' : 'Inactive';
    
    // Update Wi-Fi, Bluetooth, and DND toggle buttons state
    const wifiToggleBtn = document.getElementById('wifi-toggle-btn');
    if (wifiToggleBtn) {
        wifiToggleBtn.querySelector('span').textContent = `WI-FI: ${isWifiEnabled ? 'ON' : 'OFF'}`;
        if (isWifiEnabled) wifiToggleBtn.classList.add('active');
        else wifiToggleBtn.classList.remove('active');
    }
    
    const quickWifiBtn = document.getElementById('quick-wifi-btn');
    if (quickWifiBtn) {
        if (isWifiEnabled) quickWifiBtn.classList.add('active');
        else quickWifiBtn.classList.remove('active');
    }

    const btToggleBtn = document.getElementById('bluetooth-toggle-btn');
    if (btToggleBtn) {
        const isBtOn = stats.bluetooth_status === 'on' || stats.bluetooth_status === 'enabled';
        btToggleBtn.querySelector('span').textContent = `BLUETOOTH: ${isBtOn ? 'ON' : 'OFF'}`;
        if (isBtOn) btToggleBtn.classList.add('active');
        else btToggleBtn.classList.remove('active');
    }

    const dndToggleBtn = document.getElementById('dnd-toggle-btn');
    if (dndToggleBtn) {
        const isDndActive = stats.dnd_active;
        dndToggleBtn.querySelector('span').textContent = `DND: ${isDndActive ? 'ON' : 'OFF'}`;
        if (isDndActive) dndToggleBtn.classList.add('active');
        else dndToggleBtn.classList.remove('active');
    }

    // Update live system info bar footer
    const footerEl = document.getElementById('sys-info-bar');
    if (footerEl) {
        const wifiStatus = stats.wifi_status === 'enabled' ? 'wifi connected' : 'wifi disconnected';
        const btStatus = `bluetooth ${stats.bluetooth_status ? stats.bluetooth_status.toLowerCase() : 'off'}`;
        const batteryStatus = `battery ${batPct}%`;
        footerEl.innerHTML = `os fedora 44 &middot; ${wifiStatus} &middot; jarvis &middot; ${btStatus} &middot; ${batteryStatus}`;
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
        volMuteBtn.style.color = '#666666';
        volMuteBtn.style.borderColor = '#333333';
    } else {
        volMuteIcon.className = 'fa-solid fa-volume-high';
        volMuteBtn.style.color = '#ffffff';
        volMuteBtn.style.borderColor = '#333333';
    }
}

// 5. Speech Synthesis Setup (Jarvis voice)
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
                jarvisVoice = voice;
            } else if (!selectedVoiceURI && defaultVoice && voice.voiceURI === defaultVoice.voiceURI) {
                option.selected = true;
                jarvisVoice = voice;
                selectedVoiceURI = voice.voiceURI;
            }
            voiceSelect.appendChild(option);
        });
        
        if (!jarvisVoice && voices.length > 0) {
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
    jarvisVoice = voices.find(v => v.voiceURI === selectedVoiceURI);
    logToTerminal(`Vocal signature updated: ${jarvisVoice ? jarvisVoice.name : 'Unknown'}`);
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
    speak("Vocal system integration complete. Jarvis speech synthesis calibrated, sir.");
});

async function speak(text) {
    // Cancel any active ElevenLabs audio playback
    if (activeElevenLabsAudio) {
        try {
            activeElevenLabsAudio.pause();
            activeElevenLabsAudio.currentTime = 0;
        } catch (e) {}
        activeElevenLabsAudio = null;
    }
    
    isSpeaking = true;
    setReactorMode('speaking');
    
    // Try ElevenLabs TTS proxy
    try {
        const response = await fetchWithAuth(`${BACKEND_URL}/api/tts`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: text })
        });
        
        if (response.ok) {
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
                console.error('ElevenLabs playback error, falling back:', err);
                fallbackToBrowserSpeech(text);
            };
            
            await audio.play();
            return;
        } else {
            console.warn('ElevenLabs API not configured or failed. Falling back to local browser TTS.');
        }
    } catch (err) {
        console.warn('ElevenLabs request failed. Falling back to browser TTS:', err);
    }
    
    fallbackToBrowserSpeech(text);
}

function fallbackToBrowserSpeech(text, isRetry = false) {
    if (!speechSynth) {
        isSpeaking = false;
        setReactorMode('idle');
        return;
    }
    
    const speakUtterance = () => {
        const utterance = new SpeechSynthesisUtterance(text);
        
        if (isRetry) {
            // Force browser to use system default voice engine
            utterance.voice = null;
            logToTerminal("Retrying vocal synthesis with system default voice...", "cmd-warning");
        } else {
            // Dynamic voice loading fallback if jarvisVoice was not initialized
            if (!jarvisVoice) {
                const voices = speechSynth.getVoices();
                if (voices && voices.length > 0) {
                    jarvisVoice = voices.find(v => v.name.includes('Google UK English Male') && v.lang.startsWith('en')) || 
                                  voices.find(v => v.name.includes('Male') && v.lang.startsWith('en')) ||
                                  voices.find(v => v.lang.startsWith('en')) || 
                                  voices[0];
                }
            }
            if (jarvisVoice) {
                utterance.voice = jarvisVoice;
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
        
        // 1. Voice-based Barge-In Detection (Stop Jarvis if speaking)
        if (isSpeaking && fullTranscript.length > 0) {
            const hasStopWord = fullTranscript.includes('stop') || 
                                fullTranscript.includes('cancel') || 
                                fullTranscript.includes('hush') || 
                                fullTranscript.includes('shut up') || 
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
        
        // 2. Wake Word Detection (Hey Jarvis / Jarvis)
        if (!isActivated && !isSpeaking) {
            const hasWakeWord = fullTranscript.includes('hey jarvis') || 
                                fullTranscript.includes('ok jarvis') || 
                                fullTranscript.includes('okay jarvis') || 
                                fullTranscript.includes('jarvis') ||
                                fullTranscript.includes('hey friday') || 
                                fullTranscript.includes('friday');
                                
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
            const prefixes = [/^\s*hey\s+jarvis\s*,?\s*/i, /^\s*jarvis\s*,?\s*/i, /^\s*hey\s+friday\s*,?\s*/i, /^\s*friday\s*,?\s*/i];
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
        alert('Voice recognition is not supported in this browser. Please use Chrome/Firefox/Edge.');
        return;
    }
    
    if (isSpeaking) {
        stopSpeaking();
        isActivated = true;
        setReactorMode('listening');
        voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
        voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
        try {
            soundPing.play();
        } catch(e){}
        return;
    }
    
    if (!isListening) {
        isContinuousListening = true;
        isActivated = true;
        recognition.start();
        return;
    }
    
    if (isActivated) {
        isActivated = false;
        setReactorMode('idle');
        voiceIndicatorEl.querySelector('span').textContent = 'MIC STANDBY';
        voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone-lines';
    } else {
        isActivated = true;
        setReactorMode('listening');
        voiceIndicatorEl.querySelector('span').textContent = 'MIC LISTENING';
        voiceIndicatorEl.querySelector('i').className = 'fa-solid fa-microphone';
        try {
            soundPing.play();
        } catch(e){}
    }
}

// Reactor visuals controller
function setReactorMode(mode) {
    const reactor = arcReactorBtn;
    reactor.classList.remove('listening', 'speaking');
    
    if (mode === 'listening') {
        reactor.classList.add('listening');
    } else if (mode === 'speaking') {
        reactor.classList.add('speaking');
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

// 7. Backend Interactions
async function checkApiKeyConfig() {
    try {
        const res = await fetchWithAuth(`${BACKEND_URL}/api/settings`);
        const data = await res.json();
        if (data.configured) {
            apiKeyBannerEl.classList.add('hidden');
        } else {
            apiKeyBannerEl.classList.remove('hidden');
            logToTerminal('System Alert: AI semantic controller offline. Configure Gemini API key.', 'cmd-error');
        }
    } catch (err) {
        console.error('API Check Error:', err);
    }
}

async function handleUserQuery(queryText, source = 'text') {
    if (!queryText.trim()) return;
    
    stopSpeaking();
    
    // Update newly added 3-column Center Voice Panel Mini-Widgets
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
    
    // Add temporary loading indicator for Jarvis
    const transcriptBox = document.querySelector('.transcript-box');
    let jarvisPlaceholder = document.createElement('div');
    jarvisPlaceholder.className = 'speech-bubble jarvis-bubble loading-state';
    jarvisPlaceholder.innerHTML = `
        <span class="speaker-tag">jarvis &middot;</span>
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
        transcriptBox.appendChild(jarvisPlaceholder);
        transcriptBox.scrollTop = transcriptBox.scrollHeight;
    }
    
    // Start Matrix shuffle interval for this loading state
    const shuffleInterval = setInterval(() => {
        const chars = jarvisPlaceholder.querySelectorAll('.matrix-char');
        if (chars.length === 0) {
            clearInterval(shuffleInterval);
            return;
        }
        const alphabet = "01ABCDEFGHIJKLMNOPQRSTUVWXYZ@#$%&*";
        chars.forEach(c => {
            c.textContent = alphabet.charAt(Math.floor(Math.random() * alphabet.length));
        });
    }, 60);
    jarvisPlaceholder.dataset.intervalId = shuffleInterval;
    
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
        if (jarvisPlaceholder) {
            if (jarvisPlaceholder.dataset.intervalId) {
                clearInterval(parseInt(jarvisPlaceholder.dataset.intervalId));
            }
            jarvisPlaceholder.remove();
        }
        appendTranscript('jarvis', data.response);
        
        // Update response in mini widget
        if (miniLastCmdResp) {
            const cleanResp = data.response.split(/[.?!]/)[0] || data.response;
            updateElementTextWithTransition(miniLastCmdResp, cleanResp.toUpperCase().trim());
        }
        
        // Speak Response
        speak(data.response);
        
        // Play success audio indicator
        try {
            soundSuccess.play();
        } catch(e){}
        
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
        if (jarvisPlaceholder) {
            if (jarvisPlaceholder.dataset.intervalId) {
                clearInterval(parseInt(jarvisPlaceholder.dataset.intervalId));
            }
            jarvisPlaceholder.remove();
        }
        appendTranscript('jarvis', 'Apologies, sir. I experienced an interrupt while transmitting your request.');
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
        apiKeyInputEl.placeholder = data.configured ? 'Already configured (Click to overwrite)' : 'AIzaSy...';
        elKeyInputEl.placeholder = data.elevenlabs_configured ? 'Already configured (Click to overwrite)' : 'el_...';
        elVoiceInputEl.value = data.elevenlabs_voice_id || '';
        elModelInputEl.value = data.elevenlabs_model_id || '';
    } catch (err) {
        console.error('Failed to load settings:', err);
    }
}

async function loadDiscoveredApps() {
    const container = document.getElementById('discovered-apps-container');
    if (!container) return;
    
    container.innerHTML = '<p style="font-size: 0.75rem; color: var(--text-secondary); text-align: center; padding: 10px 0; font-family: var(--font-mono);">Scanning for applications...</p>';
    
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
                container.innerHTML = '<p style="font-size: 0.75rem; color: var(--accent-cyan); text-align: center; padding: 10px 0; font-family: var(--font-mono);">All discovered applications are approved.</p>';
                return;
            }
            
            container.innerHTML = '';
            unapproved.forEach(app => {
                const row = document.createElement('div');
                row.style.display = 'flex';
                row.style.justifyContent = 'space-between';
                row.style.alignItems = 'center';
                row.style.padding = '6px 0';
                row.style.borderBottom = '1px solid #111';
                
                const nameSpan = document.createElement('span');
                nameSpan.style.fontSize = '0.75rem';
                nameSpan.style.fontFamily = 'var(--font-mono)';
                nameSpan.style.color = '#d8dbde';
                nameSpan.textContent = app.name;
                
                const approveBtn = document.createElement('button');
                approveBtn.className = 'approve-btn';
                approveBtn.style.padding = '3px 8px';
                approveBtn.style.fontSize = '0.65rem';
                approveBtn.style.background = 'rgba(0, 240, 255, 0.08)';
                approveBtn.style.border = '1px solid var(--accent-cyan)';
                approveBtn.style.color = 'var(--accent-cyan)';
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
            container.innerHTML = '<p style="font-size: 0.75rem; color: var(--color-danger); text-align: center; padding: 10px 0; font-family: var(--font-mono);">Failed to fetch application list.</p>';
        }
    } catch (err) {
        console.error('Failed to load apps:', err);
        container.innerHTML = '<p style="font-size: 0.75rem; color: var(--color-danger); text-align: center; padding: 10px 0; font-family: var(--font-mono);">Error loading apps.</p>';
    }
}

openSettingsBtn.addEventListener('click', () => {
    settingsModalEl.classList.remove('hidden');
    apiKeyInputEl.value = '';
    elKeyInputEl.value = '';
    loadSettingsToModal();
    loadDiscoveredApps();
});

const closeModal = () => {
    settingsModalEl.classList.add('hidden');
    saveStatusEl.className = 'save-status';
    saveStatusEl.textContent = '';
};

[closeSettingsBtn, cancelSettingsBtn, settingsModalEl].forEach(el => {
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
    apiKeyInputEl.value = '';
    elKeyInputEl.value = '';
    loadSettingsToModal();
    loadDiscoveredApps();
});

togglePwdBtn.addEventListener('click', () => {
    if (apiKeyInputEl.type === 'password') {
        apiKeyInputEl.type = 'text';
        togglePwdBtn.querySelector('i').className = 'fa-solid fa-eye-slash';
    } else {
        apiKeyInputEl.type = 'password';
        togglePwdBtn.querySelector('i').className = 'fa-solid fa-eye';
    }
});

toggleElPwdBtn.addEventListener('click', () => {
    if (elKeyInputEl.type === 'password') {
        elKeyInputEl.type = 'text';
        toggleElPwdBtn.querySelector('i').className = 'fa-solid fa-eye-slash';
    } else {
        elKeyInputEl.type = 'password';
        toggleElPwdBtn.querySelector('i').className = 'fa-solid fa-eye';
    }
});

saveSettingsBtn.addEventListener('click', async () => {
    // Save voice profiles to localStorage
    localStorage.setItem('jarvis_voice_uri', selectedVoiceURI);
    localStorage.setItem('jarvis_voice_rate', selectedRate);
    localStorage.setItem('jarvis_voice_pitch', selectedPitch);
    
    const key = apiKeyInputEl.value.trim();
    const elKey = elKeyInputEl.value.trim();
    const elVoice = elVoiceInputEl.value.trim();
    const elModel = elModelInputEl.value.trim();
    
    saveStatusEl.className = 'save-status';
    saveStatusEl.textContent = 'Saving configuration...';
    
    const payload = {};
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
            saveStatusEl.textContent = 'Credentials & Vocal signature saved.';
            logToTerminal('Configuration system updated: credentials and vocal parameters stored.');
            setTimeout(() => {
                closeModal();
                checkApiKeyConfig();
            }, 1000);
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
                    volLevelLbl.textContent = data.current.muted ? 'MUTED' : `${data.current.volume}%`;
                    animateSliderToValue(volumeSlider, data.current.volume, volumeValSlider);
                    isMuted = data.current.muted;
                    updateMuteButtonUI();
                } else if (endpoint === 'brightness') {
                    brtLevelLbl.textContent = `${data.current.brightness}%`;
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
volumeSlider.addEventListener('change', (e) => {
    sendDirectControl('volume', { action: e.target.value });
});

volMuteBtn.addEventListener('click', () => {
    sendDirectControl('volume', { action: 'toggle' });
});

brightnessSlider.addEventListener('input', (e) => {
    brightnessValSlider.textContent = `${e.target.value}%`;
    updateSliderTrack(e.target);
});
brightnessSlider.addEventListener('change', (e) => {
    sendDirectControl('brightness', { action: e.target.value });
});

// Global functions triggered from HTML buttons
window.adjustVolume = (val) => {
    sendDirectControl('volume', { action: val });
};

window.adjustBrightness = (val) => {
    sendDirectControl('brightness', { action: val });
};

window.sendQuickApp = (appName) => {
    sendDirectControl('app', { app: appName });
};

window.sendMediaAction = (actionName) => {
    sendDirectControl('media', { action: actionName });
};

window.triggerSystemLock = () => {
    if (confirm("Sir, are you sure you want to lock the session?")) {
        sendDirectControl('lock', {});
    }
};

window.triggerSystemSuspend = () => {
    if (confirm("Sir, are you sure you want to suspend the system?")) {
        sendDirectControl('suspend', {});
    }
};

window.toggleWifi = () => {
    const btn = document.getElementById('wifi-toggle-btn');
    const isCurrentOn = btn && btn.classList.contains('active');
    sendDirectControl('wifi', { action: isCurrentOn ? 'off' : 'on' });
};

window.toggleBluetooth = () => {
    const btn = document.getElementById('bluetooth-toggle-btn');
    const isCurrentOn = btn && btn.classList.contains('active');
    sendDirectControl('bluetooth', { action: isCurrentOn ? 'off' : 'on' });
};

window.toggleDnd = () => {
    const btn = document.getElementById('dnd-toggle-btn');
    const isCurrentOn = btn && btn.classList.contains('active');
    sendDirectControl('dnd', { action: isCurrentOn ? 'off' : 'on' });
};

window.triggerScreenshot = () => {
    sendDirectControl('screenshot', {});
};

window.triggerTopProcesses = async () => {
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
};

window.triggerAppPlaceholder = (appName) => {
    logToTerminal(`Application daemon launcher: '${appName}' client connection is not yet configured.`, 'cmd-error');
};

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
            grid.style.display = 'grid';
            grid.style.gridTemplateColumns = '300px 1fr 430px';
            leftPanel.style.display = 'flex';
            centerPanel.style.display = 'flex';
            rightPanel.style.display = 'flex';
            logPanel.style.display = 'flex';
            logPanel.style.maxHeight = '120px';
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
checkApiKeyConfig();
connectWebSocket();
initMatrixBg();
initTabs();
logToTerminal('J.A.R.V.I.S. Online. Voice channels ready.');
logToTerminal('Click Core or Hold [SPACEBAR] to initiate voice interface.');

// ==========================================
// BROWSER AUTOMATION AGENT COMPONENT
// ==========================================
const browserModalEl = document.getElementById('browser-agent-modal');
const closeBrowserModalBtn = document.getElementById('close-browser-modal-btn');
const browserGoalText = document.getElementById('browser-goal-text');
const browserStepText = document.getElementById('browser-step-text');
const browserScreenshotImg = document.getElementById('browser-screenshot-img');
const browserUrlText = document.getElementById('browser-url-text');
const browserLogsBox = document.getElementById('browser-logs-box');
const browserGateBox = document.getElementById('browser-gate-box');
const browserGateDesc = document.getElementById('browser-gate-desc');
const browserApproveBtn = document.getElementById('browser-approve-btn');
const browserAbortBtn = document.getElementById('browser-abort-btn');
const browserStopBtn = document.getElementById('browser-stop-btn');

async function updateBrowserUI(status) {
    if (!status) return;
    
    try {
        const response = await fetch('/api/browser/status', {
            headers: {
                'X-Jarvis-Token': window.JARVIS_AUTH_TOKEN || ''
            }
        });
        const fullStatus = await response.json();
        
        if (fullStatus.is_active) {
            browserModalEl.classList.remove('hidden');
        } else {
            // Leave open briefly so the user can verify completion, then hide
            setTimeout(() => {
                // Double check it wasn't re-activated
                fetch('/api/browser/status', {
                    headers: { 'X-Jarvis-Token': window.JARVIS_AUTH_TOKEN || '' }
                }).then(r => r.json()).then(s => {
                    if (!s.is_active) {
                        browserModalEl.classList.add('hidden');
                    }
                }).catch(() => {});
            }, 3000);
        }
        
        browserGoalText.textContent = fullStatus.goal || 'None';
        browserStepText.textContent = fullStatus.current_step || '0';
        browserUrlText.textContent = `URL: ${fullStatus.url || '-'}`;
        
        if (fullStatus.screenshot) {
            browserScreenshotImg.src = `data:image/png;base64,${fullStatus.screenshot}`;
        } else {
            browserScreenshotImg.src = 'data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7';
        }
        
        if (fullStatus.history) {
            browserLogsBox.innerHTML = fullStatus.history.map(item => {
                let color = 'var(--text-silver)';
                if (item.action === 'done') color = '#00f0ff';
                if (item.action === 'fail') color = '#ff5577';
                if (item.action === 'gate_hold') color = '#ffaa00';
                return `<div style="margin-bottom: 8px;">
                    <span style="color: ${color}; font-weight: bold;">[Step ${item.step}] ${item.action.toUpperCase()}</span>: 
                    <span>${item.explanation}</span>
                </div>`;
            }).join('');
            browserLogsBox.scrollTop = browserLogsBox.scrollHeight;
        }
        
        if (fullStatus.pending_action) {
            browserGateBox.classList.remove('hidden');
            browserGateDesc.innerHTML = `
                <div><strong>Action:</strong> ${fullStatus.pending_action.action}</div>
                <div style="margin-top: 4px;"><strong>Explanation:</strong> ${fullStatus.pending_action.explanation}</div>
            `;
        } else {
            browserGateBox.classList.add('hidden');
        }
    } catch (err) {
        console.error('Error updating browser UI:', err);
    }
}

// Wire events
if (closeBrowserModalBtn) {
    closeBrowserModalBtn.onclick = () => {
        browserModalEl.classList.add('hidden');
    };
}

async function sendConfirmResponse(confirmValue) {
    try {
        const response = await fetch('/api/browser/confirm', {
            method: 'POST',
            headers: {
                'X-Jarvis-Token': window.JARVIS_AUTH_TOKEN || '',
                'Content-Type': 'application/json'
            },
            body: JSON.stringify({ confirm: confirmValue })
        });
        const result = await response.json();
        if (result.success) {
            logToTerminal(`Jarvis Safety Gate: Authorization sent (${confirmValue ? 'APPROVED' : 'ABORTED'}).`);
            browserGateBox.classList.add('hidden');
        } else {
            logToTerminal(`Jarvis Safety Gate Error: ${result.error || 'Failed to submit.'}`, 'cmd-error');
        }
    } catch (err) {
        logToTerminal(`Network error submitting Safety Gate authorization.`, 'cmd-error');
    }
}

if (browserApproveBtn) {
    browserApproveBtn.onclick = () => sendConfirmResponse(true);
}
if (browserAbortBtn) {
    browserAbortBtn.onclick = () => sendConfirmResponse(false);
}

if (browserStopBtn) {
    browserStopBtn.onclick = async () => {
        try {
            const response = await fetch('/api/browser/stop', {
                method: 'POST',
                headers: {
                    'X-Jarvis-Token': window.JARVIS_AUTH_TOKEN || ''
                }
            });
            const result = await response.json();
            if (result.success) {
                logToTerminal('Browser agent automation session terminated.');
                browserModalEl.classList.add('hidden');
            }
        } catch (err) {
            console.error('Error stopping browser task:', err);
        }
    };
}
