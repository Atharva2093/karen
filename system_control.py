import subprocess
import shutil
import psutil
import time
import os
import re
import datetime
import shlex

from paths import APPROVED_APPS_PATH

IN_FLATPAK = os.path.exists("/.flatpak-info")

def run_command(command_args, timeout=5):
    """Run a system command and return the exit code, stdout, and stderr."""
    try:
        actual_args = list(command_args) if isinstance(command_args, (list, tuple)) else command_args
        
        # Escape Flatpak container sandbox if active
        if IN_FLATPAK:
            if isinstance(actual_args, list):
                actual_args = ["flatpak-spawn", "--host"] + actual_args
            else:
                # String command
                escaped = actual_args.replace("'", "'\\''")
                actual_args = f"flatpak-spawn --host bash -c '{escaped}'"
                
        # Run command with a timeout to avoid hangs
        result = subprocess.run(
            actual_args, 
            stdout=subprocess.PIPE, 
            stderr=subprocess.PIPE, 
            text=True, 
            timeout=timeout,
            shell=isinstance(actual_args, str)
        )
        return {
            "success": result.returncode == 0,
            "exit_code": result.returncode,
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip()
        }
    except subprocess.TimeoutExpired:
        return {
            "success": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Command execution timed out after {timeout} seconds."
        }
    except Exception as e:
        return {
            "success": False,
            "exit_code": -1,
            "stdout": "",
            "stderr": f"Error running command: {str(e)}"
        }

def host_which(binary):
    """Check if a binary exists on the host system, escaping sandbox if needed."""
    if IN_FLATPAK:
        try:
            res = subprocess.run(
                ["flatpak-spawn", "--host", "which", binary],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                timeout=2
            )
            return res.returncode == 0
        except Exception:
            return False
    return shutil.which(binary) is not None

class SystemController:
    @staticmethod
    def get_volume():
        """Get volume using wpctl (standard on PipeWire / Fedora 44)."""
        if host_which("wpctl"):
            res = run_command(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"])
            if res["success"]:
                # Matches format like: Volume: 0.45 or Volume: 0.45 [MUTED]
                match = re.search(r"Volume:\s+([0-9.]+)(?:\s+\[(MUTED)\])?", res["stdout"])
                if match:
                    vol = int(float(match.group(1)) * 100)
                    vol = min(max(vol, 0), 100)  # Clamp volume level strictly between 0 and 100
                    muted = match.group(2) == "MUTED"
                    return {"volume": vol, "muted": muted}
        return {"volume": 0, "muted": False, "error": "wpctl not found or failed"}

    @staticmethod
    def set_volume(action):
        """Set volume. Action can be '+5%', '-5%', 'mute', 'unmute', or a number 0-100."""
        if not host_which("wpctl"):
            return {"success": False, "error": "wpctl not found"}

        if action == "mute":
            res = run_command(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "1"])
        elif action == "unmute":
            res = run_command(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"])
        elif action == "toggle":
            res = run_command(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"])
        else:
            # Check if it's relative change e.g. +5% or -5%
            rel_match = re.match(r"^([+-]?\d+)%?$", str(action))
            if rel_match:
                val = rel_match.group(1)
                
                # Fetch current volume to safely apply relative clamp
                curr_info = SystemController.get_volume()
                curr_vol = curr_info.get("volume", 0)
                
                if val.startswith("+") or val.startswith("-"):
                    # Calculate new clamped volume instead of letting wpctl overflow
                    delta = int(val)
                    new_vol = min(max(curr_vol + delta, 0), 100)
                else:
                    # Absolute percentage
                    new_vol = min(max(int(val), 0), 100)
                
                vol_float = new_vol / 100.0
                res = run_command(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{vol_float:.2f}"])
            else:
                return {"success": False, "error": f"Invalid volume action: {action}"}
        
        return {
            "success": res["success"],
            "stdout": res["stdout"],
            "stderr": res["stderr"],
            "current": SystemController.get_volume()
        }

    @staticmethod
    def get_brightness():
        """Get backlight brightness percentage using brightnessctl."""
        if host_which("brightnessctl"):
            res = run_command(["brightnessctl", "g"])
            max_res = run_command(["brightnessctl", "m"])
            if res["success"] and max_res["success"]:
                try:
                    curr = int(res["stdout"])
                    max_val = int(max_res["stdout"])
                    percent = int((curr / max_val) * 100)
                    return {"brightness": percent}
                except ValueError:
                    pass
        return {"brightness": 0, "error": "brightnessctl not found or failed"}

    @staticmethod
    def set_brightness(action):
        """Set screen brightness. Action can be '+10%', '-10%', or a number 0-100."""
        if not host_which("brightnessctl"):
            return {"success": False, "error": "brightnessctl not found"}

        action_str = str(action)
        if action_str.startswith("+") or action_str.startswith("-"):
            val = action_str.strip("%")
            direction = "+" if action_str.startswith("+") else "-"
            res = run_command(["brightnessctl", "set", f"{abs(int(val))}%{direction}"])
        else:
            try:
                val = int(action_str.strip("%"))
                val = min(max(val, 1), 100)
                res = run_command(["brightnessctl", "set", f"{val}%"])
            except ValueError:
                return {"success": False, "error": f"Invalid brightness action: {action}"}

        return {
            "success": res["success"],
            "stdout": res["stdout"],
            "stderr": res["stderr"],
            "current": SystemController.get_brightness()
        }

    @staticmethod
    def media_control(action):
        """Control media playback using playerctl."""
        if not host_which("playerctl"):
            return {"success": False, "error": "playerctl not found"}
        
        valid_actions = ["play-pause", "play", "pause", "next", "previous", "stop"]
        if action not in valid_actions:
            return {"success": False, "error": f"Invalid media action: {action}"}
            
        res = run_command(["playerctl", action])
        return res

    @staticmethod
    def get_now_playing():
        """Retrieve current now playing title and artist using playerctl."""
        if not host_which("playerctl"):
            return {"title": "IDLE", "artist": "NO ACTIVE TRACK"}
        
        # Get playback status first
        status_res = run_command(["playerctl", "status"])
        if not status_res["success"] or "Playing" not in status_res["stdout"]:
            return {"title": "IDLE", "artist": "NO ACTIVE TRACK"}
            
        title_res = run_command(["playerctl", "metadata", "title"])
        artist_res = run_command(["playerctl", "metadata", "artist"])
        
        title = title_res["stdout"].strip() if title_res["success"] else "Unknown Track"
        artist = artist_res["stdout"].strip() if artist_res["success"] else "Unknown Artist"
        
        # Clean default strings
        if not title:
            title = "Unknown Track"
        if not artist:
            artist = "Unknown Artist"
            
        return {"title": title, "artist": artist}

    @staticmethod
    def lock_screen():
        """Lock the screen. Supports GNOME desktop lock commands."""
        # Try Gnome Shell lock via dbus
        gnome_dbus = (
            "dbus-send --type=method_call --dest=org.gnome.ScreenSaver "
            "/org/gnome/ScreenSaver org.gnome.ScreenSaver.Lock"
        )
        res = run_command(gnome_dbus)
        if res["success"]:
            return {"success": True, "method": "gnome-dbus"}
            
        # Try loginctl lock-session (standard systemd lock)
        res = run_command(["loginctl", "lock-session"])
        if res["success"]:
            return {"success": True, "method": "loginctl"}
            
        # Try gnome-screensaver-command
        if host_which("gnome-screensaver-command"):
            res = run_command(["gnome-screensaver-command", "-l"])
            if res["success"]:
                return {"success": True, "method": "gnome-screensaver"}

        return {"success": False, "error": "Failed to lock screen (unsupported desktop environment or tools missing)"}

    @staticmethod
    def suspend_system():
        """Suspend the system (sleep mode)."""
        res = run_command(["loginctl", "suspend"])
        if res["success"]:
            return {"success": True, "method": "loginctl"}
        res = run_command(["systemctl", "suspend"])
        return res

    APP_ALIASES = {
        "spotify": ["spotify", "spot", "spotify client"],
        "code": ["code", "vscode", "vs code", "visual studio code", "vsc", "vs-code"],
        "browser": [
            "browser", "web browser", "chrome", "google chrome", "google-chrome",
            "google-chrome-stable", "chromium", "chromium-browser", "chromium web browser",
            "firefox", "mozilla firefox"
        ],
        "terminal": [
            "terminal", "console", "ptyxis", "gnome-terminal", "gnome terminal",
            "command line", "shell", "bash"
        ],
        "files": ["files", "file manager", "nautilus", "file explorer", "folder", "my files"],
        "settings": [
            "settings", "system settings", "gnome-control-center", "control center", "preferences"
        ],
        "whatsapp": ["whatsapp", "whatsie", "whats app"],
    }

    @staticmethod
    def normalize_app_name(app_str: str) -> str:
        """Normalize conversational/spoken app requests to canonical application names."""
        if not app_str:
            return ""
        s = app_str.strip().lower()
        
        # Remove leading action triggers
        s = re.sub(r"^(?:open|launch|start|run|bring up|switch to|go to|execute)\s+(?:the\s+)?", "", s)
        # Remove trailing words
        s = re.sub(r"\s+(?:app|application|program|window|please|for me)$", "", s).strip()
        
        # Exact alias matching
        for canonical, aliases in SystemController.APP_ALIASES.items():
            if s == canonical or s in aliases:
                return canonical
                
        return s

    @staticmethod
    def is_app_allowed(app_str: str) -> bool:
        """Check if an app (or normalized name) is in the allowlist or approved_apps.json."""
        norm = SystemController.normalize_app_name(app_str)
        if norm in ("browser", "chrome", "code", "files", "terminal", "settings", "spotify", "whatsapp"):
            return True
        
        approved_apps_path = APPROVED_APPS_PATH
        if os.path.exists(approved_apps_path):
            try:
                import json
                with open(approved_apps_path, "r") as f:
                    approved_data = json.load(f)
                    if norm.lower() in [k.lower() for k in approved_data.keys()]:
                        return True
            except Exception:
                pass
        return False

    @staticmethod
    def launch_app(app):
        """Launch an application or open a URL.
        Enforces a strict allowlist of 5 apps plus approved_apps.json and validates URLs to prevent shell injections.
        """
        from urllib.parse import urlparse
        import json
        app = app.strip()
        
        # 1. Validate and Open URL if it is a web address
        if app.startswith("http://") or app.startswith("https://"):
            try:
                parsed_url = urlparse(app)
                if parsed_url.scheme in ('http', 'https') and parsed_url.netloc:
                    if re.match(r"^[a-zA-Z0-9\-._~:/?#\[\]@!$&'()*+,;%=]+$", app):
                        args = ["flatpak-spawn", "--host", "xdg-open", app] if IN_FLATPAK else ["xdg-open", app]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return {"success": True, "action": f"opened url: {app}"}
            except Exception as e:
                return {"success": False, "error": f"Invalid URL structure: {str(e)}"}
            return {"success": False, "error": f"Blocked URL due to safety constraints: {app}"}

        # 2. Strict app allowlist validation with alias normalization
        APP_ALLOWLIST = {
            "browser": "flatpak run com.google.Chrome",
            "google-chrome": "flatpak run com.google.Chrome",
            "google-chrome-stable": "flatpak run com.google.Chrome",
            "chrome": "flatpak run com.google.Chrome",
            "google chrome": "flatpak run com.google.Chrome",
            "chromium": "chromium-browser",
            "chromium-browser": "chromium-browser",
            "chromium web browser": "chromium-browser",
            "firefox": "firefox",
            "terminal": "ptyxis",
            "ptyxis": "ptyxis",
            "console": "ptyxis",
            "gnome-terminal": "ptyxis",
            "files": "nautilus --new-window",
            "nautilus": "nautilus --new-window",
            "file manager": "nautilus --new-window",
            "code": "flatpak run com.visualstudio.code",
            "vscode": "flatpak run com.visualstudio.code",
            "vs code": "flatpak run com.visualstudio.code",
            "visual studio code": "flatpak run com.visualstudio.code",
            "settings": "gnome-control-center",
            "gnome-control-center": "gnome-control-center",
            "spotify": "flatpak run com.spotify.Client",
            "whatsapp": "whatsapp",
            "whatsie": "whatsie"
        }

        # Load approved apps and merge into allowlist
        approved_apps_path = APPROVED_APPS_PATH
        if os.path.exists(approved_apps_path):
            try:
                with open(approved_apps_path, "r") as f:
                    approved_data = json.load(f)
                    for k, v in approved_data.items():
                        APP_ALLOWLIST[k.lower()] = v
            except Exception:
                pass

        normalized_app = SystemController.normalize_app_name(app)
        app_lower = normalized_app.lower()
        if app_lower in APP_ALLOWLIST:
            binary = APP_ALLOWLIST[app_lower]
            parts = shlex.split(binary)
            exec_binary = parts[0]
            
            # If flatpak command is explicitly registered in approved apps
            if exec_binary == "flatpak":
                args = ["flatpak-spawn", "--host"] + parts if IN_FLATPAK else parts
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"success": True, "action": f"launched application: {binary}"}

            # Direct host binary execution
            if host_which(exec_binary):
                args = ["flatpak-spawn", "--host"] + parts if IN_FLATPAK else parts
                subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                return {"success": True, "action": f"launched application: {binary}"}
            else:
                # Browser resolution fallback (Flatpak Chrome -> Native Chrome/Chromium -> Playwright)
                if app_lower in ("browser", "google-chrome", "google-chrome-stable", "chrome", "google chrome", "chromium", "chromium-browser", "firefox") or "chrome" in binary or "chromium" in binary:
                    flatpak_chrome_check = run_command(["flatpak", "info", "com.google.Chrome"])
                    if flatpak_chrome_check.get("success"):
                        args = ["flatpak-spawn", "--host", "flatpak", "run", "com.google.Chrome"] if IN_FLATPAK else ["flatpak", "run", "com.google.Chrome"]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return {"success": True, "action": "launched application flatpak: com.google.Chrome"}

                    browser_candidates = ["chromium-browser", "chromium", "google-chrome", "google-chrome-stable", "firefox"]
                    detected_browser = None
                    for candidate in browser_candidates:
                        if host_which(candidate):
                            detected_browser = candidate
                            break
                    if not detected_browser:
                        try:
                            from playwright.sync_api import sync_playwright
                            with sync_playwright() as pw:
                                pw_exec = pw.chromium.executable_path
                                if os.path.exists(pw_exec):
                                    detected_browser = pw_exec
                        except Exception:
                            pass
                    if not detected_browser and host_which("xdg-open"):
                        detected_browser = "xdg-open http://127.0.0.1:8002"
                    if detected_browser:
                        b_parts = detected_browser.split()
                        args = ["flatpak-spawn", "--host"] + b_parts if IN_FLATPAK else b_parts
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return {"success": True, "action": f"launched application browser: {detected_browser}"}

                # Code resolution fallback (Flatpak VS Code)
                if binary == "code" or app_lower in ("code", "vs code", "vscode", "visual studio code"):
                    flatpak_check = run_command(["flatpak", "info", "com.visualstudio.code"])
                    if flatpak_check.get("success"):
                        args = ["flatpak-spawn", "--host", "flatpak", "run", "com.visualstudio.code"] if IN_FLATPAK else ["flatpak", "run", "com.visualstudio.code"]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return {"success": True, "action": "launched application flatpak: com.visualstudio.code"}

                # Spotify fallback (Flatpak Spotify)
                if binary == "spotify" or app_lower == "spotify":
                    flatpak_spotify = run_command(["flatpak", "info", "com.spotify.Client"])
                    if flatpak_spotify.get("success"):
                        args = ["flatpak-spawn", "--host", "flatpak", "run", "com.spotify.Client"] if IN_FLATPAK else ["flatpak", "run", "com.spotify.Client"]
                        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                        return {"success": True, "action": "launched application flatpak: com.spotify.Client"}

                return {"success": False, "error": f"Allowed app binary '{binary}' not found in system path"}

        # 3. Check if it's installed but unapproved
        discovered = SystemController.discover_apps()
        discovered_match = None
        for d in discovered:
            if d["name"].lower() == app_lower or d["exec"].split()[0].lower() == app_lower:
                discovered_match = d
                break
                
        if discovered_match:
            return {
                "success": False,
                "is_unapproved": True,
                "app_name": discovered_match["name"],
                "error": f"App '{discovered_match['name']}' is installed but not approved yet. Please approve it in the Settings panel."
            }

        return {"success": False, "error": f"Permission Denied: App '{app}' is not in the system controls allowlist."}

    @staticmethod
    def discover_apps():
        """Scan standard Linux app registration directories for installed applications."""
        import os
        import re
        
        directories = [
            "/usr/share/applications",
            os.path.expanduser("~/.local/share/applications")
        ]
        
        discovered = {}
        
        for directory in directories:
            if not os.path.isdir(directory):
                continue
            for filename in os.listdir(directory):
                if not filename.endswith(".desktop"):
                    continue
                filepath = os.path.join(directory, filename)
                try:
                    name = None
                    exec_cmd = None
                    is_desktop_entry = False
                    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                        for line in f:
                            line = line.strip()
                            if line == '[Desktop Entry]':
                                is_desktop_entry = True
                                continue
                            if line.startswith('[') and line.endswith(']'):
                                is_desktop_entry = False
                            if is_desktop_entry:
                                if line.startswith('Name='):
                                    if not name:
                                        name = line.split('=', 1)[1].strip()
                                elif line.startswith('Exec='):
                                    if not exec_cmd:
                                        exec_cmd = line.split('=', 1)[1].strip()
                    
                    if name and exec_cmd:
                        exec_clean = re.sub(r'%[fFuUiIcdenmstv]', '', exec_cmd).strip()
                        key = name.lower()
                        if key not in discovered:
                            discovered[key] = {
                                "name": name,
                                "exec": exec_clean
                            }
                except Exception:
                    pass
                    
        return sorted(list(discovered.values()), key=lambda x: x["name"])

    @staticmethod
    def search_files(pattern):
        """Search the 5 allowed directories for files matching pattern."""
        import os
        import subprocess
        
        home = os.path.expanduser("~")
        allowed_dirs = [
            os.path.join(home, "Documents"),
            os.path.join(home, "Downloads"),
            os.path.join(home, "Desktop"),
            os.path.join(home, "Pictures"),
            os.path.join(home, "college")
        ]
        
        allowed_dirs = [d for d in allowed_dirs if os.path.isdir(d)]
        results = []
        
        # Try plocate first if available on host
        if host_which("plocate"):
            try:
                args = ["flatpak-spawn", "--host", "plocate", "-i", pattern] if IN_FLATPAK else ["plocate", "-i", pattern]
                res = subprocess.run(args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=3)
                if res.returncode == 0:
                    for line in res.stdout.splitlines():
                        path = line.strip()
                        for allowed in allowed_dirs:
                            try:
                                if os.path.commonpath([allowed, path]) == allowed:
                                    if os.path.isfile(path):
                                        results.append(path)
                                        break
                            except ValueError:
                                pass
            except Exception:
                pass
                
        results = list(set(results))
        
        # Fallback to os.walk if plocate is not available or returned nothing
        if not results:
            for root_dir in allowed_dirs:
                for root, dirs, files in os.walk(root_dir):
                    dirs[:] = [d for d in dirs if not d.startswith('.')]
                    for file in files:
                        if file.startswith('.'):
                            continue
                        if pattern.lower() in file.lower():
                            results.append(os.path.join(root, file))
                            
        results = sorted(list(set(results)))
        return results

    @staticmethod
    def open_file(filepath):
        """Open a file via xdg-open on the host system."""
        if not os.path.exists(filepath):
            return {"success": False, "error": f"File does not exist: {filepath}"}
            
        home = os.path.expanduser("~")
        allowed_dirs = [
            os.path.join(home, "Documents"),
            os.path.join(home, "Downloads"),
            os.path.join(home, "Desktop"),
            os.path.join(home, "Pictures"),
            os.path.join(home, "college")
        ]
        
        is_allowed = False
        for allowed in allowed_dirs:
            try:
                if os.path.commonpath([allowed, filepath]) == allowed:
                    is_allowed = True
                    break
            except ValueError:
                pass
                
        if not is_allowed:
            return {"success": False, "error": f"Security Block: File path '{filepath}' is outside allowed search directories."}
            
        args = ["flatpak-spawn", "--host", "xdg-open", filepath] if IN_FLATPAK else ["xdg-open", filepath]
        subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return {"success": True, "action": f"opened file: {filepath}"}

    # --- NEW LAPTOP CONTROLS (PHASE 2) ---

    @staticmethod
    def get_battery_info():
        """Read battery capacity and status from host power supply sysfs."""
        try:
            cap_path = "/sys/class/power_supply/BAT0/capacity"
            stat_path = "/sys/class/power_supply/BAT0/status"
            
            if IN_FLATPAK:
                cap_res = run_command(["cat", cap_path])
                stat_res = run_command(["cat", stat_path])
                if cap_res["success"] and stat_res["success"]:
                    return {
                        "percent": int(cap_res["stdout"].strip()),
                        "status": stat_res["stdout"].strip()
                    }
            else:
                if os.path.exists(cap_path) and os.path.exists(stat_path):
                    with open(cap_path, "r") as f:
                        cap = f.read().strip()
                    with open(stat_path, "r") as f:
                        stat = f.read().strip()
                    return {
                        "percent": int(cap),
                        "status": stat
                    }
        except Exception:
            pass
        return {"percent": 0, "status": "Unknown", "error": "Battery BAT0 not found"}

    @staticmethod
    def get_power_profile():
        """Get current GNOME power profile."""
        if host_which("powerprofilesctl"):
            res = run_command(["powerprofilesctl", "get"])
            if res["success"]:
                return {"profile": res["stdout"].strip()}
        return {"profile": "Unknown", "error": "powerprofilesctl not found"}

    @staticmethod
    def set_power_profile(profile):
        """Set GNOME power profile (performance, balanced, power-saver)."""
        if not host_which("powerprofilesctl"):
            return {"success": False, "error": "powerprofilesctl not found"}
        
        valid = ["performance", "balanced", "power-saver"]
        if profile not in valid:
            return {"success": False, "error": f"Invalid profile: {profile}"}
            
        res = run_command(["powerprofilesctl", "set", profile])
        return {"success": res["success"], "profile": profile, "error": res["stderr"]}

    @staticmethod
    def get_wifi_info():
        """Get Wi-Fi radio status and active connection SSID via nmcli."""
        if host_which("nmcli"):
            radio_res = run_command(["nmcli", "radio", "wifi"])
            ssid_res = run_command("nmcli -t -f active,ssid dev wifi")
            
            radio = radio_res["stdout"].strip() if radio_res["success"] else "Unknown"
            ssid = "Disconnected"
            
            if ssid_res["success"]:
                for line in ssid_res["stdout"].splitlines():
                    if line.startswith("yes:"):
                        ssid = line.split(":", 1)[1]
                        break
            return {"status": radio, "ssid": ssid}
        return {"status": "Unknown", "ssid": "N/A", "error": "nmcli not found"}

    @staticmethod
    def set_wifi_status(action):
        """Toggle Wi-Fi radio on/off."""
        if not host_which("nmcli"):
            return {"success": False, "error": "nmcli not found"}
        
        if action == "toggle":
            action = "off" if SystemController.get_wifi_info().get("status") == "enabled" else "on"
        if action not in ["on", "off"]:
            return {"success": False, "error": "Invalid action, must be 'on' or 'off'"}
            
        res = run_command(["nmcli", "radio", "wifi", action])
        return {"success": res["success"], "error": res["stderr"]}

    @staticmethod
    def get_bluetooth_info():
        """Get Bluetooth status via bluetoothctl."""
        if host_which("bluetoothctl"):
            res = run_command(["bluetoothctl", "show"])
            if res["success"]:
                match = re.search(r"Powered:\s+(yes|no)", res["stdout"])
                if match:
                    status = "on" if match.group(1) == "yes" else "off"
                    return {"status": status}
        return {"status": "Unknown", "error": "bluetoothctl not found or failed"}

    @staticmethod
    def set_bluetooth_status(action):
        """Toggle Bluetooth power on/off."""
        if not host_which("bluetoothctl"):
            return {"success": False, "error": "bluetoothctl not found"}
            
        if action == "toggle":
            action = "off" if SystemController.get_bluetooth_info().get("status") == "on" else "on"
        if action not in ["on", "off"]:
            return {"success": False, "error": "Invalid action, must be 'on' or 'off'"}
            
        res = run_command(["bluetoothctl", "power", action])
        return {"success": res["success"], "error": res["stderr"]}

    @staticmethod
    def get_clipboard():
        """Get clipboard text via wl-paste (Wayland)."""
        if host_which("wl-paste"):
            res = run_command(["wl-paste", "-n"])
            if res["success"]:
                return {"text": res["stdout"]}
            return {"text": "", "error": res["stderr"]}
        return {"text": "", "error": "wl-paste not found"}

    @staticmethod
    def set_clipboard(text):
        """Set clipboard text via wl-copy (Wayland)."""
        if host_which("wl-copy"):
            try:
                args = ["flatpak-spawn", "--host", "wl-copy"] if IN_FLATPAK else ["wl-copy"]
                p = subprocess.Popen(args, stdin=subprocess.PIPE, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
                p.communicate(input=text)
                return {"success": True}
            except Exception as e:
                return {"success": False, "error": str(e)}
        return {"success": False, "error": "wl-copy not found"}

    @staticmethod
    def take_screenshot():
        """Take screen shot via XDG Desktop Portal Screenshot method and save to Pictures/Screenshots."""
        import os
        import datetime
        import uuid
        import shutil
        from urllib.parse import urlparse
        
        home = os.path.expanduser("~")
        screenshots_dir = os.path.join(home, "Pictures", "Screenshots")
        run_command(["mkdir", "-p", screenshots_dir])
        
        timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
        filename = f"screenshot_{timestamp}.png"
        dest_filepath = os.path.join(screenshots_dir, filename)
        
        try:
            import dbus
            import dbus.mainloop.glib
            from gi.repository import GLib
            
            # Setup DBus mainloop
            dbus.mainloop.glib.DBusGMainLoop(set_as_default=True)
            bus = dbus.SessionBus()
            
            token = "jarvis_" + uuid.uuid4().hex[:10]
            loop = GLib.MainLoop()
            
            result_data = {
                "success": False,
                "error": "Request timed out or cancelled by user",
                "uri": None
            }
            
            def on_response(response_code, results):
                if response_code == 0:
                    result_data["success"] = True
                    result_data["uri"] = str(results.get("uri", ""))
                    result_data["error"] = None
                else:
                    result_data["success"] = False
                    result_data["error"] = f"Portal returned error code: {response_code}"
                loop.quit()
                
            desktop = bus.get_object('org.freedesktop.portal.Desktop', '/org/freedesktop/portal/desktop')
            portal = dbus.Interface(desktop, 'org.freedesktop.portal.Screenshot')
            
            # Request non-interactive screenshot
            options = {
                "interactive": dbus.Boolean(False),
                "handle_token": dbus.String(token)
            }
            
            request_path = portal.Screenshot("", options)
            
            bus.add_signal_receiver(
                on_response,
                signal_name="Response",
                dbus_interface="org.freedesktop.portal.Request",
                path=request_path
            )
            
            # Set a 20-second timeout for user permission prompt
            def on_timeout():
                result_data["success"] = False
                result_data["error"] = "User authorization timed out"
                loop.quit()
                return False
                
            GLib.timeout_add(20000, on_timeout)
            loop.run()
            
            if result_data["success"] and result_data["uri"]:
                # Parse the file URI and move it to Screenshots folder
                parsed = urlparse(result_data["uri"])
                src_path = os.path.abspath(parsed.path)
                if os.path.exists(src_path):
                    shutil.copy2(src_path, dest_filepath)
                    try:
                        os.remove(src_path)
                    except Exception:
                        pass
                    return {"success": True, "path": dest_filepath, "filename": filename}
                else:
                    return {"success": False, "error": f"Screenshot file not found at path: {src_path}"}
            else:
                return {"success": False, "error": result_data["error"]}
                
        except Exception as e:
            return {"success": False, "error": f"DBus Portal Screenshot failed: {str(e)}"}

    @staticmethod
    def send_notification(title, message):
        """Send desktop notification via notify-send."""
        if host_which("notify-send"):
            res = run_command(["notify-send", "-a", "KAREN", title, message])
            return {"success": res["success"]}
        return {"success": False, "error": "notify-send not found"}

    @staticmethod
    def get_top_processes():
        """Query top 5 processes by CPU and Memory using psutil."""
        try:
            import time
            processes = []
            # Gather all processes and get baseline CPU
            for proc in psutil.process_iter(['pid', 'name', 'memory_percent']):
                try:
                    # Establish baseline
                    proc.cpu_percent()
                    processes.append(proc)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            
            # Sleep briefly to allow CPU usage measurement
            time.sleep(0.2)
            
            cpu_processes = []
            mem_processes = []
            for proc in processes:
                try:
                    cpu = proc.cpu_percent()
                    mem = proc.info.get('memory_percent') or 0.0
                    name = proc.info.get('name') or "Unknown"
                    pid = proc.info.get('pid')
                    
                    # Ignore 0.0% CPU processes to filter out idle kernel threads/tasks
                    if cpu > 0.0:
                        cpu_processes.append((name, pid, cpu))
                    mem_processes.append((name, pid, mem))
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    pass
            
            # Sort and select top 5
            cpu_processes.sort(key=lambda x: x[2], reverse=True)
            mem_processes.sort(key=lambda x: x[2], reverse=True)
            
            top_cpu = cpu_processes[:5]
            top_mem = mem_processes[:5]
            
            # Fallback if no active processes > 0% CPU found
            if not top_cpu:
                for proc in processes[:5]:
                    try:
                        top_cpu.append((proc.info['name'], proc.info['pid'], 0.0))
                    except Exception:
                        pass
            
            cpu_lines = [f"{name} (PID: {pid}): {cpu:.1f}% CPU" for name, pid, cpu in top_cpu]
            mem_lines = [f"{name} (PID: {pid}): {mem:.1f}% Mem" for name, pid, mem in top_mem]
            
            return {
                "success": True,
                "cpu": cpu_lines,
                "memory": mem_lines
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    @staticmethod
    def get_dnd_status():
        """Get DND (Do Not Disturb) GNOME notifications setting."""
        res = run_command(["gsettings", "get", "org.gnome.desktop.notifications", "show-banners"])
        if res["success"]:
            val = res["stdout"].strip().lower()
            dnd_active = val == "false"
            return {"dnd": dnd_active}
        return {"dnd": False, "error": res["stderr"]}

    @staticmethod
    def set_dnd_status(action):
        """Set DND notifications setting on/off."""
        if action == "toggle":
            action = "off" if SystemController.get_dnd_status().get("dnd") else "on"
        if action not in ["on", "off"]:
            return {"success": False, "error": "Invalid action, must be 'on' or 'off'"}
        val = "false" if action == "on" else "true"
        res = run_command(["gsettings", "set", "org.gnome.desktop.notifications", "show-banners", val])
        return {"success": res["success"], "dnd": action == "on", "error": res["stderr"]}

    # --- END LAPTOP CONTROLS ---

    @staticmethod
    def get_system_stats():
        """Retrieve real-time system stats (CPU, Memory, Disk, Temperature, Uptime)."""
        cpu_pct = psutil.cpu_percent(interval=None)
        cpu_cores = psutil.cpu_count()
        
        mem = psutil.virtual_memory()
        mem_pct = mem.percent
        mem_used_gb = mem.used / (1024 ** 3)
        mem_total_gb = mem.total / (1024 ** 3)
        
        if IN_FLATPAK:
            df_res = run_command(["df", "/", "-B", "1"])
            disk_pct = 0
            disk_used_gb = 0.0
            disk_total_gb = 0.0
            if df_res["success"]:
                lines = df_res["stdout"].splitlines()
                if len(lines) > 1:
                    parts = lines[1].split()
                    if len(parts) > 4:
                        try:
                            disk_total_gb = int(parts[1]) / (1024 ** 3)
                            disk_used_gb = int(parts[2]) / (1024 ** 3)
                            disk_pct = int(parts[4].strip('%'))
                        except ValueError:
                            pass
        else:
            disk = psutil.disk_usage('/')
            disk_pct = disk.percent
            disk_used_gb = disk.used / (1024 ** 3)
            disk_total_gb = disk.total / (1024 ** 3)

        temp = None
        temps = psutil.sensors_temperatures()
        if temps:
            for sensor_name in ['coretemp', 'acpitz', 'cpu_thermal']:
                if sensor_name in temps:
                    sensor_list = temps[sensor_name]
                    if sensor_list:
                        temp = sensor_list[0].current
                        break
            if temp is None:
                for sensor_name, sensor_list in temps.items():
                    if sensor_list:
                        temp = sensor_list[0].current
                        break

        uptime_str = "0m"
        if IN_FLATPAK:
            up_res = run_command(["cat", "/proc/uptime"])
            if up_res["success"]:
                try:
                    uptime_seconds = float(up_res["stdout"].split()[0])
                    hours, remainder = divmod(int(uptime_seconds), 3600)
                    minutes, seconds = divmod(remainder, 60)
                    uptime_str = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m {seconds}s"
                except Exception:
                    pass
        else:
            boot_time = psutil.boot_time()
            uptime_seconds = time.time() - boot_time
            hours, remainder = divmod(int(uptime_seconds), 3600)
            minutes, seconds = divmod(remainder, 60)
            uptime_str = f"{hours}h {minutes}m" if hours > 0 else f"{minutes}m {seconds}s"

        vol_info = SystemController.get_volume()
        bright_info = SystemController.get_brightness()
        
        bat_info = SystemController.get_battery_info()
        wifi_info = SystemController.get_wifi_info()
        bt_info = SystemController.get_bluetooth_info()
        dnd_info = SystemController.get_dnd_status()
        media_info = SystemController.get_now_playing()

        return {
            "cpu_pct": cpu_pct,
            "cpu_cores": cpu_cores,
            "mem_pct": mem_pct,
            "mem_used": f"{mem_used_gb:.1f} GB",
            "mem_total": f"{mem_total_gb:.1f} GB",
            "disk_pct": disk_pct,
            "disk_used": f"{disk_used_gb:.1f} GB",
            "disk_total": f"{disk_total_gb:.1f} GB",
            "temperature": f"{temp:.1f}°C" if temp is not None else "N/A",
            "uptime": uptime_str,
            "volume": vol_info.get("volume", 0),
            "muted": vol_info.get("muted", False),
            "brightness": bright_info.get("brightness", 0),
            "battery_pct": bat_info.get("percent", 0),
            "battery_status": bat_info.get("status", "Unknown"),
            "wifi_status": wifi_info.get("status", "Unknown"),
            "wifi_ssid": wifi_info.get("ssid", "Disconnected"),
            "bluetooth_status": bt_info.get("status", "Unknown"),
            "dnd_active": dnd_info.get("dnd", False),
            "now_playing": media_info,
            "timestamp": time.time()
        }
