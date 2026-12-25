"""
prayer_times — awqat as-salat (prayer times) for any city, with "next prayer".

Source: the free Aladhan API (no key). Default city is Casablanca, Morocco, using
the Moroccan Ministry of Habous calculation method (method 21). Change the city,
country or method in ⚙ → PLUGIN SETTINGS.
"""
from __future__ import annotations

import time
from datetime import datetime, timedelta

PLUGIN = {
    "name": "prayer_times",
    "description": (
        "Gives Islamic prayer times (Fajr, Sunrise, Dhuhr, Asr, Maghrib, Isha) for "
        "today and tells how long until the next prayer. Use for 'when is Maghrib', "
        "'awqat salat', 'what time is Fajr', 'next prayer', 'مواقيت الصلاة'. "
        "Defaults to the city saved in settings; pass city/country only if the user "
        "names another place."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "prayer": {"type": "STRING",
                       "description": "fajr, sunrise, dhuhr, asr, maghrib, isha, next, or all (default: all)"},
            "city": {"type": "STRING", "description": "Optional city override, e.g. Rabat"},
            "country": {"type": "STRING", "description": "Optional country override, e.g. Morocco"},
        },
        "required": [],
    },
    "tier": "extra",
}

PLUGIN_SETTINGS = {
    "namespace": "prayer_times",
    "title": "Prayer times",
    "fields": [
        {"key": "city", "label": "City", "type": "text", "default": "Casablanca"},
        {"key": "country", "label": "Country", "type": "text", "default": "Morocco"},
        {"key": "method", "label": "Calculation method id (21 = Morocco)", "type": "text", "default": "21"},
    ],
}

_ORDER = ["Fajr", "Sunrise", "Dhuhr", "Asr", "Maghrib", "Isha"]
_CACHE: dict = {}   # (city, country, method, date) -> (timings, tz, stamp)


def _cfg() -> dict:
    try:
        from memory.config_manager import get_plugin_config
        return get_plugin_config("prayer_times")
    except Exception:
        return {}


def _fetch(city: str, country: str, method: str, day: datetime):
    key = (city.lower(), country.lower(), method, day.strftime("%d-%m-%Y"))
    hit = _CACHE.get(key)
    if hit and time.time() - hit[2] < 6 * 3600:
        return hit[0], hit[1]
    import requests
    url = f"https://api.aladhan.com/v1/timingsByCity/{day.strftime('%d-%m-%Y')}"
    r = requests.get(url, params={"city": city, "country": country, "method": method}, timeout=10)
    r.raise_for_status()
    data = r.json().get("data") or {}
    timings = {k: str(v).split()[0] for k, v in (data.get("timings") or {}).items() if k in _ORDER}
    if not timings:
        raise ValueError("no timings in response")
    tz = (data.get("meta") or {}).get("timezone", "")
    _CACHE[key] = (timings, tz, time.time())
    return timings, tz


def _now(tz: str) -> datetime:
    """Current wall-clock time in the city's zone, falling back to this PC's clock."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo(tz)).replace(tzinfo=None)
    except Exception:
        return datetime.now()


def _at(day: datetime, hhmm: str) -> datetime:
    h, m = hhmm.split(":")[:2]
    return day.replace(hour=int(h), minute=int(m), second=0, microsecond=0)


def _human(delta: timedelta) -> str:
    mins = max(0, int(delta.total_seconds() // 60))
    h, m = divmod(mins, 60)
    if h and m:
        return f"{h} hour{'s' if h != 1 else ''} and {m} minute{'s' if m != 1 else ''}"
    if h:
        return f"{h} hour{'s' if h != 1 else ''}"
    return f"{m} minute{'s' if m != 1 else ''}"


def run(parameters: dict, player=None, session_memory=None) -> str:
    cfg = _cfg()
    city = (parameters.get("city") or cfg.get("city") or "Casablanca").strip()
    country = (parameters.get("country") or cfg.get("country") or "Morocco").strip()
    method = str(cfg.get("method") or "21").strip() or "21"
    want = (parameters.get("prayer") or "all").strip().lower()
    try:
        today = datetime.now()
        timings, tz = _fetch(city, country, method, today)
        now = _now(tz)

        names = {n.lower(): n for n in _ORDER}
        if want in names:
            n = names[want]
            t = _at(now, timings[n])
            state = "has passed" if t < now else f"is in {_human(t - now)}"
            return f"{n} in {city} is at {timings[n]} today, and it {state}."

        # next prayer (Sunrise is not a prayer, so it is skipped)
        nxt = None
        for n in _ORDER:
            if n == "Sunrise":
                continue
            t = _at(now, timings[n])
            if t > now:
                nxt = (n, t)
                break
        if nxt is None:
            tomorrow = now + timedelta(days=1)
            tt, _ = _fetch(city, country, method, tomorrow)
            nxt = ("Fajr", _at(tomorrow, tt["Fajr"]))
        n, t = nxt
        tail = f"The next prayer is {n} at {t.strftime('%H:%M')}, in {_human(t - now)}."
        if want == "next":
            return f"{tail} (City: {city}.)"
        lines = ", ".join(f"{k} {timings[k]}" for k in _ORDER)
        return f"Prayer times in {city} today: {lines}. {tail}"
    except Exception as e:
        return (f"Sir, I could not get prayer times for {city} right now "
                f"(check the internet connection or the city name): {e}")
