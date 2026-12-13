import QtQuick
import Quickshell
import Quickshell.Io
Item {
    id: s
    property int section: 2
    property var data_: ({ binds: [], look: [] })
    property string message: ""
    function call(args) {
        if (p.running) return
        p.command = ["python3", Quickshell.env("HOME") + "/.config/shellverse/settings.py"].concat(args)
        p.running = true
    }
    Process {
        id: p
        stdout: SplitParser { onRead: d => { var o = JSON.parse(d); s.data_ = o; s.message = o.message } }
    }
    Component.onCompleted: call(["get"])
    onVisibleChanged: if (visible) call(["get"])

    Row {
        id: themes
        visible: s.section === 3
        spacing: 8
        Text { text: "Theme"; color: Theme.text; anchors.verticalCenter: parent.verticalCenter }
        Repeater {
            model: Object.keys(Theme.presets)
            delegate: Rectangle {
                required property string modelData
                width: 90; height: 30; radius: 8
                color: Theme.presets[modelData][1]
                border.width: 2
                border.color: Theme.name === modelData ? Theme.presets[modelData][6] : Theme.line
                Text { anchors.centerIn: parent; text: parent.modelData; color: "white"; font.pixelSize: 12 }
                MouseArea { anchors.fill: parent; onClicked: { Theme.name = parent.modelData; s.call(["theme", parent.modelData]) } }
            }
        }
    }
    property string group: "general"
    Row {
        visible: s.section === 2
        spacing: 8
        Repeater {
            model: ["general", "shell"]
            delegate: Rectangle {
                required property string modelData
                width: 110; height: 30; radius: 8
                color: s.group === modelData ? Theme.accent : Theme.card
                Text { anchors.centerIn: parent; color: Theme.text; font.pixelSize: 12
                       text: parent.modelData === "general" ? "General" : "Shell binds" }
                MouseArea { anchors.fill: parent; onClicked: s.group = parent.modelData }
            }
        }
    }
    ListView {
        anchors { fill: parent; topMargin: 44; bottomMargin: 24 }
        clip: true
        spacing: 6
        model: s.section === 3 ? s.data_.look : s.data_.binds.filter(b => (b.key.split("|")[1] === "binds.lua") === (s.group === "general"))
        delegate: Rectangle {
            id: row
            required property var modelData
            width: ListView.view.width
            height: 38; radius: 8
            color: Theme.card
            Text {
                anchors { left: parent.left; leftMargin: 12; right: box.left; rightMargin: 10; verticalCenter: parent.verticalCenter }
                text: row.modelData.label
                elide: Text.ElideRight
                color: Theme.text; font.pixelSize: 12
            }
            Rectangle {
                id: box
                anchors { right: parent.right; rightMargin: 6; verticalCenter: parent.verticalCenter }
                width: 220; height: 28; radius: 6
                color: Theme.bg
                border.color: input.activeFocus ? Theme.accent : Theme.line
                TextInput {
                    id: input
                    anchors { fill: parent; margins: 6 }
                    text: row.modelData.value
                    color: Theme.text; font.pixelSize: 12
                    clip: true
                    selectByMouse: true
                    onAccepted: s.call(["set", row.modelData.key, text])
                }
            }
        }
    }
    Text {
        anchors.bottom: parent.bottom
        text: s.message || "Edit a value, then press Enter to apply."
        color: Theme.dim; font.pixelSize: 11
    }
}
