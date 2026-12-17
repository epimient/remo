"""Streaming-app profiles per TV: the names in on-screen order, so 'como Ana' becomes 'N steps right'."""
import json
import os
import unicodedata

STORE = os.path.join(os.path.expanduser("~"), ".config", "tv-remote", "profiles.json")


def _all():
    try:
        with open(STORE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def load(host):
    return _all().get(host or "", {})


def save(host, pkg, names):
    data = _all()
    data.setdefault(host or "", {})[pkg] = list(names)
    os.makedirs(os.path.dirname(STORE), exist_ok=True)
    tmp = STORE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
    os.replace(tmp, STORE)


def _norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


def index(order, name):
    """Position of name in order: exact (accents/case ignored) first, then unique prefix."""
    n = [_norm(x) for x in order]
    want = _norm(name)
    if want in n:
        return n.index(want)
    hits = [i for i, x in enumerate(n) if x.startswith(want)]
    return hits[0] if len(hits) == 1 else None


assert index(["Ana", "Luis", "Sofía"], "sofia") == 2
assert index(["Ana", "Andrés"], "an") is None and index(["Ana", "Luis"], "lu") == 1
