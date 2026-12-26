#!/bin/bash
# Run on macOS: builds dist/Pounceling.app. Needs Python 3.10+.
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pyinstaller pillow
.venv/bin/pyinstaller --noconfirm packaging/pounceling.spec
open dist
