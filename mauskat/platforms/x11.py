"""X11 sessions: XFCE, Cinnamon, MATE, and the X11 sessions of KDE and GNOME."""
import ctypes as C

from .base import LinuxAutostart, Polling

# X mask -> (1 left, 2 right, 4 middle)
MASKS = ((1 << 8, 1), (1 << 10, 2), (1 << 9, 4))


class CursorImage(C.Structure):
    _fields_ = [("x", C.c_short), ("y", C.c_short), ("w", C.c_ushort), ("h", C.c_ushort), ("hx", C.c_ushort), ("hy", C.c_ushort),
                ("serial", C.c_ulong), ("pixels", C.c_void_p), ("atom", C.c_ulong), ("name", C.c_char_p)]


class Cookie(C.Structure):
    """XGenericEventCookie: how XInput2 events arrive."""
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("extension", C.c_int), ("evtype", C.c_int), ("cookie", C.c_uint), ("data", C.c_void_p)]


class RawEvent(C.Structure):
    """Start of XIRawEvent, up to the button number."""
    _fields_ = [("type", C.c_int), ("serial", C.c_ulong), ("send_event", C.c_int), ("display", C.c_void_p),
                ("extension", C.c_int), ("evtype", C.c_int), ("time", C.c_ulong), ("deviceid", C.c_int),
                ("sourceid", C.c_int), ("detail", C.c_int)]


class EventMask(C.Structure):
    _fields_ = [("deviceid", C.c_int), ("mask_len", C.c_int), ("mask", C.POINTER(C.c_ubyte))]


class X11(LinuxAutostart, Polling):
    qpa = "xcb"

    def __init__(self):
        super().__init__()
        x = self.x = C.CDLL("libX11.so.6")
        x.XOpenDisplay.restype = C.c_void_p
        x.XOpenDisplay.argtypes = [C.c_char_p]
        x.XDefaultRootWindow.restype = C.c_ulong
        x.XDefaultRootWindow.argtypes = [C.c_void_p]
        x.XDefaultScreen.argtypes = [C.c_void_p]
        x.XInternAtom.restype = C.c_ulong
        x.XInternAtom.argtypes = [C.c_void_p, C.c_char_p, C.c_int]
        x.XGetSelectionOwner.restype = C.c_ulong
        x.XGetSelectionOwner.argtypes = [C.c_void_p, C.c_ulong]
        x.XFlush.argtypes = x.XFree.argtypes = [C.c_void_p]
        x.XQueryPointer.argtypes = [C.c_void_p, C.c_ulong] + [C.c_void_p] * 7
        self.dpy = x.XOpenDisplay(None)
        if not self.dpy:
            raise RuntimeError("cannot connect to the X server")
        self.root = x.XDefaultRootWindow(self.dpy)
        self.fixes = None
        self._grab()
        self.xi = self._raw_wheel()

    def _grab(self):
        """Global Ctrl+Alt+H. If another program already owns it, the shortcut is simply missing."""
        x, P = self.x, C.c_void_p
        x.XStringToKeysym.restype, x.XStringToKeysym.argtypes = C.c_ulong, [C.c_char_p]
        x.XKeysymToKeycode.restype, x.XKeysymToKeycode.argtypes = C.c_ubyte, [P, C.c_ulong]
        x.XGrabKey.argtypes = [P, C.c_int, C.c_uint, C.c_ulong, C.c_int, C.c_int, C.c_int]
        x.XSync.argtypes, x.XPending.argtypes, x.XNextEvent.argtypes = [P, C.c_int], [P], [P, P]
        x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = P, [P]
        refused = []
        quiet = C.CFUNCTYPE(C.c_int, P, P)(lambda *_: refused.append(1) or 0)
        old = x.XSetErrorHandler(C.cast(quiet, P))
        code = x.XKeysymToKeycode(self.dpy, x.XStringToKeysym(b"h"))
        for locks in (0, 2, 16, 18):             # also with Caps Lock and Num Lock on
            x.XGrabKey(self.dpy, code, 4 | 8 | locks, self.root, 0, 1, 1)
        x.XSync(self.dpy, 0)
        x.XSetErrorHandler(old)
        if refused:
            self.shortcut = None
        self.xevent = (C.c_long * 24)()

    def _raw_wheel(self):
        """Raw button presses 4 to 7 (wheel and touchpad scrolling) on the root window, through XInput2.
        Raw events are copies: the window under the cursor still gets every scroll, nothing is grabbed."""
        x, P, I = self.x, C.c_void_p, C.POINTER(C.c_int)
        try:
            xi = C.CDLL("libXi.so.6")
        except OSError:
            return None
        x.XQueryExtension.argtypes = [P, C.c_char_p, I, I, I]
        x.XGetEventData.argtypes = x.XFreeEventData.argtypes = [P, P]
        xi.XIQueryVersion.argtypes = [P, I, I]
        xi.XISelectEvents.argtypes = [P, C.c_ulong, C.POINTER(EventMask), C.c_int]
        op, ev, err = C.c_int(), C.c_int(), C.c_int()
        major, minor = C.c_int(2), C.c_int(2)
        if not x.XQueryExtension(self.dpy, b"XInputExtension", op, ev, err) or xi.XIQueryVersion(self.dpy, major, minor):
            return None
        bits = (C.c_ubyte * 4)()
        bits[15 >> 3] |= 1 << (15 & 7)                   # XI_RawButtonPress
        mask = EventMask(1, 4, bits)                     # XIAllMasterDevices
        xi.XISelectEvents(self.dpy, self.root, C.byref(mask), 1)
        x.XFlush(self.dpy)
        return op.value

    def poll(self):
        super().poll()
        while self.x.XPending(self.dpy):
            self.x.XNextEvent(self.dpy, self.xevent)
            kind = self.xevent[0] & 0xFFFFFFFF
            if kind == 2:                                # KeyPress
                self.home_requested.emit()
            elif kind == 35 and self.xi is not None:     # GenericEvent
                c = Cookie.from_buffer(self.xevent)
                if c.extension == self.xi and self.x.XGetEventData(self.dpy, C.byref(c)):
                    if c.evtype == 15 and c.data and 4 <= RawEvent.from_address(c.data).detail <= 7:
                        self.wheel()
                    self.x.XFreeEventData(self.dpy, C.byref(c))

    def composited(self):
        atom = self.x.XInternAtom(self.dpy, f"_NET_WM_CM_S{self.x.XDefaultScreen(self.dpy)}".encode(), 0)
        return bool(self.x.XGetSelectionOwner(self.dpy, atom))

    def start(self):
        super().start()
        if not self.composited():
            # without transparency the overlay paints the whole screen black; don't open it
            self.overlay = None
            self.warn = "Desktop compositing is off. Turn it on (or run picom) and restart Mauskat."
            return False
        return True

    def read_buttons(self):
        r, c = C.c_ulong(), C.c_ulong()
        n = [C.c_int() for _ in range(4)]
        m = C.c_uint()
        self.x.XQueryPointer(self.dpy, self.root, C.byref(r), C.byref(c), *(C.byref(v) for v in n), C.byref(m))
        return sum(b for mask, b in MASKS if m.value & mask)

    def read_waiting(self):
        """Cursor themes name their busy cursors watch, wait or progress."""
        try:
            if self.fixes is None:
                self.fixes = C.CDLL("libXfixes.so.3")
            fn = self.fixes.XFixesGetCursorImage
        except (OSError, AttributeError):
            return False
        fn.restype, fn.argtypes = C.POINTER(CursorImage), [C.c_void_p]
        got = fn(self.dpy)
        if not got:
            return False
        name = got.contents.name or b""
        self.x.XFree(got)
        return any(w in name for w in (b"watch", b"wait", b"progress"))

    # the server undoes an XFixes hide when the connection closes, no guard needed
    def _fix(self, name):
        try:
            if self.fixes is None:
                self.fixes = C.CDLL("libXfixes.so.3")
            fn = getattr(self.fixes, name)
        except (OSError, AttributeError):
            return False
        fn.argtypes = [C.c_void_p, C.c_ulong]
        fn(self.dpy, self.root)
        self.x.XFlush(self.dpy)
        return True

    def hide_cursor(self):
        self.hiding = self._fix("XFixesHideCursor")
        return self.hiding

    def restore_cursor(self):
        if getattr(self, "hiding", False):
            self.hiding = False
            return self._fix("XFixesShowCursor")
        return True
