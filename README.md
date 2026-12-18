# Shellverse

**One Hyprland desktop, six shells.** Install, switch, update and configure them from a single window.

Created by **Vasanth** ([@Savant-commits](https://github.com/Savant-commits)), a software engineer working across AI systems, trading tools and Linux desktops. Vasanth designed and built Shellverse: the shell switcher, the updater with rollback, the installer and the settings window. Other projects: FridayM2 (a local-first AI assistant for Linux) and Equity Trace (a trading journal). More on the [profile page](https://github.com/Savant-commits/Vasanth).

## Features
- Switch shells from an icon grid; each shell gets its own keybinds
- Add your own shell from a git link, with its own keybinds file and icon, and uninstall it again
- Check, update and roll back the git-based shells
- Edit general and shell keybinds, with conflict checks
- Change gaps, borders, rounding, opacity, blur, shadows and animations
- Three themes: Violet, Graphite, Ocean

## Shells and their authors
Shellverse does not contain any of these shells. The installer downloads each one from its repository, and each stays under its own license. All credit for them belongs to their authors and contributors. Please star and support their work.

| Shell | Author | Source |
|---|---|---|
| Noctalia | noctalia-dev; legacy v4 build from DBeidachazi's fork | [noctalia-dev](https://github.com/noctalia-dev/noctalia-shell), [fork used](https://github.com/DBeidachazi/noctalia-shell) |
| Illogical Impulse | end-4 | [end-4/dots-hyprland](https://github.com/end-4/dots-hyprland) |
| Tide Island | enhaoswen | [enhaoswen/Tide-island](https://github.com/enhaoswen/Tide-island) |
| Caelestia | caelestia-dots | [caelestia-dots/shell](https://github.com/caelestia-dots/shell) |
| Serpantinum | ilyamiro | [ilyamiro/serpantinum](https://github.com/ilyamiro/serpantinum) |
| Dux Shell | duxlabs-dev | [duxlabs-dev/dux-shell](https://github.com/duxlabs-dev/dux-shell) |

Built on [Hyprland](https://hypr.land) and [Quickshell](https://quickshell.org).

## Requirements
- Arch Linux, a normal user with `sudo`, and internet access
- Hyprland using the Lua config (`~/.config/hypr/hyprland.lua`). Log in to Hyprland once before installing.
- Several GB of free disk space and time for source builds
- In a virtual machine, 3D acceleration enabled

## Install
```bash
sudo pacman -Syu
sudo pacman -S --needed git
git clone https://github.com/Savant-commits/shellverse.git
cd shellverse
./install.sh --dry-run    # preview, changes nothing
./install.sh              # choose shells from the menu
```
If the repository is private, install `github-cli`, run `gh auth login`, then `gh repo clone shellverse`.

To install only some shells: `./install.sh noctalia caelestia`. Ids: `noctalia`, `illogical`, `tide`, `caelestia`, `serpantinum`, `dux`.

The installer adds `yay` if missing, installs the packages the chosen shells need, clones them into `~/.local/share/shellverse/shells` at pinned versions, builds them and writes their keybinds. It is safe to run again after a failure.

### What each shell needs extra
| Shell | How it is set up |
|---|---|
| Noctalia | Runs on `noctalia-qs-legacy-v4` |
| Illogical Impulse | Copied to `~/.config/quickshell/ii`; adds hypridle, hyprlock, hyprpicker, hyprshot, hyprsunset and related tools |
| Tide Island | Built with CMake |
| Caelestia | Built with CMake, with a private `quickshell-git`; adds `caelestia-cli`, `libcava`, `qt6-m3shapes-git` |
| Serpantinum | Uses the same private `quickshell-git` |
| Dux Shell | Built with Go; adds `dux-qt-base` |

## Use
Open Shellverse with **SUPER + CTRL + ALT + U**.

| Key | Action |
|---|---|
| Arrows, Enter | Choose and switch shell |
| 1–9 | Quick switch |
| A, I, Delete | Add a shell; change icon or uninstall an added shell |
| Tab | Next page |
| Updates, Binds, Appearance | Up/Down select, Left/Right change button or value, Enter run or edit |
| R | Remove the running shell (Shells page), re-check (Updates page) |
| Shift + R | Reload Shellverse |
| Esc | Close |

The last shell is restored at login. Shell and tab icons are included. To replace one, put your own PNG with the same name in `~/.config/shellverse/icons/`.

## Add your own shell
Choose **Add shell** on the Shells tab, paste a git link and give it a name. Shellverse clones it and suggests packages, build commands, a start command and a binds file. Detection is a guess: read and edit them. Nothing from the repo runs until you confirm, and the install runs in a terminal. Added shells are recorded in `~/.config/shellverse/added.json`, which `install.sh` never rewrites.

## Shell Updates
Every git-based shell is a versioned thing, not just a `git pull`. In the Updates tab press **Versions** (or `V`) on a shell to update to the latest version, a tag, a commit or a branch, or to restore any revision the shell has been on. Each choice shows a preview first: the commits and files that change, local edits that would be affected, and compatibility warnings.

```
shellverse update caelestia                    # latest, with a preview and a confirmation
shellverse update caelestia --commit 84d12ab   # short or full hash
shellverse update caelestia --tag v1.4.4       # any tag, not only version numbers
shellverse update caelestia --branch dev
shellverse rollback caelestia                  # back to the previous revision
shellverse rollback caelestia --commit 9f21c7a # or any recorded one
shellverse history caelestia                   # every revision, current and known good marked
shellverse versions caelestia --kind tags      # or commits, branches; --filter text, --refresh
shellverse check-updates                       # all shells; add --offline to skip the network
```

- **Exact versions.** A commit or tag is checked out as itself (detached HEAD). "Update to latest" later returns to the branch the shell was following.
- **History and rollback.** Each shell has a history in `~/.local/state/shell-updater/versions/<id>.json`. Rollback walks back one step at a time, or restore any listed revision.
- **Known good.** A revision is marked known good when its build and health checks pass (and, for shells you add, when they started and stayed up).
- **Local changes.** An update stops if the repo has uncommitted edits. You can stash them: a copy is saved as a patch first and they are re-applied afterwards. Nothing is discarded.
- **Failures.** If checkout, build, health check or start test fails, the previous revision and installed files are restored and the error is shown with the log (`shellverse log caelestia`, or the Log tab). `--keep-failed` leaves the failed revision in place for inspection.
- **Limits.** Updates happen in the existing clone (the working copy changes while the build runs; it is restored on failure, but it is not a side-by-side install). Compatibility checks are best-effort: they read version requirements from the README and CMake file of the target revision.

Run the tests with `python3 -m unittest discover -s tests`.

## Not included
Your personal binds, appearance, wallpapers, plugins, GPU drivers, apps, and personal tools that no shell needs. Network settings are not changed.

## Troubleshooting
- **A shell fails to install:** fix the first error shown and run `./install.sh <id>` again.
- **A shell does not start:** check `~/.cache/shell-switcher/<id>.log`.
- **The window does not open:** run `qs -p ~/.config/quickshell/shellverse/shell.qml` and read the error.
- **Undo a config change:** replaced files are saved in `~/.local/state/shellverse/`.

## Status
Developed on the author's Arch machine. A from-scratch install has not been verified yet.
