"""Regenerate docs/capturas/*.png with the fake TV (demo data, no real TV or personal data).

Run:  python tools/screenshots.py      (needs ImageMagick `convert` for the PNGs)
"""
import asyncio
import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tests"))
from fake_tv import ANSWERS, FIXTURE_CLEAN, FakeTV  # noqa: E402

os.environ.update(REMO_NO_SPLASH="1", TV_HOST="192.168.1.50", REMO_CLEANYOURTV=FIXTURE_CLEAN)
import remo.app as app_mod  # noqa: E402
import remo.devices as devices_mod  # noqa: E402

devices_mod.STORE = os.path.join(tempfile.mkdtemp(), "devices.json")
ANSWERS.insert(0, ("ls /sdcard/Android/data/com.gathin.tvhome/files/wallpapers",
                   "\n".join(f"{n}.jpg" for n in ("aurora-boreal", "ciudad-neon", "desierto", "montañas",
                                                    "nebulosa", "océano", "tokyo-noche", "volcán"))))
app_mod.TV = FakeTV
OUT = os.path.join(ROOT, "docs", "capturas")
SIZE = (132, 40)


async def shoot(app, pilot, name):
    await pilot.pause(1.2)
    svg = app.save_screenshot(f"{name}.svg", path=tempfile.gettempdir())
    png = os.path.join(OUT, f"{name}.png")
    subprocess.run(["convert", "-density", "96", svg, png], check=True)
    print("✓", os.path.relpath(png, ROOT))


async def main():
    os.makedirs(OUT, exist_ok=True)
    os.environ.pop("REMO_NO_SPLASH")
    app = app_mod.Remote()
    async with app.run_test(size=SIZE) as pilot:
        await shoot(app, pilot, "00-arranque")
        await pilot.press("x")
        await pilot.pause(1)
        app.ui_log("abre netflix", "cmd")
        app.ui_log("▶ abriendo Netflix", "ok")
        await shoot(app, pilot, "01-control")
        await pilot.press("f1")
        await shoot(app, pilot, "02-modo-mando")
        for key, name in (("f3", "03-monitor"), ("f4", "04-almacen"), ("f5", "05-apps"),
                          ("f6", "06-diagnostico"), ("f7", "07-limpieza"), ("f8", "08-fondos"),
                          ("f9", "09-tvs")):
            await pilot.press(key)
            await shoot(app, pilot, name)
        await pilot.press("f5")
        await pilot.pause(0.5)
        await pilot.press("u")
        await shoot(app, pilot, "10-confirmacion")


if __name__ == "__main__":
    if not shutil.which("convert"):
        sys.exit("instala ImageMagick (convert) para generar los PNG")
    asyncio.run(main())
