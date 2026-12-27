@echo off
rem Double-click on Windows: builds dist\Mauskat\Mauskat.exe. Needs Python 3.10+.
cd /d "%~dp0.."
py -m venv .venv || exit /b 1
.venv\Scripts\pip install -r requirements.txt pyinstaller pillow || exit /b 1
.venv\Scripts\pyinstaller --noconfirm packaging\mauskat.spec || exit /b 1
start dist\Mauskat
