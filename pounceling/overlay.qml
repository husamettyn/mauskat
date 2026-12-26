import QtQuick

// Windows, macOS ve X11 için tıklamayı geçiren, saydam, en üstte duran katman.
Window {
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
           | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
           | (Qt.platform.pluginName === "xcb" ? Qt.BypassWindowManagerHint : Qt.Tool)
    CatView {}
}
