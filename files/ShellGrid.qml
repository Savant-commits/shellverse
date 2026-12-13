import QtQuick
import Quickshell
Item {
    id: g
    property var model: []
    property string switching: ""
    property int sel: 0
    signal pick(string sid)
    function key(k) {
        var n = model.length
        if (!n) return false
        if (k === Qt.Key_Left) sel = (sel + n - 1) % n
        else if (k === Qt.Key_Right) sel = (sel + 1) % n
        else if (k === Qt.Key_Up) sel = Math.max(0, sel - 3)
        else if (k === Qt.Key_Down) sel = Math.min(n - 1, sel + 3)
        else if (k === Qt.Key_Return || k === Qt.Key_Enter) pick(model[sel].id)
        else return false
        return true
    }
    Grid {
        id: grid
        width: parent.width
        columns: 3
        spacing: 12
        Repeater {
            model: g.model
            delegate: Rectangle {
                id: tile
                required property var modelData
                required property int index
                width: (grid.width - 24) / 3
                height: 150
                radius: 14
                color: g.sel === index ? Theme.hover : Theme.card
                border.width: g.sel === index ? 2 : 1
                border.color: g.sel === index ? Theme.accent : Theme.line
                Column {
                    anchors.centerIn: parent
                    spacing: 8
                    Item {
                        width: 64; height: 64
                        anchors.horizontalCenter: parent.horizontalCenter
                        Image {
                            id: img
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectFit
                            source: "file://" + Quickshell.env("HOME") + "/.config/shellverse/icons/" + tile.modelData.id + ".png"
                        }
                        Text {
                            visible: img.status !== Image.Ready
                            anchors.centerIn: parent
                            text: tile.modelData.name.charAt(0)
                            color: Theme.accent
                            font.pixelSize: 40; font.bold: true
                        }
                    }
                    Text { anchors.horizontalCenter: parent.horizontalCenter; text: tile.modelData.name; color: Theme.text; font.pixelSize: 14 }
                    Text {
                        anchors.horizontalCenter: parent.horizontalCenter
                        text: g.switching === tile.modelData.id ? "Switching…" : tile.modelData.running ? "● Running" : "Ready"
                        color: tile.modelData.running ? "lightgreen" : Theme.dim
                        font.pixelSize: 11
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    hoverEnabled: true
                    onEntered: g.sel = tile.index
                    onClicked: g.pick(tile.modelData.id)
                }
            }
        }
    }
    Text {
        anchors { top: grid.bottom; topMargin: 14 }
        text: "Arrows move   Enter switch   1–6 quick switch   Tab next page   Esc close"
        color: Theme.dim; font.pixelSize: 11
    }
    Text {
        anchors { top: grid.bottom; topMargin: 14; right: parent.right }
        text: "Remove shell"; color: Theme.accent; font.pixelSize: 12
        MouseArea { anchors.fill: parent; onClicked: g.pick("stop") }
    }
}
