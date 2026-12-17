"""Turn a parsed Command into ADB actions. One Doer per TV, run from worker
threads only; every method returns a short line for the activity log."""
import time

from . import apps, commands
from .tv import KEY


class Doer:
    def __init__(self, tv):
        self.tv = tv

    # ---------- helpers ----------
    def _launch_app(self, pkg, message=""):
        # Each app has its own TV activity name and `am start` exits 0 even when the
        # activity is missing, so resolve it like the home screen does (leanback launcher).
        if pkg == "com.android.tv.settings":  # Settings has no leanback launcher entry
            out = self.tv.shell("am start -a android.settings.SETTINGS")
        else:
            out = self.tv.shell(f"monkey -p {pkg} -c android.intent.category.LEANBACK_LAUNCHER 1")
            if "No activities" in out:  # Fire TV / phone-style apps only have a normal launcher entry
                out = self.tv.shell(f"monkey -p {pkg} -c android.intent.category.LAUNCHER 1")
        if "No activities" in out or "Error" in out:
            raise RuntimeError(f"no pude abrir {message or pkg}: ¿está instalada?")
        return f"▶ abriendo {message or pkg}"

    def _key(self, name):
        self.tv.key(KEY[name])
        return {"home": "⌂ home", "back": "↩ atrás", "mute": "🔇 mute"}.get(name, f"⌨ {name}")

    # ---------- commands ----------
    def execute(self, cmd):
        k = cmd.kind
        if k == "volume":
            if cmd.level in ("up", "up5", "down", "down5"):
                for _ in range(5 if cmd.level in ("up5", "down5") else 1):
                    self.tv.key(KEY["volup"] if cmd.level.startswith("up") else KEY["voldown"])
                    if cmd.level.endswith("5"):
                        time.sleep(0.05)
                vol = self.tv.volume()
                return f"🔊 volumen {'sube' if 'up' in cmd.level else 'baja'} → {vol[0] if vol else '?'}"
            vol = self.tv.volume()
            if vol is None:
                return "🔇 no pude leer el volumen de la TV"
            current, maximum = vol
            self.tv.set_volume(min(int(cmd.level), maximum))
            return f"🔊 volumen → {min(int(cmd.level), maximum)} (antes: {current}/{maximum})"

        if k == "mute":
            return self._key("mute")
        if k == "home":
            return self._key("home")
        if k == "back":
            return self._key("back")
        if k == "power_off":
            self.tv.key(KEY["sleep"])
            return "🌙 enviando la TV a reposo"
        if k == "power_on":
            self.tv.key(KEY["wakeup"])
            return "☀️ despertando la TV"

        if k == "install":
            self.tv.launch(uri=apps.play_store_search_url(cmd.query), package=apps.PKG["play"])
            return f"⬇️ Play Store: busca '{cmd.query}' y confírmala con el mando"

        if k == "play":
            return self.play(cmd)
        if k == "search":
            return self.search(cmd)
        if k == "launch":
            return self._launch_app(cmd.target)
        return f"? no entendí eso - trata 'abre netflix', 'vol 12', 'reproduce x en spotify'"

    # deep actions ---------------------------------------------------
    def search(self, cmd):
        pkg, q = cmd.target, cmd.query
        if not q:
            return self.execute(commands.Command(kind="launch", target=pkg, target2=None))
        if q and not pkg:
            pkg = apps.fuzzy_package(q)
        if not pkg:
            pkg = apps.PKG["netflix"]  # 'abre X' sin app: Netflix es el caso que pidió el usuario
        if pkg == apps.PKG["netflix"]:
            if not q:
                return self._launch_app(pkg, "Netflix")
            tid = apps.netflix_title_id(q)
            if tid:
                self.tv.launch(uri=f"https://www.netflix.com/watch/{tid}", package=pkg)
                return f"▶ Netflix: abriendo {q!r} (title {tid}) - si pide perfil, elígelo con el mando"
            self.tv.launch(uri=None, package=pkg, intent="android.intent.action.MAIN")
            return f"▶ Netflix abierto ({q!r}: no pude resolver el id, búscalo a mano)"

        if pkg == apps.PKG["youtube"]:
            if not q:
                return self._launch_app(pkg, "YouTube")
            self.tv.launch(uri=apps.youtube_search_url(q), package=pkg)
            return "▶ YouTube: resultados en pantalla (OK para el primero)"

        if pkg == apps.PKG["spotify"]:
            if not q:
                return self._launch_app(pkg, "Spotify")
            time.sleep(0.3)
            self.tv.launch(uri=apps.spotify_search_url(q), package=pkg, force_stop=True)
            time.sleep(6.0)  # cold start + search + autoplay
            return f"▶ Spotify: reproduciendo lo primero de '{q}'"

        # generic apps: open the app; typing into it is app-specific v2
        return self._launch_app(pkg)

    def play(self, cmd):
        pkg, q = cmd.target, cmd.query
        if pkg in (None, "", apps.PKG["spotify"]):
            self.tv.launch(uri=apps.spotify_search_url(q), package=apps.PKG["spotify"], force_stop=True)
            time.sleep(6.0)
            return f"▶ Spotify: reproduciendo '{q}'"
        if pkg == apps.PKG["youtube"]:
            self.tv.launch(uri=apps.youtube_search_url(q), package=pkg)
            time.sleep(5.0)
            self.tv.key(KEY["ok"])
            return f"▶ YouTube: reproduciendo '{q}' (1.er resultado)"
        if pkg == apps.PKG["netflix"]:
            return self.search(commands.Command(kind="search", target=pkg, query=q))
        return self._launch_app(pkg)
