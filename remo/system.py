"""System data for the monitor, storage, apps and diagnosis tabs.

Every query is a plain shell command that works over ADB without root on
Android TV / Google TV / Fire TV / generic Android boxes (Android 7+).
Parsers are pure functions so they can be checked without a TV
(see test_system.py).
"""
import json
import re

LEANBACK = "android.intent.category.LEANBACK_LAUNCHER"
LAUNCHER = "android.intent.category.LAUNCHER"


# ---------- parsers (pure) -------------------------------------------------
def parse_meminfo(text):
    """/proc/meminfo -> dict of kB values."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"(\w+):\s+(\d+)", line)
        if m:
            out[m.group(1)] = int(m.group(2))
    return out


def parse_ps(text):
    """`ps -A -o PID,USER,RSS,%CPU,S,NAME` -> list of dicts, biggest RSS first."""
    rows = []
    for line in text.splitlines()[1:]:
        parts = line.split(None, 5)
        if len(parts) < 6 or not parts[0].isdigit():
            continue
        pid, user, rss, cpu, state, name = parts
        try:
            rows.append({"pid": int(pid), "user": user, "rss_kb": int(rss),
                         "cpu": float(cpu), "state": state, "name": name.strip()})
        except ValueError:
            continue
    rows.sort(key=lambda r: r["rss_kb"], reverse=True)
    return rows


def parse_top_cpu(text):
    """toybox top header '400%cpu 56%user ... 144%idle' -> busy percent 0-100 or None."""
    m = re.search(r"(\d+)%cpu.*?(\d+)%idle", text)
    if not m:
        return None
    total, idle = int(m.group(1)), int(m.group(2))
    return round(100 * (total - idle) / total) if total else None


def parse_df(text):
    """`df -k` -> list of (mount, size_kb, used_kb, avail_kb)."""
    out = []
    for line in text.splitlines()[1:]:
        p = line.split()
        if len(p) >= 6 and p[1].isdigit():
            out.append((p[5], int(p[1]), int(p[2]), int(p[3])))
    return out


def parse_diskstats(text):
    """`dumpsys diskstats` -> {pkg: (app_bytes, data_bytes, cache_bytes)}."""
    arrays = {}
    for key in ("Package Names", "App Sizes", "App Data Sizes", "Cache Sizes"):
        m = re.search(re.escape(key) + r": (\[.*?\])", text)
        if not m:
            return {}
        arrays[key] = json.loads(m.group(1))
    names = arrays["Package Names"]
    return {
        pkg: (arrays["App Sizes"][i], arrays["App Data Sizes"][i], arrays["Cache Sizes"][i])
        for i, pkg in enumerate(names)
        if i < len(arrays["App Sizes"])
    }


def parse_activities(text):
    """`cmd package query-activities --brief` -> {pkg: 'pkg/activity'}."""
    out = {}
    for line in text.splitlines():
        m = re.match(r"\s*([\w.]+)/([\w.$]+)\s*$", line)
        if m:
            out.setdefault(m.group(1), f"{m.group(1)}/{m.group(2)}")
    return out


def parse_packages(text):
    """`pm list packages` -> set of package names."""
    return {l.split(":", 1)[1].strip() for l in text.splitlines() if l.startswith("package:")}


def human(n_bytes):
    n = float(n_bytes)
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return f"{n:.0f}{unit}" if unit in ("B", "KB") else f"{n:.1f}{unit}"
        n /= 1024


# ---------- queries (need a TV) ---------------------------------------------
def device_info(tv):
    out = tv.shell("getprop ro.product.manufacturer; getprop ro.product.model; "
                   "getprop ro.build.version.release; getprop ro.build.version.sdk; "
                   "getprop ro.product.device")
    p = (out.splitlines() + ["?"] * 5)[:5]
    return {"maker": p[0].strip(), "model": p[1].strip(), "android": p[2].strip(),
            "sdk": int(p[3]) if p[3].strip().isdigit() else 0, "device": p[4].strip()}


def memory(tv):
    return parse_meminfo(tv.shell("cat /proc/meminfo"))


def processes(tv):
    return parse_ps(tv.shell("ps -A -o PID,USER,RSS,%CPU,S,NAME"))


def cpu_busy(tv):
    return parse_top_cpu(tv.shell("top -b -n1 -m1 2>/dev/null | head -4"))


def storage(tv):
    return parse_df(tv.shell("df -k /data /sdcard /system 2>/dev/null"))


def app_sizes(tv):
    return parse_diskstats(tv.shell("dumpsys diskstats", timeout=30))


def launchable(tv):
    """Apps with a TV launcher entry (or a phone one, for Fire TV / generic boxes)."""
    acts = parse_activities(tv.shell(
        f"cmd package query-activities --brief -a android.intent.action.MAIN -c {LEANBACK}"))
    if len(acts) < 3:
        acts.update({k: v for k, v in parse_activities(tv.shell(
            f"cmd package query-activities --brief -a android.intent.action.MAIN -c {LAUNCHER}")).items()
            if k not in acts})
    return acts


def packages(tv):
    """All packages: list of dicts with name, user/system, enabled, bg_allowed."""
    allp = parse_packages(tv.shell("pm list packages"))
    third = parse_packages(tv.shell("pm list packages -3"))
    disabled = parse_packages(tv.shell("pm list packages -d"))
    return [{"pkg": p, "user": p in third, "enabled": p not in disabled} for p in sorted(allp)]


def background_allowed(tv, pkg):
    out = tv.shell(f"cmd appops get {pkg} RUN_ANY_IN_BACKGROUND")
    return "ignore" not in out


def reboot_info(tv):
    out = tv.shell("getprop ro.boot.reboot_mode; getprop sys.boot.reason; cat /proc/uptime")
    p = (out.splitlines() + ["", "", "0"])[:3]
    try:
        up = float(p[2].split()[0])
    except (ValueError, IndexError):
        up = 0.0
    return p[0].strip(), p[1].strip(), up


def lmk_kills(tv):
    """How many times the low-memory killer fired since the log buffers began."""
    out = tv.shell("logcat -d -b all 2>/dev/null | grep -c 'lowmemorykiller: Killing'", timeout=30)
    return int(out.strip()) if out.strip().isdigit() else 0


# ---------- diagnosis --------------------------------------------------------
BAD = "err"
WARN = "warn"
OK = "ok"


def diagnose(tv, foreground=""):
    """List of findings: dict(level, title, detail, fix) - fix is a shell command or None."""
    found = []
    mem = memory(tv)
    total = mem.get("MemTotal", 0) // 1024
    avail = mem.get("MemAvailable", 0) // 1024
    swap_t, swap_f = mem.get("SwapTotal", 0) // 1024, mem.get("SwapFree", 0) // 1024

    mode, reason, up = reboot_info(tv)
    if "watchdog" in mode or "kernel_panic" in reason or "watchdog" in reason:
        found.append(dict(level=BAD, title="Último reinicio forzado por el sistema",
                          detail=f"reboot_mode={mode or '?'} · reason={reason or '?'}. La TV se colgó y "
                                 "el watchdog la reinició. Causa típica en equipos de 1-2 GB: falta de RAM "
                                 "al arrancar vídeo protegido (Netflix, Disney+).",
                          fix=None))
    if up < 600:
        found.append(dict(level=WARN, title=f"Encendida hace {int(up // 60)} min",
                          detail="Un reinicio reciente: si no lo hiciste tú, revisa la causa de arriba.", fix=None))

    if avail and avail < 150:
        level = BAD if avail < 120 else WARN
        found.append(dict(level=level, title=f"RAM libre baja: {avail} MB de {total} MB",
                          detail="Con menos de ~120 MB el vídeo DRM puede colgar la TV. Cierra apps en "
                                 "segundo plano (pestaña MONITOR, tecla k) o restrínge las que se relanzan solas.",
                          fix=None))
    if swap_t and (swap_t - swap_f) > swap_t * 0.6:
        found.append(dict(level=WARN, title=f"Swap muy usada: {swap_t - swap_f} de {swap_t} MB",
                          detail="La memoria comprimida va al límite: el sistema se vuelve lento.", fix=None))

    kills = lmk_kills(tv)
    if kills > 10:
        found.append(dict(level=WARN, title=f"El sistema mató {kills} procesos por falta de memoria",
                          detail="Desde el último arranque. Señal de RAM insuficiente para lo que corre.",
                          fix=None))

    for mount, size, used, avail_kb in storage(tv):
        if mount == "/data" and size:
            pct = -(-100 * used // size)  # round up like df
            if pct >= 85:
                found.append(dict(level=BAD if pct >= 95 else WARN,
                                  title=f"Almacenamiento al {pct}% ({avail_kb // 1024} MB libres)",
                                  detail="Con poco espacio las apps no actualizan y el sistema se ralentiza.",
                                  fix=None))

    sizes = app_sizes(tv)
    cache = sum(v[2] for v in sizes.values())
    if cache > 100 * 1024 * 1024:
        found.append(dict(level=WARN, title=f"{human(cache)} de caché de apps recuperable",
                          detail="Liberarla no borra cuentas ni ajustes: las apps la regeneran.",
                          fix="pm trim-caches 999G"))

    user_pkgs = parse_packages(tv.shell("pm list packages -3"))
    for p in processes(tv)[:12]:
        name = p["name"].split(":")[0]
        if name in user_pkgs and name != foreground and p["rss_kb"] > 80 * 1024:
            found.append(dict(level=WARN, title=f"{name} ocupa {p['rss_kb'] // 1024} MB en segundo plano",
                              detail="Restringir su segundo plano: sigue funcionando al abrirla.",
                              fix=f"cmd appops set {name} RUN_ANY_IN_BACKGROUND ignore; am force-stop {name}"))

    if not found:
        found.append(dict(level=OK, title="Sin problemas detectados", detail="Memoria, almacenamiento y "
                          "reinicios dentro de lo normal.", fix=None))
    return found


# ---------- launcher wallpapers (CleanYourTV launcher only) ------------------
LAUNCHER_PKG = "com.gathin.tvhome"
LAUNCHER_DIR = f"/sdcard/Android/data/{LAUNCHER_PKG}/files"
# Restart Home and re-arm its HOME-key accessibility service (same recipe as tools/theme.sh).
RESTART_LAUNCHER = (
    "a=$(settings get secure enabled_accessibility_services); "
    f"am force-stop {LAUNCHER_PKG}; am start -n {LAUNCHER_PKG}/.MainActivity >/dev/null; "
    f"case \"$a\" in *{LAUNCHER_PKG}*) sleep 1; "
    "settings put secure enabled_accessibility_services ''; settings put secure accessibility_enabled 0; sleep 1; "
    "settings put secure enabled_accessibility_services \"$a\"; settings put secure accessibility_enabled 1 ;; esac"
)


def launcher_config(tv):
    try:
        return json.loads(tv.shell(f"cat {LAUNCHER_DIR}/config.json 2>/dev/null") or "{}")
    except ValueError:
        return {}


def write_launcher_config(tv, cfg):
    text = json.dumps(cfg, indent=2).replace("'", "'\\''")
    tv.shell(f"printf '%s' '{text}' > {LAUNCHER_DIR}/config.json")


def wallpapers(tv):
    out = tv.shell(f"ls {LAUNCHER_DIR}/wallpapers 2>/dev/null")
    return sorted(l.strip() for l in out.splitlines()
                  if l.strip().lower().endswith((".jpg", ".jpeg", ".png", ".webp")))


def sh_quote(s):
    return "'" + str(s).replace("'", "'\\''") + "'"
