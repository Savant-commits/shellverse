#!/usr/bin/env python3
"""Copy the working Tom's UI files from this machine into ./files, with personal paths removed."""
import re, sys
from pathlib import Path

HOME = Path.home()
OUT = Path(__file__).resolve().parent / "files"
M = HOME / ".config/hypr/modules"
NEW_S = 'S = str(HOME / ".local/share/tomsui/shells")'

def scrub(text):
    for old, new in ((f"{HOME}/.local/opt/noctalia-qs/bin/qs", "@NQS@"),
                     (f"{HOME}/shell/caelestia/qsbin", "@QSGIT@"),
                     (f"{HOME}/shell", "@SHELLS@"), (str(HOME), "@HOME@")):
        text = text.replace(old, new)
    return text

def pick(*paths):
    for p in paths:
        if p.is_file():
            return p.read_text()
    sys.exit(f"missing: {paths[0]}")

def save(name, text):
    dst = OUT / name
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_text(text)
    print("packed", name)

for name, src in (("tomsui.py", HOME / ".config/tomsui/tomsui.py"),
                  ("shell-update.py", HOME / ".config/hypr/scripts/shell-update.py")):
    text = re.sub(r'^S = .*$', NEW_S, pick(src), flags=re.M)
    save(name, text.replace(str(HOME), "@HOME@") if str(HOME) in text else text)
save("shell.qml", pick(HOME / ".config/quickshell/tomsui/shell.qml"))
for name in ("noctalias", "tide", "caelestia", "dux", "ii"):
    save(f"binds/{name}-binds.lua", scrub(pick(M / f"{name}-binds.lua")))
save("binds/serpantinum-binds.lua", scrub(pick(M / "serpantinum-binds.lua", M / "serpantinum.lua")))
save("binds/programs.lua", pick(M / "programs.lua"))
for n in ['Theme.qml', 'ShellGrid.qml', 'TomSettings.qml']:
    save(n, pick(HOME / ".config/quickshell/tomsui" / n))
save("settings.py", pick(HOME / ".config/tomsui/settings.py"))
