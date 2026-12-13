-- illogical-impulse keybinds

-- Overview
--hl.bind("SUPER + TAB",
--    hl.dsp.global("quickshell:overviewWorkspacesToggle"),
--    { description = "ii: Toggle overview" })

-- Left sidebar
--hl.bind("SUPER + A",
--    hl.dsp.global("quickshell:sidebarLeftToggle"),
--    { description = "ii: Toggle left sidebar" })

-- Right sidebar
hl.bind("SUPER + C",
    hl.dsp.global("quickshell:sidebarRightToggle"),
    { description = "ii: Toggle right sidebar" })

-- Media controls
hl.bind("SUPER + M",
    hl.dsp.global("quickshell:mediaControlsToggle"),
    { description = "ii: Toggle media controls" })

-- Widget overlay
hl.bind("SUPER + G",
    hl.dsp.global("quickshell:overlayToggle"),
    { description = "ii: Toggle widget overlay" })

-- Cheatsheet
hl.bind("SUPER + SLASH",
    hl.dsp.global("quickshell:cheatsheetToggle"),
    { description = "ii: Toggle cheatsheet" })

-- On-screen keyboard
--hl.bind("SUPER + K",
--    hl.dsp.global("quickshell:oskToggle"),
--    { description = "ii: Toggle on-screen keyboard" })

-- Bar
hl.bind("SUPER + period",
    hl.dsp.global("quickshell:barToggle"),
    { description = "ii: Toggle bar" })

-- Session menu
hl.bind("SUPER + escape",
    hl.dsp.global("quickshell:sessionToggle"),
    { description = "ii: Session menu" })

--===========================================================================================================================================

-- Wallpaper / Theme

-- Wallpaper selector
hl.bind("SUPER + W",
    hl.dsp.global("quickshell:wallpaperSelectorToggle"),
    { description = "ii: Wallpaper selector" })

-- Random wallpaper
--hl.bind("SUPER + CTRL + SHIFT + W",
--    hl.dsp.global("quickshell:wallpaperSelectorRandom"),
--    { description = "ii: Random wallpaper" })

-- Toggle light/dark mode
hl.bind("SUPER + D",
    hl.dsp.global("quickshell:toggleLightDark"),
    { description = "ii: Toggle light/dark mode" })

-- Restart ii widgets
--hl.bind("SUPER + CTRL + R",
--    hl.dsp.exec_cmd("killall ydotool qs quickshell; qs -c ii &"),
--    { description = "ii: Restart widgets" })

-- Cycle panel family  (windows task bar)
--hl.bind("SUPER + CTRL + P",
--    hl.dsp.global("quickshell:panelFamilyCycle"),
--    { description = "ii: Cycle panel family" })


--==========================================================================================================================================


-- Utilities

-- Clipboard history
hl.bind("SUPER + backslash",
    hl.dsp.global("quickshell:overviewClipboardToggle"),
    { description = "ii: Clipboard history" })

-- Emoji picker
hl.bind("SUPER + comma",
    hl.dsp.global("quickshell:overviewEmojiToggle"),
    { description = "ii: Emoji picker" })

-- Region screenshot
--hl.bind("SUPER + SHIFT + print",
--    hl.dsp.global("quickshell:regionScreenshot"),
--    { description = "ii: Screenshot region" })

-- Region search / Google Lens
--hl.bind("SUPER + SHIFT + A",
--    hl.dsp.global("quickshell:regionSearch"),
--    { description = "ii: Search selected region" })

-- OCR selected region
--hl.bind("SUPER + SHIFT + X",
--    hl.dsp.global("quickshell:regionOcr"),
--    { description = "ii: OCR selected region" })

-- Translate selected region
--hl.bind("SUPER + SHIFT + T",
--    hl.dsp.global("quickshell:screenTranslate"),
--    { description = "ii: Translate screen region" })

-- Color picker
hl.bind("SUPER + SHIFT + C",
    hl.dsp.exec_cmd("hyprpicker -a"),
    { description = "ii: Color picker" })

-- Screen recording
hl.bind("SUPER + SHIFT + R",
    hl.dsp.global("quickshell:regionRecord"),
    { locked = true, description = "ii: Record region" })


--==========================================================================================================================================


-- Session / Power

-- Session menu
hl.bind("SUPER + ESCAPE",
    hl.dsp.global("quickshell:sessionToggle"),
    {
        release = true,
        description = "ii: Session menu" 
    })

-- Lock
--hl.bind("SUPER + L",
--    hl.dsp.exec_cmd("qs -p @HOME@/qs-shell/dots-hyprland/dots/.config/quickshell/ii ipc call lock activate"),
--    { description = "Session: Lock" })

-- Suspend
--hl.bind("SUPER + SHIFT + L",
--    hl.dsp.exec_cmd("systemctl suspend || loginctl suspend"),
--    { locked = true, description = "Session: Sleep" })

-- Shutdown
--hl.bind("CTRL + SHIFT + ALT + SUPER + DELETE",
--    hl.dsp.exec_cmd("systemctl poweroff || loginctl poweroff"),
--    { description = "Session: Shut down" })


--==========================================================================================================================================


-- Task manager
hl.bind("CTRL + SHIFT + ESCAPE",
    hl.dsp.exec_cmd("command -v btop && kitty --class btop-float -1 fish -c btop"),
    { description = "ii: Task manager" })


--==========================================================================================================================================


-- Launcher / Search

-- Main launcher
--    hl.bind("SUPER + SPACE",
--    hl.dsp.global("quickshell:launcherToggle"),
--    { description = "ii: Launcher" })

hl.bind("SUPER + RETURN",
    hl.dsp.global("quickshell:searchToggleRelease"),
    { description = "ii: Launcher" })

-- Clipboard search
--hl.bind("SUPER + SHIFT + V",
--    hl.dsp.global("quickshell:clipboardToggle"),
--    { description = "ii: Clipboard search" })

-- Command runner
--hl.bind("SUPER + R",
--    hl.dsp.global("quickshell:runnerToggle"),
--    { description = "ii: Command runner" })

-- Application search
--    hl.bind("SUPER + SHIFT + SPACE",
--    hl.dsp.global("quickshell:appLauncherToggle"),
--    { description = "ii: Application launcher" })


--==========================================================================================================================================





