import QtQuick
import Quickshell.Io

// Pick an exact version of one shell: latest, a tag, a commit, a branch, or any revision it has been on.
// Nothing changes until you press Apply on the preview. The work is done by shell-update.py.
FocusScope {
    id: vm
    property bool open: false
    property bool busy: false
    property string cli: ""
    property string sid: ""
    property string shellName: ""
    property string tab: "latest"
    property var items: []
    property int sel: 0
    property var pv: null                    // the preview being looked at
    property var spec: ({})                  // what was asked for: { kind, value }
    property var queued: null
    property string message: ""
    property string logText: ""
    property bool working: false
    readonly property var tabs: [["latest", "Latest"], ["tags", "Tags"], ["commits", "Commits"],
                                 ["branches", "Branches"], ["history", "History"], ["log", "Log"]]
    readonly property bool listy: tab === "tags" || tab === "commits" || tab === "branches"
    signal closed()
    signal apply(string sid, string op, var args)

    function show(id, name, t) {
        sid = id; shellName = name; open = true
        load(t || "latest")
        Qt.callLater(focusFirst)
    }
    function leaveFilter() { filter.focus = false; vm.forceActiveFocus() }
    function focusFirst() { leaveFilter() }
    function hide() { open = false; closed() }

    function run(args) {
        if (proc.running) { queued = args; return }
        working = true
        proc.command = ["python3", cli].concat(args)
        proc.running = true
    }
    function load(t) {
        tab = t; items = []; sel = 0; pv = null; message = ""
        if (t === "latest") preview({ kind: "latest", value: "" })
        else if (t === "history") run(["history", sid])
        else if (t === "log") run(["log", sid, "--lines", "300"])
        else run(["versions", sid, "--kind", t, "--filter", filter.text])
    }
    function refresh() {
        if (listy) run(["versions", sid, "--kind", tab, "--filter", filter.text, "--refresh"])
        else if (tab === "latest") preview(spec)
    }
    function preview(s) {
        spec = s; message = ""
        run(["preview", sid].concat(s.kind === "latest" ? ["--latest"] : ["--" + s.kind, s.value]))
    }
    function choose() {
        if (items.length > 0 && sel < items.length) {
            var it = items[sel]
            if (tab === "history") { if (!it.current) preview({ kind: "commit", value: it.sha, from: "history" }) }
            else preview({ kind: tab === "tags" ? "tag" : tab === "branches" ? "branch" : "commit", value: it.name })
        } else if (listy && filter.text.trim() !== "") {   // a value that is not in the list, for example a full SHA
            preview({ kind: tab === "tags" ? "tag" : tab === "branches" ? "branch" : "commit", value: filter.text.trim() })
        }
    }
    readonly property bool needsAck: pv !== null && pv.warnings.length > 0
    function doApply() {
        if (busy || !pv || pv.same) return
        var args = spec.kind === "latest" ? ["--latest"] : ["--" + spec.kind, spec.value]
        if (pv.dirty.length > 0) args.push("--stash")
        apply(sid, spec.from === "history" ? "rollback" : "update", args)
    }
    function handle(line) {
        var o
        try { o = JSON.parse(line) } catch (e) { return }
        if (o.event === "versions") {
            items = o.items; sel = Math.min(sel, Math.max(0, items.length - 1))
            message = o.fetchError ? "Could not refresh (" + o.fetchError + "). Showing what is already downloaded." : ""
        } else if (o.event === "history") { items = o.revisions
        } else if (o.event === "preview") { pv = o
        } else if (o.event === "logtext") { logText = o.text || "No log yet."
        } else if (o.event === "error") { message = (o.title || "Error") + (o.fix ? "  " + o.fix : "") }
    }
    function nextTab(d) {
        var i = 0
        for (var k = 0; k < tabs.length; k++) if (tabs[k][0] === tab) i = k
        load(tabs[(i + d + tabs.length) % tabs.length][0])
    }
    function move(d) {
        if (pv) return
        sel = Math.max(0, Math.min(items.length - 1, sel + d))
        rows.positionViewAtIndex(sel, ListView.Contain)
    }

    visible: open
    Keys.onPressed: function(event) {
        var k = event.key
        if (k === Qt.Key_Escape) { if (pv && tab !== "latest") pv = null; else if (filter.activeFocus) vm.leaveFilter(); else vm.hide() }
        else if (k === Qt.Key_Tab) nextTab(1)
        else if (k === Qt.Key_Backtab) nextTab(-1)
        else if (k === Qt.Key_Right && !filter.activeFocus) nextTab(1)
        else if (k === Qt.Key_Left && !filter.activeFocus) nextTab(-1)
        else if (k === Qt.Key_Up) move(-1)
        else if (k === Qt.Key_Down) move(1)
        else if (k === Qt.Key_Return || k === Qt.Key_Enter) { if (pv) doApply(); else choose() }
        else if (k === Qt.Key_Slash && listy && !pv) filter.forceActiveFocus()
        else if (k === Qt.Key_R && !filter.activeFocus) refresh()
        else if (k === Qt.Key_A && pv && !filter.activeFocus) doApply()
        event.accepted = true      // nothing typed here may trigger window shortcuts
    }

    Process {
        id: proc
        stdout: SplitParser { onRead: d => vm.handle(d) }
        onExited: {
            vm.working = false
            if (vm.queued) { var q = vm.queued; vm.queued = null; vm.run(q) }
        }
    }
    Timer { id: typing; interval: 250; onTriggered: if (vm.listy) vm.run(["versions", vm.sid, "--kind", vm.tab, "--filter", filter.text]) }

    component Action: Rectangle {
        id: b
        property string text: ""
        property bool primary: false
        property bool active: true
        signal clicked()
        width: t.implicitWidth + 24; height: 28; radius: 8
        opacity: active ? 1 : 0.4
        color: primary ? Theme.accent : area.containsMouse ? Theme.hover : Theme.card
        border.width: 1; border.color: Theme.line
        Text { id: t; anchors.centerIn: parent; text: b.text; color: Theme.text; font.pixelSize: 12; font.weight: Font.DemiBold }
        MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: if (b.active) b.clicked() }
    }

    Rectangle { anchors.fill: parent; color: Theme.bg }
    MouseArea { anchors.fill: parent; hoverEnabled: true }

    Row {
        id: head
        spacing: 6
        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: vm.shellName + "   "
            color: Theme.text; font.pixelSize: 15; font.weight: Font.DemiBold
        }
        Repeater {
            model: vm.tabs
            delegate: Rectangle {
                required property var modelData
                width: lbl.implicitWidth + 20; height: 26; radius: 13
                color: vm.tab === modelData[0] ? Theme.accent : "transparent"
                border.width: 1; border.color: vm.tab === modelData[0] ? Theme.accent : Theme.line
                Text { id: lbl; anchors.centerIn: parent; text: modelData[1]; color: Theme.text; font.pixelSize: 12 }
                MouseArea { anchors.fill: parent; onClicked: vm.load(modelData[0]) }
            }
        }
    }

    Rectangle {
        id: filterBox
        visible: vm.listy && !vm.pv
        anchors { top: head.bottom; topMargin: 10; left: parent.left; right: parent.right }
        height: 30; radius: 8; color: Theme.card
        border.width: 1; border.color: filter.activeFocus ? Theme.accent : Theme.line
        TextInput {
            id: filter
            anchors { fill: parent; leftMargin: 10; rightMargin: 10 }
            verticalAlignment: TextInput.AlignVCenter
            color: Theme.text; selectionColor: Theme.accent; font.pixelSize: 12; clip: true
            onTextChanged: typing.restart()
            onAccepted: vm.choose()
        }
        Text {
            visible: filter.text === "" && !filter.activeFocus
            anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
            text: vm.tab === "commits" ? "/  search by message, author or hash, or type a full SHA and press Enter"
                  : "/  search, or type a name and press Enter"
            color: Theme.dim; font.pixelSize: 12
        }
    }

    ListView {
        id: rows
        visible: (vm.listy || vm.tab === "history") && !vm.pv
        anchors { top: vm.listy ? filterBox.bottom : head.bottom; topMargin: 8; left: parent.left; right: parent.right; bottom: bar.top; bottomMargin: 8 }
        clip: true; spacing: 4; boundsBehavior: Flickable.StopAtBounds
        model: vm.items
        delegate: Rectangle {
            id: row
            required property var modelData
            required property int index
            width: rows.width; height: 38; radius: 8
            color: vm.sel === index ? Theme.hover : Theme.card
            border.width: 1; border.color: vm.sel === index ? Theme.accent : Theme.line
            Text {
                id: nm
                anchors { left: parent.left; leftMargin: 10; verticalCenter: parent.verticalCenter }
                width: 190; elide: Text.ElideRight
                text: vm.tab === "history" ? row.modelData.short + (row.modelData.tag ? "  " + row.modelData.tag : "") : row.modelData.name
                color: Theme.text; font.family: "monospace"; font.pixelSize: 12
            }
            Text {
                anchors { left: nm.right; leftMargin: 8; right: flags.left; rightMargin: 8; verticalCenter: parent.verticalCenter }
                elide: Text.ElideRight
                text: (row.modelData.date || "") + "   " + (row.modelData.subject || "") + (row.modelData.author ? "   " + row.modelData.author : "")
                color: Theme.dim; font.pixelSize: 11
            }
            Text {
                id: flags
                anchors { right: parent.right; rightMargin: 10; verticalCenter: parent.verticalCenter }
                text: ((row.modelData.installed || row.modelData.current) ? "installed  " : "")
                      + (row.modelData.knownGood ? "known good  " : "") + (row.modelData.latest ? "latest  " : "")
                      + (row.modelData.present === false ? "not in this clone" : "")
                color: "#6fcf97"; font.pixelSize: 11
            }
            MouseArea { anchors.fill: parent; onClicked: { vm.sel = row.index; vm.choose() } }
        }
    }
    Text {
        visible: rows.visible && vm.items.length === 0 && !vm.working
        anchors { top: rows.top; topMargin: 12; left: parent.left; right: parent.right }
        wrapMode: Text.Wrap; color: Theme.dim; font.pixelSize: 12
        text: vm.tab === "tags" ? "No tags downloaded yet. Press R to ask the remote for them."
              : vm.tab === "branches" ? "No branches known. Press R to refresh from the remote."
              : "Nothing matches."
    }

    Flickable {
        id: logView
        visible: vm.tab === "log"
        anchors { top: head.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: bar.top; bottomMargin: 8 }
        contentHeight: logTxt.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        onContentHeightChanged: contentY = Math.max(0, contentHeight - height)
        Text { id: logTxt; width: logView.width; text: vm.logText; textFormat: Text.PlainText; wrapMode: Text.Wrap
               color: Theme.dim; font.family: "monospace"; font.pixelSize: 11 }
    }

    Flickable {
        id: pvView
        visible: vm.pv !== null
        anchors { top: head.bottom; topMargin: 10; left: parent.left; right: parent.right; bottom: bar.top; bottomMargin: 8 }
        contentHeight: pvCol.implicitHeight; clip: true; boundsBehavior: Flickable.StopAtBounds
        Column {
            id: pvCol
            width: pvView.width; spacing: 10
            Text {
                width: parent.width; wrapMode: Text.Wrap; color: Theme.text; font.pixelSize: 13; textFormat: Text.PlainText
                text: vm.pv ? "Current   " + vm.pv.current.short + "  " + (vm.pv.current.tag || "") + "  " + (vm.pv.current.date || "")
                              + "\n              " + (vm.pv.current.subject || "")
                              + "\nTarget    " + vm.pv.target.short + "  " + (vm.pv.target.tag || "") + "  " + (vm.pv.target.date || "")
                              + "\n              " + (vm.pv.target.subject || "") : ""
                font.family: "monospace"
            }
            Text {
                width: parent.width; wrapMode: Text.Wrap; font.pixelSize: 12; textFormat: Text.PlainText
                color: vm.pv && vm.pv.same ? "#6fcf97" : Theme.text
                text: !vm.pv ? "" : vm.pv.same ? "This is the version you are on."
                      : vm.pv.relation === "upgrade" ? vm.pv.added + " newer commits will be applied."
                      : vm.pv.relation === "downgrade" ? "This is OLDER. " + vm.pv.removed + " commits will be left behind (kept in git, restorable from History)."
                      : "The two versions have diverged: " + vm.pv.added + " added, " + vm.pv.removed + " left behind."
                         + "  " + vm.pv.files + " files changed (+" + vm.pv.insertions + " -" + vm.pv.deletions + ")"
            }
            Text {
                visible: !!vm.pv && !vm.pv.same
                width: parent.width; wrapMode: Text.Wrap; color: Theme.dim; font.pixelSize: 11; font.family: "monospace"; textFormat: Text.PlainText
                text: !vm.pv ? "" : vm.pv.commits.slice(0, 12).map(c => "+ " + c.hash + "  " + c.subject).join("\n")
                      + (vm.pv.dropped.length ? "\n" : "") + vm.pv.dropped.slice(0, 6).map(c => "- " + c.hash + "  " + c.subject).join("\n")
                      + (vm.pv.fileList.length ? "\n\nFiles:\n" + vm.pv.fileList.slice(0, 14).map(f => f.status + " " + f.path).join("\n") : "")
            }
            Text {
                visible: !!vm.pv && vm.pv.needsBuild && !vm.pv.same
                width: parent.width; wrapMode: Text.Wrap; color: Theme.dim; font.pixelSize: 11; textFormat: Text.PlainText
                text: vm.pv ? "After switching it will run: " + vm.pv.buildSteps.join(", ") + ". If anything fails, the current version is restored." : ""
            }
            Text {
                visible: !!vm.pv && vm.pv.warnings.length > 0
                width: parent.width; wrapMode: Text.Wrap; color: "#f2c94c"; font.pixelSize: 12; textFormat: Text.PlainText
                text: vm.pv ? "Compatibility warning. This is a best guess, not a guarantee:\n" + vm.pv.warnings.join("\n") : ""
            }
            Text {
                visible: !!vm.pv && vm.pv.dirty.length > 0
                width: parent.width; wrapMode: Text.Wrap; color: "#f2c94c"; font.pixelSize: 12; textFormat: Text.PlainText
                text: vm.pv ? "Local changes in " + vm.pv.dirty.length + " files. Apply saves a copy as a patch, stashes them, and puts them back afterwards:\n"
                              + vm.pv.dirty.slice(0, 8).join("\n") : ""
            }
        }
    }

    Column {
        id: bar
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        spacing: 8
        Text {
            visible: vm.message !== ""
            width: parent.width; wrapMode: Text.Wrap; textFormat: Text.PlainText
            text: vm.message; color: "#ff8a8a"; font.pixelSize: 12
        }
        Row {
            spacing: 8
            Action {
                visible: vm.pv !== null
                primary: true
                active: !vm.busy && !!vm.pv && !vm.pv.same
                text: vm.pv && vm.pv.dirty.length ? "Stash changes and apply"
                      : vm.needsAck ? "Continue anyway" : vm.spec.from === "history" ? "Restore this version" : "Apply"
                onClicked: vm.doApply()
            }
            Action { visible: vm.pv !== null && vm.tab !== "latest"; text: "Back"; onClicked: vm.pv = null }
            Action { visible: vm.listy || vm.tab === "latest"; text: "Refresh from remote"; onClicked: vm.refresh() }
            Action { text: "Close"; onClicked: vm.hide() }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: vm.working ? "Working\u2026" : vm.busy ? "Another operation is running" : "Tab sections   \u2191\u2193 choose   Enter apply   / search   R refresh   Esc back"
                color: Theme.dim; font.pixelSize: 11
            }
        }
    }
}
