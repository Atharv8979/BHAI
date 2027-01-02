"""Web search and YouTube tools — off until the user opts in."""

import webbrowser
from urllib.parse import quote_plus

from core import settings


def enabled():
    return bool(settings.get("web_enabled", False))


def web_search(query: str):
    """Open a Google search in the browser."""
    if not enabled():
        return "Web tools are switched off. Turn them on in Settings."
    webbrowser.open("https://www.google.com/search?q=" + quote_plus(query))
    return "Opened search."


def youtube(query: str):
    """Open a YouTube search for songs or videos."""
    if not enabled():
        return "Web tools are switched off. Turn them on in Settings."
    webbrowser.open("https://www.youtube.com/results?search_query=" + quote_plus(query))
    return "Opened YouTube."
