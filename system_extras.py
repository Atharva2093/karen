"""Phase 7 controls: per-app volume, keyboard light, displays, cleanup, updates."""
import glob
import json
import os
import re
import time

from system_control import host_which, run_command

# Regenerable caches only. Never documents, downloads or the trash.
CLEANUP_DIRS = (".cache/thumbnails", ".cache/pip")
CLEANUP_MIN_AGE_DAYS = 7


def _streams():
    res = run_command(["pactl", "-f", "json", "list", "sink-inputs"])
    if not res["success"]:
        return []
    try:
        return [{"index": s["index"], "name": s.get("properties", {}).get("application.name", "Unknown")}
                for s in json.loads(res["stdout"])]
    except (ValueError, KeyError, TypeError):
        return []


def list_app_volumes() -> str:
    if not host_which("pactl"):
        return "Sir, pactl is not installed, so I cannot see per-application audio."
    names = sorted({s["name"] for s in _streams()})
    return "Applications playing audio: " + ", ".join(names) if names else "Sir, nothing is playing audio."


def set_app_volume(app: str, level: str) -> dict:
    """level is '40%', '+10%', '-10%', 'mute' or 'unmute'."""
    if not host_which("pactl"):
        return {"success": False, "error": "pactl not found"}
    if level not in ("mute", "unmute") and not re.fullmatch(r"[+-]?\d{1,3}%", level):
        return {"success": False, "error": f"Invalid volume: {level}"}
    matches = [s for s in _streams() if app.lower() in s["name"].lower()]
    if not matches:
        return {"success": False, "error": f"No audio stream from '{app}'"}
    for stream in matches:
        index = str(stream["index"])
        if level in ("mute", "unmute"):
            res = run_command(["pactl", "set-sink-input-mute", index, "1" if level == "mute" else "0"])
        else:
            res = run_command(["pactl", "set-sink-input-volume", index, level])
        if not res["success"]:
            return {"success": False, "error": res["stderr"]}
    return {"success": True, "app": matches[0]["name"]}


def set_keyboard_backlight(level: str) -> dict:
    """level is '50%', '+25%' or '-25%'."""
    match = re.fullmatch(r"([+-]?)(\d{1,3})%", level)
    if not match:
        return {"success": False, "error": f"Invalid level: {level}"}
    devices = glob.glob("/sys/class/leds/*kbd_backlight*")
    if not devices or not host_which("brightnessctl"):
        return {"success": False, "error": "No controllable keyboard backlight found"}
    sign, value = match.groups()
    target = f"{value}%{sign}" if sign else f"{value}%"
    res = run_command(["brightnessctl", "-d", os.path.basename(devices[0]), "set", target])
    return {"success": res["success"], "error": res["stderr"]}


def display_info() -> str:
    found = []
    for status_file in sorted(glob.glob("/sys/class/drm/card*-*/status")):
        folder = os.path.dirname(status_file)
        with open(status_file) as f:
            if f.read().strip() != "connected":
                continue
        with open(os.path.join(folder, "modes")) as f:
            mode = f.readline().strip() or "unknown mode"
        found.append(f"{os.path.basename(folder).split('-', 1)[1]} (preferred {mode})")
    if not found:
        return "Sir, I could not detect any connected display."
    return "Connected displays: " + ", ".join(found) + ". Say 'open display settings' to change the layout."


def _cleanup_roots(home):
    return [os.path.realpath(os.path.join(home, d)) for d in CLEANUP_DIRS]


def scan_cleanup(home: str = None) -> dict:
    """Dry run: list what cleanup would delete."""
    home = home or os.path.expanduser("~")
    cutoff = time.time() - CLEANUP_MIN_AGE_DAYS * 86400
    files, total = [], 0
    for root in _cleanup_roots(home):
        for folder, _, names in os.walk(root):
            for name in names:
                path = os.path.join(folder, name)
                if os.path.islink(path):
                    continue
                try:
                    info = os.stat(path)
                except OSError:
                    continue
                if info.st_mtime < cutoff:
                    files.append(path)
                    total += info.st_size
    return {"files": sorted(files), "bytes": total}


def run_cleanup(files: list, home: str = None) -> dict:
    home = home or os.path.expanduser("~")
    roots = _cleanup_roots(home)
    removed = freed = 0
    for path in files:
        real = os.path.realpath(path)
        if not any(real.startswith(root + os.sep) for root in roots):
            continue
        try:
            size = os.path.getsize(real)
            os.remove(real)
        except OSError:
            continue
        removed, freed = removed + 1, freed + size
    return {"removed": removed, "bytes": freed}


def check_updates() -> str:
    if not host_which("dnf"):
        return "Sir, dnf is not available on this system."
    res = run_command(["dnf", "check-update", "-q"], timeout=90)
    if res["exit_code"] == 0:
        return "Sir, your system is up to date."
    if res["exit_code"] != 100:
        return f"Sir, the update check failed: {res['stderr'] or 'unknown error'}"
    packages = []
    for line in res["stdout"].splitlines():
        if line.startswith("Obsoleting"):
            break
        parts = line.split()
        if len(parts) == 3 and "." in parts[0]:
            packages.append(parts[0].rsplit(".", 1)[0])
    preview = ", ".join(packages[:5])
    return f"Sir, {len(packages)} update(s) are available: {preview}{'...' if len(packages) > 5 else ''}"
