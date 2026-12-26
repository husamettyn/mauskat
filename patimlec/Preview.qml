import QtQuick

Item {
    property bool dark: true
    Rectangle {
        anchors.fill: parent
        radius: 16
        color: parent.dark ? "#1d3b3b" : "#cfe6df"
        Behavior on color { ColorAnimation { duration: 180 } }
    }
    Rectangle {
        anchors { left: parent.left; right: parent.right; bottom: parent.bottom }
        height: parent.height * 0.26
        topLeftRadius: 0
        topRightRadius: 0
        radius: 16
        color: parent.dark ? "#24494a" : "#b9d9cf"
        Behavior on color { ColorAnimation { duration: 180 } }
    }
    CatView {}
}
