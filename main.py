import os
import json
import asyncio
import secrets
import contextlib
import datetime
import time
import re
from fastapi import FastAPI, WebSocket, WebSocketDisconnect, HTTPException, Header, Depends, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import HTMLResponse, RedirectResponse
from pydantic import BaseModel
from starlette.middleware.trustedhost import TrustedHostMiddleware
from typing import List, Optional

from paths import APPROVED_APPS_PATH, PROFILE_PATH, SCREENSHOTS_DIR
from system_control import SystemController, run_command
from ai_agent import query_karen, query_jarvis
from browser_agent import BrowserAgent, classify_action, BrowserAction
import commands
import display
import info_services
import system_extras
from context import ConversationContext
from productivity import Store

store = Store()
context = ConversationContext()
alert_monitor = info_services.AlertMonitor()


async def broadcast_alert(message: str):
    """Show a message on the desktop and in every open dashboard."""
    await asyncio.to_thread(SystemController.send_notification, "KAREN", message)
    for ws_conn in list(active_connections):
        try:
            await ws_conn.send_json({"type": "alert", "message": message})
        except Exception:
            active_connections.discard(ws_conn)


async def background_monitor(interval: float = 5.0):
    """Fire due reminders and warn about heat, battery and disk problems."""
    while True:
        try:
            for reminder in await asyncio.to_thread(store.pop_due):
                await broadcast_alert(f"Reminder, sir: {reminder['text']}")
            stats = await asyncio.to_thread(SystemController.get_system_stats)
            for warning in alert_monitor.check(stats):
                await broadcast_alert(warning)
        except Exception as error:
            write_audit_log("background_monitor", "FAILED", "system", str(error))
        await asyncio.sleep(interval)


@contextlib.asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(background_monitor())
    yield
    task.cancel()


app = FastAPI(title="KAREN System Controller Backend", lifespan=lifespan)

# SECURE CONFIGURATION:
# No CORS middleware is added to prevent external origins from querying the local system APIs.
# FastAPI binds exclusively to 127.0.0.1 (localhost) for security.
# The Host check stops DNS-rebinding pages from reading the token injected into "/".
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])

def change_level(kind: str, value: str) -> dict:
    """Set volume or brightness, remembering the old level for undo."""
    if kind == "volume":
        before = SystemController.get_volume()
        if value in ("mute", "unmute", "toggle"):
            previous = "mute" if before.get("muted") else "unmute"
        else:
            previous = f"{before.get('volume')}%"
        res = SystemController.set_volume(value)
    else:
        before = SystemController.get_brightness()
        previous = f"{before.get('brightness')}%"
        res = SystemController.set_brightness(value)
    if res.get("success") and "error" not in before:
        context.push_undo(kind, previous)
    return res


def undo_last() -> dict:
    entry = context.pop_undo()
    if entry is None:
        return {"success": False, "message": "There is nothing to undo, sir."}
    kind, previous = entry
    setter = SystemController.set_volume if kind == "volume" else SystemController.set_brightness
    res = setter(previous)
    message = f"Restored {kind} to {previous}." if res.get("success") else f"Sir, the undo failed: {res.get('error')}"
    write_audit_log(f"undo ({kind} {previous})", "SUCCESS" if res.get("success") else "FAILED", "manual")
    return {"success": bool(res.get("success")), "message": message}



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

def remember_exchange(query: str, response: str):
    """Keep the last four exchanges for follow-up questions."""
    conversation_history.append({"role": "user", "text": query})
    conversation_history.append({"role": "model", "text": response})
    del conversation_history[:-8]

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
    words = set(re.findall(r"[a-z]+", q.replace("wi-fi", "wifi")))
    wants_on = bool(words & {"on", "enable", "start", "activate"})
    wants_off = bool(words & {"off", "disable", "stop", "deactivate"})
    if "wifi" in words and wants_on:
        return {"wifi_status": "on", "response": "Activating Wi-Fi interface, sir."}
    if "wifi" in words and wants_off:
        return {"wifi_status": "off", "response": "Deactivating Wi-Fi interface, sir."}
        
    # Bluetooth Radio
    if "bluetooth" in words and wants_on:
        return {"bluetooth_status": "on", "response": "Activating Bluetooth radio, sir."}
    if "bluetooth" in words and wants_off:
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
        
    # Application Launching Fast Path (open/launch/start <app>)
    if q in ("open files", "open file manager", "file manager", "launch file manager", "open nautilus"):
        return {"app_to_launch": "files", "response": "Opening File Manager, sir."}

    app_launch_match = re.match(r"^(?:open|launch|start|run|bring up)\s+(?:the\s+)?([a-zA-Z0-9\s\-_]+?)(?:\s+(?:app|application|program))?$", q)
    if app_launch_match:
        target_app = app_launch_match.group(1).strip()
        if target_app not in ("file", "files search", "file search"):
            canonical_app = SystemController.normalize_app_name(target_app)
            if SystemController.is_app_allowed(canonical_app):
                display_name = target_app.title()
                if canonical_app == "code":
                    display_name = "VS Code"
                elif canonical_app == "browser":
                    display_name = "Web Browser"
                elif canonical_app == "files":
                    display_name = "File Manager"
                elif canonical_app == "terminal":
                    display_name = "Terminal"
                elif canonical_app == "spotify":
                    display_name = "Spotify"
                return {"app_to_launch": canonical_app, "response": f"Opening {display_name}, sir."}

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

# Gemini API Pricing Constants (Pricing per 1M tokens in USD)
# Defaulted for Gemini 2.5 Flash / Gemini 2.0 Flash models used across the codebase
GEMINI_PRICING_PER_MILLION = {
    # Gemini 2.5 Flash & 2.0 Flash (Primary browser & conversational models)
    "gemini-2.5-flash": {"input": 0.10, "output": 0.40},
    "gemini-2.0-flash": {"input": 0.10, "output": 0.40},
    # Gemini Flash Lite / 8B
    "gemini-2.5-flash-lite": {"input": 0.0375, "output": 0.15},
    "gemini-1.5-flash-8b": {"input": 0.0375, "output": 0.15},
    # Gemini 1.5 Flash
    "gemini-1.5-flash": {"input": 0.075, "output": 0.30},
    # Gemini 1.5 Pro
    "gemini-1.5-pro": {"input": 1.25, "output": 5.00},
}

GEMINI_FLASH_INPUT_COST_PER_MILLION = 0.10
GEMINI_FLASH_OUTPUT_COST_PER_MILLION = 0.40

# Single-token rates for backward compatibility
GEMINI_FLASH_INPUT_COST_PER_TOKEN = GEMINI_FLASH_INPUT_COST_PER_MILLION / 1_000_000
GEMINI_FLASH_OUTPUT_COST_PER_TOKEN = GEMINI_FLASH_OUTPUT_COST_PER_MILLION / 1_000_000

def calculate_gemini_cost(prompt_tokens: int, candidate_tokens: int, model_name: str = "gemini-2.5-flash") -> float:
    """Calculate the estimated USD cost for a Gemini API invocation based on token counts."""
    pricing = GEMINI_PRICING_PER_MILLION.get(
        model_name,
        {"input": GEMINI_FLASH_INPUT_COST_PER_MILLION, "output": GEMINI_FLASH_OUTPUT_COST_PER_MILLION}
    )
    input_cost = (prompt_tokens * pricing["input"]) / 1_000_000
    output_cost = (candidate_tokens * pricing["output"]) / 1_000_000
    return input_cost + output_cost

# Global state for Phase 11 Browser Agent (Foundation, Gate & Cost Controls)
active_browser_task = {
    "goal": None,
    "current_step": 0,
    "max_steps": 25,
    "agent": None,
    "pending_action": None,
    "history": [],
    "is_active": False,
    "screenshot_path": None,
    "last_elements": [],
    "last_text": "",
    "last_url": "",
    "error": None,
    "prompt_tokens": 0,
    "candidate_tokens": 0,
    "api_calls": 0,
    "failed_api_calls": 0,
    "estimated_cost_usd": 0.0
}

# --- AUTH VALIDATION ---

async def verify_auth_token(
    x_karen_token: Optional[str] = Header(None, alias="X-Karen-Token"),
    x_jarvis_token: Optional[str] = Header(None, alias="X-Jarvis-Token")
):
    """Validates the local shared secret sent via request header (supports X-Karen-Token and X-Jarvis-Token)."""
    token = x_karen_token or x_jarvis_token
    expected_token = get_or_create_auth_token()
    if not token or token != expected_token:
        write_audit_log("api_auth_failure", "REJECTED", "unknown", "Invalid or missing local authentication header.")
        raise HTTPException(status_code=403, detail="Forbidden: Invalid or missing local authentication token.")
    return True

# --- SAFE ACTIONS EXECUTER ---

# Model action name -> the equivalent local command
LOCAL_ACTIONS = {
    "add_todo": "add todo {}",
    "add_note": "take a note {}",
    "add_reminder": "remind me {}",
    "get_weather": "weather in {}",
    "get_news": "news",
    "web_search": "search the web for {}",
    "daily_briefing": "daily briefing",
    "list_todos": "list my todos",
    "list_reminders": "list my reminders",
    "check_updates": "check for updates",
    "get_calendar": "my calendar",
    "get_email": "check my email",
}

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
            context.offer_files(results[:5])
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
    elif action_type in LOCAL_ACTIONS:
        phrase = LOCAL_ACTIONS[action_type].format((parameter or "").strip()).strip()
        result = commands.handle(phrase, store, load_config(), SystemController.get_system_stats())
        if result is None:
            return {"success": False, "output": "Sir, I could not work out that request.", "error": "Bad parameter"}
        return {"success": True, "output": result["response"], "error": "", "private": result.get("private", False)}
    else:
        return {"success": False, "output": "", "error": f"Unknown system action: {action_type}"}

# --- SCHEMAS ---

class QueryRequest(BaseModel):
    query: str
    source: Optional[str] = "text"  # "voice" or "text"

class SettingsRequest(BaseModel):
    ai_provider: Optional[str] = None
    local_model: Optional[str] = None
    local_endpoint: Optional[str] = None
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
        token_script = f"<script>window.KAREN_AUTH_TOKEN = '{token}'; window.JARVIS_AUTH_TOKEN = '{token}';</script>"
        content = content.replace("</head>", f"{token_script}</head>", 1)
        return HTMLResponse(content=content)
        
    raise HTTPException(status_code=404, detail="hud.html not found inside static directory")

@app.get("/api/settings")
async def get_settings(token_valid: bool = Depends(verify_auth_token)):
    """Get active settings configuration status with real provider health checks."""
    config = load_config()
    ai_provider = config.get("ai_provider", "local")
    local_model = config.get("local_model", "qwen3:1.7b")
    local_endpoint = config.get("local_endpoint", "http://127.0.0.1:11434")
    gemini_key = config.get("gemini_api_key", "")
    el_key = config.get("elevenlabs_api_key", "")
    voice_id = config.get("elevenlabs_voice_id", "")
    model_id = config.get("elevenlabs_model_id", "eleven_turbo_v2_5")

    from ai_provider import get_ai_provider
    provider_inst = get_ai_provider()
    local_health = provider_inst.health_check() if ai_provider == "local" else {}
    
    # Calculate real-time AI status
    if ai_provider == "local":
        ai_available = local_health.get("available", False) and local_health.get("model_present", False)
        if ai_available:
            ai_status = "online"
        elif local_health.get("available"):
            ai_status = "model_missing"
        else:
            ai_status = "offline"
    else:
        ai_available = bool(gemini_key)
        ai_status = "online" if ai_available else "unconfigured"

    el_valid = bool(el_key) and str(el_key).startswith("sk_") and len(str(el_key)) > 20
    if el_valid:
        tts_provider = "elevenlabs"
        tts_status = "ready"
    elif el_key:
        tts_provider = "local_espeak"
        tts_status = "fallback"
    else:
        tts_provider = "local_espeak"
        tts_status = "ready"

    return {
        "configured": ai_available,
        "ai_provider": ai_provider,
        "ai_status": ai_status,
        "is_local": ai_provider == "local",
        "local_model": local_model,
        "local_endpoint": local_endpoint,
        "local_health": local_health,
        "gemini_configured": bool(gemini_key),
        "gemini_api_key_masked": gemini_key[:8] + "..." if gemini_key else "",
        "elevenlabs_configured": el_valid,
        "elevenlabs_key_present": bool(el_key),
        "elevenlabs_api_key_masked": el_key[:6] + "..." if el_key else "",
        "elevenlabs_voice_id": voice_id,
        "elevenlabs_model_id": model_id,
        "tts_provider": tts_provider,
        "tts_status": tts_status
    }

@app.post("/api/settings")
async def update_settings(req: SettingsRequest, token_valid: bool = Depends(verify_auth_token)):
    """Save user settings configuration."""
    config_update = {}
    if req.ai_provider is not None:
        config_update["ai_provider"] = req.ai_provider
    if req.local_model is not None:
        config_update["local_model"] = req.local_model
    if req.local_endpoint is not None:
        config_update["local_endpoint"] = req.local_endpoint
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
    res = change_level("volume", req.action)
    status = "SUCCESS" if res.get("success", False) else "FAILED"
    write_audit_log(f"direct_volume_change ({req.action})", status, "manual", f"Current: {res.get('current')}")
    return res

@app.post("/api/control/brightness")
async def control_brightness(req: BrightnessControlRequest, token_valid: bool = Depends(verify_auth_token)):
    res = change_level("brightness", req.action)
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
    local_only: bool = False  # private content must not leave the machine

def generate_local_espeak_tts(text: str, fallback_reason: Optional[str] = None, log_text: bool = True) -> Response:
    """Generate WAV audio bytes using espeak-ng on the host as a local/free TTS engine."""
    from system_control import run_command
    import uuid
    temp_filename = f"espeak_temp_{uuid.uuid4().hex}.wav"
    temp_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), temp_filename)
    
    try:
        cmd_res = run_command(["espeak-ng", "-w", temp_path, "--", text])
        if cmd_res["success"] and os.path.exists(temp_path):
            with open(temp_path, "rb") as f:
                wav_bytes = f.read()
            try:
                os.remove(temp_path)
            except Exception:
                pass
            write_audit_log(f"local_espeak_tts ({text[:20] if log_text else 'private'}...)", "SUCCESS", "system")
            headers = {"X-TTS-Provider": "local_espeak"}
            if fallback_reason:
                headers["X-TTS-Fallback"] = fallback_reason[:100]
            return Response(content=wav_bytes, media_type="audio/wav", headers=headers)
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
    """Convert text to speech using ElevenLabs (when valid credentials configured) with automatic local espeak-ng fallback."""
    config = load_config()
    key = config.get("elevenlabs_api_key")
    voice_id = config.get("elevenlabs_voice_id") or "21m0aTcmkkRihFcOCV4N"
    model_id = config.get("elevenlabs_model_id") or "eleven_turbo_v2_5"
    
    if req.local_only:
        return generate_local_espeak_tts(req.text, log_text=False)

    if not key or not str(key).startswith("sk_"):
        reason = "ElevenLabs key is an API Key ID, not a secret key (sk_...). Local espeak active." if key else None
        return generate_local_espeak_tts(req.text, fallback_reason=reason)
        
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
        
        def fetch_audio():
            with urllib.request.urlopen(request, timeout=10) as response:
                return response.read()

        audio_bytes = await asyncio.to_thread(fetch_audio)
            
        write_audit_log(f"elevenlabs_tts ({req.text[:20]}...)", "SUCCESS", "system")
        return Response(content=audio_bytes, media_type="audio/mpeg", headers={"X-TTS-Provider": "elevenlabs"})
        
    except Exception as e:
        write_audit_log("elevenlabs_tts", "FAILED", "system", f"ElevenLabs error: {str(e)}. Falling back to local espeak-ng.")
        return generate_local_espeak_tts(req.text, fallback_reason=str(e))

# --- ASSISTANT DATA ---

@app.post("/api/undo")
async def undo(token_valid: bool = Depends(verify_auth_token)):
    """Restore the previous volume or brightness."""
    return undo_last()

@app.get("/api/productivity")
async def get_productivity(token_valid: bool = Depends(verify_auth_token)):
    """Open to-dos, pending reminders and recent notes."""
    return {"todos": store.todos(), "reminders": store.reminders(), "notes": store.read_notes()}

# --- AI COMMAND ENDPOINT ---

@app.post("/api/command")
async def execute_command(req: QueryRequest, token_valid: bool = Depends(verify_auth_token)):
    """Process user command via Gemini and execute system actions."""
    global pending_destructive_action, conversation_history, active_browser_task
    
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
        pending_payload = pending_destructive_action.get("payload")
        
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
                
            elif action_to_run == "cleanup":
                result = await asyncio.to_thread(system_extras.run_cleanup, pending_payload)
                write_audit_log("disk_cleanup (Confirmed)", "SUCCESS", req.source, f"Removed {result['removed']}")
                return {
                    "response": f"Removed {result['removed']} file(s), freeing {result['bytes'] / 1_048_576:.1f} MB.",
                    "explanation": "Disk cleanup confirmed and executed.",
                    "logs": [],
                    "stats": SystemController.get_system_stats()
                }

            elif action_to_run == "resolution":
                result = await asyncio.to_thread(display.apply, pending_payload)
                write_audit_log("set_resolution (Confirmed)", "SUCCESS" if result["success"] else "FAILED",
                                req.source, result.get("error"))
                return {
                    "response": "Done. Say 'keep resolution' within 20 seconds, or it reverts."
                                if result["success"] else f"Sir, I could not change it: {result['error']}",
                    "explanation": "Display resolution change.",
                    "logs": [],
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
            write_audit_log(f"{action_to_run} (Cancelled)", "CANCELLED", req.source, "User aborted confirmation")
            return {
                "response": "Very well, sir. Action aborted. System remains in its current state.",
                "explanation": "User cancelled the pending action.",
                "logs": [],
                "stats": stats
            }
            
        # Non-confirmation input -> clear state and process as normal
        pending_destructive_action = {"action_type": None, "timestamp": 0.0}

    # 2. Normal Path: Check Fast Path first, otherwise query Gemini agent
    if query_text.lower().rstrip(".?!") in ("undo", "undo that"):
        result = undo_last()
        return {"response": result["message"], "explanation": "Undo", "logs": [],
                "stats": SystemController.get_system_stats()}

    local = await asyncio.to_thread(commands.handle, query_text, store, load_config(), stats)
    if local is not None:
        if local.get("settings"):
            save_config(local["settings"])
        if local.get("confirm"):
            pending_destructive_action = {"action_type": local["confirm"], "timestamp": time.time(),
                                          "payload": local.get("payload")}
        write_audit_log("local_command", "SUCCESS", req.source, query_text[:60])
        private = local.get("private", False)
        remember_exchange(query_text, "(shown to the user)" if private else local["response"])
        return {"response": local["response"], "explanation": "Handled locally.", "private": private,
                "require_confirmation": bool(local.get("confirm")), "logs": [], "stats": stats}

    action = context.follow_up(query_text) or parse_fast_path(query_text)
    using_fast_path = action is not None
    
    if not using_fast_path:
        api_key = load_stored_api_key()
        action = await asyncio.to_thread(
            query_jarvis, query_text, api_key=api_key, system_stats=stats, history=conversation_history
        )
        
        # Append to memory if not an auth/config error
        if "error" not in action or action["error"] != "missing_api_key":
            remember_exchange(query_text, action.get("response", ""))
    execution_logs = []
    context.remember(action)
    if using_fast_path:
        # Recent local commands give the model context for later questions
        remember_exchange(query_text, action.get("response", ""))

    if action.get("open_path"):
        res = SystemController.open_file(action["open_path"])
        write_audit_log("open_file", "SUCCESS" if res.get("success") else "FAILED", req.source, res.get("error"))
        execution_logs.append({"action": "Open File", "success": res.get("success", False),
                               "output": res.get("action", ""), "error": res.get("error", "")})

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
        res = change_level("volume", vol_change)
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
        res = change_level("brightness", bri_change)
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
            
            if action_type == "browser_task":
                if active_browser_task["is_active"]:
                    res = {"success": False, "output": "Sir, there is already an active browser automation task running.", "error": "Task in progress"}
                else:
                    agent = BrowserAgent()
                    init_res = await agent.start()
                    if not init_res.get("success"):
                        res = {"success": False, "output": f"Sir, I failed to start the browser control session: {init_res.get('error')}", "error": init_res.get('error')}
                    else:
                        active_browser_task = {
                            "goal": parameter,
                            "current_step": 0,
                            "max_steps": 25,
                            "agent": agent,
                            "pending_action": None,
                            "history": [],
                            "is_active": True,
                            "screenshot_path": None,
                            "last_elements": [],
                            "last_text": "",
                            "last_url": "",
                            "error": None,
                            "prompt_tokens": 0,
                            "candidate_tokens": 0,
                            "api_calls": 0,
                            "failed_api_calls": 0,
                            "estimated_cost_usd": 0.0
                        }
                        active_browser_task["history"].append({
                            "step": 0,
                            "action": "start",
                            "explanation": f"Browser started ({init_res.get('method')}). Goal: {parameter}"
                        })
                        asyncio.create_task(run_browser_step_logic())
                        res = {"success": True, "output": f"Certainly, sir. Starting browser automation sequence for '{parameter}'."}
                action["response"] = res["output"]
            else:
                res = await asyncio.to_thread(execute_safe_action, action_type, parameter)
            status = "SUCCESS" if res.get("success", False) else "FAILED"
            write_audit_log(f"system_action ({action_type})", status, req.source, res.get("error"))
            
            # Voice feedback for process statistics
            if action_type == "get_top_processes" and res.get("success"):
                action["response"] = action.get("response", "") + f"\n\nHere are the resource consumption statistics, sir:\n" + res["output"]
            if action_type == "search_and_open_file" or action_type in LOCAL_ACTIONS:
                action["response"] = res["output"]
            if res.get("private"):
                action["private"] = True
                
            execution_logs.append({
                "action": f"System Action ({action_type})",
                "success": res.get("success", False),
                "output": "" if res.get("private") else res.get("output", ""),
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
        res = SystemController.send_notification("KAREN Alert", notif_msg)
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
        "private": action.get("private", False),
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
            stats = await asyncio.to_thread(SystemController.get_system_stats)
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
    # Only a command that an installed .desktop entry declares may be allowlisted
    if not any(a["name"] == req.name and a["exec"] == req.exec for a in SystemController.discover_apps()):
        write_audit_log(f"approve app rejected ({req.name})", "REJECTED", "api")
        return {"success": False, "error": "Not an installed application."}
    approved_apps_path = APPROVED_APPS_PATH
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
    approved_apps_path = APPROVED_APPS_PATH
    approved_data = {}
    if os.path.exists(approved_apps_path):
        try:
            with open(approved_apps_path, "r") as f:
                approved_data = json.load(f)
        except Exception:
            pass
    return {"approved": approved_data}


async def notify_clients_browser_update():
    """Broadcast the current browser task state to all connected WebSockets."""
    global active_browser_task
    # Build a clean copy of the status to send to UI
    status_data = {
        "is_active": active_browser_task["is_active"],
        "goal": active_browser_task["goal"],
        "current_step": active_browser_task["current_step"],
        "max_steps": active_browser_task.get("max_steps", 25),
        "pending_action": active_browser_task["pending_action"],
        "history": active_browser_task["history"],
        "error": active_browser_task["error"],
        "url": active_browser_task["last_url"],
        "provider": active_browser_task.get("provider", "local"),
        "model": active_browser_task.get("model", "qwen3:1.7b"),
        "is_local": active_browser_task.get("is_local", True),
        "prompt_tokens": active_browser_task.get("prompt_tokens", 0),
        "candidate_tokens": active_browser_task.get("candidate_tokens", 0),
        "api_calls": active_browser_task.get("api_calls", 0),
        "failed_api_calls": active_browser_task.get("failed_api_calls", 0),
        "estimated_cost_usd": round(active_browser_task.get("estimated_cost_usd", 0.0), 6)
    }
    for ws_conn in list(active_connections):
        try:
            await ws_conn.send_json({
                "type": "browser_update",
                "status": status_data
            })
        except Exception:
            active_connections.discard(ws_conn)

async def run_browser_step_logic():
    """Execute a single agent decision step by reading DOM/screenshot and calling active AI Provider."""
    global active_browser_task
    task = active_browser_task
    if not task["is_active"] or not task["agent"]:
        return
        
    task["current_step"] += 1
    if task["current_step"] > task["max_steps"]:
        task["error"] = f"Sir, I have hit the browser task step limit ({task['max_steps']}). Stopping to prevent runaway costs."
        task["is_active"] = False
        task["history"].append({"step": task["current_step"], "action": "fail", "explanation": task["error"]})
        await task["agent"].close()
        await notify_clients_browser_update()
        return

    try:
        # 1. Read DOM elements & page state
        state = await task["agent"].read_page_state()
        task["last_elements"] = state.get("elements", [])
        task["last_text"] = state.get("text", "")
        task["last_url"] = state.get("url", "")
        
        # 2. Capture screenshot for visual prompt & HUD
        screenshots_dir = SCREENSHOTS_DIR
        os.makedirs(screenshots_dir, exist_ok=True)
        task["screenshot_path"] = os.path.join(screenshots_dir, "latest.png")
        await task["agent"].page.screenshot(path=task["screenshot_path"])
        
        # Read screenshot base64
        import base64
        with open(task["screenshot_path"], "rb") as f:
            screenshot_b64 = base64.b64encode(f.read()).decode("utf-8")
            
        # 3. Format execution history
        history_summary = []
        for h in task["history"]:
            history_summary.append({
                "step": h.get("step"),
                "action": h.get("action"),
                "explanation": h.get("explanation")
            })
            
        # 4. Invoke Active AI Provider (Local Ollama default, or optional Gemini)
        from ai_provider import get_ai_provider
        provider = get_ai_provider()
        
        # Load personal profile safely if it exists
        profile_path = PROFILE_PATH
        profile_data = {}
        if os.path.exists(profile_path):
            try:
                os.chmod(profile_path, 0o600)
                with open(profile_path, "r") as f:
                    profile_data = json.load(f)
            except Exception as pe:
                print(f"[BrowserAgent] Error reading personal profile: {str(pe)}")
                
        action_data = await asyncio.to_thread(
            provider.generate_browser_action,
            goal=task['goal'],
            last_url=task['last_url'],
            elements=task['last_elements'],
            history=history_summary,
            page_title=state.get('title', 'Unknown'),
            personal_profile=profile_data,
            screenshot_b64=screenshot_b64
        )
        
        # The user may have stopped the task while the model was thinking
        if not task["is_active"]:
            return

        # Process usage metadata from active provider
        usage = action_data.get("_usage", {})
        p_tokens = usage.get("prompt_tokens", 0)
        c_tokens = usage.get("candidate_tokens", 0)
        th_tokens = usage.get("thoughts_tokens", 0)
        total_out = c_tokens + th_tokens
        
        task["prompt_tokens"] = task.get("prompt_tokens", 0) + p_tokens
        task["candidate_tokens"] = task.get("candidate_tokens", 0) + total_out
        task["provider"] = usage.get("provider", provider.provider_name)
        task["model"] = usage.get("model", provider.model_name)
        task["is_local"] = usage.get("is_local", provider.is_local)
        
        if usage.get("failed"):
            task["failed_api_calls"] = task.get("failed_api_calls", 0) + 1
        else:
            task["api_calls"] = task.get("api_calls", 0) + 1
            step_cost = usage.get("estimated_cost_usd", 0.0)
            task["estimated_cost_usd"] = task.get("estimated_cost_usd", 0.0) + step_cost
            print(f"[{task['provider'].upper()} Cost Tracking] Step {task['current_step']} Call ({task['model']}): {p_tokens} prompt, {total_out} output. Step cost: ${step_cost:.6f} | Total: ${task['estimated_cost_usd']:.6f}")

        action_type = action_data.get("action_type")
        target_id = action_data.get("target_id")
        parameter = action_data.get("parameter")
        explanation = action_data.get("explanation", "")
        
        # Check termination actions
        if action_type in ["done", "fail"]:
            task["is_active"] = False
            task["history"].append({"step": task["current_step"], "action": action_type, "explanation": explanation})
            await task["agent"].close()
            await notify_clients_browser_update()
            return
            
        # 5. Safety gate classification
        gate_classification = classify_action(action_type, explanation, target_id, task["last_elements"], parameter)
        
        if gate_classification == "GATED":
            task["pending_action"] = {
                "action_type": action_type,
                "target_id": target_id,
                "parameter": parameter,
                "explanation": explanation
            }
            task["history"].append({
                "step": task["current_step"],
                "action": f"gate_waiting_for_approval ({action_type})",
                "explanation": f"CONFIRMATION REQUIRED: {explanation}"
            })
            await notify_clients_browser_update()
            return
            
        # 6. Execute SAFE action immediately
        await execute_browser_action_helper(action_type, target_id, parameter, explanation)
        
    except Exception as e:
        task["error"] = str(e)
        task["is_active"] = False
        task["history"].append({"step": task["current_step"], "action": "fail", "explanation": f"Error: {str(e)}"})
        if task["agent"]:
            await task["agent"].close()
        await notify_clients_browser_update()

async def execute_browser_action_helper(action_type, target_id, parameter, explanation):
    """Execute a pre-approved or verified safe action on the browser."""
    global active_browser_task
    task = active_browser_task
    agent = task["agent"]
    
    success = False
    err = None
    try:
        if action_type == "navigate":
            res = await agent.open_url(parameter)
            success = res.get("success", False)
            err = res.get("error")
        elif action_type == "click":
            res = await agent.click_element(target_id)
            success = res.get("success", False)
            err = res.get("error")
        elif action_type == "type":
            res = await agent.type_into_field(target_id, parameter)
            success = res.get("success", False)
            err = res.get("error")
        elif action_type == "press_enter":
            res = await agent.press_enter(target_id)
            success = res.get("success", False)
            err = res.get("error")
        elif action_type == "scroll":
            res = await agent.scroll(parameter)
            success = res.get("success", False)
            err = res.get("error")
            
        if success:
            task["history"].append({
                "step": task["current_step"],
                "action": action_type,
                "explanation": explanation
            })
            # Trigger next step in background task
            asyncio.create_task(run_browser_step_logic())
        else:
            task["error"] = f"Action failed: {err}"
            task["is_active"] = False
            task["history"].append({
                "step": task["current_step"],
                "action": "fail",
                "explanation": f"Action execution failed: {err}"
            })
            await agent.close()
            
    except Exception as e:
        task["error"] = str(e)
        task["is_active"] = False
        task["history"].append({
            "step": task["current_step"],
            "action": "fail",
            "explanation": f"Exception executing action: {str(e)}"
        })
        await agent.close()
        
    await notify_clients_browser_update()

# --- BROWSER AGENT API ENDPOINTS ---

class BrowserStartRequest(BaseModel):
    goal: str

class BrowserConfirmRequest(BaseModel):
    confirm: bool

@app.post("/api/browser/start")
async def start_browser_task(req: BrowserStartRequest, token_valid: bool = Depends(verify_auth_token)):
    """Start a new web automation browser task."""
    global active_browser_task
    if active_browser_task["is_active"]:
        return {"success": False, "error": "An active browser task is already running."}
        
    agent = BrowserAgent()
    init_res = await agent.start()
    if not init_res.get("success"):
        return {"success": False, "error": init_res.get("error")}
        
    active_browser_task = {
        "goal": req.goal,
        "current_step": 0,
        "max_steps": 25,
        "agent": agent,
        "pending_action": None,
        "history": [],
        "is_active": True,
        "screenshot_path": None,
        "last_elements": [],
        "last_text": "",
        "last_url": "",
        "error": None,
        "prompt_tokens": 0,
        "candidate_tokens": 0,
        "api_calls": 0,
        "failed_api_calls": 0,
        "estimated_cost_usd": 0.0
    }
    
    active_browser_task["history"].append({
        "step": 0,
        "action": "start",
        "explanation": f"Browser started ({init_res.get('method')}). Goal: {req.goal}"
    })
    
    # Start first step logic in the background
    asyncio.create_task(run_browser_step_logic())
    return {"success": True}

@app.post("/api/browser/confirm")
async def confirm_browser_action(req: BrowserConfirmRequest, token_valid: bool = Depends(verify_auth_token)):
    """Approve or abort a gated browser action."""
    global active_browser_task
    task = active_browser_task
    if not task["is_active"] or not task["pending_action"]:
        return {"success": False, "error": "No pending gated action to confirm."}
        
    pending = task["pending_action"]
    task["pending_action"] = None
    
    if req.confirm:
        # User confirmed -> execute the gated action immediately
        action_type = pending["action_type"]
        target_id = pending["target_id"]
        parameter = pending["parameter"]
        explanation = pending["explanation"]
        
        task["history"].append({
            "step": task["current_step"],
            "action": "gate_approved",
            "explanation": f"User approved action: {explanation}"
        })
        # Execute in background task
        asyncio.create_task(execute_browser_action_helper(action_type, target_id, parameter, explanation))
        return {"success": True, "details": "Action approved, executing..."}
    else:
        # User rejected -> fail the task
        task["is_active"] = False
        task["history"].append({
            "step": task["current_step"],
            "action": "fail",
            "explanation": "User rejected the action. Task aborted."
        })
        if task["agent"]:
            await task["agent"].close()
        await notify_clients_browser_update()
        return {"success": True, "details": "Task aborted by user."}

@app.post("/api/browser/stop")
async def stop_browser_task(token_valid: bool = Depends(verify_auth_token)):
    """Abort the current browser task."""
    global active_browser_task
    if not active_browser_task["is_active"]:
        return {"success": False, "error": "No active browser task to stop."}
        
    active_browser_task["is_active"] = False
    active_browser_task["history"].append({
        "step": active_browser_task["current_step"],
        "action": "aborted",
        "explanation": "Task aborted by user request."
    })
    if active_browser_task["agent"]:
        await active_browser_task["agent"].close()
        
    await notify_clients_browser_update()
    return {"success": True}

@app.get("/api/browser/status")
async def get_browser_status(token_valid: bool = Depends(verify_auth_token)):
    """Retrieve the status of the active browser task."""
    global active_browser_task
    # Read latest screenshot base64 if it exists
    screenshot_b64 = None
    if active_browser_task["screenshot_path"] and os.path.exists(active_browser_task["screenshot_path"]):
        import base64
        try:
            with open(active_browser_task["screenshot_path"], "rb") as img_f:
                screenshot_b64 = base64.b64encode(img_f.read()).decode("utf-8")
        except Exception:
            pass
            
    return {
        "is_active": active_browser_task["is_active"],
        "goal": active_browser_task["goal"],
        "current_step": active_browser_task["current_step"],
        "max_steps": active_browser_task.get("max_steps", 25),
        "pending_action": active_browser_task["pending_action"],
        "history": active_browser_task["history"],
        "error": active_browser_task["error"],
        "url": active_browser_task["last_url"],
        "screenshot": screenshot_b64,
        "last_elements": active_browser_task["last_elements"],
        "last_text": active_browser_task["last_text"],
        "provider": active_browser_task.get("provider", "local"),
        "model": active_browser_task.get("model", "qwen3:1.7b"),
        "is_local": active_browser_task.get("is_local", True),
        "prompt_tokens": active_browser_task.get("prompt_tokens", 0),
        "candidate_tokens": active_browser_task.get("candidate_tokens", 0),
        "api_calls": active_browser_task.get("api_calls", 0),
        "failed_api_calls": active_browser_task.get("failed_api_calls", 0),
        "estimated_cost_usd": round(active_browser_task.get("estimated_cost_usd", 0.0), 6)
    }

# Serve the static files directory at /static
# index.html has been moved to hud.html to prevent raw static route exposure of the page template.
static_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static")
os.makedirs(static_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

if __name__ == "__main__":
    import uvicorn
    # Bind exclusively to 127.0.0.1 (localhost) for security
    uvicorn.run(app, host="127.0.0.1", port=8002)
