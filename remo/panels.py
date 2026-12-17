"""Tabs beyond the remote: monitor, storage, apps, diagnosis, wallpaper, devices.

Every TV call runs on a worker thread (Panel.bg); results come back to the
UI thread through call_from_thread.  Anything that deletes data asks first
(ConfirmDialog).
"""
import os
import threading

from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.css.query import NoMatches
from textual.screen import ModalScreen
from textual.widgets import Button, DataTable, Input, Label, RichLog, Static

from textual.markup import escape as esc

from . import clean as clean_mod
from . import devices as devices_mod
from . import system as sysm

ORANGE, PURPLE, GREEN, RED = "#ff6a00", "#9d6bff", "#3dff6e", "#ff2b2b"
TEXT, MUTED = "#ffd7a8", "#8c7a99"

# Never disable/uninstall these: the TV would lose Home, settings, Play services or the shell itself.
CRITICAL = {
    "android", "com.android.systemui", "com.android.settings", "com.android.tv.settings",
    "com.android.providers.settings", "com.android.shell", "com.google.android.gms",
    "com.google.android.gsf", "com.android.packageinstaller", "com.google.android.packageinstaller",
    "com.android.phone", "com.android.inputdevices", "com.android.providers.media",
    "com.google.android.tvlauncher", "com.google.android.apps.tv.launcherx", "com.amazon.tv.launcher",
    "com.android.bluetooth", "com.android.externalstorage",
}


def gauge(value, maximum, width=20):
    if not maximum:
        return "▱" * width
    filled = max(0, min(width, round(width * value / maximum)))
    return "▰" * filled + "▱" * (width - filled)


def level_color(pct):
    return RED if pct >= 90 else ORANGE if pct >= 75 else GREEN


# ---------- dialogs ----------------------------------------------------------
class ConfirmDialog(ModalScreen):
    BINDINGS = [("escape", "no", "cancelar"), ("y", "yes", "sí"), ("n", "no", "no")]

    def __init__(self, title, detail, danger=True):
        super().__init__()
        self.title_text, self.detail, self.danger = title, detail, danger

    def compose(self):
        with Vertical(id="dialog", classes="danger" if self.danger else ""):
            yield Label(f"[bold]{'⚠ ' if self.danger else ''}{self.title_text}[/]", id="dlg-title")
            yield Static(self.detail, id="dlg-body")
            with Horizontal(id="dlg-buttons"):
                yield Button("Sí, hazlo  \\[y]", id="yes", variant="error" if self.danger else "primary")
                yield Button("Cancelar  \\[Esc]", id="no")

    def on_mount(self):
        self.query_one("#no", Button).focus()  # safe default

    def on_button_pressed(self, event):
        self.dismiss(event.button.id == "yes")

    def action_yes(self):
        self.dismiss(True)

    def action_no(self):
        self.dismiss(False)


class PromptDialog(ModalScreen):
    BINDINGS = [("escape", "cancel", "cancelar")]

    def __init__(self, title, placeholder="", value="", help_text=""):
        super().__init__()
        self.title_text, self.placeholder, self.value, self.help_text = title, placeholder, value, help_text

    def compose(self):
        with Vertical(id="dialog"):
            yield Label(f"[bold]{self.title_text}[/]", id="dlg-title")
            if self.help_text:
                yield Static(self.help_text, id="dlg-body")
            yield Input(value=self.value, placeholder=self.placeholder, id="dlg-input")
            yield Static(f"[{MUTED}]Enter acepta · Esc cancela[/]")

    def on_mount(self):
        self.query_one("#dlg-input", Input).focus()

    def on_input_submitted(self, event):
        self.dismiss(event.value.strip() or None)

    def action_cancel(self):
        self.dismiss(None)


# ---------- base -----------------------------------------------------------
class Panel(Vertical):
    """A tab body. `bg` runs fn(tv) on a thread and hands the result to `done`."""

    def bg(self, fn, done=None, what=""):
        app = self.app
        if not app.host and not isinstance(self, DevicesPanel):
            self.note(f"[{ORANGE}]conecta una TV primero: F9[/]")
            return

        def run():
            try:
                result = fn(app.tv)
            except Exception as e:
                app.ui_log(f"{what}: {e}" if what else str(e), "err")
                app.call_from_thread(self.note, f"[{RED}]⚠ {esc(str(e))}[/]")
                return
            if done:
                app.call_from_thread(self._deliver, done, result)

        threading.Thread(target=run, daemon=True).start()

    def _deliver(self, done, result):
        if not (self.is_mounted and self.app.is_running):  # closed while the TV answered
            return
        try:
            done(result)
        except NoMatches:
            if self.app.is_running and self.is_mounted:
                raise  # a real bug, not teardown

    def note(self, text):
        try:
            self.query_one(".note", Static).update(text)
        except Exception:
            pass

    def confirm(self, title, detail, then, danger=True):
        self.app.push_screen(ConfirmDialog(title, detail, danger), lambda ok: ok and then())

    def ask(self, title, then, placeholder="", value="", help_text=""):
        self.app.push_screen(PromptDialog(title, placeholder, value, help_text),
                             lambda v: v is not None and then(v))

    def refresh_data(self):  # tabs override
        pass

    def table(self):
        return self.query_one(DataTable)

    def selected(self):
        t = self.table()
        rows = getattr(self, "rows", [])
        if t.row_count and 0 <= t.cursor_row < len(rows):
            return rows[t.cursor_row]
        return None


def make_table(id_, *cols):
    t = DataTable(id=id_, cursor_type="row", zebra_stripes=True)
    t.add_columns(*cols)
    return t


# ---------- monitor (htop) ---------------------------------------------------
class MonitorPanel(Panel):
    BINDINGS = [
        Binding("k", "kill", "cerrar app"),
        Binding("b", "restrict", "sin 2º plano"),
        Binding("r", "refresh", "refrescar"),
    ]
    rows = []
    _busy = False

    def compose(self):
        yield Static(f"[{MUTED}]midiendo…[/]", id="mon-head")
        yield make_table("mon-table", "PID", "RAM", "CPU%", "E", "PROCESO")
        yield Static(f"[{MUTED}]k cierra la app seleccionada · b le quita el segundo plano · se actualiza solo cada 3 s[/]",
                     classes="note")

    def on_mount(self):
        self.set_interval(3, self._tick)

    def _tick(self):
        if self.app.active_tab() == "tab-monitor":
            self.refresh_data()

    def refresh_data(self):
        if self._busy:
            return
        self._busy = True

        def fetch(tv):
            return sysm.memory(tv), sysm.cpu_busy(tv), sysm.processes(tv)

        def show(res):
            self._busy = False
            self._show(*res)

        def run():
            try:
                res = fetch(self.app.tv)
            except Exception as e:
                self._busy = False
                self.app.call_from_thread(self.note, f"[{RED}]⚠ {esc(str(e))}[/]")
                return
            self.app.call_from_thread(show, res)

        threading.Thread(target=run, daemon=True).start()

    def _show(self, mem, cpu, procs):
        total = mem.get("MemTotal", 0) // 1024
        avail = mem.get("MemAvailable", 0) // 1024
        used = total - avail
        swt, swf = mem.get("SwapTotal", 0) // 1024, mem.get("SwapFree", 0) // 1024
        ram_pct = 100 * used // total if total else 0
        lines = [
            f"[{MUTED}]RAM [/] [{level_color(ram_pct)}]{gauge(used, total, 30)}[/] "
            f"[{TEXT}]{used}/{total} MB[/] [{MUTED}]libre[/] [{level_color(ram_pct)}]{avail} MB[/]"
            + (f"  [bold {RED}]⚠ riesgo de cuelgue con vídeo DRM[/]" if avail < 120 else ""),
        ]
        if swt:
            sw_used = swt - swf
            lines.append(f"[{MUTED}]SWAP[/] [{PURPLE}]{gauge(sw_used, swt, 30)}[/] [{TEXT}]{sw_used}/{swt} MB[/]")
        if cpu is not None:
            lines.append(f"[{MUTED}]CPU [/] [{level_color(cpu)}]{gauge(cpu, 100, 30)}[/] [{TEXT}]{cpu}%[/]   "
                         f"[{MUTED}]procesos[/] [{TEXT}]{len(procs)}[/]")
        self.query_one("#mon-head", Static).update("\n".join(lines))

        t = self.table()
        keep = t.cursor_row
        t.clear()
        self.rows = procs[:60]
        for p in self.rows:
            mb = p["rss_kb"] / 1024
            color = RED if mb > 120 else ORANGE if mb > 60 else TEXT
            t.add_row(str(p["pid"]), f"[{color}]{mb:5.0f} MB[/]", f"{p['cpu']:.1f}", p["state"],
                      f"[{TEXT}]{esc(p['name'])}[/]")
        if self.rows:
            t.move_cursor(row=min(keep, len(self.rows) - 1))

    def _app_pkg(self):
        p = self.selected()
        if not p:
            return None
        if not p["user"].startswith("u0_a"):
            self.note(f"[{ORANGE}]{esc(p['name'])} es un proceso del sistema: no se cierra desde aquí[/]")
            return None
        return p["name"].split(":")[0]

    def action_kill(self):
        pkg = self._app_pkg()
        if pkg:
            self.bg(lambda tv: tv.shell(f"am force-stop {sysm.sh_quote(pkg)}"),
                    lambda _: (self.app.ui_log(f"cerrada {pkg}", "ok"), self.refresh_data()), "cerrar")

    def action_restrict(self):
        pkg = self._app_pkg()
        if pkg:
            q = sysm.sh_quote(pkg)
            self.bg(lambda tv: tv.shell(f"cmd appops set {q} RUN_ANY_IN_BACKGROUND ignore; am force-stop {q}"),
                    lambda _: (self.app.ui_log(f"{pkg} ya no corre en segundo plano", "ok"), self.refresh_data()),
                    "restringir")

    def action_refresh(self):
        self.refresh_data()


# ---------- storage ----------------------------------------------------------
class StoragePanel(Panel):
    BINDINGS = [
        Binding("t", "trim", "liberar cachés"),
        Binding("c", "clear_data", "borrar datos app"),
        Binding("r", "refresh", "refrescar"),
    ]
    rows = []

    def compose(self):
        yield Static(f"[{MUTED}]midiendo…[/]", id="sto-head")
        yield make_table("sto-table", "APP", "TOTAL", "APK", "DATOS", "CACHÉ")
        yield Static(f"[{MUTED}]t libera la caché de todas las apps (no borra cuentas) · "
                     f"c borra TODOS los datos de la app seleccionada[/]", classes="note")

    def refresh_data(self):
        self.note(f"[{MUTED}]leyendo tamaños (tarda unos segundos)…[/]")
        self.bg(lambda tv: (sysm.storage(tv), sysm.app_sizes(tv)), lambda r: self._show(*r), "almacenamiento")

    def _show(self, df, sizes):
        lines = []
        seen = set()
        for mount, size, used, avail in df:
            if size in seen:  # /sdcard is usually the same partition as /data
                continue
            seen.add(size)
            pct = -(-100 * used // size) if size else 0  # round up like df
            lines.append(f"[{MUTED}]{mount:<8}[/] [{level_color(pct)}]{gauge(used, size, 30)}[/] "
                         f"[{TEXT}]{pct}%[/] [{MUTED}]libre[/] [{level_color(pct)}]{avail // 1024} MB[/]"
                         f" [{MUTED}]de {size // 1024} MB[/]")
        cache = sum(v[2] for v in sizes.values())
        lines.append(f"[{MUTED}]caché recuperable:[/] [{ORANGE}]{sysm.human(cache)}[/]  [{MUTED}](t para liberar)[/]")
        self.query_one("#sto-head", Static).update("\n".join(lines))
        t = self.table()
        t.clear()
        self.rows = sorted(sizes.items(), key=lambda kv: sum(kv[1]), reverse=True)[:80]
        for pkg, (apk, data, cache_b) in self.rows:
            t.add_row(f"[{TEXT}]{esc(pkg)}[/]", f"[{ORANGE}]{sysm.human(apk + data + cache_b)}[/]",
                      sysm.human(apk), sysm.human(data), sysm.human(cache_b))
        self.note(f"[{MUTED}]t libera la caché de todas las apps (no borra cuentas) · "
                  f"c borra TODOS los datos de la app seleccionada[/]")

    def action_trim(self):
        self.confirm("Liberar caché de todas las apps",
                     "Borra solo archivos temporales. No cierra sesiones ni borra ajustes; "
                     "las apps la regeneran al usarlas.",
                     lambda: self.bg(lambda tv: tv.shell("pm trim-caches 999G", timeout=120),
                                     lambda _: (self.app.ui_log("caché liberada", "ok"), self.refresh_data()),
                                     "liberar caché"), danger=False)

    def action_clear_data(self):
        row = self.selected()
        if not row:
            return
        pkg = row[0]
        if pkg in CRITICAL:
            self.note(f"[{RED}]{pkg} es crítica para el sistema: no se borra[/]")
            return
        self.confirm(f"Borrar TODOS los datos de {pkg}",
                     "Se pierden la sesión iniciada, perfiles, descargas y ajustes de esa app. "
                     "Es como reinstalarla. No se puede deshacer.",
                     lambda: self.bg(lambda tv: tv.shell(f"pm clear {sysm.sh_quote(pkg)}"),
                                     lambda out: (self.app.ui_log(f"datos de {pkg}: {out.strip()}", "ok"),
                                                  self.refresh_data()), "borrar datos"))

    def action_refresh(self):
        self.refresh_data()


# ---------- apps -------------------------------------------------------------
class AppsPanel(Panel):
    BINDINGS = [
        Binding("o", "open", "abrir"),
        Binding("d", "toggle_enabled", "activar/desactivar"),
        Binding("u", "uninstall", "desinstalar"),
        Binding("b", "toggle_bg", "2º plano"),
        Binding("i", "install", "instalar APK"),
        Binding("slash", "filter", "filtrar"),
        Binding("r", "refresh", "refrescar"),
    ]
    rows = []
    all_rows = []
    launch = {}

    def compose(self):
        yield Input(placeholder="filtrar por nombre de paquete…  (/)", id="apps-filter")
        yield make_table("apps-table", "PAQUETE", "TIPO", "ESTADO", "TV")
        yield Static(f"[{MUTED}]o abre · d activa/desactiva · u desinstala · b segundo plano · "
                     f"i instala un APK de este PC · / filtra[/]", classes="note")

    def refresh_data(self):
        self.bg(lambda tv: (sysm.packages(tv), sysm.launchable(tv)), lambda r: self._load(*r), "apps")

    def _load(self, pkgs, launch):
        self.launch = launch
        # user apps first, then launchable system apps, then the rest
        self.all_rows = sorted(pkgs, key=lambda p: (not p["user"], p["pkg"] not in launch, p["pkg"]))
        self._redraw()

    def _redraw(self):
        text = self.query_one("#apps-filter", Input).value.strip().lower()
        t = self.table()
        t.clear()
        self.rows = [p for p in self.all_rows if text in p["pkg"].lower()]
        for p in self.rows:
            state = f"[{GREEN}]activa[/]" if p["enabled"] else f"[{RED}]desactivada[/]"
            kind = f"[{ORANGE}]usuario[/]" if p["user"] else f"[{MUTED}]sistema[/]"
            t.add_row(f"[{TEXT}]{esc(p['pkg'])}[/]", kind, state, "▶" if p["pkg"] in self.launch else "")
        self.note(f"[{MUTED}]{len(self.rows)} apps · o abre · d activa/desactiva · u desinstala · "
                  f"b segundo plano · i instala APK · / filtra[/]")

    def on_data_table_row_selected(self, event):
        self.action_open()

    def on_input_changed(self, event):
        if event.input.id == "apps-filter":
            self._redraw()

    def on_input_submitted(self, event):
        if event.input.id == "apps-filter":
            self.table().focus()

    def action_filter(self):
        self.query_one("#apps-filter", Input).focus()

    def action_refresh(self):
        self.refresh_data()

    def action_open(self):
        p = self.selected()
        if p:
            self.app.launch_pkg(p["pkg"])

    def _guard(self, p, verb):
        if p["pkg"] in CRITICAL or p["pkg"] == getattr(self.app, "home_pkg", ""):
            self.note(f"[{RED}]{p['pkg']} es crítica (Home, ajustes o servicios): no se puede {verb}[/]")
            return False
        return True

    def action_toggle_enabled(self):
        p = self.selected()
        if not p or not self._guard(p, "desactivar"):
            return
        q = sysm.sh_quote(p["pkg"])
        if p["enabled"]:
            self.confirm(f"Desactivar {p['pkg']}",
                         "Desaparece y deja de ejecutarse, pero NO se borra: puedes reactivarla aquí con d. "
                         "Las actualizaciones de Play Store pueden reactivarla.",
                         lambda: self.bg(lambda tv: tv.shell(f"pm disable-user --user 0 {q}"),
                                         lambda out: self._done(out), "desactivar"))
        else:
            self.bg(lambda tv: tv.shell(f"pm enable {q}"), lambda out: self._done(out), "activar")

    def action_uninstall(self):
        p = self.selected()
        if not p or not self._guard(p, "desinstalar"):
            return
        if not p["user"]:
            self.note(f"[{ORANGE}]{p['pkg']} viene con el sistema: usa d para desactivarla (reversible)[/]")
            return
        q = sysm.sh_quote(p["pkg"])
        self.confirm(f"Desinstalar {p['pkg']}",
                     "Se borra la app con todos sus datos y sesiones. Para recuperarla tendrás que "
                     "instalarla de nuevo.",
                     lambda: self.bg(lambda tv: tv.shell(f"pm uninstall {q}", timeout=60),
                                     lambda out: self._done(out), "desinstalar"))

    def action_toggle_bg(self):
        p = self.selected()
        if not p:
            return
        pkg = p["pkg"]
        q = sysm.sh_quote(pkg)

        def flip(tv):
            allowed = sysm.background_allowed(tv, pkg)
            tv.shell(f"cmd appops set {q} RUN_ANY_IN_BACKGROUND {'ignore' if allowed else 'allow'}")
            if allowed:
                tv.shell(f"am force-stop {q}")
            return allowed

        self.bg(flip, lambda was: self.app.ui_log(
            f"{pkg}: segundo plano {'BLOQUEADO' if was else 'permitido'}", "ok"), "segundo plano")

    def action_install(self):
        self.ask("Instalar APK desde este PC", self._install, placeholder="/ruta/a/la/app.apk",
                 help_text="Ruta de un archivo .apk de este computador. Si ya está instalada se actualiza.")

    def _install(self, path):
        path = os.path.expanduser(path)
        if not (os.path.isfile(path) and path.lower().endswith(".apk")):
            self.note(f"[{RED}]no encuentro un .apk en {path}[/]")
            return
        self.note(f"[{ORANGE}]subiendo e instalando {os.path.basename(path)}…[/]")
        self.bg(lambda tv: tv.install(path), lambda out: self._done(out), "instalar")

    def _done(self, out):
        out = (out or "").strip() or "hecho"
        self.app.ui_log(out, "err" if "Failure" in out or "Error" in out else "ok")
        self.note(f"[{GREEN}]{esc(out)}[/]")
        self.refresh_data()


# ---------- diagnosis --------------------------------------------------------
class DiagnosePanel(Panel):
    BINDINGS = [
        Binding("f", "fix", "aplicar arreglo"),
        Binding("r", "refresh", "diagnosticar"),
    ]
    rows = []

    def compose(self):
        yield Static(f"[{MUTED}]r ejecuta el diagnóstico · f aplica el arreglo de la fila (si tiene ⚙)[/]",
                     id="diag-head")
        yield make_table("diag-table", " ", "HALLAZGO", "ARREGLO")
        yield Static("", id="diag-detail")
        yield Static("", classes="note")

    def refresh_data(self):
        self.note(f"[{ORANGE}]⬡ analizando memoria, reinicios, almacenamiento y procesos…[/]")
        fg = (self.app._snapshot or ("",))[0]
        self.bg(lambda tv: sysm.diagnose(tv, fg), self._show, "diagnóstico")

    def _show(self, found):
        t = self.table()
        t.clear()
        self.rows = found
        icon = {sysm.BAD: f"[bold {RED}]✖[/]", sysm.WARN: f"[bold {ORANGE}]▲[/]", sysm.OK: f"[bold {GREEN}]●[/]"}
        for f in found:
            t.add_row(icon[f["level"]], f"[{TEXT}]{esc(f['title'])}[/]", f"[{GREEN}]⚙ f[/]" if f["fix"] else "")
        bad = sum(f["level"] == sysm.BAD for f in found)
        warn = sum(f["level"] == sysm.WARN for f in found)
        self.note(f"[{RED}]{bad} graves[/] · [{ORANGE}]{warn} avisos[/] · [{MUTED}]r repite · f arregla la fila[/]")
        self._detail()

    def on_data_table_row_highlighted(self, event):
        self._detail()

    def _detail(self):
        f = self.selected()
        text = ""
        if f:
            text = f"[{TEXT}]{esc(f['detail'])}[/]"
            if f["fix"]:
                text += f"\n[{MUTED}]arreglo:[/] [{GREEN}]{esc(f['fix'])}[/]"
        self.query_one("#diag-detail", Static).update(text)

    def action_fix(self):
        f = self.selected()
        if not f or not f["fix"]:
            self.note(f"[{MUTED}]esa fila no tiene arreglo automático[/]")
            return
        self.confirm(f"Arreglar: {f['title']}", f"Se ejecutará en la TV:\n\n{f['fix']}",
                     lambda: self.bg(lambda tv: tv.shell(f["fix"], timeout=120),
                                     lambda _: (self.app.ui_log(f"arreglado: {f['title']}", "ok"),
                                                self.refresh_data()), "arreglo"), danger=False)

    def action_refresh(self):
        self.refresh_data()


# ---------- wallpaper (CleanYourTV launcher) ---------------------------------
IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp")


class WallpaperPanel(Panel):
    BINDINGS = [
        Binding("a", "add", "añadir imágenes"),
        Binding("f", "pin", "fijar este"),
        Binding("o", "rotation", "rotación"),
        Binding("x", "delete", "borrar"),
        Binding("r", "refresh", "refrescar"),
    ]
    rows = []
    available = False

    def compose(self):
        yield Static(f"[{MUTED}]leyendo…[/]", id="wall-head")
        yield make_table("wall-table", "#", "IMAGEN")
        yield Static("", classes="note")

    def refresh_data(self):
        def fetch(tv):
            installed = sysm.LAUNCHER_PKG in tv.shell(f"pm list packages {sysm.LAUNCHER_PKG}")
            if not installed:
                return None
            return sysm.launcher_config(tv), sysm.wallpapers(tv)

        self.bg(fetch, self._show, "fondos")

    def _show(self, res):
        t = self.table()
        t.clear()
        self.available = res is not None
        if not res:
            self.rows = []
            self.query_one("#wall-head", Static).update(
                f"[{ORANGE}]Esta TV no usa el launcher CleanYourTV.[/]\n[{MUTED}]Los launchers de Android TV / "
                f"Google TV / Fire TV no permiten cambiar el fondo por ADB. Instala el launcher de este "
                f"repo (pestaña APPS → i) para usar fondos propios.[/]")
            self.note("")
            return
        cfg, files = res
        self.rows = files
        mins = cfg.get("wallpaper_rotation_minutes", 0)
        mode = f"cambia cada {mins} min ({cfg.get('wallpaper_order', 'shuffle')})" if mins else "fijo"
        self.query_one("#wall-head", Static).update(
            f"[{MUTED}]fondo[/] [{GREEN if cfg.get('wallpaper', True) else RED}]"
            f"{'activado' if cfg.get('wallpaper', True) else 'desactivado'}[/] · [{TEXT}]{mode}[/] · "
            f"[{MUTED}]oscurecido[/] [{TEXT}]{cfg.get('wallpaper_dim', 0)}%[/] · "
            f"[{TEXT}]{len(files)}[/] [{MUTED}]imágenes en la TV[/]")
        for i, name in enumerate(files, 1):
            t.add_row(str(i), f"[{TEXT}]{esc(name)}[/]")
        self.note(f"[{MUTED}]a sube imágenes o una carpeta (sin modificarlas) · f fija la seleccionada · "
                  f"o cambia la rotación · x borra[/]")

    def _ready(self):
        if not self.available:
            self.note(f"[{ORANGE}]necesita el launcher CleanYourTV en la TV[/]")
        return self.available

    def _apply(self, msg):
        self.app.ui_log(msg, "ok")
        self.refresh_data()

    def action_add(self):
        if self._ready():
            self.ask("Añadir fondos", self._add, placeholder="~/Imágenes/fondo.jpg  o  ~/Imágenes/carpeta",
                     help_text="Una imagen o una carpeta de este PC. Se suben tal cual, sin recomprimir, "
                               "y entran en la rotación.")

    def _add(self, path):
        path = os.path.expanduser(path)
        if os.path.isdir(path):
            files = [os.path.join(path, f) for f in sorted(os.listdir(path)) if f.lower().endswith(IMAGE_EXT)]
        elif os.path.isfile(path) and path.lower().endswith(IMAGE_EXT):
            files = [path]
        else:
            self.note(f"[{RED}]no encuentro imágenes en {path}[/]")
            return
        self.note(f"[{ORANGE}]subiendo {len(files)} imagen(es)…[/]")

        def upload(tv):
            tv.shell(f"mkdir -p {sysm.LAUNCHER_DIR}/wallpapers")
            for f in files:
                tv.push(f, f"{sysm.LAUNCHER_DIR}/wallpapers/{os.path.basename(f)}")
            cfg = sysm.launcher_config(tv)
            if not cfg.get("wallpaper_rotation_minutes"):
                cfg["wallpaper_rotation_minutes"] = 30
            cfg["wallpaper"] = True
            sysm.write_launcher_config(tv, cfg)
            tv.shell(sysm.RESTART_LAUNCHER, timeout=30)
            return len(files)

        self.bg(upload, lambda n: self._apply(f"{n} fondo(s) subidos; el launcher se reinició"), "subir fondos")

    def action_pin(self):
        if not self._ready() or not self.selected():
            return
        name = self.selected()
        src = sysm.sh_quote(f"{sysm.LAUNCHER_DIR}/wallpapers/{name}")

        def pin(tv):
            tv.shell(f"cp {src} {sysm.LAUNCHER_DIR}/wallpaper.jpg")
            cfg = sysm.launcher_config(tv)
            cfg["wallpaper"] = True
            cfg["wallpaper_rotation_minutes"] = 0  # 0 = the collection is ignored and wallpaper.jpg is shown
            sysm.write_launcher_config(tv, cfg)
            tv.shell(sysm.RESTART_LAUNCHER, timeout=30)

        self.bg(pin, lambda _: self._apply(f"fondo fijo: {name}"), "fijar fondo")

    def action_rotation(self):
        if self._ready():
            self.ask("Cambiar fondo cada… (minutos)", self._rotation, placeholder="30",
                     help_text="Minutos entre fondos (1-1440). 0 = fondo fijo.")

    def _rotation(self, text):
        if not text.isdigit() or int(text) > 1440:
            self.note(f"[{RED}]escribe un número de 0 a 1440[/]")
            return
        mins = int(text)

        def setrot(tv):
            cfg = sysm.launcher_config(tv)
            cfg["wallpaper"] = True
            cfg["wallpaper_rotation_minutes"] = mins
            sysm.write_launcher_config(tv, cfg)
            tv.shell(sysm.RESTART_LAUNCHER, timeout=30)

        self.bg(setrot, lambda _: self._apply(f"rotación: {mins or 'fijo'} min"), "rotación")

    def action_delete(self):
        if not self._ready() or not self.selected():
            return
        name = self.selected()
        path = sysm.sh_quote(f"{sysm.LAUNCHER_DIR}/wallpapers/{name}")
        self.confirm(f"Borrar {name} de la TV", "Se borra la copia de la TV; el original en tu PC no se toca.",
                     lambda: self.bg(lambda tv: tv.shell(f"rm -f {path}"),
                                     lambda _: self._apply(f"borrado {name}"), "borrar fondo"))

    def action_refresh(self):
        self.refresh_data()


# ---------- devices ------------------------------------------------------------
HOWTO = (
    f"[{ORANGE}]Conectar otra TV (Android TV, Google TV, Fire TV, TV box Android):[/]\n"
    f"[{TEXT}]1.[/] En la TV: Ajustes › Información › pulsa 7 veces «Compilación» (activa Opciones de desarrollador).\n"
    f"[{TEXT}]2.[/] Opciones de desarrollador › activa «Depuración USB» (y «Depuración por red / ADB» si existe)."
    f" Fire TV: Mi Fire TV › Acerca de › pulsa 7 veces el nombre › «Depuración ADB».\n"
    f"[{TEXT}]3.[/] Aquí: s escanea la red o escribe la IP abajo. La 1.ª vez acepta el aviso en la TV.\n"
    f"[{MUTED}]Samsung (Tizen), LG (webOS) y Roku no usan Android: no aceptan ADB.[/]"
)


class DevicesPanel(Panel):
    BINDINGS = [
        Binding("s", "scan", "escanear red"),
        Binding("x", "forget", "olvidar"),
    ]
    rows = []
    found = []

    def compose(self):
        yield Static("", id="dev-current")
        yield make_table("dev-table", "IP", "PUERTO", "NOMBRE", "ORIGEN")
        yield Input(placeholder="IP de la TV, p. ej. 192.168.1.50  o  192.168.1.50:5555   (Enter conecta)",
                    id="dev-input")
        yield Static(HOWTO, id="dev-howto")
        yield Static("", classes="note")

    def refresh_data(self):
        self._redraw()
        if not self.app.host:
            self.query_one("#dev-current", Static).update(f"[{ORANGE}]ninguna TV conectada todavía[/]")
            return
        self.bg(sysm.device_info, self._show_current, "info de la TV")

    def _show_current(self, info):
        self.app.device_info = info
        self.query_one("#dev-current", Static).update(
            f"[{MUTED}]conectado a[/] [bold {GREEN}]{esc(info['maker'])} {esc(info['model'])}[/] "
            f"[{MUTED}]({esc(info['device'])}) · Android {esc(info['android'])} · {self.app.host}:{self.app.port}[/]")

    def _redraw(self):
        saved = devices_mod.load()
        keys = {(d["host"], d.get("port", 5555)) for d in saved}
        self.rows = [(d["host"], d.get("port", 5555), d.get("name", ""), "guardada") for d in saved]
        self.rows += [(h, 5555, "", "encontrada en la red") for h in self.found if (h, 5555) not in keys]
        t = self.table()
        t.clear()
        for host, port, name, origin in self.rows:
            here = host == self.app.host and port == self.app.port
            t.add_row(f"[{GREEN if here else TEXT}]{'◉ ' if here else ''}{host}[/]", str(port),
                      f"[{TEXT}]{esc(name)}[/]", f"[{MUTED}]{origin}[/]")

    def action_scan(self):
        self.note(f"[{ORANGE}]⬡ buscando TVs con ADB abierto en tu red (unos segundos)…[/]")

        def scan(_tv):
            return devices_mod.scan()

        def show(hosts):
            self.found = hosts
            self._redraw()
            self.note(f"[{GREEN}]{len(hosts)} equipo(s) con ADB en la red[/] · [{MUTED}]Enter conecta el seleccionado[/]")

        self.bg(scan, show, "escaneo")

    def on_data_table_row_selected(self, event):
        self.action_connect()

    def action_connect(self):
        r = self.selected()
        if r:
            self.app.switch_tv(r[0], r[1])

    def on_input_submitted(self, event):
        if event.input.id != "dev-input":
            return
        target = devices_mod.parse_target(event.value)
        if not target:
            self.note(f"[{RED}]escribe una IP válida, p. ej. 192.168.1.50[/]")
            return
        event.input.value = ""
        self.app.switch_tv(*target)

    def action_forget(self):
        r = self.selected()
        if r and r[3] == "guardada":
            devices_mod.forget(r[0], r[1])
            self._redraw()


# ---------- clean (CleanYourTV) -----------------------------------------------
class CleanPanel(Panel):
    BINDINGS = [
        Binding("g", "fetch", "descargar CleanYourTV"),
        Binding("l", "pick", "elegir lista"),
        Binding("a", "apply", "limpiar"),
        Binding("i", "install", "instalar launcher"),
        Binding("k", "check", "comprobar"),
        Binding("x", "refix", "re-limpiar"),
        Binding("u", "undo", "deshacer"),
    ]
    rows = []
    list_name = None
    busy = False
    pending = 0
    launcher = None  # (installed, version, is_home)

    def compose(self):
        yield Static(f"[{MUTED}]buscando la lista de limpieza de esta TV…[/]", id="clean-head")
        yield make_table("clean-table", "PAQUETE", "EN LA TV", "POR QUÉ")
        yield RichLog(id="clean-log", markup=True, wrap=True)
        yield Static("", classes="note")

    def on_mount(self):
        self.query_one("#clean-log").border_title = "consola"

    def refresh_data(self):
        if not clean_mod.available():
            self.query_one("#clean-head", Static).update(
                f"[{ORANGE}]Falta CleanYourTV[/] [{MUTED}](las listas de limpieza de 200+ modelos y el launcher)."
                f"[/]\n[{TEXT}]g[/] [{MUTED}]lo descarga ahora con git en {esc(clean_mod.DATA_COPY)} · o pon su "
                f"carpeta en $REMO_CLEANYOURTV[/]")
            return
        info = self.app.device_info
        if info and not self.list_name:
            found = clean_mod.candidates(info)
            self.list_name = found[0] if found else None
        name = self.list_name

        def fetch(tv):
            pkgs = {p["pkg"]: p for p in sysm.packages(tv)}
            ver = tv.shell(f"dumpsys package {clean_mod.LAUNCHER_PKG} | grep -m1 versionName").strip()
            home = tv.shell("cmd package resolve-activity --brief -a android.intent.action.MAIN "
                            "-c android.intent.category.HOME | tail -1").strip()
            entries = []
            if name:
                with open(clean_mod.list_path(name), encoding="utf-8", errors="replace") as f:
                    text = f.read()
                entries = clean_mod.parse_list(text)
            return pkgs, ver, home, entries

        self.bg(fetch, self._show, "limpieza")

    def _show(self, res):
        pkgs, ver, home, entries = res
        installed = clean_mod.LAUNCHER_PKG in pkgs
        is_home = home.startswith(clean_mod.LAUNCHER_PKG)
        self.launcher = (installed, ver.replace("versionName=", ""), is_home)
        t = self.table()
        t.clear()
        self.rows = entries
        pending = 0
        for pkg, why in entries:
            p = pkgs.get(pkg)
            if p is None:
                state = f"[{MUTED}]no está[/]"
            elif p["enabled"]:
                state = f"[{ORANGE}]▲ activa[/]"
                pending += 1
            else:
                state = f"[{GREEN}]✓ desactivada[/]"
            t.add_row(f"[{TEXT}]{esc(pkg)}[/]", state, f"[{MUTED}]{esc(why[:70])}[/]")
        self.pending = pending
        if self.list_name:
            lst = (f"[{MUTED}]lista[/] [{TEXT}]examples/{esc(self.list_name)}[/] · "
                   + (f"[{ORANGE}]{pending} por limpiar[/]" if pending else f"[{GREEN}]✓ todo limpio[/]")
                   + f" [{MUTED}]de {len(entries)}[/]")
        else:
            lst = (f"[{ORANGE}]no hay lista para este modelo[/] [{MUTED}]· l elige una parecida "
                   f"(misma marca o chip)[/]")
        if installed and is_home:
            lau = f"[{GREEN}]◉ launcher CleanYourTV {esc(self.launcher[1])} es el Home[/]"
        elif installed:
            lau = f"[{ORANGE}]launcher instalado pero NO es el Home[/] [{MUTED}]· i lo reinstala y lo fija[/]"
        else:
            lau = f"[{ORANGE}]launcher estilo Apple TV sin instalar[/] [{MUTED}]· i lo compila e instala[/]"
        self.query_one("#clean-head", Static).update(f"{lst}\n{lau}")
        self.note(f"[{MUTED}]a limpia · i instala launcher · k comprueba · x re-limpia lo que volvió · "
                  f"u deshace · l cambia de lista[/]")

    # ---- running the repo scripts ----
    def out(self, line, color=TEXT):
        self.query_one("#clean-log", RichLog).write(f"[{color}]{esc(line)}[/]")

    def _run(self, title, job):
        if self.busy:
            self.note(f"[{ORANGE}]espera: ya hay una tarea en curso[/]")
            return
        self.busy = True
        app = self.app
        host, port = app.host, app.port
        self.out(f"▶ {title}", ORANGE)

        def worker():
            try:
                code = job(host, port, lambda line: app.call_from_thread(self.out, line))
            except Exception as e:
                code = -1
                app.call_from_thread(self.out, f"error: {e}", RED)
            app.call_from_thread(self._finished, title, code)

        threading.Thread(target=worker, daemon=True).start()

    def _finished(self, title, code):
        self.busy = False
        ok = code == 0
        self.out(f"{'✓' if ok else '✖'} {title}: {'terminado' if ok else f'falló (código {code})'}", GREEN if ok else RED)
        self.app.ui_log(f"{title}: {'ok' if ok else 'falló'}", "ok" if ok else "err")
        self.refresh_data()

    def action_fetch(self):
        if clean_mod.available():
            self.note(f"[{GREEN}]CleanYourTV ya está en {esc(clean_mod.REPO)}[/]")
            return
        self._run("descargar CleanYourTV", lambda h, p, out: clean_mod.fetch(out))

    def _need_list(self):
        if not self.list_name:
            self.note(f"[{ORANGE}]primero elige una lista con l[/]")
        return bool(self.list_name)

    def action_pick(self):
        info = self.app.device_info or {}
        found = clean_mod.candidates(info) if info else []
        sugg = ", ".join(found[:5]) or "ninguna por modelo"
        self.ask("Lista de limpieza (carpeta de examples/)", self._pick, placeholder="p. ej. xiaomi-mi-box-s",
                 value=self.list_name or "",
                 help_text=f"Sugeridas para esta TV: {sugg}.\nHay {len(clean_mod.all_lists())} listas en "
                           f"examples/ (una por modelo).")

    def _pick(self, name):
        if name not in clean_mod.all_lists():
            close = [n for n in clean_mod.all_lists() if name.lower() in n][:6]
            self.note(f"[{RED}]no existe examples/{esc(name)}[/]"
                      + (f" [{MUTED}]· ¿quisiste decir {esc(', '.join(close))}?[/]" if close else ""))
            return
        self.list_name = name
        self.refresh_data()

    def action_apply(self):
        if not self._need_list():
            return
        pending, name = self.pending, self.list_name
        self.confirm(f"Limpiar la TV con {name}",
                     f"Se DESACTIVAN {pending} apps del fabricante (telemetría, anuncios, preinstaladas). "
                     "Nada se desinstala y todo se puede deshacer con u.\n\n"
                     "El script protege el Home y la red Wi-Fi. Se guarda un registro antes de tocar nada.",
                     lambda: self._run("limpieza", lambda h, p, out: clean_mod.disable(name, h, p, out)),
                     danger=False)

    def action_install(self):
        installed, ver, is_home = self.launcher or (False, "", False)
        what = f"actualizar el launcher ({ver})" if installed else "instalar el launcher estilo Apple TV"
        self.confirm(f"Compilar e {what}",
                     "Compila el launcher del repo (~1 min), lo instala por Wi-Fi y lo pone como Home. "
                     "El launcher de fábrica se desactiva (no se borra) y si algo falla vuelve solo.",
                     lambda: self._run("instalar launcher", clean_mod.install_launcher), danger=False)

    def action_check(self):
        if self._need_list():
            name = self.list_name
            self._run("comprobar", lambda h, p, out: clean_mod.check(name, h, p, out))

    def action_refix(self):
        if self._need_list():
            name = self.list_name
            self.confirm("Volver a limpiar lo que regresó",
                         "Una actualización puede reactivar apps. Esto desactiva de nuevo solo las de la lista "
                         "que volvieron, con las mismas protecciones.",
                         lambda: self._run("re-limpiar", lambda h, p, out: clean_mod.check(name, h, p, out, fix=True)),
                         danger=False)

    def action_undo(self):
        if not self._need_list():
            return
        name = self.list_name
        self.confirm("Deshacer la limpieza",
                     "Reactiva todo lo que la lista desactivó y devuelve el Home de fábrica, según el registro "
                     "guardado al limpiar.",
                     lambda: self._run("deshacer", lambda h, p, out: clean_mod.restore(name, h, p, out)))
