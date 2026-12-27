"""Mauskat's dot cursor: one small dot that changes shape with the state, like a normal cursor.

Every shape is painted once with QPainter and handed to the system, which draws the pointer itself:
no lag, and always the shape the application asked for. Linux gets an Xcursor theme, Windows gets
.cur and .ani files. The click point is the centre of the dot for every shape.

Animated Xcursor files loop, so a morph is written as quick frames that turn the plain dot into the
shape, then the finished shape with a delay of about 25 days. KWin, Mutter, Xwayland and the X server
restart the animation whenever the shape changes, so in practice it plays once.
"""
import hashlib
import math
import os
import struct

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPainterPath, QPainterPathStroker, QPen, QTransform

THEME_PREFIX = "mauskat-dot"
SIZES = (24, 32, 36, 48, 64, 72, 96)     # nominal sizes: Plasma's and GNOME's choices, HiDPI included
MORPH = 9                                 # frames from the plain dot to the shape; one more holds the shape
FRAME_MS = 15                             # 9 x 15 ms: a 135 ms morph
HOLD_MS = 0x7FFFFFFF                      # largest delay every reader takes as a positive int
SPIN, SPIN_MS = 30, 33                    # busy loops: 30 frames, one turn a second

INK = QColor("#2a1c19")
LIGHT = QColor("#fffaf3")
FILL = QColor("#f5a24b")
STOP = QColor("#e5484d")
INK_W, HALO, LINE_W = 1.0, 0.85, 1.6     # in units of 1/24 of the nominal size
DOT = 3.6                                 # radius of the plain dot
SMALL = 2.5                               # the dot when something else draws the eye

# Shapes that are painted; every other cursor name points at one of them.
DRAWN = ("default", "pointer", "text", "vertical-text", "crosshair", "cell", "move", "grab", "grabbing",
         "not-allowed", "wait", "progress", "help", "context-menu", "copy", "alias", "zoom-in", "zoom-out",
         "ns-resize", "ew-resize", "nesw-resize", "nwse-resize", "col-resize", "row-resize")
LOOPS = ("wait", "progress")

ALIASES = {
    "default": "arrow left_ptr top_left_arrow center_ptr right_ptr up-arrow down-arrow left-arrow right-arrow "
               "wayland-cursor x-cursor size-bdiag size-fdiag size-hor size-ver draped_box",
    "pointer": "hand hand1 hand2 pointing_hand 9d800788f1b08800ae810202380a0822 e29285e634086352946a0e7090d73106",
    "text": "xterm ibeam",
    "vertical-text": "",
    "crosshair": "cross tcross cross_reverse diamond_cross target dotbox icon pencil draft color-picker",
    "cell": "plus",
    "move": "fleur all-scroll size_all all-resize",
    "grab": "openhand 5aca4d189052212118709018842178c0 9141b49c8149039304290b508d208c40",
    "grabbing": "closedhand dnd-move dnd-none 05e88622050804100c20044008402080 4498f0e0c1937ffe01fd06f973665830 "
                "9081237383d90e509aa00f00170e968f fcf21c00b30f7e3f83fe0dfd12e71cff",
    "not-allowed": "no-drop forbidden crossed_circle circle dnd-no-drop X_cursor pirate 03b6e0fcb3499374a867c041f52298f0",
    "wait": "watch",
    "progress": "left_ptr_watch half-busy 00000000000000020006000e7e9ffc3f 08e8e1c95fe2fc01f976f1e063a24ccd "
                "3ecb610c1bf2410f44200f48c40d3599",
    "help": "question_arrow whats_this left_ptr_help 5c6cd98b3f3ebcb1f9c7f1c204630408 d9ce0ab605698f320427677b458ad60b",
    "context-menu": "dnd-ask",
    "copy": "dnd-copy 1081e37283d90000800003c07f3ef6bf 6407b0e94181790501fd1e167b474872 b66166c04f8c3109214a4fbd64a50fc8",
    "alias": "link dnd-link 3085a0e285430894940527032f8b26df 640fb0e74195791501fd1ed57b41487f "
             "a2a266d0498c3104214a47bd64ab0fc8",
    "zoom-in": "",
    "zoom-out": "",
    "ns-resize": "n-resize s-resize size_ver sb_v_double_arrow v_double_arrow top_side bottom_side sb_up_arrow "
                 "sb_down_arrow double_arrow 00008160000006810000408080010102",
    "ew-resize": "e-resize w-resize size_hor sb_h_double_arrow h_double_arrow left_side right_side sb_left_arrow "
                 "sb_right_arrow 028006030e0e7ebffc7f7070c0600140",
    "nesw-resize": "ne-resize sw-resize size_bdiag fd_double_arrow top_right_corner bottom_left_corner ur_angle "
                   "ll_angle fcf1c3c7cd4491d801f1e1c78f100000",
    "nwse-resize": "nw-resize se-resize size_fdiag bd_double_arrow top_left_corner bottom_right_corner ul_angle "
                   "lr_angle c7088f0f3e6c8088236ef8e1e3e70000",
    "col-resize": "split_h 14fef782d02440884392942c11205230",
    "row-resize": "split_v 2870a09082c103050810ffdffffe0204",
}


def names():
    """Every cursor name in the theme -> the painted shape it shows."""
    out = {d: d for d in DRAWN}
    for target, more in ALIASES.items():
        for n in more.split():
            out[n] = target
    return out


# -- geometry ------------------------------------------------------------------------------------------------
def clamp(v, lo=0.0, hi=1.0):
    return max(lo, min(hi, v))


def ease(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def out_cubic(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def span(t, a, b):
    """0 before a, 1 after b, eased in between."""
    return ease((t - a) / (b - a)) if b > a else float(t >= a)


def mix(a, b, t):
    return a + (b - a) * t


def disc(r, x=0.0, y=0.0):
    p = QPainterPath()
    p.addEllipse(QPointF(x, y), r, r)
    return p


def capsule(x0, y0, x1, y1, w):
    """A rounded bar from (x0, y0) to (x1, y1), w thick."""
    if math.hypot(x1 - x0, y1 - y0) < 1e-4:
        return disc(w / 2, x0, y0)
    p = QPainterPath()
    p.moveTo(x0, y0)
    p.lineTo(x1, y1)
    s = QPainterPathStroker()
    s.setWidth(w)
    s.setCapStyle(Qt.RoundCap)
    return s.createStroke(p).simplified()


def arc(r, start, sweep):
    """Open arc, angles in degrees, counter-clockwise from three o'clock (screen y points down)."""
    p = QPainterPath()
    box = QRectF(-r, -r, 2 * r, 2 * r)
    p.arcMoveTo(box, start)
    p.arcTo(box, start, sweep)
    return p


def head(angle, base, tip, half):
    """Arrow head pointing outward at `angle` (radians), from distance base to tip."""
    c, s = math.cos(angle), math.sin(angle)
    p = QPainterPath()
    p.moveTo(c * tip, s * tip)
    p.lineTo(c * base - s * half, s * base + c * half)
    p.lineTo(c * base + s * half, s * base - c * half)
    p.closeSubpath()
    return p


def moved(path, x, y, k=1.0, turn=0.0):
    tr = QTransform()
    tr.translate(x, y)
    tr.rotate(turn)
    tr.scale(k, k)
    return tr.map(path)


# An element: (kind, path, alpha, extra, k). k scales the ink and the rim, so a part can grow out of nothing.
#   body  - filled with a colour (extra), ink outline, light rim (the dot, bars)
#   line  - an ink stroke extra wide with a light rim (rings, ticks)
#   solid - filled with ink, light rim (arrow heads)
def body(path, a=1.0, colour=FILL, k=1.0):
    return ("body", path, a, colour, k)


def line(path, a=1.0, w=LINE_W, k=1.0):
    return ("line", path, a, w * k, k)


def solid(path, a=1.0, k=1.0):
    return ("solid", path, a, None, k)


def band(path, a=1.0, w=1.3, k=1.0):
    """A stroke drawn like the dot: coloured core, ink outline, light rim."""
    return ("band", path, a, w * k, k)


def grown(t, a=0.0, b=.5):
    """Width factor of a part that grows in between t = a and t = b."""
    return span(t, a, b)


def dot(r=DOT):
    return body(disc(r))


def badge(t, glyph):
    """A small sign that slides out to the lower right of the dot."""
    k = span(t, .1, 1)
    x = mix(2.0, 7.1, out_cubic(t))
    scaled = [(kind, moved(p, x, x, 1.3 * max(k, .01)), a, (w * k if kind == "line" else w), max(k, .01))
              for kind, p, a, w, _ in glyph]
    return [dot(mix(DOT, 3.2, ease(t)))] + (scaled if t > 0 else [])


def plus(half, w=LINE_W):
    p = QPainterPath()
    p.moveTo(-half, 0)
    p.lineTo(half, 0)
    p.moveTo(0, -half)
    p.lineTo(0, half)
    return line(p, 1, w)


def question():
    p = QPainterPath()
    p.moveTo(-1.6, -1.2)
    p.cubicTo(-1.6, -3.4, 1.7, -3.4, 1.7, -1.4)
    p.cubicTo(1.7, -0.2, 0, 0, 0, 1.2)
    return [line(p, 1, 1.45), solid(disc(.85, 0, 3.0))]


def menu():
    p = QPainterPath()
    for y in (-1.9, 0, 1.9):
        p.moveTo(-2.3, y)
        p.lineTo(2.3, y)
    return [line(p, 1, 1.25)]


def curl():
    p = QPainterPath()
    p.moveTo(-2.4, 2.4)
    p.cubicTo(-2.4, -0.6, -0.6, -1.8, 2.2, -1.8)
    tip = QPainterPath()
    tip.moveTo(3.4, -1.8)
    tip.lineTo(1.2, -3.7)
    tip.lineTo(1.2, 0.1)
    tip.closeSubpath()
    return [line(p, 1, 1.4), solid(tip)]


# -- the shapes ---------------------------------------------------------------------------------------------
def ring(r, t, a=0.0, b=.5, w=1.3):
    """A ring that grows its line out of nothing."""
    return band(disc(r), 1, w, grown(t, a, b))


def frame(shape, t):
    """Elements of one frame. t: 0..1 through the morph (a phase for the busy loops). t == 0 is the plain dot."""
    if t <= 0 and shape not in LOOPS and shape != "default":
        return [dot()]
    if shape == "default":
        k = clamp(t)                      # settles from the small dot into the plain one, with a slight swell
        r = DOT * (0.72 + 0.28 * (1 + 2.2 * (k - 1) ** 3 + 1.2 * (k - 1) ** 2))
        return [dot(r)]
    if shape == "pointer":
        return [ring(mix(DOT + 1.6, 8.0, out_cubic(t)), t), dot(mix(DOT, SMALL, ease(t)))]
    if shape in ("text", "vertical-text"):
        g = span(t, 0, .7)
        w, h = mix(2 * DOT, 1.9, g), mix(2 * DOT, 16.0, g)
        bar = capsule(0, -(h - w) / 2, 0, (h - w) / 2, w)
        s = span(t, .45, 1)
        if s > 0:
            y = h / 2 - 0.95
            cap = mix(1.9, 6.4, s)
            bar = bar.united(capsule(-(cap - 1.9) / 2, -y, (cap - 1.9) / 2, -y, 1.9))
            bar = bar.united(capsule(-(cap - 1.9) / 2, y, (cap - 1.9) / 2, y, 1.9))
        return [body(moved(bar, 0, 0, 1, 90 if shape == "vertical-text" else 0))]
    if shape == "crosshair":
        g = out_cubic(t)
        p = QPainterPath()
        for a in range(4):
            c, s = math.cos(a * math.pi / 2), math.sin(a * math.pi / 2)
            p.moveTo(c * mix(DOT + 1.2, 4.4, g), s * mix(DOT + 1.2, 4.4, g))
            p.lineTo(c * mix(DOT + 1.6, 9.6, g), s * mix(DOT + 1.6, 9.6, g))
        return [line(p, 1, 1.5, grown(t)), dot(mix(DOT, 1.8, ease(t)))]
    if shape == "cell":
        g = ease(t)
        w, half = mix(2 * DOT, 3.2, g), mix(DOT, 7.0, g)
        p = capsule(-(half - w / 2), 0, half - w / 2, 0, w).united(capsule(0, -(half - w / 2), 0, half - w / 2, w))
        return [body(p)]
    if shape in ("move", "ns-resize", "ew-resize", "nesw-resize", "nwse-resize"):
        ways = dict(move=(0, 90, 180, 270), **{"ns-resize": (90, 270), "ew-resize": (0, 180),
                                                "nesw-resize": (315, 135), "nwse-resize": (225, 45)})[shape]
        g = out_cubic(t)
        tip = 9.9 if shape == "move" else 10.3
        k = grown(t, 0, .4)
        heads = [solid(head(math.radians(a), mix(DOT + 1.4, tip - 3.7, g), mix(DOT + 2.2, tip, g), mix(.6, 2.9, g)),
                       1, k) for a in ways]
        return heads + [dot(mix(DOT, 3.0, ease(t)))]
    if shape in ("col-resize", "row-resize"):
        g = span(t, 0, .7)
        w, h = mix(2 * DOT, 2.2, g), mix(2 * DOT, 13.0, g)
        bar = capsule(0, -(h - w) / 2, 0, (h - w) / 2, w)
        o = out_cubic(t)
        heads = [solid(head(a, mix(DOT + 1.4, 4.4, o), mix(DOT + 2.2, 9.2, o), mix(.6, 2.7, o)), 1, grown(t, 0, .4))
                 for a in (0, math.pi)]
        turn = 90 if shape == "row-resize" else 0
        return [(k, moved(p, 0, 0, 1, turn), a, w, z) for k, p, a, w, z in heads + [body(bar)]]
    if shape == "grab":
        r = mix(DOT + 1.6, 7.6, out_cubic(t))
        p = QPainterPath()
        for a in (45, 135, 225, 315):
            p.addPath(arc(r, a - 27, 54))
        return [band(p, 1, 1.3, grown(t)), dot(mix(DOT, 3.0, ease(t)))]
    if shape == "grabbing":
        return [ring(mix(DOT + 1.5, 5.9, out_cubic(t)), t, 0, .45, 1.5), dot(mix(DOT, 2.6, ease(t)))]
    if shape == "not-allowed":
        g = out_cubic(t)
        k = mix(DOT / 7.9, 1.0, g)        # the dot swells, takes on red, opens up, and a bar crosses it
        r, w = 6.9 * k, 2.0
        hole = (r - w / 2) * span(t, .05, .6)
        sign = disc(r + w / 2)
        if hole > .05:
            sign = sign.subtracted(disc(hole))
        d = r * math.sqrt(.5) * span(t, .3, .9)
        if d > .05:
            sign = sign.united(capsule(-d, -d, d, d, w).intersected(disc(r)))
        c = span(t, 0, .5)
        colour = QColor.fromRgbF(*(mix(x, y, c) for x, y in zip(FILL.getRgbF()[:3], STOP.getRgbF()[:3])))
        return [body(sign, 1, colour)]
    if shape == "wait":
        turn = -360 * t
        sweep = 110 + 70 * math.sin(2 * math.pi * t)
        return [band(arc(7.6, turn, sweep), 1, 1.5), dot()]
    if shape == "progress":
        a = 2 * math.pi * t - math.pi / 2
        return [body(disc(1.8, 7.6 * math.cos(a), 7.6 * math.sin(a))), dot()]
    if shape == "help":
        return badge(t, question())
    if shape == "context-menu":
        return badge(t, menu())
    if shape == "copy":
        return badge(t, [plus(2.3, 1.55)])
    if shape == "alias":
        return badge(t, curl())
    if shape in ("zoom-in", "zoom-out"):
        g = out_cubic(t)
        r = mix(DOT + 1.5, 5.6, g)
        c = math.sqrt(.5)
        handle = QPainterPath()
        handle.moveTo(c * (r + 1.1), c * (r + 1.1))
        handle.lineTo(c * mix(r + 1.2, 10.4, g), c * mix(r + 1.2, 10.4, g))
        half = mix(DOT * .7, 2.4, g)
        p = QPainterPath()
        p.moveTo(-half, 0)
        p.lineTo(half, 0)
        if shape == "zoom-in":
            p.moveTo(0, -half)
            p.lineTo(0, half)
        k = grown(t)
        out = [("glass", disc(r), .9 * k, None, k), band(disc(r), 1, 1.3, k), band(handle, 1, 2.0, k)]
        d = mix(DOT, 0, span(t, 0, .6))
        if d > .05:
            out.append(dot(d))
        return out + [line(p, 1, 1.45, grown(t, .25, .75))]
    raise KeyError(shape)


def frames(shape):
    """(t, delay in ms) for every frame of a shape."""
    if shape in LOOPS:
        return [(i / SPIN, SPIN_MS) for i in range(SPIN)]
    return [(i / MORPH, FRAME_MS) for i in range(MORPH)] + [(1.0, HOLD_MS)]


# -- painting -----------------------------------------------------------------------------------------------
def paint(qp, elements, unit):
    """Rims first, then ink, then fills, so no rim ever covers another part's ink."""
    qp.save()
    qp.scale(unit, unit)
    qp.setRenderHint(QPainter.Antialiasing)
    for step in ("rim", "ink", "fill"):
        for kind, path, a, extra, k in elements:
            if a <= 0.003 or k <= 0.003 or path.isEmpty():
                continue
            qp.setOpacity(a)
            colour = LIGHT if step == "rim" else INK
            if kind == "glass":            # a pale lens behind ink signs, drawn with the rims
                if step == "rim":
                    qp.fillPath(path, LIGHT)
                continue
            if kind == "band":
                width = extra + {"rim": 2 * (INK_W + HALO), "ink": 2 * INK_W, "fill": 0}[step] * k
                qp.strokePath(path, QPen(FILL if step == "fill" else colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                continue
            if kind == "line":
                if step != "fill":
                    width = extra + (2 * HALO * k if step == "rim" else 0)
                    qp.strokePath(path, QPen(colour, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                continue
            if step == "fill":
                if kind == "body":
                    qp.fillPath(path, extra)
                continue
            grow = k * ((INK_W if kind == "body" else 0) + (HALO if step == "rim" else 0))
            if grow > 0:
                qp.strokePath(path, QPen(colour, 2 * grow, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
            if kind == "solid" or grow > 0:
                qp.fillPath(path, colour)
    qp.restore()


def render(shape, t, size):
    """One frame at one nominal size, on a square canvas with the dot centre on the middle pixel."""
    unit = size / 24
    side = 2 * math.ceil(12 * unit) + 1
    img = QImage(side, side, QImage.Format_ARGB32_Premultiplied)
    img.fill(0)
    qp = QPainter(img)
    qp.translate(side / 2, side / 2)
    paint(qp, frame(shape, t), unit)
    qp.end()
    return img, side // 2


def bounds(images):
    """Smallest box that holds every frame."""
    left = top = 1 << 30
    right = bottom = -1
    for img in images:
        w, h = img.width(), img.height()
        data = img.constBits().tobytes() if hasattr(img.constBits(), "tobytes") else bytes(img.constBits())
        stride = img.bytesPerLine()
        for y in range(h):
            row = data[y * stride:y * stride + 4 * w]
            alphas = row[3::4]
            if any(alphas):
                top, bottom = min(top, y), max(bottom, y)
                first = next(i for i, v in enumerate(alphas) if v)
                last = w - 1 - next(i for i, v in enumerate(reversed(alphas)) if v)
                left, right = min(left, first), max(right, last)
    if right < 0:
        return 0, 0, 1, 1
    return left, top, right - left + 1, bottom - top + 1


def sprites(shape, size):
    """[(QImage, hot x, hot y, delay ms)] for one nominal size, cropped to what all frames cover."""
    shots = [(render(shape, t, size), ms) for t, ms in frames(shape)]
    x, y, w, h = bounds([img for (img, _), _ in shots])
    return [(img.copy(x, y, w, h), hot - x, hot - y, ms) for (img, hot), ms in shots]


def _pixels(img):
    img = img.convertToFormat(QImage.Format_ARGB32_Premultiplied)
    bits = img.constBits()
    raw = bits.tobytes() if hasattr(bits, "tobytes") else bytes(bits)
    w, stride = img.width(), img.bytesPerLine()
    rows = [raw[y * stride:y * stride + 4 * w] for y in range(img.height())]
    out = b"".join(rows)
    if struct.pack("=I", 1) != struct.pack("<I", 1):      # QImage keeps ARGB as native ints
        out = b"".join(struct.pack("<I", v) for v in struct.unpack(f">{len(out) // 4}I", out))
    return out


# -- Xcursor ------------------------------------------------------------------------------------------------
XCURSOR_IMAGE = 0xFFFD0002


def xcursor(images):
    """images: [(nominal size, QImage, hot x, hot y, delay ms)] -> bytes of one Xcursor file."""
    n = len(images)
    head = struct.pack("<4sIII", b"Xcur", 16, 0x10000, n)
    pos, toc, chunks = 16 + 12 * n, [], []
    for size, img, hx, hy, ms in images:
        px = _pixels(img)
        chunk = struct.pack("<IIIIIIIII", 36, XCURSOR_IMAGE, size, 1, img.width(), img.height(), hx, hy, ms) + px
        toc.append(struct.pack("<III", XCURSOR_IMAGE, size, pos))
        chunks.append(chunk)
        pos += len(chunk)
    return head + b"".join(toc) + b"".join(chunks)


def read_xcursor(data):
    """[(nominal size, width, height, hot x, hot y, delay, pixels)] of an Xcursor file; used by the tests."""
    magic, header, _, n = struct.unpack_from("<4sIII", data)
    if magic != b"Xcur":
        raise ValueError("not an Xcursor file")
    out = []
    for i in range(n):
        kind, sub, pos = struct.unpack_from("<III", data, header + 12 * i)
        if kind != XCURSOR_IMAGE:
            continue
        _, _, size, _, w, h, hx, hy, ms = struct.unpack_from("<IIIIIIIII", data, pos)
        out.append((size, w, h, hx, hy, ms, data[pos + 36:pos + 36 + 4 * w * h]))
    return out


def version():
    """Changes whenever the art changes, so a new look gets a new theme name and is loaded fresh."""
    try:
        with open(os.path.abspath(__file__), "rb") as f:
            src = f.read()
    except OSError:                       # frozen build: the compiled drawing code stands in for the source
        src = b"".join(fn.__code__.co_code + repr(fn.__code__.co_consts).encode()
                       for fn in (frame, paint, badge, render, win_frame, _dib))
    return hashlib.sha1(src + repr((SIZES, WIN_SIZES)).encode()).hexdigest()[:8]


def theme_name():
    return f"{THEME_PREFIX}-{version()}"


def build_theme(root, name=None):
    """Writes the theme into root/<name>; returns that folder. Does nothing if it is already complete."""
    name = name or theme_name()
    final = os.path.join(root, name)
    if os.path.exists(os.path.join(final, "index.theme")):
        return final
    tmp = final + f".tmp{os.getpid()}"
    cur = os.path.join(tmp, "cursors")
    os.makedirs(cur, exist_ok=True)
    for shape in DRAWN:
        images = [(size, img, hx, hy, ms) for size in SIZES for img, hx, hy, ms in sprites(shape, size)]
        with open(os.path.join(cur, shape), "wb") as f:
            f.write(xcursor(images))
    for n, target in names().items():
        if n != target:
            os.symlink(target, os.path.join(cur, n))
    with open(os.path.join(tmp, "index.theme"), "w", encoding="utf-8") as f:
        f.write("[Icon Theme]\nName=Mauskat dot\nComment=The dot cursor Mauskat uses while it runs\n")
    try:
        os.rename(tmp, final)
    except OSError:                       # another instance finished first
        import shutil
        shutil.rmtree(tmp, ignore_errors=True)
    return final


# -- Windows ------------------------------------------------------------------------------------------------
WIN_SIZES = (32, 48, 64, 96, 128)         # canvas sizes; 32 is 100 % scaling
# system cursor id -> shape (OCR_* constants)
WIN_IDS = {32512: "default", 32513: "text", 32514: "wait", 32515: "crosshair", 32516: "default",
           32631: "crosshair", 32642: "nwse-resize", 32643: "nesw-resize", 32644: "ew-resize", 32645: "ns-resize",
           32646: "move", 32648: "not-allowed", 32649: "pointer", 32650: "progress", 32651: "help",
           32671: "crosshair", 32672: "pointer"}


def _dib(img, side):
    """32-bit icon bitmap: straight-alpha BGRA rows bottom-up, then the 1-bit mask."""
    canvas = QImage(side, side, QImage.Format_ARGB32)
    canvas.fill(0)
    qp = QPainter(canvas)
    qp.drawImage(0, 0, img)
    qp.end()
    raw = canvas.constBits()
    raw = raw.tobytes() if hasattr(raw, "tobytes") else bytes(raw)
    stride = canvas.bytesPerLine()
    rows = [raw[y * stride:y * stride + 4 * side] for y in range(side)]
    mask_stride = (side + 31) // 32 * 4
    mask = b""
    for row in reversed(rows):
        bits = bytearray(mask_stride)
        for x in range(side):
            if row[4 * x + 3] == 0:
                bits[x // 8] |= 0x80 >> (x % 8)
        mask += bytes(bits)
    head = struct.pack("<IiiHHIIiiII", 40, side, 2 * side, 1, 32, 0, 4 * side * side + len(mask), 0, 0, 0, 0)
    return head + b"".join(reversed(rows)) + mask


def win_frame(shape, t):
    """One .cur file with every Windows size."""
    parts = []
    for side in WIN_SIZES:
        img, hot = render(shape, t, side * 3 / 4)          # the Linux nominal size 24 sits on a 32 canvas
        pad = (side - img.width()) // 2
        full = QImage(side, side, QImage.Format_ARGB32_Premultiplied)
        full.fill(0)
        qp = QPainter(full)
        qp.drawImage(pad, pad, img)
        qp.end()
        parts.append((side, _dib(full, side), hot + pad))
    head = struct.pack("<HHH", 0, 2, len(parts))
    pos, entries, blobs = 6 + 16 * len(parts), b"", b""
    for side, blob, hot in parts:
        entries += struct.pack("<BBBBHHII", side % 256, side % 256, 0, 0, hot, hot, len(blob), pos)
        blobs += blob
        pos += len(blob)
    return head + entries + blobs


def win_cursor(shape):
    """(.cur or .ani bytes, extension). The morph is left out on Windows: an .ani always loops."""
    if shape not in LOOPS:
        return win_frame(shape, 1.0), ".cur"
    icons = [win_frame(shape, t) for t, _ in frames(shape)]
    jiffies = max(1, round(SPIN_MS * 60 / 1000))

    def chunk(tag, data):
        return tag + struct.pack("<I", len(data)) + data + (b"\0" if len(data) % 2 else b"")
    anih = struct.pack("<IIIIIIIII", 36, len(icons), len(icons), 0, 0, 0, 0, jiffies, 1)
    fram = b"fram" + b"".join(chunk(b"icon", i) for i in icons)
    body = b"ACON" + chunk(b"anih", anih) + chunk(b"LIST", fram)
    return b"RIFF" + struct.pack("<I", len(body)) + body, ".ani"


def build_windows(folder):
    """Writes one file per shape the system cursor ids use; returns {id: path}."""
    os.makedirs(folder, exist_ok=True)
    tag = version()
    out = {}
    for cid, shape in WIN_IDS.items():
        data, ext = win_cursor(shape)
        path = os.path.join(folder, f"{shape}-{tag}{ext}")
        if not os.path.exists(path):
            with open(path + ".tmp", "wb") as f:
                f.write(data)
            os.replace(path + ".tmp", path)
        out[cid] = path
    return out
