# Tom's UI

Install and switch between Noctalia, Illogical Impulse, Tide Island, Caelestia,
Serpantinum and Dux Shell on Arch Linux + Hyprland (Lua config).

    sudo pacman -Syu
    git clone https://github.com/Savant-commits/tomsui.git && cd tomsui
    ./install.sh --dry-run     # show what would happen
    ./install.sh               # or: ./install.sh noctalia caelestia

Open with SUPER+CTRL+ALT+U. The last shell is restored at login.
Shells are cloned to `~/.local/share/tomsui/shells` at tested versions.
Replaced config files are saved under `~/.local/state/tomsui/`.
Network configuration is not touched.

Maintainer: run `python3 pack.py` to refresh `files/` from your live setup.
