"""Persistent settings, and the pieces shared by the overlay and the settings window."""
import json
import math
import os
import sys

from PySide6.QtCore import QPointF, QSizeF
from PySide6.QtGui import QIcon
from PySide6.QtQuick import QQuickPaintedItem

from .characters import DEFAULT, load_all
from .draw import EXTENT, paint_bowl, paint_house, paint_particles, paint_yarn, push
from .home import layers
from .platforms.dirs import config_home
from .rig import feet
from .props import BOWL_BOX, HOUSE_BOX, YARN_BOX

HERE = os.path.dirname(os.path.abspath(__file__))

DEFAULTS = dict(coat=DEFAULT, size=100, gap=100, nap=14, pointer="dot", dark=True, paused=False, home=False, home_at=80,
                yarn=False, sound=True, volume=70, paws=50, voice=75, purr=80, food=60, hush=True)

POINTERS = ("dot", "system")          # Mauskat's dot cursor, or the system's own

PERCENT = ("home_at", "volume", "paws", "voice", "purr", "food")


def config_dir():
    return os.path.join(config_home(), "mauskat")


# characters/ in the config folder is read too: try your character locally before opening a PR
OWN = os.path.join(config_dir(), "characters")
CAST = load_all(OWN)
PRESETS = tuple(load_all())             # the cats that come with Mauskat; the others were made here
DRAFT = "~"                             # the cat being made right now, while the maker is open


def look(coat):
    """The character called coat. A cat that was just deleted leaves its last frame to the default one."""
    return CAST.get(coat) or CAST[DEFAULT]


class Settings(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        self.path = os.path.join(config_dir(), "settings.json")
        try:
            with open(self.path, encoding="utf-8") as f:
                self.update({k: v for k, v in json.load(f).items()
                             if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
        except (OSError, ValueError, AttributeError):
            pass
        if self["coat"] not in CAST:
            self["coat"] = DEFAULT
        if self["pointer"] not in POINTERS:
            self["pointer"] = DEFAULTS["pointer"]
        for k, (lo, hi) in dict(size=(50, 220), gap=(0, 250), nap=(4, 90), **dict.fromkeys(PERCENT, (0, 100))).items():
            self[k] = max(lo, min(hi, self[k]))

    def loudness(self, channel):
        """0..1 for one mixer channel, including the master fader and the mute switch."""
        return (self["volume"] * self[channel] / 1e4) ** 1.4 if self["sound"] else 0.0      # ears are not linear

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
    """Dust, z's and hearts over the cat."""

    def __init__(self, parent, cat, st):
        super().__init__(parent)
        self.setParentItem(parent)
        self.setZ(9)
        self.cat, self.st = cat, st

    def paint(self, qp):
        w = self.width()
        qp.translate(w / 2, w * feet(self.cat))
        qp.save()
        qp.scale(self.cat.scale, self.cat.scale)
        paint_particles(qp, self.cat, look(self.st["coat"]))
        qp.restore()


class PropItem(QQuickPaintedItem):
    """One piece of furniture. Stands still, so it is repainted only when something about it changes."""

    def __init__(self, parent, st, box, paint, z):
        super().__init__(parent)
        self.setParentItem(parent)
        self.setVisible(False)
        self.setZ(z)
        self.st, self.box, self.draw, self.now = st, box, paint, None

    def put(self, x, y, scale, *state):
        """x, y: where it stands, in window coordinates."""
        half, up, down = self.box
        self.setPosition(QPointF(x - half * scale, y - up * scale))
        now = (self.st["coat"], scale, *state, look(self.st["coat"]).get("rev", 0))
        if now != self.now:
            self.now = now
            self.setSize(QSizeF(2 * half * scale, (up + down) * scale))
            self.update()

    def paint(self, qp):
        if self.now:
            coat, scale, *state, _ = self.now
            qp.translate(self.box[0] * scale, self.box[1] * scale)
            qp.scale(scale, scale)
            self.draw(qp, look(coat), *state)


class Furniture:
    """House, bowl and yarn in one window, stacked with the cat the way home.layers() says."""

    def __init__(self, parent, st):
        def piece(box, paint):
            return PropItem(parent, st, box, paint, 0)
        self.items = dict(back=piece(HOUSE_BOX, lambda qp, who, shown: paint_house(qp, who, "back", shown)),
                          front=piece(HOUSE_BOX, lambda qp, who, shown: paint_house(qp, who, "front", shown)),
                          bowl=piece(BOWL_BOX, lambda qp, who, level, shown: paint_bowl(qp, who, level / 9, shown)),
                          yarn=piece(YARN_BOX, paint_yarn))

    def isVisible(self):
        return any(i.isVisible() for i in self.items.values())

    def put(self, cat, item, left=0, top=0):
        """item: the cat's own item. left, top: where the window begins on the desktop."""
        home, ball, order = cat.home, cat.ball, layers(cat)
        for name, thing in self.items.items():
            thing.setVisible(name in order and (name != "yarn" or ball is not None))
        for z, name in enumerate(order):
            (item if name == "cat" else self.items[name]).setZ(z)
        if "back" in order:
            shown = round(home.shown.x, 2)
            for name in ("back", "front"):
                self.items[name].put(home.house - left, home.floor - top, cat.scale, shown)
            self.items["bowl"].put(home.bowl - left, home.floor - top, cat.scale, math.ceil(home.level * 9), shown)
        if ball:
            self.items["yarn"].put(ball.x - left, ball.y - top, cat.scale, round(ball.angle, 1), round(ball.shown.x, 2))


def place(item, fx, cat, coat, x, y, dpr):
    """Puts the cat's feet at (x, y); the effects layer is drawn only when needed."""
    size = 2 * EXTENT * cat.scale
    at = QPointF(x - size / 2, y - size * feet(cat))
    item.setSize(QSizeF(size, size))
    item.setPosition(at)
    push(item, cat, look(coat), size * dpr)
    busy = bool(cat.particles) or cat.wait.x > .02
    fx.setVisible(busy)
    if busy:
        fx.setSize(QSizeF(size, size))
        fx.setPosition(at)
        fx.update()
