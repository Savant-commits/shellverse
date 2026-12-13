import QtQuick
import Quickshell
import Quickshell.Io
import Quickshell.Wayland

ShellRoot {
    id: root

    readonly property string tomsui: Quickshell.env("HOME") + "/.config/tomsui/tomsui.py"
    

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
        Quickshell.execDetached(["python3", tomsui, "switch", id])
        relist.restart()
    }
    Process {
        id: listProc
        command: ["python3", root.tomsui, "list"]
        stdout: SplitParser { onRead: data => { root.shellList = JSON.parse(data); root.switching = "" } }
    }
    Timer { id: relist; interval: 2500; onTriggered: listProc.running = true }

    ListModel { id: shells }

    function statusColor(s) {
        if (s === "uptodate") return "#6fcf97"
        if (s === "available") return "#f2c94c"
        if (s === "error" || s === "failed") return "#ff6b6b"
        return "#9aa0aa"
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
            var p = { path: o.path || "", running: !!o.running, canRollback: !!o.canRollback, dirty: !!o.dirty }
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
                message: o.rolledBack ? "Rolled back to the previous version." : ""
            })
        }
    }

    function checkAll() {
        if (busy) return
        busy = true
        activeIndex = -1
        for (var i = 0; i < shells.count; i++)
            put(i, { status: "checking", errTitle: "", errDetail: "", errFix: "", message: "", warning: "", canStash: false })
        gotEvent = false
        watchdog.restart()
        checkProc.running = true
    }

    function startOp(i, kind, stash) {
        if (busy) return
        busy = true
        activeIndex = i
        put(i, { status: "updating", logText: "", errTitle: "", errDetail: "", errFix: "", message: "", warning: "", canStash: false, expanded: true })
        var cmd = ["python3", tomsui, kind, shells.get(i).sid]
        if (stash) cmd.push("--stash")
        opProc.command = cmd
        gotEvent = false
        watchdog.restart()
        opProc.running = true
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

    Component.onCompleted: {
        listProc.running = true
        var d = [["noctalia", "Noctalia"], ["illogical", "Illogical Impulse"], ["tide", "Tide Island"],
                 ["caelestia", "Caelestia"], ["serpantinum", "Serpantinum"], ["dux", "Dux Shell"]]
        for (var k = 0; k < d.length; k++)
            shells.append({
                sid: d[k][0], label: d[k][1], status: "idle", current: "", target: "", behind: 0,
                commitsJson: "[]", errTitle: "", errDetail: "", errFix: "", canStash: false,
                canRollback: false, running: false, logText: "", message: "", warning: "",
                diverged: false, dirty: false, expanded: false, path: ""
            })
        checkAll()
    }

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
                                  errDetail: root.tomsui,
                                  errFix: "Check that this file exists and is executable (chmod +x), or fix the updater path at the top of shell-updater.qml." })
            }
            root.busy = false
        }
    }

    Process {
        id: checkProc
        command: ["python3", root.tomsui, "check", "all"]
        stdout: SplitParser { onRead: data => root.handleEvent(data) }
        onExited: {
            for (var i = 0; i < shells.count; i++)
                if (shells.get(i).status === "checking")
                    root.put(i, { status: "error", errTitle: "Check did not finish",
                                  errDetail: "shell-update exited without a result.",
                                  errFix: "Make sure " + root.tomsui + " exists and is executable: install -Dm755 shell-update ~/.local/bin/shell-update" })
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
        border.width: 1
        border.color: "#30343c"
        scale: ma.pressed ? 0.96 : 1
        Behavior on scale { NumberAnimation { duration: 90; easing.type: Easing.OutCubic } }
        Behavior on color { ColorAnimation { duration: 100 } }
        color: !active ? "#1d2026"
               : ma.containsMouse ? (primary ? "#8b8f98" : "#2a2e36")
               : (primary ? "#686d76" : "#20242b")

        Text {
            id: lbl
            anchors.centerIn: parent
            text: b.text
            color: "#eeeeef"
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

    PanelWindow {
        id: window
        visible: true
        anchors { top: true; bottom: true; left: true; right: true }
        color: "transparent"

        WlrLayershell.keyboardFocus: WlrKeyboardFocus.Exclusive

        MouseArea {
            anchors.fill: parent
            onClicked: root.closePopup()
        }

        Rectangle {
            id: card
            width: 860
            height: Math.min(parent.height - 80, 760)
            anchors.centerIn: parent
            radius: 22
            color: "#111318"
            border.width: 1
            border.color: "#30343c"
            opacity: 0
            scale: 0.92

            MouseArea { anchors.fill: parent }

            Rectangle {
                width: 120
                height: 2
                anchors.top: parent.top
                anchors.horizontalCenter: parent.horizontalCenter
                radius: 2
                color: root.busy ? "#f2c94c" : "#8b8f98"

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
                    text: "TOM'S UI"
                    color: "#eeeeef"
                    font.pixelSize: 24
                    font.weight: Font.DemiBold
                }
                Text {
                    anchors.top: parent.top
                    anchors.topMargin: 35
                    text: root.forceHint ? "PRESS ESC / CLICK AGAIN TO FORCE CLOSE  (CANCELS THE RUNNING UPDATE)"
                          : root.busy ? "WORKING  /  DON'T CLOSE THIS WINDOW" : (root.page === 0 ? "SHELLS  /  SWITCH" : "GIT-BASED SHELLS  /  CHECK & UPDATE")
                    color: root.busy ? "#f2c94c" : "#777c86"
                    Behavior on color { ColorAnimation { duration: 150 } }
                    font.pixelSize: 10
                    font.letterSpacing: 1.5
                }
            }

            Column {
                anchors { top: parent.top; left: parent.left; margins: 30 }
                width: 120
                spacing: 8
                Repeater {
                    model: ["Shells", "Updates"]
                    delegate: Btn {
                        required property string modelData
                        required property int index
                        width: 120
                        text: modelData
                        primary: root.page === index
                        onClicked: root.page = index
                    }
                }
            }

            Column {
                visible: root.page === 0
                anchors { top: header.bottom; left: parent.left; right: parent.right; leftMargin: 180; rightMargin: 30; topMargin: 6 }
                spacing: 8
                Repeater {
                    model: root.shellList
                    delegate: Rectangle {
                        id: row
                        required property var modelData
                        required property int index
                        width: parent.width
                        height: 50
                        radius: 12
                        color: area.containsMouse || modelData.running ? "#24272d" : "#17191e"
                        border.width: 1
                        border.color: modelData.running ? "#6fcf97" : area.containsMouse ? "#555a63" : "#292d34"
                        Text {
                            anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
                            text: (row.index + 1) + "    " + row.modelData.name
                            color: "#e7e8ea"
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            anchors { right: parent.right; rightMargin: 15; verticalCenter: parent.verticalCenter }
                            text: root.switching === row.modelData.id ? "Switching\u2026" : row.modelData.running ? "Running" : ""
                            color: "#6fcf97"
                            font.pixelSize: 12
                        }
                        MouseArea {
                            id: area
                            anchors.fill: parent
                            hoverEnabled: true
                            onClicked: root.doSwitch(row.modelData.id)
                        }
                    }
                }
                Btn { text: "Remove shell"; onClicked: root.doSwitch("stop") }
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
                    color: hov.containsMouse ? "#1b1e24" : "#17191e"
                    border.width: 1
                    border.color: bad ? "#5a2f33" : hov.containsMouse ? "#555a63" : "#292d34"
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
                                    color: "#e7e8ea"
                                    font.pixelSize: 14
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    text: item.subtitle
                                    color: "#777c86"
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
                                    visible: item.canRollback
                                    text: "Rollback"
                                    active: !root.busy
                                    onClicked: root.startOp(item.index, "rollback", false)
                                }
                                Btn {
                                    visible: item.message !== "" && item.running
                                    text: "Restart shell"
                                    active: !root.busy
                                    onClicked: Quickshell.execDetached(["python3", root.tomsui, "switch", item.sid])
                                }
                                Btn {
                                    visible: item.status === "available"
                                    primary: true
                                    text: "Update"
                                    active: !root.busy
                                    onClicked: root.startOp(item.index, "update", false)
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
                                        color: "#eeeeef"
                                        font.pixelSize: 12
                                        wrapMode: Text.Wrap
                                    }
                                    Row {
                                        visible: item.canStash || item.status === "failed"
                                        spacing: 8
                                        Btn {
                                            visible: item.canStash
                                            text: "Stash & retry"
                                            active: !root.busy
                                            onClicked: root.startOp(item.index, "update", true)
                                        }
                                        Btn {
                                            visible: item.status === "failed" && !item.canStash
                                            text: "Retry"
                                            active: !root.busy
                                            onClicked: root.startOp(item.index, "update", false)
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
                                    color: "#777c86"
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
                                            color: "#777c86"
                                            font.family: "monospace"
                                            font.pixelSize: 11
                                        }
                                        Text {
                                            width: commitCol.width - 58 - 76 - 20
                                            text: modelData.subject
                                            color: "#cfd1d6"
                                            font.pixelSize: 12
                                            elide: Text.ElideRight
                                        }
                                        Text {
                                            width: 76
                                            text: modelData.date
                                            color: "#5d626b"
                                            font.pixelSize: 11
                                            horizontalAlignment: Text.AlignRight
                                        }
                                    }
                                }
                                Text {
                                    visible: commitCol.commits.length > 12
                                    text: "\u2026 and " + (item.behind - 12) + " more"
                                    color: "#5d626b"
                                    font.pixelSize: 11
                                }
                            }

                            Rectangle {
                                visible: item.logText !== ""
                                width: parent.width
                                height: Math.min(logTxt.implicitHeight + 16, 170)
                                radius: 8
                                color: "#0d0f13"
                                clip: true

                                Text {
                                    id: logTxt
                                    anchors { left: parent.left; right: parent.right; bottom: parent.bottom; margins: 8 }
                                    text: item.logText
                                    color: "#9aa0aa"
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
                    text: "R  re-check      Esc  close"
                    color: "#5d626b"
                    font.pixelSize: 11
                }
            }
        }

        FocusScope {
            anchors.fill: parent
            focus: true

            Keys.onPressed: function(event) {
                if (event.key === Qt.Key_Escape) {
                    root.closePopup()
                    event.accepted = true
                } else if (event.key === Qt.Key_Tab) {
                    root.page = 1 - root.page
                    event.accepted = true
                } else if (root.page === 0 && event.key >= Qt.Key_1 && event.key < Qt.Key_1 + root.shellList.length) {
                    root.doSwitch(root.shellList[event.key - Qt.Key_1].id)
                    event.accepted = true
                } else if (event.key === Qt.Key_R) {
                    root.checkAll()
                    event.accepted = true
                }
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
