"""Puts Mauskat's dot cursor theme in place of the user's own and brings theirs back in EVERY case.

The theme setting lives in a different place on every desktop: kcminputrc (KDE), gsettings (GNOME, Cinnamon,
MATE) or xfconf (Xfce). Running X clients (an X11 session, or Xwayland apps) keep the cursors they already
loaded, so those are swapped by name through XFixes as well.

What was there before is written down first. A separate guard process waits for the app and restores
everything however it ends (normal exit, crash, SIGKILL); a login autostart entry covers a power cut.
The guard also holds the X connection, so an X error can never take the app down.

Standard library only: the guard and the autostart entry run this file directly.
"""
import configparser
import ctypes as C
import fcntl
import json
import os
import select
import shutil
import signal
import subprocess
import sys

PREFIX = "mauskat-"                     # every theme Mauskat installs starts with this
LEGACY = "mauskat-blank"                # the transparent theme of older versions
HERE = os.path.abspath(__file__)


def _dir(env, default):
    return os.environ.get(env) or os.path.expanduser(default)


CONFIG = lambda: _dir("XDG_CONFIG_HOME", "~/.config")
DATA = lambda: _dir("XDG_DATA_HOME", "~/.local/share")
ICONS = lambda: os.path.join(DATA(), "icons")
STATE = lambda: os.path.join(CONFIG(), "mauskat", "pointer.json")
LOCK = lambda: os.path.join(CONFIG(), "mauskat", "pointer.lock")
OLD_STATE = lambda: os.path.join(CONFIG(), "mauskat", "previous-cursor")
RESCUE = lambda: os.path.join(CONFIG(), "autostart", "mauskat-cursor-rescue.desktop")


def ours(theme):
    return bool(theme) and theme.startswith(PREFIX)


def _run(*cmd, ok=(0,)):
    """Output of a command, or None if it failed or is missing."""
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode in ok else None


# -- where desktops keep the cursor theme --------------------------------------------------------------------
# read() -> (is it set, value); write(value or None) -> success. None means "not set": the desktop default.
class Kde:
    key = "kde"

    @staticmethod
    def path():
        return os.path.join(CONFIG(), "kcminputrc")

    def read(self):
        c = configparser.ConfigParser(strict=False, interpolation=None)
        c.optionxform = str
        try:
            c.read(self.path())
            v = c.get("Mouse", "cursorTheme", fallback=None)
        except configparser.Error:
            v = None
        return v is not None, v or ""

    def write(self, theme):
        if theme:
            ok = _run("kwriteconfig6", "--notify", "--file", "kcminputrc", "--group", "Mouse",
                      "--key", "cursorTheme", theme) is not None
        else:
            ok = self._forget()
        self._notify()
        return ok and self.read()[1] == (theme or "")

    def snapshot(self):
        try:
            with open(self.path()) as f:
                return f.read()
        except FileNotFoundError:
            return None
        except OSError:
            return ""

    @staticmethod
    def _parse(text):
        c = configparser.ConfigParser(strict=False, interpolation=None)
        c.optionxform = str
        try:
            c.read_string(text or "")
        except configparser.Error:
            return None
        return {s: dict(c[s]) for s in c.sections()}

    def put_back(self, before):
        """After the theme is restored, the file itself goes back byte for byte (KConfig sorts keys when
        it writes), unless something else in it changed while Mauskat ran."""
        now = self.snapshot()
        if now is None or before == now or self._parse(now) != self._parse(before or ""):
            return
        try:
            if before is None:
                os.remove(self.path())
                return
            with open(self.path() + ".mauskat", "w") as f:
                f.write(before)
            os.chmod(self.path() + ".mauskat", os.stat(self.path()).st_mode & 0o777)
            os.replace(self.path() + ".mauskat", self.path())
        except OSError:
            pass

    def _forget(self):
        """Removes the entry, line and all. "kwriteconfig6 --delete" leaves a "[$d]" marker that would also
        mask Plasma's own default theme."""
        path = self.path()
        try:
            with open(path) as f:
                lines = f.read().splitlines()
        except FileNotFoundError:
            return True
        except OSError:
            return False
        out, group = [], ""
        for ln in lines:
            if ln.startswith("["):
                group = ln.strip()
            if group == "[Mouse]" and ln.split("=")[0].strip() in ("cursorTheme", "cursorTheme[$d]"):
                continue
            out.append(ln)
        while out and out[-1].strip() in ("", "[Mouse]"):
            out.pop()
        try:
            with open(path + ".mauskat", "w") as f:
                f.write("\n".join(out) + ("\n" if out else ""))
            os.chmod(path + ".mauskat", os.stat(path).st_mode & 0o777)
            os.replace(path + ".mauskat", path)
        except OSError:
            return False
        return True

    @staticmethod
    def _notify():
        """KWin reloads on the KGlobalSettings signal; KConfigWatcher users (the GTK settings sync) on the other."""
        _run("gdbus", "emit", "--session", "--object-path", "/KGlobalSettings",
             "--signal", "org.kde.KGlobalSettings.notifyChange", "5", "0")
        _run("gdbus", "emit", "--session", "--object-path", "/kcminputrc", "--signal",
             "org.kde.kconfig.notify.ConfigChanged", "{'Mouse': [b'cursorTheme']}")

    def marked(self):
        """Delete marker left by an older version."""
        try:
            with open(self.path()) as f:
                return "cursorTheme[$d]" in f.read()
        except OSError:
            return False


class GSettings:
    """GNOME, Cinnamon, MATE and Budgie: applied live by the shell and by GTK."""

    def __init__(self, key, schema, name="cursor-theme"):
        self.key, self.schema, self.name = key, schema, name

    def available(self):
        return _run("gsettings", "get", self.schema, self.name) is not None

    def _dconf(self):
        """Whether the user set the key, if the backend can tell (dconf, or the keyfile backend)."""
        backend = os.environ.get("GSETTINGS_BACKEND", "dconf")
        if backend == "keyfile":
            c = configparser.ConfigParser(strict=False, interpolation=None)
            try:
                c.read(os.path.join(CONFIG(), "glib-2.0", "settings", "keyfile"))
            except configparser.Error:
                return None
            return c.has_option(self.schema.replace(".", "/"), self.name)
        if backend != "dconf":
            return None
        v = _run("dconf", "read", "/" + self.schema.replace(".", "/") + "/" + self.name)
        return None if v is None else bool(v)

    def read(self):
        v = _run("gsettings", "get", self.schema, self.name)
        if v is None:
            return False, ""
        v = v.strip("'\"")
        is_set = self._dconf()
        return (True if is_set is None else is_set), v

    def write(self, theme):
        if theme:
            ok = _run("gsettings", "set", self.schema, self.name, theme) is not None
        else:
            ok = _run("gsettings", "reset", self.schema, self.name) is not None
        return ok


class Xfconf:
    key = "xfce"

    def available(self):
        return shutil.which("xfconf-query") is not None

    def read(self):
        v = _run("xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName")
        return v is not None, v or ""

    def write(self, theme):
        if theme:
            return _run("xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName", "-n", "-t", "string",
                        "-s", theme) is not None
        return _run("xfconf-query", "-c", "xsettings", "-p", "/Gtk/CursorThemeName", "-r") is not None


STORES = {"kde": Kde(), "gnome": GSettings("gnome", "org.gnome.desktop.interface"),
          "cinnamon": GSettings("cinnamon", "org.cinnamon.desktop.interface"),
          "mate": GSettings("mate", "org.mate.peripherals-mouse"), "xfce": Xfconf()}


def desktop_stores():
    """Stores the current X11 desktop reads its cursor theme from."""
    d = ":".join(os.environ.get(k, "") for k in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP", "DESKTOP_SESSION")).upper()
    if "KDE" in d or "PLASMA" in d:
        return ["kde"]
    if "CINNAMON" in d:
        return ["cinnamon", "gnome"]
    if "MATE" in d:
        return ["mate", "gnome"]
    if "XFCE" in d:
        return ["xfce"]
    if any(n in d for n in ("GNOME", "UNITY", "BUDGIE", "PANTHEON", "UBUNTU")):
        return ["gnome"]
    return []


# -- state ----------------------------------------------------------------------------------------------------
def load():
    try:
        with open(STATE()) as f:
            st = json.load(f)
        return st if isinstance(st, dict) else {}
    except (OSError, ValueError):
        return {}


def _save(st):
    os.makedirs(os.path.dirname(STATE()), exist_ok=True)
    with open(STATE() + ".tmp", "w") as f:
        json.dump(st, f, indent=1)
    os.replace(STATE() + ".tmp", STATE())


class Locked:
    """One apply or restore at a time: a guard of a killed run may still be restoring while a new run starts."""

    def __enter__(self):
        os.makedirs(os.path.dirname(LOCK()), exist_ok=True)
        self.f = open(LOCK(), "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def token(pid):
    """Names one process for good: a pid alone may belong to someone else after a crash or a reboot."""
    try:
        with open("/proc/sys/kernel/random/boot_id") as f:
            boot = f.read().strip()
        with open(f"/proc/{pid}/stat") as f:
            start = f.read().rsplit(")", 1)[1].split()[19]
    except (OSError, IndexError):
        return f"?:{pid}"
    return f"{boot}:{pid}:{start}"


def alive(owner):
    """Is the run that wrote the state still there?"""
    if not owner:
        return False
    try:
        pid = int(owner.split(":")[1])
    except (IndexError, ValueError):
        return False
    return token(pid) == owner


def _legacy_previous():
    try:
        with open(OLD_STATE()) as f:
            return f.read().strip()
    except OSError:
        return ""


def python():
    return "/usr/bin/python3" if os.path.exists("/usr/bin/python3") else sys.executable


def apply(theme, stores, x11=False, folder=None):
    """Switches every store in `stores` (and running X clients if x11) to `theme`.
    Returns the guard process, or None if nothing could be switched (then everything is as before)."""
    with Locked():
        return _apply(theme, stores, x11, folder)


def _apply(theme, stores, x11, folder):
    st = load()
    before = st.get("stores", {})
    for key in stores:
        if key in before:
            continue                     # left over from a run that crashed: the user's value is already saved
        is_set, value = STORES[key].read()
        if ours(value):                  # ours, but nothing written down: an older version's leftovers
            value = _legacy_previous() if value == LEGACY else ""
            is_set = bool(value)
        before[key] = [is_set, value]
    x11 = bool(x11 and os.environ.get("DISPLAY"))
    if "kde" in stores and "kde_file" not in st:
        st["kde_file"] = STORES["kde"].snapshot()
    st = dict(st, owner=token(os.getpid()), theme=theme, folder=folder or os.path.join(ICONS(), theme), stores=before, x11=x11,
              display=os.environ.get("DISPLAY", ""), x_theme=st.get("x_theme"))
    if x11 and st["x_theme"] is None:
        now = x_theme()                  # what X clients load from, before anything changes
        st["x_theme"] = "" if ours(now) else now
    _save(st)
    os.makedirs(os.path.dirname(RESCUE()), exist_ok=True)
    with open(RESCUE(), "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Mauskat cursor rescue\nNoDisplay=true\n"
                f'Exec={python()} "{HERE}" restore\n')
    guard = subprocess.Popen([python(), HERE, "guard", str(os.getpid())], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    done = [STORES[k].write(theme) for k in stores]
    if not any(done) and not x11:
        _restore(None, os.getpid(), False)
        guard.terminate()
        return None
    prune(theme)
    return guard


def stop(guard, wait=3.0):
    """Asks the guard to restore and waits for it; restores here too in case the guard is gone."""
    if guard and guard.poll() is None:
        guard.terminate()
        try:
            guard.wait(wait)
        except subprocess.TimeoutExpired:
            pass
    return restore(owner=os.getpid())


def restore(x=None, owner=None, force=False):
    """Puts back what was there before. Values the user changed in the meantime are left alone.
    owner: the pid on whose behalf this runs. The state of another run that is still alive is left alone,
    unless force (the manual --restore-cursor)."""
    with Locked():
        return _restore(x, owner, force)


def _restore(x, owner, force):
    st = load()
    if st and not force and alive(st.get("owner")) and st.get("owner") != token(owner or -1):
        return True                      # a newer run took over; its own guard restores it
    ok = True
    for key, (is_set, value) in st.get("stores", {}).items():
        store = STORES.get(key)
        if store is None:
            continue
        now = store.read()[1]
        if ours(now):
            ok = (store.write(value if is_set else None) or store.write(None)) and ok
            if key == "kde" and "kde_file" in st:
                store.put_back(st["kde_file"])
    if st.get("x11"):
        try:
            (x or XCursors(st)).restore()
        except (OSError, RuntimeError):
            pass                         # no X server any more: nothing to put back there
    # older versions: the transparent theme with the old state file
    kde = STORES["kde"]
    now = kde.read()[1]
    if now == LEGACY:
        ok = (kde.write(_legacy_previous()) or kde.write(None)) and ok
    elif os.path.exists(OLD_STATE()) and kde.marked():
        ok = kde.write(None) and ok
    if ok:
        for p in (STATE(), OLD_STATE(), RESCUE()):
            if os.path.exists(p):
                os.remove(p)
    return ok


def in_use():
    """Mauskat themes some store still points at."""
    out = {STORES[k].read()[1] for k in ("kde",)}
    st = load()
    out.add(st.get("theme", ""))
    for key, store in STORES.items():
        if key != "kde" and key in st.get("stores", {}):
            out.add(store.read()[1])
    return {t for t in out if ours(t)}


def prune(keep):
    """Removes Mauskat themes of older versions that nothing uses any more."""
    try:
        names = os.listdir(ICONS())
    except OSError:
        return
    busy = in_use() | {keep}
    for n in names:
        if ours(n) and n not in busy and ".tmp" not in n:
            shutil.rmtree(os.path.join(ICONS(), n), ignore_errors=True)


# -- running X clients ----------------------------------------------------------------------------------------
class Image(C.Structure):
    _fields_ = [("version", C.c_uint), ("size", C.c_uint), ("width", C.c_uint), ("height", C.c_uint),
                ("xhot", C.c_uint), ("yhot", C.c_uint), ("delay", C.c_uint), ("pixels", C.c_void_p)]


class Images(C.Structure):
    _fields_ = [("nimage", C.c_int), ("images", C.POINTER(C.POINTER(Image))), ("name", C.c_char_p)]


class AnimFrame(C.Structure):
    _fields_ = [("cursor", C.c_ulong), ("delay", C.c_ulong)]


class XCursors:
    """Swaps the cursors running X clients already loaded, by name, and swaps back.

    X clients name the cursors they load from a theme (left_ptr, xterm, ...). XFixes can replace every cursor
    of a name, in every client, at once. Each replacement carries the same name, so it can be swapped back
    the same way, and so a busy cursor still reads as "watch" or "progress" to whoever asks."""

    def __init__(self, st):
        P, U = C.c_void_p, C.c_ulong
        try:
            x = self.x = C.CDLL("libX11.so.6")
            self.xc = C.CDLL("libXcursor.so.1")
            self.xf = C.CDLL("libXfixes.so.3")
            self.xr = C.CDLL("libXrender.so.1")
        except OSError as e:
            raise RuntimeError(str(e))
        x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = P, [C.c_char_p]
        x.XCloseDisplay.argtypes = [P]
        x.XDefaultRootWindow.restype, x.XDefaultRootWindow.argtypes = U, [P]
        x.XInternAtom.restype, x.XInternAtom.argtypes = U, [P, C.c_char_p, C.c_int]
        x.XFlush.argtypes = x.XSync.argtypes = x.XPending.argtypes = x.XConnectionNumber.argtypes = [P]
        x.XSync.argtypes = [P, C.c_int]
        x.XNextEvent.argtypes = [P, P]
        x.XFreeCursor.argtypes = [P, U]
        x.XSetErrorHandler.restype, x.XSetErrorHandler.argtypes = P, [P]
        x.XSetIOErrorHandler.restype, x.XSetIOErrorHandler.argtypes = P, [P]
        xc, xf = self.xc, self.xf
        xc.XcursorGetTheme.restype, xc.XcursorGetTheme.argtypes = C.c_char_p, [P]
        xc.XcursorSetTheme.argtypes = [P, C.c_char_p]
        xc.XcursorGetDefaultSize.argtypes = [P]
        xc.XcursorLibraryLoadCursor.restype, xc.XcursorLibraryLoadCursor.argtypes = U, [P, C.c_char_p]
        xc.XcursorFilenameLoadImages.restype = C.POINTER(Images)
        xc.XcursorFilenameLoadImages.argtypes = [C.c_char_p, C.c_int]
        xc.XcursorImagesDestroy.argtypes = [C.POINTER(Images)]
        xc.XcursorImageLoadCursor.restype, xc.XcursorImageLoadCursor.argtypes = U, [P, C.POINTER(Image)]
        xf.XFixesQueryExtension.argtypes = [P, C.POINTER(C.c_int), C.POINTER(C.c_int)]
        xf.XFixesSetCursorName.argtypes = [P, U, C.c_char_p]
        xf.XFixesChangeCursorByName.argtypes = [P, U, C.c_char_p]
        xf.XFixesSelectCursorInput.argtypes = [P, U, U]
        self.xr.XRenderCreateAnimCursor.restype = U
        self.xr.XRenderCreateAnimCursor.argtypes = [P, C.c_int, C.POINTER(AnimFrame)]
        self.st = st
        # Xlib ends the process on any error by default; X errors here only mean "that cursor is gone".
        self._quiet = C.CFUNCTYPE(C.c_int, P, P)(lambda *_: 0)
        x.XSetErrorHandler(C.cast(self._quiet, P))
        self.dpy = x.XOpenDisplay((st.get("display") or os.environ.get("DISPLAY", "")).encode() or None)
        if not self.dpy:
            raise RuntimeError("no X display")
        base, err = C.c_int(), C.c_int()
        if not xf.XFixesQueryExtension(self.dpy, C.byref(base), C.byref(err)):
            raise RuntimeError("no XFixes")
        self.notify = base.value + 1             # XFixesCursorNotify
        self.root = x.XDefaultRootWindow(self.dpy)
        self.mine, self.done = {}, set()
        self.event = (C.c_long * 24)()

    def fd(self):
        return self.x.XConnectionNumber(self.dpy)

    def _names(self):
        folder = os.path.join(self.st.get("folder", ""), "cursors")
        try:
            return {n: os.path.join(folder, n) for n in os.listdir(folder)}
        except OSError:
            return {}

    def _load(self, path, name):
        """One cursor from a theme file, animated if the file is, with every part named."""
        imgs = self.xc.XcursorFilenameLoadImages(path.encode(), self.xc.XcursorGetDefaultSize(self.dpy))
        if not imgs:
            return 0
        try:
            n = imgs.contents.nimage
            parts = [self.xc.XcursorImageLoadCursor(self.dpy, imgs.contents.images[i]) for i in range(n)]
            for p in parts:
                self.xf.XFixesSetCursorName(self.dpy, p, name)
            if n == 1:
                return parts[0]
            frames = (AnimFrame * n)(*[AnimFrame(p, imgs.contents.images[i].contents.delay) for i, p in enumerate(parts)])
            anim = self.xr.XRenderCreateAnimCursor(self.dpy, n, frames)
            self.xf.XFixesSetCursorName(self.dpy, anim, name)
            for p in parts:
                self.x.XFreeCursor(self.dpy, p)   # the animation holds them
            return anim
        finally:
            self.xc.XcursorImagesDestroy(imgs)

    def apply(self):
        """Replaces every named cursor, then keeps watching for clients that load new ones."""
        for name, path in self._names().items():
            c = self._load(path, name.encode())
            if c:
                self.mine[name] = c
                self.xf.XFixesChangeCursorByName(self.dpy, c, name.encode())
        self.xf.XFixesSelectCursorInput(self.dpy, self.root, 1)     # XFixesDisplayCursorNotifyMask
        self.x.XSync(self.dpy, 0)

    def pump(self):
        """A new cursor is on screen: if a client loaded it from the old theme, swap it by name.
        Swapping a name that already shows ours changes nothing on screen."""
        x = self.x
        while x.XPending(self.dpy):
            x.XNextEvent(self.dpy, self.event)
            if self.event[0] & 0xFFFFFFFF != self.notify:
                continue
            # XFixesCursorNotifyEvent: type, serial, send_event, display, window, subtype, cursor_serial, timestamp, name
            serial, atom = self.event[6] & 0xFFFFFFFF, self.event[8]
            if serial in self.done or not atom:
                continue
            self.done.add(serial)
            x.XGetAtomName.restype, x.XGetAtomName.argtypes = C.c_void_p, [C.c_void_p, C.c_ulong]
            p = x.XGetAtomName(self.dpy, atom)
            if not p:
                continue
            name = C.string_at(p).decode(errors="replace")
            x.XFree.argtypes = [C.c_void_p]
            x.XFree(p)
            if name in self.mine:
                self.xf.XFixesChangeCursorByName(self.dpy, self.mine[name], name.encode())
                x.XFlush(self.dpy)

    def restore(self):
        """Every name back to the theme X clients used before, named again so the next swap finds it."""
        self.xf.XFixesSelectCursorInput(self.dpy, self.root, 0)
        theme = self.st.get("x_theme")
        if theme is not None:
            self.xc.XcursorSetTheme(self.dpy, theme.encode() if theme else None)
        mapping = self._names()
        for name, path in mapping.items():
            target = os.path.basename(os.path.realpath(path))
            c = 0
            for n in (name, target, "left_ptr"):
                c = self.xc.XcursorLibraryLoadCursor(self.dpy, n.encode())
                if c:
                    break
            if c:
                self.xf.XFixesSetCursorName(self.dpy, c, name.encode())
                self.xf.XFixesChangeCursorByName(self.dpy, c, name.encode())
        self.x.XSync(self.dpy, 0)
        self.mine = {}

    def close(self):
        if self.dpy:
            self.x.XCloseDisplay(self.dpy)
            self.dpy = None


def x_theme():
    """The theme X clients load from, as libXcursor sees it, or "" for its default."""
    try:
        xc = C.CDLL("libXcursor.so.1")
        x = C.CDLL("libX11.so.6")
    except OSError:
        return ""
    x.XOpenDisplay.restype, x.XOpenDisplay.argtypes = C.c_void_p, [C.c_char_p]
    x.XCloseDisplay.argtypes = [C.c_void_p]
    xc.XcursorGetTheme.restype, xc.XcursorGetTheme.argtypes = C.c_char_p, [C.c_void_p]
    dpy = x.XOpenDisplay(None)
    if not dpy:
        return ""
    try:
        t = xc.XcursorGetTheme(dpy)
        return (t or b"").decode(errors="replace")
    finally:
        x.XCloseDisplay(dpy)


# -- the guard process ----------------------------------------------------------------------------------------
def guard(pid):
    """Waits for the app; swaps the cursors of running X clients while it lives; restores everything after."""
    x = None
    me = token(pid)

    def bail(*_):
        with Locked():
            st = load()
            if not st or st.get("owner") in (me, None) or not alive(st.get("owner")):
                _restore(x, None, True)
        os._exit(0)
    signal.signal(signal.SIGTERM, bail)
    signal.signal(signal.SIGINT, bail)
    signal.signal(signal.SIGHUP, signal.SIG_IGN)
    try:
        fd = os.pidfd_open(pid)
    except ProcessLookupError:
        bail()
    st = load()
    if st.get("x11"):
        def lost(_dpy):
            """The X server went away (Xwayland restarted): keep guarding without it. Never returns."""
            nonlocal x
            x = None
            select.select([fd], [], [])
            bail()
        on_lost = C.CFUNCTYPE(C.c_int, C.c_void_p)(lost)          # lives as long as this function
        try:
            x = XCursors(st)
            x.x.XSetIOErrorHandler(C.cast(on_lost, C.c_void_p))
            x.apply()
        except (OSError, RuntimeError):
            x = None
    while True:
        r, _, _ = select.select([fd] + ([x.fd()] if x else []), [], [])
        if fd in r:
            break
        if x:
            x.pump()
    bail()


if __name__ == "__main__":
    if sys.argv[1:2] == ["restore"]:
        sys.exit(0 if restore(force="--force" in sys.argv) else 1)
    if sys.argv[1:2] == ["guard"]:
        guard(int(sys.argv[2]))
