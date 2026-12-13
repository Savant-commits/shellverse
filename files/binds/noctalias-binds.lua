-- ============================================================
-- Noctalia Shell — IPC keybinds
-- Append this block to the end of your existing binds.lua
-- (it reuses the `mainMod` local already required at the top
-- of your file, so don't declare it again)
-- Reference: Services/Control/IPCService.qml (v4)
-- ============================================================
local programs = require("modules.programs")
local mainMod  = programs.mainMod
local ipc = "@NQS@ -p @SHELLS@/noctalia/shell.qml ipc call "

-- ── Core panels ────────────────────────────────────────────
hl.bind(mainMod .. " + return", hl.dsp.exec_cmd(ipc .. "launcher toggle"))                 -- Toggle app launcher
hl.bind(mainMod .. " + C",     hl.dsp.exec_cmd(ipc .. "controlCenter toggle"))            -- Toggle control center
hl.bind(mainMod .. " + comma", hl.dsp.exec_cmd(ipc .. "settings toggle"))                        -- Toggle Noctalia settings window
hl.bind(mainMod .. " + W",     hl.dsp.exec_cmd(ipc .. "wallpaper toggle"))                 -- Toggle wallpaper picker
hl.bind(mainMod .. " + backslash",     hl.dsp.exec_cmd(ipc .. "launcher clipboard"))                 -- Toggle Noctalia's clipboard history panel
hl.bind(mainMod .. " + Escape", hl.dsp.exec_cmd(ipc .. "sessionMenu toggle"))                  -- Toggle session menu (logout/reboot/shutdown)

hl.bind("ALT + Tab", hl.dsp.exec_cmd(ipc .. "launcher windows"))                                  -- Alt+Tab style window switcher overlay

-- ── Session ────────────────────────────────────────────────
--hl.bind(mainMod .. " + L", hl.dsp.exec_cmd(ipc .. "lockScreen lock"))                               -- Lock screen

-- Toggle bar
hl.bind(mainMod .. " + period", hl.dsp.exec_cmd(ipc .. "bar toggle"))

-- ── Theme & wallpaper ──────────────────────────────────────
hl.bind(mainMod .. " + D",         hl.dsp.exec_cmd(ipc .. "darkMode toggle"))                  -- Toggle dark/light theme mode
hl.bind(mainMod .. " + SHIFT + W", hl.dsp.exec_cmd(ipc .. "wallpaper random all"))                    -- Random wallpaper, all monitors

-- ── Notifications ──────────────────────────────────────────
hl.bind(mainMod .. " + ALT + D", hl.dsp.exec_cmd(ipc .. "notifications toggleDND"))                    -- Toggle Do Not Disturb

-- ── Desktop widgets (the ones in [desktop_widgets] in your config) ──
hl.bind(mainMod .. " + SHIFT + D", hl.dsp.exec_cmd(ipc .. "desktopWidgets edit"))         -- Toggle desktop-widgets edit mode


-- ── Wireless / Bluetooth / Caffeine / Power profile ───────
hl.bind(mainMod .. " + CTRL + SHIFT + W", hl.dsp.exec_cmd(ipc .. "wifi toggle"))                         -- Toggle Wi-Fi
hl.bind(mainMod .. " + CTRL + SHIFT + B", hl.dsp.exec_cmd(ipc .. "bluetooth toggle"))                     -- Toggle Bluetooth
hl.bind(mainMod .. " + CTRL + SHIFT + C", hl.dsp.exec_cmd(ipc .. "idleInhibitor toggle"))                      -- Toggle caffeine (inhibit idle)
hl.bind(mainMod .. " + CTRL + SHIFT + P", hl.dsp.exec_cmd(ipc .. "powerProfile cycle"))                          -- Cycle power profile
