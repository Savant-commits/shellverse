import QtQuick
import Quickshell
Item {
    id: g
    property var model: []
    property string switching: ""
    property int sel: 0
    property string armed: ""           // shell id waiting for a second "uninstall"
    property string notice: ""
    readonly property var tiles: model.concat([{ id: "", name: "Add shell", add: true }])
    signal pick(string sid)
    signal addRequested()
    signal iconRequested(string sid, string path)
    signal removeRequested(string sid)
    onSelChanged: armed = ""
    onTilesChanged: sel = Math.max(0, Math.min(sel, tiles.length - 1))

    function activate(i) {
        if (tiles[i].add) addRequested()
        else pick(tiles[i].id)
    }
    function uninstall(i) {
        var t = tiles[i]
        if (!t || !t.custom) return
        sel = i
        if (armed === t.id) { armed = ""; removeRequested(t.id) }
        else armed = t.id
    }
    function reveal() {
        var y = Math.floor(sel / 3) * 162
        if (y < view.contentY) view.contentY = y
        else if (y + 150 > view.contentY + view.height) view.contentY = y + 150 - view.height
    }
    function key(k) {
        var n = tiles.length
        if (k === Qt.Key_Left) sel = (sel + n - 1) % n
        else if (k === Qt.Key_Right) sel = (sel + 1) % n
        else if (k === Qt.Key_Up) sel = Math.max(0, sel - 3)
        else if (k === Qt.Key_Down) sel = Math.min(n - 1, sel + 3)
        else if (k === Qt.Key_Return || k === Qt.Key_Enter) activate(sel)
        else if (k === Qt.Key_A) addRequested()
        else if (k === Qt.Key_I && tiles[sel].custom) iconRequested(tiles[sel].id, tiles[sel].icon)
        else if (k === Qt.Key_Delete && tiles[sel].custom) uninstall(sel)
        else return false
        reveal()
        return true
    }
    Flickable {
        id: view
        anchors { fill: parent; bottomMargin: 46 }
        contentHeight: grid.implicitHeight
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        Grid {
            id: grid
            width: view.width
            columns: 3
            spacing: 12
            Repeater {
                model: g.tiles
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
                    Text {
                        visible: !tile.modelData.add && tile.index < 9
                        anchors { top: parent.top; left: parent.left; margins: 10 }
                        text: tile.index + 1
                        color: Theme.dim; font.pixelSize: 11
                    }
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
                                source: tile.modelData.add ? ""
                                        : tile.modelData.icon ? "file://" + tile.modelData.icon
                                        : "file://" + Quickshell.env("HOME") + "/.config/shellverse/icons/" + tile.modelData.id + ".png"
                            }
                            Text {
                                visible: img.status !== Image.Ready
                                anchors.centerIn: parent
                                text: tile.modelData.add ? "+" : tile.modelData.name.charAt(0).toUpperCase()
                                color: Theme.accent
                                font.pixelSize: 40; font.bold: true
                            }
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            width: Math.min(implicitWidth, tile.width - 20)
                            elide: Text.ElideRight
                            text: tile.modelData.name; color: Theme.text; font.pixelSize: 14
                        }
                        Text {
                            anchors.horizontalCenter: parent.horizontalCenter
                            text: tile.modelData.add ? "From a git link"
                                  : g.switching === tile.modelData.id ? "Switching…" : tile.modelData.running ? "● Running" : "Ready"
                            color: tile.modelData.running ? "lightgreen" : Theme.dim
                            font.pixelSize: 11
                        }
                    }
                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        onEntered: g.sel = tile.index
                        onClicked: g.activate(tile.index)
                    }
                    Row {
                        visible: !!tile.modelData.custom && g.sel === tile.index
                        anchors { top: parent.top; right: parent.right; margins: 10 }
                        spacing: 12
                        Text {
                            text: "Icon"; color: Theme.dim; font.pixelSize: 11
                            MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: g.iconRequested(tile.modelData.id, tile.modelData.icon) }
                        }
                        Text {
                            text: g.armed === tile.modelData.id ? "Confirm uninstall" : "Uninstall"
                            color: "#ff8a8a"; font.pixelSize: 11
                            MouseArea { anchors.fill: parent; anchors.margins: -6; onClicked: g.uninstall(tile.index) }
                        }
                    }
                }
            }
        }
    }
    Text {
        anchors { bottom: parent.bottom; bottomMargin: 20 }
        text: g.armed !== "" ? "Press Delete again to uninstall. Its folder and any edits inside it are deleted."
              : g.notice !== "" ? g.notice
              : "Arrows  Enter  1–9 switch  Tab  R remove shell  A add  I icon  Del uninstall  Esc"
        color: g.armed !== "" || g.notice !== "" ? "#ff8a8a" : Theme.dim; font.pixelSize: 11
    }
    Text {
        anchors { bottom: parent.bottom; bottomMargin: 20; right: parent.right }
        text: "Remove shell"; color: Theme.accent; font.pixelSize: 12
        MouseArea { anchors.fill: parent; onClicked: g.pick("stop") }
    }
}
