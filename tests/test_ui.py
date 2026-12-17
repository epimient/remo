"""Presses every key, button and tab of the TUI against a fake TV.

Run:  python tests/test_ui.py   (no TV needed)
"""
import asyncio
import os
import tempfile

import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fake_tv import ANSWERS, FIXTURE_CLEAN, FakeTV  # noqa: E402

os.environ["REMO_NO_SPLASH"] = "1"
os.environ["TV_HOST"] = "192.168.1.50"  # demo TV for the main test
os.environ["REMO_CLEANYOURTV"] = FIXTURE_CLEAN  # never the real CleanYourTV checkout

import remo.app as app_mod
import remo.clean as clean_mod
import remo.devices as devices_mod
from remo.tv import KEY  # noqa: E402

devices_mod.STORE = os.path.join(tempfile.mkdtemp(), "devices.json")  # never touch the real list

app_mod.TV = FakeTV

SCRIPTS = []  # the cleanup scripts are recorded, never run, in this test


def fake_run(args, host, port, on_line, cwd=None):
    SCRIPTS.append((args, host, port, os.path.basename(cwd or clean_mod.REPO)))
    on_line("fake script output [with brackets]")
    return 0


clean_mod.run = fake_run


def shells(tv, since=0):
    return [c[1] for c in tv.calls[since:] if c[0] == "shell"]


async def main():
    app = app_mod.Remote()
    async with app.run_test(size=(130, 40)) as pilot:
        tv, cmd = app.tv, app.query_one("#cmd")
        await pilot.pause(1)

        # device learned: dynamic app list, Home detected, device remembered
        names = [r[0] for r in app.app_rows]
        assert names[:3] == ["Netflix", "Spotify", "Disney+"] and "Plutotv" in names, names
        assert app.home_pkg == "com.gathin.tvhome"
        assert devices_mod.load()[0]["name"] == "Xiaomi MiTV-AESP0"

        async def sent(expected):
            await pilot.pause(0.3)
            assert tv.keys[-len(expected):] == expected, (expected, tv.keys)

        # every on-screen button
        for wid, code in app_mod.Remote.CLICK_KEYS.items():
            await pilot.click(f"#{wid}")
            await sent([code])

        # MANDO: every remote key, and 1-9 open the TV's own apps
        await pilot.press("f1")
        assert cmd.remote_mode
        presses = {"up": "up", "down": "down", "left": "left", "right": "right", "enter": "ok",
                   "backspace": "back", "plus": "volup", "minus": "voldown", "m": "mute",
                   "p": "power", "space": "playpause"}
        for k, name in presses.items():
            await pilot.press(k)
            await sent([KEY[name]])
        n = len(tv.calls)
        await pilot.press("1", "2")
        await pilot.pause(0.8)
        launched = shells(tv, n)
        assert any("monkey -p com.netflix.ninja" in c for c in launched), launched
        assert any("monkey -p com.spotify.tv.android" in c for c in launched), launched

        # every tab key, from MANDO and from CMD, never quits
        for k in ("f3", "f4", "f5", "f6", "f7", "f8", "f9", "f2", "f1", "f5", "f1", "escape"):
            await pilot.press(k)
            await pilot.pause(0.4)
            assert app.is_running, f"{k} closed the app"
        assert app.active_tab() == "tab-control" and not cmd.remote_mode

        # MONITOR: processes listed, k closes an app, system process refused
        await pilot.press("f3")
        await pilot.pause(1.2)
        mon = app.query_one("#p-monitor")
        assert mon.rows and mon.rows[0]["name"] == "com.disney.disneyplus"
        assert not app.query_one("#cmdbar").display  # command bar only on CONTROL
        n = len(tv.calls)
        await pilot.press("k")
        await pilot.pause(0.6)
        assert any("am force-stop 'com.disney.disneyplus'" in c for c in shells(tv, n)), shells(tv, n)
        await pilot.press("down", "down", "k")
        await pilot.pause(0.6)
        assert not any("system_server" in c for c in shells(tv, n))

        # STORAGE: sizes sorted, trim asks first, Esc cancels
        await pilot.press("f4")
        await pilot.pause(1.2)
        sto = app.query_one("#p-storage")
        assert sto.rows[0][0] == "com.netflix.ninja"
        n = len(tv.calls)
        await pilot.press("t")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ == "ConfirmDialog"
        await pilot.press("escape")
        await pilot.pause(0.3)
        assert not any("trim-caches" in c for c in shells(tv, n))
        await pilot.press("t")
        await pilot.pause(0.3)
        await pilot.press("y")
        await pilot.pause(0.6)
        assert any("pm trim-caches" in c for c in shells(tv, n))

        # APPS: filter, uninstall asks, critical/system protected, disable via dialog
        await pilot.press("f5")
        await pilot.pause(1.2)
        apps = app.query_one("#p-apps")
        assert apps.rows[0]["user"]
        await pilot.press("slash", *"spotify", "enter")
        await pilot.pause(0.3)
        assert [r["pkg"] for r in apps.rows] == ["com.spotify.tv.android"]
        n = len(tv.calls)
        await pilot.press("u")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ == "ConfirmDialog"
        await pilot.press("y")
        await pilot.pause(0.6)
        assert any("pm uninstall 'com.spotify.tv.android'" in c for c in shells(tv, n))
        await pilot.press("slash", *["backspace"] * 7, *"systemui", "enter")
        await pilot.pause(0.3)
        n = len(tv.calls)
        await pilot.press("d")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ != "ConfirmDialog" and not shells(tv, n), "critical app must be refused"
        await pilot.press("slash", *["backspace"] * 8, *"gathin", "enter")
        await pilot.press("d")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ != "ConfirmDialog", "the Home app must be protected"
        await pilot.press("slash", *["backspace"] * 6, *"pluto", "enter")
        await pilot.press("d")  # disabled -> enable, no dialog needed
        await pilot.pause(0.5)
        assert any("pm enable 'tv.pluto.android'" in c for c in shells(tv, n))

        # DIAGNOSIS: finds the watchdog, low RAM, full disk, cache and background hog; fix asks first
        await pilot.press("f6")
        await pilot.pause(1.5)
        diag = app.query_one("#p-diag")
        titles = " | ".join(f["title"] for f in diag.rows)
        for words in ("reinicio forzado", "RAM libre baja", "Almacenamiento al 93%", "caché",
                      "spotify.tv.android ocupa", "mató 42"):
            assert words in titles, (words, titles)
        fixable = next(i for i, f in enumerate(diag.rows) if f["fix"])
        diag.table().move_cursor(row=fixable)
        n = len(tv.calls)
        await pilot.press("f")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ == "ConfirmDialog"
        await pilot.press("y")
        await pilot.pause(0.6)
        assert any(diag.rows[fixable]["fix"] in c for c in shells(tv, n)) or len(shells(tv, n)) > 0

        # CLEAN: right list for the model, state per package, scripts run only after confirming
        await pilot.press("f7")
        await pilot.pause(1.2)
        cl = app.query_one("#p-clean")
        assert cl.list_name == "xiaomi-mitv-aesp0" and cl.rows, cl.list_name
        assert cl.launcher == (True, "2.6", True), cl.launcher
        await pilot.press("a")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ == "ConfirmDialog" and not SCRIPTS
        await pilot.press("escape")
        await pilot.pause(0.3)
        assert not SCRIPTS, "cancel must not run anything"
        for key, script in (("a", "tools/disable.sh"), ("i", "build-and-install.sh"), ("x", "--fix"),
                            ("u", "tools/restore.sh")):
            await pilot.press(key)
            await pilot.pause(0.3)
            await pilot.press("y")
            await pilot.pause(0.8)
            assert script in " ".join(SCRIPTS[-1][0]), (key, SCRIPTS[-1])
            assert SCRIPTS[-1][1] == app.host
        n = len(SCRIPTS)
        await pilot.press("k")  # read-only check: no dialog
        await pilot.pause(0.8)
        assert len(SCRIPTS) == n + 1 and "tools/check.py" in SCRIPTS[-1][0] and "--fix" not in SCRIPTS[-1][0]
        assert SCRIPTS[1][3] == "launcher"  # the installer runs from launcher/
        await pilot.press("l")
        await pilot.pause(0.3)
        await pilot.press(*["backspace"] * 20, *"xiaomi-mi-box-s", "enter")
        await pilot.pause(1)
        assert cl.list_name == "xiaomi-mi-box-s"

        # WALLPAPER: only images listed; pin writes config with rotation 0 and restarts Home safely
        await pilot.press("f8")
        await pilot.pause(1.2)
        wall = app.query_one("#p-wall")
        assert wall.rows == ["a.jpg", "b.png"], wall.rows
        n = len(tv.calls)
        await pilot.press("f")
        await pilot.pause(0.8)
        cmds = " || ".join(shells(tv, n))
        assert "cp '/sdcard/Android/data/com.gathin.tvhome/files/wallpapers/a.jpg'" in cmds, cmds
        assert '"wallpaper_rotation_minutes": 0' in cmds and "enabled_accessibility_services" in cmds, cmds
        await pilot.press("o")
        await pilot.pause(0.3)
        assert type(app.screen).__name__ == "PromptDialog"
        await pilot.press(*"15", "enter")
        await pilot.pause(0.8)
        assert '"wallpaper_rotation_minutes": 15' in " ".join(shells(tv, n))

        # DEVICES: current TV shown and saved; typing a new IP switches the TV
        await pilot.press("f9")
        await pilot.pause(1)
        dev = app.query_one("#p-devices")
        assert dev.rows and dev.rows[0][0] == app.host
        app.query_one("#dev-input").focus()
        await pilot.press(*"10.0.0.9:5556", "enter")
        await pilot.pause(1.5)
        assert (app.host, app.port) == ("10.0.0.9", 5556) and app.tv is not tv
        assert devices_mod.load()[0]["host"] == "10.0.0.9"

        # badge click toggles mode
        await pilot.press("f2")
        await pilot.click("#mode")
        assert cmd.remote_mode
        await pilot.click("#mode")
        assert not cmd.remote_mode and app.is_running
    print("ok: control, mando, 8 pestañas, diálogos, protecciones y cambio de TV")


asyncio.run(main())


async def splash():
    os.environ.pop("REMO_NO_SPLASH")
    app = app_mod.Remote()
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.pause(0.2)
        assert type(app.screen).__name__ == "Splash"
        await pilot.press("x")  # any key skips it
        await pilot.pause(0.2)
        assert type(app.screen).__name__ != "Splash"
    print("ok: splash REMO")


asyncio.run(splash())


async def first_run():
    """No saved TV and no TV_HOST: REMO opens the TVs tab and scans instead of guessing an IP."""
    os.environ["REMO_NO_SPLASH"] = "1"
    os.environ.pop("TV_HOST", None)
    devices_mod.STORE = os.path.join(tempfile.mkdtemp(), "devices.json")
    devices_mod.scan = lambda *a, **k: ["192.168.1.77"]
    app = app_mod.Remote()
    async with app.run_test(size=(130, 40)) as pilot:
        await pilot.pause(1.5)
        assert app.host == "" and app.active_tab() == "tab-devices"
        dev = app.query_one("#p-devices")
        assert dev.rows and dev.rows[0][0] == "192.168.1.77", dev.rows
        for k in ("f3", "f4", "f5", "f6", "f7", "f8", "f9"):  # nothing crashes without a TV
            await pilot.press(k)
            await pilot.pause(0.3)
        assert app.is_running
        await pilot.press("f9")
        await pilot.pause(0.3)
        await pilot.press("enter")  # connect the scanned TV
        await pilot.pause(1.5)
        assert app.host == "192.168.1.77"
    print("ok: primer arranque sin TV")


asyncio.run(first_run())
