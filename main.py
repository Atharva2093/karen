import os
import json
import asyncio
import secrets
import datetime
import time
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Header, Depends, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from typing import List, Optional

from system_control import SystemController, run_command
from ai_agent import query_jarvis

app = FastAPI(title="Jarvis System Controller Backend")

# SECURE CONFIGURATION:
# No CORS middleware is added to prevent external origins from querying the local system APIs.
# FastAPI binds exclusively to 127.0.0.1 (localhost) for security.

CONFIG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")

def ensure_config_permissions():
    """Ensure config.json has secure owner-only permissions (chmod 600)."""
    if os.path.exists(CONFIG_PATH):
        try:
            os.chmod(CONFIG_PATH, 0o600)
        except Exception:
            pass

def get_or_create_auth_token() -> str:
    """Generate or retrieve a local auth token from config.json."""
    config = {}
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                config = json.load(f)
        except Exception:
            pass
            
    if "auth_token" not in config or not config["auth_token"]:
        config["auth_token"] = secrets.token_hex(16)
        with open(CONFIG_PATH, "w") as f:
            json.dump(config, f, indent=2)
            
    ensure_config_permissions()
    return config["auth_token"]

def load_config() -> dict:
    """Load config.json securely."""
    ensure_config_permissions()
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r") as f:
                return json.load(f)
        except Exception:
            pass
    return {}

def save_config(config_data: dict):
    """Save config.json securely."""
    config = load_config()
    config.update(config_data)
    with open(CONFIG_PATH, "w") as f:
        json.dump(config, f, indent=2)
    ensure_config_permissions()

def load_stored_api_key() -> str:
    """Load API Key from config.json or environment."""
    config = load_config()
    return config.get("gemini_api_key", os.environ.get("GEMINI_API_KEY", ""))

def save_stored_api_key(api_key: str):
    """Save API Key to config.json."""
    save_config({"gemini_api_key": api_key})

def write_audit_log(action: str, status: str, source: str, details: str = ""):
    """Write an entry to jarvis.log audit trail."""
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] [Source: {source}] Action: {action} | Status: {status} | Details: {details}\n"
    try:
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis.log")
        with open(log_path, "a") as f:
            f.write(log_entry)
        try:
            os.chmod(log_path, 0o600)
        except Exception:
            pass
    except Exception as e:
        print(f"Error writing to audit log: {str(e)}")

# Global state for active UI connections (for voice triggers)
active_connections = set()

# Short conversation memory (keeps last 8 items / 4 exchanges)
conversation_history = []

def parse_fast_path(query: str) -> Optional[dict]:
    """Parse common local commands to bypass LLM and save latency/quota."""
    q = query.lower().strip().rstrip('.?!')
    
    # Volume Control
    if q in ("volume up", "louder", "increase volume"):
        return {"volume_change": "+10%", "response": "Increasing volume, sir."}
    if q in ("volume down", "softer", "decrease volume", "reduce volume"):
        return {"volume_change": "-10%", "response": "Reducing volume, sir."}
    if q in ("mute", "silence"):
        return {"volume_change": "mute", "response": "Muting system audio, sir."}
    if q == "unmute":
        return {"volume_change": "unmute", "response": "Restoring system audio, sir."}
    vol_match = re.match(r"^set volume to (\d+)%?$", q)
    if vol_match:
        vol = vol_match.group(1)
        return {"volume_change": f"{vol}%", "response": f"Setting volume to {vol} percent, sir."}
        
    # Brightness Control
    if q in ("brightness up", "brighter", "increase brightness"):
        return {"brightness_change": "+10%", "response": "Increasing screen brightness, sir."}
    if q in ("brightness down", "dimmer", "decrease brightness", "dim screen"):
        return {"brightness_change": "-10%", "response": "Dimming screen, sir."}
    brt_match = re.match(r"^set brightness to (\d+)%?$", q)
    if brt_match:
        brt = brt_match.group(1)
        return {"brightness_change": f"{brt}%", "response": f"Setting screen brightness to {brt} percent, sir."}
        
    # Lock / Suspend
    if q in ("lock", "lock screen", "lock system"):
        return {"lock_screen": True, "response": "Sir, are you sure you want to lock the screen?"}
    if q in ("suspend", "sleep", "go to sleep", "suspend system"):
        return {"suspend_system": True, "response": "Sir, are you sure you want to suspend the system? Please confirm."}
        
    # Media Gateway
    if q in ("play", "pause", "play pause", "play-pause"):
        return {"media_action": "play-pause", "response": "Toggling media playback, sir."}
    if q in ("next", "next song", "skip", "skip song"):
        return {"media_action": "next", "response": "Skipping to next track, sir."}
    if q in ("previous", "prev", "go back"):
        return {"media_action": "previous", "response": "Playing previous track, sir."}
    if q == "stop":
        return {"media_action": "stop", "response": "Stopping media playback, sir."}
        
    # Wi-Fi Radio
    if "wifi" in q and ("on" in q or "enable" in q or "start" in q or "activate" in q):
        return {"wifi_status": "on", "response": "Activating Wi-Fi interface, sir."}
    if "wifi" in q and ("off" in q or "disable" in q or "stop" in q or "deactivate" in q):
        return {"wifi_status": "off", "response": "Deactivating Wi-Fi interface, sir."}
        
    # Bluetooth Radio
    if "bluetooth" in q and ("on" in q or "enable" in q or "start" in q or "activate" in q):
        return {"bluetooth_status": "on", "response": "Activating Bluetooth radio, sir."}
    if "bluetooth" in q and ("off" in q or "disable" in q or "stop" in q or "deactivate" in q):
        return {"bluetooth_status": "off", "response": "Deactivating Bluetooth radio, sir."}
        
    # Notifications Do Not Disturb (DND)
    if q in ("dnd on", "turn on dnd", "enable dnd", "go quiet", "do not disturb"):
        return {"dnd_status": "on", "response": "Do Not Disturb protocol active, sir."}
    if q in ("dnd off", "turn off dnd", "disable dnd"):
        return {"dnd_status": "off", "response": "Deactivating Do Not Disturb, sir."}
        
    # Screenshot
    if "screenshot" in q or "capture my screen" in q or "grab screen" in q:
        return {"take_screenshot": True, "response": "Certainly, sir. Taking a screenshot now."}
        
    # Process Check / CPU Usage
    if "cpu" in q and ("process" in q or "eat" in q or "use" in q or "top" in q or "run" in q):
        return {"system_actions": [{"action_type": "get_top_processes"}], "response": "Certainly, sir. I am retrieving the top processes currently utilizing your CPU."}
    if "top processes" in q or "resource consumption" in q or "what is eating my" in q:
        return {"system_actions": [{"action_type": "get_top_processes"}], "response": "Certainly, sir. I am retrieving the top processes currently utilizing your CPU."}
        
    # File search / open
    file_match = re.match(r"^(?:open file|find|search file|search for file)\s+(.+)$", q)
    if file_match:
        filename = file_match.group(1).strip()
        return {"system_actions": [{"action_type": "search_and_open_file", "parameter": filename}], "response": f"Searching for file '{filename}', sir."}
        
    return None

# Global state for pending actions requiring confirmation
# Single-user in-memory status
pending_destructive_action = {
    "action_type": None,  # "suspend" or "lock"
    "timestamp": 0.0
}

# --- AUTH VALIDATION ---

async def verify_auth_token(x_jarvis_token: Optional[str] = Header(None)):
    """Validates the local shared secret sent via request header."""
    expected_token = get_or_create_auth_token()
    if not x_jarvis_token or x_jarvis_token != expected_token:
        write_audit_log("api_auth_failure", "REJECTED", "unknown", "Invalid or missing local X-Jarvis-Token header.")
        raise HTTPException(status_code=403, detail="Forbidden: Invalid or missing local authentication token.")
    return True

# --- SAFE ACTIONS EXECUTER ---

def execute_safe_action(action_type: str, parameter: Optional[str] = None) -> dict:
    """Execute pre-approved, safe system actions without raw shell execution."""
    if action_type == "get_disk_usage":
        res = run_command(["df", "-h"])
        return {
            "success": res["success"],
            "output": res["stdout"],
            "error": res["stderr"]
        }
    elif action_type == "get_system_log":
        log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "jarvis.log")
        if os.path.exists(log_path):
            res = run_command(["tail", "-n", "20", log_path])
            return {
                "success": res["success"],
                "output": res["stdout"],
                "error": res["stderr"]
            }
        else:
            return {"success": True, "output": "No log file exists yet.", "error": ""}
    elif action_type == "get_top_processes":
        res = SystemController.get_top_processes()
        output = ""
        if res.get("success"):
            output = "Top CPU Processes:\n" + "\n".join(res.get("cpu", [])) + "\n\nTop Memory Processes:\n" + "\n".join(res.get("memory", []))
        return {
            "success": res.get("success", False),
            "output": output,
            "error": res.get("error", "")
        }
    elif action_type == "search_and_open_file":
        if not parameter:
            return {"success": False, "output": "Sir, you did not specify a filename to search.", "error": "Missing parameter"}
        results = SystemController.search_files(parameter)
        if len(results) == 0:
            return {
                "success": False,
                "output": f"Sir, I could not find any file matching '{parameter}' in your designated folders.",
                "error": "No file found"
            }
        elif len(results) == 1:
            filepath = results[0]
            res = SystemController.open_file(filepath)
            if res.get("success"):
                dir_name = os.path.basename(os.path.dirname(filepath))
                file_name = os.path.basename(filepath)
                return {
                    "success": True,
                    "output": f"Sir, I found the file '{file_name}' in your {dir_name} folder and have opened it.",
                    "error": ""
                }
            else:
                return {
                    "success": False,
                    "output": f"Sir, I found the file but failed to open it: {res.get('error')}",
                    "error": res.get("error", "")
                }
        else:
            output_lines = [f"Sir, I found multiple matches for '{parameter}'. Which one would you like me to open?"]
            for i, filepath in enumerate(results[:5], 1):
                dir_name = os.path.basename(os.path.dirname(filepath))
                file_name = os.path.basename(filepath)
                output_lines.append(f"{i}. {file_name} (in {dir_name})")
            if len(results) > 5:
                output_lines.append(f"...and {len(results) - 5} more matches.")
            return {
                "success": True,
                "output": "\n".join(output_lines),
                "error": "Multiple matches"
            }
    else:
        return {"success": False, "output": "", "error": f"Unknown system action: {action_type}"}

# --- SCHEMAS ---

class QueryRequest(BaseModel):
    query: str
    source: Optional[str] = "text"  # "voice" or "text"

class SettingsRequest(BaseModel):
    gemini_api_key: Optional[str] = None
    elevenlabs_api_key: Optional[str] = None
    elevenlabs_voice_id: Optional[str] = None
    elevenlabs_model_id: Optional[str] = None

class VolumeControlRequest(BaseModel):
    action: str

class BrightnessControlRequest(BaseModel):
    action: str

class MediaControlRequest(BaseModel):
    action: str

class AppControlRequest(BaseModel):
    app: str

class WifiControlRequest(BaseModel):
    action: str

class BluetoothControlRequest(BaseModel):
    action: str

class DndControlRequest(BaseModel):
    action: str

# --- WEB HUD ROUTER ---

@app.get("/")
async def root():
    """Serve the index page by reading static/hud.html and injecting the auth token dynamically."""
    static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
    hud_path = os.path.join(static_dir, "hud.html")
    
    if os.path.exists(hud_path):
        with open(hud_path, "r") as f:
            content = f.read()
        
        # Inject auth token securely so that it's present in window state
        token = get_or_create_auth_token()
        token_script = f"<script>window.JARVIS_AUTH_TOKEN = '{token}';</script>"
        content = content.replace("</head>", f"{token_script}</head>", 1)
        return HTMLResponse(content=content)
        
    raise HTTPException(status_code=404, detail="hud.html not found inside static directory")

@app.get("/api/settings")
async def get_settings(token_valid: bool = Depends(verify_auth_token)):
    """Get active settings configuration status."""
    config = load_config()
    gemini_key = config.get("gemini_api_key", "")
    el_key = config.get("elevenlabs_api_key", "")
    voice_id = config.get("elevenlabs_voice_id", "")
    model_id = config.get("elevenlabs_model_id", "eleven_turbo_v2_5")
    return {
        "configured": bool(gemini_key),
        "gemini_api_key_masked": gemini_key[:8] + "..." if gemini_key else "",
        "elevenlabs_configured": bool(el_key),
        "elevenlabs_api_key_masked": el_key[:6] + "..." if el_key else "",
        "elevenlabs_voice_id": voice_id,
        "elevenlabs_model_id": model_id
    }

@app.post("/api/settings")
async def update_settings(req: SettingsRequest, token_valid: bool = Depends(verify_auth_token)):
    """Save user settings configuration."""
    config_update = {}
    if req.gemini_api_key is not None:
        config_update["gemini_api_key"] = req.gemini_api_key
    if req.elevenlabs_api_key is not None:
        config_update["elevenlabs_api_key"] = req.elevenlabs_api_key
    if req.elevenlabs_voice_id is not None:
        config_update["elevenlabs_voice_id"] = req.elevenlabs_voice_id
    if req.elevenlabs_model_id is not None:
        config_update["elevenlabs_model_id"] = req.elevenlabs_model_id
        
    save_config(config_update)
    write_audit_log("update_settings", "SUCCESS", "manual")
    return {"success": True, "message": "Settings updated successfully"}

# --- DIRECT CONTROL ENDPOINTS ---

@app.post("/api/control/volume")
async def control_volume(req: VolumeControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.set_volume(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_volume_change ({req.action})", status, "manual", f"Current: {res.get('current')}")
    return res

@app.post("/api/control/brightness")
async def control_brightness(req: BrightnessControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.set_brightness(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_brightness_change ({req.action})", status, "manual", f"Current: {res.get('current')}")
    return res

@app.post("/api/control/media")
async def control_media(req: MediaControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.media_control(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_media_action ({req.action})", status, "manual")
    return res

@app.post("/api/control/app")
async def control_app(req: AppControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.launch_app(req.app)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_app_launch ({req.app})", status, "manual", res.get("action") or res.get("error"))
    return res

@app.post("/api/control/lock")
async def control_lock(token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.lock_screen()
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log("direct_lock_screen", status, "manual")
    return res

@app.post("/api/control/suspend")
async def control_suspend(token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.suspend_system()
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log("direct_suspend_system", status, "manual")
    return res

@app.post("/api/control/wifi")
async def control_wifi(req: WifiControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.set_wifi_status(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_wifi_change ({req.action})", status, "manual", res.get("error"))
    return res

@app.post("/api/control/bluetooth")
async def control_bluetooth(req: BluetoothControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.set_bluetooth_status(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_bluetooth_change ({req.action})", status, "manual", res.get("error"))
    return res

@app.post("/api/control/dnd")
async def control_dnd(req: DndControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.set_dnd_status(req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_dnd_change ({req.action})", status, "manual", res.get("error"))
    return res

@app.post("/api/control/screenshot")
async def control_screenshot(token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.take_screenshot()
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log("direct_take_screenshot", status, "manual", res.get("error"))
    return res

@app.post("/api/control/processes")
async def control_processes(token_valid: bool = Depends(verify_auth_token)):
    res = SystemController.get_top_processes()
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    output = ""
    if res.get("success"):
        output = "Top CPU Processes:\n" + "\n".join(res.get("cpu", [])) + "\n\nTop Memory Processes:\n" + "\n".join(res.get("memory", []))
    write_audit_log("direct_get_top_processes", status, "manual", res.get("error"))
    return {
        "success": res.get("success", False),
        "output": output,
        "error": res.get("error", "")
    }

class TTSRequest(BaseModel):
    text: str

def generate_local_espeak_tts(text: str) -> Response:
    """Generate WAV audio bytes using espeak-ng on the host as a fallback."""
    from system_control import run_command
    import uuid
    temp_filename = f"espeak_temp_{uuid.uuid4().hex}.wav"
    temp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), temp_filename)
    
    try:
        cmd_res = run_command(["espeak-ng", "-w", temp_path, text])
        if cmd_res["success"] and os.path.exists(temp_path):
            with open(temp_path, "rb") as f:
                wav_bytes = f.read()
            try:
                os.remove(temp_path)
            except Exception:
                pass
            write_audit_log(f"local_espeak_tts ({text[:20]}...)", "SUCCESS", "system")
            return Response(content=wav_bytes, media_type="audio/wav")
        else:
            err_detail = cmd_res.get("stderr", "Unknown error")
            write_audit_log("local_espeak_tts", "FAILED", "system", err_detail)
            raise Exception(f"espeak-ng binary failed: {err_detail}")
    except Exception as e:
        if os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except Exception:
                pass
        write_audit_log("local_espeak_tts", "FAILED", "system", str(e))
        raise HTTPException(status_code=500, detail=f"Local TTS failed: {str(e)}")

@app.post("/api/tts")
async def text_to_speech(req: TTSRequest, token_valid: bool = Depends(verify_auth_token)):
    """Convert text to speech using ElevenLabs with automatic local espeak-ng fallback."""
    config = load_config()
    key = config.get("elevenlabs_api_key")
    voice_id = config.get("elevenlabs_voice_id") or "21m0aTcmkkRihFcOCV4N"
    model_id = config.get("elevenlabs_model_id") or "eleven_turbo_v2_5"
    
    if not key:
        return generate_local_espeak_tts(req.text)
        
    url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
    headers = {
        "xi-api-key": key,
        "Content-Type": "application/json",
        "accept": "audio/mpeg"
    }
    payload = {
        "text": req.text,
        "model_id": model_id,
        "voice_settings": {
            "stability": 0.5,
            "similarity_boost": 0.75
        }
    }
    
    try:
        import urllib.request
        import urllib.error
        
        req_payload = json.dumps(payload).encode("utf-8")
        request = urllib.request.Request(url, data=req_payload, headers=headers, method="POST")
        
        with urllib.request.urlopen(request, timeout=10) as response:
            audio_bytes = response.read()
            
        write_audit_log(f"elevenlabs_tts ({req.text[:20]}...)", "SUCCESS", "system")
        return Response(content=audio_bytes, media_type="audio/mpeg")
        
    except Exception as e:
        write_audit_log("elevenlabs_tts", "FAILED", "system", f"Error: {str(e)}. Falling back to local espeak-ng.")
        return generate_local_espeak_tts(req.text)

# --- AI COMMAND ENDPOINT ---

@app.post("/api/command")
async def execute_command(req: QueryRequest, token_valid: bool = Depends(verify_auth_token)):
    """Process user command via Gemini and execute system actions."""
    global pending_destructive_action, conversation_history
    
    query_text = req.query.strip()
    if not query_text:
        raise HTTPException(status_code=400, detail="Query cannot be empty")

    stats = SystemController.get_system_stats()
    current_time = time.time()
    
    # 1. Handle Active Confirmation States
    has_pending = pending_destructive_action["action_type"] is not None and (current_time - pending_destructive_action["timestamp"]) < 30.0
    if has_pending:
        query_clean = query_text.lower().strip().rstrip('.?!')
        action_to_run = pending_destructive_action["action_type"]
        
        # User confirmed yes
        if query_clean in ("yes", "y", "confirm", "do it", "yeah", "yep", "sure", "correct", "please"):
            pending_destructive_action = {"action_type": None, "timestamp": 0.0}
            execution_logs = []
            
            if action_to_run == "suspend":
                res = SystemController.suspend_system()
                success = res.get("success", False)
                status_str = "SUCCESS" if success else "FAILED"
                write_audit_log("suspend_system (Confirmed)", status_str, req.source, f"Method: {res.get('method')}")
                execution_logs.append({
                    "action": "Suspend System (Confirmed)",
                    "success": success,
                    "output": f"System suspend triggered: {res.get('method')}" if success else "",
                    "error": res.get("error", "")
                })
                return {
                    "response": "Understood, sir. Initiating system suspend now.",
                    "explanation": "Destructive action confirmed and executed.",
                    "logs": execution_logs,
                    "stats": SystemController.get_system_stats()
                }
                
            elif action_to_run == "lock":
                res = SystemController.lock_screen()
                success = res.get("success", False)
                status_str = "SUCCESS" if success else "FAILED"
                write_audit_log("lock_screen (Confirmed)", status_str, req.source, f"Method: {res.get('method')}")
                execution_logs.append({
                    "action": "Lock Screen (Confirmed)",
                    "success": success,
                    "output": f"Locked session via method: {res.get('method')}" if success else "",
                    "error": res.get("error", "")
                })
                return {
                    "response": "Understood, sir. Session locked.",
                    "explanation": "System lock action confirmed and executed.",
                    "logs": execution_logs,
                    "stats": SystemController.get_system_stats()
                }
                
        # User cancelled no
        elif query_clean in ("no", "n", "cancel", "stop", "dont", "don't", "abort"):
            pending_destructive_action = {"action_type": None, "timestamp": 0.0}
            write_audit_log(f"{action_to_run}_system (Cancelled)", "CANCELLED", req.source, "User aborted confirmation")
            return {
                "response": "Very well, sir. Action aborted. System remains in its current state.",
                "explanation": "User cancelled the pending action.",
                "logs": [],
                "stats": stats
            }
            
        # Non-confirmation input -> clear state and process as normal
        pending_destructive_action = {"action_type": None, "timestamp": 0.0}

    # 2. Normal Path: Check Fast Path first, otherwise query Gemini agent
    action = parse_fast_path(query_text)
    using_fast_path = action is not None
    
    if not using_fast_path:
        api_key = load_stored_api_key()
        action = query_jarvis(query_text, api_key=api_key, system_stats=stats, history=conversation_history)
        
        # Append to memory if not an auth/config error
        if "error" not in action or action["error"] != "missing_api_key":
            conversation_history.append({"role": "user", "text": query_text})
            conversation_history.append({"role": "model", "text": action.get("response", "")})
            if len(conversation_history) > 8:
                conversation_history = conversation_history[-8:]
                
    execution_logs = []

    # Check for missing API Key error
    if "error" in action and action["error"] == "missing_api_key":
        return {
            "response": action["response"],
            "explanation": action["explanation"],
            "logs": [],
            "stats": stats
        }

    # --- INTERCEPT DESTRUCTIVE ACTIONS FOR CONFIRMATION ---
    
    if action.get("suspend_system"):
        pending_destructive_action = {
            "action_type": "suspend",
            "timestamp": time.time()
        }
        write_audit_log("suspend_system (Requested)", "AWAITING_CONFIRMATION", req.source, "Prompting user for confirmation")
        return {
            "response": "Sir, are you sure you want to suspend the system? Please confirm.",
            "explanation": "Awaiting confirmation for system suspend.",
            "require_confirmation": True,
            "pending_action": "suspend",
            "logs": [],
            "stats": stats
        }

    if action.get("lock_screen"):
        pending_destructive_action = {
            "action_type": "lock",
            "timestamp": time.time()
        }
        write_audit_log("lock_screen (Requested)", "AWAITING_CONFIRMATION", req.source, "Prompting user for confirmation")
        return {
            "response": "Sir, are you sure you want to lock the screen?",
            "explanation": "Awaiting confirmation for locking screen.",
            "require_confirmation": True,
            "pending_action": "lock",
            "logs": [],
            "stats": stats
        }

    # --- NORMAL ACTIONS PATH ---

    # 1. Handle volume changes
    if action.get("volume_change"):
        vol_change = action["volume_change"]
        res = SystemController.set_volume(vol_change)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"volume_change ({vol_change})", status, req.source)
        execution_logs.append({
            "action": f"Set Volume ({vol_change})",
            "success": res.get("success", False),
            "output": f"Volume settings adjusted. Current status: {res.get('current')}",
            "error": res.get("error", "")
        })

    # 2. Handle brightness changes
    if action.get("brightness_change"):
        bri_change = action["brightness_change"]
        res = SystemController.set_brightness(bri_change)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"brightness_change ({bri_change})", status, req.source)
        execution_logs.append({
            "action": f"Set Brightness ({bri_change})",
            "success": res.get("success", False),
            "output": f"Brightness adjusted. Current status: {res.get('current')}",
            "error": res.get("error", "")
        })

    # 3. Handle media controls
    if action.get("media_action"):
        m_action = action["media_action"]
        res = SystemController.media_control(m_action)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"media_action ({m_action})", status, req.source)
        execution_logs.append({
            "action": f"Media Control ({m_action})",
            "success": res.get("success", False),
            "output": res.get("stdout", ""),
            "error": res.get("stderr", "") or res.get("error", "")
        })

    # 4. Handle launching apps (Enforces allowlist implicitly in launch_app)
    if action.get("app_to_launch"):
        app_name = action["app_to_launch"]
        res = SystemController.launch_app(app_name)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        if not res.get("success") and res.get("is_unapproved"):
            action["response"] = f"Sir, I found {res.get('app_name')} installed, but it's not approved yet — you can approve it in Settings."
        write_audit_log(f"app_launch ({app_name})", status, req.source, res.get("action") or res.get("error"))
        execution_logs.append({
            "action": f"Launch App ({app_name})",
            "success": res.get("success", False),
            "output": res.get("action", ""),
            "error": res.get("error", "")
        })

    # 5. Handle pre-approved system actions (Safe system actions replacement for freeform commands)
    if action.get("system_actions"):
        for sys_action in action["system_actions"]:
            action_type = sys_action.get("action_type")
            parameter = sys_action.get("parameter")
            
            res = execute_safe_action(action_type, parameter)
            status = "SUCCESS" if res.get("success", False) else "FAILED"
            write_audit_log(f"system_action ({action_type})", status, req.source, res.get("error"))
            
            # Voice feedback for process statistics
            if action_type == "get_top_processes" and res.get("success"):
                action["response"] = action.get("response", "") + f"\n\nHere are the resource consumption statistics, sir:\n" + res["output"]
            if action_type == "search_and_open_file":
                action["response"] = res["output"]
                
            execution_logs.append({
                "action": f"System Action ({action_type})",
                "success": res.get("success", False),
                "output": res.get("output", ""),
                "error": res.get("error", "")
            })

    # 6. Handle power profile switching
    if action.get("power_profile"):
        prof = action["power_profile"]
        res = SystemController.set_power_profile(prof)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"power_profile ({prof})", status, req.source, res.get("error"))
        execution_logs.append({
            "action": f"Set Power Profile ({prof})",
            "success": res.get("success", False),
            "output": f"Power profile set to: {prof}",
            "error": res.get("error", "")
        })

    # 7. Handle wifi toggle
    if action.get("wifi_status"):
        wifi = action["wifi_status"]
        res = SystemController.set_wifi_status(wifi)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"wifi_status ({wifi})", status, req.source, res.get("error"))
        execution_logs.append({
            "action": f"Set Wi-Fi radio ({wifi})",
            "success": res.get("success", False),
            "output": f"Wi-Fi set to: {wifi}",
            "error": res.get("error", "")
        })

    # 8. Handle bluetooth toggle
    if action.get("bluetooth_status"):
        bt = action["bluetooth_status"]
        res = SystemController.set_bluetooth_status(bt)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"bluetooth_status ({bt})", status, req.source, res.get("error"))
        execution_logs.append({
            "action": f"Set Bluetooth ({bt})",
            "success": res.get("success", False),
            "output": f"Bluetooth set to: {bt}",
            "error": res.get("error", "")
        })

    # 9. Handle set clipboard
    if action.get("clipboard_text"):
        clip_text = action["clipboard_text"]
        res = SystemController.set_clipboard(clip_text)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log("set_clipboard", status, req.source, res.get("error"))
        execution_logs.append({
            "action": "Set Clipboard Text",
            "success": res.get("success", False),
            "output": f"Copied text to clipboard: '{clip_text[:30]}...'" if res.get("success") else "",
            "error": res.get("error", "")
        })

    # 10. Handle read clipboard
    if action.get("read_clipboard"):
        res = SystemController.get_clipboard()
        status = "SUCCESS" if res.get("text") is not None else "FAILED"
        write_audit_log("get_clipboard", status, req.source, res.get("error"))
        text = res.get("text", "")
        if text:
            action["response"] = action.get("response", "") + f"\n\nSir, the clipboard contains:\n\"{text}\""
        else:
            action["response"] = action.get("response", "") + "\n\nSir, the clipboard is currently empty."
            
        execution_logs.append({
            "action": "Read Clipboard Text",
            "success": res.get("text") is not None,
            "output": f"Clipboard content: '{text[:30]}...'" if text else "Clipboard empty",
            "error": res.get("error", "")
        })

    # 11. Handle take screenshot
    if action.get("take_screenshot"):
        res = SystemController.take_screenshot()
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log("take_screenshot", status, req.source, res.get("error"))
        execution_logs.append({
            "action": "Take Screenshot",
            "success": res.get("success", False),
            "output": f"Saved screenshot to Pictures/Screenshots: {res.get('filename')}" if res.get("success") else "",
            "error": res.get("error", "")
        })

    # 12. Handle push notification
    if action.get("push_notification"):
        notif_msg = action["push_notification"]
        res = SystemController.send_notification("J.A.R.V.I.S. Alert", notif_msg)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"push_notification ({notif_msg[:30]})", status, req.source, res.get("error"))
        execution_logs.append({
            "action": "Push Notification",
            "success": res.get("success", False),
            "output": f"Pushed desktop notification: {notif_msg}",
            "error": res.get("error", "")
        })

    # 13. Handle DND status toggle
    if action.get("dnd_status"):
        dnd = action["dnd_status"]
        res = SystemController.set_dnd_status(dnd)
        status = "SUCCESS" if res.get("success", False) else "FAILED"
        write_audit_log(f"dnd_status ({dnd})", status, req.source, res.get("error"))
        execution_logs.append({
            "action": f"Set Do Not Disturb ({dnd})",
            "success": res.get("success", False),
            "output": f"DND set to: {dnd}",
            "error": res.get("error", "")
        })

    # Get updated stats after executing commands
    new_stats = SystemController.get_system_stats()

    return {
        "response": action.get("response", "Command executed, sir."),
        "explanation": action.get("explanation", ""),
        "logs": execution_logs,
        "stats": new_stats
    }

# --- TELEMETRY ---

@app.websocket("/ws/stats")
async def websocket_endpoint(websocket: WebSocket, token: Optional[str] = None):
    """WebSocket endpoint to stream real-time system stats (Requires valid auth token)."""
    expected_token = get_or_create_auth_token()
    if not token or token != expected_token:
        # Reject unauthorized websockets
        await websocket.accept()
        await websocket.send_json({"error": "Unauthorized WebSocket connection"})
        await websocket.close(code=4003)
        write_audit_log("ws_connection_failed", "REJECTED", "unknown", "Missing or invalid token query parameter.")
        return
        
    await websocket.accept()
    active_connections.add(websocket)
    try:
        while True:
            stats = SystemController.get_system_stats()
            await websocket.send_json(stats)
            await asyncio.sleep(1.5)
    except WebSocketDisconnect:
        pass
    except Exception:
        try:
            await websocket.close()
        except Exception:
            pass
    finally:
        active_connections.discard(websocket)

@app.post("/api/trigger-voice")
async def trigger_voice(token_valid: bool = Depends(verify_auth_token)):
    """API endpoint to trigger the frontend speech recognition mic from the host service (via WebSocket broadcast)."""
    disconnected = []
    for ws_conn in active_connections:
        try:
            await ws_conn.send_json({"action": "trigger_listen"})
        except Exception:
            disconnected.append(ws_conn)
            
    for ws_conn in disconnected:
        active_connections.discard(ws_conn)
        
    write_audit_log("api_trigger_voice", "SUCCESS", "hotkey")
    return {"success": True, "notified_clients": len(active_connections)}

class ApproveRequest(BaseModel):
    name: str
    exec: str

@app.get("/api/apps/discovered")
async def get_discovered_apps(token_valid: bool = Depends(verify_auth_token)):
    """Retrieve all discovered .desktop applications on the host system."""
    return {"apps": SystemController.discover_apps()}

@app.post("/api/apps/approve")
async def approve_app(req: ApproveRequest, token_valid: bool = Depends(verify_auth_token)):
    """Approve a discovered app and append it to approved_apps.json."""
    approved_apps_path = "/home/main/college/friday/approved_apps.json"
    approved_data = {}
    if os.path.exists(approved_apps_path):
        try:
            with open(approved_apps_path, "r") as f:
                approved_data = json.load(f)
        except Exception:
            pass
    
    approved_data[req.name.lower()] = req.exec
    
    try:
        with open(approved_apps_path, "w") as f:
            json.dump(approved_data, f, indent=2)
        os.chmod(approved_apps_path, 0o600)
        write_audit_log(f"approved app ({req.name})", "SUCCESS", "api")
        return {"success": True}
    except Exception as e:
        write_audit_log(f"approve app failed ({req.name})", "FAILED", "api", str(e))
        return {"success": False, "error": str(e)}

@app.get("/api/apps/approved")
async def get_approved_apps(token_valid: bool = Depends(verify_auth_token)):
    """Retrieve currently approved custom applications."""
    approved_apps_path = "/home/main/college/friday/approved_apps.json"
    approved_data = {}
    if os.path.exists(approved_apps_path):
        try:
            with open(approved_apps_path, "r") as f:
                approved_data = json.load(f)
        except Exception:
            pass
    return {"approved": approved_data}

# Serve the static files directory at /static
# index.html has been moved to hud.html to prevent raw static route exposure of the page template.
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

if __name__ == "__main__":
    import uvicorn
    # Bind exclusively to 127.0.0.1 (localhost) for security
    uvicorn.run(app, host="127.0.0.1", port=8000)
