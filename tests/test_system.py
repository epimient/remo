"""Checks the system parsers with real output captured from a Mi TV Stick.

Run:  python tests/test_system.py
"""
import os

FIXTURE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "cleanyourtv")
REAL = os.environ.get("REMO_CLEANYOURTV")  # a real CleanYourTV checkout, if you want its lists validated
os.environ["REMO_CLEANYOURTV"] = FIXTURE

from remo import system as s  # noqa: E402

ps = """  PID USER           RSS %CPU S NAME
 3674 u0_a12        86832  1.8 S com.google.android.gms
 6515 u0_a76       146808 38.9 S com.disney.disneyplus
 3204 system        63540  6.2 S system_server
"""
rows = s.parse_ps(ps)
assert rows[0]["name"] == "com.disney.disneyplus" and rows[0]["rss_kb"] == 146808 and rows[0]["cpu"] == 38.9

mem = s.parse_meminfo("MemTotal:        1004412 kB\nMemAvailable:     187512 kB\nSwapTotal: 524284 kB\n")
assert mem["MemAvailable"] == 187512 and mem["SwapTotal"] == 524284

assert s.parse_top_cpu("Tasks: 235\n400%cpu  56%user   3%nice  44%sys 144%idle 153%iow") == 64
assert s.parse_top_cpu("garbage") is None

df = s.parse_df("Filesystem 1K-blocks Used Available Use% Mounted on\n"
                "/dev/block/data   5090928 4233096    808680  84% /data\n")
assert df == [("/data", 5090928, 4233096, 808680)]

ds = s.parse_diskstats('App Size: 1\nPackage Names: ["a.b","c.d"]\nApp Sizes: [10,20]\n'
                       'App Data Sizes: [1,2]\nCache Sizes: [5,6]\n')
assert ds == {"a.b": (10, 1, 5), "c.d": (20, 2, 6)}
assert s.parse_diskstats("nothing") == {}

acts = s.parse_activities("13 activities found:\n  Activity #0:\n    priority=0 match=0x108000\n"
                          "    com.android.vending/com.google.android.finsky.tvmainactivity.TvMainActivity\n"
                          "    com.netflix.ninja/.MainActivity\n")
assert acts == {"com.android.vending": "com.android.vending/com.google.android.finsky.tvmainactivity.TvMainActivity",
                "com.netflix.ninja": "com.netflix.ninja/.MainActivity"}

assert s.parse_packages("package:a.b\npackage:c.d\nnoise") == {"a.b", "c.d"}
assert s.human(576761856) == "550.0MB" and s.human(512) == "512B"
assert s.sh_quote("it's") == "'it'\\''s'"
print("ok: parsers")

# ---- clean: list parsing and model matching -------------------------------
from remo import clean as c

lst = c.parse_list("\ufeff# Xiaomi\n\ncom.miui.tv.analytics\r\ntv.alphonso.alphonso_eula   # ACR tracking\n")
assert lst == [("com.miui.tv.analytics", ""), ("tv.alphonso.alphonso_eula", "ACR tracking")], lst
try:
    c.parse_list("com.ok.pkg\nrm -rf /\n")
    raise AssertionError("a shell command must be refused")
except ValueError:
    pass
assert c.all_lists() == ["xiaomi-mi-box-s", "xiaomi-mitv-aesp0"]
assert c.candidates({"maker": "Xiaomi", "model": "MiTV-AESP0", "device": "aquaman"})[0] == "xiaomi-mitv-aesp0"
assert c.candidates({"maker": "Xiaomi", "model": "MIBOX4", "device": "oneday"})[0] == "xiaomi-mi-box-s"
assert c.candidates({"maker": "Nadie", "model": "X", "device": "zzzz-none"}) == []
if REAL:  # every list of a real checkout must parse the way disable.sh expects
    ex = os.path.join(REAL, "examples")
    for name in os.listdir(ex):
        path = os.path.join(ex, name, "debloat.txt")
        if os.path.isfile(path):
            with open(path, encoding="utf-8", errors="replace") as f:
                c.parse_list(f.read())
    print(f"ok: {len(os.listdir(ex))} listas reales de {REAL}")
print("ok: listas de limpieza")


def test_commands():
    from remo import commands as c
    disney = c.apps.PKG["disneyplus"]
    for text in ('reproduce high potential en disney como Ana', 'play disney "high potential" -u Ana'):
        x = c.parse(text)
        assert (x.kind, x.target, x.query, x.profile) == ("play", disney, "high potential", "Ana"), text
    x = c.parse("Perfiles disney Ana, Luis Sofía")
    assert (x.kind, x.names) == ("profiles", ["Ana", "Luis", "Sofía"])
    assert c.parse("play spotify").kind == "launch" and c.parse("abre netflix").kind == "launch"
    assert c.parse("reproduce gatos en youtube").profile is None
    print("ok: comandos con perfil")


test_commands()
