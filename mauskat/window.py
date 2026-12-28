"""The settings window: sections on the left, a live stage on top, the section's controls below it."""
import os
import time

from collections import ChainMap

from PySide6.QtCore import QEasingCurve, QPointF, QRectF, QSize, Qt, QTimer, QUrl, QVariantAnimation, Signal
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtQuick import QQuickItem
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import (QAbstractButton, QButtonGroup, QCheckBox, QFrame, QGraphicsOpacityEffect, QGridLayout, QHBoxLayout,
                               QLabel, QPushButton, QScrollArea, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from . import pointer
from .draw import INK
from .engine import Cat
from .home import Home, furnish
from .maker import Maker
from .settings import CAST, DEFAULT, DRAFT, HERE, OWN, PRESETS, Furniture, FxItem, app_icon, look, place
from .widgets import AMBER, TEAL, icon, label
from .yarn import Yarn

DARK = dict(bg="#16211f", rail="#111a18", card="#1d2a27", fg="#edf3ef", dim="#9aaba6", btn="#263531", hov="#2f403b", line="#33443f", sel="#263531")
LIGHT = dict(bg="#f6f8f4", rail="#eaf0eb", card="#ffffff", fg="#22302d", dim="#5d6e68", btn="#e9efea", hov="#dde7e0", line="#d3ded7", sel="#ffffff")
STYLE = """
QWidget#root {{ background:{bg}; }}
QWidget#rail {{ background:{rail}; }}
QDialog {{ background:{bg}; }}
QSpinBox {{ color:{fg}; background:{btn}; border:1px solid {line}; border-radius:6px; padding:2px 4px; font-size:13px; }}
QLabel {{ color:{fg}; font-size:14px; background:transparent; }}
QLabel#brand {{ font-size:20px; font-weight:700; }}
QLabel#title {{ font-size:22px; font-weight:700; }}
QLabel#note {{ color:{dim}; font-size:13px; }}
QLabel#warn {{ color:{warn}; font-size:13px; }}
QLabel#value {{ color:{dim}; }}
QFrame#card {{ background:{card}; border-radius:14px; }}
QPushButton {{ color:{fg}; background:{btn}; border:2px solid transparent; border-radius:10px; padding:0 14px; min-height:36px; font-size:14px; }}
QPushButton:hover {{ background:{hov}; }}
QPushButton:pressed {{ background:{line}; }}
QPushButton:focus {{ border-color:{teal}; }}
QPushButton:disabled {{ color:{dim}; }}
QPushButton#nav {{ background:transparent; text-align:left; padding:0 12px; min-height:40px; }}
QPushButton#nav:hover {{ background:{btn}; }}
QPushButton#nav:checked {{ background:{sel}; font-weight:600; }}
QPushButton#icon {{ padding:0; min-width:40px; max-width:40px; }}
QPushButton#main {{ background:#17807e; color:white; font-weight:600; }}
QPushButton#main:hover {{ background:#1b908d; }}
QPushButton#main:focus {{ border-color:{amber}; }}
QPushButton#main:disabled {{ background:{btn}; color:{dim}; }}
QFrame#segs {{ background:{btn}; border-radius:10px; }}
QPushButton#seg {{ background:transparent; border-radius:8px; min-height:26px; padding:0 16px; font-weight:600; }}
QPushButton#seg:hover {{ background:{hov}; }}
QPushButton#seg:checked {{ background:#17807e; color:white; }}
QPushButton#seg:focus {{ border-color:{amber}; }}
QScrollArea, QScrollArea > QWidget > QWidget {{ background:transparent; }}
QLineEdit, QComboBox {{ color:{fg}; background:{btn}; border:2px solid transparent; border-radius:10px; padding:0 10px; min-height:32px; font-size:14px; selection-background-color:#17807e; selection-color:white; }}
QLineEdit:focus, QComboBox:focus {{ border-color:{teal}; }}
QComboBox:hover {{ background:{hov}; }}
QComboBox::drop-down {{ border:0; width:26px; }}
QComboBox::down-arrow {{ image:url({arrow}); width:14px; height:14px; }}
QComboBox QAbstractItemView {{ color:{fg}; background:{card}; border:1px solid {line}; padding:4px; selection-background-color:#17807e; selection-color:white; outline:0; }}
QSlider {{ background:transparent; }}
QSlider::groove:horizontal {{ height:6px; background:{line}; border-radius:3px; }}
QSlider::sub-page:horizontal {{ background:{teal}; border-radius:3px; }}
QSlider::handle:horizontal {{ width:18px; height:18px; margin:-6px 0; border-radius:9px; background:{amber}; }}
QSlider::groove:vertical {{ width:6px; background:{line}; border-radius:3px; }}
QSlider::add-page:vertical {{ background:{teal}; border-radius:3px; }}
QSlider::handle:vertical {{ height:18px; width:18px; margin:0 -6px; border-radius:9px; background:{amber}; }}
QSlider::sub-page:disabled, QSlider::add-page:vertical:disabled {{ background:{line}; }}
QSlider::handle:disabled {{ background:{dim}; }}
QSlider::handle:focus {{ background:#ffc182; }}
"""
MIXER = (("volume", "Everything"), ("paws", "Paws"), ("voice", "Voice"), ("purr", "Purring"), ("food", "Eating"))
TRICKS = (("Swat", "swipe"), ("Both paws", "pat"), ("Roll", "roll"), ("Flip", "hop"), ("Pounce", "pounce"),
          ("Meow", "meow"), ("Purr", "purr"), ("Stretch", "stretch"), ("Nap", "yawn"), ("Get dizzy", "dizzy"))
SHAPES = (("default", "Pointing"), ("pointer", "Over a link"), ("text", "Over text"), ("ew-resize", "On an edge"),
          ("grabbing", "Dragging"), ("not-allowed", "Not allowed"), ("wait", "Busy"))
HANDS = (("Left click", "left paw"), ("Right click", "right paw"), ("Middle click", "both paws"), ("Scroll", "forward roll"),
         ("Hold", "pins it down"), ("Hold and drag", "hangs on"), ("Wiggle it", "purrs"), ("Shake it hard", "falls over"))


class Stage(QQuickWidget):
    """A live cat that follows the mouse inside the window. In the home section it shows its life on the taskbar."""
    BAR = 34

    def __init__(self, st):
        super().__init__()
        self.st = st = ChainMap({}, st)          # may show another cat than the one on the desktop
        self.setFixedHeight(264)
        self.setMouseTracking(True)
        self.setResizeMode(QQuickWidget.SizeRootObjectToView)
        self.setSource(QUrl.fromLocalFile(os.path.join(HERE, "Preview.qml")))
        self.setAccessibleName("Preview")
        self.cat = Cat()
        self.cat.scale = 1.75
        self.item = self.rootObject().findChild(QQuickItem, "cat")
        self.fx = FxItem(self.rootObject(), self.cat, st)
        self.room = Furniture(self.rootObject(), st)
        self.at_home = False
        self.buttons, self.cur, self.last = 0, None, time.monotonic()
        self.timer = QTimer(self, timerType=Qt.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.tick)

    def show_coat(self, coat=None):
        """Another cat than the chosen one, or the chosen one again."""
        self.st.maps[0].clear()
        if coat:
            self.st.maps[0]["coat"] = coat

    def portrait(self, coat, path, side=256):
        """Draws a cat for the row of characters and saves it. Two backgrounds, black and white, give away what is transparent."""
        root, dpr = self.rootObject(), self.devicePixelRatioF()
        c = Cat()
        c.nap_after, c.scale = 1e9, 2.4
        c.lock = .95
        for _ in range(60):
            c.next_fidget = 9
            c.update(1 / 60, (0, 0), 0)
        hidden = [i for i in (self.fx, *self.room.items.values()) if i.isVisible()]
        for i in hidden:
            i.setVisible(False)
        x, y = self.width() / 2 - 2.4 * 6.3, self.height() / 2 + 2.4 * 37
        place(self.item, self.fx, c, coat, x, y, dpr)
        self.fx.setVisible(False)
        shots = []
        for paper in ("#000000", "#ffffff"):
            root.setProperty("paper", QColor(paper))
            img = self.grabFramebuffer().convertToFormat(QImage.Format_RGB32)
            k = img.height() / self.height()
            box = QRectF(self.width() / 2 - 60, self.height() / 2 - 60, 120, 120)
            shots.append(img.copy(round(box.x() * k), round(box.y() * k), round(120 * k), round(120 * k)))
        root.setProperty("paper", QColor(0, 0, 0, 0))
        for i in hidden:
            i.setVisible(True)
        dark, white = shots
        out = QImage(dark.size(), QImage.Format_ARGB32)
        for py in range(out.height()):
            for px in range(out.width()):
                p, q = dark.pixelColor(px, py), white.pixelColor(px, py)
                a = max(0, min(255, 255 - (q.green() - p.green())))
                out.setPixelColor(px, py, QColor(*(min(255, round(v * 255 / a)) for v in (p.red(), p.green(), p.blue())), a) if a else QColor(0, 0, 0, 0))
        out.scaled(side, side, Qt.KeepAspectRatio, Qt.SmoothTransformation).save(path)

    def show_home(self, on):
        if on != self.at_home:
            self.at_home = on
            self.rootObject().setProperty("desk", on)
            if not on:
                self.cat.call()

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
        c = self.cat
        c.nap_after = self.st["nap"]
        want = 1.0 if self.at_home else 2.35 if self.st["coat"] == DRAFT else 1.75 * (self.st["size"] / 100) ** .35
        c.scale += (want - c.scale) * min(1.0, dt * 7)
        if self.at_home and c.x is not None and self.width() > 300:
            spots = furnish(0, self.width(), self.height() - self.BAR, self.st["home_at"] / 100, c.scale)
            if c.home is None or c.home.leaving:
                c.send_home(Home(*spots))
            else:
                c.home.fit(*spots)
        rest = (self.width() / 2 + 40, self.height() * (.9 if self.st["coat"] == DRAFT else .8))
        # nobody plays with it: it shows its face, larger while it is being made
        c.lock = 1.12 if self.cur is None and not self.at_home and not c.home and not c.ball and not c.action else None
        c.area = (0, 0, self.width(), self.height())
        c.update(dt, self.cur or rest, self.buttons)
        c.sounds = []
        dpr = self.devicePixelRatioF()
        k = place(self.item, self.fx, c, self.st["coat"], c.x, c.y, dpr, self.st["pixel"])
        if self.st["yarn"] and not self.at_home and self.width() > 300:
            if c.yarn is None and not c.home:
                c.yarn = Yarn(self.width() * .3, self.height() * .8, (0, self.height() * .5, self.width(), self.height()))
                c.yarn.kick(.1, 500)
                c.yarn.fun = 2
        elif c.yarn:
            c.yarn.leaving = True
        self.room.put(c, self.item, k=k, dpr=dpr)

    def mouseMoveEvent(self, e):
        self.cur = (e.position().x(), e.position().y())

    def leaveEvent(self, e):
        self.cur, self.buttons = None, 0

    def mousePressEvent(self, e):
        self.buttons = e.buttons().value

    mouseReleaseEvent = mousePressEvent
    mouseDoubleClickEvent = mousePressEvent


class Swatch(QAbstractButton):
    """One cat to pick: its face, or a disc in its colours while there is no picture of it."""

    def __init__(self, name):
        super().__init__(checkable=True, autoExclusive=False)
        self.name = name
        self.setFixedSize(48, 48)
        self.setToolTip(CAST[name]["name"])
        self.setAccessibleName(CAST[name]["name"])
        self.setCursor(Qt.PointingHandCursor)
        folder = os.path.join(HERE, "icons") if name in PRESETS else OWN
        pic = QPixmap(os.path.join(folder, name + ".png"))
        self.face = pic.copy(pic.width() * 30 // 256, 0, pic.width() * 196 // 256, pic.height() * 196 // 256) if not pic.isNull() else pic

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        c, mid = CAST[self.name]["colors"], QPointF(24, 24)
        lit = self.isChecked() or self.hasFocus()
        if lit or self.underMouse():
            qp.setPen(QPen(QColor(TEAL if lit else "#7f918b"), 3 if self.isChecked() else 1.5))
            qp.drawEllipse(mid, 22, 22)
        disc = QPainterPath()
        disc.addEllipse(mid, 18, 18)
        qp.setClipPath(disc)
        if self.face.isNull():
            qp.fillRect(self.rect(), QColor(c["fur"]))
            qp.fillRect(QRectF(0, 28, 48, 5), QColor(c["collar"]))
        else:
            qp.fillRect(self.rect(), QColor(c["stage"]))
            qp.drawPixmap(QRectF(6, 7, 36, 36), self.face, QRectF(self.face.rect()))
        qp.setClipping(False)
        qp.setPen(QPen(INK, 1.4))
        qp.drawPath(disc)


class Switch(QCheckBox):
    """A checkbox that looks like a switch; the whole row can be clicked."""

    def __init__(self, text, on):
        super().__init__(text)
        self.setChecked(on)
        self.setMinimumHeight(40)
        self.setCursor(Qt.PointingHandCursor)
        self.at = float(on)
        self.colours = DARK
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(140)
        self.anim.setEasingCurve(QEasingCurve.OutCubic)
        self.anim.valueChanged.connect(self._slide)
        self.toggled.connect(self._flip)

    def _flip(self, on):
        self.anim.stop()
        self.anim.setStartValue(self.at)
        self.anim.setEndValue(float(on))
        self.anim.start()

    def _slide(self, v):
        self.at = v
        self.update()

    def hitButton(self, pos):
        return self.rect().contains(pos)

    def sizeHint(self):
        return QSize(self.fontMetrics().horizontalAdvance(self.text()) + 70, 40)

    def paintEvent(self, e):
        qp = QPainter(self)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.setOpacity(1 if self.isEnabled() else .5)
        c, y, x = self.colours, self.height() / 2, self.width() - 44
        qp.setPen(QColor(c["fg"]))
        f = self.font()
        f.setPixelSize(14)
        qp.setFont(f)
        qp.drawText(self.rect(), Qt.AlignVCenter | Qt.AlignLeft, self.text())
        a, b = QColor(c["line"]), QColor(TEAL)
        track = QColor.fromRgbF(*(p + (q - p) * self.at for p, q in zip(a.getRgbF()[:3], b.getRgbF()[:3])))
        qp.setPen(QPen(QColor(AMBER), 2) if self.hasFocus() else Qt.NoPen)
        qp.setBrush(track)
        qp.drawRoundedRect(QRectF(x, y - 12, 42, 24), 12, 12)
        qp.setPen(Qt.NoPen)
        qp.setBrush(QColor("#ffffff"))
        qp.drawEllipse(QPointF(x + 12 + 18 * self.at, y), 8.5, 8.5)


class SettingsWindow(QWidget):
    changed = Signal(str)
    action = Signal(str)
    sample = Signal(str)
    quit_requested = Signal()

    def __init__(self, st, host):
        super().__init__()
        self.st, self.host = st, host
        self.setObjectName("root")
        self.setAttribute(Qt.WA_StyledBackground)
        self.setWindowTitle("Mauskat")
        self.setMinimumWidth(820)                # the height follows the longest page
        self.icons, self.switches, self.sliders = [], {}, {}
        row = QHBoxLayout(self)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)
        row.addWidget(self._rail())
        main = QVBoxLayout()
        main.setContentsMargins(20, 20, 20, 20)
        main.setSpacing(16)
        self.stage = Stage(st)
        main.addWidget(self.stage)
        self.warn = label("", "warn", True)
        self.warn.hide()
        main.addWidget(self.warn)
        self.pages = QStackedWidget()
        self.making = False                      # the cat maker takes the place of the cat page
        self.maker = Maker(self.stage.portrait)
        self.maker.finished.connect(self.made)
        self.maker.deleted.connect(self.gone)
        self.icons += [(self.maker.dice, lambda: "dices"), (self.maker.share, lambda: "share-2"), (self.maker.bin, lambda: "trash-2")]
        for page in (self._cat(), self._mouse(), self._sound(), self._home(), self._general(), self.maker):
            self.pages.addWidget(page)
        main.addWidget(self.pages, 1)
        row.addLayout(main, 1)
        self.open(0)
        self.refresh()
        need = max(660, self.minimumSizeHint().height())
        room = self.screen().availableGeometry().height() - 48
        if need > room:                          # a short screen: the preview gives way, the controls stay readable
            self.stage.setFixedHeight(max(140, self.stage.height() - (need - room)))
            need = min(need, max(room, self.minimumSizeHint().height()))
        self.resize(820, need)
        self.setFocus()                          # no ring around the first section until Tab is used

    # -- the frame -----------------------------------------------------------------
    def _rail(self):
        rail = QWidget()
        rail.setObjectName("rail")
        rail.setAttribute(Qt.WA_StyledBackground)
        rail.setFixedWidth(196)
        col = QVBoxLayout(rail)
        col.setContentsMargins(14, 20, 14, 16)
        col.setSpacing(4)
        head = QHBoxLayout()
        head.setSpacing(10)
        logo = QLabel()
        logo.setPixmap(app_icon().pixmap(QSize(34, 34)))
        head.addWidget(logo)
        head.addWidget(label("Mauskat", "brand"), 1)
        col.addLayout(head)
        col.addSpacing(16)
        self.nav = QButtonGroup(self)
        for i, (text, pic) in enumerate((("Cat", "paw-print"), ("Mouse", "mouse-pointer-2"), ("Sound", "volume-2"), ("Home", "house"),
                                         ("General", "settings"))):
            b = QPushButton("  " + text)
            b.setObjectName("nav")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.icons.append((b, lambda pic=pic: pic))
            self.nav.addButton(b, i)
            col.addWidget(b)
        self.nav.idClicked.connect(self.open)
        col.addStretch()
        self.home = QPushButton()
        self.home.setObjectName("main")
        self.home.clicked.connect(lambda: self.set("home", not self.st["home"]))
        col.addWidget(self.home)
        col.addSpacing(8)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        for tip, pic, do in ((lambda: "Resume" if self.st["paused"] else "Pause", lambda: "play" if self.st["paused"] else "pause",
                              lambda: self.set("paused", not self.st["paused"])),
                             (lambda: "Light theme" if self.st["dark"] else "Dark theme", lambda: "sun" if self.st["dark"] else "moon",
                              lambda: self.set("dark", not self.st["dark"])),
                             (lambda: "Quit Mauskat", lambda: "power", self.quit_requested.emit)):
            b = QPushButton()
            b.setObjectName("icon")
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, do=do: do())
            self.icons.append((b, pic, tip))
            foot.addWidget(b)
        foot.addStretch()
        col.addLayout(foot)
        return rail

    def open(self, i):
        self.nav.button(i).setChecked(True)
        self.stage.show_home(i == 3)
        self.stage.show_coat(DRAFT if i == 0 and self.making else None)
        if i == 0 and self.making:
            i = 5
        if i == self.pages.currentIndex():
            return
        self.pages.setCurrentIndex(i)
        page = self.pages.currentWidget()
        veil = QGraphicsOpacityEffect(page)
        page.setGraphicsEffect(veil)
        fade = QVariantAnimation(page)
        fade.setDuration(150)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.valueChanged.connect(veil.setOpacity)
        fade.finished.connect(lambda: page.setGraphicsEffect(None))
        fade.start(QVariantAnimation.DeleteWhenStopped)

    def _page(self, title, note=""):
        page = QWidget()
        col = QVBoxLayout(page)
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(10)
        col.addWidget(label(title, "title"))
        if note:
            col.addWidget(label(note, "note", True))
        return page, col

    def _card(self, col):
        card = QFrame()
        card.setObjectName("card")
        inner = QVBoxLayout(card)
        inner.setContentsMargins(18, 10, 18, 10)
        inner.setSpacing(2)
        col.addWidget(card)
        return inner

    # -- sections ------------------------------------------------------------------
    def _cat(self):
        page, col = self._page("Cat")
        card = self._card(col)
        self.coats = QButtonGroup(self)
        self.coats.idClicked.connect(lambda i: self.set("coat", self.coats.button(i).name))
        self.rows = []
        for own in (False, True):                # the cats of the house, then yours
            line = QHBoxLayout()
            line.setSpacing(3)
            self.rows.append(line)
            if own:
                strip = QWidget()
                line.setContentsMargins(0, 0, 0, 0)
                strip.setLayout(line)
                self.shelf = QScrollArea()
                self.shelf.setWidgetResizable(True)
                self.shelf.setFrameShape(QFrame.NoFrame)
                self.shelf.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                self.shelf.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
                self.shelf.setFixedHeight(50)
                self.shelf.setWidget(strip)
                self.shelf.wheelEvent = lambda e: self.shelf.horizontalScrollBar().setValue(
                    self.shelf.horizontalScrollBar().value() - (e.angleDelta().y() or e.angleDelta().x()) // 2)
                more = QHBoxLayout()
                more.setSpacing(8)
                more.addWidget(self.shelf, 1)
                self.change = QPushButton(" Edit")
                self.change.clicked.connect(lambda: self.make(True))
                more.addWidget(self.change)
                b = QPushButton(" Make your own")
                b.clicked.connect(lambda: self.make(False))
                self.icons += [(self.change, lambda: "pencil"), (b, lambda: "plus")]
                more.addWidget(b)
                card.addLayout(more)
            else:
                card.addLayout(line)
        self.who = label("", "note")
        card.addWidget(self.who)
        self.line_up()
        card = self._card(col)
        self._switch(card, "pixel", "Pixel art, for every cat")
        self._slider(card, "size", "Size", 50, 220, "%")
        self._slider(card, "gap", "Distance to the cursor", 0, 250, "%")
        self._slider(card, "nap", "Falls asleep after", 4, 90, " s")
        col.addStretch()
        return page

    def line_up(self):
        """Puts out one button for every cat; called again after one was made, changed or deleted."""
        for b in self.coats.buttons():
            self.coats.removeButton(b)
        for own, line in enumerate(self.rows):
            while line.count():
                thing = line.takeAt(0).widget()
                if thing:
                    thing.hide()
                    thing.deleteLater()
            for name in CAST:
                if name != DRAFT and (name not in PRESETS) == bool(own):
                    s = Swatch(name)
                    s.setChecked(name == self.st["coat"])
                    self.coats.addButton(s)
                    line.addWidget(s)
                    if s.isChecked() and own:
                        QTimer.singleShot(0, s, lambda s=s: self.shelf.ensureWidgetVisible(s))
            if own and not line.count():
                line.addWidget(label("Your own cats will sit here.", "note"))
            line.addStretch()

    def showEvent(self, e):
        super().showEvent(e)
        QTimer.singleShot(700, self, self.missing_faces)

    def missing_faces(self):
        """Files that were dropped into the folder by hand have no picture yet."""
        lost = [n for n in CAST if n not in PRESETS and n != DRAFT and not os.path.exists(os.path.join(OWN, n + ".png"))]
        if lost and self.stage.isVisible():
            for n in lost:
                self.stage.portrait(n, os.path.join(OWN, n + ".png"))
            self.line_up()

    # -- the cat maker ---------------------------------------------------------------
    def make(self, edit):
        self.maker.begin(self.st["coat"], edit and self.st["coat"] not in PRESETS)
        self.making = True
        self.stage.show_coat(DRAFT)
        self.open(0)
        self.maker.name.setFocus()

    def made(self, coat):
        """The maker is done; coat is the cat it saved, or empty."""
        self.making = False
        self.stage.show_coat()
        self.open(0)
        if coat:
            self.st["coat"] = coat
            self.line_up()
            self.refresh("coat")
            self.changed.emit("coat")

    def gone(self, coat):
        """The cat called coat was deleted."""
        if self.st["coat"] == coat:
            self.st["coat"] = DEFAULT
        CAST.pop(coat, None)
        self.made(self.st["coat"])

    def _mouse(self):
        page, col = self._page("Mouse")
        title = col.takeAt(0).widget()             # the cursor choice shares the title line, so the page grows no taller
        head = QHBoxLayout()
        head.setSpacing(10)
        head.addWidget(title)
        head.addStretch()
        self._pointer(head)
        col.insertLayout(0, head)
        card = self._card(col)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(6)
        for i, (what, then) in enumerate(HANDS):
            grid.addWidget(label(what), i % 4, i // 4 * 2)
            grid.addWidget(label(then, "note"), i % 4, i // 4 * 2 + 1)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(3, 1)
        card.addSpacing(4)
        card.addLayout(grid)
        card.addSpacing(4)
        self._switch(self._card(col), "yarn", "Ball of yarn to chase around")
        grid = QGridLayout()
        grid.setSpacing(8)
        for i, (text, name) in enumerate(TRICKS):
            b = QPushButton(text)
            b.clicked.connect(lambda _=False, n=name: (self.stage.cat.trick(n), self.action.emit(n)))
            grid.addWidget(b, i // 5, i % 5)
        col.addLayout(grid)
        col.addStretch()
        return page

    def _pointer(self, line):
        """Dot or system cursor as two segments, with the dot's shapes beside them."""
        self.strip = QWidget()
        shapes = QHBoxLayout(self.strip)
        shapes.setContentsMargins(0, 0, 0, 0)
        shapes.setSpacing(0)
        for shape, text in SHAPES:
            pic = QLabel()
            pic.setFixedSize(26, 26)
            pic.setAlignment(Qt.AlignCenter)
            pic.setPixmap(self._shape(shape))
            pic.setToolTip(text)
            pic.setAccessibleName(text)
            shapes.addWidget(pic)
        self.strip_fade = QGraphicsOpacityEffect(self.strip)
        self.strip.setGraphicsEffect(self.strip_fade)
        line.addWidget(self.strip)
        self.pointer_note = label("", "note")
        line.addWidget(self.pointer_note)
        line.addSpacing(6)
        line.addWidget(label("Cursor"))
        segs = QFrame()
        segs.setObjectName("segs")
        row = QHBoxLayout(segs)
        row.setContentsMargins(2, 2, 2, 2)
        row.setSpacing(2)
        self.pointers = QButtonGroup(self)
        for value, text, tip in (("dot", "Dot", "Mauskat's dot: changes shape like a normal cursor. Your own cursor is "
                                                "back while paused and when Mauskat is closed."),
                                 ("system", "System", "Your own cursor, as always")):
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setToolTip(tip)
            b.setAccessibleName(f"{text} cursor")
            b.setProperty("value", value)
            b.clicked.connect(lambda _=False, v=value: self.set("pointer", v))
            self.pointers.addButton(b)
            row.addWidget(b)
        self.pointers.buttons()[0].setEnabled(self.host.can_pointer)
        line.addWidget(segs)

    def _shape(self, shape):
        ratio = self.devicePixelRatioF()
        img, _ = pointer.render(shape, 1.0, round(21 * ratio))
        pic = QPixmap.fromImage(img)
        pic.setDevicePixelRatio(ratio)
        return pic

    def pointer_failed(self, failed):
        self.failed = failed
        self.refresh("pointer")

    def _sound(self):
        page, col = self._page("Sound")
        card = self._card(col)
        desk = QHBoxLayout()
        desk.setSpacing(6)
        for key, text in MIXER:
            strip = QVBoxLayout()
            strip.setSpacing(4)
            value = label(f"{self.st[key]}%", "value")
            s = QSlider(Qt.Vertical)
            s.setRange(0, 100)
            s.setValue(self.st[key])
            s.setMinimumHeight(74)
            s.setMinimumWidth(44)
            s.setAccessibleName(text)
            s.valueChanged.connect(lambda n, k=key, v=value: (v.setText(f"{n}%"), self.set(k, n)))
            test = QPushButton()
            test.setObjectName("icon")
            test.setToolTip("Play " + text.lower())
            test.setAccessibleName("Play " + text.lower())
            test.clicked.connect(lambda _=False, k=key: self._try(k))
            s.sliderReleased.connect(lambda k=key: self._try(k))
            self.icons.append((test, lambda: "play"))
            self.sliders[key] = (s, test)
            for thing in (value, s, label(text), test):
                strip.addWidget(thing, 1 if thing is s else 0, Qt.AlignHCenter)
            desk.addLayout(strip, 1)
            if key == "volume":
                bar = QFrame()
                bar.setFixedWidth(1)
                bar.setObjectName("bar")
                self.bar = bar
                desk.addWidget(bar)
        card.addLayout(desk)
        card = self._card(col)
        self._switch(card, "sound", "Sounds")
        self._switch(card, "hush", "Get quieter while I click a lot")
        return page

    def _try(self, key):
        self.sample.emit(key)
        self.stage.cat.trick({"voice": "meow", "purr": "stretch"}.get(key, "swipe")) if key != "food" else None

    def _home(self):
        page, col = self._page("Home", "Off duty, the cat leaves your cursor alone and lives on the taskbar: it eats, plays, washes, "
                                       "and sleeps in its house. Stroke it with the cursor and it purrs.")
        card = self._card(col)
        self._slider(card, "home_at", "Where the house stands", 0, 100, "%")
        if self.host.shortcut:
            line = QHBoxLayout()
            line.addWidget(label("Send it home or call it back"))
            line.addStretch()
            line.addWidget(label(self.host.shortcut, "value"))
            card.addSpacing(8)
            card.addLayout(line)
            card.addSpacing(8)
        col.addStretch()
        return page

    def _general(self):
        page, col = self._page("General")
        card = self._card(col)
        a = Switch("Start at login", self.host.autostart())
        a.toggled.connect(self.host.set_autostart)
        self.switches["autostart"] = a
        card.addWidget(a)
        col.addStretch()
        return page

    def _switch(self, col, key, text):
        s = self.switches[key] = Switch(text, self.st[key])
        s.toggled.connect(lambda v: self.set(key, v))
        col.addWidget(s)
        return s

    def _slider(self, col, key, text, lo, hi, unit):
        h = QHBoxLayout()
        h.setSpacing(14)
        name = label(text)
        name.setFixedWidth(172)
        s = QSlider(Qt.Horizontal)
        s.setRange(lo, hi)
        s.setValue(self.st[key])
        s.setMinimumHeight(36)
        s.setAccessibleName(text)
        v = label(f"{self.st[key]}{unit}", "value")
        v.setFixedWidth(48)
        v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        s.valueChanged.connect(lambda n: (v.setText(f"{n}{unit}"), self.set(key, n)))
        for thing in (name, s, v):
            h.addWidget(thing, 1 if thing is s else 0)
        col.addLayout(h)

    # -- state -----------------------------------------------------------------------
    def set(self, key, value):
        if self.st[key] == value:
            return
        self.st[key] = value
        self.refresh(key)
        self.changed.emit(key)

    def refresh(self, key=None):
        st = self.st
        c = DARK if st["dark"] else LIGHT
        if key in (None, "dark"):
            self.setStyleSheet(STYLE.format(teal=TEAL, amber=AMBER, warn="#e9975a" if st["dark"] else "#a34f12", **c,
                                            arrow=os.path.join(HERE, "icons", "ui", f"chevron-{'dark' if st['dark'] else 'light'}.svg").replace("\\", "/")))
            self.bar.setStyleSheet(f"background:{c['line']};")
            self.stage.rootObject().setProperty("dark", st["dark"])
            self.stage.setClearColor(QColor(c["bg"]))
            for s in self.switches.values():
                s.colours = c
                s.update()
            for s in self.maker.wells.values():
                s.fg = c["fg"]
                s.update()
        if key in (None, "dark", "paused"):
            for b, pic, *tip in self.icons:
                b.setIcon(icon(pic(), c["fg"]))
                b.setIconSize(QSize(18, 18))
                if tip:
                    b.setToolTip(tip[0]())
                    b.setAccessibleName(tip[0]())
        if key in (None, "coat"):
            who = look(st["coat"])
            self.who.setText(f"<b>{who['name']}</b>&nbsp; {who['motto']}")
            self.change.setVisible(st["coat"] not in PRESETS)
            for b in self.coats.buttons():
                b.setChecked(b.name == st["coat"])
        if key in (None, "home", "paused"):
            self.home.setText(" Call it back" if st["home"] else " Send it home")
            self.home.setIcon(icon("mouse-pointer-2" if st["home"] else "house", "#ffffff"))
            self.home.setToolTip(self.host.shortcut or "")
            self.home.setEnabled(not st["paused"])
        if key in (None, "pointer", "paused"):
            for b in self.pointers.buttons():
                b.setChecked(b.property("value") == st["pointer"])
            note = ""
            if not self.host.can_pointer:
                note = "This system lets no app replace the cursor."
            elif getattr(self, "failed", False) and st["pointer"] == "dot":
                note = "Could not be switched on here."
            self.pointer_note.setText(note)
            self.pointer_note.setVisible(bool(note))
            self.strip.setVisible(not note)
            self.strip_fade.setOpacity(1.0 if st["pointer"] == "dot" else .4)
        if key in (None, "sound", "yarn"):
            for name in ("sound", "yarn"):
                self.switches[name].setChecked(st[name])
            for s, test in self.sliders.values():
                s.setEnabled(st["sound"])
                test.setEnabled(st["sound"])
            self.switches["hush"].setEnabled(st["sound"])
