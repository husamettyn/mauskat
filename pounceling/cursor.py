"""Hides the system cursor with a transparent theme and brings it back in EVERY case.

A separate guard process watches the app and restores the theme whether the app
crashes or is killed. A login autostart entry is also left in case of a power cut.
"""
import configparser
import os
import select
import signal
import struct
import subprocess
import sys

BLANK = "pounceling-blank"
HERE = os.path.abspath(__file__)


def _dir(env, default):
    return os.environ.get(env) or os.path.expanduser(default)


CONFIG = lambda: _dir("XDG_CONFIG_HOME", "~/.config")
DATA = lambda: _dir("XDG_DATA_HOME", "~/.local/share")
STATE = lambda: os.path.join(CONFIG(), "pounceling", "previous-cursor")
RESCUE = lambda: os.path.join(CONFIG(), "autostart", "pounceling-cursor-rescue.desktop")

SHAPES = """default left_ptr arrow top_left_arrow pointer hand1 hand2 pointing_hand text xterm ibeam vertical-text
wait watch progress left_ptr_watch half-busy help question_arrow whats_this crosshair cross tcross cell
move fleur all-scroll size_all grab openhand grabbing closedhand dnd-move dnd-copy dnd-link dnd-none dnd-no-drop copy alias
no-drop not-allowed forbidden crossed_circle context-menu zoom-in zoom-out up-arrow
n-resize s-resize e-resize w-resize ne-resize nw-resize se-resize sw-resize ns-resize ew-resize nesw-resize nwse-resize
size_ver size_hor size_bdiag size_fdiag col-resize row-resize split_h split_v
top_side bottom_side left_side right_side top_left_corner top_right_corner bottom_left_corner bottom_right_corner
sb_v_double_arrow sb_h_double_arrow""".split()


def install_blank():
    root = os.path.join(DATA(), "icons", BLANK)
    cur = os.path.join(root, "cursors")
    os.makedirs(cur, exist_ok=True)
    with open(os.path.join(root, "index.theme"), "w") as f:
        f.write("[Icon Theme]\nName=Pounceling (transparent)\nComment=Used while Pounceling is running\n")
    size, n = 24, 24
    head = struct.pack("<4sIII", b"Xcur", 16, 0x10000, 1) + struct.pack("<III", 0xFFFD0002, size, 28)
    img = struct.pack("<IIIIIIIII", 36, 0xFFFD0002, size, 1, n, n, 0, 0, 50) + bytes(n * n * 4)
    with open(os.path.join(cur, SHAPES[0]), "wb") as f:
        f.write(head + img)
    for s in SHAPES[1:]:
        p = os.path.join(cur, s)
        if not os.path.lexists(p):
            os.symlink(SHAPES[0], p)


def current():
    """The theme the user chose, or an empty string if none was chosen."""
    c = configparser.ConfigParser(strict=False, interpolation=None)
    try:
        c.read(os.path.join(CONFIG(), "kcminputrc"))
        return c.get("Mouse", "cursorTheme", fallback="")
    except configparser.Error:
        return ""


def _apply(theme):
    """Writes the setting directly: plasma-apply-cursortheme does not list the transparent theme."""
    if not theme:
        return _forget() and _notify()
    cmd = ["kwriteconfig6", "--file", "kcminputrc", "--group", "Mouse", "--key", "cursorTheme"]
    cmd.append(theme)
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return _notify() and current() == theme


def _forget():
    """Removes our entry, line and all. A leftover "[$d]" marker would also override Plasma's own default."""
    path = os.path.join(CONFIG(), "kcminputrc")
    try:
        with open(path) as f:
            lines = f.read().splitlines()
        out, group = [], ""
        for ln in lines:
            if ln.startswith("["):
                group = ln.strip()
            if group == "[Mouse]" and ln.split("=")[0].strip() in ("cursorTheme", "cursorTheme[$d]"):
                continue
            out.append(ln)
        while out and out[-1].strip() in ("", "[Mouse]"):
            out.pop()
        with open(path + ".pounceling", "w") as f:
            f.write("\n".join(out) + ("\n" if out else ""))
        os.chmod(path + ".pounceling", os.stat(path).st_mode & 0o777)
        os.replace(path + ".pounceling", path)
    except OSError:
        return False
    return True


def _marked():
    """Delete marker left by an older version."""
    try:
        with open(os.path.join(CONFIG(), "kcminputrc")) as f:
            return os.path.exists(STATE()) and "cursorTheme[$d]" in f.read()
    except OSError:
        return False


def _notify():
    try:
        subprocess.run(["gdbus", "emit", "--session", "--object-path", "/KGlobalSettings",
                        "--signal", "org.kde.KGlobalSettings.notifyChange", "5", "0"],
                       check=True, capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def hide():
    """Returns the guard process on success."""
    now = current()
    os.makedirs(os.path.dirname(STATE()), exist_ok=True)
    if now != BLANK:
        with open(STATE(), "w") as f:
            f.write(now)
    install_blank()
    os.makedirs(os.path.dirname(RESCUE()), exist_ok=True)
    with open(RESCUE(), "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Pounceling cursor rescue\nNoDisplay=true\n"
                f'Exec=/usr/bin/python3 "{HERE}" restore\n')
    guard = subprocess.Popen(["/usr/bin/python3", HERE, "guard", str(os.getpid())], start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if not _apply(BLANK):
        restore()
        return None
    return guard


def restore():
    ok = True
    if current() == BLANK:
        try:
            with open(STATE()) as f:
                theme = f.read().strip()
        except OSError:
            theme = ""
        ok = _apply(theme) or _apply("")
    elif _marked():
        ok = _apply("")
    if ok and os.path.exists(RESCUE()):
        os.remove(RESCUE())
    return ok


def guard(pid):
    def bail(*_):
        restore()
        sys.exit(0)
    signal.signal(signal.SIGTERM, bail)
    signal.signal(signal.SIGINT, bail)
    try:
        fd = os.pidfd_open(pid)
        select.select([fd], [], [])
    except ProcessLookupError:
        pass
    restore()


if __name__ == "__main__":
    if sys.argv[1:2] == ["restore"]:
        sys.exit(0 if restore() else 1)
    if sys.argv[1:2] == ["guard"]:
        guard(int(sys.argv[2]))
