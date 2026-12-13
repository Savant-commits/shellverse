-- Caelestia shortcuts (direct IPC to the local quickshell instance)
local qs = "@QSGIT@/usr/bin/quickshell ipc -p @SHELLS@/caelestia/qs/shell.qml call"

hl.bind("SUPER + RETURN",     hl.dsp.exec_cmd(qs .. " drawers toggle launcher"))
hl.bind("SUPER + D",          hl.dsp.exec_cmd(qs .. " drawers toggle dashboard"))
hl.bind("SUPER + period",     hl.dsp.exec_cmd(qs .. " drawers toggle utilities"))
hl.bind("SUPER + C",          hl.dsp.exec_cmd(qs .. " drawers toggle sidebar"))
hl.bind("SUPER + ESCAPE",     hl.dsp.exec_cmd(qs .. " drawers toggle session"))
hl.bind("SUPER + ALT + L",    hl.dsp.exec_cmd(qs .. " lock lock"))
