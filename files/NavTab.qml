import QtQuick
import Quickshell
Rectangle {
    id: tab
    property string label: ""
    property bool current: false
    signal clicked()
    width: 130; height: 40; radius: 10
    color: current ? Theme.accent : area.containsMouse ? Theme.hover : Theme.card
    border.color: Theme.line
    Row {
        anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
        spacing: 10
        Item {
            width: 20; height: 20
            Image {
                id: img
                anchors.fill: parent
                fillMode: Image.PreserveAspectFit
                source: "file://" + Quickshell.env("HOME") + "/.config/shellverse/icons/nav-" + tab.label.toLowerCase() + ".png"
            }
            Text {
                visible: img.status !== Image.Ready
                anchors.centerIn: parent
                text: ({ Shells: "grid_view", Updates: "sync", Binds: "keyboard", Appearance: "palette" })[tab.label] || ""
                font.family: "Material Symbols Rounded"
                font.pixelSize: 20
                color: Theme.text
            }
        }
        Text { text: tab.label; color: Theme.text; font.pixelSize: 12; anchors.verticalCenter: parent.verticalCenter }
    }
    MouseArea { id: area; anchors.fill: parent; hoverEnabled: true; onClicked: tab.clicked() }
}
