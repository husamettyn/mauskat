#!/bin/bash
# macOS'ta çalıştır: dist/Pounceling.app üretir. Python 3.10+ kurulu olmalı.
set -e
cd "$(dirname "$0")/.."
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt pyinstaller pillow
.venv/bin/pyinstaller --noconfirm packaging/pounceling.spec
open dist
