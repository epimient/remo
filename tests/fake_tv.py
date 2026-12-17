"""A fake TV that answers each shell command with output captured from a real Mi TV Stick.

Used by the tests and by tools/screenshots.py (README captures without a real TV).
"""
import os

FIXTURE_CLEAN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "cleanyourtv")

ANSWERS = [  # (substring of the command, output) - outputs captured from a Mi TV Stick
    ("query-activities", "  com.netflix.ninja/.MainActivity\n  com.disney.disneyplus/com.x.MainActivity\n"
                         "  com.spotify.tv.android/com.spotify.MainActivity\n  com.plutotv.android/.Main\n"),
    ("category.HOME", "com.gathin.tvhome/.MainActivity"),
    ("getprop ro.product.manufacturer", "Xiaomi\nMiTV-AESP0\n9\n28\naquaman"),
    ("versionName", "    versionName=2.6"),
    ("getprop ro.boot.reboot_mode", "watchdog_reboot\nreboot,userrequested\n200.5 300.1"),
    ("/proc/meminfo", "MemTotal: 1004412 kB\nMemAvailable: 100000 kB\nSwapTotal: 524284 kB\nSwapFree: 100000 kB"),
    ("ps -A", "  PID USER RSS %CPU S NAME\n 6515 u0_a76 146808 38.9 S com.disney.disneyplus\n"
              " 3835 u0_a69 116000 3.0 S com.spotify.tv.android\n 3204 system 63540 6.2 S system_server\n"),
    ("top -b", "400%cpu  56%user 3%nice 44%sys 144%idle"),
    ("df -k", "Filesystem 1K-blocks Used Available Use% Mounted on\n/dev/block/data 5090928 4733096 357832 93% /data\n"),
    ("diskstats", 'Package Names: ["com.netflix.ninja","com.spotify.tv.android"]\nApp Sizes: [100000000,90000000]\n'
                  'App Data Sizes: [5000000,7000000]\nCache Sizes: [300000000,200000000]\n'),
    ("pm list packages -3", "package:com.netflix.ninja\npackage:com.spotify.tv.android\npackage:com.disney.disneyplus"),
    ("pm list packages -d", "package:tv.pluto.android"),
    ("pm list packages com.gathin", "package:com.gathin.tvhome"),
    ("pm list packages", "package:com.netflix.ninja\npackage:com.spotify.tv.android\npackage:com.disney.disneyplus\n"
                         "package:tv.pluto.android\npackage:com.android.systemui\npackage:com.gathin.tvhome"),
    ("grep -c 'lowmemorykiller", "42"),
    ("config.json", '{"wallpaper": true, "wallpaper_rotation_minutes": 30}'),
    ("ls /sdcard/Android/data/com.gathin.tvhome/files/wallpapers", "a.jpg\nb.png\nnotes.txt"),
    ("MemAvailable", "MemAvailable: 100000 kB"),
]


class FakeTV:
    def __init__(self, *a, **k):
        self.keys, self.calls = [], []
        self.auth_timeout = 8

    def key(self, code):
        self.keys.append(code)

    def focus_package(self): return "com.disney.disneyplus"
    def wake_state(self): return "on"
    def playing_package(self): return "com.disney.disneyplus"
    def volume(self): return (7, 15)
    def forget(self): pass

    def shell(self, cmd, timeout=15.0):
        self.calls.append(("shell", cmd))
        for needle, out in ANSWERS:
            if needle in cmd:
                return out
        return ""

    def __getattr__(self, name):  # push, install... : just record
        return lambda *a, **k: self.calls.append((name, a, k)) or ""


