"""Ayar ve önbellek klasörleri, başlatma komutu."""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def config_home():
    if sys.platform == "win32":
        return os.environ.get("APPDATA") or os.path.expanduser("~")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Application Support")
    return os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")


def cache_dir():
    if sys.platform == "win32":
        return os.path.join(os.environ.get("LOCALAPPDATA") or config_home(), "pounceling", "cache")
    if sys.platform == "darwin":
        return os.path.expanduser("~/Library/Caches/pounceling")
    return os.path.join(os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache"), "pounceling")


def command():
    """Uygulamayı yeniden başlatan komut, liste olarak."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    if sys.platform.startswith("linux"):
        return [os.path.join(ROOT, "pounceling.sh")]
    exe = sys.executable
    if sys.platform == "win32":
        quiet = os.path.join(os.path.dirname(exe), "pythonw.exe")
        exe = quiet if os.path.exists(quiet) else exe
    return [exe, os.path.join(ROOT, "pounceling_main.py")]
