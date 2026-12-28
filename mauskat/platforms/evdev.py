"""Optional scroll source for KDE Wayland: mouse wheels and touchpads read straight from /dev/input.

KWin does not show scrolling to scripts or effects, so this is the only way there that leaves the scrolling alone.
It works only when the user may read the input devices (member of the group `input`); otherwise it does nothing.
Devices are opened read-only and never grabbed, so every scroll still reaches the window under the cursor.
Only devices with a wheel and touchpads are opened. Of a wheel only its turns are looked at; of a touchpad only
whether two fingers move together (touch.py), never what is typed or where single fingers go."""
import errno
import fcntl
import glob
import os
import struct

from PySide6.QtCore import QObject, QSocketNotifier, QTimer

from .touch import (ABS_MT_POSITION_X, ABS_MT_POSITION_Y, ABS_X, ABS_Y, BTN_TOOL_FINGER, BTN_TOOL_PEN, EV_ABS,
                    EV_KEY, INPUT_PROP_DIRECT, TOOLS, EvdevPad, TwoFinger, per_mm)

PATTERN = "/dev/input/event*"
EV_REL = 2
WHEELS = (6, 8, 11, 12)              # REL_HWHEEL, REL_WHEEL, REL_WHEEL_HI_RES, REL_HWHEEL_HI_RES
EVENT = struct.Struct("llHHi")       # struct input_event: time, type, code, value


ABSINFO = struct.Struct("6i")        # struct input_absinfo: value, minimum, maximum, fuzz, flat, resolution


def _ask(fd, nr, size):
    """A read ioctl of the evdev driver: EVIOCG* number nr, answer of `size` bytes."""
    buf = bytearray(size)
    fcntl.ioctl(fd, (2 << 30) | (size << 16) | (ord("E") << 8) | nr, buf)
    return buf


def _has(bits, code):
    return code >> 3 < len(bits) and bits[code >> 3] >> (code & 7) & 1


def has_wheel(fd):
    bits = _ask(fd, 0x20 + EV_REL, 4)                                  # EVIOCGBIT(EV_REL)
    return any(_has(bits, c) for c in WHEELS)


def is_touchpad(fd):
    """A touchpad: fingers with a position, at least two of them, and not a touchscreen or a drawing tablet."""
    keys, axes, props = _ask(fd, 0x20 + EV_KEY, 96), _ask(fd, 0x20 + EV_ABS, 8), _ask(fd, 0x09, 4)     # EVIOCGBIT, EVIOCGPROP
    two = _has(axes, ABS_MT_POSITION_X) or any(_has(keys, c) for c, n in TOOLS.items() if n == 2)
    return (_has(keys, BTN_TOOL_FINGER) and not _has(keys, BTN_TOOL_PEN) and _has(axes, ABS_X) and two
            and not _has(props, INPUT_PROP_DIRECT))


def pad_for(fd):
    """The finger watcher for a touchpad, scaled to its size in millimetres."""
    axes, scale = _ask(fd, 0x20 + EV_ABS, 8), []
    for mt, st, size in ((ABS_MT_POSITION_X, ABS_X, 100.0), (ABS_MT_POSITION_Y, ABS_Y, 65.0)):
        _v, lo, hi, _f, _l, res = ABSINFO.unpack(_ask(fd, 0x40 + (mt if _has(axes, mt) else st), ABSINFO.size))   # EVIOCGABS
        scale.append(per_mm(lo, hi, res, size))
    return EvdevPad(TwoFinger(scale[0], scale[1]))


class Wheels(QObject):
    def __init__(self, turned, parent=None):
        super().__init__(parent)
        self.turned = turned
        self.open, self.skip = {}, set()          # path -> (fd, notifier, touchpad or None); paths not watched
        self.scan_timer = QTimer(self)            # mice and touchpads plugged in later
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
            pad = None
            try:
                wheel = has_wheel(fd)
                if not wheel and is_touchpad(fd):
                    pad = pad_for(fd)
            except (OSError, struct.error):
                wheel = False
            if not wheel and pad is None:
                os.close(fd)
                self.skip.add(path)
                continue
            n = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
            n.activated.connect(lambda *_a, path=path: self.read(path))
            self.open[path] = (fd, n, pad)

    def read(self, path):
        if path not in self.open:                 # closed while its last events were still queued
            return
        fd, n, pad = self.open[path]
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
        self.take(data, pad)

    def take(self, data, pad=None):
        """Looks through a batch of raw input_events. pad: the touchpad they come from, None for a mouse."""
        scrolled = False
        for i in range(0, len(data) - EVENT.size + 1, EVENT.size):
            _s, _u, kind, code, value = EVENT.unpack_from(data, i)
            if pad is not None:                   # every event, so the touchpad's state stays right
                scrolled = pad.event(kind, code, value) or scrolled
            elif kind == EV_REL and code in WHEELS and value:
                scrolled = True
                break
        if scrolled:
            self.turned()

    def close(self, path):
        fd, n, _pad = self.open.pop(path)
        n.setEnabled(False)
        n.deleteLater()
        os.close(fd)

    def stop(self):
        self.scan_timer.stop()
        for path in list(self.open):
            self.close(path)
