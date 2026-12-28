"""Mauskat: a desktop cat that follows your cursor (Windows, macOS, Linux)."""
import os
import signal
import sys
import time

from PySide6.QtCore import QPoint, Qt, QTimer, QUrl
from PySide6.QtGui import QCursor
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow
from PySide6.QtWidgets import QApplication, QMenu, QMessageBox, QSystemTrayIcon

from .engine import Cat
from .home import Home, furnish
from .yarn import Yarn
from .pacing import Pacing
from .platforms import Unsupported, pick
from .settings import HERE, Furniture, FxItem, Settings, app_icon, look
from .sounds import CHANNEL, CHANNELS, Player, voice
from .window import SettingsWindow


class App:
    def __init__(self, qapp, bridge, quiet):
        self.qapp, self.bridge = qapp, bridge
        self.st = Settings()
        self.st["paused"] = False
        self.cat = Cat()
        self.pos = (QCursor.pos().x(), QCursor.pos().y())
        self.buttons = 0
        self.queue = []
        self.frames = 0
        self.dotted = False              # Mauskat's dot cursor stands in for the system cursor
        self.player = Player()
        self.wins = []
        self.pace = Pacing(self)
        if not bridge.can_pointer:
            self.st["pointer"] = "system"
        if not self.want_dot():
            bridge.use_system()          # fix anything left over from a run that crashed

        self.engine = QQmlEngine()
        self.win = SettingsWindow(self.st, bridge)
        self.win.changed.connect(self.on_change)
        self.win.action.connect(self.cat.trick)
        self.win.sample.connect(self.sample)
        self.win.quit_requested.connect(qapp.quit)
        self.save_timer = QTimer(singleShot=True)
        self.save_timer.setInterval(300)
        self.save_timer.timeout.connect(self.st.save)

        self.tray = QSystemTrayIcon(app_icon(tray=True))
        self.tray.setToolTip("Mauskat")
        self.menu = QMenu()
        self.a_home = self.menu.addAction("", self.toggle_home)
        self.a_pause = self.menu.addAction("Pause", lambda: self.win.set("paused", not self.st["paused"]))
        self.a_yarn = self.menu.addAction("Ball of yarn", lambda: self.win.set("yarn", not self.st["yarn"]))
        self.a_yarn.setCheckable(True)
        self.a_sound = self.menu.addAction("Sounds", lambda: self.win.set("sound", not self.st["sound"]))
        self.a_sound.setCheckable(True)
        self.a_pixel = self.menu.addAction("Pixel art", lambda: self.win.set("pixel", not self.st["pixel"]))
        self.a_pixel.setCheckable(True)
        self.menu.addAction("Settings", self.show)
        self.menu.addSeparator()
        self.menu.addAction("Quit", qapp.quit)
        self.tray.setContextMenu(self.menu)
        self.tray.activated.connect(
            lambda r: self.show() if r == QSystemTrayIcon.ActivationReason.Trigger else None)
        self.tray.show()

        bridge.moved.connect(self.on_move)
        bridge.buttons.connect(self.queue.append)
        bridge.show_requested.connect(self.show)
        bridge.home_requested.connect(self.toggle_home)
        bridge.waiting.connect(lambda on: setattr(self.cat, "waiting", on))
        bridge.scrolled.connect(self.on_scroll)
        bridge.buttons.connect(self.pace.wake)       # a resting cat answers at once, not at its next frame
        bridge.scrolled.connect(self.pace.wake)
        self.fitter = QTimer()       # the taskbar can move, hide or change height
        self.fitter.setInterval(1000)
        self.fitter.timeout.connect(self.fit_home)
        qapp.screenAdded.connect(self.build)
        qapp.screenRemoved.connect(self.build)
        qapp.aboutToQuit.connect(self.close)

        self.last = time.monotonic()
        # Frames follow the screen refresh; this timer only runs them while asleep or when the window gets none.
        self.timer = QTimer(timerType=Qt.PreciseTimer)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.nudge)
        if not bridge.start():
            print("mauskat:", bridge.warn, file=sys.stderr)
            self.win.warn.setText(bridge.warn)
            self.win.warn.show()
        self.comp = None
        if bridge.overlay:
            self.comp = QQmlComponent(self.engine, QUrl.fromLocalFile(os.path.join(HERE, bridge.overlay)))
            if self.comp.isError():
                raise RuntimeError(self.comp.errorString())
        self.build()
        self.cat.scale = self.st["size"] / 100
        for k in ("size", "gap", "nap", "sound", "pointer", "home", "yarn", "pixel"):
            self.on_change(k, save=False)
        self.timer.start()
        if not quiet or not self.comp:
            self.show()

    def build(self, *_):
        for w, *_ in self.wins:
            w.close()
            w.deleteLater()
        self.wins = []
        for scr in self.qapp.screens() if self.comp else ():
            w = self.comp.create()
            w.setScreen(scr)
            w.setGeometry(self.bridge.geometry(scr))
            self.pace.attach(w)
            cat = w.findChild(QQuickItem, "cat")
            fx = FxItem(w.contentItem(), self.cat, self.st)
            w.setVisible(not self.st["paused"])
            self.bridge.prepare(w)
            self.wins.append((w, cat, fx, Furniture(w.contentItem(), self.st)))
        self.pace.built()

    # -- home mode: the cat lives on the taskbar instead of chasing the cursor --------
    def toggle_home(self):
        if not self.st["paused"]:
            self.win.set("home", not self.st["home"])

    def spot(self):
        """The taskbar on the cursor's screen, with house and bowl placed on it."""
        return self._room(*self.pos)

    def _room(self, x, y):
        left, top, right, floor = self.bridge.area(x, y)
        scr = self.qapp.screenAt(QPoint(x, y)) or self.qapp.primaryScreen()
        if floor >= scr.geometry().y() + scr.geometry().height() - 1:
            floor -= 4 * self.cat.scale          # no taskbar here: keep the paws on the screen
        return furnish(left, right, floor, self.st["home_at"] / 100, self.cat.grow or self.cat.scale)

    def fit_home(self):
        if self.cat.home and not self.cat.home.leaving and self.cat.x is not None:
            here = self.cat.home
            here.fit(*self._room(round(here.bowl), round(here.floor) - 8))

    def throw_yarn(self, on):
        """A ball rolls in next to the cursor, on the cursor's screen."""
        if not on:
            if self.cat.yarn:
                self.cat.yarn.leaving = True
            return
        x, y = self.pos
        left, top, right, bottom = self.bridge.area(x, y)
        s = self.cat.scale
        area = (left, top + 90 * s, right, bottom - 4 * s)          # high enough up, the cat would stick out of the screen
        y = max(area[1] + 60 * s, min(area[3] - 60 * s, y))
        way = 1 if x < (area[0] + area[2]) / 2 else -1
        self.cat.yarn = ball = Yarn(x + way * 40, y, area)
        ball.kick(.25 if way > 0 else 2.9, 620 * self.cat.scale)
        ball.fun = 3

    def apply_home(self, on):
        c = self.cat
        self.a_home.setText("Call the cat back" if on else "Send the cat home")
        if on:
            if c.x is None:
                c.update(.01, self.pos, 0)
            c.send_home(Home(*self.spot()))
            self.fitter.start()
        elif not on and c.home:
            c.call()
            self.fitter.stop()

    def show(self):
        self.win.show()
        self.win.raise_()
        self.win.activateWindow()

    def sample(self, channel):
        """Plays something from one mixer channel, at the loudness it would have right now."""
        kind = CHANNELS.get(channel, CHANNELS["voice"])[-1 if channel == "purr" else 0]
        self.player.play(voice(kind, self.species()), self.st.loudness(channel if channel in CHANNELS else "voice"), False)

    def species(self):
        return look(self.st["coat"]).get("species", "cat")

    def on_move(self, x, y):
        self.pos = (x, y)
        if not self.cat.home:                # at home the cursor elsewhere on the screen does not stir it
            self.pace.wake()

    def on_scroll(self):
        if not self.st["paused"]:
            if self.cat.x is not None:
                self.cat.area = self.bridge.area(*self.pos)
            self.cat.scroll()

    def on_change(self, key, save=True):
        st = self.st
        if key == "size":
            self.cat.grow = st["size"] / 100
            self.fit_home()
        elif key == "gap":
            self.cat.gap = st["gap"] / 100
        elif key == "nap":
            self.cat.nap_after = st["nap"]
        elif key == "sound":
            self.a_sound.setChecked(st["sound"])
        elif key == "pixel":
            self.a_pixel.setChecked(st["pixel"])
            self.win.switches["pixel"].setChecked(st["pixel"])
        elif key == "yarn":
            self.a_yarn.setChecked(st["yarn"])
            self.throw_yarn(st["yarn"])
        elif key == "home_at":
            self.fit_home()
        elif key == "home":
            self.apply_home(st["home"])
            if st["home"] and st["yarn"]:
                self.win.set("yarn", False)          # tidies up before going home
        elif key == "paused":
            self.a_home.setEnabled(not st["paused"])
            self.a_pause.setText("Resume" if st["paused"] else "Pause")
            for w, *_ in self.wins:
                w.setVisible(not st["paused"])
                if not st["paused"]:
                    self.bridge.prepare(w)
            self.last = time.monotonic()
            self.timer.stop() if st["paused"] else self.timer.start()
        if key in ("pointer", "paused"):
            self.apply_cursor(self.want_dot())
        if save:
            self.save_timer.start()

    def want_dot(self):
        """The dot cursor while Mauskat runs, home mode included; the system cursor while paused."""
        return self.st["pointer"] == "dot" and not self.st["paused"] and self.bridge.can_pointer

    def apply_cursor(self, want):
        if want == self.dotted:
            return
        if want:
            self.dotted = self.bridge.use_dot()
            self.win.pointer_failed(not self.dotted)
        else:
            self.bridge.use_system()
            self.dotted = False

    def nudge(self):
        self.pace.nudge()

    def frame(self, polish=False):
        if self.st["paused"]:
            return
        now = time.monotonic()
        if self.pace.skip(now, polish):
            return                      # resting, or no vsync: the timer sets the pace
        dt, self.last = now - self.last, now
        hz = self.pace.hz()
        n = round(dt * hz)
        if 1 <= n <= 4:                 # keep timing jitter out of the motion
            dt = n / hz
        elif n == 0:
            dt = max(dt, 1e-4)
        if self.queue:
            self.buttons = self.queue.pop(0)
        self.frames += 1
        self.pace.stir()
        c = self.cat
        c.update(dt, self.pos, self.buttons)
        for s in c.drain_sounds():
            self.player.play(voice(s, self.species()), self.st.loudness(CHANNEL[s]), self.st["hush"])
        self.pace.paint()

    def close(self):
        self.timer.stop()
        self.apply_cursor(False)
        self.st.save()
        self.bridge.stop()


def self_test(app, qapp, path):
    """Checks the package: really draws the overlay, looks for the cat in the image, writes the result."""
    began = time.monotonic()

    def check():
        # without a GPU the first frames are very slow: wait for frames, not time
        if (app.frames < 20 or time.monotonic() - began < 4) and time.monotonic() - began < 90:
            QTimer.singleShot(250, check)
            return
        if app.cat.x is None:
            print("mauskat: no frame was drawn FAILED", flush=True)
            qapp.exit(1)
            return
        w, cat, *_ = app.wins[0]
        img = w.grabWindow()
        x, y = (int(v * img.width() / w.width()) for v in (app.cat.x - w.x(), app.cat.y - w.y() - 25 * app.cat.scale))
        fur = 0
        for dx in range(-30, 31, 3):
            for dy in range(-30, 31, 3):
                if img.valid(x + dx, y + dy) and img.pixelColor(x + dx, y + dy).alpha() > 200:
                    fur += 1
        img.save(path)
        ok = fur > 60
        api = w.rendererInterface().graphicsApi().name
        print(f"mauskat: {type(app.bridge).__name__} {api} cat={fur} frames={app.frames} {'OK' if ok else 'FAILED'}", flush=True)
        qapp.exit(0 if ok and app.frames > 5 else 1)
    app.pos = (300, 300)
    app.bridge.moved.disconnect()
    QTimer.singleShot(1000, check)


def pick_graphics():
    """Windows: OpenGL when the driver offers a real one (it starts fastest, the transparent overlay is proven).
    Without it (Basic Display Adapter, remote desktop, some virtual machines) Direct3D 11, which falls back to
    the WARP software renderer; Microsoft's compiler needs about 2 s for the shader there, once."""
    from PySide6.QtGui import QOpenGLContext
    from PySide6.QtQuick import QSGRendererInterface
    api = QSGRendererInterface.GraphicsApi
    try:
        ctx = QOpenGLContext()
        ok = ctx.create() and (ctx.format().majorVersion(), ctx.format().minorVersion()) >= (3, 2)   # GLSL 150
    except Exception:  # noqa: BLE001 - any trouble here means: do not trust OpenGL
        ok = False
    QQuickWindow.setGraphicsApi(api.OpenGL if ok else api.Direct3D11)


def main():
    args = sys.argv[1:]
    if "--cursor-guard" in args and sys.platform == "win32":
        from .platforms.windows import guard
        guard(int(args[args.index("--cursor-guard") + 1]))
        return 0
    try:
        host = pick()
    except Unsupported as e:
        qapp = QApplication(sys.argv[:1])
        QMessageBox.warning(None, "Mauskat", str(e))
        return 1
    if host.qpa:
        os.environ["QT_QPA_PLATFORM"] = host.qpa
    QQuickWindow.setDefaultAlphaBuffer(True)
    qapp = QApplication(sys.argv[:1])
    if sys.platform == "win32" and not os.environ.get("QSG_RHI_BACKEND"):
        pick_graphics()
    qapp.setApplicationName("Mauskat")
    qapp.setDesktopFileName("mauskat")
    qapp.setQuitOnLastWindowClosed(False)
    qapp.setWindowIcon(app_icon())
    bridge = host()
    if "--restore-cursor" in args:
        return 0 if bridge.use_system(force=True) else 1
    if not bridge.claim():
        return 0
    test = args[args.index("--self-test") + 1] if "--self-test" in args else None
    app = App(qapp, bridge, "--quiet" in args or test)
    if test:
        self_test(app, qapp, test)
    for s in (signal.SIGTERM, signal.SIGINT):
        signal.signal(s, lambda *_: qapp.quit())
    wake = QTimer()  # handle signals while paused too
    wake.setInterval(300)
    wake.timeout.connect(lambda: None)
    wake.start()
    rc = qapp.exec()
    del app
    return rc
