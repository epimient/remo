"""ADB-over-TCP client, one persistent connection.

Uses the standard adb key (~/.android/adbkey, the same one the `adb` tool
creates) so a TV that already authorized this computer answers without the
"Allow USB debugging?" prompt again.  If there is none, one is created there.
"""
import os
import re
import threading
import time

from adb_shell.adb_device import AdbDeviceTcp
from adb_shell.auth.keygen import keygen
from adb_shell.auth.sign_pythonrsa import PythonRSASigner

_KEY_DIR = os.path.join(os.path.expanduser("~"), ".android")
_KEY = os.path.join(_KEY_DIR, "adbkey")

# keyevent codes used by the remote
KEY = {
    "up": 19, "down": 20, "left": 21, "right": 22, "ok": 23,
    "back": 4, "home": 3,
    "volup": 24, "voldown": 25, "mute": 164,
    "power": 26, "sleep": 223, "wakeup": 224, "playpause": 126,
    "enter": 66, "focus": 62,
}


def _load_signer():
    """The adb key pair; created on first use (the TV then asks once to allow it)."""
    if not os.path.exists(_KEY):
        os.makedirs(_KEY_DIR, mode=0o700, exist_ok=True)
        keygen(_KEY)  # writes adbkey and adbkey.pub
    return _KEY, _KEY + ".pub"


class TV:
    """Single persistent ADB connection, safe to call from worker threads."""

    def __init__(self, host, port=5555, log=None):
        key, pub = _load_signer()
        try:
            os.chmod(key, 0o600)
        except OSError:
            pass
        self.host, self.port = host, port
        with open(key) as f:
            priv_text = f.read()
        try:
            with open(pub) as f:
                pub_text = f.read()
        except OSError:
            pub_text = ""
        self.signer = PythonRSASigner(pub_text, priv_text)
        self.dev = AdbDeviceTcp(host, port)
        self._lock = threading.RLock()
        self._connected = False
        self.auth_timeout = 8.0
        self.log = log or print

    # ---- connection ------------------------------------------------
    def connected(self):
        with self._lock:
            if self._connected:
                return True
            self.dev = AdbDeviceTcp(self.host, self.port)
            try:
                # a TV that never saw this key shows "Allow USB debugging?": give time to accept it
                self.dev.connect([self.signer], transport_timeout_s=8.0, auth_timeout_s=self.auth_timeout)
                self._connected = True
            except Exception as e:
                self._connected = False
                raise ConnectionError(f"{self.host}:{self.port} no contesta: {e}")
            return True

    def forget(self):
        with self._lock:
            self._connected = False
            try:
                self.dev.close()
            except Exception:
                pass

    # ---- shell ----------------------------------------------------
    def shell(self, cmd, timeout=15.0):
        """Run one shell command, return stdout (empty string on drop)."""
        try:
            self.connected()
            with self._lock:
                out = self.dev.shell(cmd, transport_timeout_s=timeout)
            return out
        except Exception:
            self.forget()
            raise

    def key(self, keycode):
        self.shell(f"input keyevent {keycode}")

    def keys(self, *keycodes):
        """Several keys in one `input` run: each run costs ~1.6 s on a 1 GB stick, the keys inside it are free."""
        if keycodes:
            self.shell("input keyevent " + " ".join(str(k) for k in keycodes))

    def launch(self, uri=None, package=None, force_stop=False, intent="android.intent.action.VIEW"):
        """am start wrapper: pass a uri, a package, or both."""
        parts = ["am start"]
        if force_stop:
            parts.append("-S")
        parts.append(f"-a {intent}")
        if uri:
            parts.append(f'-d "{uri}"')
        cmd = " ".join(parts)
        if package:
            cmd += f" {package}"
        return self.shell(cmd)

    # ---- state ----------------------------------------------------
    def focus_package(self):
        """Package that currently owns the screen, '' if unknown."""
        try:
            out = self.shell("dumpsys window | grep mCurrentFocus")
            m = re.search(r"mCurrentFocus=Window\{[0-9a-f]+ u0 ([\w.]+)/", out)
            return m.group(1) if m else ""
        except Exception:
            return ""

    def wake_state(self):
        """'on' | 'off' ('off' = screen blanked / soft sleep)."""
        try:
            out = self.shell("dumpsys power | grep -m1 mWakefulness=")
            return "off" if "Asleep" in out else "on"
        except Exception:
            return "?"

    def volume(self):
        """Current volume of STREAM MUSIC (0..max) or None."""
        try:
            out = self.shell("media volume --stream 3 --get")
            m = re.search(r"volume is (\d+) in range \[(\d+)\.\.(\d+)\]", out)
            if m:
                return int(m.group(1)), int(m.group(3))
        except Exception:
            pass
        return None

    def set_volume(self, level, maximum=None):
        self.shell(f"media volume --stream 3 --set {int(level)}")

    def playing_package(self):
        """Package whose most recent media audio request is still alive."""
        out = ""
        try:
            out = self.shell("dumpsys audio | grep -E 'requestAudioFocus|abandonAudioFocus' | tail -6")
        except Exception:
            return ""
        latest = None
        for line in out.splitlines():
            m = re.search(r"callingPack=([\w.]+)\s+req=(\d)", line)
            if m:
                latest = (m.group(1), m.group(2))
            if re.search(r"abandonAudioFocus.*callingPack=([\w.]+)", line):
                pass  # abandon lines lack req=; order matters instead
        # prefer the most recent request; abandons mean playback ended
        reqs = re.findall(r"requestAudioFocus\(\).*callingPack=([\w.]+)", out)
        abns = re.findall(r"abandonAudioFocus\(\).*callingPack=([\w.]+)", out)
        if reqs:
            if abns and abns[-1] == reqs[-1]:
                return ""
            return reqs[-1]
        return ""

    def push(self, local_path, device_path):
        self.connected()
        with self._lock:
            self.dev.push(local_path, device_path, transport_timeout_s=120)

    def install(self, apk_path):
        """Install (or update) a local APK; returns pm's output."""
        tmp = "/data/local/tmp/tvremote_install.apk"
        self.push(apk_path, tmp)
        try:
            return self.shell(f"pm install -r {tmp}", timeout=180)
        finally:
            self.shell(f"rm -f {tmp}")

    def screenshot(self, local_path):
        ok = self.shell("screencap -p /sdcard/tvremote_tmp.png", timeout=20)
        with self._lock:
            pull, dummy = self.dev.pull("/sdcard/tvremote_tmp.png", local_path)
        self.shell("rm -f /sdcard/tvremote_tmp.png")
        return os.path.exists(local_path)
