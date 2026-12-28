"""Hands the skeleton to the shader; draws particles with QPainter."""
import functools
import itertools
import math
import re

from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QFont, QMatrix4x4, QPainter, QPainterPath, QPen, QTransform, QVector4D

from . import props
from .characters import uniforms
from .rig import build, feet

INK = QColor("#3b2620")
CRISP = [False]  # set while a pixel-art item paints: no antialiasing, so every art pixel has one colour
EXTENT = 78      # half the side of the drawing square, in units
PEN = 1.55


CELLS = 52       # pixel art: pixels across the drawing square, whatever the size of the cat


def grid(pixels):
    """Pixel art for a square `pixels` device pixels wide: (device pixels per art pixel, art pixels across).
    Whole device pixels per art pixel, so every art pixel on screen has exactly the same size."""
    k = max(2, round(pixels / CELLS))
    return k, max(8, round(pixels / k))


PRIMS = tuple(f"p{i}" for i in range(12))


def push(item, cat, who, pixels, cells=0):
    """Writes the current state of cat, as character `who`, into a CatView item. pixels: square side in device pixels.
    cells: art pixels across for pixel art, 0 for the smooth drawing."""
    g = build(cat, who["shape"], who.get("species", "cat"))
    pr = g["prims"]
    for i, key in enumerate(PRIMS):
        # columns (a, ra), (b, rb), (c, rc), (d, rd), written row by row as QMatrix4x4 takes them
        (a, ra, b, rb), (c, rc, d, rd) = pr[2 * i], pr[2 * i + 1]
        item.setProperty(key, QMatrix4x4(a[0], b[0], c[0], d[0], a[1], b[1], c[1], d[1],
                                         a[2], b[2], c[2], d[2], ra, rb, rc, rd))
    for name in ("head", "body"):
        f, u, s, o = g[name]
        item.setProperty(name, QMatrix4x4(f[0], u[0], s[0], o[0], f[1], u[1], s[1], o[1],
                                          f[2], u[2], s[2], o[2], 0, 0, 0, 1))
    p = cat.p
    item.setProperty("neck", QVector4D(*g["neck"], 0))
    item.setProperty("axis", QVector4D(*g["axis"], 0))
    item.setProperty("shadow", QVector4D(*g["shadow"]))
    item.setProperty("face", QVector4D(p["eye"], p["mouth"], p["happy"], p["wide"]))
    # at small sizes the outline gets relatively thicker to stay readable
    pen = PEN * max(1.0, min(1.5, 170 / max(pixels, 1)))
    if cells:
        pixels = cells                                         # the shader draws one sample per art pixel
        pen = .8 * 2 * EXTENT / cells                          # a line one art pixel thick, without gaps
    item.setProperty("misc", QVector4D(cat.t % 1000, cat.dizzy.x, cat.run.x, pen))
    item.setProperty("ground", feet(cat))
    item.setProperty("unit", 2 * EXTENT / max(pixels, 1))
    name = f"{who['slug']} {who.get('rev', 0)} {bool(cells)}"  # rev counts the changes made in the cat maker
    if item.property("coatName") != name:
        for key, col in (("fur", "fur"), ("shade", "shade"), ("light", "belly"), ("mark", "mark"), ("collar", "collar"), ("eyec", "eyes"),
                         ("patch2", "patch"), ("eye2", "eyes2"), ("horn", "horn")):
            item.setProperty(key, QColor(who["colors"][col]))
        u = uniforms(who)
        u["pat3"] = (*u["pat3"][:3], 1 if cells else 0)
        if cells:
            u["pat2"] = (*u["pat2"][:3], 1)                    # one sample: an art pixel has one colour
        for key, v in u.items():
            item.setProperty(key, QVector4D(*v))
        item.setProperty("ink", INK)
        item.setProperty("coatName", name)
    return g


def paint_loader(qp, cat, who, k):
    """Dots circling over the head while the computer is busy."""
    qp.save()
    qp.translate(10 * (1 if math.cos(cat.yaw_c.x) >= 0 else -1), -84)
    qp.scale(k, k)
    for i in range(8):
        a = i / 8 * math.tau
        c = QColor(who["colors"]["collar"])
        glow = (i / 8 - cat.t * 1.1) % 1
        qp.setOpacity(k * (.25 + .75 * glow))
        qp.setPen(QPen(INK, 1.1))
        qp.setBrush(c)
        qp.drawEllipse(QPointF(math.cos(a) * 7, math.sin(a) * 7), 1.2 + .9 * glow, 1.2 + .9 * glow)
    qp.restore()


# The shapes of the z's and the speech bubble never change: built once (text outlines are slow to make), then only
# moved and scaled with QTransform.map(), which returns a new path and leaves these alone.
@functools.cache
def _zed():
    path = QPainterPath()
    font = QFont("sans-serif")
    font.setBold(True)
    font.setPixelSize(20)
    path.addText(QPointF(-6, 6), font, "z")
    return path


@functools.cache
def _bubble(side):
    bubble = QPainterPath()
    bubble.addRoundedRect(-20, -8, 40, 16, 8, 8)
    tip = QPainterPath(QPointF(-8 * side, 5))
    tip.lineTo(-11 * side, 13)
    tip.lineTo(-2 * side, 6)
    tip.closeSubpath()
    return bubble.united(tip)


@functools.cache
def _meow():
    font = QFont("sans-serif")
    font.setBold(True)
    font.setPixelSize(12)
    word = QPainterPath()
    word.addText(0, 0, font, "meow")
    box = word.boundingRect()
    return word, box.center().x(), box.center().y()


def paint_particles(qp: QPainter, cat, who):
    light = QColor(who["colors"]["belly"])
    qp.setRenderHint(QPainter.Antialiasing, not CRISP[0])
    if cat.wait.x > .02:
        paint_loader(qp, cat, who, cat.wait.x)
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
            k = q.size * (1.6 - a * .7) / 20 * grow
            path = QTransform().translate(x + math.sin(q.age * 2.4) * 4, y).rotate(math.sin(q.age * 2) * 9).scale(k, k).map(_zed())
            qp.setOpacity(min(1, a * 5))
            qp.setPen(QPen(INK, 2.6, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            qp.setBrush(Qt.NoBrush)
            qp.drawPath(path)
            qp.fillPath(path, light)
        elif q.kind == "meow":
            k, side = grow * (1 + .3 * math.sin(math.pi * grow)), 1 if x > 0 else -1
            bubble = QTransform().translate(x, y).scale(k, k).map(_bubble(side))
            word, cx, cy = _meow()
            word = QTransform().translate(x, y).scale(k, k).translate(-cx, -cy).map(word)
            qp.setOpacity(min(1, a * 5))
            qp.setPen(QPen(INK, 1.8, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            qp.setBrush(light)
            qp.drawPath(bubble)
            qp.fillPath(word, INK)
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


TINTS = {"room": "#4a3029", "room+": "#6b483b", "kibble": "#b0713d", "kibble+": "#c98a50"}


def tone(who, name):
    """A colour from props.py: ink, one of the character's own, lighter (+) or darker (-)."""
    if name == "ink":
        return INK
    if name == "shadow":
        return QColor(30, 18, 14, 46)
    if name in TINTS:
        return QColor(TINTS[name])
    c = QColor(who["colors"][name.rstrip("+-")])
    return c.lighter(122) if name.endswith("+") else c.darker(150) if name.endswith("-") else c


@functools.cache
def outline(path):
    """QPainterPath from an SVG path with absolute M, L, C and Z."""
    out = QPainterPath()
    out.setFillRule(Qt.WindingFill)
    for cmd, args in re.findall(r"([MLCZ])([^MLCZ]*)", path):
        p = [QPointF(*xy) for xy in itertools.batched(map(float, args.split()), 2)]
        if cmd == "M":
            out.moveTo(p[0])
        elif cmd == "L":
            out.lineTo(p[0])
        elif cmd == "C":
            out.cubicTo(*p)
        else:
            out.closeSubpath()
    return out


def paint_prop(qp, who, shapes):
    qp.setRenderHint(QPainter.Antialiasing, not CRISP[0])
    for fill, pen, path, drop, *hole in shapes:
        path = outline(path)
        if hole:                                  # keep the doorway open
            path = path.subtracted(outline(hole[0]))
        c = tone(who, fill)
        if pen < 1:
            qp.setPen(QPen(INK, pen) if pen else Qt.NoPen)
        else:
            qp.setPen(QPen(c, pen, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        qp.setBrush(c)
        qp.drawPath(path.translated(0, drop) if drop else path)


def pop(qp, shown):
    k = max(.001, shown * (1 + .5 * (1 - shown)))
    qp.scale(k, k)


def paint_bowl(qp, who, level, shown):
    """The food bowl, standing on (0, 0). level: how full, shown: 0..1 while it pops in or out."""
    pop(qp, shown)
    paint_prop(qp, who, props.BOWL["under"] + props.BOWL["food"][:math.ceil(level * len(props.BOWL["food"]))] + props.BOWL["over"])


def paint_yarn(qp, who, angle, shown):
    pop(qp, shown)
    paint_prop(qp, who, props.YARN["under"])
    qp.translate(0, -10)
    qp.rotate(math.degrees(angle))
    paint_prop(qp, who, props.YARN["ball"])


def paint_house(qp, who, part, shown):
    """part: "back" goes behind the cat, "front" in front of it while it is inside."""
    pop(qp, shown)
    paint_prop(qp, who, props.HOUSE[part])
