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
const userSpeechBubble = document.getElementById('user-speech');
const userSpeechText = document.getElementById('user-speech-text');
const jarvisSpeechBubble = document.getElementById('jarvis-speech');
const jarvisSpeechText = document.getElementById('jarvis-speech-text');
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

// 2. SVG Ring Offset Calculator
function setRingProgress(ring, percent) {
    const radius = ring.r.baseVal.value;
    const circumference = radius * 2 * Math.PI;
    ring.style.strokeDasharray = `${circumference} ${circumference}`;
    
    // Reverse direction representation
    const offset = circumference - (percent / 100) * circumference;
    ring.style.strokeDashoffset = offset;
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
    cpuValue.textContent = `${Math.round(stats.cpu_pct)}%`;
    cpuDetails.textContent = `${stats.cpu_cores} Cores`;
    
    // Memory
    setRingProgress(memRing, stats.mem_pct);
    memValue.textContent = `${Math.round(stats.mem_pct)}%`;
    memDetails.textContent = `${stats.mem_used} / ${stats.mem_total}`;
    
    // Storage
    setRingProgress(diskRing, stats.disk_pct);
    diskValue.textContent = `${Math.round(stats.disk_pct)}%`;
    diskDetails.textContent = `${stats.disk_used} / ${stats.disk_total}`;
    
    // Temp
    tempValue.textContent = stats.temperature;
    if (stats.temperature !== 'N/A') {
        const tVal = parseFloat(stats.temperature);
        if (tVal > 75) {
            tempValue.style.color = 'var(--accent-red)';
            tempDetails.textContent = 'CRITICAL TEMP';
            tempDetails.style.color = 'var(--accent-red)';
        } else if (tVal > 60) {
            tempValue.style.color = 'var(--accent-orange)';
            tempDetails.textContent = 'HIGH TEMP';
            tempDetails.style.color = 'var(--accent-orange)';
        } else {
            tempValue.style.color = 'var(--text-main)';
            tempDetails.textContent = 'STABLE';
            tempDetails.style.color = 'var(--accent-green)';
        }
    } else {
        tempDetails.textContent = 'NO SENSOR';
    }
    
    // Meta / Labels
    systemUptime.textContent = stats.uptime;
    volLevelLbl.textContent = stats.muted ? 'MUTED' : `${stats.volume}%`;
    brtLevelLbl.textContent = `${stats.brightness}%`;
    
    // Phase 2 Diagnostics
    if (batteryLbl) batteryLbl.textContent = `${stats.battery_pct}% (${stats.battery_status})`;
    if (wifiLbl) wifiLbl.textContent = stats.wifi_status === 'enabled' ? `Connected: ${stats.wifi_ssid}` : 'Disabled';
    if (bluetoothLbl) bluetoothLbl.textContent = stats.bluetooth_status;
    if (dndLbl) dndLbl.textContent = stats.dnd_active ? 'Active' : 'Inactive';
    
    // Sliders (only update if user is not active dragging)
    if (document.activeElement !== volumeSlider) {
        volumeSlider.value = stats.volume;
        volumeValSlider.textContent = `${stats.volume}%`;
        isMuted = stats.muted;
        updateMuteButtonUI();
    }
    if (document.activeElement !== brightnessSlider) {
        brightnessSlider.value = stats.brightness;
        brightnessValSlider.textContent = `${stats.brightness}%`;
    }
}

function updateMuteButtonUI() {
    if (isMuted) {
        volMuteIcon.className = 'fa-solid fa-volume-xmark';
        volMuteBtn.style.color = 'var(--accent-red)';
        volMuteBtn.style.borderColor = 'rgba(255, 0, 85, 0.4)';
    } else {
        volMuteIcon.className = 'fa-solid fa-volume-high';
        volMuteBtn.style.color = 'var(--accent-cyan)';
        volMuteBtn.style.borderColor = 'rgba(0, 210, 255, 0.2)';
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
        } else {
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
    
    // Display in chat UI
    userSpeechText.textContent = queryText;
    userSpeechBubble.classList.remove('hidden');
    
    // Display loader style on Jarvis bubble
    jarvisSpeechText.textContent = 'Processing request...';
    logToTerminal(queryText, 'cmd-input');
    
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
        
        // Update Jarvis Response Bubble
        jarvisSpeechText.textContent = data.response;
        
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
        jarvisSpeechText.textContent = 'Apologies, sir. I experienced an interrupt while transmitting your request.';
        logToTerminal(err.message, 'cmd-error');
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

openSettingsBtn.addEventListener('click', () => {
    settingsModalEl.classList.remove('hidden');
    apiKeyInputEl.value = '';
    elKeyInputEl.value = '';
    loadSettingsToModal();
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
                    volumeValSlider.textContent = `${data.current.volume}%`;
                    volumeSlider.value = data.current.volume;
                    isMuted = data.current.muted;
                    updateMuteButtonUI();
                } else if (endpoint === 'brightness') {
                    brtLevelLbl.textContent = `${data.current.brightness}%`;
                    brightnessValSlider.textContent = `${data.current.brightness}%`;
                    brightnessSlider.value = data.current.brightness;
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
});
volumeSlider.addEventListener('change', (e) => {
    sendDirectControl('volume', { action: e.target.value });
});

volMuteBtn.addEventListener('click', () => {
    sendDirectControl('volume', { action: 'toggle' });
});

brightnessSlider.addEventListener('input', (e) => {
    brightnessValSlider.textContent = `${e.target.value}%`;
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

// Initial system check
checkApiKeyConfig();
connectWebSocket();
logToTerminal('J.A.R.V.I.S. Online. Voice channels ready.');
logToTerminal('Click Core or Hold [SPACEBAR] to initiate voice interface.');
