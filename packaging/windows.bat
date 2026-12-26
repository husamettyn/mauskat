@echo off
rem Windows'ta cift tikla: dist\Pounceling\Pounceling.exe uretir. Python 3.10+ kurulu olmali.
cd /d "%~dp0.."
py -m venv .venv || exit /b 1
.venv\Scripts\pip install -r requirements.txt pyinstaller pillow || exit /b 1
.venv\Scripts\pyinstaller --noconfirm packaging\pounceling.spec || exit /b 1
start dist\Pounceling
