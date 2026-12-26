"""Persistent settings and the settings window."""
import json
import math
import os
import sys
import time

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtQuick import QQuickItem, QQuickPaintedItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QSlider, QVBoxLayout, QWidget)

from .characters import DEFAULT, load_all
from .draw import BOWL_H, BOWL_W, EXTENT, GROUND, INK, paint_bowl, paint_particles, push
from .engine import Cat
from .i18n import tr
from .platforms.dirs import config_home

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULTS = dict(coat=DEFAULT, size=100, gap=100, nap=14, sound=True, volume=45, hide_cursor=False,
                dark=True, paused=False, home=False)


def config_dir():
    return os.path.join(config_home(), "pounceling")


# characters/ in the config folder is read too: try your character locally before opening a PR
CAST = load_all(os.path.join(config_dir(), "characters"))


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        self.path = os.path.join(config_dir(), "settings.json")
        old = os.path.join(config_home(), "patimlec", "ayarlar.json")      # migration from the project's old name
        try:
            with open(self.path if os.path.exists(self.path) else old, encoding="utf-8") as f:
                self.update({k: v for k, v in json.load(f).items()
                             if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
        except (OSError, ValueError, AttributeError):
            pass
        if self["coat"] not in CAST:
            self["coat"] = DEFAULT
        for k, (lo, hi) in dict(size=(50, 220), gap=(0, 250), nap=(4, 90), volume=(0, 100)).items():
            self[k] = max(lo, min(hi, self[k]))

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self, f, ensure_ascii=False, indent=1)
        os.replace(self.path + ".tmp", self.path)


def app_icon(tray=False):
    if tray and sys.platform == "darwin":        # the macOS menu bar wants one colour and tints it itself
        icon = QIcon(os.path.join(HERE, "icons", "tray-mono.png"))
        icon.setIsMask(True)
        return icon
    icon = QIcon()
    for size in (16, 32, 48, 256):
        icon.addFile(os.path.join(HERE, "icons", f"app-{size}.png"))
    return icon


class FxItem(QQuickPaintedItem):
    """Dust, z's and hearts over the cat, and the click dot while the cursor is hidden."""

    def __init__(self, parent, cat, st, dot=lambda: None):
        super().__init__(parent)
        self.setParentItem(parent)
        self.cat, self.st, self.dot = cat, st, dot

    def paint(self, qp):
        w = self.width()
        qp.translate(w / 2, w * GROUND)
        qp.save()
        qp.scale(self.cat.scale, self.cat.scale)
        paint_particles(qp, self.cat, CAST[self.st["coat"]])
        qp.restore()
        d = self.dot()
        if d:
            qp.setRenderHint(QPainter.Antialiasing)
            qp.setPen(QPen(INK, 1.6))
            qp.setBrush(QColor(CAST[self.st["coat"]]["colors"]["collar"]))
            qp.drawEllipse(QPointF(*d), 3.6, 3.6)


class BowlItem(QQuickPaintedItem):
    """The food bowl in home mode. Stands still, so it is repainted only when something about it changes."""

    def __init__(self, parent, st):
        super().__init__(parent)
        self.setParentItem(parent)
        self.setVisible(False)
        self.st, self.now = st, None

    def put(self, home, scale, x, y):
        """x, y: where the bowl stands, in window coordinates."""
        self.setVisible(home is not None and home.shown.x > .02)
        if not self.isVisible():
            return
        self.setPosition(QPointF(x - BOWL_W / 2 * scale, y - (BOWL_H - 4) * scale))
        now = (self.st["coat"], scale, math.ceil(home.level * 9), round(home.shown.x, 2))
        if now != self.now:
            self.now = now
            self.setSize(QSizeF(BOWL_W * scale, BOWL_H * scale))
            self.update()

    def paint(self, qp):
        if self.now:
            coat, scale, level, shown = self.now
            qp.translate(BOWL_W / 2 * scale, (BOWL_H - 4) * scale)
            qp.scale(scale, scale)
            paint_bowl(qp, CAST[coat], level / 9, shown)


def place(item, fx, cat, coat, x, y, dpr):
    """Puts the cat's feet at (x, y); the effects layer is drawn only when needed."""
    size = 2 * EXTENT * cat.scale
    at = QPointF(x - size / 2, y - size * GROUND)
    item.setSize(QSizeF(size, size))
    item.setPosition(at)
    push(item, cat, CAST[coat], size * dpr)
    busy = bool(cat.particles) or fx.dot() is not None
    fx.setVisible(busy)
    if busy:
        fx.setSize(QSizeF(size, size))
        fx.setPosition(at)
        fx.update()


class Preview(QQuickWidget):
    """Here the cat lives at a large size and follows the mouse inside the window."""
    ZOOM = 2.4

    def __init__(self, st):
        super().__init__()
        self.st = st
        self.setMinimumSize(380, 360)
        self.setMouseTracking(True)
        self.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.setSource(QUrl.fromLocalFile(os.path.join(HERE, "Preview.qml")))
        self.cat = Cat()
        self.cat.scale = self.ZOOM
        self.item = self.rootObject().findChild(QQuickItem, "cat")
        self.fx = FxItem(self.rootObject(), self.cat, st)
        self.buttons, self.cur, self.last = 0, None, time.monotonic()
        self.timer = QTimer(self, interval=16, timerType=Qt.PreciseTimer)
        self.timer.timeout.connect(self.tick)

    def showEvent(self, e):
        super().showEvent(e)
        self.last = time.monotonic()
        self.timer.start()

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def tick(self):
        now = time.monotonic()
        dt, self.last = now - self.last, now
        self.cat.nap_after = self.st["nap"]
        home = (self.width() / 2 + 40, self.height() * .84)
        self.cat.update(dt, self.cur or home, self.buttons)
        self.cat.sounds = []
        place(self.item, self.fx, self.cat, self.st["coat"], self.cat.x, self.cat.y, self.devicePixelRatioF())

    def mouseMoveEvent(self, e):
        self.cur = (e.position().x(), e.position().y())

    def leaveEvent(self, e):
        self.cur, self.buttons = None, 0

    def mousePressEvent(self, e):
        self.buttons = e.buttons().value

    mouseReleaseEvent = mousePressEvent
    mouseDoubleClickEvent = mousePressEvent


class Swatch(QAbstractButton):
    def __init__(self, name):
        super().__init__(checkable=True, autoExclusive=True)
        self.name = name
        self.setFixedSize(40, 40)
        self.setToolTip(f"{CAST[name]['name']}: {CAST[name]['motto']}")
        self.setAccessibleName(CAST[name]["name"])
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        c = CAST[self.name]["colors"]
        if self.isChecked() or self.hasFocus():
            qp.setPen(QColor("#2f9c95"))
            qp.setBrush(Qt.NoBrush)
            p = qp.pen()
            p.setWidthF(3 if self.isChecked() else 1.5)
            qp.setPen(p)
            qp.drawEllipse(QPointF(20, 20), 18, 18)
        qp.setPen(INK)
        qp.setBrush(QColor(c["fur"]))
        qp.drawEllipse(QPointF(20, 20), 13.5, 13.5)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(c["collar"]))
        qp.drawPie(QRectF(8, 8, 24, 24), 200 * 16, 140 * 16)


STYLE = """
QWidget#root {{ background:{bg}; }}
QLabel, QCheckBox {{ color:{fg}; font-size:14px; background:transparent; }}
QLabel#title {{ font-size:24px; font-weight:700; }}
QLabel#note {{ color:{dim}; font-size:12px; }}
QLabel#warn {{ color:#e0803a; font-size:13px; }}
QPushButton {{ color:{fg}; background:{btn}; border:1px solid {line}; border-radius:8px; padding:8px 12px; font-size:13px; }}
QPushButton:hover {{ background:{hov}; }}
QPushButton:focus {{ border-color:#2f9c95; }}
QPushButton#main {{ background:#17807e; color:white; border:none; font-weight:600; }}
QPushButton#main:hover {{ background:#1b908d; }}
QCheckBox {{ spacing:10px; }}
QCheckBox::indicator {{ width:16px; height:16px; border:1px solid {dim}; border-radius:5px; background:{btn}; }}
QCheckBox::indicator:checked {{ background:#2f9c95; border-color:#2f9c95; image:url("{tick}"); }}
QCheckBox::indicator:focus {{ border-color:#f2a65a; }}
QSlider::groove:horizontal {{ height:4px; background:{line}; border-radius:2px; }}
QSlider::sub-page:horizontal {{ background:#2f9c95; border-radius:2px; }}
QSlider::handle:horizontal {{ width:16px; height:16px; margin:-6px 0; border-radius:8px; background:#f2a65a; }}
"""
TICK = os.path.join(HERE, "check.svg")
DARK = dict(bg="#16211f", fg="#edf3ef", dim="#93a5a0", btn="#22302d", hov="#2b3c38", line="#354842")
LIGHT = dict(bg="#f6f8f4", fg="#22302d", dim="#64756f", btn="#ffffff", hov="#eaf1ec", line="#c9d5cf")


class SettingsWindow(QWidget):
    changed = Signal(str)
    action = Signal(str)
    quit_requested = Signal()

    def __init__(self, st, host):
        super().__init__()
        self.st, self.host = st, host
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("Pounceling")
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 20, 20, 20)
        row.setSpacing(24)
        left = QVBoxLayout()
        self.preview = Preview(st)
        left.addWidget(self.preview, 1)
        grid = QGridLayout()
        for i, (label, name) in enumerate((("Swat", "swipe"), ("Roll", "roll"), ("Flip", "hop"),
                                           ("Pounce", "pounce"), ("Meow", "meow"), ("Stretch", "stretch"),
                                           ("Nap", "yawn"), ("Get dizzy", "dizzy"))):
            b = QPushButton(tr(label))
            b.clicked.connect(lambda _=False, n=name: (self.preview.cat.act(n), self.action.emit(n)))
            grid.addWidget(b, i // 4, i % 4)
        left.addLayout(grid)
        row.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(14)
        head = QHBoxLayout()
        t = QLabel("Pounceling")
        t.setObjectName("title")
        self.theme = QPushButton()
        self.theme.clicked.connect(lambda: self.set("dark", not st["dark"]))
        head.addWidget(t)
        head.addStretch()
        head.addWidget(self.theme)
        right.addLayout(head)
        sw = QGridLayout()
        sw.setAlignment(Qt.AlignLeft)
        for i, name in enumerate(CAST):
            s = Swatch(name)
            s.setChecked(name == st["coat"])
            s.clicked.connect(lambda _=False, n=name: self.set("coat", n))
            sw.addWidget(s, i // 7, i % 7)
        right.addLayout(sw)
        form = QFormLayout()
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(12)
        for key, label, lo, hi, unit in (("size", "Size", 50, 220, "%"), ("gap", "Distance", 0, 250, "%"),
                                         ("nap", "Falls asleep after", 4, 90, tr(" s")), ("volume", "Volume", 0, 100, "%")):
            form.addRow(tr(label), self._slider(key, lo, hi, unit))
        right.addLayout(form)
        for key, label in (("sound", "Sounds"), ("hide_cursor", "Hide the system cursor")):
            c = QCheckBox(tr(label))
            c.setChecked(st[key])
            c.toggled.connect(lambda v, k=key: self.set(k, v))
            right.addWidget(c)
            setattr(self, "chk_" + key, c)
        if not host.can_hide:
            self.chk_hide_cursor.setEnabled(False)
            self.chk_hide_cursor.setToolTip(tr("This desktop does not allow hiding the cursor"))
        note = QLabel(tr("While hidden, a dot marks where you click."))
        note.setObjectName("note")
        right.addWidget(note)
        self.warn = QLabel()
        self.warn.setObjectName("warn")
        self.warn.setWordWrap(True)
        self.warn.hide()
        right.addWidget(self.warn)
        a = QCheckBox(tr("Start at login"))
        a.setChecked(host.autostart())
        a.toggled.connect(host.set_autostart)
        right.addWidget(a)
        right.addStretch()
        self.home = QPushButton()
        self.home.setObjectName("main")
        self.home.clicked.connect(lambda: self.set("home", not st["home"]))
        right.addWidget(self.home)
        foot = QHBoxLayout()
        self.pause = QPushButton()
        self.pause.clicked.connect(lambda: self.set("paused", not st["paused"]))
        q = QPushButton(tr("Quit"))
        q.clicked.connect(self.quit_requested)
        foot.addWidget(self.pause, 1)
        foot.addWidget(q)
        right.addLayout(foot)
        row.addLayout(right)
        self.refresh()

    def _slider(self, key, lo, hi, unit):
        box = QWidget()
        h = QHBoxLayout(box)
        h.setContentsMargins(0, 0, 0, 0)
        s = QSlider(Qt.Horizontal, minimum=lo, maximum=hi, value=self.st[key])
        s.setMinimumWidth(170)
        v = QLabel(f"{self.st[key]}{unit}")
        v.setFixedWidth(52)
        v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        s.valueChanged.connect(lambda n: (v.setText(f"{n}{unit}"), self.set(key, n)))
        h.addWidget(s)
        h.addWidget(v)
        return box

    def set(self, key, value):
        if self.st[key] == value:
            return
        self.st[key] = value
        self.refresh()
        self.changed.emit(key)

    def refresh(self):
        self.setStyleSheet(STYLE.format(tick=TICK, **(DARK if self.st["dark"] else LIGHT)))
        self.preview.rootObject().setProperty("dark", self.st["dark"])
        self.preview.setClearColor(QColor((DARK if self.st["dark"] else LIGHT)["bg"]))
        self.theme.setText(tr("Light theme") if self.st["dark"] else tr("Dark theme"))
        self.pause.setText(tr("Resume") if self.st["paused"] else tr("Pause"))
        keys = f"   {self.host.shortcut}" if self.host.shortcut else ""
        self.home.setText((tr("Call the cat back") if self.st["home"] else tr("Send the cat home")) + keys)
        self.home.setEnabled(not self.st["paused"])
        self.chk_hide_cursor.setChecked(self.st["hide_cursor"])
