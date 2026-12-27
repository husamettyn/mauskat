"""Test studio that draws Apricot frame by frame with the real shader (needs a Wayland session).

python3 tests/studio.py sheet out.png | turn out.png | film out.mp4 | icons folder
"""
import math
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtCore import QEventLoop, QPointF, QRect, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen, QPolygonF
from PySide6.QtQml import QQmlComponent, QQmlEngine
from PySide6.QtQuick import QQuickItem, QQuickWindow

from mauskat.characters import load_all
from mauskat.draw import EXTENT, paint_bowl, paint_house, paint_particles, paint_yarn, push
from mauskat.engine import Cat, ease
from mauskat.home import Home, furnish
from mauskat.rig import feet

DT = 1 / 60
CAST = load_all()


class Studio:
    """Draws n cats side by side in one window and reads the image back."""

    def __init__(self, w, h, bg="#dfe6e4"):
        self.win = QQuickWindow()
        self.win.setColor(QColor(bg))
        self.win.setFlags(Qt.FramelessWindowHint)
        self.win.setMinimumSize(QSize(w, h))
        self.win.setMaximumSize(QSize(w, h))
        self.win.resize(w, h)
        self.engine = QQmlEngine()
        self.comp = QQmlComponent(self.engine, QUrl.fromLocalFile(os.path.join(ROOT, "mauskat", "CatView.qml")))
        if self.comp.isError():
            raise RuntimeError(self.comp.errorString())
        self.items = []
        self.win.show()
        loop = QEventLoop()
        QTimer.singleShot(300, loop.quit)
        loop.exec()

    def item(self):
        it = self.comp.create()
        it.setParentItem(self.win.contentItem())
        self.items.append(it)
        return it

    def put(self, it, cat, coat, x, y, scale):
        size = 2 * EXTENT * scale
        it.setSize(QSize(size, size).toSizeF())
        it.setPosition(QPointF(x - size / 2, y - size * feet(cat)))
        push(it, cat, CAST[coat], size)

    def grab(self):
        return self.win.grabWindow().convertToFormat(QImage.Format_RGB32)


def run(sec, cat=None, move=(0, 0), buttons=0, nap=99):
    cat = cat or Cat(seed=3)
    cat.nap_after, cat.next_fidget = nap, 99
    x, y = getattr(cat, "cur", (500, 300))
    for _ in range(int(sec * 60)):
        x, y = x + move[0], y + move[1]
        cat.update(DT, (x, y), buttons)
    cat.cur = (x, y)
    cat.blink_t = 9
    return cat


def acted(name, after):
    c = run(.6)
    c.act(name)
    return run(after, c)


def facing(a, sec=2.5):
    c = run(1.2)
    c.lock = a
    return run(sec, c)


def groom():
    c = run(2)
    c.groom_left = 9
    return run(1.2, c)


def sheet(path, cells, cols=6, cell=250, scale=2.0, coats=("apricot",)):
    rows = (len(cells) + cols - 1) // cols
    st = Studio(cols * cell, rows * cell)
    for i, (_, cat) in enumerate(cells):
        st.put(st.item(), cat, coats[i % len(coats)], (i % cols + .5) * cell, (i // cols + .8) * cell, scale)
    img = st.grab()
    qp = QPainter(img)
    for i, (name, cat) in enumerate(cells):
        qp.save()
        qp.translate((i % cols + .5) * cell, (i // cols + .8) * cell)
        qp.scale(scale, scale)
        paint_particles(qp, cat, CAST["apricot"])
        if cat.home:
            if cat.home.behind:
                qp.save()
                qp.translate((cat.home.house - cat.x) / cat.scale, (cat.home.floor - cat.y) / cat.scale)
                paint_house(qp, CAST["apricot"], "front", cat.home.shown.x)
                qp.restore()
            qp.save()
            qp.translate((cat.home.bowl - cat.x) / cat.scale, (cat.home.floor - cat.y) / cat.scale)
            paint_bowl(qp, CAST["apricot"], cat.home.level, cat.home.shown.x)
            qp.restore()
        if hasattr(cat, "mark"):
            qp.translate(*cat.mark)
            qp.scale(1 / scale, 1 / scale)
            qp.setPen(QPen(Qt.white, 1.6))
            qp.setBrush(QColor("#1b1b1b"))
            qp.drawPolygon(ARROW)
        qp.restore()
        qp.setPen(QColor("#667"))
        qp.drawText((i % cols) * cell + 8, (i // cols) * cell + 16, name)
    qp.end()
    img.save(path)


def poses():
    P = math.pi
    return [("stand", run(.8)), ("walk", run(1, None, (3, 0))), ("walk 2", run(1.15, None, (3, 0))),
            ("run", run(1, None, (13, 0))), ("run 2", run(1.1, None, (13, 0))), ("run left", run(1, None, (-13, 0))),
            ("up", run(1, None, (0, -4))), ("down", run(1, None, (0, 4))), ("diagonal", run(1, None, (3, 3))),
            ("sit .6", run(3)), ("sit front", facing(P / 2)), ("sit back", facing(-P / 2)),
            ("groom", groom()), ("yawn", acted("yawn", .9)), ("sleep", run(9, None, nap=2)),
            ("swat", acted("swipe", .16)), ("swat 2", acted("swipe", .28)), ("meow", acted("meow", .4)),
            ("roll", acted("roll", .5)), ("roll 2", acted("roll", .75)), ("roll 3", acted("roll", .95)),
            ("flip", acted("hop", .35)), ("flip 2", acted("hop", .5)), ("startle", acted("startle", .25)),
            ("dizzy", acted("dizzy", 1.1)), ("carry", run(.6, run(.4), (5, 0), 1)), ("spin", acted("spin", .5)),
            ("spin 2", acted("spin", .7)), ("half yawn", acted("yawn", .35)), ("get up", run(.18, run(9, None, nap=2), (4, 0)))]


def rear():
    """Turning its back when the cursor goes up: waiting, clicks, sleep and turning back."""
    import copy
    c, out = run(1.5, run(.5, None, (6, 0))), []
    for i in range(12):
        c = run(4 / 60, c, (0, -9) if i < 7 else (0, 0))
        out.append((f"up +{(i + 1) * 67} ms", copy.deepcopy(c)))
    c = run(1.5, c)
    out.append(("sit, back turned", copy.deepcopy(c)))
    for t in (.1, .22):
        k = copy.deepcopy(c)
        k.act("swipe")
        out.append((f"swat from behind {t}", run(t, k)))
    k = copy.deepcopy(c)
    k.groom_left = 9
    out.append(("groom from behind", run(1, k)))
    out.append(("sleep from behind", run(9, copy.deepcopy(c), nap=2)))
    out.append(("left", run(1.5, run(.4, copy.deepcopy(c), (-6, -6)))))
    for i in range(12):
        c = run(4 / 60, c, (0, 9) if i < 7 else (0, 0))
        out.append((f"down +{(i + 1) * 67} ms", copy.deepcopy(c)))
    for i, (_, k) in enumerate(out):                 # where is the cursor relative to the cat?
        k.mark = ((k.cur[0] - k.x) / k.scale, (k.cur[1] - k.y) / k.scale)
    return out


def hang():
    """Grab, swing, paw slip and release."""
    import copy
    c, out = run(1.2, run(.4, None, (6, 0))), []

    def step(name, n, v, b=1, dt=4 / 60):
        nonlocal c
        for i in range(n):
            c = run(dt, c, v, b)
            k = copy.deepcopy(c)
            k.mark = ((k.cur[0] - k.x) / k.scale, (k.cur[1] - k.y) / k.scale)
            out.append((f"{name} {i + 1}", k))

    c = run(.1, c, (3, -2), 1)
    step("grab", 6, (3, -3))
    step("swing", 6, (17, 0))
    step("hold", 6, (0, 0))
    c = run(1.0, c, (0, 0), 1)
    c.next_slip = 0
    step("slip", 6, (0, 0), dt=9 / 60)
    step("release", 6, (0, 0), 0, dt=5 / 60)
    return out


def cast():
    """Every character in four poses: diagonal, front, back, running."""
    return [(CAST[k]["name"], c) for k in CAST for c in (facing(.8), facing(math.pi / 2), facing(-2.2), run(1, None, (13, 0)))]


def preview(path, files):
    """PR preview: draws the given character files on their own stage colour in six poses."""
    from mauskat.characters import load
    cell, scale, rows = 260, 2.0, []
    for f in files:
        c, errors = load(f)
        if errors:
            sys.exit(f"{f}: " + "; ".join(errors))
        CAST[c["slug"]] = c
        rows.append(c)
    cats = [facing(.8), facing(math.pi / 2), facing(-2.2), run(1, None, (13, 0)), run(9, None, nap=2), run(.6, run(.4), (5, 0), 1)]
    out = QImage(cell * len(cats), cell * len(rows), QImage.Format_RGB32)
    qp = QPainter(out)
    for r, c in enumerate(rows):
        st = Studio(cell * len(cats), cell, c["colors"]["stage"])
        for i, cat in enumerate(cats):
            st.put(st.item(), cat, c["slug"], (i + .5) * cell, .82 * cell, scale)
        qp.drawImage(0, r * cell, st.grab())
        st.win.hide()
    qp.end()
    out.save(path)


def pivot():
    """Turning in place: the cursor crosses to the other side, then circles the cat."""
    import copy
    c, out = run(1.6, run(.5, None, (6, 0))), []
    ox, oy = c.x, c.y

    def keep(name):
        k = copy.deepcopy(c)
        k.mark = ((k.cur[0] - k.x) / k.scale, (k.cur[1] - k.y) / k.scale)
        out.append((f"{name} drift {math.hypot(k.x - ox, k.y - oy):.1f}", k))

    for i in range(12):
        c = run(4 / 60, c, (-12, 0) if i < 1 else (0, 0))
        keep(f"left +{(i + 1) * 67} ms")
    for i in range(18):
        a = math.pi - .62 - math.tau * (i + 1) / 18
        tx, ty = ox + 34 * math.cos(a), oy + 34 * math.sin(a) * .33
        for _ in range(3):
            c = run(4 / 60, c, ((tx - c.cur[0]) / 4, (ty - c.cur[1]) / 4))
        keep(f"circle {i + 1}")
    return out


def leap():
    """Pouncing from a sit: far, near, behind, and turning in place."""
    import copy
    out = []
    for name, v, n in (("far", (20, 0), 12), ("near", (9, 0), 8), ("up", (3, -13), 9), ("turn", (-12, 0), 4)):
        c = run(1.5, run(.5, None, (6, 0)))
        ox = c.x
        for i in range(36):
            c = run(DT, c, v if i < n else (0, 0))
            if i % 3 == 2:
                out.append((f"{name} {round((i + 1) * 16.7)} ms x{c.x - ox:+.0f}", copy.deepcopy(c)))
    return out


def leap_film(path, w=1120, h=630, scale=2.6):
    """Short video of the pounce: first follows with the head, then leaps."""
    st = Studio(w, h, "#cfe6df")
    it, cat = st.item(), Cat(seed=4)
    cat.scale, cat.nap_after = scale, 99
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}",
                           "-r", "60", "-i", "-", "-pix_fmt", "yuv420p", "-crf", "17", path], stdin=subprocess.PIPE)
    track, cur = [], (330., 480.)
    for x, y, move, wait in ((330, 480, 1, 50), (352, 462, 14, 26), (322, 492, 14, 26), (860, 470, 16, 75), (640, 478, 9, 60), (700, 500, 14, 30),
                             (420, 330, 15, 75), (320, 480, 14, 60), (190, 484, 7, 60), (560, 490, 13, 70), (940, 420, 18, 80)):
        for i in range(move):
            q = ease((i + 1) / move)
            track.append((cur[0] + (x - cur[0]) * q, cur[1] + (y - cur[1]) * q))
        track += [(x, y)] * wait
        cur = (x, y)
    for x, y in track:
        cat.next_fidget = 9
        cat.update(DT, (x, y), 0)
        st.put(it, cat, "apricot", cat.x, cat.y, scale)
        img = st.grab()
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.save()
        qp.translate(cat.x, cat.y)
        qp.scale(scale, scale)
        paint_particles(qp, cat, CAST["apricot"])
        qp.restore()
        qp.translate(x, y)
        qp.setPen(QPen(Qt.white, 1.6))
        qp.setBrush(QColor("#1b1b1b"))
        qp.drawPolygon(ARROW)
        qp.end()
        ff.stdin.write(bytes(img.constBits()))
    ff.stdin.close()
    print("film", ff.wait(), round(len(track) / 60, 1), "s")


def pivot_film(path, w=960, h=540, scale=3.0):
    """Short video of turning in place."""
    st = Studio(w, h, "#cfe6df")
    it, cat = st.item(), Cat(seed=4)
    cat.scale, cat.nap_after = scale, 99
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}",
                           "-r", "60", "-i", "-", "-pix_fmt", "yuv420p", "-crf", "17", path], stdin=subprocess.PIPE)
    ox, oy, track = 480, 400, []
    spots = [(26, 6), (-26, 6), (30, 4), (-8, 16), (20, -12), (-24, -10), (-28, 8), (26, 6)]
    cur = spots[0]
    for sp in [spots[0]] + spots:
        for i in range(12):
            q = ease((i + 1) / 12)
            track.append((cur[0] + (sp[0] - cur[0]) * q, cur[1] + (sp[1] - cur[1]) * q))
        track += [sp] * 42
        cur = sp
    track += [(33 * math.cos(.2 + math.tau * i / 210), 33 * math.sin(.2 + math.tau * i / 210) * .4) for i in range(420)]
    for dx, dy in track:
        x, y = ox + dx * scale, oy + dy * scale
        cat.next_fidget = 9
        cat.update(DT, (x, y), 0)
        st.put(it, cat, "apricot", cat.x, cat.y, scale)
        img = st.grab()
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.translate(x, y)
        qp.setPen(QPen(Qt.white, 1.6))
        qp.setBrush(QColor("#1b1b1b"))
        qp.drawPolygon(ARROW)
        qp.end()
        ff.stdin.write(bytes(img.constBits()))
    ff.stdin.close()
    print("film", ff.wait())


def dizzy():
    """Lying dizzy, seen from every side."""
    import copy
    out = []
    for name, v in (("right", (6, 0)), ("left", (-6, 0)), ("toward", (0, 6)), ("away", (0, -6))):
        c, was = run(1.2, run(.5, None, v)), 0
        c.act("dizzy")
        for t in (1.0, 1.7, 3.0):
            c = run(t - was, c)
            was = t
            out.append((f"{name} {t} s", copy.deepcopy(c)))
    return out


def tricks():
    """The newer moves, frame by frame."""
    import copy
    out = []
    for name, times in (("purr", (.2, .5, .8, 1.1, 1.4, 1.8)), ("dizzy", (.25, .55, .85, .95, 1.1, 1.3, 1.6, 2.2, 2.7, 2.95, 3.2, 3.6)), ("pat", (.08, .16, .24, .3, .4, .5)),
                        ("meow", (.1, .2, .4, .6, .8, 1.0))):
        c, was = run(1.2, run(.5, None, (6, 0))), 0
        c.act(name)
        for t in times:
            c = run(t - was, c)
            was = t
            out.append((f"{name} {t} s", copy.deepcopy(c)))
    c = run(1.2, run(.5, None, (6, 0)))
    c.waiting = True
    for i in range(3):
        c = run(.7, c)
        out.append((f"wait {i}", copy.deepcopy(c)))
    c.waiting = False
    c = run(1, c)
    for i in range(3):
        c = run(.3, c, (0, 0), 1)
        out.append((f"button held {i}", copy.deepcopy(c)))
    return out


def props(path):
    """House and bowl for every character."""
    img = QImage(5 * 300, 2 * 260, QImage.Format_RGB32)
    img.fill(QColor("#cfe6df"))
    qp = QPainter(img)
    for i, c in enumerate(CAST.values()):
        qp.save()
        qp.translate(170 + i % 5 * 300, 235 + i // 5 * 260)
        qp.scale(1.9, 1.9)
        for part in ("back", "front"):
            qp.save()
            paint_house(qp, c, part, 1)
            qp.restore()
        qp.save()
        qp.translate(52, 6)
        paint_yarn(qp, c, i * .6, 1)
        qp.restore()
        qp.translate(-68, 3)
        paint_bowl(qp, c, i / 9, 1)
        qp.restore()
    qp.end()
    img.save(path)


def home():
    """Home mode: one frame from every kind of thing it does."""
    import copy
    c, out, seen = run(1, None, (3, 0)), [], {}
    c.send_home(Home(*furnish(0, 1200, 900, .75, 1)))
    for i in range(60 * 400):
        x, y = (c.x + 16 * (1 if i // 9 % 2 else -1), c.y - 40) if 9000 < i < 9400 else (0, 0)
        c.update(DT, (x, y), 0)
        key = "pet" if c.pet_to else c.home.plan + " " + c.mode
        if c.home.there or c.pet_to or key.endswith(("walk", "run")):
            seen[key] = seen.get(key, 0) + 1
            if seen[key] in (45, 120):
                out.append((key, copy.deepcopy(c)))
    return out


def home_film(path, w=1280, h=420, scale=2.2, seconds=75, seed=5):
    """The cat on a taskbar: walking in, eating, playing, being petted, sleeping."""
    st = Studio(w, h, "#cfe6df")
    it, cat = st.item(), Cat(seed=seed)
    cat.scale, floor = scale, h - 58
    for _ in range(40):
        cat.update(DT, (160, 150), 0)
    cat.send_home(Home(*furnish(0, w, floor, .8, scale)))
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}",
                           "-r", "60", "-i", "-", "-pix_fmt", "yuv420p", "-crf", "17", path], stdin=subprocess.PIPE)
    script = [("eat", 6.5), ("play", 4), ("look", 9), ("wash", 3), ("nap", 14), ("look", 5)]
    hand, last, stroked = [160.0, 150.0], cat.home.plan, 0
    for i in range(seconds * 60):
        if cat.home.plan != last and script:         # shows everything in a fixed order
            plan, stay = script.pop(0)
            cat.home.plan, cat.home.stay = plan, stay
            if plan == "eat":
                cat.home.goal, cat.home.pace, cat.home.there = (cat.home.bowl, floor + 5.6 * scale), 125, False
            last = plan
        petting = cat.home.plan == "look" and cat.home.there and len(script) == 3 and 40 < stroked < 340
        stroked += cat.home.plan == "look" and cat.home.there and len(script) == 3
        goal = (cat.x + 34 * math.sin(i * .13), cat.y - 52 * scale) if petting else (w * .2, 60)
        for k in (0, 1):
            hand[k] += (goal[k] - hand[k]) * .12
        cat.update(DT, tuple(hand), 0)
        st.put(it, cat, "apricot", cat.x, cat.y, scale)
        img = st.grab()
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.fillRect(0, floor, w, h - floor, QColor("#22302d"))
        for n in range(6):
            qp.setPen(Qt.NoPen)
            qp.setBrush(QColor("#3a4c47"))
            qp.drawRoundedRect(w // 2 - 150 + n * 52, floor + 11, 36, 36, 10, 10)
        qp.end()
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.save()
        qp.translate(cat.home.bowl, floor)
        qp.scale(scale, scale)
        paint_bowl(qp, CAST["apricot"], cat.home.level, cat.home.shown.x)
        qp.restore()
        qp.save()
        qp.translate(cat.x, cat.y)
        qp.scale(scale, scale)
        paint_particles(qp, cat, CAST["apricot"])
        qp.restore()
        qp.translate(*hand)
        qp.setPen(QPen(Qt.white, 1.6))
        qp.setBrush(QColor("#1b1b1b"))
        qp.drawPolygon(ARROW)
        qp.end()
        ff.stdin.write(bytes(img.constBits()))
    ff.stdin.close()
    print("film", ff.wait())


def down():
    """Walking and running straight toward and away from the viewer, frame by frame."""
    import copy
    out = []
    for name, v in (("walk down", (0, 2)), ("run down", (0, 7)), ("walk up", (0, -2)), ("run up", (0, -7))):
        c = run(1.2, run(.5, None, (2, 0)), v)
        for i in range(6):
            c = run(4 / 60, c, v)
            out.append((f"{name} {(i + 1) * 67} ms", copy.deepcopy(c)))
    return out


def flicker(folder, n=90, scale=2.6):
    """Consecutive 60 fps frames while hanging and swinging, for spotting flicker."""
    os.makedirs(folder, exist_ok=True)
    st = Studio(420, 420)
    it, cat = st.item(), run(.5)
    cat.t, cat.next_slip = 900.0, 99
    x, y = cat.cur
    for i in range(n + 60):
        x, y = x + 9 * math.sin(i / 22), y - .8 * math.cos(i / 40)
        cat.update(DT, (x, y), 1)
        cat.next_slip = 99
        if i >= 60:
            size = 2 * EXTENT * scale
            it.setSize(QSize(size, size).toSizeF())
            it.setPosition(QPointF(210 - size / 2, 345 - size * feet(cat)))
            push(it, cat, CAST["apricot"], size)
            st.grab().save(os.path.join(folder, f"{i - 60:03d}.png"))


def reversal():
    """Turning left while running right: consecutive frames."""
    c = run(1, None, (8, 0))
    out = []
    for i in range(18):
        c = run(3 / 60, c, (-8, 0))
        import copy
        out.append((f"+{(i + 1) * 50} ms", copy.deepcopy(c)))
    return out


ARROW = QPolygonF([QPointF(*p) for p in ((0, 0), (0, 20), (5, 15.5), (8.5, 23), (12, 21.5), (8.6, 14.3), (15, 14))])


def film(path, w=1280, h=720, scale=3.0):
    st = Studio(w, h, "#cfe6df")
    it, cat = st.item(), Cat(seed=4)
    cat.scale, cat.nap_after = scale, 99
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}",
                           "-r", "60", "-i", "-", "-pix_fmt", "yuv420p", "-crf", "17", path], stdin=subprocess.PIPE)
    track, cur = [], [360., 450.]

    def seg(sec, x=None, y=None, b=0, cue=None):
        x, y = cur[0] if x is None else x, cur[1] if y is None else y
        n, (sx, sy) = max(1, int(sec * 60)), cur
        for i in range(1, n + 1):
            q = ease(i / n)
            track.append((sx + (x - sx) * q, sy + (y - sy) * q, b, cue if i == 1 else None))
        cur[:] = [x, y]

    seg(1.2)
    seg(2.2, 1080, 470)
    seg(.7)
    seg(.45, 300, 440)
    seg(.8)
    seg(.35, 1000, 500)
    seg(.7)
    for i in range(300):                          # wide circle: views from every angle
        a = math.tau * i / 300 * 2
        track.append((700 + 300 * math.cos(a), 430 + 190 * math.sin(a), 0, None))
    cur[:] = [1000, 430]
    seg(.5, 640, 590)
    seg(.9)
    seg(.7, 660, 300)                             # up: turns its back
    seg(1.8)
    seg(.1, b=1)
    seg(.9)
    seg(.5, 420, 270)
    seg(1.2)
    seg(.6, 760, 420)
    seg(1.0)
    for dx, dy in ((26, 8), (-34, 12), (12, -26), (-4, 4)):   # play close by: the head follows
        seg(.4, 760 + dx, 420 + dy)
        seg(.45)
    seg(2.0, cue="groom")
    seg(.1, b=1)
    seg(.9)
    seg(.1, b=2)
    seg(1.9)
    seg(.1, b=4)
    seg(1.4)
    seg(.2, b=1)
    seg(.5, 860, 330, 1)
    seg(.6, 1120, 260, 1)
    seg(.5, 380, 270, 1)
    seg(.6, 900, 250, 1)
    seg(4.2, b=1)
    seg(.9)
    for i in range(9):
        seg(.08, 800 + (120 if i % 2 else -120), 440)
    seg(3.0, 800, 440)
    seg(8.0, cue="sleep")
    seg(1.3, 420, 470)
    seg(1.4)
    for x, y, b, cue in track:
        if cue:
            k, _, v = cue.partition(":")
            cat.next_fidget = 9
            if k == "turn":
                cat.lock = float(v)
            elif k == "groom":
                cat.groom_left = 1.9
                cat._near_paw()
            elif k == "sleep":
                cat.nap_after = 2
            else:
                cat.act(k)
        if cat.next_fidget < 1:
            cat.next_fidget = 9
        cat.update(DT, (x, y), b)
        st.put(it, cat, "apricot", cat.x, cat.y, scale)
        img = st.grab()
        qp = QPainter(img)
        qp.setRenderHint(QPainter.Antialiasing)
        qp.save()
        qp.translate(cat.x, cat.y)
        qp.scale(scale, scale)
        paint_particles(qp, cat, CAST["apricot"])
        qp.restore()
        qp.translate(x, y)
        qp.setPen(QPen(Qt.white, 1.6))
        qp.setBrush(QColor("#1b1b1b"))
        qp.drawPolygon(ARROW)
        qp.end()
        ff.stdin.write(bytes(img.constBits()))
    ff.stdin.close()
    print("film", ff.wait(), round(len(track) / 60, 1), "s", img.width(), img.height())


def icons(folder):
    os.makedirs(folder, exist_ok=True)
    c = facing(.95, .8)
    for coat in CAST:
        shots = []
        for bg in ("#000000", "#ffffff"):         # recover transparency from two backgrounds
            st = Studio(256, 256, bg)
            st.put(st.item(), c, coat, 128 - 5.2 * 14, 128 + 5.2 * 37, 5.2)
            shots.append(st.grab())
        out = QImage(256, 256, QImage.Format_ARGB32)
        for y in range(256):
            for x in range(256):
                k, w = shots[0].pixelColor(x, y), shots[1].pixelColor(x, y)
                a = max(0, 255 - (w.green() - k.green()))
                out.setPixelColor(x, y, QColor(*(min(255, round(v * 255 / a)) for v in (k.red(), k.green(), k.blue())), a)
                                  if a else QColor(0, 0, 0, 0))
        out.save(os.path.join(folder, f"{coat}.png"))


if __name__ == "__main__":
    app = QGuiApplication([])
    kind, dst = sys.argv[1:3]
    if kind == "sheet":
        sheet(dst, poses(), coats=tuple(CAST) if len(sys.argv) > 3 else ("apricot",))
    elif kind == "turn":
        sheet(dst, [(f"{a} degrees", facing(math.radians(a), 1.6)) for a in range(0, 360, 30)] + reversal())
    elif kind == "preview":
        preview(dst, sys.argv[3:])
    elif kind == "cast":
        sheet(dst, cast(), cols=8, cell=200, scale=1.55, coats=tuple(k for k in CAST for _ in range(4)))
    elif kind == "pivot":
        sheet(dst, pivot())
    elif kind == "leap":
        sheet(dst, leap())
    elif kind == "leapfilm":
        leap_film(dst)
    elif kind == "pivotfilm":
        pivot_film(dst)
    elif kind == "hang":
        sheet(dst, hang())
    elif kind == "rear":
        sheet(dst, rear())
    elif kind == "flicker":
        flicker(dst)
    elif kind == "down":
        sheet(dst, down())
    elif kind == "dizzy":
        sheet(dst, dizzy())
    elif kind == "tricks":
        sheet(dst, tricks())
    elif kind == "props":
        props(dst)
    elif kind == "home":
        sheet(dst, home())
    elif kind == "homefilm":
        home_film(dst)
    elif kind == "film":
        film(dst)
    elif kind == "icons":
        icons(dst)
