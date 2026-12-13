-- ============================================================
-- Dux Shell (DMS) — IPC keybinds
-- ============================================================
local programs = require("modules.programs")
local mainMod  = programs.mainMod
local ipc = "@SHELLS@/dux-shell/core/bin/dms ipc call "

-- ── Core panels ────────────────────────────────────────────
hl.bind(mainMod .. " + return",    hl.dsp.exec_cmd(ipc .. "launcher toggle"))          -- App launcher
hl.bind(mainMod .. " + C",         hl.dsp.exec_cmd(ipc .. "control-center toggle"))    -- Control center
hl.bind(mainMod .. " + comma",     hl.dsp.exec_cmd(ipc .. "settings toggle"))          -- Settings window
hl.bind(mainMod .. " + W",         hl.dsp.exec_cmd(ipc .. "dankdash wallpaper"))       -- Wallpaper picker (dash)
hl.bind(mainMod .. " + backslash", hl.dsp.exec_cmd(ipc .. "clipboard toggle"))         -- Clipboard history
hl.bind(mainMod .. " + Escape",    hl.dsp.exec_cmd(ipc .. "powermenu toggle"))         -- Power menu
hl.bind(mainMod .. " + D", hl.dsp.exec_cmd(ipc .. 'dash toggle ""'))                   -- Dashboard
hl.bind(mainMod .. " + N", hl.dsp.exec_cmd(ipc .. "notifications toggle"))             -- Notification center
--hl.bind("ALT + Tab",               hl.dsp.exec_cmd(ipc .. "hypr toggleOverview"))      -- Window overview

-- ── Session ────────────────────────────────────────────────
hl.bind(mainMod .. " + ALT + L", hl.dsp.exec_cmd(ipc .. "lock lock"))                      -- Lock screen

-- ── Theme & wallpaper ──────────────────────────────────────
hl.bind(mainMod .. " + SHIFT + D",         hl.dsp.exec_cmd(ipc .. "theme toggle"))             -- Dark/light toggle
hl.bind(mainMod .. " + SHIFT + W", hl.dsp.exec_cmd(ipc .. "wallpaper next"))           -- Next wallpaper

-- ── Notifications ──────────────────────────────────────────
hl.bind(mainMod .. " + ALT + D",   hl.dsp.exec_cmd(ipc .. "notifications toggleDoNotDisturb"))  -- DND

-- ── Desktop widgets ────────────────────────────────────────
hl.bind(mainMod .. " + SHIFT + D", hl.dsp.exec_cmd(ipc .. "desktopWidget edit"))       -- Edit mode

-- ── Caffeine / Power profile ───────────────────────────────
hl.bind(mainMod .. " + CTRL + SHIFT + C", hl.dsp.exec_cmd(ipc .. "inhibit toggle"))        -- Caffeine
hl.bind(mainMod .. " + CTRL + SHIFT + P", hl.dsp.exec_cmd(ipc .. "powerprofile cycle"))    -- Cycle power profile
