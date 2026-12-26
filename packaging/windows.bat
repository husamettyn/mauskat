@echo off
rem Double-click on Windows: builds dist\Pounceling\Pounceling.exe. Needs Python 3.10+.
cd /d "%~dp0.."
py -m venv .venv || exit /b 1
.venv\Scripts\pip install -r requirements.txt pyinstaller pillow || exit /b 1
.venv\Scripts\pyinstaller --noconfirm packaging\pounceling.spec || exit /b 1
start dist\Pounceling
