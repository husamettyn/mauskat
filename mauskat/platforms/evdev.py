"""Optional wheel source for KDE Wayland: mouse wheels read straight from /dev/input.

KWin does not show scrolling to scripts or effects, so this is the only way there that leaves the scrolling alone.
It works only when the user may read the input devices (member of the group `input`); otherwise it does nothing.
Devices are opened read-only and never grabbed, so every scroll still reaches the window under the cursor.
Only devices with a wheel are opened, and of their events only wheel turns are looked at."""
import errno
import fcntl
import glob
import os
import struct

from PySide6.QtCore import QObject, QSocketNotifier, QTimer

PATTERN = "/dev/input/event*"
EV_REL = 2
WHEELS = (6, 8, 11, 12)              # REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES
EVENT = struct.Struct("llHHi")       # struct input_event: time, type, code, value


def has_wheel(fd):
    bits = bytearray(4)
    fcntl.ioctl(fd, (2 << 30) | (len(bits) << 16) | (ord("E") << 8) | (0x20 + EV_REL), bits)   # EVIOCGBIT(EV_REL)
    return any(bits[c >> 3] >> (c & 7) & 1 for c in WHEELS)


class Wheels(QObject):
    def __init__(self, turned, parent=None):
        super().__init__(parent)
        self.turned = turned
        self.open, self.skip = {}, set()          # path -> (fd, notifier); paths without a wheel
        self.scan_timer = QTimer(self)            # mice plugged in later
        self.scan_timer.setInterval(5000)
        self.scan_timer.timeout.connect(self.scan)

    def start(self):
        """True if any input device is readable at all; only then it keeps looking for new mice."""
        if not any(os.access(p, os.R_OK) for p in glob.glob(PATTERN)):
            return False
        self.scan()
        self.scan_timer.start()
        return True

    def scan(self):
        for path in glob.glob(PATTERN):
            if path in self.open or path in self.skip or not os.access(path, os.R_OK):
                continue
            try:
                fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
            except OSError:
                continue
            try:
                wheel = has_wheel(fd)
            except OSError:
                wheel = False
            if not wheel:
                os.close(fd)
                self.skip.add(path)
                continue
            n = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
            n.activated.connect(lambda *_a, path=path: self.read(path))
            self.open[path] = (fd, n)

    def read(self, path):
        fd, n = self.open[path]
        try:
            data = os.read(fd, EVENT.size * 64)
        except BlockingIOError:
            return
        except OSError as e:                      # unplugged
            if e.errno in (errno.ENODEV, errno.EIO, errno.EBADF):
                self.close(path)
            return
        if not data:
            self.close(path)
            return
        for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _s, _u, kind, code, value = EVENT.unpack_from(data, i)
            if kind == EV_REL and code in WHEELS and value:
                self.turned()
                return

    def close(self, path):
        fd, n = self.open.pop(path)
        n.setEnabled(False)
        n.deleteLater()
        os.close(fd)

    def stop(self):
        self.scan_timer.stop()
        for path in list(self.open):
            self.close(path)
