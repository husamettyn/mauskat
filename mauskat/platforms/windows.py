"""Windows 10 and 11."""
import ctypes as C
import os
import subprocess
import sys
import time

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QRect, QTimer

from . import dirs
from .base import Polling
from .touch import HidFrames, TwoFinger, hid_per_mm

GWL_EXSTYLE, HWND_TOPMOST = -20, -1
EX = 0x80 | 0x20 | 0x80000 | 0x08000000          # TOOLWINDOW | TRANSPARENT | LAYERED | NOACTIVATE
SWP = 0x1 | 0x2 | 0x10 | 0x200                   # NOSIZE | NOMOVE | NOACTIVATE | NOOWNERZORDER
SPI_SETCURSORS = 0x57
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"


class CursorInfo(C.Structure):
    _fields_ = [("size", C.c_uint), ("flags", C.c_uint), ("cursor", C.c_void_p), ("x", C.c_long), ("y", C.c_long)]


def _user32():
    u, P = C.WinDLL("user32", use_last_error=True), C.c_void_p
    u.GetAsyncKeyState.argtypes, u.GetAsyncKeyState.restype = [C.c_int], C.c_short
    u.GetSystemMetrics.argtypes = [C.c_int]
    u.SetWindowPos.argtypes = [P, P, C.c_int, C.c_int, C.c_int, C.c_int, C.c_uint]
    u.GetWindowLongPtrW.argtypes, u.GetWindowLongPtrW.restype = [P, C.c_int], C.c_ssize_t
    u.SetWindowLongPtrW.argtypes, u.SetWindowLongPtrW.restype = [P, C.c_int, C.c_ssize_t], C.c_ssize_t
    u.LoadCursorFromFileW.argtypes, u.LoadCursorFromFileW.restype = [C.c_wchar_p], P
    u.SetSystemCursor.argtypes = [P, C.c_uint]
    u.LoadCursorW.argtypes, u.LoadCursorW.restype = [P, P], P
    u.GetCursorInfo.argtypes = [P]
    u.SystemParametersInfoW.argtypes = [C.c_uint, C.c_uint, P, C.c_uint]
    return u


def in_store_package():
    n = C.c_uint(0)
    return C.WinDLL("kernel32").GetCurrentPackageFullName(C.byref(n), None) != 15700      # APPMODEL_ERROR_NO_PACKAGE


def restore_system_cursor():
    return bool(_user32().SystemParametersInfoW(SPI_SETCURSORS, 0, None, 0))


def guard(pid):
    """Separate process that brings the cursor back however the app exits."""
    k = C.WinDLL("kernel32")
    k.OpenProcess.argtypes, k.OpenProcess.restype = [C.c_uint, C.c_int, C.c_uint], C.c_void_p
    k.WaitForSingleObject.argtypes = [C.c_void_p, C.c_uint]
    h = k.OpenProcess(0x100000, 0, pid)          # SYNCHRONIZE
    if h:
        k.WaitForSingleObject(h, 0xFFFFFFFF)
    restore_system_cursor()


class Hotkey(QAbstractNativeEventFilter):
    """Global Ctrl+Alt+H; Windows posts it to this thread as WM_HOTKEY."""

    def __init__(self, user32, pressed):
        super().__init__()
        self.pressed = pressed
        user32.RegisterHotKey.argtypes = [C.c_void_p, C.c_int, C.c_uint, C.c_uint]
        self.ok = bool(user32.RegisterHotKey(None, 1, 0x1 | 0x2 | 0x4000, 0x48))      # Alt | Ctrl | no repeat
        if self.ok:
            QCoreApplication.instance().installNativeEventFilter(self)

    def nativeEventFilter(self, kind, message):
        if int(message) and C.c_uint.from_address(int(message) + C.sizeof(C.c_void_p)).value == 0x0312:
            self.pressed()
            return True, 0
        return False, 0


class RawHeader(C.Structure):
    _fields_ = [("type", C.c_uint), ("size", C.c_uint), ("device", C.c_void_p), ("wparam", C.c_void_p)]


class RawDevice(C.Structure):
    _fields_ = [("page", C.c_ushort), ("usage", C.c_ushort), ("flags", C.c_uint), ("target", C.c_void_p)]


class HidCaps(C.Structure):                      # HIDP_CAPS
    _fields_ = [("usage", C.c_uint16), ("page", C.c_uint16), ("in_length", C.c_uint16), ("out_length", C.c_uint16),
                ("feature_length", C.c_uint16), ("reserved", C.c_uint16 * 17), ("nodes", C.c_uint16),
                ("in_buttons", C.c_uint16), ("in_values", C.c_uint16), ("in_indices", C.c_uint16), ("rest", C.c_uint16 * 6)]


class ValueCaps(C.Structure):                    # HIDP_VALUE_CAPS (usage: NotRange.Usage, or Range.UsageMin)
    _fields_ = [("page", C.c_uint16), ("report", C.c_uint8), ("alias", C.c_uint8), ("bitfield", C.c_uint16),
                ("link", C.c_uint16), ("link_usage", C.c_uint16), ("link_page", C.c_uint16), ("flags", C.c_uint8 * 6),
                ("bits", C.c_uint16), ("count", C.c_uint16), ("reserved", C.c_uint16 * 5), ("exponent", C.c_uint32),
                ("units", C.c_uint32), ("lmin", C.c_int32), ("lmax", C.c_int32), ("pmin", C.c_int32), ("pmax", C.c_int32),
                ("usage", C.c_uint16), ("usage_max", C.c_uint16), ("rest", C.c_uint16 * 6)]


HID_OK = 0x00110000                              # HIDP_STATUS_SUCCESS
DIGITIZER, DESKTOP = 0x0D, 0x01
TIP, CONTACT_ID, CONTACT_COUNT, X, Y = 0x42, 0x51, 0x54, 0x30, 0x31


def _hid():
    h, P, U = C.WinDLL("hid"), C.c_void_p, C.c_ushort
    h.HidP_GetCaps.argtypes, h.HidP_GetCaps.restype = [P, P], C.c_long
    h.HidP_GetValueCaps.argtypes, h.HidP_GetValueCaps.restype = [C.c_int, P, C.POINTER(U), P], C.c_long
    h.HidP_GetUsageValue.argtypes = [C.c_int, U, U, U, C.POINTER(C.c_ulong), P, P, C.c_ulong]
    h.HidP_GetUsageValue.restype = C.c_long
    h.HidP_GetUsages.argtypes = [C.c_int, U, U, P, C.POINTER(C.c_ulong), P, P, C.c_ulong]
    h.HidP_GetUsages.restype = C.c_long
    return h


class PrecisionPad:
    """One precision touchpad: reads the fingers out of its raw HID reports (HidP_*) and hands them to touch.py.
    Windows turns two-finger scrolling on these pads into wheel messages for the window under the cursor only;
    Raw Input never shows them as a wheel, so the fingers are watched instead. Raises OSError if it cannot be read."""

    def __init__(self, user32, hid, device):
        self.hid = hid
        size = C.c_uint(0)
        user32.GetRawInputDeviceInfoW(device, 0x20000005, None, C.byref(size))           # RIDI_PREPARSEDDATA
        if not 0 < size.value < 1 << 20:
            raise OSError("no preparsed data")
        self.pre = C.create_string_buffer(size.value)
        if user32.GetRawInputDeviceInfoW(device, 0x20000005, self.pre, C.byref(size)) in (0, 0xFFFFFFFF):
            raise OSError("no preparsed data")
        caps = HidCaps()
        if hid.HidP_GetCaps(self.pre, C.byref(caps)) & 0xFFFFFFFF != HID_OK or not caps.in_values:
            raise OSError("no HID caps")
        n = C.c_ushort(caps.in_values)
        values = (ValueCaps * n.value)()
        if hid.HidP_GetValueCaps(0, values, C.byref(n), self.pre) & 0xFFFFFFFF != HID_OK:    # HidP_Input
            raise OSError("no value caps")
        values = values[:n.value]
        xs = [v for v in values if v.page == DESKTOP and v.usage == X]
        ys = [v for v in values if v.page == DESKTOP and v.usage == Y]
        if not xs or not ys:
            raise OSError("not a touchpad")
        self.links = sorted({v.link for v in xs})                     # one link collection per finger in a report
        self.ids = {v.link for v in values if v.page == DIGITIZER and v.usage == CONTACT_ID}
        counts = [v.link for v in values if v.page == DIGITIZER and v.usage == CONTACT_COUNT]
        self.count_link = counts[0] if counts else None
        x, y = xs[0], ys[0]
        self.frames = HidFrames(TwoFinger(hid_per_mm(x.lmin, x.lmax, x.pmin, x.pmax, x.units, x.exponent & 15, 100.0),
                                          hid_per_mm(y.lmin, y.lmax, y.pmin, y.pmax, y.units, y.exponent & 15, 65.0)))
        self.value_out, self.usages, self.length = C.c_ulong(0), (C.c_ushort * 32)(), C.c_ulong(0)

    def _value(self, page, link, usage, report, size):
        ok = self.hid.HidP_GetUsageValue(0, page, link, usage, C.byref(self.value_out), self.pre, report, size)
        return self.value_out.value if ok & 0xFFFFFFFF == HID_OK else None

    def _touching(self, link, report, size):
        self.length.value = len(self.usages)
        ok = self.hid.HidP_GetUsages(0, DIGITIZER, link, self.usages, C.byref(self.length), self.pre, report, size)
        return ok & 0xFFFFFFFF == HID_OK and TIP in self.usages[:self.length.value]

    def report(self, report, size):
        """One input report (a ctypes buffer and its length). True when it finished a two-finger scroll."""
        count = self._value(DIGITIZER, self.count_link, CONTACT_COUNT, report, size) if self.count_link is not None else None
        contacts = []
        for link in self.links:
            x, y = self._value(DESKTOP, link, X, report, size), self._value(DESKTOP, link, Y, report, size)
            if x is not None and y is not None:
                cid = self._value(DIGITIZER, link, CONTACT_ID, report, size) if link in self.ids else None
                contacts.append((link if cid is None else cid, self._touching(link, report, size), x, y))
        return self.frames.report(len(self.links) if count is None else count, contacts)


class RawWheel(QAbstractNativeEventFilter):
    """Mouse wheel and touchpad scrolling through Raw Input (WM_INPUT). Windows sends a copy of the input to a
    hidden message-only window; the window under the cursor still gets every scroll and nothing waits for us.
    Older touchpad drivers scroll with a pretend wheel; precision touchpads only show their fingers (PrecisionPad)."""

    def __init__(self, user32, turned):
        super().__init__()
        self.turned, self.u, P = turned, user32, C.c_void_p
        user32.CreateWindowExW.argtypes = [C.c_uint, C.c_wchar_p, C.c_wchar_p, C.c_uint] + [C.c_int] * 4 + [P] * 4
        user32.CreateWindowExW.restype = P
        user32.RegisterRawInputDevices.argtypes = [P, C.c_uint, C.c_uint]
        user32.GetRawInputData.argtypes = [P, C.c_uint, P, C.POINTER(C.c_uint), C.c_uint]
        user32.GetRawInputDeviceInfoW.argtypes = [P, C.c_uint, P, C.POINTER(C.c_uint)]
        user32.GetRawInputDeviceInfoW.restype = C.c_uint
        self.head = C.sizeof(RawHeader)
        self.buf = C.create_string_buffer(8192)
        self.pads, self.hid = {}, None           # device handle -> PrecisionPad, or None if it cannot be read
        self.hwnd = user32.CreateWindowExW(0, "STATIC", "mauskat-wheel", 0, 0, 0, 0, 0, P(-3), None, None, None)
        devs = (RawDevice * 2)(RawDevice(1, 2, 0x100, self.hwnd),            # generic desktop, mouse, RIDEV_INPUTSINK
                               RawDevice(DIGITIZER, 5, 0x100, self.hwnd))     # digitizer, touchpad
        self.ok = bool(self.hwnd) and bool(user32.RegisterRawInputDevices(devs, 2, C.sizeof(RawDevice)))
        if self.hwnd and not self.ok:            # no touchpads then, but the wheel still
            self.ok = bool(user32.RegisterRawInputDevices(devs, 1, C.sizeof(RawDevice)))
        if self.ok:
            QCoreApplication.instance().installNativeEventFilter(self)

    def nativeEventFilter(self, kind, message):
        m = int(message)
        if m and C.c_uint.from_address(m + C.sizeof(C.c_void_p)).value == 0x00FF:          # WM_INPUT
            size = C.c_uint(len(self.buf))
            got = self.u.GetRawInputData(C.c_void_p.from_address(m + 3 * C.sizeof(C.c_void_p)), 0x10000003,
                                         self.buf, C.byref(size), self.head)            # RID_INPUT
            if 0 < got <= len(self.buf) and RawHeader.from_buffer(self.buf).type == 0:      # RIM_TYPEMOUSE
                if C.c_ushort.from_buffer(self.buf, self.head + 4).value & 0x0C00:          # RI_MOUSE_WHEEL | HWHEEL
                    self.turned()
            elif 0 < got <= len(self.buf) and RawHeader.from_buffer(self.buf).type == 2:    # RIM_TYPEHID
                self._fingers(RawHeader.from_buffer(self.buf).device, got)
        return False, 0                          # always passed on: DefWindowProc must see WM_INPUT

    def _fingers(self, device, got):
        """A precision touchpad's reports (RAWHID: size of one report, how many, the reports)."""
        try:
            if device not in self.pads:
                self.hid = self.hid or _hid()
                self.pads[device] = PrecisionPad(self.u, self.hid, device)
            pad = self.pads[device]
            one, many = C.c_uint.from_buffer(self.buf, self.head).value, C.c_uint.from_buffer(self.buf, self.head + 4).value
            start, scrolled = self.head + 8, False
            if pad is None or not 0 < one or start + one * many > got:
                return
            for i in range(many):
                report = (C.c_char * one).from_buffer(self.buf, start + i * one)
                scrolled = pad.report(report, one) or scrolled
            if scrolled:
                self.turned()
        except (OSError, ValueError, TypeError, AttributeError):    # not a pad that can be read: leave it alone from now on
            self.pads[device] = None


class Windows(Polling):
    def __init__(self):
        super().__init__()
        self.u = _user32()
        self.windows, self.watch = [], None
        self.hourglass = set()
        self._busy_handles()
        self.top = QTimer(self)   # keep the taskbar and menus from covering it
        self.top.setInterval(1000)
        self.top.timeout.connect(self._raise)
        self.keys = Hotkey(self.u, self.home_requested.emit)
        if not self.keys.ok:                     # another program owns it
            self.shortcut = None
        self.raw = RawWheel(self.u, self.wheel)

    def stop(self):
        super().stop()
        self.top.stop()

    def busy(self):
        """True while a full-screen program or game, a presentation, the lock screen or the screen saver is up."""
        state = C.c_int(0)
        if C.windll.shell32.SHQueryUserNotificationState(C.byref(state)) != 0:
            return False
        return state.value in (1, 2, 3, 4, 7)    # NOT_PRESENT, BUSY, RUNNING_D3D_FULL_SCREEN, PRESENTATION_MODE, APP

    def read_buttons(self):
        left, right = (2, 1) if self.u.GetSystemMetrics(23) else (1, 2)      # left-handed mouse setting
        b = 0
        for key, bit in ((left, 1), (right, 2), (4, 4)):
            if self.u.GetAsyncKeyState(key) & 0x8000:
                b |= bit
        return b

    def _busy_handles(self):
        """IDC_WAIT and IDC_APPSTARTING. SetSystemCursor keeps the shared handles and swaps what they show,
        but the handles are read again after every swap in case a Windows version hands out new ones."""
        self.hourglass |= {self.u.LoadCursorW(None, C.c_void_p(n)) for n in (32514, 32650)} - {None}

    def read_waiting(self):
        """The hourglass, or the arrow with the ring next to it."""
        info = CursorInfo(C.sizeof(CursorInfo))
        return bool(self.u.GetCursorInfo(C.byref(info))) and info.cursor in self.hourglass

    def geometry(self, screen):
        g = screen.geometry()                    # if it counts as full screen, Windows mutes notifications
        return QRect(g.x(), g.y(), g.width(), g.height() - 1)

    def prepare(self, window):
        h = int(window.winId())
        self.u.SetWindowLongPtrW(h, GWL_EXSTYLE, self.u.GetWindowLongPtrW(h, GWL_EXSTYLE) | EX)
        self.windows = [w for w in self.windows if w is not window] + [window]
        self._raise()
        self.top.start()

    def _raise(self):
        alive = []
        for w in self.windows:
            try:
                if w.isVisible():
                    self.u.SetWindowPos(int(w.winId()), HWND_TOPMOST, 0, 0, 0, 0, SWP)
                alive.append(w)
            except RuntimeError:                 # window was deleted
                pass
        self.windows = alive

    def use_dot(self):
        """Every system cursor becomes its dot shape. The swap lasts until restored or until logout, so a power
        cut needs no repair; the guard process restores it if the app crashes."""
        from .. import pointer
        try:
            files = pointer.build_windows(os.path.join(dirs.cache_dir(), "cursors"))
        except OSError:
            return False
        if self.watch is None or self.watch.poll() is not None:
            cmd = dirs.command() + ["--cursor-guard", str(os.getpid())]
            self.watch = subprocess.Popen(cmd, creationflags=0x00000008 | 0x00000200, close_fds=True)
            time.sleep(.05)
        ok = False
        for cid, path in files.items():
            c = self.u.LoadCursorFromFileW(path)          # SetSystemCursor takes the handle over
            ok = bool(c and self.u.SetSystemCursor(c, cid)) or ok
        if not ok:
            self.use_system()
        self._busy_handles()
        return ok

    def use_system(self, force=False):
        ok = restore_system_cursor()
        if self.watch and self.watch.poll() is None:
            self.watch.terminate()
        self.watch = None
        self._busy_handles()
        return ok

    def autostart(self):
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN) as k:
                winreg.QueryValueEx(k, "Mauskat")
            return True
        except OSError:
            return False

    def set_autostart(self, on):
        if in_store_package():                   # there Windows itself keeps the list
            os.startfile("ms-settings:startupapps")
            return
        import winreg
        with winreg.CreateKey(winreg.HKEY_CURRENT_USER, RUN) as k:
            if on:
                winreg.SetValueEx(k, "Mauskat", 0, winreg.REG_SZ, subprocess.list2cmdline(dirs.command() + ["--quiet"]))
            else:
                try:
                    winreg.DeleteValue(k, "Mauskat")
                except OSError:
                    pass


assert sys.platform == "win32" or os.environ.get("MAUSKAT_PLATFORM") == "windows"
