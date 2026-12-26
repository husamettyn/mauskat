#!/bin/bash
# Linux kurulumu: Patimleç'i uygulama menüsüne ekler. Root gerekmez. Kaldırmak için: ./install.sh kaldir
set -e
D="$(dirname "$(readlink -f "$0")")"
S="${XDG_DATA_HOME:-$HOME/.local/share}"
APP="$S/applications/patimlec.desktop"; ICON="$S/icons/hicolor/256x256/apps/patimlec.png"
if [ "$1" = kaldir ]; then
    "$D/patimlec.sh" --imlec-geri || true
    rm -f "$APP" "$ICON" "$S/icons/hicolor/128x128/apps/patimlec.png" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/patimlec.desktop"
    command -v gnome-extensions >/dev/null && gnome-extensions disable patimlec@patimlec.tr 2>/dev/null || true
    echo "Menü girdisi kaldırıldı. Elle silinebilir: $S/kwin/effects/patimlec, $S/gnome-shell/extensions/patimlec@patimlec.tr, $S/patimlec, $D"
    exit 0
fi
kde_wayland=
[ -n "$WAYLAND_DISPLAY" ] && case "$XDG_CURRENT_DESKTOP" in *KDE*) kde_wayland=1;; esac
if ! /usr/bin/python3 -c 'import PySide6.QtQuickWidgets, PySide6.QtMultimedia' 2>/dev/null; then
    if [ -n "$kde_wayland" ]; then
        echo "KDE Wayland için dağıtımın kendi PySide6 paketi gerekir."
        echo "  Fedora:  sudo dnf install python3-pyside6 layer-shell-qt"
        echo "  Arch:    sudo pacman -S pyside6 layer-shell-qt"
        exit 1
    fi
    echo "PySide6, Patimleç'e özel bir klasöre kuruluyor..."
    /usr/bin/python3 -m venv "$S/patimlec/venv"
    "$S/patimlec/venv/bin/pip" install -q -r "$D/requirements.txt"
fi
if [ -n "$kde_wayland" ]; then
    ls -d /usr/lib*/qt6/qml/org/kde/layershell /usr/lib/*/qt6/qml/org/kde/layershell 2>/dev/null | grep -q . \
        || { echo "Eksik: layer-shell-qt"; exit 1; }
    mkdir -p "$S/kwin/effects/patimlec"
    cp -r "$D/kwin/effect/." "$S/kwin/effects/patimlec/"
fi
mkdir -p "$(dirname "$APP")" "$(dirname "$ICON")"
cp "$D/patimlec/ikon/zerdali.png" "$ICON"
cat > "$APP" <<EOF
[Desktop Entry]
Type=Application
Name=Patimleç
Comment=İmlecini takip eden kedi
Exec="$D/patimlec.sh"
Icon=patimlec
Categories=Utility;Amusement;
EOF
echo "Kuruldu. Menüden Patimleç'i aç. İlk kurulumda KDE ve GNOME'da oturumu bir kez kapatıp açman gerekir."
