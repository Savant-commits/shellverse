#!/usr/bin/env python3
"""Shellverse backend.
  shellverse.py list | status | stop | restore
  shellverse.py switch <shell>
  shellverse.py check all|<id>  /  update <id> [--stash]  /  rollback <id> [--stash]
Shell definitions: ~/.config/shellverse/shells.json (created on first run).
"""
import json, os, subprocess, sys, time
from pathlib import Path

HOME = Path.home()
S = str(HOME / ".local/share/shellverse/shells")
CONF = HOME / ".config/shellverse/shells.json"
MODULES = HOME / ".config/hypr/modules"
CURRENT = HOME / ".config/shell-switcher/current"
LOGS = HOME / ".cache/shell-switcher"
UPDATER = HOME / ".config/hypr/scripts/shell-update.py"
NQS = str(HOME / ".local/opt/noctalia-qs/bin/qs")
CQS = f"{S}/caelestia/qsbin/usr/bin/quickshell"
CLIB = f"{S}/caelestia/qsbin/usr/lib:$LD_LIBRARY_PATH"
II = str(HOME / ".config/quickshell/ii/shell.qml")
DMS = f"{S}/dux-shell/core/bin/dms"

DEFAULTS = {
  "noctalia": {"name": "Noctalia", "binds": "noctalias-binds.lua",
    "start": [NQS, "-p", f"{S}/noctalia/shell.qml", "-d"],
    "stop": [[NQS, "kill", "-p", f"{S}/noctalia/shell.qml"]]},
  "tide": {"name": "Tide Island", "binds": "tide-binds.lua",
    "start": [f"{S}/Tide-island/local/bin/tide-island"], "stop": []},
  "caelestia": {"name": "Caelestia", "binds": "caelestia-binds.lua",
    "env": {"QML_IMPORT_PATH": f"{S}/caelestia/local/lib/qt6/qml",
            "CAELESTIA_LIB_DIR": f"{S}/caelestia/local/lib", "LD_LIBRARY_PATH": CLIB},
    "start": [CQS, "-d", "-p", f"{S}/caelestia/qs/shell.qml"],
    "stop": [[CQS, "kill", "-p", f"{S}/caelestia/qs/shell.qml"]]},
  "serpantinum": {"name": "Serpantinum", "binds": "serpantinum-binds.lua",
    "cwd": f"{S}/serpantinum",
    "env": {"MAIN_QML": f"{S}/serpantinum/src/quickshell/Shell.qml",
            "PATH": f"{S}/caelestia/qsbin/usr/bin:$PATH", "LD_LIBRARY_PATH": CLIB},
    "start": ["./bin/serpantinumd", "start"],
    "stop": [["./bin/serpantinumd", "stop"], ["pkill", "-x", "serpantinum-core"],
             ["pkill", "-x", "serpantinum-audio"]]},
  "dux": {"name": "Dux Shell", "binds": "dux-binds.lua",
    "start": [DMS, "run"],
    "stop": [["pkill", "-f", "dms run"], ["pkill", "-f", "dms qs"]]},
  "illogical": {"name": "Illogical Impulse", "binds": "illogical-binds.lua",
    "start": ["qs", "-p", II], "stop": [["qs", "kill", "-p", II]]},
}

def load():
    if not CONF.exists():
        CONF.parent.mkdir(parents=True, exist_ok=True)
        CONF.write_text(json.dumps(DEFAULTS, indent=2))
    return json.loads(CONF.read_text())

def environment(shell):
    env = dict(os.environ)
    env.setdefault("LD_LIBRARY_PATH", "")
    env["PATH"] = f"{HOME}/.local/bin:/usr/local/bin:/usr/bin:" + env.get("PATH", "")
    for key, value in shell.get("env", {}).items():
        for name in ("PATH", "LD_LIBRARY_PATH"):
            value = value.replace("$" + name, env[name])
        env[key] = value
    return env

def quiet(cmd, **kw):
    try:
        subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15, **kw)
    except (OSError, subprocess.TimeoutExpired):
        pass

def kill_strays():
    """Kill leftover quickshell processes, but never Shellverse itself."""
    for name in ("qs", "quickshell"):
        for pid in subprocess.run(["pgrep", "-x", name], capture_output=True, text=True).stdout.split():
            try:
                if b"shellverse" not in Path(f"/proc/{pid}/cmdline").read_bytes():
                    os.kill(int(pid), 15)
            except OSError:
                pass

def stop_all(shells):
    for shell in shells.values():
        cwd = shell.get("cwd")
        if cwd and not os.path.isdir(cwd):
            continue
        for cmd in shell["stop"]:
            quiet(cmd, cwd=cwd, env=environment(shell))
    kill_strays()
    time.sleep(1)

def switch(shells, sid):
    if sid not in shells:
        sys.exit(f"unknown shell: {sid} (try: {', '.join(shells)})")
    shell = shells[sid]
    program, cwd = shell["start"][0], shell.get("cwd")
    path = os.path.join(cwd or "", program)
    # check first, so a broken target never leaves you with no shell
    if "/" in program and not os.access(path, os.X_OK):
        quiet(["notify-send", "Shellverse", f"{shell['name']}: {path} not found"])
        sys.exit(f"not found or not executable: {path}")
    stop_all(shells)
    binds = MODULES / shell["binds"]
    if not binds.is_file():
        print(f"binds file missing: {binds} (using empty binds)")
        binds = MODULES / "empty-binds.lua"
        binds.touch()
    active = MODULES / "active-binds.lua"
    active.unlink(missing_ok=True)
    active.symlink_to(binds)
    quiet(["hyprctl", "reload"])
    time.sleep(0.5)
    LOGS.mkdir(parents=True, exist_ok=True)
    with open(LOGS / f"{sid}.log", "w") as log:
        subprocess.Popen(shell["start"], cwd=cwd, env=environment(shell),
                         stdout=log, stderr=log, start_new_session=True)
    CURRENT.parent.mkdir(parents=True, exist_ok=True)
    CURRENT.write_text(sid + "\n")
    quiet(["notify-send", "-t", "2000", "Shellverse", f"Switched to {shell['name']}"])

def normalize(text):
    key = "".join(c for c in text.lower() if c not in " _-")
    return {"illogicalimpulse": "illogical", "ii": "illogical", "tideisland": "tide",
            "duxshell": "dux", "dms": "dux", "removeshell": "stop",
            "brainshell": "stop", "none": "stop"}.get(key, key)

def main():
    args = sys.argv[1:]
    cmd = args[0] if args else ""
    if cmd in ("check", "update", "rollback"):
        os.execv(sys.executable, [sys.executable, str(UPDATER), *args])
    shells = load()
    current = CURRENT.read_text().strip() if CURRENT.exists() else ""
    if cmd == "list":
        print(json.dumps([{"id": k, "name": v["name"], "running": k == current}
                          for k, v in shells.items()]))
    elif cmd == "status":
        print(current or "none")
    elif cmd == "restore" and current:
        switch(shells, current)
    elif cmd == "stop" or (cmd == "switch" and len(args) > 1 and normalize(args[1]) == "stop"):
        stop_all(shells)
        CURRENT.unlink(missing_ok=True)
    elif cmd == "switch" and len(args) > 1:
        switch(shells, normalize(args[1]))
    else:
        print(__doc__)

if __name__ == "__main__":
    main()
