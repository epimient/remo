"""Command parser: takes what you type in Spanish, returns actions.

Supported:
    abre netflix | abre stranger things en netflix
    reproduce x en spotify/youtube   (plain 'reproduce x' -> spotify)
    busca x en youtube
    vol + | vol - | vol 12 | mute
    home | atras | power | apaga | enciende | mute
    instala <app>
"""
import re
import time

from . import apps


def _strip_accents(text):
    out = text.lower()
    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), ("ú", "u"), ("ü", "u"), ("ñ", "n")):
        out = out.replace(a, b)
    return out


class Command:
    kind = None      # 'launch' | 'search' | 'play' | 'volume' | 'mute' | 'power' | 'home' | 'back' | 'install' | 'unknown'
    target = None    # package, when relevant
    query = None     # text to search / play
    level = None     # volume level
    message = None   # anything the UI should show while doing it


def parse(text):
    c = Command()
    t = _strip_accents(text.strip())
    if not t:
        return c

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
    m = re.match(r"^(?:reproduce|pon|toca|suena|escucha|play)\s+(.+?)(?:\s+(?:en|on)\s+(\w+))?$", t)
    if m:
        c.kind = "play"
        c.query, app = m.group(1), m.group(2)
        if app and app in (_strip_accents(a) for a in ("spotify", "youtube", "netflix", "stremio", "disney")):
            target = apps.PKG.get({"disney": "disneyplus"}.get(app, app), "")
            c.target = target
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
            c.target = apps.PKG.get({"disney": "disneyplus"}.get(app, app), "")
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
            c.target = apps.PKG.get({"disney": "disneyplus"}.get(app, app), "")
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
