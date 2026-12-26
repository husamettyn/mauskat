"""Hands the skeleton to the shader; draws particles with QPainter."""
import math
import os

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QMatrix4x4, QPainter, QPainterPath, QPen, QTransform, QVector4D

from .characters import uniforms
from .rig import build

INK = QColor("#3b2620")
EXTENT = 78      # half the side of the drawing square, in units
GROUND = .64     # height of the feet within the square
PEN = 1.55


def _mat(cols):
    return QMatrix4x4(*[cols[c][r] for r in range(4) for c in range(4)])


def push(item, cat, who, pixels):
    """Writes the current state of cat, as character `who`, into a CatView item. pixels: square side in device pixels."""
    g = build(cat, who["shape"])
    pr = g["prims"]
    for i in range(12):
        (a, ra, b, rb), (c, rc, d, rd) = pr[2 * i], pr[2 * i + 1]
        item.setProperty(f"p{i}", _mat(((*a, ra), (*b, rb), (*c, rc), (*d, rd))))
    for name in ("head", "body"):
        f, u, s, o = g[name]
        item.setProperty(name, _mat(((*f, 0), (*u, 0), (*s, 0), (*o, 1))))
    p = cat.p
    item.setProperty("neck", QVector4D(*g["neck"], 0))
    item.setProperty("axis", QVector4D(*g["axis"], 0))
    item.setProperty("shadow", QVector4D(*g["shadow"]))
    item.setProperty("face", QVector4D(p["eye"], p["mouth"], p["happy"], p["wide"]))
    # at small sizes the outline gets relatively thicker to stay readable
    pen = PEN * max(1.0, min(1.5, 170 / max(pixels, 1)))
    item.setProperty("misc", QVector4D(cat.t % 1000, cat.dizzy.x, cat.run.x, pen))
    item.setProperty("unit", 2 * EXTENT / max(pixels, 1))
    if item.property("coatName") != who["slug"]:
        for key, col in (("fur", "fur"), ("shade", "shade"), ("light", "belly"), ("mark", "mark"), ("collar", "collar"), ("eyec", "eyes")):
            item.setProperty(key, QColor(who["colors"][col]))
        for key, v in uniforms(who).items():
            item.setProperty(key, QVector4D(*v))
        item.setProperty("ink", INK)
        item.setProperty("coatName", who["slug"])
    return g


def paint_particles(qp: QPainter, cat, who):
    light = QColor(who["colors"]["belly"])
    qp.setRenderHint(QPainter.Antialiasing)
    for q in cat.particles:
        a = 1 - q.age / q.life
        grow = min(1, q.age / .18)
        x, y = q.x, q.y
        if q.kind == "dust":
            c = QColor(light)
            c.setAlphaF(a * a * .75)
            qp.setPen(Qt.NoPen)
            qp.setBrush(c)
            r = q.size * (1.7 - a * .9)
            qp.drawEllipse(QPointF(x, y), r, r * .8)
        elif q.kind == "zed":
            path = QPainterPath()
            font = QFont("sans-serif")
            font.setBold(True)
            font.setPixelSize(20)
            path.addText(QPointF(-6, 6), font, "z")
            k = q.size * (1.6 - a * .7) / 20 * grow
            path = QTransform().translate(x + math.sin(q.age * 2.4) * 4, y).rotate(math.sin(q.age * 2) * 9).scale(k, k).map(path)
            qp.setOpacity(min(1, a * 5))
            qp.setPen(QPen(INK, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            qp.setBrush(Qt.NoBrush)
            qp.drawPath(path)
            qp.fillPath(path, light)
        elif q.kind == "heart":
            k = q.size / 5 * ((1 + .25 * math.sin(math.pi * grow)) * grow)
            h = QPainterPath(QPointF(0, 4))
            h.cubicTo(QPointF(-8, -2), QPointF(-4, -7), QPointF(0, -3))
            h.cubicTo(QPointF(4, -7), QPointF(8, -2), QPointF(0, 4))
            h = QTransform().translate(x, y).scale(k, k).map(h)
            qp.setOpacity(min(1, a * 2))
            qp.setPen(QPen(INK, 1.6))
            qp.setBrush(QColor("#ea5f6b"))
            qp.drawPath(h)
        qp.setOpacity(1)
