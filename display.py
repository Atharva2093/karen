"""Change the resolution of a single monitor on GNOME Wayland, with auto-revert."""
import re
import threading

from system_control import host_which, run_command

_TRANSFORMS = ("normal", "90", "180", "270", "flipped", "flipped-90", "flipped-180", "flipped-270")
_lock = threading.Lock()
_pending = None  # (timer, plan) while a change awaits "keep resolution"


def read_state():
    """Ask Mutter for monitors, modes and layout."""
    import dbus
    bus = dbus.SessionBus()
    proxy = bus.get_object("org.gnome.Mutter.DisplayConfig", "/org/gnome/Mutter/DisplayConfig")
    return dbus.Interface(proxy, "org.gnome.Mutter.DisplayConfig").GetCurrentState()


def _single_monitor():
    if not host_which("gdctl"):
        raise RuntimeError("gdctl is not installed (it ships with GNOME 48 and later)")
    _, monitors, logical, _ = read_state()
    if len(monitors) != 1:
        raise RuntimeError("changing resolution is only supported with exactly one monitor connected")
    spec, modes, _ = monitors[0]
    current = next((m for m in modes if "is-current" in m[6]), None)
    if current is None or not logical:
        raise RuntimeError("the current display mode could not be read")
    return str(spec[0]), modes, current, float(logical[0][2]), int(logical[0][3])


def resolutions() -> str:
    try:
        _, modes, current, _, _ = _single_monitor()
    except Exception as error:
        return f"Sir, {error}."
    sizes = sorted({(int(m[1]), int(m[2])) for m in modes}, reverse=True)
    listed = ", ".join(f"{w}x{h}" for w, h in sizes[:8])
    return f"Current resolution is {current[1]}x{current[2]}. Available: {listed}."


def plan(resolution: str) -> dict:
    """Work out what a resolution change would do, without doing it."""
    match = re.fullmatch(r"(\d{3,5}) ?(?:x|by) ?(\d{3,5})", resolution.lower().strip())
    if not match:
        return {"error": f"'{resolution}' is not a resolution"}
    try:
        connector, modes, current, scale, transform = _single_monitor()
    except Exception as error:
        return {"error": str(error)}
    width, height = int(match.group(1)), int(match.group(2))
    wanted = [m for m in modes if int(m[1]) == width and int(m[2]) == height]
    if not wanted:
        return {"error": f"this monitor has no {width}x{height} mode"}
    best = max(wanted, key=lambda m: float(m[3]))
    # Keep the current scale only if the new mode supports it
    supported = [float(s) for s in best[5]]
    keep_scale = scale if any(abs(scale - s) < 0.1 for s in supported) else float(best[4])
    return {"connector": connector, "mode": str(best[0]), "previous": str(current[0]),
            "scale": keep_scale, "previous_scale": scale, "transform": _TRANSFORMS[transform]}


def _set(connector, mode, scale, transform, verify=False):
    args = ["gdctl", "set"] + (["--verify"] if verify else [])
    args += ["--logical-monitor", "--primary", "--scale", f"{scale:g}", "--transform", transform,
             "--monitor", connector, "--mode", mode]
    return run_command(args, timeout=15)


def apply(change: dict, revert_after: float = 20) -> dict:
    """Apply a plan temporarily. It reverts unless keep() is called in time."""
    global _pending
    revert()
    target = (change["connector"], change["mode"], change["scale"], change["transform"])
    for verify in (True, False):
        res = _set(*target, verify=verify)
        if not res["success"]:
            return {"success": False, "error": res["stderr"]}
    with _lock:
        timer = threading.Timer(revert_after, revert)
        timer.daemon = True
        _pending = (timer, change)
        timer.start()
    return {"success": True}


def _take():
    global _pending
    with _lock:
        entry, _pending = _pending, None
    if entry:
        entry[0].cancel()
    return entry


def keep() -> bool:
    return _take() is not None


def revert() -> bool:
    entry = _take()
    if entry is None:
        return False
    change = entry[1]
    return _set(change["connector"], change["previous"], change["previous_scale"], change["transform"])["success"]
