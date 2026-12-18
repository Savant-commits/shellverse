import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root

    readonly property string shellverse: Quickshell.env("HOME") + "/.config/shellverse/shellverse.py"
    

    property bool closing: false
    property bool busy: false
    property int activeIndex: -1
    property bool gotEvent: false
    property bool forceHint: false

    property int page: 0
    property var shellList: []
    property string switching: ""

    function doSwitch(id) {
        if (busy || switching !== "") return
        switching = id
        Quickshell.execDetached(["python3", shellverse, "switch", id])
        relist.restart()
        settled.restart()
    }
    Process {
        id: listProc
        command: ["python3", root.shellverse, "list"]
        stdout: SplitParser { onRead: data => { root.shellList = JSON.parse(data); root.switching = ""; root.syncUpdates() } }
    }
    Timer { id: relist; interval: 2500; onTriggered: listProc.running = true }
    Timer { id: settled; interval: 8000; onTriggered: listProc.running = true }   // catches a shell that died on start

    ListModel { id: shells }

    property bool recheck: false
    onBusyChanged: if (!busy && recheck) checkAll()

    // the Updates tab follows the same list as the Shells tab
    function syncUpdates() {
        var ids = shellList.map(s => s.id), fresh = false
        for (var i = shells.count - 1; i >= 0; i--)
            if (ids.indexOf(shells.get(i).sid) < 0) shells.remove(i)
        shellList.forEach(s => {
            var j = idxOf(s.id)
            if (j >= 0) { shells.setProperty(j, "buildCmds", s.build || ""); return }
            fresh = true
            shells.append({
                sid: s.id, label: s.name, custom: !!s.custom, buildCmds: s.build || "", verJson: "{}",
                status: "idle", current: "", target: "", behind: 0,
                commitsJson: "[]", errTitle: "", errDetail: "", errFix: "", canStash: false,
                canRollback: false, running: false, logText: "", message: "", warning: "",
                diverged: false, dirty: false, expanded: false, path: ""
            })
        })
        updSel = Math.max(0, Math.min(updSel, shells.count - 1))
        if (fresh) { if (busy) recheck = true; else checkAll() }
    }

    function removeShell(id) {
        if (busy && activeIndex >= 0) { grid.notice = "Wait for the running update to finish."; return }
        if (removeProc.running) return
        grid.notice = ""
        removeProc.command = ["python3", Quickshell.env("HOME") + "/.config/shellverse/addshell.py", "remove", id]
        removeProc.running = true
    }
    Process {
        id: removeProc
        stdout: SplitParser { onRead: d => { grid.notice = JSON.parse(d).error || "" } }
        onExited: listProc.running = true
    }

    function statusColor(s) {
        if (s === "uptodate") return "#6fcf97"
        if (s === "available") return "#f2c94c"
        if (s === "error" || s === "failed") return "#ff6b6b"
        return Theme.dim
    }

    function idxOf(id) {
        for (var i = 0; i < shells.count; i++)
            if (shells.get(i).sid === id) return i
        return -1
    }

    function put(i, props) {
        if (i < 0) return
        for (var k in props) shells.setProperty(i, k, props[k])
    }

    function appendLog(i, text) {
        if (i < 0) return
        var t = shells.get(i).logText + text + "\n"
        if (t.length > 6000) t = t.slice(-6000)
        shells.setProperty(i, "logText", t)
    }

    function handleEvent(line) {
        var o
        try { o = JSON.parse(line) } catch (e) { return }
        gotEvent = true
        var i = idxOf(o.id)
        if (o.event === "state") {
            var p = { path: o.path || "", running: !!o.running, canRollback: !!o.canRollback, dirty: !!o.dirty, verJson: JSON.stringify(o.info || {}) }
            if (o.ok) {
                p.errTitle = ""; p.errDetail = ""; p.errFix = ""
                p.current = o.current || ""
                p.target = o.target || ""
                p.behind = o.behind || 0
                p.diverged = !!o.diverged
                p.commitsJson = JSON.stringify(o.commits || [])
                p.status = (o.behind || 0) > 0 ? "available" : "uptodate"
            } else {
                p.status = "error"
                p.expanded = true   // show why the check failed right away
                p.errTitle = o.error.title; p.errDetail = o.error.detail; p.errFix = o.error.fix
            }
            put(i, p)
            if (!updTouched)
                for (var j = 0; j < shells.count; j++)
                    if (shells.get(j).status === "available") { updSel = j; break }
        } else if (o.event === "step") {
            appendLog(i, "\u25B8 " + o.text)
        } else if (o.event === "log") {
            appendLog(i, o.text)
        } else if (o.event === "done") {
            put(i, { message: o.message || "Done", warning: o.warning || "" })
        } else if (o.event === "error") {
            if (i < 0) i = activeIndex
            put(i, {
                status: "failed", expanded: true,
                errTitle: o.title || "Error", errDetail: o.detail || "", errFix: o.fix || "",
                canStash: !!o.canStash,
                message: o.rolledBack ? "Restored the previous version" + (o.knownGood ? " (known good: " + o.knownGood + ")" : "") + "."
                         : o.kept ? "Kept the failed revision " + o.target + " so you can inspect it." : ""
            })
        }
    }

    function checkAll() {
        if (busy) return
        recheck = false
        busy = true
        activeIndex = -1
        for (var i = 0; i < shells.count; i++)
            put(i, { status: "checking", errTitle: "", errDetail: "", errFix: "", message: "", warning: "", canStash: false })
        gotEvent = false
        watchdog.restart()
        checkProc.running = true
    }

    function startOp(i, kind, stash, extra) {
        if (busy) return
        busy = true
        activeIndex = i
        put(i, { status: "updating", logText: "", errTitle: "", errDetail: "", errFix: "", message: "", warning: "", canStash: false, expanded: true })
        var cmd = ["python3", shellverse, kind, shells.get(i).sid]
        if (stash) cmd.push("--stash")
        if (extra) cmd = cmd.concat(extra)
        opProc.command = cmd
        gotEvent = false
        watchdog.restart()
        opProc.running = true
    }

    function openVersions(i, tab) {
        var s = shells.get(i)
        vm.show(s.sid, s.label, tab || "latest")
    }
    function verText(json) {
        var v = {}
        try { v = JSON.parse(json) } catch (e) {}
        if (!v.commit) return ""
        var t = ["VERSION",
                 "Commit         " + v.short + (v.tag ? "   tag " + v.tag : "") + "   " + v.date,
                 "Message        " + v.subject,
                 "Repository     " + v.repo,
                 "Branch         " + (v.branch || "(on a commit or tag)"),
                 "Working tree   " + (v.dirty ? "LOCAL CHANGES" : "clean")]
        if (v.behind !== undefined) t.push("Upstream       " + (v.diverged ? "diverged: " : "") + v.behind + " behind, " + v.ahead + " ahead")
        t.push("Known good      " + (v.knownGood || "none recorded") + "     Previous  " + (v.previous || "none"))
        if (v.shallow) t.push("Shallow clone: older commits are downloaded when needed")
        return t.join("\n")
    }

    property int updSel: 0
    property string updKey: ""
    property bool updTouched: false
    onPageChanged: { if (page === 0 && adder.open) Qt.callLater(adder.focusFirst); else if (page === 1 && vm.open) Qt.callLater(vm.focusFirst); else keys.forceActiveFocus() }

    function updateKey(k) {
        if (k === Qt.Key_Up || k === Qt.Key_Down) {
            updTouched = true
            updSel = Math.max(0, Math.min(shells.count - 1, updSel + (k === Qt.Key_Up ? -1 : 1)))
            updKey = ""
            list.positionViewAtIndex(updSel, ListView.Contain)
            return true
        }
        var it = list.itemAtIndex(updSel)
        if (!it) return false
        if (k === Qt.Key_Left || k === Qt.Key_Right) {
            var a = it.actions()
            var i = a.indexOf(it.selAction) + (k === Qt.Key_Left ? -1 : 1)
            updKey = a[Math.max(0, Math.min(a.length - 1, i))]
            updTouched = true
        } else if (k === Qt.Key_Return || k === Qt.Key_Enter) {
            it.run(it.selAction)
        } else if (k === Qt.Key_V) {
            it.run("versions")
        } else return false
        return true
    }

    function closePopup() {
        console.log("[shell-updater] close requested, busy=" + busy + " closing=" + closing)
        if (closing) return
        if (busy && !forceHint) {          // protect running updates: ask twice
            forceHint = true
            forceTimer.restart()
            return
        }
        closing = true
        exitAnimation.start()
    }

    Component.onCompleted: listProc.running = true

    // if the updater never starts (missing file / wrong path) don't hang forever
    Timer {
        id: forceTimer
        interval: 2500
        onTriggered: root.forceHint = false
    }

    Timer {
        id: watchdog
        interval: 12000
        onTriggered: {
            if (!root.busy || root.gotEvent) return
            checkProc.running = false
            opProc.running = false
            for (var i = 0; i < shells.count; i++) {
                var st = shells.get(i).status
                if (st === "checking" || st === "updating")
                    root.put(i, { status: st === "checking" ? "error" : "failed", expanded: true,
                                  errTitle: "The updater did not start",
                                  errDetail: root.shellverse,
                                  errFix: "Check that this file exists and is executable (chmod +x), or fix the updater path at the top of shell-updater.qml." })
            }
            root.busy = false
        }
    }

    Process {
        id: checkProc
        command: ["python3", root.shellverse, "check", "all"]
        stdout: SplitParser { onRead: data => root.handleEvent(data) }
        onExited: {
            for (var i = 0; i < shells.count; i++)
                if (shells.get(i).status === "checking")
                    root.put(i, { status: "error", errTitle: "Check did not finish",
                                  errDetail: "shell-update exited without a result.",
                                  errFix: "Make sure " + root.shellverse + " exists and is executable: install -Dm755 shell-update ~/.local/bin/shell-update" })
            root.busy = false
        }
        onRunningChanged: if (!running) root.busy = false
    }

    Process {
        id: opProc
        stdout: SplitParser { onRead: data => root.handleEvent(data) }
        stderr: SplitParser { onRead: data => root.appendLog(root.activeIndex, data) }
        onExited: {
            var i = root.activeIndex
            if (i >= 0 && shells.get(i).status === "updating")
                root.put(i, { status: "failed", errTitle: "The updater stopped unexpectedly",
                              errDetail: "See the log above.",
                              errFix: "Run it in a terminal to see the problem: shell-update update " + shells.get(i).sid })
            root.busy = false
        }
        onRunningChanged: if (!running) root.busy = false
    }

    component Btn: Rectangle {
        id: b
        property string text: ""
        property bool primary: false
        property bool active: true
        signal clicked()

        implicitWidth: lbl.implicitWidth + 24
        implicitHeight: 30
        radius: 8
        opacity: active ? 1 : 0.4
        property bool selected: false
        border.width: selected ? 2 : 1
        border.color: selected ? Theme.text : Theme.line
        scale: ma.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: 100 } }
        color: !active ? "#1d2026"
               : ma.containsMouse ? (primary ? Theme.accent : Theme.hover)
               : (primary ? Theme.accent : Theme.card)

        Text {
            id: lbl
            anchors.centerIn: parent
            text: b.text
            color: Theme.text
            font.pixelSize: 12
            font.weight: Font.DemiBold
        }

        MouseArea {
            id: ma
            anchors.fill: parent
            hoverEnabled: true
            enabled: b.active
            onClicked: b.clicked()
        }
    }

    FloatingWindow {
        id: window
        title: "Shellverse"
        implicitWidth: 900
        implicitHeight: 640
        minimumSize: Qt.size(820, 580)
        color: Theme.bg
        onVisibleChanged: if (!visible) Qt.quit()

        Rectangle {
            id: card
            anchors.fill: parent
            color: Theme.bg
            border.width: 1
            border.color: Theme.line
            opacity: 0
            scale: 0.92

            MouseArea { anchors.fill: parent }

            Rectangle {
                width: 120
                height: 2
                anchors.top: parent.top
                anchors.horizontalCenter: parent.horizontalCenter
                radius: 2
                color: root.busy ? "#f2c94c" : Theme.accent

                Behavior on color { ColorAnimation { duration: 200 } }

                SequentialAnimation on width {
                    loops: Animation.Infinite
                    NumberAnimation { to: 170; duration: root.busy ? 450 : 900; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 120; duration: root.busy ? 450 : 900; easing.type: Easing.InOutSine }
                }
            }

            Item {
                id: header
                anchors { top: parent.top; left: parent.left; right: parent.right; margins: 30; leftMargin: 180 }
                height: 62

                Text {
                    text: "SHELLVERSE"
                    color: Theme.text
                    font.pixelSize: 24
                    font.weight: Font.DemiBold
                }
                Text {
                    anchors.top: parent.top
                    anchors.topMargin: 35
                    text: root.forceHint ? "PRESS ESC / CLICK AGAIN TO FORCE CLOSE  (CANCELS THE RUNNING UPDATE)"
                          : root.busy ? "WORKING  /  DON'T CLOSE THIS WINDOW" : ["SHELLS  /  SWITCH", "CHECK & UPDATE", "KEYBINDS", "APPEARANCE"][root.page]
                    color: root.busy ? "#f2c94c" : Theme.dim
                    Behavior on color { ColorAnimation { duration: 150 } }
                    font.pixelSize: 10
                    font.letterSpacing: 1.5
                }
            }

            Column {
                anchors { verticalCenter: parent.verticalCenter; left: parent.left; leftMargin: 30 }
                width: 120
                spacing: 8
                Repeater {
                    model: ["Shells", "Updates", "Binds", "Appearance"]
                    delegate: NavTab {
                        required property string modelData
                        required property int index
                        label: modelData
                        current: root.page === index
                        onClicked: root.page = index
                    }
                }
            }

            ShellGrid {
                id: grid
                visible: root.page === 0
                anchors { top: header.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 180; rightMargin: 30; topMargin: 12 }
                model: root.shellList
                switching: root.switching
                onPick: sid => root.doSwitch(sid)
                onAddRequested: adder.show()
                onIconRequested: (sid, path) => adder.showIcon(sid, path)
                onRemoveRequested: sid => root.removeShell(sid)
            }

            AddShell {
                id: adder
                visible: open && root.page === 0
                anchors.fill: grid
                anchors.bottomMargin: 20
                onClosed: keys.forceActiveFocus()
                onChanged: { listProc.running = true; versePage.call(["get"]) }
            }

            VersionManager {
                id: vm
                visible: open && root.page === 1
                cli: root.shellverse
                busy: root.busy
                z: 5
                anchors { top: header.bottom; bottom: footer.top; left: parent.left; right: parent.right; leftMargin: 180; rightMargin: 30; topMargin: 6; bottomMargin: 10 }
                onClosed: keys.forceActiveFocus()
                onApply: (sid, op, args) => {
                    var i = root.idxOf(sid)
                    if (i < 0) return
                    vm.open = false
                    root.startOp(i, op, false, args)
                    keys.forceActiveFocus()
                }
            }

            VerseSettings {
                id: versePage
                onDone: keys.forceActiveFocus()
                visible: root.page >= 2
                section: root.page
                anchors { top: header.bottom; bottom: parent.bottom; left: parent.left; right: parent.right; leftMargin: 180; rightMargin: 30; topMargin: 12; bottomMargin: 20 }
            }

            ListView {
                id: list
                visible: root.page === 1
                anchors {
                    top: header.bottom; bottom: footer.top
                    left: parent.left; right: parent.right
                    leftMargin: 180; rightMargin: 30; topMargin: 6; bottomMargin: 10
                }
                clip: true
                spacing: 8
                model: shells
                boundsBehavior: Flickable.StopAtBounds

                delegate: Rectangle {
                    id: item

                    required property int index
                    required property string sid
                    required property string label
                    required property string status
                    required property string current
                    required property string target
                    required property int behind
                    required property string commitsJson
                    required property string errTitle
                    required property string errDetail
                    required property string errFix
                    required property bool canStash
                    required property bool canRollback
                    required property bool running
                    required property string logText
                    required property string message
                    required property string warning
                    required property bool diverged
                    required property bool dirty
                    required property bool expanded
                    required property string path
                    required property bool custom
                    required property string buildCmds
                    required property string verJson
                    property string armed: ""      // added shells: build commands shown, waiting for a second press

                    property bool infoOpen: false
                    property string recent: ""
                    readonly property string selAction: {
                        var a = actions()
                        if (index !== root.updSel) return ""
                        return a.indexOf(root.updKey) >= 0 ? root.updKey : a[a.length - 1]
                    }
                    function actions() {
                        var a = ["versions", "info"]
                        if (canRollback) a.push("rollback")
                        if (message !== "" && running) a.push("restart")
                        if (status === "available") a.push("update")
                        if (expanded && canStash) a.push("stash")
                        else if (expanded && status === "failed") a.push("retry")
                        return a
                    }
                    function run(a) {
                        if (a === "versions") root.openVersions(index, "")
                        else if (a === "info") {
                            var open = !(infoOpen && expanded)
                            infoOpen = open
                            shells.setProperty(index, "expanded", open)
                            if (open && path !== "") { recent = ""; logProc.running = true }
                        } else if (root.busy) return
                        else if (a === "restart") Quickshell.execDetached(["python3", root.shellverse, "switch", sid])
                        else if (custom && buildCmds !== "" && armed !== a) {
                            armed = a
                            shells.setProperty(index, "expanded", true)
                        } else {
                            armed = ""
                            root.startOp(index, a === "rollback" ? "rollback" : "update", a === "stash")
                        }
                    }
                    Process {
                        id: logProc
                        command: ["git", "-C", item.path, "log", "-n", "8", "--format=%h  %ad  %s", "--date=short"]
                        stdout: SplitParser { onRead: d => item.recent += d + "\n" }
                    }

                    readonly property bool bad: status === "error" || status === "failed"
                    readonly property string badge:
                        status === "checking" ? "Checking\u2026"
                        : status === "updating" ? "Working\u2026"
                        : status === "uptodate" ? "Up to date"
                        : status === "available" ? (behind + (behind === 1 ? " new commit" : " new commits"))
                        : status === "error" ? "Check failed"
                        : status === "failed" ? "Update failed" : ""
                    readonly property string subtitle:
                        status === "available" ? current + "   \u2192   " + target
                        : status === "error" ? path
                        : status === "checking" ? "looking for updates\u2026"
                        : current

                    readonly property bool pulsing: status === "checking" || status === "updating"
                    property real pulse: 1

                    width: list.width
                    height: body.implicitHeight + 24
                    radius: 12
                    color: hov.containsMouse ? Theme.hover : Theme.card
                    border.width: 1
                    border.color: item.index === root.updSel ? Theme.accent : bad ? "#5a2f33" : hov.containsMouse ? Theme.accent : Theme.line
                    opacity: 0
                    scale: 0.97

                    Behavior on color { ColorAnimation { duration: 100 } }
                    Behavior on border.color { ColorAnimation { duration: 100 } }

                    SequentialAnimation {
                        running: true
                        PauseAnimation { duration: 30 + item.index * 30 }
                        ParallelAnimation {
                            NumberAnimation { target: item; property: "opacity"; to: 1; duration: 130; easing.type: Easing.OutCubic }
                            NumberAnimation { target: item; property: "scale"; to: 1; duration: 190; easing.type: Easing.OutBack }
                        }
                    }

                    SequentialAnimation on pulse {
                        running: item.pulsing
                        loops: Animation.Infinite
                        NumberAnimation { to: 0.35; duration: 600; easing.type: Easing.InOutSine }
                        NumberAnimation { to: 1; duration: 600; easing.type: Easing.InOutSine }
                    }

                    Column {
                        id: body
                        anchors { left: parent.left; right: parent.right; top: parent.top; margins: 12 }
                        spacing: 0

                        Item {
                            width: parent.width
                            height: 36

                            MouseArea {
                                id: hov
                                anchors.fill: parent
                                hoverEnabled: true
                                onClicked: shells.setProperty(item.index, "expanded", !item.expanded)
                            }

                            Column {
                                anchors.left: parent.left
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 2
                                Text {
                                    text: item.label
                                    color: Theme.text
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    text: item.subtitle
                                    color: Theme.dim
                                    font.family: "monospace"
                                    font.pixelSize: 11
                                }
                            }

                            Row {
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 8

                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: item.badge
                                    opacity: item.pulsing ? item.pulse : 1
                                    color: root.statusColor(item.status)
                                    Behavior on color { ColorAnimation { duration: 150 } }
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                                Btn {
                                    text: "Versions"
                                    selected: item.selAction === "versions"
                                    onClicked: item.run("versions")
                                }
                                Btn {
                                    text: "i"
                                    selected: item.selAction === "info"
                                    onClicked: item.run("info")
                                }
                                Btn {
                                    visible: item.canRollback
                                    text: "Rollback"
selected: item.selAction === "rollback"
                                    active: !root.busy
                                    onClicked: item.run("rollback")
                                }
                                Btn {
                                    visible: item.message !== "" && item.running
                                    text: "Restart shell"
selected: item.selAction === "restart"
                                    active: !root.busy
                                    onClicked: Quickshell.execDetached(["python3", root.shellverse, "switch", item.sid])
                                }
                                Btn {
                                    visible: item.status === "available"
                                    primary: true
                                    text: "Update"
selected: item.selAction === "update"
                                    active: !root.busy
                                    onClicked: item.run("update")
                                }
                            }
                        }

                        Item {
                            id: details
                            width: parent.width
                            height: item.expanded ? detailsCol.implicitHeight + 10 : 0
                            opacity: item.expanded ? 1 : 0
                            visible: height > 0
                            enabled: item.expanded
                            clip: true

                            Behavior on height { NumberAnimation { duration: 180; easing.type: Easing.OutCubic } }
                            Behavior on opacity { NumberAnimation { duration: 140 } }

                        Column {
                            id: detailsCol
                            y: 10
                            width: parent.width
                            spacing: 8

                            Text {
                                visible: item.armed !== ""
                                width: parent.width
                                text: "This runs these commands on the repo's code:\n" + item.buildCmds + "\nPress the same button again to run them."
                                textFormat: Text.PlainText
                                color: "#f2c94c"
                                font.family: "monospace"
                                font.pixelSize: 11
                                wrapMode: Text.Wrap
                            }
                            Text {
                                visible: item.infoOpen && item.verJson !== "{}"
                                width: parent.width
                                text: root.verText(item.verJson)
                                textFormat: Text.PlainText
                                color: Theme.text
                                font.family: "monospace"
                                font.pixelSize: 11
                                wrapMode: Text.Wrap
                            }
                            Text {
                                visible: item.infoOpen
                                width: parent.width
                                text: "RECENT COMMITS\n" + (item.recent || "Nothing to show yet.")
                                textFormat: Text.PlainText
                                color: Theme.dim
                                font.family: "monospace"
                                font.pixelSize: 11
                                wrapMode: Text.Wrap
                            }

                            Rectangle {
                                visible: item.errTitle !== ""
                                width: parent.width
                                height: errCol.implicitHeight + 20
                                radius: 8
                                color: "#2a1a1c"
                                border.width: 1
                                border.color: "#5a2f33"

                                Column {
                                    id: errCol
                                    anchors { left: parent.left; right: parent.right; top: parent.top; margins: 10 }
                                    spacing: 6

                                    Text {
                                        width: parent.width
                                        text: item.errTitle
                                        color: "#ff8a8a"
                                        font.pixelSize: 13
                                        font.weight: Font.DemiBold
                                        wrapMode: Text.Wrap
                                    }
                                    Text {
                                        visible: item.errDetail !== ""
                                        width: parent.width
                                        text: item.errDetail
                                        color: "#c9a0a0"
                                        font.family: "monospace"
                                        font.pixelSize: 10
                                        wrapMode: Text.Wrap
                                    }
                                    Text {
                                        visible: item.errFix !== ""
                                        width: parent.width
                                        text: "Fix:  " + item.errFix
                                        color: Theme.text
                                        font.pixelSize: 12
                                        wrapMode: Text.Wrap
                                    }
                                    Row {
                                        visible: item.canStash || item.status === "failed"
                                        spacing: 8
                                        Btn {
                                            visible: item.canStash
                                            text: "Stash & retry"
selected: item.selAction === "stash"
                                            active: !root.busy
                                            onClicked: item.run("stash")
                                        }
                                        Btn {
                                            visible: item.status === "failed" && !item.canStash
                                            text: "Retry"
selected: item.selAction === "retry"
                                            active: !root.busy
                                            onClicked: item.run("update")
                                        }
                                        Btn {
                                            visible: item.status === "failed"
                                            text: "View log"
                                            onClicked: root.openVersions(item.index, "log")
                                        }
                                    }
                                }
                            }

                            Text {
                                visible: item.message !== ""
                                width: parent.width
                                text: item.message
                                color: "#6fcf97"
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                            }
                            Text {
                                visible: item.warning !== ""
                                width: parent.width
                                text: item.warning
                                color: "#f2c94c"
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                            }
                            Text {
                                visible: item.status === "available" && item.diverged
                                width: parent.width
                                text: "Your local commits differ from upstream, so a plain update will fail. The error will show how to fix it."
                                color: "#f2c94c"
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                            }
                            Text {
                                visible: item.status === "available" && item.dirty
                                width: parent.width
                                text: "This repo has local changes. You'll be offered to stash them during the update."
                                color: "#f2c94c"
                                font.pixelSize: 12
                                wrapMode: Text.Wrap
                            }

                            Column {
                                id: commitCol
                                readonly property var commits: JSON.parse(item.commitsJson)
                                visible: item.status === "available" && commits.length > 0
                                width: parent.width
                                spacing: 4

                                Text {
                                    text: "WHAT'S NEW"
                                    color: Theme.dim
                                    font.pixelSize: 10
                                    font.letterSpacing: 1.5
                                }
                                Repeater {
                                    model: commitCol.commits.slice(0, 12)
                                    delegate: Row {
                                        required property var modelData
                                        width: commitCol.width
                                        spacing: 10
                                        Text {
                                            width: 58
                                            text: modelData.hash
                                            color: Theme.dim
                                            font.family: "monospace"
                                            font.pixelSize: 11
                                        }
                                        Text {
                                            width: commitCol.width - 58 - 76 - 20
                                            text: modelData.subject
                                            color: Theme.text
                                            font.pixelSize: 12
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            width: 76
                                            text: modelData.date
                                            color: Theme.dim
                                            font.pixelSize: 11
                                            horizontalAlignment: Text.AlignRight
                                        }
                                    }
                                }
                                Text {
                                    visible: commitCol.commits.length > 12
                                    text: "\u2026 and " + (item.behind - 12) + " more"
                                    color: Theme.dim
                                    font.pixelSize: 11
                                }
                            }

                            Rectangle {
                                visible: item.logText !== ""
                                width: parent.width
                                height: Math.min(logTxt.implicitHeight + 16, 170)
                                radius: 8
                                color: Theme.bg
                                clip: true

                                Text {
                                    id: logTxt
                                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
                                    text: item.logText
                                    color: Theme.dim
                                    font.family: "monospace"
                                    font.pixelSize: 10
                                    wrapMode: Text.Wrap
                                }
                            }
                        }
                        }
                    }
                }
            }

            Item {
                id: footer
                visible: root.page === 1
                anchors { bottom: parent.bottom; left: parent.left; right: parent.right; margins: 30; leftMargin: 180 }
                height: 36

                Btn {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    text: "Check all"
                    primary: true
                    active: !root.busy
                    onClicked: root.checkAll()
                }
                Text {
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: "↑↓ shell   ←→ button   Enter run   V versions   R re-check   Esc close"
                    color: Theme.dim
                    font.pixelSize: 11
                }
            }
        }

        FocusScope {
            id: keys
            anchors.fill: parent
            focus: true
            Keys.onPressed: function(event) {
                var k = event.key
                if (root.page === 0 && adder.open) { adder.focusFirst(); event.accepted = true; return }
                if (root.page === 1 && vm.open) { vm.focusFirst(); event.accepted = true; return }
                if (k === Qt.Key_R && (event.modifiers & Qt.ShiftModifier)) {
                    Quickshell.execDetached(["sh", "-c", "sleep 0.5; exec qs -n -p ~/.config/quickshell/shellverse/shell.qml"])
                    Qt.quit()
                }
                else if (root.page === 0 && k === Qt.Key_R) root.doSwitch("stop")
                else if (k === Qt.Key_Escape) root.closePopup()
                else if (k === Qt.Key_Tab) root.page = (root.page + 1) % 4
                else if (root.page === 0 && k >= Qt.Key_1 && k < Qt.Key_1 + Math.min(9, root.shellList.length)) root.doSwitch(root.shellList[k - Qt.Key_1].id)
                else if (root.page === 1 && k === Qt.Key_R) root.checkAll()
                else if (root.page === 1) { if (!root.updateKey(k)) return }
                else if (root.page >= 2) { if (!versePage.key(k)) return }
                else if (!grid.key(k)) return
                event.accepted = true
            }
        }

        ParallelAnimation {
            running: true
            NumberAnimation { target: card; property: "opacity"; from: 0; to: 1; duration: 130; easing.type: Easing.OutCubic }
            NumberAnimation { target: card; property: "scale"; from: 0.92; to: 1; duration: 220; easing.type: Easing.OutBack }
        }

        ParallelAnimation {
            id: exitAnimation
            NumberAnimation { target: card; property: "opacity"; to: 0; duration: 90; easing.type: Easing.InCubic }
            NumberAnimation { target: card; property: "scale"; to: 0.95; duration: 100; easing.type: Easing.InCubic }
            onFinished: Qt.quit()
        }
    }
}
