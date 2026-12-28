"""Small things the settings window and the cat maker share."""
import os

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QWidget

from .settings import HERE

TEAL, AMBER = "#2f9c95", "#f2a65a"


def icon(name, colour):
    with open(os.path.join(HERE, "icons", "ui", name + ".svg"), encoding="utf-8") as f:
        svg = QSvgRenderer(QByteArray(f.read().replace("currentColor", colour).encode()))
    pic = QPixmap(60, 60)
    pic.fill(Qt.transparent)
    qp = QPainter(pic)
    svg.render(qp)
    qp.end()
    return QIcon(pic)


def label(text, name=None, wrap=False):
    out = QLabel(text)
    if name:
        out.setObjectName(name)
    out.setWordWrap(wrap)
    return out


class Shelf(QScrollArea):
    """Buttons of one size in rows that wrap with the width. Beyond `most` rows it scrolls, and half of the next row
    peeks out so you can tell there is more."""

    def __init__(self, side=48, gap=6, most=4):
        super().__init__()
        self.side, self.gap, self.most = side, gap, most
        self.things, self.breaks = [], set()
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.wall = _Wall(self)
        self.setWidget(self.wall)
        self.relayout()

    def fill(self, things, breaks=()):
        """things: the buttons, in order; breaks: indexes of the ones that begin a new row."""
        for t in self.things:
            t.hide()
            t.deleteLater()
        self.things, self.breaks = list(things), set(breaks)
        for t in self.things:
            t.setParent(self.wall)
            t.show()
        self.relayout()

    def relayout(self, width=None):
        pitch, width = self.side + self.gap, width or self.wall.width()
        cols = max(1, (width + self.gap) // pitch)
        across = pitch                   # once it wraps, the columns spread out to both edges
        if len(self.things) > cols > 1:
            across = self.side + (width - cols * self.side) / (cols - 1)
        col = row = 0
        for i, t in enumerate(self.things):
            if col and (col >= cols or i in self.breaks):
                col, row = 0, row + 1
            t.move(round(col * across), row * pitch)
            col += 1
        rows = row + 1
        self.wall.setMinimumHeight(rows * pitch - self.gap)
        self.setFixedHeight(rows * pitch - self.gap if rows <= self.most else round((self.most + .5) * pitch))


class _Wall(QWidget):
    """What the shelf scrolls; lays its buttons out again whenever its width changes."""

    def __init__(self, shelf):
        super().__init__()
        self.shelf = shelf

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if e.size().width() != e.oldSize().width():
            self.shelf.relayout()
