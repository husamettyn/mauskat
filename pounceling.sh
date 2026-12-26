#!/bin/bash
# Önce sistemin PySide6'sı denenir: KDE katmanı (layer-shell) dağıtımın Qt'siyle derlenmiştir.
cd "$(dirname "$(readlink -f "$0")")" || exit 1
PY=/usr/bin/python3
VENV="${XDG_DATA_HOME:-$HOME/.local/share}/pounceling/venv/bin/python"
"$PY" -c 'import PySide6.QtQuickWidgets, PySide6.QtMultimedia' 2>/dev/null || PY="$VENV"
[ -x "$PY" ] || { echo "PySide6 bulunamadı, önce ./install.sh çalıştır" >&2; exit 1; }
exec "$PY" pounceling_main.py "$@"
