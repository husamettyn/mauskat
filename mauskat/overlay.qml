import QtQuick

// Transparent, click-through, always-on-top overlay for Windows, macOS and X11.
Window {
    visible: false
    color: "transparent"
    flags: Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint | Qt.WindowTransparentForInput
           | Qt.WindowDoesNotAcceptFocus | Qt.NoDropShadowWindowHint
           | (Qt.platform.pluginName === "xcb" ? Qt.BypassWindowManagerHint : Qt.Tool)
    CatView {}
}
