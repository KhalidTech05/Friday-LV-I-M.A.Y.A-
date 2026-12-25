"""
news_briefing — today's headlines by topic, read from public RSS feeds.

Only headlines and source names are fetched (no article text). Add your own feeds
in ⚙ → PLUGIN SETTINGS ("Extra feeds", comma-separated URLs); they are used for
every topic. A feed that is down is skipped, never fatal.
"""
from __future__ import annotations

import re
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

PLUGIN = {
    "name": "news_briefing",
    "description": (
        "Fetches the latest news headlines for a topic: world, morocco, tech, "
        "business or sports. Use for 'what's the news', 'give me the headlines', "
        "'news about Morocco', 'tech news', 'akhbar l youm'. For a specific story "
        "or a question that needs searching, use web_search instead."
    ),
    "parameters": {
        "type": "OBJECT",
        "properties": {
            "topic": {"type": "STRING", "description": "world, morocco, tech, business or sports (default world)"},
            "count": {"type": "INTEGER", "description": "How many headlines (default 6, max 12)"},
        },
        "required": [],
    },
    "tier": "extra",
}

PLUGIN_SETTINGS = {
    "namespace": "news_briefing",
    "title": "News briefing",
    "fields": [
        {"key": "extra_feeds", "label": "Extra RSS feeds (comma-separated URLs)", "type": "text",
         "default": "", "placeholder": "https://example.com/feed"},
    ],
}

_FEEDS = {
    "world": [("BBC", "https://feeds.bbci.co.uk/news/world/rss.xml"),
              ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml")],
    "morocco": [("Hespress", "https://en.hespress.com/feed"),
                ("Morocco World News", "https://www.moroccoworldnews.com/feed"),
                ("Hespress FR", "https://fr.hespress.com/feed")],
    "tech": [("BBC Tech", "https://feeds.bbci.co.uk/news/technology/rss.xml"),
             ("The Verge", "https://www.theverge.com/rss/index.xml")],
    "business": [("BBC Business", "https://feeds.bbci.co.uk/news/business/rss.xml")],
    "sports": [("BBC Sport", "https://feeds.bbci.co.uk/sport/rss.xml")],
}
_TOPIC_ALIASES = {"maroc": "morocco", "moroccan": "morocco", "technology": "tech", "sport": "sports",
                  "economy": "business", "finance": "business", "general": "world", "international": "world",
                  "news": "world", "": "world"}


def _titles(url: str, limit: int) -> list[str]:
    import requests
    r = requests.get(url, timeout=8, headers={"User-Agent": "Mozilla/5.0 (MAYA news)"})
    r.raise_for_status()
    root = ET.fromstring(r.content)
    out = []
    # RSS <item><title> and Atom <entry><title>
    for node in list(root.iter("item")) + [e for e in root.iter() if e.tag.endswith("}entry")]:
        for child in node:
            if child.tag.split("}")[-1] == "title" and (child.text or "").strip():
                t = re.sub(r"\s+", " ", child.text).strip()
                out.append(t)
                break
        if len(out) >= limit:
            break
    return out


def run(parameters: dict, player=None, session_memory=None) -> str:
    topic = (parameters.get("topic") or "").strip().lower()
    topic = _TOPIC_ALIASES.get(topic, topic)
    if topic not in _FEEDS:
        topic = "world"
    try:
        count = max(1, min(12, int(parameters.get("count") or 6)))
    except (TypeError, ValueError):
        count = 6

    feeds = list(_FEEDS[topic])
    try:
        from memory.config_manager import get_plugin_config
        for u in str(get_plugin_config("news_briefing").get("extra_feeds", "")).split(","):
            u = u.strip()
            if u.startswith("http"):
                feeds.append(("Custom", u))
    except Exception:
        pass

    per_feed = max(2, -(-count // max(1, len(feeds))) + 1)

    def grab(f):
        try:
            return f[0], _titles(f[1], per_feed)
        except Exception:
            return f[0], []

    with ThreadPoolExecutor(max_workers=min(6, len(feeds))) as ex:
        results = list(ex.map(grab, feeds))

    # interleave so one source does not dominate the briefing
    lines, seen = [], set()
    for i in range(per_feed):
        for src, titles in results:
            if i < len(titles) and titles[i].lower() not in seen and len(lines) < count:
                seen.add(titles[i].lower())
                lines.append(f"{titles[i]} ({src})")
    if not lines:
        return "Sir, I could not reach any news source right now. Check the internet connection."
    return f"Top {topic} headlines: " + " | ".join(lines)
