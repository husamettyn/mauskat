"""KDE Plasma 6, Wayland: layer-shell katmanı, konum için KWin betiği, düğmeler için KWin efekti."""
import os
import shutil

from PySide6.QtCore import Qt
from PySide6.QtDBus import QDBusInterface, QDBusMessage
from PySide6.QtWidgets import QWidget

from ..i18n import tr
from .. import cursor
from .dbus import DBusBackend
from .dirs import ROOT

SCRIPT = "pounceling-bridge"


class KDE(DBusBackend):
    qpa = "wayland"
    overlay = "overlay_kde.qml"

    def __init__(self):
        super().__init__()
        self.helper = self.guard = None

    def _call(self, path, iface, method, *args):
        r = QDBusInterface("org.kde.KWin", path, iface, self.bus).call(method, *args)
        if r.type() == QDBusMessage.MessageType.ErrorMessage:
            raise RuntimeError(f"KWin {method}: {r.errorMessage()}")
        a = r.arguments()
        return a[0] if a else None

    def start(self):
        data = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
        shutil.copytree(os.path.join(ROOT, "kwin", "effect"), os.path.join(data, "kwin", "effects", "pounceling"),
                        dirs_exist_ok=True)
        self.helper = QWidget(None, Qt.FramelessWindowHint | Qt.WindowTransparentForInput
                              | Qt.WindowDoesNotAcceptFocus)
        self.helper.setAttribute(Qt.WA_TranslucentBackground)
        self.helper.setAttribute(Qt.WA_ShowWithoutActivating)
        self.helper.setWindowTitle("pounceling-helper")
        self.helper.setFixedSize(1, 1)
        self.helper.show()
        s = "org.kde.kwin.Scripting"
        self._call("/Scripting", s, "unloadScript", SCRIPT)
        n = self._call("/Scripting", s, "loadScript", os.path.join(ROOT, "kwin", "bridge.js"), SCRIPT)
        self._call(f"/Scripting/Script{n}", "org.kde.kwin.Script", "run")
        e = "org.kde.kwin.Effects"
        self._call("/Effects", e, "unloadEffect", "pounceling")
        ok = bool(self._call("/Effects", e, "loadEffect", "pounceling"))
        if not ok:                   # KWin yeni kurulan efektleri ancak oturum açılışında tarar
            self.warn = tr("Log out and back in once so the cat can see your clicks.")
        return ok

    def stop(self):
        for path, iface, method, name in (("/Scripting", "org.kde.kwin.Scripting", "unloadScript", SCRIPT),
                                          ("/Effects", "org.kde.kwin.Effects", "unloadEffect", "pounceling")):
            try:
                self._call(path, iface, method, name)
            except RuntimeError:
                pass
        if self.helper:
            self.helper.close()

    def hide_cursor(self):
        self.guard = cursor.hide()
        return self.guard is not None

    def restore_cursor(self):
        ok = cursor.restore()
        if self.guard:
            self.guard.terminate()
            self.guard.wait(20)
            self.guard = None
        return ok
