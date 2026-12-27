"""Windows 10 and 11."""
import ctypes as C
import os
import subprocess
import sys
import time

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QRect, QTimer

from . import dirs
from .base import Polling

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


class RawWheel(QAbstractNativeEventFilter):
    """Mouse wheel and touchpad scrolling through Raw Input (WM_INPUT). Windows sends a copy of the input to a
    hidden message-only window; the window under the cursor still gets every scroll and nothing waits for us."""

    def __init__(self, user32, turned):
        super().__init__()
        self.turned, self.u, P = turned, user32, C.c_void_p
        user32.CreateWindowExW.argtypes = [C.c_uint, C.c_wchar_p, C.c_wchar_p, C.c_uint] + [C.c_int] * 4 + [P] * 4
        user32.CreateWindowExW.restype = P
        user32.RegisterRawInputDevices.argtypes = [P, C.c_uint, C.c_uint]
        user32.GetRawInputData.argtypes = [P, C.c_uint, P, C.POINTER(C.c_uint), C.c_uint]
        self.head = C.sizeof(RawHeader)
        self.buf = C.create_string_buffer(256)
        self.hwnd = user32.CreateWindowExW(0, "STATIC", "mauskat-wheel", 0, 0, 0, 0, 0, P(-3), None, None, None)
        dev = RawDevice(1, 2, 0x100, self.hwnd)          # generic desktop, mouse, RIDEV_INPUTSINK
        self.ok = bool(self.hwnd) and bool(user32.RegisterRawInputDevices(C.byref(dev), 1, C.sizeof(RawDevice)))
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
        return False, 0                          # always passed on: DefWindowProc must see WM_INPUT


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
