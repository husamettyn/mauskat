"""GNOME, Wayland: konumu ve düğmeleri küçük bir Shell eklentisi iletir, katman XWayland üzerinden çizilir."""
import json
import os
import shutil
import subprocess

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication

from ..i18n import tr
from .dbus import DBusBackend
from .dirs import ROOT

UUID = "pounceling@husamettyn.github.io"


class Gnome(DBusBackend):
    qpa = "xcb"
    can_hide = False
    stage = None

    def scale(self, x, y):
        """Shell'in mantıksal koordinatlarını XWayland'in koordinatlarına çevirir."""
        g = QGuiApplication.primaryScreen().virtualGeometry()
        if self.stage and self.stage[0] and self.stage[1]:
            return round(x * g.width() / self.stage[0]), round(y * g.height() / self.stage[1])
        return x, y

    def start(self):
        data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        dst, src = os.path.join(data, "gnome-shell", "extensions", UUID), os.path.join(ROOT, "gnome")
        fresh = not os.path.exists(os.path.join(dst, "metadata.json"))
        shutil.copytree(src, dst, dirs_exist_ok=True)
        try:
            subprocess.run(["gnome-extensions", "enable", UUID], capture_output=True, timeout=10)
        except (OSError, subprocess.SubprocessError):
            pass
        if fresh:                    # Wayland'de Shell yeni eklentiyi ancak oturum açılışında görür
            self._enable_later()
            self.warn = tr("GNOME extension installed. Log out and back in once so the cat can follow the cursor.")
            return False
        QTimer.singleShot(1500, self._check)
        return True

    @staticmethod
    def _enable_later():
        """Shell henüz tanımasa da eklentiyi etkinler listesine yazar."""
        key = ["org.gnome.shell", "enabled-extensions"]
        try:
            now = subprocess.run(["gsettings", "get", *key], capture_output=True, text=True, timeout=10).stdout.strip()
            items = [] if now.startswith("@as") or not now else json.loads(now.replace("'", '"'))
            if UUID not in items:
                subprocess.run(["gsettings", "set", *key, json.dumps(items + [UUID]).replace('"', "'")], timeout=10)
        except (OSError, ValueError, subprocess.SubprocessError):
            pass

    def _check(self):
        if not self.alive:
            print("pounceling: GNOME eklentisinden ses yok; oturumu kapatıp aç ya da "
                  f"'gnome-extensions enable {UUID}' dene")
