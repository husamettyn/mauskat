"""DBus service that the KWin and GNOME extensions talk to."""
from PySide6.QtCore import ClassInfo, Slot
from PySide6.QtDBus import QDBusConnection, QDBusInterface, QDBusMessage

from .base import Base, LinuxAutostart

SERVICE, PATH = "io.github.husamettyn.Mauskat", "/Mauskat"


@ClassInfo({"D-Bus Interface": SERVICE})
class DBusBackend(LinuxAutostart, Base):
    def __init__(self):
        super().__init__()
        self.bus = QDBusConnection.sessionBus()
        self.areas = []              # usable part of every screen: x, y, width, height
        self.alive = False           # has the first event from the extension arrived

    def claim(self):
        if not self.bus.registerService(SERVICE):
            QDBusInterface(SERVICE, PATH, SERVICE, self.bus).call("Show")
            return False
        return self.bus.registerObject(PATH, self, QDBusConnection.RegisterOption.ExportAllSlots)

    def scale(self, x, y):
        return x, y

    def area(self, x, y):
        best, out = None, None
        for ax, ay, w, h in self.areas:
            left, top = self.scale(ax, ay)
            right, floor = self.scale(ax + w, ay + h)
            d = max(left - x, x - right, 0) + max(top - y, y - floor, 0)
            if best is None or d < best:
                best, out = d, (left, top, right, floor)
        return out or super().area(x, y)

    @Slot(str)
    def Event(self, s):
        k, *v = s.split(",")
        try:
            v = [int(n) for n in v if n]
            if k == "p":
                self.alive = True
                self.moved.emit(*self.scale(v[0], v[1]))
            elif k == "b":
                self.buttons.emit(v[0])
            elif k == "h":
                self.home_requested.emit()
            elif k == "w":
                self.wheel()
            elif k == "a":
                self.areas = [v[i:i + 4] for i in range(0, len(v) - 3, 4)]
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
