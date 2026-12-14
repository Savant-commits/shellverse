import QtQuick
import Quickshell
import Quickshell.Io

FocusScope {
    id: a
    property bool open: false
    property string step: "form"        // form, cloning, review, installing, icon
    property string sid: ""
    property var plan: ({})
    property string message: ""
    signal closed()
    signal changed()

    readonly property string script: Quickshell.env("HOME") + "/.config/shellverse/addshell.py"

    function show() {
        if (step === "icon") reset()
        open = true
        Qt.callLater(focusFirst)
    }
    function showIcon(id, path) {
        if (step !== "form") { message = "Finish or cancel the shell you are adding first."; show(); return }
        step = "icon"; sid = id; iconF.value = path; message = ""
        open = true
        Qt.callLater(focusFirst)
    }
    function focusFirst() {
        var f = step === "review" ? pacmanF : step === "icon" ? iconF : step === "form" ? linkF : null
        if (f) f.grab(); else a.forceActiveFocus()
    }
    function hide() { open = false; closed() }
    function reset() { step = "form"; sid = ""; plan = ({}); message = ""; iconF.value = "" }
    function cancel() {
        if (step === "review") Quickshell.execDetached(["python3", script, "cancel", sid])
        if (step !== "installing" && step !== "cloning") reset()
        hide()
    }
    function call(args) {
        if (proc.running) return false
        message = ""
        proc.action = args[0]
        proc.command = ["python3", script].concat(args)
        proc.running = true
        return true
    }
    function submit() {
        if (step === "form") {
            if (!linkF.value.trim() || !nameF.value.trim()) { message = "Fill in the link and a name."; return }
            if (call(["plan", linkF.value, nameF.value])) { step = "cloning"; a.forceActiveFocus() }
        } else if (step === "review") {
            call(["confirm", sid, JSON.stringify({
                pacman: pacmanF.value, aur: aurF.value, build: buildF.value, start: startF.value,
                stop: stopF.value, binds: bindsF.value, icon: iconF.value })])
        } else if (step === "icon") {
            if (iconF.value.trim()) call(["icon", sid, iconF.value])
            else message = "Choose an image first."
        }
    }
    function handle(line) {
        var o
        try { o = JSON.parse(line) } catch (e) { return }
        if (proc.action === "browse") {
            if (o.path) iconF.value = o.path
            else message = o.error || ""
            return
        }
        if (o.error && !o.state) {
            message = o.error
            if (step === "cloning") { step = "form"; Qt.callLater(focusFirst) }
            return
        }
        if (proc.action === "plan") {
            plan = o; sid = o.id; step = "review"
            pacmanF.value = o.pacman; aurF.value = o.aur; buildF.value = o.build; startF.value = o.start
            stopF.value = o.stop; bindsF.value = o.binds; iconF.value = o.icon
            if (open) Qt.callLater(focusFirst)
        } else if (o.state === "installing") {
            step = "installing"; a.forceActiveFocus()
        } else if (o.state === "failed") {
            step = "review"; message = o.error
            if (open) Qt.callLater(focusFirst)
        } else if (o.state === "done") {
            var was = open
            reset(); open = false; changed()
            if (was) closed()
        }
    }

    visible: open
    Keys.onPressed: function(event) {
        if (event.key === Qt.Key_Escape) a.hide()
        else if ((event.key === Qt.Key_Return || event.key === Qt.Key_Enter) && (event.modifiers & Qt.ControlModifier)) a.submit()
        event.accepted = true      // nothing typed here may trigger window shortcuts
    }

    Process {
        id: proc
        property string action: ""
        stdout: SplitParser { onRead: d => a.handle(d) }
        onExited: code => { if (code !== 0 && a.step === "cloning") { a.step = "form"; a.message = "addshell.py stopped. Run it in a terminal to see why." } }
    }
    Timer {
        interval: 2000; repeat: true
        running: a.step === "installing"
        onTriggered: a.call(["status", a.sid])
    }

    component Field: Column {
        id: f
        property string label: ""
        property alias value: edit.text
        property bool multi: false
        function grab() { edit.forceActiveFocus() }
        width: parent.width
        spacing: 4
        Text { text: f.label; color: Theme.dim; font.pixelSize: 11 }
        Rectangle {
            width: parent.width
            height: edit.implicitHeight + 14
            radius: 8
            color: Theme.card
            border.color: edit.activeFocus ? Theme.accent : Theme.line
            TextEdit {
                id: edit
                anchors { left: parent.left; right: parent.right; top: parent.top; margins: 7 }
                color: Theme.text
                selectionColor: Theme.accent
                selectByMouse: true
                activeFocusOnTab: true
                wrapMode: TextEdit.WrapAnywhere
                textFormat: TextEdit.PlainText
                font.pixelSize: 12
                font.family: f.multi ? "monospace" : Qt.application.font.family
                onActiveFocusChanged: if (activeFocus) flick.reveal(f)
                Keys.onPressed: function(event) {
                    var enter = event.key === Qt.Key_Return || event.key === Qt.Key_Enter
                    if (event.key === Qt.Key_Tab || event.key === Qt.Key_Backtab) {
                        var n = edit.nextItemInFocusChain(event.key === Qt.Key_Tab)
                        if (n) n.forceActiveFocus()
                        event.accepted = true
                    } else if (enter && !f.multi) {
                        a.submit()
                        event.accepted = true
                    }
                }
            }
        }
    }

    component Action: Rectangle {
        id: b
        property string text: ""
        property bool primary: false
        signal clicked()
        width: t.implicitWidth + 28; height: 30; radius: 8
        color: primary ? Theme.accent : area.containsMouse ? Theme.hover : Theme.card
        border.width: activeFocus ? 2 : 1
        border.color: activeFocus ? Theme.text : Theme.line
        activeFocusOnTab: true
        Keys.onReturnPressed: clicked()
        Keys.onEnterPressed: clicked()
        Keys.onSpacePressed: clicked()
        Text { id: t; anchors.centerIn: parent; text: b.text; color: Theme.text; font.pixelSize: 12; font.weight: Font.DemiBold }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: b.clicked() }
    }

    Rectangle { anchors.fill: parent; color: Theme.bg }
    MouseArea { anchors.fill: parent; hoverEnabled: true }

    Text {
        id: title
        text: a.step === "icon" ? "Choose an icon" : a.step === "review" ? "Check these commands before anything runs"
              : a.step === "installing" ? "Installing in the terminal" : "Add a shell"
        color: Theme.text; font.pixelSize: 15; font.weight: Font.DemiBold
    }

    Flickable {
        id: flick
        anchors { top: title.bottom; topMargin: 12; left: parent.left; right: parent.right; bottom: bar.top; bottomMargin: 10 }
        contentHeight: col.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        function reveal(item) {
            var y = item.mapToItem(col, 0, 0).y
            if (y < contentY) contentY = y
            else if (y + item.height > contentY + height) contentY = Math.min(y, y + item.height - height)
        }
        Column {
            id: col
            width: flick.width
            spacing: 10

            Field { id: linkF; visible: a.step === "form"; label: "Git link" }
            Field { id: nameF; visible: a.step === "form"; label: "Name" }

            Text {
                visible: a.step === "cloning" || a.step === "installing"
                width: parent.width
                wrapMode: Text.Wrap
                color: Theme.dim; font.pixelSize: 12
                text: a.step === "cloning" ? "Cloning and reading the repo. Nothing from it is run."
                      : "Watch the terminal: it lists every command and asks for your password if packages are needed. You can close this panel."
            }
            Text {
                visible: a.step === "review" && !!a.plan.notes
                width: parent.width
                wrapMode: Text.Wrap
                textFormat: Text.PlainText
                text: a.plan.notes || ""
                color: "#f2c94c"; font.pixelSize: 12
            }
            Field { id: pacmanF; visible: a.step === "review"; label: "Packages (pacman)"; multi: true }
            Field { id: aurF; visible: a.step === "review"; label: "Packages (AUR)"; multi: true }
            Field { id: buildF; visible: a.step === "review"; label: "Build commands, one per line, run inside " + (a.plan.dir || ""); multi: true }
            Field { id: startF; visible: a.step === "review"; label: "Start command" }
            Field { id: stopF; visible: a.step === "review"; label: "Stop command (optional)" }
            Field { id: bindsF; visible: a.step === "review"; label: "Binds file (Hyprland runs this when the shell is active)"; multi: true }
            Field { id: iconF; visible: a.step === "review" || a.step === "icon"; label: "Icon image path (empty shows the first letter)" }
            Flow {
                visible: a.step === "review" || a.step === "icon"
                width: parent.width
                spacing: 8
                Repeater {
                    model: a.step === "review" ? (a.plan.icons || []) : []
                    delegate: Rectangle {
                        id: pick
                        required property string modelData
                        width: 48; height: 48; radius: 8
                        color: Theme.card
                        border.width: iconF.value === modelData || activeFocus ? 2 : 1
                        border.color: iconF.value === modelData ? Theme.accent : activeFocus ? Theme.text : Theme.line
                        activeFocusOnTab: true
                        Keys.onReturnPressed: iconF.value = modelData
                        Keys.onSpacePressed: iconF.value = modelData
                        Image { anchors.fill: parent; anchors.margins: 6; fillMode: Image.PreserveAspectFit; source: "file://" + pick.modelData }
                        MouseArea { anchors.fill: parent; onClicked: iconF.value = pick.modelData }
                    }
                }
                Action { text: "Browse…"; onClicked: a.call(["browse"]) }
            }
        }
    }

    Column {
        id: bar
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 8
        Text {
            visible: a.message !== ""
            width: parent.width
            wrapMode: Text.Wrap
            textFormat: Text.PlainText
            text: a.message
            color: "#ff8a8a"; font.pixelSize: 12
        }
        Row {
            spacing: 8
            Action {
                visible: a.step === "form" || a.step === "review" || a.step === "icon"
                primary: true
                text: a.step === "form" ? "Clone and inspect" : a.step === "review" ? "Run these and install" : "Save icon"
                onClicked: a.submit()
            }
            Action {
                text: a.step === "review" ? "Discard" : a.step === "installing" || a.step === "cloning" ? "Hide" : "Cancel"
                onClicked: a.cancel()
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: "Tab next field   Ctrl+Enter confirm   Esc hide"
                color: Theme.dim; font.pixelSize: 11
            }
        }
    }
}
