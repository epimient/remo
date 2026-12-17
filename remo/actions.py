"""Turn a parsed Command into ADB actions. One Doer per TV, run from worker
threads only; every method returns a short line for the activity log."""
import re
import time

from . import apps, commands
from . import profiles as profiles_mod
from .tv import KEY


APP_NAMES = {apps.PKG["disneyplus"]: "Disney", apps.PKG["netflix"]: "Netflix", apps.PKG["spotify"]: "Spotify",
             apps.PKG["youtube"]: "YouTube", apps.PKG["stremio"]: "Stremio"}


def media_playing(dump, pkg):
    """`dumpsys media_session` -> True if pkg's session reports state=3 (playing)."""
    blocks = re.split(r"\n(?=\s{4}\S.*package=)", dump)
    for b in re.split(r"\n\s*\n", dump) + blocks:
        if f"package={pkg}" in b and re.search(r"state=PlaybackState \{state=3\b", b):
            return True
    return False


class Doer:
    def __init__(self, tv, host=""):
        self.tv = tv
        self.host = host
        self.say = lambda text: None  # progress lines for long actions (the app wires it to its log)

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

        if k == "profiles":
            return self.set_profiles(cmd)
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
            return self.execute(commands.Command(kind="launch", target=pkg))
        if pkg == apps.PKG["disneyplus"]:
            return self.disney(q, cmd.profile, play=False)
        if q and not pkg:
            pkg = apps.fuzzy_package(q)
        if not pkg:
            pkg = apps.PKG["netflix"]  # 'abre X' sin app: Netflix es el caso que pidió el usuario
        if pkg == apps.PKG["netflix"]:
            if not q:
                return self._launch_app(pkg, "Netflix")
            tid = apps.netflix_title_id(q)
            if tid:
                if cmd.profile:  # cold start so the "who is watching" row is there to pick from
                    self.tv.shell(f"am force-stop {pkg}")
                self.tv.launch(uri=f"https://www.netflix.com/watch/{tid}", package=pkg)
                if cmd.profile:
                    time.sleep(16)  # same cold-start wait as Disney+
                    self._pick_profile(pkg, cmd.profile)
                    return f"▶ Netflix: {q!r} en el perfil {cmd.profile} (title {tid})"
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

    # ---------- profiles ("who is watching?" screens) ----------
    def set_profiles(self, cmd):
        name = APP_NAMES.get(cmd.target, cmd.target)
        saved = profiles_mod.load(self.host)
        if not cmd.names:
            order = saved.get(cmd.target)
            return (f"perfiles de {name}: {' · '.join(order)}" if order else
                    f"sin perfiles de {name}: escribe 'perfiles {name.lower()} Ana Luis …' en el orden de la pantalla")
        profiles_mod.save(self.host, cmd.target, cmd.names)
        return f"✓ perfiles de {name} (izquierda → derecha): {' · '.join(cmd.names)}"

    def _pick_profile(self, pkg, profile):
        """On the profile row: jump to the far left, step right to the profile, OK.
        shortcut: positional (Disney+ hides its screen from uiautomator); a re-ordered row needs 'perfiles' again."""
        order = profiles_mod.load(self.host).get(pkg, [])
        if profile:
            idx = profiles_mod.index(order, profile)
            if idx is None:
                raise ValueError(f"no conozco el perfil {profile!r} en {APP_NAMES.get(pkg, pkg)}. "
                                 f"Dímelo una vez: perfiles {APP_NAMES.get(pkg, pkg).lower()} "
                                 f"<nombres en orden, de izquierda a derecha>")
            self.tv.keys(*[KEY["left"]] * (len(order) + 2), *[KEY["right"]] * idx, KEY["ok"])
        else:
            self.tv.key(KEY["ok"])  # no profile asked: keep the one already highlighted (last used)

    def _wait_playing(self, pkg, seconds=50):
        end = time.time() + seconds
        while time.time() < end:
            if media_playing(self.tv.shell("dumpsys media_session"), pkg):
                return True
            time.sleep(2)
        return False

    def disney(self, q, profile, play):
        """Calibrated on a Mi TV Stick (17-12-2026): a cold start shows the profile row, the search link
        sent again after it opens the results with the keyboard focused (7 columns), the 1st result
        opens the title page with WATCH NOW focused."""
        pkg = apps.PKG["disneyplus"]
        url = apps.disney_search_url(q)
        self.say(f"Disney+: arrancando{' como ' + profile if profile else ''}…")
        self.tv.shell(f"am force-stop {pkg}")
        self.tv.launch(uri=url, package=pkg)
        time.sleep(16)  # shortcut: fixed wait (profile row was up at 16 s, not at 10 s, on a 1 GB stick); poll the screen if slower TVs miss it
        self._pick_profile(pkg, profile)
        time.sleep(7)
        self.say(f"Disney+: buscando {q!r}…")
        self.tv.launch(uri=url, package=pkg)
        time.sleep(6)
        self.tv.keys(*[KEY["right"]] * 7, KEY["ok"])  # from the on-screen keyboard to the first result
        time.sleep(7)
        if not play:
            return f"▶ Disney+: {q!r} abierto{' en el perfil ' + profile if profile else ''}"
        self.tv.key(KEY["ok"])  # VER AHORA / CONTINUAR
        if self._wait_playing(pkg):
            return f"▶ Disney+: reproduciendo {q!r}{' en el perfil ' + profile if profile else ''}"
        return f"⚠ Disney+: abrí {q!r} pero no veo que reproduzca; pulsa OK en el mando"

    def play(self, cmd):
        pkg, q = cmd.target, cmd.query
        if pkg == apps.PKG["disneyplus"] and q:
            return self.disney(q, cmd.profile, play=True)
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
