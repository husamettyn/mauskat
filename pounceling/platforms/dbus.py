"""DBus service that the KWin and GNOME extensions talk to."""
from PySide6.QtCore import ClassInfo, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

from .base import Base, LinuxAutostart

SERVICE, PATH = "io.github.husamettyn.Pounceling", "/Pounceling"


@ClassInfo({"D-Bus Interface": SERVICE})
class DBusBackend(LinuxAutostart, Base):
    def __init__(self):
        super().__init__()
        self.bus = QDBusConnection.sessionBus()
        self.alive = False           # has the first event from the extension arrived

    def claim(self):
        if not self.bus.registerService(SERVICE):
            QDBusInterface(SERVICE, PATH, SERVICE, self.bus).call("Show")
            return False
        return self.bus.registerObject(PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)

    def scale(self, x, y):
        return x, y

    @Slot(str)
    def Event(self, s):
        k, *v = s.split(",")
        try:
            v = [int(n) for n in v]
            if k == "p":
                self.alive = True
                self.moved.emit(*self.scale(v[0], v[1]))
            elif k == "b":
                self.buttons.emit(v[0])
            elif k == "s":
                self.stage = (v[0], v[1])
        except (ValueError, IndexError):
            pass

    @Slot()
    def Show(self):
        self.show_requested.emit()

    def busy(self):
        """True while the screen is locked or the screen saver runs. Never waits: answers from the last reply."""
        ask = getattr(self, "_saver", None)
        if ask is not None and ask.isFinished():
            r = ask.reply()
            self._locked = r.type() == QDBusMessage.MessageType.ReplyMessage and bool(r.arguments() and r.arguments()[0])
        if ask is None or ask.isFinished():
            self._saver = self.bus.asyncCall(QDBusMessage.createMethodCall(
                "org.freedesktop.ScreenSaver", "/ScreenSaver", "org.freedesktop.ScreenSaver", "GetActive"), 1000)
        return getattr(self, "_locked", False)
