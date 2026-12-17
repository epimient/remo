"""REMO // universal control terminal for Android TVs over ADB.

Evangelion-style terminal with tabs (F2-F9): remote control, process
monitor, storage, apps, diagnosis, CleanYourTV cleanup + launcher,
wallpaper and device picker.  Works
with any Android TV / Google TV / Fire TV / Android box with network ADB.

Two modes, always visible in the badge on the command line:
  CMD    - type commands ("abre netflix", "vol 12" ...).
  MANDO  - the keyboard is the remote: arrows = d-pad, Enter = OK,
           Backspace = back, +/- volume, m mute, p power, space play/pause,
           1-9 open apps.  F1 (or ! + Enter) switches, Esc returns to CMD.
"""
import os
import queue
import threading
import time

from textual import work
from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Center, Grid, Horizontal, Middle, Vertical
from textual.screen import Screen
from textual.widgets import (Button, Footer, Input, Label, ListItem, ListView, RichLog, Static,
                             TabbedContent, TabPane)

from . import commands as commands_mod
from . import devices as devices_mod
from . import system as sysm
from .actions import Doer
from .panels import (AppsPanel, CleanPanel, DevicesPanel, DiagnosePanel, MonitorPanel, StoragePanel,
                     WallpaperPanel)
from .tv import KEY, TV


def _initial_target():
    """TV_HOST env > last TV used > none yet (REMO opens the TVs tab and scans)."""
    if os.environ.get("TV_HOST"):
        return os.environ["TV_HOST"], int(os.environ.get("TV_PORT", "5555"))
    saved = devices_mod.load()
    if saved:
        return saved[0]["host"], int(saved[0].get("port", 5555))
    return "", 5555

# palette (keep in sync with remote.tcss)
ORANGE, ORANGE_DIM = "#ff6a00", "#7a3a12"
PURPLE, GREEN, RED = "#9d6bff", "#3dff6e", "#ff2b2b"
TEXT, MUTED = "#ffd7a8", "#8c7a99"

RAM_DANGER_MB = 120  # below this the 1 GB stick hung and rebooted on DRM video (17-12-2026)

APP_ROWS = [
    ("Netflix", "com.netflix.ninja", "N"),
    ("YouTube", "com.google.android.youtube.tv", "▶"),
    ("Spotify", "com.spotify.tv.android", "♫"),
    ("Disney+", "com.disney.disneyplus", "✦"),
    ("Stremio", "com.stremio.one", "◉"),
    ("Ajustes", "com.android.tv.settings", "⚙"),
]
APPS_FRIENDLY = {r[1]: r[0] for r in APP_ROWS}
APPS_FRIENDLY.update({
    "com.gathin.tvhome": "launcher limpio", "com.android.vending": "Play Store",
    "com.google.android.youtube.tvmusic": "YouTube Music", "com.amazon.amazonvideo.livingroom": "Prime Video",
    "com.hbo.hbonow": "Max", "com.wbd.stream": "Max", "com.google.android.youtube.tvkids": "YouTube Kids",
    "org.xbmc.kodi": "Kodi", "com.plexapp.android": "Plex", "com.apple.atve.androidtv.appletv": "Apple TV",
    "com.crunchyroll.crunchyroid": "Crunchyroll", "com.mobisystems.fileman": "File Commander",
    "com.google.android.tv": "Live Channels", "com.android.tv.settings": "Ajustes",
})
GLYPHS = {"Netflix": "N", "YouTube": "▶", "Spotify": "♫", "Disney+": "✦", "Stremio": "◉", "Ajustes": "⚙",
          "Play Store": "◆"}


def friendly(pkg):
    """Readable name for a package: known table, else its most telling segment."""
    if pkg in APPS_FRIENDLY:
        return APPS_FRIENDLY[pkg]
    parts = [p for p in pkg.split(".") if p not in ("com", "android", "tv", "app", "androidtv", "org", "net")]
    return (parts[0] if parts else pkg).capitalize()


assert friendly("com.netflix.ninja") == "Netflix" and friendly("com.plutotv.android") == "Plutotv"

TABS = {"f2": "tab-control", "f3": "tab-monitor", "f4": "tab-storage", "f5": "tab-apps",
        "f6": "tab-diag", "f7": "tab-clean", "f8": "tab-wall", "f9": "tab-devices"}

LOGO = r"""
██████╗ ███████╗███╗   ███╗ ██████╗
██╔══██╗██╔════╝████╗ ████║██╔═══██╗
██████╔╝█████╗  ██╔████╔██║██║   ██║
██╔══██╗██╔══╝  ██║╚██╔╝██║██║   ██║
██║  ██║███████╗██║ ╚═╝ ██║╚██████╔╝
╚═╝  ╚═╝╚══════╝╚═╝     ╚═╝ ╚═════╝
""".strip("\n")
LOGO_COLORS = ["#ff6a00", "#ff5a1a", "#f04a3a", "#c94a8a", "#a85ad0", "#9d6bff"]  # orange -> EVA purple


def logo_markup():
    return "\n".join(f"[bold {c}]{line}[/]" for c, line in zip(LOGO_COLORS, LOGO.splitlines()))


class Splash(Screen):
    """Boot screen: the logo for a moment, any key skips it."""

    def compose(self):
        with Middle():
            with Center():
                yield Static(logo_markup(), id="splash-logo")
            with Center():
                yield Static(
                    f"[bold #07060a on {ORANGE}] 遠隔操作端末 [/][bold {ORANGE} on #2a1748] UNIVERSAL TV TERMINAL [/]",
                    id="splash-sub")
            with Center():
                yield Static(f"[{MUTED}]⬡ control · monitor · limpieza · apps · diagnóstico ⬡[/]", id="splash-hint")

    def on_mount(self):
        self.set_timer(1.8, self._close)

    def on_key(self, event):
        event.stop()
        self._close()

    def on_click(self):
        self._close()

    def _close(self):
        if self.app.screen is self:
            self.app.pop_screen()

REMOTE_KEYS = {
    "up": KEY["up"], "down": KEY["down"], "left": KEY["left"], "right": KEY["right"],
    "enter": KEY["ok"], "backspace": KEY["back"], "home": KEY["home"],
    "plus": KEY["volup"], "equals_sign": KEY["volup"], "minus": KEY["voldown"],
    "+": KEY["volup"], "=": KEY["volup"], "-": KEY["voldown"],
    "m": KEY["mute"], "p": KEY["power"], "space": KEY["playpause"],
}

HINT_CMD = (
    f"[{ORANGE}]F1[/] mando  [{MUTED}]·[/]  [{ORANGE}]F3-F9[/] pestañas  [{MUTED}]·[/]  "
    f"prueba: [{TEXT}]abre netflix[/]  [{MUTED}]·[/]  [{TEXT}]reproduce gatos en youtube[/]  "
    f"[{MUTED}]·[/]  [{TEXT}]vol 12[/]"
)
HINT_REMOTE = (
    f"[{GREEN}]←↑↓→[/] mover  [{GREEN}]⏎[/] OK  [{GREEN}]⌫[/] atrás  [{GREEN}]+ -[/] vol  "
    f"[{GREEN}]m[/] mute  [{GREEN}]␣[/] play  [{GREEN}]1-9[/] apps  [{GREEN}]Esc[/] salir"
)


def gauge(value, maximum, width=14):
    """Text bar like ▰▰▰▱▱ for value/maximum."""
    if not maximum:
        return "▱" * width
    filled = max(0, min(width, round(width * value / maximum)))
    return "▰" * filled + "▱" * (width - filled)


assert gauge(5, 10, 4) == "▰▰▱▱" and gauge(0, 0, 3) == "▱▱▱" and gauge(99, 10, 2) == "▰▰"


class Key(Button):
    """A remote switch. Not focusable: the keyboard path is MANDO mode."""

    can_focus = False


class RemoteInput(Input):
    """Command line; becomes a pass-through remote while in MANDO mode."""

    remote_mode = False

    def on_key(self, event):
        if not self.remote_mode:
            return
        event.stop()
        event.prevent_default()
        k = event.key
        if k in ("escape", "f1", "f2"):
            self.app.set_mode(False)
        elif k in TABS:
            self.app.set_mode(False, quiet=True)
            self.app.action_tab(TABS[k])
        elif len(k) == 1 and k in "123456789":
            self.app.open_app(int(k) - 1)
        else:
            code = REMOTE_KEYS.get(k) or REMOTE_KEYS.get(event.character or "")
            if code:
                self.app.send_key(code)


class Remote(App):
    CSS_PATH = "remote.tcss"
    TITLE = "REMO"
    BINDINGS = [
        ("f1", "toggle_mode", "mando/cmd"),
        ("f2", "tab('tab-control')", "control"),
        ("f3", "tab('tab-monitor')", "monitor"),
        ("f4", "tab('tab-storage')", "almacén"),
        ("f5", "tab('tab-apps')", "apps"),
        ("f6", "tab('tab-diag')", "diagnóstico"),
        ("f7", "tab('tab-clean')", "limpieza"),
        ("f8", "tab('tab-wall')", "fondo"),
        ("f9", "tab('tab-devices')", "TVs"),
        ("ctrl+c", "quit", "salir"),
        Binding("escape", "back", "volver", show=False),
    ]

    _snapshot = None
    _error = None
    device_info = None
    home_pkg = ""

    def __init__(self):
        super().__init__()
        self.host, self.port = _initial_target()
        self.tv = TV(self.host, self.port)
        self.doer = self._doer(self.tv, self.host)
        self.jobs = queue.Queue()
        self.app_rows = list(APP_ROWS)
        self._seen_tabs = set()

    # ---------- compose ----------
    def compose(self) -> ComposeResult:
        yield Static(self._masthead(), id="masthead")
        with TabbedContent(id="tabs", initial="tab-control"):
            with TabPane("遠隔 CONTROL", id="tab-control"):
                yield from self._control()
            with TabPane("監視 MONITOR", id="tab-monitor"):
                yield MonitorPanel(id="p-monitor")
            with TabPane("記憶 ALMACÉN", id="tab-storage"):
                yield StoragePanel(id="p-storage")
            with TabPane("応用 APPS", id="tab-apps"):
                yield AppsPanel(id="p-apps")
            with TabPane("診断 DIAGNÓSTICO", id="tab-diag"):
                yield DiagnosePanel(id="p-diag")
            with TabPane("清掃 LIMPIEZA", id="tab-clean"):
                yield CleanPanel(id="p-clean")
            with TabPane("壁紙 FONDO", id="tab-wall"):
                yield WallpaperPanel(id="p-wall")
            with TabPane("接続 TVs", id="tab-devices"):
                yield DevicesPanel(id="p-devices")
        with Horizontal(id="cmdbar"):
            yield Static("", id="mode")
            yield RemoteInput(id="cmd")
        yield Static("", id="hint")
        yield Footer()

    def _control(self):
        with Horizontal(id="body"):
            with Vertical(id="left"):
                yield Static(self._status(), id="status")
                with Vertical(id="remote"):
                    with Grid(id="dpad"):
                        yield Static("", classes="hole")
                        yield Key("▲", id="k-up", classes="nav")
                        yield Static("", classes="hole")
                        yield Key("◀", id="k-left", classes="nav")
                        yield Key("OK", id="k-ok")
                        yield Key("▶", id="k-right", classes="nav")
                        yield Static("", classes="hole")
                        yield Key("▼", id="k-down", classes="nav")
                        yield Static("", classes="hole")
                    with Grid(id="audio"):
                        yield Key("VOL−", id="k-voldown")
                        yield Key("MUTE", id="k-mute")
                        yield Key("VOL+", id="k-volup")
                    with Grid(id="sys"):
                        yield Key("HOME", id="k-home")
                        yield Key("BACK", id="k-back")
                        yield Key("PWR", id="k-power")
            with Vertical(id="right"):
                yield ListView(id="apps")
                yield RichLog(id="log", markup=True, wrap=True)

    # ---------- lifecycle ----------
    def on_mount(self):
        self.query_one("#left").border_title = "状態 // STATUS"
        self.query_one("#remote").border_title = "遠隔 // REMOTE"
        self.query_one("#apps").border_title = "起動 // APPS"
        self.query_one("#log").border_title = "記録 // LOG"
        self._fill_apps()
        self.set_mode(False, quiet=True)
        self.query_one("#cmd", RemoteInput).focus()
        self.set_interval(3.5, self.poll_status)
        threading.Thread(target=self._worker_loop, name="tvjobs", daemon=True).start()
        if self.host:
            self.ui_log(f"enlace adb://{self.host}:{self.port} … iniciando", "sys")
            self.poll_status()
            threading.Thread(target=self._learn_device, args=(self.tv,), daemon=True).start()
        else:
            self.ui_log("ninguna TV todavía: busco en tu red (F9)", "sys")
            self.call_after_refresh(self._first_run)
        if not os.environ.get("REMO_NO_SPLASH"):
            self.push_screen(Splash())

    def _first_run(self):
        self.action_tab("tab-devices")
        self.query_one("#p-devices", DevicesPanel).action_scan()

    def _fill_apps(self):
        lv = self.query_one("#apps", ListView)
        lv.clear()
        for i, (title, pkg, glyph) in enumerate(self.app_rows, 1):
            num = f"[{ORANGE}]{i}[/]" if i <= 9 else " "
            item = ListItem(Label(f"{num} [{MUTED}]│[/] {glyph}  {escape(title)}"))
            item.pkg = pkg
            lv.append(item)
        lv.index = 0

    # ---------- device ----------
    def _learn_device(self, tv):
        """Background: model, home app and installed TV apps of the connected device."""
        try:
            info = sysm.device_info(tv)
            launch = sysm.launchable(tv)
            home = tv.shell("cmd package resolve-activity --brief -a android.intent.action.MAIN "
                            "-c android.intent.category.HOME | tail -1").split("/")[0].strip()
        except Exception as e:
            self.ui_log(f"no pude leer la TV: {e}", "err")
            return
        if tv is not self.tv or not self.is_running:
            return  # switched to another TV, or closed, meanwhile
        self.call_from_thread(self._device_ready, info, launch, home)

    def _device_ready(self, info, launch, home):
        self.device_info, self.home_pkg = info, home
        known = [r for r in APP_ROWS if r[1] in launch or r[1] == "com.android.tv.settings"]
        extra = sorted((friendly(p), p) for p in launch if p not in {r[1] for r in known} and p != home)
        self.app_rows = known + [(t, p, GLYPHS.get(t, "·")) for t, p in extra]
        self._fill_apps()
        devices_mod.remember(self.host, self.port, f"{info['maker']} {info['model']}".strip())
        self.query_one("#masthead", Static).update(self._masthead())
        self.ui_log(f"{info['maker']} {info['model']} · Android {info['android']} · {len(launch)} apps", "ok")

    def switch_tv(self, host, port):
        if (host, port) == (self.host, self.port) and self._error is None and self._snapshot:
            self.ui_log(f"ya estás conectado a {host}", "sys")
            return
        self.ui_log(f"conectando a {host}:{port}… si es la primera vez, ACEPTA el aviso en la TV", "sys")

        def run():
            tv = TV(host, port)
            tv.auth_timeout = 40.0
            try:
                tv.shell("echo ok", timeout=40)
            except Exception as e:
                self.ui_log(f"{host}:{port} no responde ({e}). ¿ADB por red activado y la TV encendida?", "err")
                return
            self.call_from_thread(self._use_tv, tv, host, port)

        threading.Thread(target=run, daemon=True).start()

    def _use_tv(self, tv, host, port):
        old = self.tv
        self.tv, self.doer, self.host, self.port = tv, self._doer(tv, host), host, port
        self._snapshot, self._error, self._linked = None, None, False
        self.device_info, self.home_pkg = None, ""
        try:
            old.forget()
        except Exception:
            pass
        self.app_rows = list(APP_ROWS)
        self._fill_apps()
        self.query_one("#masthead", Static).update(self._masthead())
        self._seen_tabs.clear()
        self.poll_status()
        threading.Thread(target=self._learn_device, args=(tv,), daemon=True).start()
        self.query_one("#p-devices", DevicesPanel).refresh_data()

    # ---------- tabs ----------
    def active_tab(self):
        return self.query_one("#tabs", TabbedContent).active

    def action_tab(self, tab_id):
        self.query_one("#tabs", TabbedContent).active = tab_id
        self._entered(tab_id)

    def on_tabbed_content_tab_activated(self, event):
        self._entered(event.pane.id)

    def _entered(self, tab_id):
        control = tab_id == "tab-control"
        self.query_one("#cmdbar").display = control
        self.query_one("#hint").display = control
        if control:
            self.query_one("#cmd", RemoteInput).focus()
            return
        panel = self.query_one(f"#{tab_id} Panel")
        tables = panel.query("DataTable")
        if tables:
            tables.first().focus()
        # diagnosis is slow: run it automatically only the first time
        if tab_id != "tab-diag" or tab_id not in self._seen_tabs:
            panel.refresh_data()
        self._seen_tabs.add(tab_id)

    def action_back(self):
        if self.active_tab() == "tab-control":
            self.query_one("#cmd", RemoteInput).focus()
        else:
            tables = self.query_one(f"#{self.active_tab()} Panel").query("DataTable")
            if tables:
                tables.first().focus()

    def launch_pkg(self, pkg):
        self.jobs.put(("launch", pkg))

    # ---------- chrome ----------
    def _masthead(self):
        stripes = f"[{ORANGE} on #07060a]▞▞▞▞▞▞[/]"
        return (
            f"{stripes} [bold #07060a on {ORANGE}] ◢ REMO ◣ [/][bold {ORANGE} on #2a1748] 遠隔操作端末 [/] "
            f"[{PURPLE}]CONTROL TERMINAL[/] [{MUTED}]⬡ {self._device_name()} adb://{self.host}:{self.port}[/] {stripes}"
        )

    def _device_name(self):
        info = self.device_info
        return escape(f"{info['maker']} {info['model']} ·") if info else ""

    def _status(self):
        if self._error:
            return (
                f"[bold #07060a on {RED}] ⚠ SIN SEÑAL [/]\n"
                f"[{RED}]{self._error[:60]}[/]\n\n[{MUTED}]reintentando cada 3,5 s · F9 cambia de TV[/]"
            )
        data = self._snapshot
        if not self.host:
            return f"[{ORANGE}]sin TV conectada[/]\n[{MUTED}]F9 · escanea o escribe su IP[/]"
        if data is None:
            return f"[{MUTED}]⬡ sincronizando …[/]"
        focus, wake, playing, vol, ram = data
        rows = []
        if wake == "on":
            rows.append(f"[bold #07060a on {GREEN}] ◉ EN LÍNEA [/] [{MUTED}]{self.host}[/]")
        else:
            rows.append(f"[bold #07060a on {ORANGE}] ◌ REPOSO [/] [{MUTED}]{self.host}[/]")
        rows.append(f"[{MUTED}]FOCO [/] [{TEXT}]{escape(friendly(focus)) if focus else '—'}[/]")
        rows.append(f"[{MUTED}]AUDIO[/] [{GREEN}]♪ {escape(friendly(playing))}[/]" if playing
                    else f"[{MUTED}]AUDIO  —[/]")
        if vol:
            rows.append(f"[{MUTED}]VOL  [/] [{PURPLE}]{gauge(*vol)}[/] [{TEXT}]{vol[0]:>2}[/]")
        if ram is not None:
            color = RED if ram < RAM_DANGER_MB else ORANGE if ram < 200 else GREEN
            warn = f" [bold {RED}]⚠[/]" if ram < RAM_DANGER_MB else ""
            rows.append(f"[{MUTED}]RAM  [/] [{color}]{gauge(ram, 1000)}[/] [{color}]{ram}MB[/]{warn}")
        return "\n".join(rows)

    def set_mode(self, remote, quiet=False):
        cmd = self.query_one("#cmd", RemoteInput)
        cmd.remote_mode = remote
        mode = self.query_one("#mode", Static)
        mode.set_class(remote, "remote")
        self.query_one("#cmdbar").set_class(remote, "remote")
        if remote:
            mode.update(" ◉ MANDO ")
            cmd.placeholder = "el teclado controla la TV"
            self.query_one("#hint", Static).update(HINT_REMOTE)
            if not quiet:
                self.ui_log("MANDO activo · el teclado controla la TV", "ok")
        else:
            mode.update(" ▸ CMD ")
            cmd.placeholder = "escribe un comando y Enter…"
            self.query_one("#hint", Static).update(HINT_CMD)
            if not quiet:
                self.ui_log("modo comando", "sys")
        cmd.focus()

    def action_toggle_mode(self):
        if self.active_tab() != "tab-control":
            self.action_tab("tab-control")
        self.set_mode(not self.query_one("#cmd", RemoteInput).remote_mode)

    # ---------- logging ----------
    TAGS = {"sys": (MUTED, "SYS"), "ok": (GREEN, " OK"), "err": (RED, "ERR"),
            "cmd": (ORANGE, "CMD"), "tv": (PURPLE, " TV")}

    def _doer(self, tv, host):
        doer = Doer(tv, host)
        doer.say = lambda text: self.ui_log(text, "tv")
        return doer

    def ui_log(self, text, kind="tv"):
        if threading.current_thread() is threading.main_thread():
            self._write(text, kind)
        else:
            self.call_from_thread(self._write, text, kind)

    def _write(self, text, kind):
        color, tag = self.TAGS.get(kind, self.TAGS["tv"])
        stamp = time.strftime("%H:%M:%S")
        try:
            self.query_one("#log", RichLog).write(
                f"[{MUTED}]{stamp}[/] [bold {color}]{tag}[/] [{TEXT}]{escape(text)}[/]")
        except Exception:
            pass

    # ---------- workers ----------
    def send_key(self, code):
        self.jobs.put(("key", code))

    def open_app(self, index):
        if 0 <= index < len(self.app_rows):
            self.launch_pkg(self.app_rows[index][1])

    def _worker_loop(self):
        while True:
            job = self.jobs.get()
            try:
                if job[0] == "key":
                    self.tv.key(job[1])
                elif job[0] == "launch":
                    self.ui_log(self.doer._launch_app(job[1], friendly(job[1])), "ok")
                elif job[0] == "cmd":
                    text = job[1]
                    self.ui_log(text, "cmd")
                    cmd = commands_mod.parse(text)
                    if cmd.kind == "unknown":
                        self.ui_log("no entendí · prueba 'abre netflix', 'reproduce x en spotify', 'vol 12'", "err")
                    else:
                        self.ui_log(self.doer.execute(cmd), "ok")
            except Exception as e:
                self.ui_log(str(e), "err")

    # ---------- status ----------
    @work(thread=True, exclusive=True)
    def poll_status(self):
        if not self.host:
            return
        try:
            data = (
                self.tv.focus_package(),
                self.tv.wake_state(),
                self.tv.playing_package(),
                self.tv.volume(),
                self._ram_mb(),
            )
        except Exception as e:
            self.call_from_thread(self._status_write, None, str(e))
            return
        self.call_from_thread(self._status_write, data, None)

    def _ram_mb(self):
        try:
            for line in self.tv.shell("grep MemAvailable /proc/meminfo").splitlines():
                return int(line.split()[1]) // 1024
        except Exception:
            return None

    def _status_write(self, data, err):
        was_down = self._error is not None
        self._error = err
        if data is not None:
            self._snapshot = data
            if was_down or not getattr(self, "_linked", False):
                self._linked = True
                self.ui_log(f"enlace establecido con {self.host}", "ok")
        self.query_one("#status", Static).update(self._status())
        self.query_one("#left").set_class(err is not None, "down")

    # ---------- input ----------
    async def on_input_submitted(self, event: Input.Submitted):
        if event.input.id != "cmd":
            return
        text = event.value.strip()
        event.input.value = ""
        if text in ("!", "mando"):
            self.set_mode(True)
        elif text:
            self.jobs.put(("cmd", text))

    async def on_list_view_selected(self, event):
        pkg = getattr(event.item, "pkg", None)
        if pkg:
            self.launch_pkg(pkg)

    async def on_click(self, event):
        if getattr(event.widget, "id", None) == "mode":
            self.action_toggle_mode()

    # ---------- pad clicks ----------
    CLICK_KEYS = {
        "k-left": KEY["left"], "k-up": KEY["up"], "k-right": KEY["right"],
        "k-down": KEY["down"], "k-ok": KEY["ok"], "k-home": KEY["home"],
        "k-back": KEY["back"], "k-mute": KEY["mute"], "k-voldown": KEY["voldown"],
        "k-volup": KEY["volup"], "k-power": KEY["power"],
    }

    async def on_button_pressed(self, event: Button.Pressed):
        code = self.CLICK_KEYS.get(event.button.id)
        if code is not None:
            self.send_key(code)

    async def on_mouse_scroll_down(self, event):
        if self._over_pad(event.widget):
            self.send_key(KEY["voldown"])

    async def on_mouse_scroll_up(self, event):
        if self._over_pad(event.widget):
            self.send_key(KEY["volup"])

    @staticmethod
    def _over_pad(widget):
        wid = getattr(widget, "id", None)
        return bool(wid) and (wid in ("remote", "dpad", "audio", "sys") or wid in Remote.CLICK_KEYS)


def escape(text):
    """Keep TV/command text from being read as Rich markup."""
    return str(text).replace("[", r"\[")


USAGE = """REMO - control universal de TV (Android TV, Google TV, Fire TV, TV box) por ADB

uso:  remo                 abre la última TV usada (o busca TVs en tu red)
      remo 192.168.1.50    abre esa TV (también IP:PUERTO)
      remo --version

Dentro: F1 mando · F2-F9 pestañas · Ctrl+C salir.  Docs: https://github.com/epimient/remo"""
VERSION = "1.1.0"


def main(argv=None):
    import sys
    args = sys.argv[1:] if argv is None else argv
    if args and args[0] in ("-h", "--help"):
        print(USAGE)
        return
    if args and args[0] in ("-V", "--version"):
        print(f"remo {VERSION}")
        return
    if args:
        target = devices_mod.parse_target(args[0])
        if not target:
            sys.exit(f"remo: '{args[0]}' no es una IP válida (p. ej. 192.168.1.50 o 192.168.1.50:5555)")
        os.environ["TV_HOST"], os.environ["TV_PORT"] = target[0], str(target[1])
    Remote().run()


if __name__ == "__main__":
    main()
