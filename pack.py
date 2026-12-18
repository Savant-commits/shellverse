#!/usr/bin/env python3
"""Copy the working Shellverse files from this machine into ./files, with personal paths removed."""
import re, sys
from pathlib import Path

HOME = Path.home()
OUT = Path(__file__).resolve().parent / "files"
M = HOME / ".config/hypr/modules"
NEW_S = 'S = str(HOME / ".local/share/shellverse/shells")'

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

for name, src in (("shellverse.py", HOME / ".config/shellverse/shellverse.py"),
                  ("shell-update.py", HOME / ".config/hypr/scripts/shell-update.py")):
    text = re.sub(r'^S = .*$', NEW_S, pick(src), flags=re.M)
    save(name, text.replace(str(HOME), "@HOME@") if str(HOME) in text else text)
save("shell.qml", pick(HOME / ".config/quickshell/shellverse/shell.qml"))
for name in ("noctalias", "tide", "caelestia", "dux", "ii"):
    save(f"binds/{name}-binds.lua", scrub(pick(M / f"{name}-binds.lua")))
save("binds/serpantinum-binds.lua", scrub(pick(M / "serpantinum-binds.lua", M / "serpantinum.lua")))
save("binds/programs.lua", 'return { mainMod = "SUPER" }\n')
for n in ['Theme.qml', 'ShellGrid.qml', 'VerseSettings.qml', 'AddShell.qml', 'VersionManager.qml']:
    save(n, pick(HOME / ".config/quickshell/shellverse" / n))
save("settings.py", pick(HOME / ".config/shellverse/settings.py"))
save("addshell.py", pick(HOME / ".config/shellverse/addshell.py"))

import shutil
save("NavTab.qml", pick(HOME / ".config/quickshell/shellverse/NavTab.qml"))
(OUT / "icons").mkdir(parents=True, exist_ok=True)
for icon in (HOME / ".config/shellverse/icons").glob("*.png"):
    if not (icon.stem.startswith("nav-") or icon.stem in ("noctalia", "illogical", "tide", "caelestia", "serpantinum", "dux")):
        continue  # icons of shells you added stay on this machine
    shutil.copy2(icon, OUT / "icons" / icon.name)
    print("packed icons/" + icon.name)
