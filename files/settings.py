#!/usr/bin/env python3
"""settings.py get | set <key> <value> | theme <name>"""
import json, re, shutil, subprocess, sys
from pathlib import Path

HOME = Path.home()
CONF = HOME / ".config/shellverse"
HYPR = HOME / ".config/hypr"
MOD = HYPR / "modules"
LOOK = CONF / "appearance.json"
OPTIONS = {"general.gaps_in": "int", "general.gaps_out": "int", "general.border_size": "int",
           "decoration.rounding": "int", "decoration.active_opacity": "float",
           "decoration.inactive_opacity": "float", "decoration.blur.enabled": "bool",
           "decoration.blur.size": "int", "decoration.blur.passes": "int",
           "decoration.shadow.enabled": "bool", "animations.enabled": "bool"}
BIND = re.compile(r'^(\s*hl\.bind\(\s*)((?:mainMod\s*\.\.\s*)?"[^"]*")(\s*,.*)$')

def ctl(*a):
    return subprocess.run(["hyprctl", *a], capture_output=True, text=True).stdout.strip()

def current(key):
    try:
        o = json.loads(ctl("getoption", key.replace(".", ":"), "-j"))
    except (ValueError, OSError):
        return ""
    for k in ("int", "float", "bool", "custom", "css"):
        if k in o:
            v = str(o[k]).split()[0]
            if OPTIONS[key] == "bool":
                return "true" if v.lower() in ("1", "true") else "false"
            return v
    return ""

def combo(expr):
    text = re.findall(r'"([^"]*)"', expr)[0]
    return ("SUPER" + text) if "mainMod" in expr else text

def norm(c):
    return frozenset(p.strip().upper() for p in c.split("+"))

def binds():
    for name in ("binds.lua", "active-binds.lua"):
        path = (MOD / name).resolve()
        if path.is_file():
            for n, line in enumerate(path.read_text().splitlines()):
                m = BIND.match(line)
                if m:
                    yield path, n, m

def state(message=""):
    rows = []
    for path, n, m in binds():
        rest = m[3].lstrip(" ,")
        note = rest.split("--", 1)[1].strip() if " --" in rest else rest[:70]
        if not note:
            found = re.search(r'description = "([^"]*)"', "\n".join(path.read_text().splitlines()[n:n + 6]))
            note = found[1] if found else "bind"
        rows.append(dict(key=f"bind|{path.name}|{n}", label=f"{note}  ({path.stem})", value=combo(m[2])))
    look = [dict(key=k, label=k.replace(".", " › ").replace("_", " "), value=current(k)) for k in OPTIONS]
    print(json.dumps(dict(binds=rows, look=look, message=message)))

def apply(path, text):
    """Write, reload, and undo if Hyprland reports new config errors."""
    old = path.read_text() if path.exists() else None
    before = ctl("configerrors")
    if old is not None:
        shutil.copy2(path, str(path) + ".bak")
    path.write_text(text)
    ctl("reload")
    after = ctl("configerrors")
    if after != before and after not in ("", "no errors"):
        path.write_text(old if old is not None else "")
        ctl("reload")
        return "Hyprland rejected that, so it was undone."
    return "Applied."

def set_look(key, value):
    kind = OPTIONS[key]
    if kind == "bool":
        if value.lower() not in ("true", "false"):
            return "Use true or false."
        v = value.lower() == "true"
    else:
        v = int(value) if kind == "int" else float(value)
        if v < 0 or (kind == "float" and v > 1):
            return "Value out of range."
    data = json.loads(LOOK.read_text()) if LOOK.exists() else {}
    data[key] = v
    tree = {}
    for k, val in data.items():
        *parents, leaf = k.split(".")
        node = tree
        for p in parents:
            node = node.setdefault(p, {})
        node[leaf] = val
    def lua(x):
        if isinstance(x, dict):
            return "{ " + ", ".join(f"{k} = {lua(v)}" for k, v in x.items()) + " }"
        return str(x).lower() if isinstance(x, bool) else str(x)
    main = HYPR / "hyprland.lua"
    line = 'require("modules.shellverse-appearance")'
    target = MOD / "shellverse-appearance.lua"
    target.touch()
    if line not in main.read_text():
        main.write_text(main.read_text().rstrip() + "\n" + line + "\n")
    result = apply(target, f"hl.config({lua(tree)})\n")
    if result == "Applied.":
        LOOK.write_text(json.dumps(data))
    return result

def set_bind(key, value):
    _, name, num = key.split("|")
    value = value.strip()
    if not re.fullmatch(r"[\w: ]+(\+[\w: ]+)*", value):
        return "Write it like SUPER + SHIFT + A."
    rows = list(binds())
    for path, n, m in rows:
        if not (path.name == name and n == int(num)) and norm(combo(m[2])) == norm(value):
            return f"{value} is already used in {path.name}."
    for path, n, m in rows:
        if path.name == name and n == int(num):
            lines = path.read_text().split("\n")
            lines[n] = f'{m[1]}"{value}"{m[3]}'
            return apply(path, "\n".join(lines))
    return "That bind changed. Reopen this page."

if __name__ == "__main__":
    args = sys.argv[1:]
    msg = ""
    try:
        if args[0] == "set":
            msg = set_bind(*args[1:]) if args[1].startswith("bind|") else set_look(*args[1:])
        elif args[0] == "theme":
            (CONF / "theme").write_text(args[1] + "\n")
            msg = "Theme saved."
    except (ValueError, KeyError, OSError) as e:
        msg = f"Not applied: {e}"
    state(msg)
