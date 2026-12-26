#!/bin/bash
# Try the system PySide6 first: the KDE overlay (layer-shell) is built against the distro's Qt.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PY=/usr/bin/python3
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/pounceling/venv/bin/python"
"$PY" -c 'import PySide6.QtQuickWidgets, PySide6.QtMultimedia' 2>/dev/null || PY="$VENV"
[ -x "$PY" ] || { echo "PySide6 not found, run ./install.sh first" >&2; exit 1; }
exec "$PY" pounceling_main.py "$@"
