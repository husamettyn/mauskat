"""macOS 12 and later. Needs no accessibility permission: only cursor position and button state are read."""
import ctypes as C
import os
import plistlib

from . import dirs
from .base import Polling

ID, SEL = C.c_void_p, C.c_void_p
SCREENSAVER_LEVEL = 1000
# on all spaces | stationary | not in window cycling | above full-screen apps
SPACES = 1 << 0 | 1 << 4 | 1 << 6 | 1 << 8


class ObjC:
    def __init__(self):
        o = self.o = C.CDLL("/usr/lib/libobjc.A.dylib")
        o.objc_getClass.restype, o.objc_getClass.argtypes = ID, [C.c_char_p]
        o.sel_registerName.restype, o.sel_registerName.argtypes = SEL, [C.c_char_p]
        self.addr = C.cast(o.objc_msgSend, C.c_void_p).value

    def cls(self, name):
        return self.o.objc_getClass(name.encode())

    def send(self, obj, sel, *args, ret=ID, types=()):
        """types must match args exactly; on ARM64 a wrong signature corrupts memory."""
        fn = C.CFUNCTYPE(ret, ID, SEL, *types)(self.addr)
        return fn(obj, self.o.sel_registerName(sel.encode()), *args)


class MacOS(Polling):
    can_pointer = False              # macOS lets no app replace the system cursor everywhere

    def __init__(self):
        super().__init__()
        self.oc = ObjC()
        self.event = self.oc.cls("NSEvent")
        app = self.oc.send(self.oc.cls("NSApplication"), "sharedApplication")
        self.oc.send(app, "setActivationPolicy:", 1, ret=C.c_bool, types=(C.c_long,))     # no Dock icon

    shortcut = "Control+Option+H"

    def start(self):
        try:
            self._hotkey()
        except (OSError, AttributeError):
            self.shortcut = None
        return super().start()

    def _hotkey(self):
        """Global shortcut through Carbon: the only way that needs no accessibility permission."""
        P, U = C.c_void_p, C.c_uint32
        hi = C.CDLL("/System/Library/Frameworks/Carbon.framework/Carbon")

        class Kind(C.Structure):
            _fields_ = [("group", U), ("kind", U)]

        class Name(C.Structure):
            _fields_ = [("signature", U), ("id", U)]

        hi.GetApplicationEventTarget.restype = P
        hi.InstallEventHandler.argtypes = [P, P, C.c_ulong, P, P, P]
        hi.RegisterEventHotKey.argtypes = [U, U, Name, P, U, P]
        self.on_key = C.CFUNCTYPE(C.c_int32, P, P, P)(lambda *_: self.home_requested.emit() or 0)
        kinds, self.key_ref = (Kind * 1)(Kind(0x6B657962, 5)), P()          # 'keyb', hot key pressed
        target = hi.GetApplicationEventTarget()
        hi.InstallEventHandler(target, C.cast(self.on_key, P), 1, C.byref(kinds), None, None)
        if hi.RegisterEventHotKey(4, 0x1000 | 0x0800, Name(0x506F756E, 1), target, 0, C.byref(self.key_ref)):
            self.shortcut = None

    def read_buttons(self):
        # bit 0 left, bit 1 right, bit 2 middle: same as our layout
        return self.oc.send(self.event, "pressedMouseButtons", ret=C.c_ulong) & 7

    def prepare(self, window):
        win = self.oc.send(int(window.winId()), "window")
        if not win:
            return
        self.oc.send(win, "setLevel:", SCREENSAVER_LEVEL, ret=None, types=(C.c_long,))
        self.oc.send(win, "setCollectionBehavior:", SPACES, ret=None, types=(C.c_ulong,))
        for sel, v in (("setIgnoresMouseEvents:", True), ("setHidesOnDeactivate:", False), ("setHasShadow:", False)):
            self.oc.send(win, sel, v, ret=None, types=(C.c_bool,))

    @staticmethod
    def _agent():
        return os.path.expanduser("~/Library/LaunchAgents/io.github.husamettyn.Mauskat.plist")

    def autostart(self):
        return os.path.exists(self._agent())

    def set_autostart(self, on):
        p = self._agent()
        if on:
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as f:
                plistlib.dump({"Label": "io.github.husamettyn.Mauskat", "RunAtLoad": True,
                               "ProgramArguments": dirs.command() + ["--quiet"]}, f)
        elif os.path.exists(p):
            os.remove(p)
