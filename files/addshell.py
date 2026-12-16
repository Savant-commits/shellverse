#!/usr/bin/env python3
"""addshell.py: add and remove your own shells in Shellverse.
  plan <git-link> <name>     clone and inspect (runs nothing from the repo)
  confirm <id> <json>        save your edited commands and open a terminal
  install <id>               (in the terminal) run exactly what you confirmed
  status <id> | cancel <name> | remove <id> | icon <id> <path> | browse
"""
import json, os, re, shlex, shutil, subprocess, sys, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import shellverse as sv

HOME = Path.home()
CONF = HOME / ".config/shellverse"
SHELLS = HOME / ".local/share/shellverse/shells"
ICONS = CONF / "icons"
PENDING = CONF / "pending"
MODULES = sv.MODULES
IMAGES = (".png", ".svg", ".jpg", ".jpeg", ".webp")
PKG = re.compile(r"[a-z0-9][a-z0-9@._+-]*")
RESERVED = {"noctalia", "noctalias", "illogical", "illogicalimpulse", "ii", "tide", "tideisland",
            "caelestia", "serpantinum", "dux", "duxshell", "dms", "stop", "none", "removeshell",
            "brainshell", "all", "active", "empty", "added", "nav"}
# (words in an IPC target or shortcut name, key, label)
WANTED = [("launcher|applauncher", "SUPER + RETURN", "Launcher"),
          ("dashboard|dash", "SUPER + D", "Dashboard"),
          ("sidebar|sidebarright|controlcenter", "SUPER + C", "Sidebar"),
          ("session|power|powermenu", "SUPER + ESCAPE", "Power menu"),
          ("lock|lockscreen", "SUPER + ALT + L", "Lock"),
          ("clipboard", "SUPER + backslash", "Clipboard"),
          ("settings", "SUPER + comma", "Settings"),
          ("wallpaper|wallpaperselector", "SUPER + SHIFT + W", "Wallpapers"),
          ("overview", "SUPER + TAB", "Overview")]


class Problem(Exception):
    pass


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)


def added():
    """A broken added.json must stop us, never be overwritten with an empty one."""
    if not sv.ADDED.exists():
        return {}
    try:
        return json.loads(sv.ADDED.read_text())
    except ValueError as e:
        raise Problem(f"{sv.ADDED} is not valid JSON ({e}). Fix it first.")


def slug(name):
    sid = re.sub(r"[^a-z0-9]", "", name.lower())
    if not sid:
        raise Problem("Give the shell a name with letters or numbers.")
    return sid


def pending(sid):
    try:
        return json.loads((PENDING / f"{sid}.json").read_text())
    except (OSError, ValueError):
        raise Problem("Nothing is waiting to be installed under that name.")


def drop(sid):
    """Delete a shell folder, only if it is a direct child of SHELLS."""
    path = SHELLS / sid
    if re.fullmatch(r"[a-z0-9]+", sid) and path.is_dir() and not path.is_symlink():
        shutil.rmtree(path)


def discard(sid):
    record = PENDING / f"{sid}.json"
    if record.exists() and sid not in added():
        drop(sid)
        record.unlink()


# ---------------------------------------------------------------- detection

def git(*args, cwd=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_LFS_SKIP_SMUDGE="1")
    safe = ["-c", "core.hooksPath=/dev/null", "-c", "protocol.ext.allow=never"]
    p = subprocess.run(["git", *safe, *args], cwd=cwd, env=env, capture_output=True, text=True, timeout=900)
    if p.returncode:
        raise Problem("git failed: " + p.stderr.strip()[-400:])


def read(path):
    try:
        if path.is_symlink() or path.stat().st_size > 400_000:
            return ""
        return path.read_text(errors="replace")
    except OSError:
        return ""


def walk(root):
    for base, dirs, files in os.walk(root):
        rel = Path(base).relative_to(root)
        dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "target", "build")
                   and len(rel.parts) < 5]
        for f in files:
            if not (Path(base) / f).is_symlink():
                yield Path(base) / f


def packages(root, files, base):
    """Package names from PKGBUILD and README install lines. Text is only read, never run."""
    found, hint = set(base), set()
    for f in files:
        if f.suffix == ".sh" and len(f.relative_to(root).parts) <= 3:
            for m in re.finditer(r"^\s*([A-Z_]*PKGS?[A-Z_]*)=\(([^)]*)\)", read(f), re.M):
                for word in re.sub(r"#.*", "", m[2]).split():
                    (hint if "AUR" in m[1] else found).add(word)
        elif f.name == "PKGBUILD":
            for m in re.finditer(r"^\s*(?:make)?depends(?:_x86_64)?\+?=\((.*?)\)", read(f), re.M | re.S):
                for word in re.sub(r"#.*", "", m[1]).split():
                    found.add(re.split(r"[<>=:]", word.strip("'\""))[0])
        elif f.parent == root and f.name.lower().startswith("readme"):
            text = read(f).replace("\\\n", " ")
            for m in re.finditer(r"(?:pacman|yay|paru)[ \t]+-S[a-z]*[ \t]+([^\n]+)", text):
                for word in re.split(r"&&|;|\||#|`", m[1])[0].split():
                    if not word.startswith("-"):
                        found.add(word)
    return sorted(p for p in found if PKG.fullmatch(p)), sorted(p for p in hint if PKG.fullmatch(p))


def split_repo_aur(names):
    if not shutil.which("pacman"):
        return names, []
    def ok(*args):
        return subprocess.run(["pacman", *args], capture_output=True).returncode == 0
    repo, aur = [], []
    for name in names:
        if ok("-T", name):          # already satisfied
            continue
        (repo if ok("-Sp", name) or ok("-Sg", name) else aur).append(name)
    return repo, aur


def used_combos():
    pat = re.compile(r'^\s*hl\.bind\(\s*((?:mainMod\s*\.\.\s*)?"[^"]*")')
    out = set()
    for line in read(MODULES / "binds.lua").splitlines():
        m = pat.match(line)
        if m:
            text = re.findall(r'"([^"]*)"', m[1])[0]
            text = ("SUPER" + text) if "mainMod" in m[1] else text
            out.add(frozenset(p.strip().upper() for p in text.split("+")))
    return out


def ipc_calls(files):
    """IpcHandler targets with no-argument functions, and GlobalShortcut names."""
    targets, shortcuts = {}, []
    for f in files:
        if f.suffix != ".qml":
            continue
        text = read(f)
        for m in re.finditer(r"\b(IpcHandler|GlobalShortcut)\s*\{", text):
            depth, i = 1, m.end()
            while i < len(text) and depth:
                depth += {"{": 1, "}": -1}.get(text[i], 0)
                i += 1
            body = text[m.end():i]
            if m[1] == "IpcHandler":
                t = re.search(r'target\s*:\s*"([\w.-]+)"', body)
                if t:
                    targets.setdefault(t[1], []).extend(re.findall(r"function\s+(\w+)\s*\(\s*\)", body))
            else:
                n = re.search(r'\bname\s*:\s*"([\w.-]+)"', body)
                a = re.search(r'\bappid\s*:\s*"([\w.-]+)"', body)
                if n:
                    shortcuts.append((a[1] if a else "quickshell", n[1]))
    return targets, shortcuts


def make_binds(sid, name, qml, targets, shortcuts):
    lines = [f"-- {name}: keybinds (added by Shellverse). Change keys in Shellverse > Binds > Shell binds.",
             f'hl.bind("SUPER + CTRL + ALT + R", hl.dsp.exec_cmd('
             f'"python3 ~/.config/shellverse/shellverse.py switch {sid}")) -- Restart {name}']
    used, taken, rest = used_combos(), set(), []

    def bind(combo, action, label):
        clash = frozenset(p.strip().upper() for p in combo.split("+")) in used
        lines.append(("-- (key already used in binds.lua) " if clash else "")
                     + f'hl.bind("{combo}", {action}) -- {label}')

    def match(word):
        key = re.sub(r"[^a-z]", "", word.lower())
        for words, combo, label in WANTED:
            if combo not in taken and re.fullmatch(f"(?:{words})(?:toggle|open)?", key):
                taken.add(combo)
                return combo, label

    for target, funcs in targets.items():
        fn = next((f for f in ("toggle", "open", "show", "lock") if f in funcs), funcs[0] if funcs else None)
        if not fn:
            continue
        cmd = shlex.join(["qs", "ipc", "-p", str(qml), "call", target, fn])
        action = f"hl.dsp.exec_cmd({json.dumps(cmd)})"
        hit = match(target)
        if hit:
            bind(hit[0], action, hit[1])
        else:
            rest.append(f'-- hl.bind("SUPER + ", {action}) -- {target} {fn}')
    for appid, short in shortcuts:
        hit = match(short)
        if hit:
            bind(hit[0], f'hl.dsp.global("{appid}:{short}")', hit[1])
    if rest:
        lines += ["", "-- Other actions found in the repo. Add a key and remove the leading -- to use one:", *rest]
    return "\n".join(lines) + "\n"


def q(path):
    return shlex.quote(str(path))


def detect(root, sid, name):
    files = list(walk(root))
    top = {f.name: f for f in files if f.parent == root}
    base, build, notes, start, stop, binds_qml = [], [], [], "", "", None
    local = root / "local"

    cmake = read(top["CMakeLists.txt"]) if "CMakeLists.txt" in top else ""
    if cmake:
        base += ["base-devel", "cmake", "ninja"]
        if "Qt6" in cmake:
            base += ["qt6-base", "qt6-declarative"]
        if "WaylandClient" in cmake:
            base += ["qt6-wayland"]
        build += [f"cmake -B build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_INSTALL_PREFIX={q(local)}",
                  "cmake --build build", "cmake --install build"]
        notes.append("CMake project: check that the install step stays inside this folder.")
    elif "meson.build" in top:
        base += ["base-devel", "meson", "ninja"]
        build += [f"meson setup build --prefix={q(local)}", "meson install -C build"]
    elif "Cargo.toml" in top:
        base += ["base-devel", "rust"]
        build += ["cargo build --release"]
        m = re.search(r'^name\s*=\s*"([\w-]+)"', read(top["Cargo.toml"]), re.M)
        start = q(root / "target/release" / m[1]) if m else ""
    elif "go.mod" in top:
        base += ["go"]
        build += [f"go build -o {q(local / sid)} ."]
        start = q(local / sid)
    elif "Makefile" in top or "makefile" in top:
        base += ["base-devel"]
        build += ["make"]
    if "package.json" in top:
        base += ["nodejs", "npm"]
        build += ["npm ci" if "package-lock.json" in top else "npm install"]
        if re.search(r'"start"\s*:', read(top["package.json"])):
            start = start or "npm start"

    samples = {"examples", "example", "demo", "demos", "templates", "template", "test", "tests", "data", "lib", "docs"}
    real = [f for f in files if not samples & {p.lower() for p in f.relative_to(root).parts[:-1]}]
    qmls = sorted((f for f in real if f.name.lower() == "shell.qml"),
                  key=lambda f: (len(f.relative_to(root).parts), str(f)))
    ags = [f for f in real if f.name in ("app.ts", "app.tsx") and re.search(r"['\"](ags|astal)[/'\"]", read(f))]
    eww = [f for f in real if f.name == "eww.yuck"]
    if qmls:
        binds_qml = qmls[0]
        base += [] if shutil.which("qs") else ["quickshell"]
        start = f"qs -p {q(binds_qml)}"
        stop = f"qs kill -p {q(binds_qml)}"
        if cmake:
            start = f"env QML_IMPORT_PATH={q(local / 'lib/qt6/qml')} " + start
        if len(qmls) > 1:
            notes.append("Other shell.qml files: " + ", ".join(str(f.relative_to(root)) for f in qmls[1:5]))
    elif ags:
        base += ["aylurs-gtk-shell"]
        start = f"ags run {q(ags[0])}"
        stop = "ags quit"
    elif eww:
        base += ["eww"]
        start = f"eww -c {q(eww[0].parent)} daemon --no-daemonize"
        notes.append("eww: windows must be opened too. Add the 'eww open <window>' you want.")
    elif cmake and not start:
        m = re.search(r"(?:qt_)?add_executable\(\s*([\w-]+)", cmake)
        start = q(local / "bin" / m[1]) if m else ""

    entry = ("shell.qml", "app.ts", "app.tsx", "eww.yuck")
    if not start and any(f.name.lower() in entry for f in files if f not in real):
        notes.append("This looks like a toolkit or library: the only shell files are examples. "
                     "Use a repo that is a complete shell.")
    if not start:
        notes.append("Could not tell how to start this shell. Read its README and fill in Start.")
    scripts = sorted(f.name for f in top.values()
                     if f.suffix in (".sh", ".py", ".fish") or f.name in ("setup", "install"))
    if scripts:
        notes.append("Repo scripts NOT included (read one before adding it to Build): " + ", ".join(scripts[:8]))
    if any(f.name.lower().startswith("readme") and ".config/" in read(f) for f in top.values()):
        notes.append("The README mentions ~/.config. If the shell expects to live there, it may need extra setup.")

    names, hint = packages(root, files, base)
    skip = {"quickshell", "quickshell-git"} if shutil.which("qs") else set()
    pacman, aur = split_repo_aur([n for n in names if n not in skip])
    missing = [n for n in hint if n not in skip and n not in pacman + aur]
    if shutil.which("pacman"):
        missing = [n for n in missing if subprocess.run(["pacman", "-T", n], capture_output=True).returncode]
    aur += missing
    icons = [f for f in files if f.suffix.lower() in IMAGES
             and re.search(r"logo|icon", str(f.relative_to(root)), re.I) and f.stat().st_size < 3_000_000]
    icons.sort(key=lambda f: ("logo" not in f.name.lower(), len(f.relative_to(root).parts), len(f.name)))
    targets, shortcuts = ipc_calls(files) if binds_qml else ({}, [])
    return dict(pacman=" ".join(pacman), aur=" ".join(aur), build="\n".join(build), start=start, stop=stop,
                binds=make_binds(sid, name, binds_qml, targets, shortcuts), notes="\n".join(notes),
                icon="", icons=[str(f) for f in icons[:6]])


def plan(url, name):
    url, name = url.strip(), name.strip()
    if not re.fullmatch(r"(https://|ssh://|git@[\w.-]+:)[^\s]+", url):
        raise Problem("Paste a link starting with https://, ssh:// or git@host:")
    sid = slug(name)
    if sid in RESERVED or sid in added() or (MODULES / f"{sid}-binds.lua").exists():
        raise Problem(f"The name “{name}” is already taken. Pick another.")
    if (PENDING / f"{sid}.json").exists() and status(sid)["state"] == "installing":
        raise Problem(f"“{name}” is being installed in a terminal right now.")
    discard(sid)                      # an earlier attempt you did not finish
    root = SHELLS / sid
    if root.exists():
        raise Problem(f"{root} already exists and Shellverse did not create it. Pick another name.")
    SHELLS.mkdir(parents=True, exist_ok=True)
    record = dict(id=sid, name=name, url=url, dir=str(root), state="cloning")
    save_json(PENDING / f"{sid}.json", record)
    try:
        git("clone", "--", url, str(root))
        warn = ""
        try:
            git("submodule", "update", "--init", "--recursive", cwd=root)
        except Problem as e:
            warn = f"\nSubmodules failed to download: {e}"
        record.update(detect(root, sid, name), state="review")
        record["notes"] = (record["notes"] + warn).strip()
    except BaseException:
        discard(sid)
        raise
    save_json(PENDING / f"{sid}.json", record)
    return record


# ---------------------------------------------------------------- install

def words(text):
    names = text.split()
    bad = [n for n in names if not PKG.fullmatch(n)]
    if bad:
        raise Problem("Not a package name: " + " ".join(bad))
    return names


def command(text):
    """A plain command becomes an argument list; anything with shell syntax goes through sh."""
    if re.search(r"[|&;<>$`~*()\n]", text):
        return ["sh", "-c", text]
    try:
        return shlex.split(text)
    except ValueError as e:
        raise Problem(f"Bad quoting in: {text} ({e})")


def check_icon(path):
    path = Path(path).expanduser()
    if not path.is_file() or path.suffix.lower() not in IMAGES:
        raise Problem("The icon must be an existing png, svg, jpg or webp file.")
    return path


def terminal():
    for name, args in ((os.environ.get("TERMINAL", ""), ["-e"]), ("kitty", []), ("foot", []),
                       ("alacritty", ["-e"]), ("ghostty", ["-e"]), ("wezterm", ["start", "--"])):
        if name and shutil.which(name):
            return [name, *args]
    raise Problem(f"No terminal found. Run: python3 {__file__} install <name>")


def confirm(sid, data):
    record = pending(sid)
    for key in ("pacman", "aur", "build", "start", "stop", "binds", "icon"):
        record[key] = str(data.get(key, "")).strip()
    words(record["pacman"]), words(record["aur"])
    if not record["start"]:
        raise Problem("Fill in the start command.")
    command(record["start"])
    if record["stop"]:
        command(record["stop"])
    if record["icon"]:
        check_icon(record["icon"])
    record.update(state="installing", pid=0, started=time.time(), error="")
    save_json(PENDING / f"{sid}.json", record)
    subprocess.Popen([*terminal(), sys.executable, str(Path(__file__).resolve()), "install", sid],
                     start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return dict(state="installing", id=sid)


def set_icon(sid, source):
    source = check_icon(source)
    ICONS.mkdir(parents=True, exist_ok=True)
    new = ICONS / f"{sid}-{int(time.time() * 1000)}{source.suffix.lower()}"
    shutil.copyfile(source, new)
    for old in ICONS.glob(f"{sid}-*"):
        if old != new:
            old.unlink()
    return str(new)


def install(sid):
    record = pending(sid)
    if record["state"] != "installing":
        raise Problem("Confirm the commands in Shellverse first.")
    record["pid"] = os.getpid()
    save_json(PENDING / f"{sid}.json", record)
    root = Path(record["dir"])
    repo, aur = words(record["pacman"]), words(record["aur"])
    steps = []
    if repo:
        steps.append(("sudo pacman -S --needed " + shlex.join(repo), HOME))
    if aur:
        helper = shutil.which("yay") and "yay" or "paru"
        steps.append((f"{helper} -S --needed " + shlex.join(aur), HOME))
    steps += [(line, root) for line in record["build"].splitlines() if line.strip()]
    try:
        print(f"Installing {record['name']} from {record['url']}\nThese confirmed commands will run:\n")
        for cmd, _ in steps:
            print("   ", cmd)
        for cmd, cwd in steps:
            print(f"\n== {cmd}", flush=True)
            if subprocess.run(cmd, shell=True, cwd=cwd).returncode:
                raise Problem(f"This command failed: {cmd}")
        register(sid, record)
        print(f"\n{record['name']} is installed. It is now on the Shells tab.")
    except (Problem, OSError, KeyboardInterrupt) as e:
        record.update(state="failed", error=str(e) or "Cancelled.")
        save_json(PENDING / f"{sid}.json", record)
        print(f"\nFAILED: {record['error']}\nYou can edit the commands in Shellverse and try again.")


def register(sid, record):
    binds = MODULES / f"{sid}-binds.lua"
    MODULES.mkdir(parents=True, exist_ok=True)
    if not (MODULES / "programs.lua").exists():
        (MODULES / "programs.lua").write_text('return { mainMod = "SUPER" }\n')
    binds.write_text(record["binds"] + "\n")
    data = added()
    data[sid] = dict(name=record["name"], url=record["url"], dir=record["dir"], cwd=record["dir"],
                     binds=binds.name, added=True, start=command(record["start"]),
                     stop=[command(record["stop"])] if record["stop"] else [],
                     build=[l for l in record["build"].splitlines() if l.strip()],
                     icon=set_icon(sid, record["icon"]) if record["icon"] else "")
    save_json(sv.ADDED, data)
    (PENDING / f"{sid}.json").unlink(missing_ok=True)


def status(sid):
    if sid in added():
        return dict(state="done", id=sid)
    record = pending(sid)
    if record["state"] == "installing":
        pid = record.get("pid", 0)
        dead = pid and not Path(f"/proc/{pid}").exists()
        if dead or (not pid and time.time() - record.get("started", 0) > 30):
            record.update(state="failed", error="The install terminal closed before finishing.")
            save_json(PENDING / f"{sid}.json", record)
    return dict(state=record["state"], id=sid, error=record.get("error", ""))


# ---------------------------------------------------------------- remove

def remove(sid):
    data = added()
    if sid not in data:
        raise Problem("Only shells you added can be uninstalled.")
    current = sv.CURRENT.read_text().strip() if sv.CURRENT.exists() else ""
    if current == sid:
        sv.stop_all(sv.load())
        sv.CURRENT.unlink(missing_ok=True)
    binds = MODULES / data[sid]["binds"]
    active = MODULES / "active-binds.lua"
    was_active = active.is_symlink() and Path(os.readlink(active)).name == binds.name
    if was_active:
        (MODULES / "empty-binds.lua").touch()
        active.unlink()
        active.symlink_to(MODULES / "empty-binds.lua")
    if binds.exists():                # keep a copy of your key changes
        keep = HOME / ".local/state/shellverse/removed"
        keep.mkdir(parents=True, exist_ok=True)
        shutil.move(str(binds), str(keep / f"{int(time.time())}-{binds.name}"))
    if was_active:
        sv.quiet(["hyprctl", "reload"])
    drop(sid)
    for old in ICONS.glob(f"{sid}-*"):
        old.unlink()
    (sv.LOGS / f"{sid}.pid").unlink(missing_ok=True)
    del data[sid]
    save_json(sv.ADDED, data)
    return dict(removed=sid)


def browse():
    for cmd in (["zenity", "--file-selection", "--file-filter=Images | *.png *.svg *.jpg *.jpeg *.webp"],
                ["kdialog", "--getopenfilename", str(HOME), "Images (*.png *.svg *.jpg *.jpeg *.webp)"]):
        if shutil.which(cmd[0]):
            return dict(path=subprocess.run(cmd, capture_output=True, text=True).stdout.strip())
    raise Problem("No file picker installed. Type the image path instead.")


def main():
    cmd, args = (sys.argv[1], sys.argv[2:]) if len(sys.argv) > 1 else ("", [])
    try:
        if cmd == "install":
            try:
                install(args[0])
            finally:
                if sys.stdin.isatty():
                    input("\nPress Enter to close.")
            return
        if cmd == "plan":
            out = plan(*args)
        elif cmd == "confirm":
            out = confirm(args[0], json.loads(args[1]))
        elif cmd == "status":
            out = status(args[0])
        elif cmd == "cancel":
            discard(slug(args[0]))
            out = dict(state="cancelled")
        elif cmd == "remove":
            out = remove(args[0])
        elif cmd == "icon":
            data = added()
            data[args[0]]["icon"] = set_icon(args[0], args[1])
            save_json(sv.ADDED, data)
            out = dict(state="done", id=args[0])
        elif cmd == "browse":
            out = browse()
        else:
            print(__doc__)
            return
    except (Problem, OSError, KeyError, ValueError, subprocess.TimeoutExpired) as e:
        out = dict(error=str(e))
    print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
