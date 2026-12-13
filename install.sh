#!/usr/bin/env bash
# Shellverse bootstrap: base tools + AUR helper, then install.py does the rest.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
[[ $EUID -ne 0 ]] || { echo "Run as your normal user, not root."; exit 1; }
command -v pacman >/dev/null || { echo "Arch Linux only."; exit 1; }

if [[ " $* " != *" --dry-run "* ]]; then
  sudo pacman -S --needed base-devel git python
  if ! command -v yay >/dev/null; then
    tmp=$(mktemp -d)
    git clone https://aur.archlinux.org/yay-bin.git "$tmp/yay-bin"
    (cd "$tmp/yay-bin" && makepkg -si)
    rm -rf "$tmp"
  fi
fi
exec python3 install.py "$@"
