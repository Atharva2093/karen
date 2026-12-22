"""Weather, news, web answers, daily briefing and system alerts.

Uses only free services that need no account: Open-Meteo, RSS and
DuckDuckGo instant answers.
"""
import datetime
import json
import time
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET

import google_services

DEFAULT_FEEDS = ["https://feeds.bbci.co.uk/news/rss.xml"]
MAX_BYTES = 1_000_000

_WEATHER = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "overcast", 45: "foggy", 48: "foggy",
            51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 61: "light rain", 63: "rain",
            65: "heavy rain", 71: "light snow", 73: "snow", 75: "heavy snow", 80: "rain showers",
            81: "rain showers", 82: "violent showers", 95: "thunderstorms", 96: "thunderstorms with hail",
            99: "thunderstorms with hail"}


def fetch(url: str) -> bytes:
    if urllib.parse.urlparse(url).scheme not in ("http", "https"):
        raise ValueError(f"Only web addresses can be fetched: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": "KAREN-assistant"})
    with urllib.request.urlopen(request, timeout=8) as response:
        return response.read(MAX_BYTES)


def fetch_json(url: str):
    return json.loads(fetch(url))


def weather(city: str) -> str:
    if not city:
        return "Sir, I don't know your city yet. Say 'set my city to' followed by its name."
    try:
        query = urllib.parse.urlencode({"name": city, "count": 1})
        places = fetch_json(f"https://geocoding-api.open-meteo.com/v1/search?{query}").get("results")
        if not places:
            return f"Sir, I could not find a place called {city}."
        place = places[0]
        query = urllib.parse.urlencode({
            "latitude": place["latitude"], "longitude": place["longitude"],
            "current": "temperature_2m,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max",
            "timezone": "auto", "forecast_days": 1,
        })
        data = fetch_json(f"https://api.open-meteo.com/v1/forecast?{query}")
        current, daily = data["current"], data["daily"]
        sky = _WEATHER.get(current["weather_code"], "mixed conditions")
        return (f"In {place['name']} it is {current['temperature_2m']:.0f}°C and {sky}. "
                f"High {daily['temperature_2m_max'][0]:.0f}°C, low {daily['temperature_2m_min'][0]:.0f}°C, "
                f"{daily['precipitation_probability_max'][0]}% chance of rain.")
    except Exception as error:
        return f"Sir, I could not reach the weather service ({error})."


def headlines(feeds=None, limit: int = 5) -> list:
    titles = []
    for url in feeds or DEFAULT_FEEDS:
        root = ET.fromstring(fetch(url))
        # RSS uses <item>, Atom uses namespaced <entry>
        for node in root.iter():
            if node.tag.rsplit("}", 1)[-1] in ("item", "entry"):
                title = next((c.text for c in node if c.tag.rsplit("}", 1)[-1] == "title" and c.text), None)
                if title:
                    titles.append(title.strip())
    return titles[:limit]


def news(feeds=None) -> str:
    try:
        titles = headlines(feeds)
    except Exception as error:
        return f"Sir, I could not load the news feed ({error})."
    if not titles:
        return "Sir, the news feed returned no headlines."
    return "Today's headlines:\n" + "\n".join(f"{i}. {t}" for i, t in enumerate(titles, 1))


def web_answer(question: str) -> str:
    link = "https://duckduckgo.com/?" + urllib.parse.urlencode({"q": question})
    try:
        query = urllib.parse.urlencode({"q": question, "format": "json", "no_html": 1, "skip_disambig": 1})
        data = fetch_json(f"https://api.duckduckgo.com/?{query}")
    except Exception as error:
        return f"Sir, I could not reach the search service ({error})."
    answer = data.get("AbstractText") or data.get("Answer")
    if not answer:
        answer = next((t["Text"] for t in data.get("RelatedTopics", []) if t.get("Text")), None)
    if answer:
        return str(answer)
    return f"Sir, I have no instant answer for that. Full results: {link}"


def briefing(store, config: dict, stats: dict, now=None) -> str:
    now = now or datetime.datetime.now()
    lines = [f"Here is your briefing for {now:%A, %d %B}."]
    if config.get("weather_city"):
        lines.append(weather(config["weather_city"]))
    if google_services.is_connected():
        lines.append(google_services.calendar_today(now))
        lines.append(google_services.unread_mail(limit=3))
    today = [r for r in store.reminders() if r["due"].startswith(now.date().isoformat())]
    lines.append(f"{len(today)} reminder(s) today" + (": " + "; ".join(r["text"] for r in today) if today else "") + ".")
    todos = store.todos()
    lines.append(f"{len(todos)} open to-do(s)" + (": " + "; ".join(t["text"] for t in todos[:5]) if todos else "") + ".")
    lines.extend(AlertMonitor(cooldown=0).check(stats, now=time.time()))
    return "\n".join(lines)


class AlertMonitor:
    """Turns system statistics into warnings, without repeating them constantly."""

    def __init__(self, cooldown: float = 1800, max_temp: float = 85, low_battery: int = 20, full_disk: int = 90):
        self.cooldown = cooldown
        self.max_temp, self.low_battery, self.full_disk = max_temp, low_battery, full_disk
        self._last = {}

    def check(self, stats: dict, now=None) -> list:
        now = time.time() if now is None else now
        found = {}
        try:
            temp = float(str(stats.get("temperature", "")).replace("°C", ""))
            if temp >= self.max_temp:
                found["temperature"] = f"Sir, the processor is running hot at {temp:.0f}°C."
        except ValueError:
            pass
        battery = stats.get("battery_pct", 0)
        if stats.get("battery_status") == "Discharging" and battery <= self.low_battery:
            found["battery"] = f"Sir, the battery is down to {battery}%."
        if stats.get("disk_pct", 0) >= self.full_disk:
            found["disk"] = f"Sir, the disk is {stats['disk_pct']:.0f}% full."

        due = []
        for key, message in found.items():
            if key not in self._last or now - self._last[key] >= self.cooldown:
                self._last[key] = now
                due.append(message)
        return due
