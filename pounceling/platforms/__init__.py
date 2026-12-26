"""Everything OS-specific lives in this package; the rest of the app knows nothing about the platform."""
import os
import sys

from ..i18n import tr


class Unsupported(RuntimeError):
    pass


def pick():
    """Picks the right backend. POUNCELING_PLATFORM forces one: windows, macos, kde, gnome, x11."""
    want = os.environ.get("POUNCELING_PLATFORM", "")
    if not want:
        if sys.platform == "win32":
            want = "windows"
        elif sys.platform == "darwin":
            want = "macos"
        else:
            desktop = ":".join(os.environ.get(k, "") for k in ("XDG_CURRENT_DESKTOP", "XDG_SESSION_DESKTOP",
                                                               "DESKTOP_SESSION")).upper().strip(":")
            if not os.environ.get("WAYLAND_DISPLAY"):
                want = "x11"
            elif "KDE" in desktop or "PLASMA" in desktop or os.environ.get("KDE_FULL_SESSION"):
                want = "kde"
            elif "GNOME" in desktop:
                want = "gnome"
            else:
                raise Unsupported(tr("This Wayland desktop does not share the cursor position. "
                                     "Use KDE, GNOME or an X11 session."))
    if want == "windows":
        from .windows import Windows as B
    elif want == "macos":
        from .macos import MacOS as B
    elif want == "kde":
        from .kde import KDE as B
    elif want == "gnome":
        from .gnome import Gnome as B
    elif want == "x11":
        from .x11 import X11 as B
    else:
        raise Unsupported(f"Unknown platform: {want}")
    return B
