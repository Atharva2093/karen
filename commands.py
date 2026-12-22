"""Deterministic commands for the local features, so no model call is needed."""
import datetime
import re

import display
import google_services
import info_services
import system_extras
from productivity import parse_when

_WHEN = r"(in \d+ (?:second|sec|minute|min|hour|hr|day)s?|at \d{1,2}(?::\d{2})? ?(?:a\.?m\.?|p\.?m\.?)?)"
_TODO = r"(?:to[- ]?do)(?: list)?s?"


def _reply(response, **extra):
    return {"response": response, **extra}


def _private(response):
    """Personal or third-party text: kept out of model history and cloud speech."""
    return _reply(response, private=True)


def _add_reminder(store, text, when, now):
    due = parse_when(when, now)
    if due is None:
        return _reply("Sir, I did not understand that time. Try 'in 10 minutes' or 'at 5 pm'.")
    number = store.add_reminder(text, due)
    return _reply(f"Reminder {number} set for {due:%H:%M on %d %B}: {text}.")


def _list(rows, empty, title, line):
    return _reply(title + "\n" + "\n".join(line(r) for r in rows)) if rows else _reply(empty)


def handle(query: str, store, config: dict, stats: dict = None, now: datetime.datetime = None):
    """Return a reply dict for a recognised command, otherwise None."""
    now = now or datetime.datetime.now()
    text = query.strip().rstrip(".?!")
    q = text.lower()

    def match(pattern):
        return re.fullmatch(pattern, text, re.IGNORECASE)

    # Reminders and timers
    if m := match(rf"remind me {_WHEN} (?:to |that |about )?(.+)"):
        return _add_reminder(store, m.group(2), m.group(1), now)
    if m := match(rf"remind me (?:to |that |about )?(.+?) {_WHEN}"):
        return _add_reminder(store, m.group(1), m.group(2), now)
    if m := match(r"(?:set|start) (?:a )?timer for (\d+ (?:second|sec|minute|min|hour|hr)s?)"):
        return _add_reminder(store, f"Timer for {m.group(1)} finished", f"in {m.group(1)}", now)
    if match(r"(?:list|show|what are)(?: me)?(?: my)? reminders"):
        return _list(store.reminders(), "You have no reminders, sir.", "Your reminders:",
                     lambda r: f"{r['id']}. {r['text']} ({r['due'].replace('T', ' ')[:16]})")
    if m := match(r"(?:cancel|delete|remove) reminder (\d+)"):
        ok = store.cancel_reminder(int(m.group(1)))
        return _reply("Reminder cancelled." if ok else "Sir, there is no such reminder.")

    # To-do list
    if m := match(rf"add (.+) to (?:my |the )?{_TODO}") or match(rf"(?:add|new) {_TODO} (.+)"):
        number = store.add_todo(m.group(1))
        return _reply(f"Added as to-do {number}: {m.group(1)}.")
    if match(rf"(?:list|show|read|what'?s on|what is on|what are)(?: me)?(?: my| the)? {_TODO}"):
        return _list(store.todos(), "Your to-do list is empty, sir.", "Your to-do list:",
                     lambda t: f"{t['id']}. {t['text']}")
    if m := match(rf"(?:complete|finish|done|delete|remove) {_TODO} (\d+)"):
        ok = store.complete_todo(int(m.group(1)))
        return _reply("Marked as done, sir." if ok else "Sir, there is no such to-do.")

    # Notes
    if m := match(r"(?:take|make|add) (?:a )?note(?: that|:)? (.+)") or match(r"note that (.+)"):
        store.add_note(m.group(1), now)
        return _reply("Noted, sir.")
    if match(r"(?:read|show|list)(?: me)?(?: my)? notes"):
        return _private(store.read_notes() or "You have no notes, sir.")

    # Information
    if m := match(r"set (?:my )?(?:weather )?city (?:to )?(.+)"):
        return _reply(f"Your city is now {m.group(1)}.", settings={"weather_city": m.group(1)})
    if m := match(r"(?:what'?s |what is |how'?s |how is )?(?:the )?weather(?: like)?(?: today)?(?: (?:in|for) (.+))?"):
        return _reply(info_services.weather(m.group(1) or config.get("weather_city", "")))
    if match(r"(?:(?:show|read|get|tell)(?: me)? )?(?:the )?(?:latest )?(?:news|headlines)(?: today)?"):
        return _private(info_services.news(config.get("news_feeds")))
    if m := match(r"(?:search the web|web search|search online|look up)(?: for)? (.+)"):
        return _private(info_services.web_answer(m.group(1)))
    if match(r"(?:(?:give me )?(?:my |the )?(?:daily |morning )?briefing|brief me)"):
        return _private(info_services.briefing(store, config, stats or {}, now))

    # Google (read-only)
    if match(r"(?:(?:what'?s|what is|show|read|check)(?: me)?(?: on)? )?(?:my )?(?:calendar|schedule|agenda)(?: today| for today)?"):
        return _private(google_services.calendar_today(now))
    if match(r"(?:(?:check|read|show)(?: me)? (?:my )?|any (?:new |unread )?)(?:e-?mails?|mail|inbox)"):
        return _private(google_services.unread_mail())

    # Display resolution
    if match(r"(?:list|show)(?: me)?(?: the)?(?: screen| display)? resolutions|what(?:'s| is) my (?:screen )?resolution"):
        return _reply(display.resolutions())
    if m := match(r"(?:set|change)(?: the| my)?(?: screen| display)? resolution (?:to )?(.+)"):
        change = display.plan(m.group(1))
        if "error" in change:
            return _reply(f"Sir, {change['error']}.")
        return _reply(f"I can switch from {change['previous']} to {change['mode']}. It reverts after 20 seconds "
                      "unless you say 'keep resolution'. Shall I proceed?", confirm="resolution", payload=change)
    if q == "keep resolution":
        return _reply("Keeping the new resolution, sir." if display.keep() else "Sir, there is no change to keep.")
    if q == "revert resolution":
        return _reply("Resolution restored." if display.revert() else "Sir, there is no change to revert.")

    # System extras
    if m := match(r"(?:set )?(\w[\w .-]*?) volume (?:to )?(\d{1,3})%?"):
        app = m.group(1).removeprefix("set ").strip()
        if app.lower() not in ("set", "the", "system", "master"):
            res = system_extras.set_app_volume(app, f"{m.group(2)}%")
            # No such audio stream: the words were probably not an app name
            if res["success"]:
                return _reply(f"{res['app']} volume set to {m.group(2)}%.")
    if m := match(r"(mute|unmute) (?!(?:the )?(?:system|audio|volume|sound)$)([\w .-]+)"):
        res = system_extras.set_app_volume(m.group(2), m.group(1).lower())
        if res["success"]:
            return _reply(f"{res['app']} {m.group(1).lower()}d.")
    if match(r"(?:list|show) (?:app|application) volumes?|what(?:'s| is) playing audio"):
        return _reply(system_extras.list_app_volumes())
    if m := match(r"(?:set )?keyboard (?:backlight|light) (?:to )?(\d{1,3})%?"):
        res = system_extras.set_keyboard_backlight(f"{m.group(1)}%")
        return _reply(f"Keyboard backlight at {m.group(1)}%." if res["success"] else f"Sir, {res['error']}.")
    if q in ("keyboard light on", "keyboard light off", "keyboard backlight on", "keyboard backlight off"):
        res = system_extras.set_keyboard_backlight("100%" if q.endswith("on") else "0%")
        return _reply("Done, sir." if res["success"] else f"Sir, {res['error']}.")
    if match(r"(?:show |list )?(?:my )?(?:display|monitor)s?(?: info| information)?"):
        return _reply(system_extras.display_info())
    if match(r"(?:clean ?up|free up)(?: (?:my |the )?(?:disk|disk space|space|cache|temp files))"):
        report = system_extras.scan_cleanup()
        if not report["files"]:
            return _reply("There is nothing to clean up, sir.")
        size = report["bytes"] / 1_048_576
        return _reply(f"I can delete {len(report['files'])} cached file(s), freeing {size:.1f} MB. "
                      "Shall I proceed?", confirm="cleanup", payload=report["files"])
    if match(r"(?:check|are there)(?: for)?(?: any)?(?: system)? updates(?: available)?"):
        return _reply(system_extras.check_updates())
    return None
