-- ============================================================
-- Serpantinum — shell keybinds (ported from compositors/hyprland/config/keybinds.lua)
-- Save as @HOME@/.config/hypr/modules/serpantinum-binds.lua
-- Only shell-specific binds are here; window focus/move/resize, terminal,
-- browser, etc. stay in your main binds.lua like with the other shells.
-- ============================================================
local programs = require("modules.programs")
local mainMod  = programs.mainMod

-- Serpantinum's CLI calls plain `quickshell`, which on this install is the
-- system noctalia-qs. Put the real quickshell build (the one that started
-- the shell) first in PATH so IPC talks to the same binary.
local sp = "env PATH=@QSGIT@/usr/bin:$PATH "
        .. "LD_LIBRARY_PATH=@QSGIT@/usr/lib:$LD_LIBRARY_PATH "
        .. "@SHELLS@/serpantinum/bin/serpantinum "

-- ── Core panels ────────────────────────────────────────────
hl.bind(mainMod .. " + return", hl.dsp.exec_cmd(sp .. "msg toggle launcher"))     -- App launcher
hl.bind(mainMod .. " + backslash", hl.dsp.exec_cmd(sp .. "msg toggle clipboard"))    -- Clipboard history
hl.bind(mainMod .. " + M", hl.dsp.exec_cmd(sp .. "msg toggle music"))        -- Music panel
hl.bind(mainMod .. " + C", hl.dsp.exec_cmd(sp .. "msg toggle system"))       -- System panel
hl.bind(mainMod .. " + W", hl.dsp.exec_cmd(sp .. "msg toggle wallpaper"))    -- Wallpaper picker
hl.bind(mainMod .. " + ALT + C", hl.dsp.exec_cmd(sp .. "msg toggle calendar"))     -- Calendar
hl.bind(mainMod .. " + ALT + W", hl.dsp.exec_cmd(sp .. "msg toggle network"))      -- Network panel
hl.bind(mainMod .. " + ALT + V", hl.dsp.exec_cmd(sp .. "msg toggle volume"))       -- Volume panel
hl.bind(mainMod .. " + comma", hl.dsp.exec_cmd(sp .. "msg toggle settings"))     -- Serpantinum settings

-- ── Bar / shell ────────────────────────────────────────────
hl.bind(mainMod .. " + period", hl.dsp.exec_cmd(sp .. "msg bar autohide"))        -- Toggle bar autohide
hl.bind(mainMod .. " + ALT +R", hl.dsp.exec_cmd(sp .. "reload"))                  -- Reload shell

-- ── Session ────────────────────────────────────────────────
hl.bind(mainMod .. " + ALT +L", hl.dsp.exec_cmd(sp .. "lock"), { locked = true })

-- ── Screenshots ────────────────────────────────────────────
--hl.bind("Print",                  hl.dsp.exec_cmd(sp .. "screenshot"),                { locked = true })
--hl.bind("SHIFT + Print",          hl.dsp.exec_cmd(sp .. "screenshot --edit"),         { locked = true })
--hl.bind("SUPER + Print",          hl.dsp.exec_cmd(sp .. "screenshot --full"),         { locked = true })
--hl.bind("SUPER + SHIFT + Print",  hl.dsp.exec_cmd(sp .. "screenshot --full --edit"),  { locked = true })

-- ── Brightness / volume (so the shell's OSD shows) ─────────
--hl.bind("XF86MonBrightnessDown", hl.dsp.exec_cmd(sp .. "brightness lower"),    { locked = true })
--hl.bind("XF86MonBrightnessUp",   hl.dsp.exec_cmd(sp .. "brightness raise"),    { locked = true })
--hl.bind("XF86AudioMicMute",      hl.dsp.exec_cmd(sp .. "volume mic-toggle"),   { locked = true })
--hl.bind("XF86AudioMute",         hl.dsp.exec_cmd(sp .. "volume mute-toggle"),  { locked = true })
--hl.bind("XF86AudioLowerVolume",  hl.dsp.exec_cmd(sp .. "volume lower"),        { repeating = true, locked = true })
--hl.bind("XF86AudioRaiseVolume",  hl.dsp.exec_cmd(sp .. "volume raise"),        { repeating = true, locked = true })

-- ── Workspaces (shell-aware) ───────────────────────────────
-- Upstream binds mainMod+1..0 to `serpantinum msg workspace <n>` and
-- SHIFT to move. Left out until we've seen its key->workspace mapping
-- (keybinds.lua lines 63-67). Your main binds.lua workspace binds still work.
