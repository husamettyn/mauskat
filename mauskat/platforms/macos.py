"""macOS 12 and later. Needs no accessibility permission: only cursor position, button state and the fact that
the wheel turned are read."""
import ctypes as C
import os
import plistlib

from . import dirs
from .base import Polling

ID, SEL = C.c_void_p, C.c_void_p
SCREENSAVER_LEVEL = 1000
# on all spaces | stationary | not in window cycling | above full-screen apps
SPACES = 1 << 0 | 1 << 4 | 1 << 6 | 1 << 8


class Block(C.Structure):
    """A global Objective-C block: what AppKit takes as a callback."""
    _fields_ = [("isa", C.c_void_p), ("flags", C.c_int), ("reserved", C.c_int), ("invoke", C.c_void_p),
                ("descriptor", C.c_void_p)]


class BlockDescriptor(C.Structure):
    _fields_ = [("reserved", C.c_ulong), ("size", C.c_ulong)]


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
    def __init__(self):
        super().__init__()
        self.oc = ObjC()
        self.event = self.oc.cls("NSEvent")
        self.cg = None
        app = self.oc.send(self.oc.cls("NSApplication"), "sharedApplication")
        self.oc.send(app, "setActivationPolicy:", 1, ret=C.c_bool, types=(C.c_long,))     # no Dock icon

    shortcut = "Control+Option+H"

    def start(self):
        try:
            self._hotkey()
        except (OSError, AttributeError):
            self.shortcut = None
        try:
            self._scroll_monitor()
        except (OSError, AttributeError, ValueError):
            self.monitor = None
        return super().start()

    def stop(self):
        super().stop()
        if getattr(self, "monitor", None):
            self.oc.send(self.event, "removeMonitor:", self.monitor, ret=None, types=(ID,))
            self.oc.send(self.monitor, "release", ret=None)
            self.monitor = None

    def _scroll_monitor(self):
        """NSEvent global monitor for scroll wheel events. A monitor only gets copies: it cannot change, hold up or
        swallow the scroll, which still goes to the window under the cursor. Called on the main thread."""
        system = C.CDLL("/usr/lib/libSystem.B.dylib")
        self.on_scroll = C.CFUNCTYPE(None, C.c_void_p, C.c_void_p)(lambda _block, _event: self.wheel())
        self.block_info = BlockDescriptor(0, C.sizeof(Block))
        self.block = Block(C.addressof(C.c_void_p.in_dll(system, "_NSConcreteGlobalBlock")), 1 << 28, 0,   # BLOCK_IS_GLOBAL
                           C.cast(self.on_scroll, C.c_void_p), C.addressof(self.block_info))
        self.monitor = self.oc.send(self.event, "addGlobalMonitorForEventsMatchingMask:handler:", 1 << 22,
                                    C.addressof(self.block), types=(C.c_ulonglong, C.c_void_p))    # NSEventMaskScrollWheel
        if self.monitor:
            self.oc.send(self.monitor, "retain")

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

    # Hiding the cursor while the app is not in front needs an undocumented connection property.
    # When the process exits, the window server brings the cursor back by itself.
    def _cursor(self, name):
        try:
            if self.cg is None:
                cf = C.CDLL("/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation")
                cg = C.CDLL("/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices")
                cf.CFStringCreateWithCString.restype = C.c_void_p
                cf.CFStringCreateWithCString.argtypes = [C.c_void_p, C.c_char_p, C.c_uint32]
                key = cf.CFStringCreateWithCString(None, b"SetsCursorInBackground", 0x08000100)
                cg._CGSDefaultConnection.restype = C.c_int
                cg.CGSSetConnectionProperty.argtypes = [C.c_int, C.c_int, C.c_void_p, C.c_void_p]
                cid = cg._CGSDefaultConnection()
                cg.CGSSetConnectionProperty(cid, cid, key, C.c_void_p.in_dll(cf, "kCFBooleanTrue"))
                cg.CGMainDisplayID.restype = C.c_uint32
                self.cg = cg
            fn = getattr(self.cg, name)
            fn.argtypes, fn.restype = [C.c_uint32], C.c_int32
            return fn(self.cg.CGMainDisplayID()) == 0
        except (OSError, AttributeError, ValueError):
            return False

    def hide_cursor(self):
        self.hiding = self._cursor("CGDisplayHideCursor")
        return self.hiding

    def restore_cursor(self):
        if getattr(self, "hiding", False):
            self.hiding = False
            return self._cursor("CGDisplayShowCursor")
        return True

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
