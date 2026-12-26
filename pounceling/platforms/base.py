"""Arka uçların ortak yüzü."""
import os

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtGui import QCursor
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from . import dirs


class Base(QObject):
    moved = Signal(int, int)
    buttons = Signal(int)            # 1 sol, 2 sağ, 4 orta
    show_requested = Signal()

    qpa = None                       # zorunlu Qt platform eklentisi
    overlay = "overlay.qml"
    can_hide = True                  # sistem imlecini gizleyebilir mi
    warn = ""                        # ayar penceresinde gösterilecek uyarı

    def __init__(self):
        super().__init__()
        self.server = None

    # -- tek kopya --------------------------------------------------------
    def claim(self):
        name = "pounceling-" + "".join(c for c in os.path.basename(os.path.expanduser("~")) if c.isalnum())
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

    # -- girdi ------------------------------------------------------------
    def start(self):
        """Eksiksiz çalışıyorsa True; False ise `warn` nedenini söyler."""
        return True

    def stop(self):
        pass

    # -- pencere ----------------------------------------------------------
    def geometry(self, screen):
        return screen.geometry()

    def prepare(self, window):
        """Katman penceresi gösterildikten sonra çağrılır."""

    # -- imleç ------------------------------------------------------------
    def hide_cursor(self):
        return False

    def restore_cursor(self):
        return True

    # -- oturum açılışı -----------------------------------------------------
    def autostart(self):
        return False

    def set_autostart(self, on):
        pass


class Polling(Base):
    """İmleci ve düğmeleri kendisi sorabilen platformlar."""

    def __init__(self):
        super().__init__()
        self.was_pos, self.was_buttons = None, 0
        self.clock = QTimer(self, interval=8, timerType=Qt.PreciseTimer)
        self.clock.timeout.connect(self.poll)

    def start(self):
        self.poll()
        self.clock.start()
        return True

    def stop(self):
        self.clock.stop()

    def read_buttons(self):
        return 0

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


class LinuxAutostart:
    """freedesktop.org açılış girdisi."""

    @staticmethod
    def _path():
        return os.path.join(dirs.config_home(), "autostart", "pounceling.desktop")

    def autostart(self):
        return os.path.exists(self._path())

    def set_autostart(self, on):
        p = self._path()
        if on:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            cmd = " ".join(f'"{c}"' for c in dirs.command())
            with open(p, "w", encoding="utf-8") as f:
                f.write(f"[Desktop Entry]\nType=Application\nName=Pounceling\nExec={cmd} --quiet\nIcon=pounceling\n")
        elif os.path.exists(p):
            os.remove(p)
