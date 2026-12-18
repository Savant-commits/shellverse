#!/usr/bin/env python3
"""shell-update: version manager for the git-based shells.

  shell-update list
  shell-update check [all|<id>] [--offline]
  shell-update info <id>                 installed version (works offline)
  shell-update versions <id> [--kind tags|commits|branches] [--filter text] [--refresh]
  shell-update preview <id> [--latest|--tag T|--commit C|--branch B]
  shell-update update <id> [--latest|--tag T|--commit C|--branch B] [--stash] [--keep-failed] [--yes]
  shell-update rollback <id> [--commit C|--tag T] [--stash] [--yes]      (default: the previous revision)
  shell-update history <id>              every revision this shell has been on
  shell-update log <id> [--lines N]      what the updater did
  shell-update local-changes <id>        uncommitted edits in the shell's repo
  shell-update mark-good <id>            record the current revision as known good

In a terminal the output is readable text and updates ask for confirmation.
Otherwise it prints one JSON object per line (used by shell-updater.qml).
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
VERS = HOME / ".local/state/shell-updater/versions"   # one history file per shell
LOGDIR = HOME / ".local/state/shell-updater/logs"
TTY = sys.stdout.isatty()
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
    (r"untracked working tree files would be overwritten|Your local changes to the following files would be overwritten",
     "A file in the way blocks the checkout",
     "Move or remove the file named above (it is not tracked by git), then retry. Nothing was changed."),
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
        if kw.get("id") and kw.get("event") in ("step", "log", "error", "done"):
            write_log(kw)
        if TTY:
            pretty(kw)
        else:
            print(json.dumps(kw), flush=True)


def step(sid, text):
    emit(event="step", id=sid, text=text)


def run(cmd, cwd=None, timeout=120, stream=False, sid=None):
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", LC_ALL="C")
    if isinstance(cmd, list) and cmd[0] == "git" and not stream:
        # git warnings on stderr must not leak into parsed output: only show stderr when the command failed
        try:
            p = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True, errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            return 124, f"Operation timed out after {timeout}s"
        except OSError as e:
            return 127, str(e)
        return p.returncode, (p.stdout + (p.stderr if p.returncode else "")).rstrip("\n")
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
    if not cur_branch(path):  # on a commit or tag: follow the branch we came from
        hb = home_branch(path)
        if not hb:
            raise StepError("detached HEAD", "detached HEAD")
        up = up or f"origin/{hb}"
    if up:
        git(path, "rev-parse", "--verify", "--quiet", up + "^{commit}")
        return up
    rc, up = run(["git", "-C", path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"])
    if rc:
        raise StepError("no upstream", up or "no upstream configured")
    return up.strip()


def fetch(path, mode):
    git(path, "fetch", "--quiet", *(["--tags"] if mode == "tag" else []), "origin", timeout=120)


def check_one(sid, cfg, online=True):
    path, mode = cfg["path"], cfg.get("mode", "branch")
    st = dict(event="state", id=sid, name=cfg.get("name", sid), path=path, mode=mode, ok=True,
              running=CURRENT.exists() and CURRENT.read_text().strip() == sid,
              canRollback=False, behind=0, ahead=0, diverged=False, commits=[], dirty=False, info={})
    try:
        git(path, "rev-parse", "--show-toplevel")
        st["info"] = info(sid, path)          # known without the network
        st["canRollback"] = bool(undo_stack(vload(sid)))
        if online:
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





def apply(sid, cfg, spec=None, stash=False, op="update", keep=False):
    spec = spec or {"kind": "latest", "value": ""}
    path = cfg["path"]
    stashed, warn, undo, st, plan = False, "", [], None, None
    try:
        step(sid, f"{cfg.get('name', sid)}: {op} started")
        step(sid, "Checking repository")
        root = git(path, "rev-parse", "--show-toplevel")
        preflight(path, cfg)
        st = snapshot(path)
        dirty = git(path, "status", "--porcelain", "--untracked-files=no")
        if dirty:
            if not stash:
                raise StepError("local changes", dirty, title="Local changes block the update",
                                fix=f"Click \"Stash & retry\" (changes are saved and re-applied afterwards), or run: git -C {path} stash",
                                can_stash=True)
            save_patch(sid, path)
            step(sid, "Stashing your local changes")
            git(path, "stash", "push", "-m", "shell-updater")
            stashed = True
        plan = resolve(path, cfg, spec, say=lambda t: step(sid, t))
        step(sid, f"Target revision: {short(plan['sha'])}" + (f" ({plan['label']})" if plan.get("label") and plan["label"] != plan["sha"] else ""))
        same = plan["sha"] == st["sha"] and not (plan["kind"] == "branch" and st["branch"] != plan["branch"]) \
            and not (plan["kind"] == "latest" and not plan.get("detach") and not st["branch"])
        before = st["label"]
        if same:
            step(sid, "Already on this revision")
        else:
            for w in compat(path, cfg, plan["sha"]):
                step(sid, "Compatibility: " + w)
            step(sid, f"Remembering the current revision {short(st['sha'])} so it can be restored")
            activate(path, plan, st, undo, root)
            step(sid, f"Checked out {short(plan['sha'])}")
            post_steps(sid, path, root, cfg, undo)
            health(sid, path, cfg)
            new = git(path, "rev-parse", "HEAD")
            ri = rev_info(path) or {}
            record(sid, op=op, kind=plan["kind"], value=plan.get("label", ""), status="success", known_good=True,
                   to=new, tag=ri.get("tag", ""), subject=ri.get("subject", ""), **{"from": st["sha"]})
            step(sid, f"Activated {short(new)}; marked as known good")
        if stashed:
            step(sid, "Re-applying your local changes")
            if not pop_stash(path):
                warn = f"Your local changes conflict with the new version, so they were left in the stash. See: git -C {path} stash list"
        after = label(path)
        msg = ("Already on " + after if same else f"Rolled back to {after}" if op == "rollback" else f"Updated {before} \u2192 {after}")
        emit(event="done", id=sid, ok=True, message=msg, warning=warn)
        emit(**check_one(sid, cfg))
        return True
    except StepError as e:
        rolled = False
        if undo and not keep:
            step(sid, "Restoring the previous version")
            for fn in reversed(undo):
                try:
                    fn()
                except Exception:
                    pass
            rolled = True
        if stashed:
            pop_stash(path)
        if plan and st:
            record(sid, op=op, kind=plan["kind"], value=plan.get("label", ""), to=plan["sha"],
                   status="rolled_back" if rolled else "failed", known_good=False, error=e.title or e.msg,
                   **{"from": st["sha"]})
        try:
            kg, prev = short(vload(sid).get("known_good")), short(previous_rev(sid, path))
        except StepError:
            kg = prev = ""
        emit(event="error", id=sid, canStash=e.can_stash, rolledBack=rolled, kept=bool(undo and keep),
             knownGood=kg, previous=prev, target=short(plan["sha"]) if plan else "", **err_info(e, path))
        return False


SEP = "\x1f"
REF_OK = re.compile(r"[A-Za-z0-9._/+-]+")


def short(sha):
    return (sha or "")[:7]


def cur_branch(path):
    rc, out = run(["git", "-C", path, "symbolic-ref", "--quiet", "--short", "HEAD"])
    return out.strip() if rc == 0 else ""


def conf_get(path, key):
    rc, out = run(["git", "-C", path, "config", "--get", key])
    return out.strip() if rc == 0 and out.strip() else None


def conf_set(path, key, value):
    if value is None:
        run(["git", "-C", path, "config", "--unset", key])
    else:
        run(["git", "-C", path, "config", key, value])


def home_branch(path):
    """The branch this shell follows when it is not on one (after checking out a commit or tag)."""
    b = conf_get(path, "shellverse.homebranch")
    if b:
        return b
    rc, out = run(["git", "-C", path, "symbolic-ref", "--short", "refs/remotes/origin/HEAD"])
    if rc == 0 and out.strip().startswith("origin/"):
        return out.strip()[7:]
    for b in ("main", "master"):
        if run(["git", "-C", path, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{b}"])[0] == 0:
            return b
    return ""


def rev_parse(path, v):
    """Full SHA of a commit-ish, or None if this clone does not have it."""
    rc, out = run(["git", "-C", path, "rev-parse", "--verify", "--quiet", f"{v}^{{commit}}"])
    if rc == 0:
        return out.strip()
    if re.search(r"ambiguous", out, re.I):
        raise StepError("ambiguous", out, title="That commit hash is ambiguous",
                        fix="Type more characters of the hash, or the full 40.")
    return None


def rev_info(path, rev="HEAD"):
    """Facts about one commit, or None when it is not in this clone."""
    rc, out = run(["git", "-C", path, "show", "-s", f"--format=%H{SEP}%h{SEP}%cs{SEP}%s{SEP}%an", f"{rev}^{{commit}}"])
    parts = out.strip().split(SEP)
    if rc or len(parts) != 5:
        return None
    rc, tags = run(["git", "-C", path, "tag", "--points-at", parts[0], "--sort=-creatordate"])
    return dict(sha=parts[0], short=parts[1], date=parts[2], subject=parts[3], author=parts[4],
                tag=(tags.split() or [""])[0] if rc == 0 else "")


def is_shallow(path):
    return run(["git", "-C", path, "rev-parse", "--is-shallow-repository"])[1].strip() == "true"


def dirty_lines(path):
    return [l for l in git(path, "status", "--porcelain", "--untracked-files=no").splitlines() if l]


# ---- version history (one file per shell) -------------------------------------------------

def vload(sid):
    try:
        d = json.loads((VERS / f"{sid}.json").read_text())
        if isinstance(d, dict) and isinstance(d.get("events"), list):
            return d
    except (OSError, ValueError):
        pass
    d = {"known_good": "", "events": []}
    old = hist().get(sid)   # the single-step history of the previous updater
    if old and old.get("prev"):
        d["events"].append({"at": old.get("at", 0), "op": "update", "from": old["prev"], "to": "",
                            "status": "success", "legacy": True})
    return d


def vsave(sid, d):
    d["events"] = d["events"][-300:]
    VERS.mkdir(parents=True, exist_ok=True)
    f = VERS / f"{sid}.json"
    tmp = f.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, indent=1))
    tmp.replace(f)


def record(sid, **ev):
    d = vload(sid)
    ev["at"] = int(time.time())
    d["events"].append(ev)
    if ev.get("known_good") and ev.get("to"):
        d["known_good"] = ev["to"]
    vsave(sid, d)


def undo_stack(d):
    """Revisions you can step back to, newest last. A rollback takes one off again."""
    stack = []
    for e in d["events"]:
        if e.get("status") != "success":
            continue
        if e.get("op") == "rollback":
            t = e.get("to")
            if t in stack:
                del stack[len(stack) - 1 - stack[::-1].index(t):]
            elif stack:
                stack.pop()
        elif e.get("from") and e["from"] != e.get("to"):
            stack.append(e["from"])
    return stack


def previous_rev(sid, path):
    cur = git(path, "rev-parse", "HEAD")
    stack = undo_stack(vload(sid))
    while stack and stack[-1] == cur:
        stack.pop()
    return stack[-1] if stack else ""


def info(sid, path):
    d = dict(repo="", branch=cur_branch(path), dirty=False, shallow=False)
    rc, url = run(["git", "-C", path, "remote", "get-url", "origin"])
    d["repo"] = url.strip() if rc == 0 else ""
    cur = rev_info(path) or {}
    d.update(commit=cur.get("sha", ""), short=cur.get("short", ""), date=cur.get("date", ""),
             subject=cur.get("subject", ""), tag=cur.get("tag", ""))
    d["dirty"] = bool(dirty_lines(path))
    d["shallow"] = is_shallow(path)
    rc, out = run(["git", "-C", path, "rev-list", "--left-right", "--count", "HEAD...@{u}"])
    if rc == 0 and len(out.split()) == 2:
        d["ahead"], d["behind"] = (int(x) for x in out.split())
        d["diverged"] = bool(d["ahead"] and d["behind"])
    vs = vload(sid)
    d["knownGood"] = short(vs.get("known_good"))
    d["previous"] = short(previous_rev(sid, path))
    return d


# ---- choosing and checking a target revision ---------------------------------------------

def valid_ref(v):
    return bool(v) and REF_OK.fullmatch(v) is not None and not v.startswith("-") and ".." not in v


def resolve(path, cfg, spec, online=True, say=lambda t: None):
    """Turn latest / tag / commit / branch into an exact commit. Moves nothing."""
    kind, val = spec.get("kind") or "latest", (spec.get("value") or "").strip()
    mode = cfg.get("mode", "branch")
    fetch_err = None
    if online:
        say("Fetching")
        try:
            git(path, "fetch", "--quiet", "--tags", "origin", timeout=180)
        except StepError as e:
            fetch_err = e
    if kind == "latest":
        if fetch_err:
            raise fetch_err
        ref = target(path, mode, cfg.get("upstream"))
        return dict(kind="latest", sha=rev_parse(path, ref), ref=ref, label=ref, detach=(mode == "tag"),
                    branch="" if mode == "tag" else (cur_branch(path) or home_branch(path)))
    if kind == "tag":
        if not valid_ref(val):
            raise StepError("bad tag", title="That is not a valid tag name", fix="Pick one from the Tags list.")
        sha = rev_parse(path, f"refs/tags/{val}")
        if not sha:
            raise fetch_err or StepError("tag", f"no tag {val}", title="Tag not found",
                                         fix="Check the spelling, or refresh the Tags list: the remote may have removed it.")
        return dict(kind="tag", sha=sha, label=val)
    if kind == "branch":
        if not valid_ref(val):
            raise StepError("bad branch", title="That is not a valid branch name", fix="Pick one from the Branches list.")
        sha = rev_parse(path, f"refs/remotes/origin/{val}")
        if not sha:
            raise fetch_err or StepError("branch", f"no branch {val}", title="Branch not found",
                                         fix="It may have been deleted from the remote. Refresh the Branches list.")
        return dict(kind="branch", sha=sha, ref=f"origin/{val}", branch=val, label=val)
    if kind == "commit":
        if not re.fullmatch(r"[0-9a-fA-F]{4,40}", val):
            raise StepError("bad commit", title="That is not a commit hash",
                            fix="Use 4 to 40 hex characters, for example 84d12ab.")
        sha = rev_parse(path, val)
        if not sha and online and not fetch_err:
            if is_shallow(path):
                say("This clone is shallow, downloading the full history")
                run(["git", "-C", path, "fetch", "--quiet", "--unshallow", "--tags", "origin"], timeout=900)
                sha = rev_parse(path, val)
            if not sha and len(val) == 40:
                run(["git", "-C", path, "fetch", "--quiet", "origin", val], timeout=180)
                sha = rev_parse(path, val)
        if not sha:
            raise fetch_err or StepError("commit", f"unknown revision {val}", title="Commit not found",
                                         fix="Check the hash. Short hashes only find commits you have fetched; "
                                             "use the full 40 characters for a commit on another branch.")
        return dict(kind="commit", sha=sha, label=val)
    raise StepError("kind", f"unknown kind {kind}", title="Unknown update type")


def read_at(path, sha, name):
    rc, out = run(["git", "-C", path, "show", f"{sha}:{name}"])
    return out if rc == 0 else ""


def ver(text):
    m = re.search(r"(\d+)\.(\d+)(?:\.(\d+))?", text or "")
    return tuple(int(x or 0) for x in m.groups()) if m else None


def compat(path, cfg, sha):
    """Best-effort warnings. Reads files from the target commit without checking it out."""
    out = []
    try:
        for s in cfg.get("post", []):
            tool = "cmake" if s.get("type") == "cmake" else (s.get("cmd") or "").split(" ")[0]
            if tool and not re.search(r"[|&;<>$`~*()]", tool) and not shutil.which(tool):
                out.append(f"The build needs '{tool}', which is not installed.")
        readme = next((read_at(path, sha, n) for n in ("README.md", "readme.md", "README") if read_at(path, sha, n)), "")
        cmake = read_at(path, sha, "CMakeLists.txt")
        checks = [("Quickshell", r"[Qq]uickshell[^\n\d]{0,25}?(?:\u2265|>=|>)\s*=?\s*v?(\d+\.\d+(?:\.\d+)?)", readme,
                   [["qs", "--version"], ["quickshell", "--version"]]),
                  ("Hyprland", r"[Hh]yprland[^\n\d]{0,25}?(?:\u2265|>=|>)\s*=?\s*v?(\d+\.\d+(?:\.\d+)?)", readme,
                   [["hyprctl", "version"]]),
                  ("Qt", r"find_package\(\s*Qt6\s+(\d+\.\d+(?:\.\d+)?)", cmake,
                   [["qmake6", "--version"], ["pkg-config", "--modversion", "Qt6Core"]])]
        for name, pat, text, probes in checks:
            m = re.search(pat, text)
            if not m:
                continue
            need, have = ver(m[1]), None
            for p in probes:
                if shutil.which(p[0]):
                    rc, o = run(p, timeout=10)
                    have = ver(o) if rc == 0 else None
                    if have:
                        break
            if need and have and have < need:
                out.append(f"{name}: this revision asks for {m[1]} or newer, installed is {'.'.join(map(str, have))}.")
    except Exception:
        pass
    return out


def health(sid, path, cfg):
    h = cfg.get("health") or {}
    missing = [f for f in h.get("files", []) if not os.path.exists(os.path.join(path, os.path.expanduser(f)))]
    missing += [b for b in h.get("bins", []) if not shutil.which(b)]
    if missing:
        raise StepError("health", "Missing:\n" + "\n".join(missing), title="Health check failed: required files are missing",
                        fix="The new revision may have moved or renamed them. Check the log, then roll back or pick another version.")
    step(sid, "Health check passed")


def snapshot(path):
    return dict(sha=git(path, "rev-parse", "HEAD"), branch=cur_branch(path), home=conf_get(path, "shellverse.homebranch"),
                label=label(path))


def restore_state(path, st, root):
    """Back to exactly where we were. Only used for our own failed attempt, on a tree we stashed clean."""
    if st["branch"]:
        run(["git", "-C", path, "checkout", "--quiet", "--force", st["branch"]])
        run(["git", "-C", path, "reset", "--hard", "--quiet", st["sha"]])
    else:
        run(["git", "-C", path, "checkout", "--quiet", "--force", "--detach", st["sha"]])
    conf_set(path, "shellverse.homebranch", st["home"])
    if os.path.exists(os.path.join(root, ".gitmodules")):
        run(["git", "-C", path, "submodule", "update", "--init", "--recursive"], timeout=600)


def follow(path, branch, ref):
    """Be on a local branch and fast-forward it to ref."""
    if run(["git", "-C", path, "show-ref", "--verify", "--quiet", f"refs/heads/{branch}"])[0] == 0:
        git(path, "checkout", "--quiet", branch)
    else:
        git(path, "checkout", "--quiet", "-b", branch, "--track", f"origin/{branch}")
    git(path, "merge", "--ff-only", "--quiet", ref)
    conf_set(path, "shellverse.homebranch", branch)


def activate(path, plan, st, undo, root):
    undo.append(lambda: restore_state(path, st, root))
    if plan["kind"] in ("tag", "commit") or plan.get("detach"):
        if st["branch"]:
            conf_set(path, "shellverse.homebranch", st["branch"])
        git(path, "checkout", "--quiet", "--detach", plan["sha"])
    else:
        follow(path, plan["branch"], plan.get("ref") or f"origin/{plan['branch']}")


def save_patch(sid, path):
    try:
        BACKUPS.mkdir(parents=True, exist_ok=True)
        f = BACKUPS / f"{sid}-{int(time.time())}.patch"
        f.write_text(git(path, "diff", "HEAD") + "\n")
        step(sid, f"Saved a copy of your changes as {f}")
    except (OSError, StepError):
        pass


# ---- read-only commands used by the UI and the CLI -------------------------------------

def preview(sid, cfg, spec, online=True):
    path = cfg["path"]
    plan = resolve(path, cfg, spec, online=online)
    cur = rev_info(path) or {}
    tgt = rev_info(path, plan["sha"]) or {}
    left, right = (int(x) for x in git(path, "rev-list", "--left-right", "--count", f"HEAD...{plan['sha']}").split())
    rc, _ = run(["git", "-C", path, "merge-base", "HEAD", plan["sha"]])
    relation = ("same" if not (left or right) else "unrelated" if rc else "upgrade" if right and not left
                else "downgrade" if left and not right else "diverged")
    d = dict(event="preview", id=sid, kind=plan["kind"], value=plan.get("label", ""), current=cur, target=tgt,
             relation=relation, same=(plan["sha"] == cur.get("sha")), added=right, removed=left,
             commits=commits(path, f"HEAD..{plan['sha']}", 40) if right else [],
             dropped=commits(path, f"{plan['sha']}..HEAD", 20) if left else [],
             dirty=dirty_lines(path), shallow=is_shallow(path), needsBuild=bool(cfg.get("post")),
             buildSteps=[s.get("type") or s.get("cmd", "") for s in cfg.get("post", [])],
             warnings=compat(path, cfg, plan["sha"]), files=0, insertions=0, deletions=0, fileList=[])
    stat = git(path, "diff", "--shortstat", "HEAD", plan["sha"])
    for key, pat in (("files", r"(\d+) files? changed"), ("insertions", r"(\d+) insertions?"), ("deletions", r"(\d+) deletions?")):
        m = re.search(pat, stat)
        d[key] = int(m[1]) if m else 0
    for line in git(path, "diff", "--name-status", "HEAD", plan["sha"]).splitlines()[:60]:
        st, _, name = line.partition("\t")
        d["fileList"].append(dict(status=st[:1], path=name))
    return d


def versions(sid, cfg, kind, flt="", refresh=False, limit=80):
    path, flt = cfg["path"], flt.strip().lower()
    out = dict(event="versions", id=sid, kind=kind, items=[], fetchError="")
    if refresh:
        try:
            git(path, "fetch", "--quiet", "--tags", "origin", timeout=180)
        except StepError as e:
            out["fetchError"] = err_info(e, path)["title"]
    head = git(path, "rev-parse", "HEAD")
    kg = vload(sid).get("known_good", "")
    items = []
    if kind == "tags":
        fmt = SEP.join(["%(refname:short)", "%(objectname)", "%(*objectname)", "%(creatordate:short)", "%(contents:subject)"])
        for l in git(path, "for-each-ref", "--sort=-creatordate", "--count=400", f"--format={fmt}", "refs/tags").splitlines():
            n, o, so, date, subj = (l.split(SEP) + [""] * 5)[:5]
            items.append(dict(name=n, sha=so or o, date=date, subject=subj))
    elif kind == "branches":
        fmt = SEP.join(["%(refname:short)", "%(objectname)", "%(committerdate:short)", "%(contents:subject)"])
        for l in git(path, "for-each-ref", "--sort=-committerdate", f"--format={fmt}", "refs/remotes/origin").splitlines():
            n, o, date, subj = (l.split(SEP) + [""] * 4)[:4]
            if n not in ("origin", "origin/HEAD"):
                items.append(dict(name=n[7:] if n.startswith("origin/") else n, sha=o, date=date, subject=subj))
    else:
        ref = "HEAD"
        rc, up = run(["git", "-C", path, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}"])
        if rc == 0 and cur_branch(path):
            ref = up.strip()
        elif not cur_branch(path) and home_branch(path):
            ref = f"origin/{home_branch(path)}"
        for c in commits(path, ref, 400):
            items.append(dict(name=c["hash"], sha=c["hash"], date=c["date"], subject=c["subject"], author=c["author"]))
    for it in items:
        it["short"] = it["sha"][:7]
        it["installed"] = bool(it["sha"]) and head.startswith(it["sha"])
        it["knownGood"] = bool(kg) and bool(it["sha"]) and kg.startswith(it["sha"])
    if flt:
        items = [i for i in items if flt in i["name"].lower() or flt in i.get("subject", "").lower()
                 or flt in i.get("author", "").lower() or i["sha"].lower().startswith(flt)]
    if items and kind == "tags":
        items[0]["latest"] = True
    out["items"] = items[:limit]
    return out


def history(sid, cfg):
    path = cfg["path"]
    vs = vload(sid)
    cur = git(path, "rev-parse", "HEAD")
    order = [cur]
    for e in reversed(vs["events"]):
        for k in ("to", "from"):
            if e.get(k) and e[k] not in order:
                order.append(e[k])
    revs = []
    for sha in order:
        ri = rev_info(path, sha)
        last = next((e for e in reversed(vs["events"]) if sha in (e.get("to"), e.get("from"))), None)
        revs.append(dict(sha=sha, short=sha[:7], present=ri is not None, current=(sha == cur),
                         knownGood=(sha == vs.get("known_good")), subject=(ri or {}).get("subject", ""),
                         date=(ri or {}).get("date", ""), tag=(ri or {}).get("tag", ""),
                         last=(last or {}).get("op", "")))
    ev = [dict(e, fromShort=short(e.get("from")), toShort=short(e.get("to"))) for e in vs["events"][-40:]][::-1]
    return dict(event="history", id=sid, revisions=revs, events=ev, previous=previous_rev(sid, path),
                knownGood=vs.get("known_good", ""))


def read_log(sid, lines=200):
    f = LOGDIR / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', sid)}.log"
    try:
        text = "\n".join(f.read_text(errors="replace").splitlines()[-lines:])
    except OSError:
        text = ""
    return dict(event="logtext", id=sid, text=text, path=str(f))


def render(d):
    """Plain-text version of the read-only results, for a terminal."""
    ev, p = d.get("event"), print
    if ev == "info":
        p(f"{d['id']}\n  repo:    {d['repo']}\n  branch:  {d['branch'] or '(detached)'}\n  commit:  {d['short']}"
          f"{('  ' + d['tag']) if d['tag'] else ''}  {d['date']}\n  message: {d['subject']}\n"
          f"  tree:    {'LOCAL CHANGES' if d['dirty'] else 'clean'}\n  known good: {d['knownGood'] or '-'}   previous: {d['previous'] or '-'}")
        if "behind" in d:
            p(f"  upstream: {d['behind']} behind, {d['ahead']} ahead" + ("  (diverged)" if d.get("diverged") else ""))
    elif ev == "preview":
        c, t = d["current"], d["target"]
        p(f"{d['id']}: {d['relation']}\n  current: {c.get('short')}  {c.get('tag', '')}  {c.get('subject', '')}\n"
          f"  target:  {t.get('short')}  {t.get('tag', '')}  {t.get('subject', '')}")
        p(f"  {d['added']} commits added, {d['removed']} removed; {d['files']} files (+{d['insertions']} -{d['deletions']})")
        for x in d["commits"][:12]:
            p(f"    + {x['hash']}  {x['subject']}")
        for x in d["dropped"][:6]:
            p(f"    - {x['hash']}  {x['subject']}")
        if d["dirty"]:
            p(f"  LOCAL CHANGES ({len(d['dirty'])} files): the update will stop unless you stash them (--stash)")
        for w in d["warnings"]:
            p("  ! " + w)
        if d["needsBuild"]:
            p("  will build: " + ", ".join(d["buildSteps"]))
    elif ev == "versions":
        if d["fetchError"]:
            p("! could not refresh: " + d["fetchError"])
        for i in d["items"]:
            flags = "".join([" [installed]" if i["installed"] else "", " [known good]" if i["knownGood"] else "",
                             " [latest]" if i.get("latest") else ""])
            p(f"{i['name']:<28} {i['short']}  {i['date']}  {i.get('subject', '')[:60]}{flags}")
    elif ev == "history":
        for r in d["revisions"]:
            p(f"{'*' if r['current'] else ' '} {r['short']}  {r['date']}  {r['tag'] or '':<10} {r['subject'][:55]}"
              f"{'  [known good]' if r['knownGood'] else ''}{'' if r['present'] else '  (not in this clone)'}")
    elif ev == "logtext":
        p(d["text"] or "(no log yet)")
    else:
        p(json.dumps(d))


def pretty(kw):
    ev = kw.get("event")
    if ev == "step":
        print("\u25b8 " + kw["text"])
    elif ev == "log":
        print("  " + kw["text"])
    elif ev == "done":
        print("\u2713 " + kw.get("message", "Done") + (("\n! " + kw["warning"]) if kw.get("warning") else ""))
    elif ev == "error":
        print("\u2717 " + kw.get("title", "Error"))
        if kw.get("detail"):
            print("  " + kw["detail"].replace("\n", "\n  "))
        print("  Fix: " + kw.get("fix", ""))
        if kw.get("rolledBack"):
            print(f"  Restored the previous version. Known good: {kw.get('knownGood') or '-'}")
        if kw.get("kept"):
            print(f"  Left the failed revision {kw.get('target', '')} in place (--keep-failed).")
    elif ev == "state":
        print(f"{kw.get('name', kw['id']):<20} {kw.get('current', '?'):<22} "
              + ("update available: " + str(kw.get("behind")) + " behind" if kw.get("behind") else "up to date" if kw.get("ok") else "check failed"))
    else:
        render(kw)
    sys.stdout.flush()


def write_log(kw):
    ev = kw["event"]
    text = kw.get("text") or kw.get("message") or kw.get("title") or ""
    if ev == "error":
        text = "ERROR " + text + ("\n    " + tail(kw["detail"], 6).replace("\n", "\n    ") if kw.get("detail") else "")
    elif ev == "step":
        text = "- " + text
    try:
        LOGDIR.mkdir(parents=True, exist_ok=True)
        f = LOGDIR / f"{re.sub(r'[^A-Za-z0-9_.-]', '_', kw['id'])}.log"
        if f.exists() and f.stat().st_size > 400_000:
            f.write_text(f.read_text(errors="replace")[-150_000:])
        with open(f, "a") as fh:
            for line in text.splitlines() or [""]:
                fh.write(f"[{time.strftime('%H:%M:%S')}] {line}\n")
    except OSError:
        pass


def parse_opts(args):
    o = dict(spec=None, stash=False, keep=False, yes=False, offline=False, refresh=False, kind="commits",
             filter="", limit=80, lines=200)
    it = iter(args)
    for x in it:
        if x in ("--tag", "--commit", "--branch"):
            o["spec"] = dict(kind=x[2:], value=next(it, ""))
        elif x == "--latest":
            o["spec"] = dict(kind="latest", value="")
        elif x == "--stash":
            o["stash"] = True
        elif x == "--keep-failed":
            o["keep"] = True
        elif x in ("--yes", "-y"):
            o["yes"] = True
        elif x == "--offline":
            o["offline"] = True
        elif x == "--refresh":
            o["refresh"] = True
        elif x in ("--kind", "--filter", "--limit", "--lines"):
            v = next(it, "")
            o[x[2:]] = int(v) if x in ("--limit", "--lines") and v.isdigit() else v
    return o


def ask(question):
    try:
        return input(question + " [y/N] ").strip().lower() in ("y", "yes")
    except EOFError:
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
                                "post": [{"cmd": c} for c in v.get("build", [])],
                                "health": {"files": [x for x in v.get("start", []) if str(x).endswith(".qml")]}})
    except (OSError, ValueError, KeyError):
        pass
    cmd = a[0]
    sid = a[1] if len(a) > 1 and not a[1].startswith("-") else None
    o = parse_opts(a[2:] if sid else a[1:])
    if cmd == "list":
        print(json.dumps([{"id": k, **v} for k, v in conf.items()]))
        return 0
    if cmd == "check":
        ids = list(conf) if sid in (None, "all") else [sid]
        ts = [threading.Thread(target=lambda i=i: emit(**check_one(i, conf[i], online=not o["offline"]))) for i in ids if i in conf]
        [t.start() for t in ts]
        [t.join() for t in ts]
        return 0
    if cmd not in ("info", "versions", "preview", "update", "rollback", "history", "log", "local-changes", "mark-good") or not sid:
        print(__doc__)
        return 2
    if sid not in conf:
        emit(event="error", id=sid, title="Unknown shell", detail=sid,
             fix="Check the shell ids in ~/.config/shell-updater/config.json.", canStash=False, rolledBack=False)
        return 1
    cfg = conf[sid]
    try:
        if cmd == "info":
            emit(event="info", id=sid, **info(sid, cfg["path"]))
        elif cmd == "versions":
            emit(**versions(sid, cfg, o["kind"], o["filter"], o["refresh"], o["limit"]))
        elif cmd == "preview":
            emit(**preview(sid, cfg, o["spec"] or {"kind": "latest"}, online=not o["offline"]))
        elif cmd == "history":
            emit(**history(sid, cfg))
        elif cmd == "log":
            emit(**read_log(sid, o["lines"]))
        elif cmd == "local-changes":
            emit(event="local", id=sid, files=dirty_lines(cfg["path"]), stat=git(cfg["path"], "diff", "--stat", "HEAD"))
        elif cmd == "mark-good":
            record(sid, op="mark", status="success", known_good=True, to=git(cfg["path"], "rev-parse", "HEAD"), **{"from": ""})
        else:
            spec = o["spec"]
            if cmd == "rollback" and not spec:
                prev = previous_rev(sid, cfg["path"])
                if not prev:
                    raise StepError("no history", title="Nothing to roll back to",
                                    fix="Rollback goes back through revisions this tool has changed. See: shell-update history " + sid)
                spec = {"kind": "commit", "value": prev}
            if TTY and not o["yes"]:
                pv = preview(sid, cfg, spec or {"kind": "latest"})
                render(pv)
                if pv["same"]:
                    print("Nothing to do.")
                    return 0
                if not ask("Proceed?"):
                    print("Cancelled. Nothing was changed.")
                    return 1
            lock = take_lock()  # noqa: F841 (held until exit)
            return 0 if apply(sid, cfg, spec, o["stash"], cmd, o["keep"]) else 1
    except StepError as e:
        emit(event="error", id=sid, canStash=False, rolledBack=False, **err_info(e, cfg["path"]))
        return 1
    except Exception as e:  # never leave the GUI hanging
        emit(event="error", id=sid, title="Unexpected error", detail=repr(e),
             fix="Run the command in a terminal: shell-update " + " ".join(a), canStash=False, rolledBack=False)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
