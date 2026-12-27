"""Common interface of the backends."""
import os
import time

from PySide6.QtCore import QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QCursor, QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from . import dirs


class Base(QObject):
    moved = Signal(int, int)
    buttons = Signal(int)            # 1 left, 2 right, 4 middle
    show_requested = Signal()
    home_requested = Signal()        # the global shortcut was pressed
    waiting = Signal(bool)           # the system shows its busy cursor (only where that can be asked)
    scrolled = Signal()              # the wheel or the touchpad scrolled, any direction; at most ~10 per second
    shortcut = "Ctrl+Alt+H"

    qpa = None                       # required Qt platform plugin
    overlay = "overlay.qml"
    can_pointer = True               # can it put the dot cursor in place of the system cursor
    warn = ""                        # warning shown in the settings window

    def __init__(self):
        super().__init__()
        self.server = None
        self.wheel_at = -1.0

    def wheel(self):
        """Called for every scroll event; passes on at most one per 0.1 s so a touchpad cannot flood the app."""
        now = time.monotonic()
        if now - self.wheel_at >= .1:
            self.wheel_at = now
            self.scrolled.emit()

    # -- single instance --------------------------------------------------
    def claim(self):
        name = "mauskat-" + "".join(c for c in os.path.basename(os.path.expanduser("~")) if c.isalnum())
        s = QLocalSocket()
        s.connectToServer(name)
        if s.waitForConnected(300):
            s.write(b"show")
            s.waitForBytesWritten(300)
            return False
        QLocalServer.removeServer(name)
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.server.newConnection.connect(self._visitor)
        self.server.listen(name)
        return True

    def _visitor(self):
        c = self.server.nextPendingConnection()
        c.disconnected.connect(c.deleteLater)
        self.show_requested.emit()

    # -- input ------------------------------------------------------------
    def start(self):
        """True if everything works; if False, `warn` says why."""
        return True

    def stop(self):
        pass

    # -- window -----------------------------------------------------------
    def geometry(self, screen):
        return screen.geometry()

    def area(self, x, y):
        """Usable part of the screen at (x, y) as left, top, right, bottom: the bottom is where the taskbar begins."""
        s = QGuiApplication.screenAt(QPoint(x, y)) or QGuiApplication.primaryScreen()
        g = s.availableGeometry()
        return g.x(), g.y(), g.x() + g.width(), g.y() + g.height()

    def prepare(self, window):
        """Called after the overlay window is shown."""

    # -- cursor -----------------------------------------------------------
    def use_dot(self):
        """Puts Mauskat's dot cursor in place of the system cursor. True on success."""
        return False

    def use_system(self, force=False):
        """Brings the user's own cursor back, also after an earlier run that crashed.
        force: also when another Mauskat still runs (the manual --restore-cursor)."""
        return True

    # -- start at login -----------------------------------------------------
    def autostart(self):
        return False

    def set_autostart(self, on):
        pass


class Polling(Base):
    """Platforms that can query the cursor and buttons themselves."""

    def __init__(self):
        super().__init__()
        self.was_pos, self.was_buttons, self.was_waiting, self.asked = None, 0, False, 0.0
        self.clock = QTimer(self, timerType=Qt.PreciseTimer)
        self.clock.setInterval(8)
        self.clock.timeout.connect(self.poll)

    def start(self):
        self.poll()
        self.clock.start()
        return True

    def stop(self):
        self.clock.stop()

    def read_buttons(self):
        return 0

    def read_waiting(self):
        return False

    def poll(self):
        p = QCursor.pos()
        p = (p.x(), p.y())
        if p != self.was_pos:
            self.was_pos = p
            self.moved.emit(*p)
        b = self.read_buttons()
        if b != self.was_buttons:
            self.was_buttons = b
            self.buttons.emit(b)
        now = time.monotonic()
        if now - self.asked > .25:
            self.asked, busy = now, self.read_waiting()
            if busy != self.was_waiting:
                self.was_waiting = busy
                self.waiting.emit(busy)


class ThemePointer:
    """Linux desktops: the dot cursor is an Xcursor theme the desktop itself draws, so it never lags."""
    stores = ()                      # where this desktop keeps its cursor theme, see cursor.STORES
    x11 = False                      # also swap the cursors running X clients already loaded (X11 sessions)
    guard = None

    def use_dot(self):
        from .. import cursor, pointer
        if self.guard and self.guard.poll() is None:
            return True
        theme = pointer.theme_name()
        try:
            folder = pointer.build_theme(cursor.ICONS(), theme)
        except OSError:
            return False
        self.guard = cursor.apply(theme, list(self.stores), self.x11, folder)
        return self.guard is not None

    def use_system(self, force=False):
        from .. import cursor
        ok = cursor.stop(self.guard)
        if force:
            ok = cursor.restore(force=True) and ok
        self.guard = None
        return ok


class LinuxAutostart:
    """freedesktop.org autostart entry."""

    @staticmethod
    def _path():
        return os.path.join(dirs.config_home(), "autostart", "mauskat.desktop")

    def autostart(self):
        return os.path.exists(self._path())

    def set_autostart(self, on):
        p = self._path()
        if on:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            cmd = " ".join(f'"{c}"' for c in dirs.command())
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"[Desktop Entry]\nType=Application\nName=Mauskat\nExec={cmd} --quiet\nIcon=mauskat\n")
        elif os.path.exists(p):
            os.remove(p)
