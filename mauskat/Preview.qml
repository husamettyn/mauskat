import QtQuick

Item {
    id: stage
    property bool dark: true
    property bool desk: false          // the home section: a small desktop with a taskbar
    readonly property int quick: 220
    Rectangle {
        id: wall
        z: -9
        anchors.fill: parent
        radius: 14
        color: stage.dark ? "#1d3b3b" : "#cfe6df"
        Behavior on color { ColorAnimation { duration: stage.quick } }
    }
    Rectangle {
        z: -8
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: parent.height * 0.3
        bottomLeftRadius: 14
        bottomRightRadius: 14
        opacity: stage.desk ? 0 : 1
        color: stage.dark ? "#24494a" : "#b9d9cf"
        Behavior on opacity { NumberAnimation { duration: stage.quick } }
        Behavior on color { ColorAnimation { duration: stage.quick } }
    }
    Rectangle {
        id: bar
        z: -7
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: 34
        bottomLeftRadius: 14
        bottomRightRadius: 14
        opacity: stage.desk ? 1 : 0
        color: stage.dark ? "#0e1716" : "#f4f8f5"
        Behavior on opacity { NumberAnimation { duration: stage.quick } }
        Row {
            anchors { left: parent.left; leftMargin: 14; verticalCenter: parent.verticalCenter }
            spacing: 10
            Repeater {
                model: ["#2f9c95", "#f2a65a", "#d86f6f", "#7f9bd8"]
                Rectangle { required property string modelData; width: 16; height: 16; radius: 5; color: modelData; opacity: 0.85 }
            }
        }
        Text {
            anchors { right: parent.right; rightMargin: 16; verticalCenter: parent.verticalCenter }
            text: "09:41"
            font.pixelSize: 12
            color: stage.dark ? "#9aaba6" : "#5d6e68"
        }
    }
    property color paper: "transparent"      // plain background while a portrait is taken
    Rectangle { z: -6; anchors.fill: parent; color: stage.paper; visible: stage.paper.a > 0 }
    CatView {}
}
