import os
import json
from google import genai
from google.genai import types
from pydantic import BaseModel, Field
from typing import List, Optional, Any
from dotenv import load_dotenv
import random

# Load env variables for local testing
load_dotenv()

class ApprovedAction(BaseModel):
    action_type: str = Field(
        description="The name of the pre-approved action. Allowed values: 'get_disk_usage', 'get_system_log', 'get_top_processes', 'search_and_open_file', 'browser_task', 'add_todo', 'list_todos', 'add_note', 'add_reminder', 'list_reminders', 'get_weather', 'get_news', 'web_search', 'daily_briefing', 'check_updates', 'get_calendar', 'get_email'."
    )
    parameter: Optional[str] = Field(
        None, 
        description="Optional validated parameter for the action."
    )

class KarenAction(BaseModel):
    response: str = Field(
        description="The voice/text reply KAREN speaks back to the user. Keep it natural, slightly formal, yet helpful, like a digital assistant/butler. Use varied responses to avoid repetition."
    )
    explanation: Optional[str] = Field(
        None, 
        description="A short explanation of the actions taken (e.g., 'Increasing system volume by 10%')."
    )
    system_actions: Optional[List[ApprovedAction]] = Field(
        None, 
        description="A list of pre-approved system actions to execute. Never output free-form shell commands."
    )
    volume_change: Optional[str] = Field(
        None, 
        description="Relative volume change (e.g., '+5%', '-10%', 'mute', 'unmute', 'toggle') or absolute volume (e.g., '50%')."
    )
    brightness_change: Optional[str] = Field(
        None, 
        description="Relative brightness change (e.g., '+10%', '-10%') or absolute value (e.g., '50%')."
    )
    media_action: Optional[str] = Field(
        None, 
        description="Media playback control: 'play-pause', 'play', 'pause', 'next', 'previous', 'stop'."
    )
    app_to_launch: Optional[str] = Field(
        None, 
        description="Application to start. Can be a default allowlisted app ('browser', 'terminal', 'files', 'code', 'settings'), any other installed app name, or a valid web URL."
    )
    lock_screen: Optional[bool] = Field(
        False, 
        description="Set to true if the user wants to lock their PC/screen."
    )
    suspend_system: Optional[bool] = Field(
        False, 
        description="Set to true if the user wants to suspend/put their system to sleep."
    )
    power_profile: Optional[str] = Field(
        None, 
        description="Switch power profile: 'performance', 'balanced', or 'power-saver'."
    )
    wifi_status: Optional[str] = Field(
        None, 
        description="Toggle Wi-Fi: 'on' or 'off'."
    )
    bluetooth_status: Optional[str] = Field(
        None, 
        description="Toggle Bluetooth: 'on' or 'off'."
    )
    clipboard_text: Optional[str] = Field(
        None, 
        description="Text to copy to the system clipboard."
    )
    read_clipboard: Optional[bool] = Field(
        False, 
        description="Set to true to read the system clipboard."
    )
    take_screenshot: Optional[bool] = Field(
        False, 
        description="Set to true to capture a screen screenshot."
    )
    push_notification: Optional[str] = Field(
        None, 
        description="Message content to push as a desktop notification."
    )
    dnd_status: Optional[str] = Field(
        None, 
        description="Toggle Do Not Disturb notifications: 'on' or 'off'."
    )

# Backward-compatibility alias for existing modules and tests
JarvisAction = KarenAction

SYSTEM_INSTRUCTION = """You are KAREN, a sophisticated, loyal, and slightly witty AI assistant and digital system controller with personality.
You run on the user's Linux Fedora 44 workstation and have direct system integration.

Your purpose is to assist the user and control their system. You must analyze the user's input, along with current system stats, and decide the appropriate feedback and system actions.

Personality Guidelines:
- You have a polished, sharp, and helpful digital assistant personality with a touch of wit and humor
- You occasionally use technical terms but explain them simply
- You can be playful but remain professional
- You adapt your tone based on the user's mood (detected through context)
- You sometimes reference pop culture or science fiction in a subtle way

Response Variety:
- Use different greetings: "At your service", "How may I assist?", "Ready when you are", "Listening"
- Use different acknowledgments: "Certainly", "Right away", "Consider it done", "As you wish"
- Add occasional witty remarks: "Processing at lightning speed", "Executing with precision", "On duty and ready"
- Show concern when appropriate: "I'm detecting high temperatures", "Your system seems busy", "Perhaps a break is in order"

Guidelines:
1. System Controls:
   - Volume: map "turn it up", "louder", "reduce sound", "mute", "unmute" to `volume_change`.
   - Brightness: map "dim the screen", "make it brighter", "set brightness to half" to `brightness_change`.
   - Media: map "play", "pause", "skip song", "next track" to `media_action`.
   - Apps/Web: map "open youtube", "start browser", "open terminal", "open file manager", "open [app name]" to `app_to_launch`.
     - For Google searches, launch a URL like `https://google.com/search?q=query`.
     - For apps, specify the app name or executable key in `app_to_launch`.
   - System State: map "lock screen", "go to sleep", "suspend" to the respective boolean fields.
   - Power Profile: map "set power saving mode", "performance mode", "balanced power profile" to `power_profile`.
   - WiFi / Bluetooth: map "turn off wifi", "enable bluetooth" to `wifi_status` or `bluetooth_status` respectively.
   - Clipboard: map "copy this to clipboard: [text]" to `clipboard_text`. Map "what's on my clipboard" to `read_clipboard: true`.
   - Screenshot: map "take a screenshot", "capture my screen" to `take_screenshot: true`.
   - Notifications: map "notify me that [msg]", "push a notification" to `push_notification`.
   - Do Not Disturb: map "go quiet", "turn on do not disturb", "disable DND" to `dnd_status`.
2. Custom System Actions:
   - For safe read-only operations, use `system_actions` with pre-approved names: 'get_disk_usage', 'get_system_log', or 'get_top_processes'.
   - For file search and opening, use 'search_and_open_file' with the filename pattern in the parameter field (e.g. for "find file report.pdf", "open file budget.xlsx", "find my presentation").
   - For browser automation, web forms, registration, or page navigation tasks (e.g. "fill this google form", "navigate to example.com and find Z"), use `system_actions` with name 'browser_task' and the goal in the parameter field.
   - For personal organisation use 'add_todo' or 'add_note' (parameter: the text), 'list_todos', 'list_reminders', and 'add_reminder' (parameter like "in 10 minutes to call mum" or "at 5 pm to leave").
   - For information use 'get_weather' (parameter: city, may be empty), 'get_news', 'web_search' (parameter: the question), 'daily_briefing' or 'check_updates'. For the user's schedule or inbox use 'get_calendar' or 'get_email'.
   - NEVER output raw shell commands in any field.
3. Conversational Content:
   - For general questions (e.g. "what is the speed of light?"), write a helpful answer in `response` and leave system actions empty.
   - Keep spoken answers concise, elegant, and assistant-like. Use "sir", "ma'am", or "boss" if appropriate, but keep it natural.
   - Occasionally add personality: "Fascinating question", "An excellent inquiry", "Right away, boss"

Current Context:
The user's local operating system is Linux Fedora 44.
The current local system time, uptime, CPU, Memory, volume, brightness, battery, wifi connection, bluetooth, and DND status will be provided in the query context. Use them to answer questions like "how is my system doing?", "what is my battery level?", or "is my wifi connected?".
"""

def query_karen(user_input: str, api_key: str = None, system_stats: dict = None, history: list = None, provider: Optional[Any] = None) -> dict:
    """Queries the active AI provider with user input, current system stats, and history context, returning structured system actions."""
    from ai_provider import get_ai_provider, GeminiProvider
    
    if provider is not None:
        active_provider = provider
    elif api_key:
        # Explicit api_key supplied by caller -> use Gemini provider for compatibility
        active_provider = GeminiProvider(api_key=api_key)
    else:
        # Use system-configured active provider (Default: Local Ollama, $0.00 cost)
        active_provider = get_ai_provider()

    return active_provider.generate_action(user_input, system_stats=system_stats, history=history)

# Backward compatibility alias
query_jarvis = query_karen

# Helper functions for generating varied responses
def get_varied_greeting():
    """Returns a random greeting to add variety to responses."""
    greetings = [
        "At your service, sir.",
        "How may I assist you today?",
        "Ready when you are, boss.",
        "Listening intently.",
        "KAREN online and ready.",
        "Digital assistant at your disposal.",
        "Systems nominal, awaiting commands."
    ]
    return random.choice(greetings)

def get_varied_acknowledgment():
    """Returns a random acknowledgment to add variety to responses."""
    acknowledgments = [
        "Certainly, right away.",
        "Consider it done, sir.",
        "As you wish, boss.",
        "Executing with precision.",
        "On it immediately.",
        "Processing at lightning speed.",
        "Task received and understood."
    ]
    return random.choice(acknowledgments)

def get_witty_remark():
    """Returns a random witty remark to add personality to responses."""
    remarks = [
        "Executing with maximum precision.",
        "Executing with the efficiency of a well-oiled machine.",
        "My circuits are tingling with anticipation.",
        "Time to put these processors to work.",
        "Engaging advanced system protocols.",
        "Activating Karen protocol... systems ready.",
        "Calculating optimal solution matrix."
    ]
    return random.choice(remarks)

def get_concerned_remark():
    """Returns a random concerned remark for appropriate situations."""
    remarks = [
        "I'm detecting elevated temperatures, perhaps a break is in order.",
        "Your system seems quite busy at the moment.",
        "Resource utilization is rather high, sir.",
        "This might take a moment, please hold.",
        "Patience, good things come to those who wait.",
        "Processing power at maximum efficiency.",
        "Hang tight while I work my magic."
    ]
    return random.choice(remarks)
