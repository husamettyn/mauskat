"""Small things the settings window and the cat maker share."""
import os

from PySide6.QtCore import QByteArray, Qt
from PySide6.QtGui import QIcon, QPainter, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import QLabel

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
