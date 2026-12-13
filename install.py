#!/usr/bin/env python3
"""Shellverse installer.  ./install.sh [--dry-run] [shell ...]
Safe to re-run: existing clones are never reset, replaced files are backed up."""
import json, os, re, shutil, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
HOME = Path.home()
DATA = HOME / ".local/share/shellverse"
SHELLS = DATA / "shells"
QSGIT = DATA / "quickshell-git"
HYPR = HOME / ".config/hypr"
MODULES = HYPR / "modules"
BACKUP = HOME / f".local/state/shellverse/backup-{time.strftime('%Y%m%d-%H%M%S')}"
DRY = "--dry-run" in sys.argv

# system quickshell (noctalia-qs) is needed by Noctalia, Tide Island and Illogical Impulse
BASE_AUR = ["noctalia-qs-legacy-v4"]
BASE = """hyprland xdg-desktop-portal xdg-desktop-portal-hyprland kitty jq libnotify pipewire wireplumber pipewire-pulse playerctl brightnessctl ddcutil cliphist wl-clipboard cava matugen bluez bluez-utils power-profiles-daemon networkmanager qt6-5compat qt6-connectivity qt6-imageformats qt6-positioning qt6-quicktimeline qt6-sensors qt6-tools qt6-virtualkeyboard qt6-websockets ttf-jetbrains-mono-nerd ttf-cascadia-code-nerd ttf-nerd-fonts-symbols ttf-material-symbols-variable noto-fonts noto-fonts-emoji otf-font-awesome""".split()

CATALOG = {
 "noctalia": dict(name="Noctalia", dir="noctalia", binds="noctalias-binds.lua",
    url="https://github.com/DBeidachazi/noctalia-shell", branch="legacy-v4",
    pin="7162b8c80581c3738abbf00c46124be72e40e4d8"),
 "illogical": dict(name="Illogical Impulse", dir="ii/illogical-impulse", binds="ii-binds.lua",
    url="https://github.com/end-4/dots-hyprland.git", branch="main",
    pin="cbd6bd02f80547431d0e68b095f1d3ae4aeab201",
        pkgs="hypridle hyprlock hyprpicker hyprshot hyprsunset fish btop awww kdialog"),
 "tide": dict(name="Tide Island", dir="Tide-island", binds="tide-binds.lua",
    url="https://github.com/enhaoswen/Tide-island.git", branch="main",
    pin="b8932f4a45ef1ab9b3d4b4807e37c010d457a334",
    pkgs="cmake ninja qt6-base qt6-declarative qt6-svg qt6-wayland upower"),
 "caelestia": dict(name="Caelestia", dir="caelestia", binds="caelestia-binds.lua",
    url="https://github.com/caelestia-dots/shell.git", branch="main",
    pin="179c62031306f1d493d0904fdf42f5a128671ac9", qsgit=True,
    pkgs="cmake ninja qt6-shadertools aubio libqalculate lm_sensors swappy",
    aur="caelestia-cli libcava qt6-m3shapes-git ttf-rubik-vf"),
 "serpantinum": dict(name="Serpantinum", dir="serpantinum", binds="serpantinum-binds.lua",
    url="https://github.com/ilyamiro/serpantinum.git", tag="v2.7.3", qsgit=True, pkgs="awww"),
 "dux": dict(name="Dux Shell", dir="dux-shell", binds="dux-binds.lua",
    url="https://github.com/duxlabs-dev/dux-shell.git", branch="master",
    pin="ebf763cd3c821f79f2d4a91a3a233f3654464a76", pkgs="go", aur="dux-qt-base"),
}

def run(*cmd, cwd=None):
    print("  $", " ".join(map(str, cmd)))
    if not DRY:
        subprocess.run([str(c) for c in cmd], cwd=cwd, check=True)

def write(path, text):
    """Write a file, keeping a backup of anything different that was there."""
    if path.exists() and path.read_text() == text:
        return
    print("  write", path)
    if DRY:
        return
    if path.exists():
        dst = BACKUP / path.relative_to(HOME)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, dst)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)

def fill(text):
    for key, value in (("@QSGIT@", QSGIT), ("@SHELLS@", SHELLS),
                       ("@NQS@", "/usr/bin/qs"), ("@HOME@", HOME)):
        text = text.replace(key, str(value))
    return text

def choose():
    ids = [a for a in sys.argv[1:] if not a.startswith("-")]
    if not ids:
        for n, (sid, s) in enumerate(CATALOG.items(), 1):
            print(f"  {n}) {s['name']}")
        answer = input("Which shells? (numbers separated by spaces, Enter = all): ").split()
        keys = list(CATALOG)
        ids = [keys[int(n) - 1] for n in answer if n.isdigit() and 0 < int(n) <= len(keys)] if answer else keys
    bad = [i for i in ids if i not in CATALOG]
    if bad or not ids:
        sys.exit(f"Nothing valid chosen. Ids: {', '.join(CATALOG)}")
    return ids

def clone(s):
    path = SHELLS / s["dir"]
    if (path / ".git").exists():
        print("  already cloned, left as it is")
        return path
    if not DRY:
        path.parent.mkdir(parents=True, exist_ok=True)
    run("git", "clone", "--branch", s.get("tag") or s["branch"], s["url"], path)
    if "pin" in s:
        run("git", "reset", "--hard", s["pin"], cwd=path)
    run("git", "submodule", "update", "--init", "--recursive", cwd=path)
    return path

def build_qsgit():
    """Private quickshell-git, unpacked so it doesn't replace the system quickshell."""
    if (QSGIT / "usr/bin/quickshell").exists():
        return
    src = DATA / "build/quickshell-git"
    if not (src / "PKGBUILD").exists():
        run("git", "clone", "https://aur.archlinux.org/quickshell-git.git", src)
    run("makepkg", "-s", "-f", "--noconfirm", cwd=src)
    if not DRY:
        pkgs = [p for p in src.glob("quickshell-git-*.pkg.tar.*")
                if "-debug-" not in p.name and not p.name.endswith(".sig")]
        QSGIT.mkdir(parents=True, exist_ok=True)
        run("bsdtar", "-xf", max(pkgs, key=os.path.getmtime), "-C", QSGIT, "usr")

def build(sid, s, path):
    if sid == "tide":
        run("cmake", "-B", "build", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
            f"-DCMAKE_INSTALL_PREFIX={path}/local", cwd=path)
    elif sid == "caelestia":
        run("cmake", "-B", "build", "-G", "Ninja", "-DCMAKE_BUILD_TYPE=Release",
            f"-DCMAKE_INSTALL_PREFIX={path}/local", f"-DINSTALL_LIBDIR={path}/local/lib",
            f"-DINSTALL_QMLDIR={path}/local/lib/qt6/qml", f"-DINSTALL_QSCONFDIR={path}/qs", cwd=path)
    if sid in ("tide", "caelestia"):
        run("cmake", "--build", "build", cwd=path)
        run("cmake", "--install", "build", cwd=path)
    elif sid == "dux":
        run("make", cwd=path / "core")
    elif sid == "illogical":
        target = HOME / ".config/quickshell/ii"
        if target.exists():
            print(f"  {target} exists, keeping it")
        elif not DRY:
            shutil.copytree(path / "dots/.config/quickshell/ii", target, symlinks=True)

def runtime(sid):
    d = str(SHELLS / CATALOG[sid]["dir"])
    qs, lib = f"{QSGIT}/usr/bin/quickshell", f"{QSGIT}/usr/lib:$LD_LIBRARY_PATH"
    ii = str(HOME / ".config/quickshell/ii/shell.qml")
    return {
     "noctalia": dict(start=["/usr/bin/qs", "-p", f"{d}/shell.qml", "-d"],
                      stop=[["/usr/bin/qs", "kill", "-p", f"{d}/shell.qml"]]),
     "illogical": dict(start=["qs", "-p", ii], stop=[["qs", "kill", "-p", ii]]),
     "tide": dict(start=[f"{d}/local/bin/tide-island"], stop=[]),
     "caelestia": dict(
        env={"QML_IMPORT_PATH": f"{d}/local/lib/qt6/qml", "CAELESTIA_LIB_DIR": f"{d}/local/lib",
             "LD_LIBRARY_PATH": lib},
        start=[qs, "-d", "-p", f"{d}/qs/shell.qml"], stop=[[qs, "kill", "-p", f"{d}/qs/shell.qml"]]),
     "serpantinum": dict(cwd=d,
        env={"MAIN_QML": f"{d}/src/quickshell/Shell.qml", "PATH": f"{QSGIT}/usr/bin:$PATH",
             "LD_LIBRARY_PATH": lib},
        start=["./bin/serpantinumd", "start"],
        stop=[["./bin/serpantinumd", "stop"], ["pkill", "-x", "serpantinum-core"],
              ["pkill", "-x", "serpantinum-audio"]]),
     "dux": dict(start=[f"{d}/core/bin/dms", "run"],
                 stop=[["pkill", "-f", "dms run"], ["pkill", "-f", "dms qs"]]),
    }[sid]

def updater_config(sid):
    s = CATALOG[sid]
    d = SHELLS / s["dir"]
    c = dict(name=s["name"], path=str(d), mode="tag" if "tag" in s else "branch")
    loaded = dict(ok="Configuration Loaded", bad="Failed to load configuration", seconds=20)
    if sid in ("tide", "caelestia"):
        c["post"] = [{"type": "cmake", "build": "build"}]
    if sid == "caelestia":
        r = runtime(sid)
        c["smoke"] = dict(loaded, cmd=f"{QSGIT}/usr/bin/quickshell -p {d}/qs/shell.qml", env=r["env"])
    if sid == "dux":
        c["post"] = [{"cmd": "make", "cwd": "core"}]
    if sid == "illogical":
        c["upstream"] = "origin/main"
        c["post"] = [{"type": "sync_dir", "src": "dots/.config/quickshell/ii",
                      "dst": "~/.config/quickshell/ii", "check": "shell.qml"}]
        c["smoke"] = dict(loaded, cmd="qs -p ~/.config/quickshell/ii/shell.qml")
    return c

def install_files(done):
    print("\n== Shellverse files")
    f = HERE / "files"
    write(HOME / ".config/shellverse/shellverse.py", (f / "shellverse.py").read_text())
    write(HYPR / "scripts/shell-update.py", (f / "shell-update.py").read_text())
    for n in ['Theme.qml', 'ShellGrid.qml', 'VerseSettings.qml']:
        write(HOME / ".config/quickshell/shellverse" / n, (f / n).read_text())
    write(HOME / ".config/shellverse/settings.py", (f / "settings.py").read_text())
    write(HOME / ".config/quickshell/shellverse/NavTab.qml", (f / "NavTab.qml").read_text())
    if not DRY:
        icons = HOME / ".config/shellverse/icons"
        icons.mkdir(parents=True, exist_ok=True)
        for icon in (f / "icons").glob("*.png"):
            if not (icons / icon.name).exists():
                shutil.copy2(icon, icons / icon.name)
    # Updates page: list only the installed shells
    rows = ", ".join(json.dumps([i, CATALOG[i]["name"]]) for i in done)
    qml, n = re.subn(r"var d = \[\[.*?\]\]\n", lambda m: f"var d = [{rows}]\n",
                     (f / "shell.qml").read_text(), flags=re.S)
    if n != 1:
        sys.exit("shell.qml: shell list not found")
    write(HOME / ".config/quickshell/shellverse/shell.qml", qml)
    write(HOME / ".config/shellverse/shells.json", json.dumps(
        {i: dict(name=CATALOG[i]["name"], binds=CATALOG[i]["binds"], **runtime(i)) for i in done}, indent=2))
    write(HOME / ".config/shell-updater/config.json",
          json.dumps({i: updater_config(i) for i in done}, indent=2))

    print("\n== Hyprland")
    for i in done:
        write(MODULES / CATALOG[i]["binds"], fill((f / "binds" / CATALOG[i]["binds"]).read_text()))
    if not (MODULES / "programs.lua").exists():
        write(MODULES / "programs.lua", (f / "binds/programs.lua").read_text())
    write(MODULES / "empty-binds.lua", "-- intentionally empty\n")
    active = MODULES / "active-binds.lua"
    if not DRY and not active.exists():
        active.unlink(missing_ok=True)
        active.symlink_to(MODULES / "empty-binds.lua")

    config = HYPR / "hyprland.lua"
    text = config.read_text()
    # every shell's binds were loaded at once; only the active one may be
    names = r"(ii|tide|caelestia|noctalias|dux|serpantinum|illogical)-binds|serpantinum"
    text = re.sub(rf'^[ \t]*require\("modules\.(?:{names})"\)', lambda m: "--" + m[0], text, flags=re.M)
    others = "".join(p.read_text() for p in MODULES.glob("*.lua")
                     if p.name != "shellverse.lua" and not p.is_symlink())
    bind = "" if "quickshell/shellverse" in others else (
        'hl.bind("SUPER + CTRL + ALT + U", hl.dsp.exec_cmd("qs -n -p ~/.config/quickshell/shellverse/shell.qml"))\n')
    write(MODULES / "shellverse.lua", bind +
          'hl.on("hyprland.start", function()\n'
          '    hl.exec_cmd("python3 ~/.config/shellverse/shellverse.py restore")\n'
          'end)\n')
    for mod in ("active-binds", "shellverse"):
        line = f'require("modules.{mod}")'
        if not re.search("^[ \t]*" + re.escape(line), text, flags=re.M):
            text = text.rstrip("\n") + "\n" + line + "\n"
    write(config, text)
    run("hyprctl", "reload") if os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") else None

def main():
    if not (HERE / "files/shellverse.py").exists():
        sys.exit("files/ is missing: run python3 pack.py on the machine with the working setup first.")
    if not (HYPR / "hyprland.lua").exists():
        sys.exit("~/.config/hypr/hyprland.lua not found. Shellverse needs Hyprland's Lua config.")
    ids = choose()
    words = lambda key: sorted({w for i in ids for w in CATALOG[i].get(key, "").split()})
    print("\n== Packages")
    run("sudo", "pacman", "-S", "--needed", *BASE, *words("pkgs"))
    run("yay", "-S", "--needed", *BASE_AUR)
    if words("aur"):
        run("yay", "-S", "--needed", *words("aur"))

    done, failed = [], []
    for sid in ids:
        s = CATALOG[sid]
        print(f"\n== {s['name']}")
        try:
            path = clone(s)
            if s.get("qsgit"):
                build_qsgit()
            build(sid, s, path)
            done.append(sid)
        except (subprocess.CalledProcessError, OSError, ValueError) as e:
            print("  FAILED:", e)
            failed.append(s["name"])
    if not done:
        sys.exit("No shell installed; nothing was configured.")
    # keep shells from an earlier run
    old = HOME / ".config/shellverse/shells.json"
    if old.exists():
        for i, v in json.loads(old.read_text()).items():
            if i in CATALOG and i not in done and (SHELLS / CATALOG[i]["dir"] / ".git").exists() and i not in failed:
                done.append(i)
    install_files(done)
    print("\nDone. Open Shellverse with SUPER+CTRL+ALT+U.")
    if failed:
        print("Failed:", ", ".join(failed), "- fix the error above and re-run ./install.sh")
    if BACKUP.exists():
        print("Replaced files were saved in", BACKUP)

if __name__ == "__main__":
    main()
