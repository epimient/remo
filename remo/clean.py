"""CleanYourTV integration: debloat lists, launcher install, check and undo.

REMO does not re-implement the cleanup: it runs CleanYourTV's own scripts
(tools/disable.sh, tools/restore.sh, tools/check.py,
launcher/build-and-install.sh), which carry the safety guards (never leave
the TV without Home, keep the Wi-Fi owner, record state for undo).

CleanYourTV (MIT, https://github.com/Gathin23/cleanyourtv) is found in
$REMO_CLEANYOURTV, ~/cleanyourtv, or REMO's data folder, where `fetch()`
clones it on request.
"""
import os
import re
import subprocess
import sys

UPSTREAM = "https://github.com/Gathin23/cleanyourtv.git"
DATA_COPY = os.path.join(os.path.expanduser("~"), ".local", "share", "remo", "cleanyourtv")


def find_repo():
    for path in (os.environ.get("REMO_CLEANYOURTV", ""), os.path.expanduser("~/cleanyourtv"), DATA_COPY):
        if path and os.path.isfile(os.path.join(path, "tools", "disable.sh")):
            return path
    return None


REPO = find_repo() or DATA_COPY
EXAMPLES = os.path.join(REPO, "examples")
LAUNCHER_PKG = "com.gathin.tvhome"


def available():
    return os.path.isfile(os.path.join(REPO, "tools", "disable.sh"))


def fetch(on_line):
    """git clone CleanYourTV into REMO's data folder; returns the exit code."""
    global REPO, EXAMPLES
    os.makedirs(os.path.dirname(DATA_COPY), exist_ok=True)
    proc = subprocess.Popen(["git", "clone", "--depth", "1", UPSTREAM, DATA_COPY], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True)
    for line in proc.stdout:
        on_line(line.rstrip("\n"))
    code = proc.wait()
    if code == 0:
        REPO, EXAMPLES = DATA_COPY, os.path.join(DATA_COPY, "examples")
    return code
PKG_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z0-9_]+)+$")  # same rule as disable.sh


def parse_list(text):
    """debloat.txt -> [(package, note)]. Raises ValueError on a non-package entry, like disable.sh."""
    out = []
    for raw in text.lstrip("\ufeff").splitlines():
        line = raw.rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        pkg, _, note = line.partition("#")
        pkg = pkg.split()[0] if pkg.split() else ""
        if not PKG_RE.match(pkg):
            raise ValueError(f"no es un nombre de paquete: {pkg!r}")
        out.append((pkg, note.strip()))
    return out


def header(text, lines=3):
    """First comment lines of a list (model, firmware...)."""
    rows = [l.lstrip("# ").strip() for l in text.splitlines()[:lines] if l.startswith("#")]
    return " ".join(r for r in rows if r)


def slug(text):
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def all_lists():
    try:
        names = sorted(os.listdir(EXAMPLES))
    except OSError:
        return []
    return [n for n in names if os.path.isfile(os.path.join(EXAMPLES, n, "debloat.txt"))]


def list_path(name):
    return os.path.join(EXAMPLES, name, "debloat.txt")


def candidates(info, limit=8):
    """Lists ranked for this TV: model in the folder name > codename in the header > same brand."""
    model, device, maker = slug(info.get("model", "")), info.get("device", "").lower(), slug(info.get("maker", ""))
    scored = []
    for name in all_lists():
        score = 0
        if len(model) >= 3 and model in name:  # a 1-2 letter model would match half the folders
            score += 10
        if maker and name.startswith(maker.split("-")[0]):
            score += 1
        if device and score < 10:
            try:
                with open(list_path(name), encoding="utf-8", errors="replace") as f:
                    head = f.read(600).lower()
            except OSError:
                head = ""
            if re.search(r"\b" + re.escape(device) + r"\b", head):
                score += 5
        if score:
            scored.append((score, name))
    scored.sort(key=lambda s: (-s[0], s[1]))
    return [n for _, n in scored[:limit]]


def ensure_tools_venv():
    """tools/*.sh want tools/venv; REMO's own environment has the same packages (adb-shell, rsa, cryptography)."""
    venv = os.path.join(REPO, "tools", "venv")
    if not os.path.exists(venv):
        os.symlink(sys.prefix, venv)
    return venv


def script_env(host, port):
    env = dict(os.environ, TV_HOST=host, TV_PORT=str(port))
    jdk = os.path.join(REPO, "cleanyourtv-jdk17")
    if "JAVA_HOME" not in env and os.path.isdir(jdk):
        env["JAVA_HOME"] = jdk  # the system Java 21 has no jlink: the launcher builds with 17
    for sdk in (os.path.join(REPO, "cleanyourtv-sdk"), os.path.expanduser("~/Android/Sdk")):
        if "ANDROID_HOME" not in env and os.path.isdir(os.path.join(sdk, "platforms")):
            env["ANDROID_HOME"] = sdk
    return env


def run(args, host, port, on_line, cwd=None):
    """Run a CleanYourTV script, sending each output line to on_line; returns the exit code."""
    ensure_tools_venv()
    proc = subprocess.Popen(args, cwd=cwd or REPO, env=script_env(host, port), stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, text=True, bufsize=1)
    for line in proc.stdout:
        on_line(line.rstrip("\n"))
    return proc.wait()


def disable(name, host, port, on_line):
    return run(["bash", "tools/disable.sh", list_path(name)], host, port, on_line)


def restore(name, host, port, on_line):
    return run(["bash", "tools/restore.sh", list_path(name)], host, port, on_line)


def check(name, host, port, on_line, fix=False):
    py = os.path.join(REPO, "tools", "venv", "bin", "python")
    args = [py, "-I", "tools/check.py"] + (["--fix"] if fix else []) + [list_path(name)]
    return run(args, host, port, on_line)


def install_launcher(host, port, on_line):
    return run(["bash", "build-and-install.sh"], host, port, on_line, cwd=os.path.join(REPO, "launcher"))
