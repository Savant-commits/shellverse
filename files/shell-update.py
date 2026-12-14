#!/usr/bin/env python3
"""shell-update: check / update / roll back the git-based shells.

  shell-update list
  shell-update check  all|<id>
  shell-update update <id> [--stash]
  shell-update rollback <id> [--stash]

Prints one JSON object per line (used by shell-updater.qml).
Per-shell settings live in ~/.config/shell-updater/config.json (created on first run).
"""
import fcntl, json, os, queue, re, shutil, signal, subprocess, sys, threading, time
from pathlib import Path

HOME = Path.home()
CONF = HOME / ".config/shell-updater/config.json"
HIST = HOME / ".local/state/shell-updater/history.json"
CURRENT = HOME / ".config/shell-switcher/current"
BACKUPS = HOME / ".local/state/shell-updater/backups"
LOCKFILE = HOME / ".local/state/shell-updater/lock"
S = str(HOME / ".local/share/shellverse/shells")
LOCK = threading.Lock()
ANSI = re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")

# mode "branch": fast-forward to upstream.  mode "tag": check out the newest release tag.
# post steps run in order after the source changed:
#   {"type":"cmake","build":"build"}  clean rebuild + uninstall old files + install + verify (with backup & restore)
#   {"type":"sync_dir","src":"..","dst":"..","check":"shell.qml"}  swap an installed copy of a folder (keeps dst.bak)
#   {"cmd":"..","cwd":".."}  plain command
# smoke: start the shell briefly and look for a "loaded" / "failed" line; failure restores the old version.
# upstream: compare against this ref instead of the branch's upstream (e.g. "origin/main").
DEFAULTS = {
    "noctalia":    {"name": "Noctalia",          "path": f"{S}/noctalia",   "mode": "branch"},
    "illogical":   {"name": "Illogical Impulse", "path": f"{S}/ii/illogical-impulse", "mode": "branch",
                    "upstream": "origin/main",
                    "post": [{"type": "sync_dir", "src": "dots/.config/quickshell/ii",
                              "dst": "~/.config/quickshell/ii", "check": "shell.qml"}],
                    "smoke": {"cmd": "qs -p ~/.config/quickshell/ii/shell.qml",
                              "ok": "Configuration Loaded", "bad": "Failed to load configuration", "seconds": 20}},
    "tide":        {"name": "Tide Island",       "path": f"{S}/Tide-island", "mode": "branch"},
    "caelestia":   {"name": "Caelestia",         "path": f"{S}/caelestia",  "mode": "branch",
                    "post": [{"type": "cmake", "build": "build"}],
                    "smoke": {"cmd": f"{S}/caelestia/qsbin/usr/bin/quickshell -p {S}/caelestia/qs/shell.qml",
                              "env": {"QML_IMPORT_PATH": f"{S}/caelestia/local/lib/qt6/qml",
                                      "CAELESTIA_LIB_DIR": f"{S}/caelestia/local/lib",
                                      "LD_LIBRARY_PATH": f"{S}/caelestia/qsbin/usr/lib:$LD_LIBRARY_PATH"},
                              "ok": "Configuration Loaded", "bad": "Failed to load configuration", "seconds": 20}},
    "serpantinum": {"name": "Serpantinum",       "path": f"{S}/serpantinum", "mode": "tag"},
    "dux":         {"name": "Dux Shell",         "path": f"{S}/dux-shell",  "mode": "branch",
                    "post": [{"cmd": "make", "cwd": "core"}]},
}

# (regex on git/build output, title, fix)  -- first match wins
RULES = [
    (r"index\.lock", "Another git process is using this repo",
     "If nothing else is running git, remove the stale lock: rm {path}/.git/index.lock"),
    (r"Could not resolve host|Temporary failure in name resolution|Failed to connect|timed out|Network is unreachable|unable to access|early EOF|RPC failed",
     "Can't reach the git server",
     "Check your connection (ping archlinux.org). If only DNS fails, make sure /etc/resolv.conf points at the systemd-resolved stub."),
    (r"Repository not found|does not appear to be a git repository|Could not read from remote|error: 404",
     "The remote repository was not found (renamed or moved?)",
     "Check the URL: git -C {path} remote -v   then set the new one: git -C {path} remote set-url origin <new-url>"),
    (r"Authentication failed|could not read Username|terminal prompts disabled|publickey",
     "Git needs authentication",
     "The repo may have become private or its URL changed. Use the public https:// URL: git -C {path} remote -v"),
    (r"not a git repository|cannot change to",
     "Folder not found or not a git repository",
     "Fix this shell's \"path\" in ~/.config/shell-updater/config.json so it points inside the cloned repo."),
    (r"Not possible to fast-forward|Diverging branches|divergent|have diverged",
     "Your local commits conflict with upstream",
     "Keep them: git -C {path} pull --rebase    Discard them: git -C {path} reset --hard @{u}"),
    (r"detached HEAD|not currently on a branch",
     "Repo is not on a branch",
     "Run: git -C {path} checkout main (or master), then retry. Or set this shell's mode to \"tag\" in config.json."),
    (r"no upstream|no tracking",
     "Branch has no upstream",
     "Run: git -C {path} branch --set-upstream-to=origin/main   (use your branch name)"),
    (r"submodule|DCommon",
     "Submodules are missing or out of date",
     "Run: git -C {path} submodule update --init --recursive   then retry."),
    (r"(make|cmake|go|gcc|ninja|g\+\+): (command )?not found",
     "A build tool is missing",
     "Install it: sudo pacman -S --needed base-devel cmake ninja go"),
    (r"No space left on device",
     "The disk is full", "Free some space (e.g. sudo pacman -Sc) and retry."),
    (r"Permission denied",
     "Permission problem",
     "The folder may be owned by root. Run: sudo chown -R $USER: {path}"),
]


class StepError(Exception):
    def __init__(self, msg, out="", title=None, fix=None, can_stash=False, fallback=None):
        super().__init__(msg)
        self.msg, self.out, self.title, self.fix, self.can_stash = msg, out, title, fix, can_stash
        self.fallback = fallback  # (title, fix) used when no rule matches


def emit(**kw):
    if isinstance(kw.get("text"), str):
        kw["text"] = ANSI.sub("", kw["text"])
    with LOCK:
        print(json.dumps(kw), flush=True)


def step(sid, text):
    emit(event="step", id=sid, text=text)


def run(cmd, cwd=None, timeout=120, stream=False, sid=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    try:
        p = subprocess.Popen(cmd, cwd=cwd, env=env, shell=isinstance(cmd, str),
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             text=True, errors="replace")
    except OSError as e:
        return 127, str(e)
    hit = {"timeout": False}

    def kill():
        hit["timeout"] = True
        p.kill()

    timer = threading.Timer(timeout, kill)
    timer.start()
    lines = []
    try:
        for line in p.stdout:
            line = line.rstrip("\n")
            lines.append(line)
            if stream and line.strip():
                emit(event="log", id=sid, text=line)
        p.wait()
    finally:
        timer.cancel()
    out = "\n".join(lines)
    if hit["timeout"]:
        out += f"\nOperation timed out after {timeout}s"
    return p.returncode, out


def git(path, *args, timeout=120):
    rc, out = run(["git", "-C", path, *args], timeout=timeout)
    if rc:
        raise StepError("git " + " ".join(args), out)
    return out.strip()


def tail(text, n=10):
    text = ANSI.sub("", text)
    t = "\n".join([l for l in text.splitlines() if l.strip()][-n:])
    return t[-900:]


def err_info(e, path):
    text = e.out or e.msg
    title, fix = e.fallback or ("Something went wrong", f"See the log. Try the failing command by hand in {path}.")
    for pat, t, f in RULES:
        if re.search(pat, text, re.I):
            title, fix = t, f.replace("{path}", path)
            break
    return dict(title=e.title or title, fix=e.fix or fix, detail=tail(text))


def hist():
    try:
        return json.loads(HIST.read_text())
    except Exception:
        return {}


def save_hist(h):
    HIST.parent.mkdir(parents=True, exist_ok=True)
    HIST.write_text(json.dumps(h, indent=2))


def label(path, rev="HEAD"):
    return git(path, "describe", "--tags", "--always", rev)


def commits(path, rng, n=30):
    out = git(path, "log", f"-n{n}", "--format=%h%x1f%s%x1f%an%x1f%ad", "--date=short", rng)
    rows = [l.split("\x1f") for l in out.splitlines() if l]
    return [dict(hash=a, subject=b, author=c, date=d) for a, b, c, d in rows]


def target(path, mode, up=None):
    if mode == "tag":
        tags = [t for t in git(path, "tag", "--sort=-v:refname").split() if re.fullmatch(r"v?\d+(\.\d+)+", t)]
        if not tags:
            raise StepError("no tags", title="No release tags found",
                            fix="Set this shell's mode to \"branch\" in ~/.config/shell-updater/config.json.")
        return tags[0]
    if git(path, "rev-parse", "--abbrev-ref", "HEAD") == "HEAD":
        raise StepError("detached HEAD", "detached HEAD")
    if up:
        git(path, "rev-parse", "--verify", "--quiet", up + "^{commit}")
        return up
    rc, up = run(["git", "-C", path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"])
    if rc:
        raise StepError("no upstream", up or "no upstream configured")
    return up.strip()


def fetch(path, mode):
    git(path, "fetch", "--quiet", *(["--tags"] if mode == "tag" else []), "origin", timeout=120)


def check_one(sid, cfg):
    path, mode = cfg["path"], cfg.get("mode", "branch")
    st = dict(event="state", id=sid, name=cfg.get("name", sid), path=path, mode=mode, ok=True,
              running=CURRENT.exists() and CURRENT.read_text().strip() == sid,
              canRollback=sid in hist(), behind=0, ahead=0, diverged=False, commits=[], dirty=False)
    try:
        git(path, "rev-parse", "--show-toplevel")
        fetch(path, mode)
        tgt = target(path, mode, cfg.get("upstream"))
        st["current"], st["target"] = label(path), (tgt if mode == "tag" else label(path, tgt))
        st["behind"] = int(git(path, "rev-list", "--count", f"HEAD..{tgt}"))
        st["ahead"] = int(git(path, "rev-list", "--count", f"{tgt}..HEAD"))
        st["diverged"] = bool(st["behind"] and st["ahead"] and mode == "branch")
        if st["behind"]:
            st["commits"] = commits(path, f"HEAD..{tgt}")
        st["dirty"] = bool(git(path, "status", "--porcelain", "--untracked-files=no"))
    except StepError as e:
        st["ok"], st["error"] = False, err_info(e, path)
    return st


def move(path, mode, rev, ff=True):
    if mode == "tag":
        git(path, "checkout", "--quiet", rev)
    elif ff:
        git(path, "merge", "--ff-only", "--quiet", rev)
    else:
        git(path, "reset", "--hard", "--quiet", rev)


BUILD_FALLBACK = ("The build step failed",
                  "The log shows the first error (often a missing dependency: install it with pacman and retry). The previous version was restored.")


def installed_files(manifest):
    try:
        lines = [l.strip() for l in open(manifest)]
    except OSError:
        return []
    return [l for l in lines if l and (os.path.isfile(l) or os.path.islink(l))]


def remove_quiet(f):
    try:
        os.remove(f)
    except OSError:
        pass


def backup_files(sid, files):
    d = BACKUPS / f"{sid}-{int(time.time())}"
    try:
        for f in files:
            dst = d / f.lstrip("/")
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst, follow_symlinks=False)
    except OSError as e:
        raise StepError("backup", str(e), title="Could not back up the installed files")
    olds = sorted(BACKUPS.glob(f"{sid}-*"))
    for o in olds[:-2]:  # keep the two newest
        shutil.rmtree(o, ignore_errors=True)
    return d


def restore_install(backup, manifest):
    for f in installed_files(manifest):
        remove_quiet(f)
    for root, _, names in os.walk(backup):
        for n in names:
            src = os.path.join(root, n)
            dst = "/" + os.path.relpath(src, backup)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            remove_quiet(dst)
            shutil.copy2(src, dst, follow_symlinks=False)


def cmake_install(sid, path, bdir, undo):
    build = os.path.join(path, bdir)
    manifest = os.path.join(build, "install_manifest.txt")
    if not os.path.exists(os.path.join(build, "CMakeCache.txt")):
        raise StepError("cmake", title="Build folder is not configured",
                        fix=f"Configure it once like you did originally (cmake -B {bdir} -DCMAKE_INSTALL_PREFIX=...), then retry.")
    jobs = str(os.cpu_count() or 2)
    step(sid, "Re-configuring (refreshes file lists, keeps your cached options)")
    rc, out = run(["cmake", build], timeout=600, stream=True, sid=sid)
    if rc:
        raise StepError("cmake configure", out, fallback=BUILD_FALLBACK)
    step(sid, "Building")
    rc, out = run(["cmake", "--build", build, "-j", jobs], timeout=3600, stream=True, sid=sid)
    if rc:
        step(sid, "Build failed, retrying once from a clean build")
        rc, out = run(["cmake", "--build", build, "--clean-first", "-j", jobs], timeout=3600, stream=True, sid=sid)
        if rc:
            raise StepError("cmake --build", out, fallback=BUILD_FALLBACK)
    old = installed_files(manifest)
    if old:
        step(sid, f"Backing up {len(old)} installed files")
        backup = backup_files(sid, old)
        undo.append(lambda: restore_install(backup, manifest))
        step(sid, "Removing the previously installed files (no stale leftovers)")
        for f in old:
            remove_quiet(f)
    else:
        step(sid, "No earlier install manifest found; installing over the existing files")
    step(sid, "Installing (cmake --install)")
    rc, out = run(["cmake", "--install", build], timeout=900, stream=True, sid=sid)
    if rc:
        raise StepError("cmake --install", out, fallback=BUILD_FALLBACK)
    new = installed_files(manifest)
    if not new:
        raise StepError("install check", "install_manifest.txt is empty or missing", title="Install produced no files",
                        fix=f"Run cmake --install {bdir} by hand in {path} and read its output.")


def sync_dir(sid, path, s, undo):
    src, dst = os.path.join(path, s["src"]), os.path.expanduser(s["dst"])
    if not os.path.isdir(src):
        raise StepError("sync", title="Source folder not found",
                        fix=f"Expected {src}. Fix \"src\" for this shell in ~/.config/shell-updater/config.json.")
    step(sid, f"Copying {s['src']} \u2192 {dst}")
    new, bak = dst + ".new", dst + ".bak"
    try:
        shutil.rmtree(new, ignore_errors=True)
        shutil.copytree(src, new, symlinks=True)
        if not os.path.exists(os.path.join(new, s.get("check", "shell.qml"))):
            raise StepError("sync", title="The copied folder looks wrong", fix=f"{s.get('check', 'shell.qml')} is missing in {src}.")
        shutil.rmtree(bak, ignore_errors=True)
        if os.path.exists(dst):
            os.rename(dst, bak)
        os.rename(new, dst)
    except OSError as e:
        raise StepError("copy", str(e))

    def undo_sync():
        shutil.rmtree(dst, ignore_errors=True)
        if os.path.exists(bak):
            os.rename(bak, dst)
    undo.append(undo_sync)


def smoke(sid, path, cfg):
    sm = cfg.get("smoke")
    if not sm:
        return
    if CURRENT.exists() and CURRENT.read_text().strip() == sid:
        step(sid, "Shell is running right now, so the start test is skipped. Restart it to verify.")
        return
    step(sid, "Start test: loading the new version for a few seconds")
    env = dict(os.environ)
    for k, v in sm.get("env", {}).items():
        env[k] = os.path.expandvars(os.path.expanduser(v))
    p = subprocess.Popen(sm["cmd"], shell=True, cwd=path, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                         text=True, errors="replace", start_new_session=True)
    q, lines = queue.Queue(), []

    def reader():
        for l in p.stdout:
            q.put(l.rstrip("\n"))
        q.put(None)
    threading.Thread(target=reader, daemon=True).start()
    ok_re, bad_re = re.compile(sm["ok"]), re.compile(sm["bad"])
    verdict, end = None, time.time() + sm.get("seconds", 15)
    while verdict is None and time.time() < end:
        try:
            l = q.get(timeout=0.5)
        except queue.Empty:
            continue
        if l is None:
            verdict = "exited"
            break
        lines.append(l)
        verdict = "bad" if bad_re.search(l) else "ok" if ok_re.search(l) else None
    if verdict == "bad":  # collect the "caused by" lines
        time.sleep(0.6)
        while not q.empty():
            l = q.get()
            if l:
                lines.append(l)
    for sig in (signal.SIGTERM, signal.SIGKILL):
        try:
            os.killpg(p.pid, sig)
        except OSError:
            pass
        time.sleep(0.4)
    if verdict in ("bad", "exited"):
        raise StepError("start test", "\n".join(lines), title="The new version fails to load",
                        fix="Restored the previous version automatically. Check the log, and the project's issues for a known breakage, before retrying.")
    if verdict is None:
        step(sid, "Start test was inconclusive (no loaded/failed message in time), continuing.")


def preflight(path, cfg):
    if any(x.get("type") == "cmake" for x in cfg.get("post", [])):
        for tool in ("cmake",):
            if not shutil.which(tool):
                raise StepError(tool, f"{tool}: command not found")
    if shutil.disk_usage(path).free < 300 * 1024 * 1024:
        raise StepError("disk", "No space left on device (less than 300 MB free)")


def post_steps(sid, path, root, cfg, undo):
    if os.path.exists(os.path.join(root, ".gitmodules")):
        step(sid, "Updating submodules")
        git(path, "submodule", "update", "--init", "--recursive", timeout=600)
    for s in cfg.get("post", []):
        t = s.get("type", "cmd")
        if t == "cmake":
            cmake_install(sid, path, s.get("build", "build"), undo)
        elif t == "sync_dir":
            sync_dir(sid, path, s, undo)
        else:
            if s.get("if_exists") and not os.path.exists(os.path.join(path, s["if_exists"])):
                continue
            step(sid, f"Running: {s['cmd']}")
            rc, out = run(s["cmd"], cwd=os.path.join(path, s.get("cwd", ".")), timeout=1800, stream=True, sid=sid)
            if rc:
                raise StepError(s["cmd"], out, fallback=BUILD_FALLBACK)
    smoke(sid, path, cfg)


def take_lock():
    LOCKFILE.parent.mkdir(parents=True, exist_ok=True)
    f = open(LOCKFILE, "w")
    try:
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise StepError("busy", title="Another update is already running",
                        fix="Wait for it to finish. If none is running: pkill -f shell-update")
    return f


def pop_stash(path):
    rc, _ = run(["git", "-C", path, "stash", "pop", "--quiet"])
    if rc:  # conflict: clean the tree, the stash itself is kept
        run(["git", "-C", path, "reset", "--hard", "--quiet"])
        return False
    return True


def back_to(path, mode, rev, root):
    move(path, mode, rev, ff=False)
    if os.path.exists(os.path.join(root, ".gitmodules")):
        run(["git", "-C", path, "submodule", "update", "--init", "--recursive"], timeout=600)


def apply(sid, cfg, stash=False, rollback=False):
    path, mode = cfg["path"], cfg.get("mode", "branch")
    old, stashed, warn, undo = None, False, "", []
    try:
        step(sid, "Checking repository")
        root = git(path, "rev-parse", "--show-toplevel")
        preflight(path, cfg)
        old, before = git(path, "rev-parse", "HEAD"), label(path)
        dirty = git(path, "status", "--porcelain", "--untracked-files=no")
        if dirty:
            if not stash:
                raise StepError("local changes", dirty, title="Local changes block the update",
                                fix=f"Click \"Stash & retry\" (changes are saved and re-applied afterwards), or run: git -C {path} stash",
                                can_stash=True)
            step(sid, "Stashing your local changes")
            git(path, "stash", "push", "-m", "shell-updater")
            stashed = True
        if rollback:
            ent = hist().get(sid)
            if not ent:
                raise StepError("no history", title="Nothing to roll back to",
                                fix="Rollback only works right after an update made with this tool.")
            step(sid, f"Going back to {ent['from']}")
            move(path, mode, ent["prev"], ff=False)
            undo.append(lambda: back_to(path, mode, old, root))
        else:
            step(sid, "Fetching")
            fetch(path, mode)
            tgt = target(path, mode, cfg.get("upstream"))
            step(sid, f"Updating to {tgt}")
            move(path, mode, tgt)
            undo.append(lambda: back_to(path, mode, old, root))
        post_steps(sid, path, root, cfg, undo)
        h = hist()
        if rollback:
            h.pop(sid, None)
        else:
            h[sid] = {"prev": old, "from": before, "at": int(time.time())}
        save_hist(h)
        if stashed:
            step(sid, "Re-applying your local changes")
            if not pop_stash(path):
                warn = f"Your local changes conflict with the new version, so they were left in the stash. See: git -C {path} stash list"
        after = label(path)
        msg = f"Rolled back to {after}" if rollback else f"Updated {before} \u2192 {after}"
        emit(event="done", id=sid, ok=True, message=msg, warning=warn)
        emit(**check_one(sid, cfg))
        return True
    except StepError as e:
        rolled = False
        if undo:
            step(sid, "Restoring the previous version")
            for fn in reversed(undo):
                try:
                    fn()
                except Exception:
                    pass
            rolled = True
        if stashed:
            pop_stash(path)
        emit(event="error", id=sid, canStash=e.can_stash, rolledBack=rolled, **err_info(e, path))
        return False


def main():
    a = sys.argv[1:]
    if not a:
        print(__doc__)
        return 2
    CONF.parent.mkdir(parents=True, exist_ok=True)
    if not CONF.exists():
        CONF.write_text(json.dumps(DEFAULTS, indent=2))
    try:
        conf = json.loads(CONF.read_text())
    except Exception as e:
        emit(event="error", id="", title="Bad config file", detail=str(e),
             fix=f"Fix the JSON in {CONF} (or delete it to regenerate the defaults).", canStash=False, rolledBack=False)
        return 1
    try:  # shells you added in Shellverse
        for k, v in json.loads((HOME / ".config/shellverse/added.json").read_text()).items():
            conf.setdefault(k, {"name": v["name"], "path": v["dir"], "mode": "branch",
                                "post": [{"cmd": c} for c in v.get("build", [])]})
    except (OSError, ValueError, KeyError):
        pass
    cmd = a[0]
    if cmd == "list":
        print(json.dumps([{"id": k, **v} for k, v in conf.items()]))
        return 0
    if cmd == "check":
        ids = list(conf) if len(a) < 2 or a[1] == "all" else [a[1]]
        ts = [threading.Thread(target=lambda i=i: emit(**check_one(i, conf[i]))) for i in ids if i in conf]
        [t.start() for t in ts]
        [t.join() for t in ts]
        return 0
    if cmd in ("update", "rollback") and len(a) > 1:
        sid = a[1]
        if sid not in conf:
            emit(event="error", id=sid, title="Unknown shell", detail=sid,
                 fix="Check the shell ids in ~/.config/shell-updater/config.json.", canStash=False, rolledBack=False)
            return 1
        try:
            lock = take_lock()  # noqa: F841 (held until exit)
            return 0 if apply(sid, conf[sid], "--stash" in a, cmd == "rollback") else 1
        except StepError as e:
            emit(event="error", id=sid, canStash=False, rolledBack=False, **err_info(e, conf[sid]["path"]))
            return 1
        except Exception as e:  # never leave the GUI hanging
            emit(event="error", id=sid, title="Unexpected error", detail=repr(e),
                 fix="Run the command in a terminal: shell-update " + " ".join(a), canStash=False, rolledBack=False)
            return 1
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
