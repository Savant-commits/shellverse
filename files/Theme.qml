pragma Singleton
import QtQuick
import Quickshell
import Quickshell.Io
Singleton {
    id: t
    property string name: "violet"
    readonly property var presets: ({
        violet:   ["#14131f","#1d1b2b","#2a2740","#353150","#eeedf7","#918da8","#8b6cf0"],
        graphite: ["#111318","#17191e","#24272d","#30343c","#eeeeef","#777c86","#686d76"],
        ocean:    ["#0d161d","#13212b","#1c3140","#274354","#e8f3f8","#7f9aa8","#2b8fbd"] })
    readonly property var c: presets[name] || presets.violet
    readonly property color bg: c[0]
    readonly property color card: c[1]
    readonly property color hover: c[2]
    readonly property color line: c[3]
    readonly property color text: c[4]
    readonly property color dim: c[5]
    readonly property color accent: c[6]
    Process {
        running: true
        command: ["sh", "-c", "cat ~/.config/shellverse/theme 2>/dev/null"]
        stdout: SplitParser { onRead: d => t.name = d.trim() }
    }
}
