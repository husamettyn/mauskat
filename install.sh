#!/bin/bash
# Linux install: adds Mauskat to the app menu. No root needed. To remove it: ./install.sh uninstall
# KDE Plasma on Wayland, to let the cat notice the mouse wheel and touchpad scrolling: ./install.sh wheel
set -e
D="$(dirname "$(readlink -f "$0")")"
S="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$S/applications/mauskat.desktop"; ICON="$S/icons/hicolor/256x256/apps/mauskat.png"
if [ "$1" = uninstall ]; then
    "$D/mauskat.sh" --restore-cursor || true
    rm -f "$APP" "$ICON" "$S/icons/hicolor/128x128/apps/mauskat.png" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/mauskat.desktop"
    command -v gnome-extensions >/dev/null && gnome-extensions disable mauskat@husamettyn.github.io 2>/dev/null || true
    echo "Menu entry removed. Can be deleted by hand: $S/icons/mauskat-dot-*, $S/kwin/effects/mauskat, $S/gnome-shell/extensions/mauskat@husamettyn.github.io, $S/mauskat, $D"
    exit 0
fi
if [ "$1" = wheel ]; then
    echo "Allows reading mice and touchpads (not keyboards), so that the cat sees scrolling on KDE. This needs your password once."
    sudo install -m 644 "$D/packaging/70-mauskat-wheel.rules" /etc/udev/rules.d/70-mauskat-wheel.rules
    sudo udevadm control --reload
    sudo udevadm trigger --subsystem-match=input --action=change
    echo "Done. Start Mauskat again. To undo it: sudo rm /etc/udev/rules.d/70-mauskat-wheel.rules"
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
    echo "Installing PySide6 into a folder of its own for Mauskat..."
    /usr/bin/python3 -m venv "$S/mauskat/venv"
    "$S/mauskat/venv/bin/pip" install -q -r "$D/requirements.txt"
fi
if [ -n "$kde_wayland" ]; then
    ls -d /usr/lib*/qt6/qml/org/kde/layershell /usr/lib/*/qt6/qml/org/kde/layershell 2>/dev/null | grep -q . \
        || { echo "Missing: layer-shell-qt"; exit 1; }
    mkdir -p "$S/kwin/effects/mauskat"
    cp -r "$D/kwin/effect/." "$S/kwin/effects/mauskat/"
fi
mkdir -p "$(dirname "$APP")" "$(dirname "$ICON")"
cp "$D/mauskat/icons/app-256.png" "$ICON"
cat > "$APP" <<EOF
[Desktop Entry]
Type=Application
Name=Mauskat
Comment=A cat that hunts your cursor
Exec="$D/mauskat.sh"
Icon=mauskat
Categories=Utility;Amusement;
EOF
echo "Installed. Open Mauskat from the menu. On KDE and GNOME, log out and back in once after the first install."
