"""App registry, fuzzy Spanish matching, and the deep-link resolvers
calibrated on the aquaman (Xiaomi Mi TV Stick) set on 23 Oct 2026:

- YouTube:  /results?search_query= opens the results with the first item
            focused; DPAD_CENTER plays it.  /watch?v=<id> plays directly.
- Netflix:  /watch/<id> enters the title (shows the profile picker on a
            cold start, then plays).  No search URL exists, so names are
            turned into title ids with a lite.duckduckgo.com lookup.
- Spotify:  https://open.spotify.com/search/<terms> cold-starts the app,
            runs the search and starts playing the top result - works on
            a free account, no Web API token needed.
"""
import difflib
import json
import os
import re
import urllib.parse
import urllib.request

PKG = {
    "netflix": "com.netflix.ninja",
    "youtube": "com.google.android.youtube.tv",
    "spotify": "com.spotify.tv.android",
    "disneyplus": "com.disney.disneyplus",
    "stremio": "com.stremio.one",
    "ymusic": "com.google.android.youtube.tvmusic",
    "play": "com.android.vending",
    "settings": "com.android.tv.settings",
}

# text a user may type (already lowercase/unaccented elsewhere) -> package
ALIASES = {
    "netflix": "netflix", "ne t lix": "netflix",
    "youtube": "youtube", "yt": "youtube", "utub": "youtube",
    "spotify": "spotify", "spoti": "spotify", "musica": "spotify",
    "disney": "disneyplus", "disneyplus": "disneyplus", "disney plus": "disneyplus", "disney+": "disneyplus",
    "stremio": "stremio",
    "play": "play", "play store": "play", "descargar": "play",
    "ajustes": "settings", "configuracion": "settings", "settings": "settings",
}


def _flat(text):
    """Lowercase and strip accents so 'música' matches 'musica'."""
    out = text.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u")):
        out = out.replace(a, b)
    return out


def fuzzy_package(text):
    """'spotify' | 'ver actor en netflix' -> best package guess, '' if none."""
    low = _flat(text)
    for alias, target in ALIASES.items():
        if alias in low:
            return PKG[target]
    # whole-text close match against the spoken app names only
    from difflib import get_close_matches
    spoken = list(ALIASES) + ["disney plus", "youtube music"]
    words = re.split(r"[\s,]+", low)
    for w in [low] + [x for x in words if len(x) >= 4]:
        hits = get_close_matches(w, spoken, n=1, cutoff=0.75)
        if hits:
            hit = ALIASES.get(hits[0], "")
            if hit:
                return PKG[hit]
            if hits[0] == "disney plus":
                return PKG["disneyplus"]
            if hits[0] == "youtube music":
                return PKG["ymusic"]
    return ""


def netflix_title_id(title, timeout=8):
    """Look up the Netflix title id for a name via DuckDuckGo lite; '' if not found."""
    q = urllib.parse.quote(f'{title} site:netflix.com/title')
    url = f"https://lite.duckduckgo.com/lite/?q={q}"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        html = urllib.request.urlopen(req, timeout=timeout).read().decode("utf-8", "replace")
    except Exception:
        return ""
    hits = re.findall(r"netflix\.com/title/(\d+)", html)
    return hits[0] if hits else ""


def disney_search_url(text):
    return "https://www.disneyplus.com/search?q=" + urllib.parse.quote(text)


def youtube_search_url(text):
    return "https://www.youtube.com/results?search_query=" + urllib.parse.quote(text)


def youtube_watch_url(video_id):
    return "https://www.youtube.com/watch?v=" + video_id


def spotify_search_url(text):
    return "https://open.spotify.com/search/" + urllib.parse.quote(text)


def play_store_search_url(text):
    return "market://search?q=" + urllib.parse.quote(text) + "&c=apps"
