#!/bin/bash
# Linux install: adds Pounceling to the app menu. No root needed. To remove it: ./install.sh uninstall
set -e
D="$(dirname "$(readlink -f "$0")")"
S="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$S/applications/pounceling.desktop"; ICON="$S/icons/hicolor/256x256/apps/pounceling.png"
if [ "$1" = uninstall ]; then
    "$D/pounceling.sh" --restore-cursor || true
    rm -f "$APP" "$ICON" "$S/icons/hicolor/128x128/apps/pounceling.png" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/pounceling.desktop"
    command -v gnome-extensions >/dev/null && gnome-extensions disable pounceling@husamettyn.github.io 2>/dev/null || true
    echo "Menu entry removed. Can be deleted by hand: $S/kwin/effects/pounceling, $S/gnome-shell/extensions/pounceling@husamettyn.github.io, $S/pounceling, $D"
    exit 0
fi
kde_wayland=
[ -n "$WAYLAND_DISPLAY" ] && case "$XDG_CURRENT_DESKTOP" in *KDE*) kde_wayland=1;; esac
if ! /usr/bin/python3 -c 'import PySide6.QtQuickWidgets, PySide6.QtMultimedia' 2>/dev/null; then
    if [ -n "$kde_wayland" ]; then
        echo "KDE Wayland needs the distribution's own PySide6 package."
        echo "  Fedora:  sudo dnf install python3-pyside6 layer-shell-qt"
        echo "  Arch:    sudo pacman -S pyside6 layer-shell-qt"
        exit 1
    fi
    echo "Installing PySide6 into a folder of its own for Pounceling..."
    /usr/bin/python3 -m venv "$S/pounceling/venv"
    "$S/pounceling/venv/bin/pip" install -q -r "$D/requirements.txt"
fi
if [ -n "$kde_wayland" ]; then
    ls -d /usr/lib*/qt6/qml/org/kde/layershell /usr/lib/*/qt6/qml/org/kde/layershell 2>/dev/null | grep -q . \
        || { echo "Missing: layer-shell-qt"; exit 1; }
    mkdir -p "$S/kwin/effects/pounceling"
    cp -r "$D/kwin/effect/." "$S/kwin/effects/pounceling/"
fi
mkdir -p "$(dirname "$APP")" "$(dirname "$ICON")"
cp "$D/pounceling/icons/apricot.png" "$ICON"
cat > "$APP" <<EOF
[Desktop Entry]
Type=Application
Name=Pounceling
Comment=A cat that follows your cursor
Exec="$D/pounceling.sh"
Icon=pounceling
Categories=Utility;Amusement;
EOF
echo "Installed. Open Pounceling from the menu. On KDE and GNOME, log out and back in once after the first install."
