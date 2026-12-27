"""The dot cursor: a complete theme, the click point on the dot, a morph that starts from the plain dot,
and the user's own cursor back however Mauskat ends.

Nothing here touches the running desktop: every test works in its own config folder, without a session
bus (gdbus is replaced by a stub) and without an X display."""
import os
import shutil
import signal
import struct
import subprocess
import sys
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtGui import QGuiApplication

APP = QGuiApplication.instance() or QGuiApplication([])
from mauskat import cursor, pointer

# Every name breeze_cursors ships (Plasma 6), and the CSS names every toolkit asks for.
BREEZE = """00000000000000020006000e7e9ffc3f 00008160000006810000408080010102 03b6e0fcb3499374a867c041f52298f0
08e8e1c95fe2fc01f976f1e063a24ccd 1081e37283d90000800003c07f3ef6bf 3085a0e285430894940527032f8b26df
3ecb610c1bf2410f44200f48c40d3599 4498f0e0c1937ffe01fd06f973665830 5c6cd98b3f3ebcb1f9c7f1c204630408
6407b0e94181790501fd1e167b474872 640fb0e74195791501fd1ed57b41487f 9081237383d90e509aa00f00170e968f
9d800788f1b08800ae810202380a0822 a2a266d0498c3104214a47bd64ab0fc8 b66166c04f8c3109214a4fbd64a50fc8
d9ce0ab605698f320427677b458ad60b e29285e634086352946a0e7090d73106 fcf21c00b30f7e3f83fe0dfd12e71cff
alias all-scroll arrow bottom_left_corner bottom_right_corner bottom_side cell center_ptr circle closedhand
col-resize color-picker context-menu copy cross crossed_circle crosshair default dnd-copy dnd-move dnd-no-drop
dnd-none down-arrow draft e-resize ew-resize fleur forbidden grab grabbing h_double_arrow half-busy hand1 hand2
help ibeam left-arrow left_ptr left_ptr_help left_ptr_watch left_side link move n-resize ne-resize nesw-resize
no-drop not-allowed ns-resize nw-resize nwse-resize openhand pencil pirate plus pointer pointing_hand progress
question_arrow right-arrow right_ptr right_side row-resize s-resize sb_h_double_arrow sb_v_double_arrow se-resize
size-bdiag size-fdiag size-hor size-ver size_all size_bdiag size_fdiag size_hor size_ver split_h split_v
sw-resize tcross text top_left_arrow top_left_corner top_right_corner top_side up-arrow v_double_arrow
vertical-text w-resize wait watch wayland-cursor whats_this x-cursor xterm zoom-in zoom-out""".split()
CSS = """default context-menu help pointer progress wait cell crosshair text vertical-text alias copy move no-drop
not-allowed grab grabbing all-scroll col-resize row-resize n-resize e-resize s-resize w-resize ne-resize nw-resize
se-resize sw-resize ew-resize ns-resize nesw-resize nwse-resize zoom-in zoom-out""".split()
X11 = """X_cursor arrow bd_double_arrow bottom_left_corner bottom_right_corner bottom_side circle cross crosshair
diamond_cross dotbox double_arrow draped_box fd_double_arrow fleur hand1 hand2 icon left_ptr left_side ll_angle
lr_angle pencil pirate plus question_arrow right_ptr right_side sb_down_arrow sb_h_double_arrow sb_left_arrow
sb_right_arrow sb_up_arrow sb_v_double_arrow target tcross top_left_arrow top_left_corner top_right_corner top_side
ul_angle ur_angle watch xterm""".split()


def alpha_centre(w, h, px):
    """Centre of the opaque pixels, weighted by alpha."""
    sx = sy = total = 0
    for i in range(w * h):
        a = px[4 * i + 3]
        sx, sy, total = sx + a * (i % w + .5), sy + a * (i // w + .5), total + a
    return sx / total, sy / total


class Theme(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="mauskat-theme-")
        cls.folder = pointer.build_theme(cls.tmp, "mauskat-dot-test")
        cls.files = {}
        for shape in pointer.DRAWN:
            with open(os.path.join(cls.folder, "cursors", shape), "rb") as f:
                cls.files[shape] = pointer.read_xcursor(f.read())

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def frames(self, shape, size):
        return [i for i in self.files[shape] if i[0] == size]

    def test_every_name_resolves_to_a_painted_shape(self):
        cur = os.path.join(self.folder, "cursors")
        for name in set(BREEZE) | set(CSS) | set(X11) | set(pointer.names()):
            with self.subTest(name):
                path = os.path.join(cur, name)
                self.assertTrue(os.path.isfile(path), "missing")
                target = os.path.realpath(path)
                self.assertEqual(os.path.dirname(target), os.path.realpath(cur))
                self.assertIn(os.path.basename(target), pointer.DRAWN)
                self.assertFalse(os.path.islink(target))

    def test_aliases_point_at_the_right_family(self):
        n = pointer.names()
        for name, shape in (("left_ptr", "default"), ("hand2", "pointer"), ("xterm", "text"), ("watch", "wait"),
                            ("left_ptr_watch", "progress"), ("forbidden", "not-allowed"), ("fleur", "move"),
                            ("size_ver", "ns-resize"), ("size_hor", "ew-resize"), ("size_bdiag", "nesw-resize"),
                            ("size_fdiag", "nwse-resize"), ("closedhand", "grabbing"), ("openhand", "grab"),
                            ("split_h", "col-resize"), ("dnd-copy", "copy"), ("link", "alias"),
                            ("whats_this", "help"), ("top_left_corner", "nwse-resize")):
            self.assertEqual(n[name], shape, name)

    def test_every_size_and_frame_is_there(self):
        for shape, images in self.files.items():
            with self.subTest(shape):
                self.assertEqual(sorted({i[0] for i in images}), sorted(pointer.SIZES))
                for size in pointer.SIZES:
                    fr = self.frames(shape, size)
                    self.assertEqual(len(fr), len(pointer.frames(shape)))
                    self.assertEqual(len({(w, h, hx, hy) for _, w, h, hx, hy, _, _ in fr}), 1, "frames must line up")
                    self.assertLessEqual(fr[0][1], 2 * size)

    def test_nothing_is_cut_off(self):
        """No shape reaches the edge of its canvas in any frame."""
        size, seen = 96, 0
        for shape in pointer.DRAWN:
            for t, _ in pointer.frames(shape):
                img, _ = pointer.render(shape, t, size)
                end = img.width() - 1
                edge = max(img.pixelColor(*at).alpha() for i in range(end + 1) for at in ((i, 0), (i, end), (0, i), (end, i)))
                self.assertLess(edge, 9, (shape, round(t, 2)))
                seen += 1
        self.assertGreater(seen, 200)

    def test_hot_spot_is_the_centre_of_the_dot(self):
        """The click point is the middle of the dot for every shape, at every size."""
        for shape in pointer.DRAWN:
            for size in pointer.SIZES:
                with self.subTest(shape=shape, size=size):
                    _, w, h, hx, hy, _, px = self.frames(shape, size)[0]
                    if shape in pointer.LOOPS:            # the dot sits still in the middle of the spinner
                        r = round(pointer.DOT * size / 24)
                        for k in range(1, r + 1):
                            for dx, dy in ((k, 0), (0, k)):
                                a = px[4 * ((hy - dy) * w + hx - dx) + 3]
                                b = px[4 * ((hy + dy) * w + hx + dx) + 3]
                                self.assertLessEqual(abs(a - b), 2)
                        continue
                    cx, cy = alpha_centre(w, h, px)       # first frame: the plain dot (or the settling dot)
                    self.assertAlmostEqual(cx, hx + .5, delta=.05)
                    self.assertAlmostEqual(cy, hy + .5, delta=.05)

    def test_symmetric_shapes_keep_the_hot_spot_in_the_middle(self):
        for shape in ("default", "pointer", "text", "move", "grabbing", "not-allowed", "cell", "crosshair",
                      "ns-resize", "ew-resize", "col-resize", "row-resize", "nesw-resize", "nwse-resize"):
            for size in pointer.SIZES:
                with self.subTest(shape=shape, size=size):
                    _, w, h, hx, hy, _, px = self.frames(shape, size)[-1]
                    cx, cy = alpha_centre(w, h, px)
                    self.assertAlmostEqual(cx, hx + .5, delta=.12)
                    self.assertAlmostEqual(cy, hy + .5, delta=.12)

    def test_morph_starts_from_the_plain_dot(self):
        """The first frame of every shape is exactly the resting default dot, so no change of shape jumps."""
        for size in pointer.SIZES:
            _, w, h, hx, hy, _, dot = self.frames("default", size)[-1]
            plain = self.crop(w, h, hx, hy, dot, 6 * size // 24 + 2)
            for shape in pointer.DRAWN:
                if shape in pointer.LOOPS or shape == "default":
                    continue
                with self.subTest(shape=shape, size=size):
                    _, w2, h2, hx2, hy2, _, px = self.frames(shape, size)[0]
                    self.assertEqual(self.crop(w2, h2, hx2, hy2, px, 6 * size // 24 + 2), plain)
                    self.assertEqual(self.opaque(w2, h2, px), self.opaque(w, h, dot))

    @staticmethod
    def crop(w, h, hx, hy, px, r):
        out = b""
        for y in range(hy - r, hy + r + 1):
            for x in range(hx - r, hx + r + 1):
                out += px[4 * (y * w + x):4 * (y * w + x) + 4] if 0 <= x < w and 0 <= y < h else b"\0\0\0\0"
        return out

    @staticmethod
    def opaque(w, h, px):
        return sum(1 for i in range(w * h) if px[4 * i + 3])

    def test_morph_plays_once_and_loops_keep_turning(self):
        for shape in pointer.DRAWN:
            with self.subTest(shape):
                delays = [i[5] for i in self.frames(shape, 24)]
                if shape in pointer.LOOPS:
                    self.assertEqual(set(delays), {pointer.SPIN_MS})
                else:
                    self.assertEqual(delays[-1], pointer.HOLD_MS)
                    self.assertLess(pointer.HOLD_MS, 2 ** 31)          # read as a positive int everywhere
                    self.assertLessEqual(sum(delays[:-1]), 160)
                    self.assertTrue(all(0 < d < 40 for d in delays[:-1]))

    def test_morph_has_no_jumps(self):
        """Neighbouring frames differ a little, never all at once."""
        for shape in pointer.DRAWN:
            fr = self.frames(shape, 48)
            for a, b in zip(fr, fr[1:]):
                diff = sum(abs(p - q) for p, q in zip(a[6][3::4], b[6][3::4])) / 255
                self.assertLess(diff, .8 * self.opaque(a[1], a[2], a[6]) + 60, shape)

    def test_premultiplied(self):
        for shape in ("default", "not-allowed"):
            px = self.frames(shape, 48)[-1][6]
            for i in range(0, len(px), 4):
                b, g, r, a = px[i:i + 4]
                self.assertLessEqual(max(r, g, b), a)

    def test_a_second_build_reuses_the_theme(self):
        before = os.stat(os.path.join(self.folder, "cursors", "default")).st_mtime_ns
        pointer.build_theme(self.tmp, "mauskat-dot-test")
        self.assertEqual(before, os.stat(os.path.join(self.folder, "cursors", "default")).st_mtime_ns)


class WindowsFiles(unittest.TestCase):
    def test_cur_and_ani(self):
        for cid, shape in pointer.WIN_IDS.items():
            data, ext = pointer.win_cursor(shape)
            with self.subTest(shape):
                if ext == ".ani":
                    self.assertEqual(data[:4] + data[8:12], b"RIFFACON")
                    self.assertEqual(struct.unpack_from("<I", data, 4)[0], len(data) - 8)
                    self.assertEqual(data.count(b"icon"), pointer.SPIN)
                    continue
                reserved, kind, n = struct.unpack_from("<HHH", data)
                self.assertEqual((reserved, kind, n), (0, 2, len(pointer.WIN_SIZES)))
                for i, side in enumerate(pointer.WIN_SIZES):
                    w, h, _, _, hx, hy, size, at = struct.unpack_from("<BBBBHHII", data, 6 + 16 * i)
                    self.assertEqual((w or 256, h or 256), (side, side))
                    head = struct.unpack_from("<IiiHH", data, at)
                    self.assertEqual(head, (40, side, 2 * side, 1, 32))
                    self.assertLessEqual(at + size, len(data))
                    rows = data[at + 40:at + 40 + 4 * side * side]          # BGRA, bottom-up
                    px = b"".join(rows[4 * side * (side - 1 - y):4 * side * (side - y)] for y in range(side))
                    if shape in ("default", "pointer", "text", "move", "not-allowed", "crosshair"):
                        cx, cy = alpha_centre(side, side, px)
                        self.assertAlmostEqual(cx, hx + .5, delta=.15)
                        self.assertAlmostEqual(cy, hy + .5, delta=.15)

    def test_every_system_cursor_has_a_file(self):
        for cid in (32512, 32513, 32514, 32515, 32516, 32642, 32643, 32644, 32645, 32646, 32648, 32649, 32650, 32651):
            self.assertIn(cid, pointer.WIN_IDS)


STUB = """#!/bin/sh
exit 0
"""
CHILD = """
import os, sys, time
sys.path.insert(0, {root!r})
from mauskat import cursor
g = cursor.apply("mauskat-dot-test", ["kde"], False, "/nonexistent")
print("applied" if g else "failed", flush=True)
if sys.argv[1] == "stop":
    print("restored" if cursor.stop(g) else "not restored", flush=True)
else:
    time.sleep(60)
"""


@unittest.skipUnless(shutil.which("kwriteconfig6"), "needs kwriteconfig6")
class Restore(unittest.TestCase):
    """The user's own theme comes back after a normal exit, SIGTERM, SIGKILL and a power cut, exactly."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mauskat-restore-")
        self.cfg = os.path.join(self.tmp, "cfg")
        bin_ = os.path.join(self.tmp, "bin")
        defaults = os.path.join(self.tmp, "xdg")
        for d in (self.cfg, bin_, defaults):
            os.makedirs(d)
        for tool in ("gdbus", "gsettings", "dconf", "xfconf-query"):      # never reach a real session
            with open(os.path.join(bin_, tool), "w") as f:
                f.write(STUB)
            os.chmod(os.path.join(bin_, tool), 0o755)
        with open(os.path.join(defaults, "kcminputrc"), "w") as f:
            f.write("[Mouse]\ncursorTheme=breeze_cursors\n")
        self.env = dict(os.environ, XDG_CONFIG_HOME=self.cfg, XDG_DATA_HOME=os.path.join(self.tmp, "data"),
                        XDG_CONFIG_DIRS=defaults, PATH=bin_ + os.pathsep + os.environ["PATH"],
                        DBUS_SESSION_BUS_ADDRESS="unix:path=" + os.path.join(self.tmp, "nobus"))
        self.env.pop("DISPLAY", None)
        self.rc = os.path.join(self.cfg, "kcminputrc")
        self.script = os.path.join(self.tmp, "child.py")
        with open(self.script, "w") as f:
            f.write(CHILD.format(root=ROOT))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def start(self, mode="sleep"):
        p = subprocess.Popen([sys.executable, self.script, mode], env=self.env, stdout=subprocess.PIPE, text=True)
        self.addCleanup(p.stdout.close)
        self.assertEqual(p.stdout.readline().strip(), "applied")
        self.assertIn("cursorTheme=mauskat-dot-test", self.read())
        return p

    def read(self):
        try:
            with open(self.rc) as f:
                return f.read()
        except FileNotFoundError:
            return None

    def settle(self, want, timeout=10):
        end = time.monotonic() + timeout
        while time.monotonic() < end and (self.read() != want or os.path.exists(self.path("pointer.json"))):
            time.sleep(.05)
        self.assertEqual(self.read(), want)
        self.assertFalse(os.path.exists(self.path("pointer.json")))
        self.assertFalse(os.path.exists(os.path.join(self.cfg, "autostart", "mauskat-cursor-rescue.desktop")))

    def path(self, name):
        return os.path.join(self.cfg, "mauskat", name)

    def cases(self):
        """No theme set, no file at all, a theme of the user's own."""
        return ("[Mouse]\nXLbInptPointerAcceleration=0.2\n", None,
                "[General]\nfoo=1\n\n[Mouse]\ncursorSize=32\ncursorTheme=Adwaita\nXLbInptPointerAcceleration=0.2\n")

    def prepare(self, content):
        if content is None:
            if os.path.exists(self.rc):
                os.remove(self.rc)
        else:
            with open(self.rc, "w") as f:
                f.write(content)

    def test_normal_exit(self):
        for content in self.cases():
            with self.subTest(content):
                self.prepare(content)
                p = subprocess.run([sys.executable, self.script, "stop"], env=self.env, capture_output=True, text=True)
                self.assertIn("restored", p.stdout)
                self.settle(content)

    def test_sigterm_and_sigkill(self):
        for sig in (signal.SIGTERM, signal.SIGKILL):
            for content in self.cases():
                with self.subTest(sig=sig, content=content):
                    self.prepare(content)
                    p = self.start()
                    p.send_signal(sig)
                    p.wait()
                    self.settle(content)

    def test_power_cut(self):
        """App and guard gone without a word: the login entry puts the theme back."""
        for content in self.cases():
            with self.subTest(content):
                self.prepare(content)
                p = self.start()
                subprocess.run(["pkill", "-9", "-f", f"cursor.py guard {p.pid}"])
                p.kill()
                p.wait()
                time.sleep(.3)
                self.assertIn("mauskat-dot-test", self.read())
                with open(os.path.join(self.cfg, "autostart", "mauskat-cursor-rescue.desktop")) as f:
                    entry = f.read()
                self.assertIn("NoDisplay=true", entry)
                subprocess.run([sys.executable, cursor.HERE, "restore"], env=self.env, check=True)
                self.settle(content)

    def test_no_marker_masks_the_default(self):
        self.prepare(self.cases()[0])
        p = self.start()
        p.kill()
        p.wait()
        self.settle(self.cases()[0])
        self.assertNotIn("[$d]", self.read())

    def test_a_new_run_survives_the_old_guard(self):
        """Killed and started again at once: the old guard must not undo the new run."""
        self.prepare(self.cases()[2])
        old = self.start()
        old.kill()
        old.wait()
        new = self.start()
        time.sleep(1.5)                       # the old guard has long woken up by now
        self.assertIn("cursorTheme=mauskat-dot-test", self.read())
        new.terminate()
        new.wait()
        self.settle(self.cases()[2])

    def test_older_versions_are_cleaned_up(self):
        """The transparent theme of older versions, with its plain-text state file."""
        os.makedirs(os.path.join(self.cfg, "mauskat"), exist_ok=True)
        with open(self.path("previous-cursor"), "w") as f:
            f.write("Adwaita")
        self.prepare("[Mouse]\ncursorTheme=mauskat-blank\n")
        subprocess.run([sys.executable, cursor.HERE, "restore"], env=self.env, check=True)
        self.assertEqual(self.read(), "[Mouse]\ncursorTheme=Adwaita\n")
        self.assertFalse(os.path.exists(self.path("previous-cursor")))


class Stores(unittest.TestCase):
    def test_x11_desktops(self):
        env = dict(os.environ)
        try:
            for desktop, want in (("KDE", ["kde"]), ("GNOME", ["gnome"]), ("X-Cinnamon", ["cinnamon", "gnome"]),
                                  ("MATE", ["mate", "gnome"]), ("XFCE", ["xfce"]), ("i3", [])):
                os.environ.update(XDG_CURRENT_DESKTOP=desktop, XDG_SESSION_DESKTOP="", DESKTOP_SESSION="")
                self.assertEqual(cursor.desktop_stores(), want, desktop)
        finally:
            os.environ.clear()
            os.environ.update(env)

    def test_settings_migrate(self):
        tmp = tempfile.mkdtemp(prefix="mauskat-settings-")
        env = dict(os.environ)
        try:
            os.environ["XDG_CONFIG_HOME"] = tmp
            os.makedirs(os.path.join(tmp, "mauskat"))
            import json
            from mauskat import settings
            for old, want in (({"hide_cursor": True}, "dot"), ({"hide_cursor": False}, "dot"), ({"pointer": "system"}, "system"),
                              ({"pointer": "blank"}, "dot"), ({"pointer": 3}, "dot"), ({}, "dot")):
                with open(os.path.join(tmp, "mauskat", "settings.json"), "w") as f:
                    json.dump(old, f)
                st = settings.Settings()
                self.assertEqual(st["pointer"], want, old)
                self.assertNotIn("hide_cursor", st)
        finally:
            os.environ.clear()
            os.environ.update(env)
            shutil.rmtree(tmp)


if __name__ == "__main__":
    unittest.main()
