"""Command parser: takes what you type in Spanish, returns actions.

Supported:
    abre netflix | abre stranger things en netflix
    reproduce x en spotify/youtube   (plain 'reproduce x' -> spotify)
    reproduce high potential en disney como Ana   (profile: 'como' / 'con perfil' / 'perfil')
    play disney "high potential" -u Ana            (same, terminal style; 'open' = abre)
    perfiles disney Ana Luis Sofi                 (profile order on screen, saved once)
    busca x en youtube
    vol + | vol - | vol 12 | mute
    home | atras | power | apaga | enciende | mute
    instala <app>
"""
import re
import shlex
import time

from . import apps


def _strip_accents(text):
    out = text.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        out = out.replace(a, b)
    return out


class Command:
    kind = None      # 'launch' | 'search' | 'play' | 'volume' | 'mute' | 'power' | 'home' | 'back' | 'install' | 'profiles' | 'unknown'
    target = None    # package, when relevant
    query = None     # text to search / play
    level = None     # volume level
    message = None   # anything the UI should show while doing it
    profile = None   # profile name for apps with a "who is watching" screen
    names = None     # 'perfiles' command: profile names in screen order

    def __init__(self, **fields):
        for k, v in fields.items():
            setattr(self, k, v)


APP_WORDS = {"spotify": "spotify", "youtube": "youtube", "netflix": "netflix", "stremio": "stremio",
             "disney": "disneyplus", "disney+": "disneyplus", "disneyplus": "disneyplus", "yt": "youtube"}


def _app_pkg(word):
    key = APP_WORDS.get((word or "").lower())
    return apps.PKG.get(key, "") if key else ""


def _parse_flags(text):
    """play|open <app> "<title>" [-u|--user|--perfil NAME]  ->  Command or None."""
    try:
        parts = shlex.split(text)
    except ValueError:
        return None
    if len(parts) < 2 or parts[0].lower() not in ("play", "open"):
        return None
    profile, rest, i = None, [], 1
    while i < len(parts):
        if parts[i] in ("-u", "--user", "--perfil", "-p") and i + 1 < len(parts):
            profile, i = parts[i + 1], i + 2
            continue
        rest.append(parts[i])
        i += 1
    pkg = _app_pkg(rest[0]) if rest else ""
    if not pkg:
        return None
    query = " ".join(rest[1:]) or None
    kind = ("play" if parts[0].lower() == "play" else "search") if query else "launch"
    return Command(kind=kind, target=pkg, query=query, profile=profile)


def parse(text):
    flagged = _parse_flags(text.strip())
    if flagged:
        return flagged
    c = Command()
    t = _strip_accents(text.strip())
    if not t:
        return c
    # perfiles <app> A B C  -> remember the on-screen profile order
    m = re.match(r"^perfiles\s+(\S+)(?:\s+(.+))?$", text.strip(), re.I)
    if m and _app_pkg(m.group(1).lower()):
        names = [n for n in re.split(r"[,\s]+", m.group(2) or "") if n]
        return Command(kind="profiles", target=_app_pkg(m.group(1).lower()), names=names)
    # "... como Ale" / "... con perfil Ale" / "... perfil Ale" at the end selects the profile
    pm = re.search(r"\s+(?:como|con perfil|perfil|as)\s+(\S+)$", t)
    if pm:
        pm_orig = re.search(r"(\S+)\s*$", text)
    if pm and re.match(r"^(?:reproduce|pon|play|abre|abrir|busca|ve a)\b", t):
        c.profile, t = pm_orig.group(1), t[:pm.start()]

    m = re.match(r"^vol(?:umen)?\s*(\+|-|\+\+|--|mute|\d{1,2})$", t)
    if m:
        arg = m.group(1)
        if arg == "mute":
            c.kind = "mute"
        else:
            c.kind = "volume"
            if arg in ("+", "++"):
                c.level = "up" if arg == "+" else "up5"
            elif arg in ("-", "--"):
                c.level = "down" if arg == "-" else "down5"
            else:
                c.level = int(arg)
        return c

    if t in ("mute", "silencio", "silenciar"):
        c.kind = "mute"; return c
    if t in ("home", "inicio", "salir"):
        c.kind = "home"; return c
    if t in ("atras", "back", "volver"):
        c.kind = "back"; return c
    if t in ("power", "apagar", "apaga", "sleep", "dormir"):
        c.kind = "power_off"; return c
    if t in ("encender", "enciende", "despertar", "wake"):
        c.kind = "power_on"; return c

    # instala / instalar <app>
    m = re.match(r"^(?:instala|instalar|descarga|descargar)\s+(.+)$", t)
    if m:
        c.kind = "install"
        c.query = m.group(1)
        return c

    # reproduce <x> [en|on <app>]
    m = re.match(r"^(?:reproduce|pon|toca|suena|escucha|play)\s+(.+?)(?:\s+(?:en|on)\s+(\S+))?$", t)
    if m:
        c.kind = "play"
        c.query, app = m.group(1), m.group(2)
        if app and _app_pkg(app):
            c.target = _app_pkg(app)
        else:
            c.target = apps.PKG["spotify"]  # default sink for music
        return c

    # abre X [en APP]                      -> launch app, or deep search
    # busca X [en APP]                     -> search resolver
    m = re.match(r"^(?:abre|abrir|anda a|ve a|ir a|entra en|lanza)\s+(.+?)(?:\s+(?:en|on)\s+(\S+))?$", t)
    if m:
        c.kind = "search"
        c.query, app = m.group(1), m.group(2)
        if app:
            c.target = _app_pkg(app) or apps.PKG.get(app, "")
        else:
            norm = " ".join(c.query.split())
            if norm in apps.ALIASES:            # 'abre netflix' -> just launch
                c.kind, c.target, c.query = "launch", apps.PKG[apps.ALIASES[norm]], None
        return c

    m = re.match(r"^(?:busca|buscar|search|encuentra)\s+(.+?)(?:\s+(?:en|on)\s+(\S+))?$", t)
    if m:
        c.kind = "search"
        c.query, app = m.group(1), m.group(2)
        if app:
            c.target = _app_pkg(app) or apps.PKG.get(app, "")
        if not c.target:
            c.target = apps.fuzzy_package(c.query)
        return c

    # fall back: treat the whole text as an app name
    pkg = apps.fuzzy_package(t)
    if pkg:
        c.kind = "launch"
        c.target = pkg
        return c

    c.kind = "unknown"
    return c
