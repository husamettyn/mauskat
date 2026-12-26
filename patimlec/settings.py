"""Kalıcı ayarlar ve ayar penceresi."""
import json
import os
import time

from PySide6.QtCore import QPointF, QRectF, QSizeF, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen
from PySide6.QtQuick import QQuickItem, QQuickPaintedItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (QAbstractButton, QCheckBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
                               QPushButton, QSlider, QVBoxLayout, QWidget)

from .characters import DEFAULT, load_all
from .draw import EXTENT, GROUND, INK, paint_particles, push
from .engine import Cat
from .platforms.dirs import config_home

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULTS = dict(coat=DEFAULT, size=100, gap=100, nap=14, sound=True, volume=45, hide_cursor=False,
                dark=True, paused=False)


def config_dir():
    return os.path.join(config_home(), "patimlec")


# config klasöründeki karakterler/ de okunur: karakterini PR açmadan kendi bilgisayarında dene
CAST = load_all(os.path.join(config_dir(), "karakterler"))
OLD_NAMES = {"Zerdali": "zerdali", "Süt": "sut", "Duman": "duman", "Fıstık": "fistik", "Lavanta": "lavanta", "Kakao": "kakao"}


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        self.path = os.path.join(config_dir(), "ayarlar.json")
        old = os.path.join(config_home(), "pati", "ayarlar.json")      # projenin eski adından geçiş
        try:
            with open(self.path if os.path.exists(self.path) else old, encoding="utf-8") as f:
                self.update({k: v for k, v in json.load(f).items()
                             if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
        except (OSError, ValueError, AttributeError):
            pass
        self["coat"] = OLD_NAMES.get(self["coat"], self["coat"])
        if self["coat"] not in CAST:
            self["coat"] = DEFAULT
        for k, (lo, hi) in dict(size=(50, 220), gap=(0, 250), nap=(4, 90), volume=(0, 100)).items():
            self[k] = max(lo, min(hi, self[k]))

    def save(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        with open(self.path + ".tmp", "w", encoding="utf-8") as f:
            json.dump(self, f, ensure_ascii=False, indent=1)
        os.replace(self.path + ".tmp", self.path)


def app_icon(coat=DEFAULT):
    """Simgeler tests/studio.py icons ile aynı shader'dan üretilir."""
    p = os.path.join(HERE, "ikon", f"{coat}.png")
    return QIcon(p if os.path.exists(p) else os.path.join(HERE, "ikon", f"{DEFAULT}.png"))


class FxItem(QQuickPaintedItem):
    """Kedinin üstündeki toz, z ve kalpler; imleç gizliyken de tıklama noktası."""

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
            qp.setBrush(QColor(CAST[self.st["coat"]]["renkler"]["tasma"]))
            qp.drawEllipse(QPointF(*d), 3.6, 3.6)


def place(item, fx, cat, coat, x, y, dpr):
    """Kediyi (x, y) ayak noktasına koyar; efekt katmanı yalnızca gerekince çizilir."""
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
    """Kedi burada büyük boyda yaşar ve pencere içindeki fareyi izler."""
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
        self.setToolTip(f"{CAST[name]['ad']}: {CAST[name]['slogan']}")
        self.setAccessibleName(CAST[name]["ad"])
        self.setCursor(Qt.PointingHandCursor)

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        c = CAST[self.name]["renkler"]
        if self.isChecked() or self.hasFocus():
            qp.setPen(QColor("#2f9c95"))
            qp.setBrush(Qt.NoBrush)
            p = qp.pen()
            p.setWidthF(3 if self.isChecked() else 1.5)
            qp.setPen(p)
            qp.drawEllipse(QPointF(20, 20), 18, 18)
        qp.setPen(INK)
        qp.setBrush(QColor(c["tuy"]))
        qp.drawEllipse(QPointF(20, 20), 13.5, 13.5)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor(c["tasma"]))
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
TICK = os.path.join(HERE, "tik.svg")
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
        self.setWindowTitle("Patimleç")
        row = QHBoxLayout(self)
        row.setContentsMargins(20, 20, 20, 20)
        row.setSpacing(24)
        left = QVBoxLayout()
        self.preview = Preview(st)
        left.addWidget(self.preview, 1)
        grid = QGridLayout()
        for i, (label, name) in enumerate((("Pati at", "swipe"), ("Yuvarlan", "roll"), ("Takla", "hop"),
                                           ("Dön", "spin"), ("Miyavla", "meow"), ("Gerin", "stretch"),
                                           ("Esne, uyu", "yawn"), ("Sersemle", "dizzy"))):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, n=name: (self.preview.cat.act(n), self.action.emit(n)))
            grid.addWidget(b, i // 4, i % 4)
        left.addLayout(grid)
        row.addLayout(left, 1)

        right = QVBoxLayout()
        right.setSpacing(14)
        head = QHBoxLayout()
        t = QLabel("Patimleç")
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
        for key, label, lo, hi, unit in (("size", "Boy", 50, 220, "%"), ("gap", "Uzaklık", 0, 250, "%"),
                                         ("nap", "Uykuya dalma", 4, 90, " sn"), ("volume", "Ses düzeyi", 0, 100, "%")):
            form.addRow(label, self._slider(key, lo, hi, unit))
        right.addLayout(form)
        for key, label in (("sound", "Sesler açık"), ("hide_cursor", "Sistem imlecini gizle")):
            c = QCheckBox(label)
            c.setChecked(st[key])
            c.toggled.connect(lambda v, k=key: self.set(k, v))
            right.addWidget(c)
            setattr(self, "chk_" + key, c)
        if not host.can_hide:
            self.chk_hide_cursor.setEnabled(False)
            self.chk_hide_cursor.setToolTip("Bu masaüstü imleci gizlemeye izin vermiyor")
        note = QLabel("İmleç gizliyken kedinin önündeki nokta tıklanan yeri gösterir.\n"
                      "Patimleç kapanınca eski imlecin geri gelir.")
        note.setObjectName("note")
        right.addWidget(note)
        self.warn = QLabel()
        self.warn.setObjectName("warn")
        self.warn.setWordWrap(True)
        self.warn.hide()
        right.addWidget(self.warn)
        a = QCheckBox("Oturum açılınca başlat")
        a.setChecked(host.autostart())
        a.toggled.connect(host.set_autostart)
        right.addWidget(a)
        right.addStretch()
        foot = QHBoxLayout()
        self.pause = QPushButton()
        self.pause.setObjectName("main")
        self.pause.clicked.connect(lambda: self.set("paused", not st["paused"]))
        q = QPushButton("Çıkış")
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
        self.theme.setText("Açık tema" if self.st["dark"] else "Koyu tema")
        self.pause.setText("Devam ettir" if self.st["paused"] else "Duraklat")
        self.chk_hide_cursor.setChecked(self.st["hide_cursor"])
