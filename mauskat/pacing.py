"""Frame pacing and drawing quality for the overlay windows.

Only windows the cat touches are redrawn. A cat that sits still is drawn 30 times a second, a sleeping one 20.
Without vsync (Xvfb, some virtual machines) frames are paced by a timer at the screen's refresh rate.
When frames stop arriving on time, the quality steps down (fewer samples per pixel, then a smaller
texture scaled up smoothly). A step down that does not help is undone (the bottleneck is elsewhere).
After a quiet minute it tries one step up again; a step up that fails is not retried for a while,
longer each time, so the level settles instead of see-sawing.
GPU timestamps would be more direct, but on NVIDIA's OpenGL driver they doubled our CPU time.
"""
import math
import os
import time

from PySide6.QtCore import QRectF, QSizeF, QTimer

from .draw import EXTENT, grid
from .rig import feet
from .settings import place

LEVELS = ((4, 1.0), (2, 1.0), (1, 1.0), (1, .75), (1, .5))      # (samples per pixel, texture scale)
SOFTWARE = ("llvmpipe", "softpipe", "swiftshader", "basic render", "warp", "software")


class Quality:
    def __init__(self):
        self.level = 0
        self.best = 0                  # best level allowed for now
        self.best_until = 0.0
        self.changed = self.raised = -1e9
        self.strikes = 0
        self.trial = None              # (level before the last step down, share of late frames then)
        self.useless, self.useless_until = 0, 0.0
        self.gaps = []
        self.next = time.monotonic() + 3        # the first frames are slow anyway (shader compile)
        self.checked = False
        self.soft = 0                  # best level a software renderer may use
        self.fixed = os.environ.get("MAUSKAT_QUALITY", "")     # 0..4 pins a level (tests, bug reports)
        if self.fixed.isdigit():
            self.level = min(int(self.fixed), len(LEVELS) - 1)

    def first(self, w):
        """Software rendering starts at one sample per pixel."""
        try:
            info = w.rhi().driverInfo()
            self.checked = True
            name = info.deviceName if isinstance(info.deviceName, str) else bytes(info.deviceName).decode(errors="replace")
            cpu = info.deviceType == type(info.deviceType).CpuDevice or any(s in name.lower() for s in SOFTWARE)
        except (AttributeError, RuntimeError, TypeError):
            return
        if cpu:                        # and stays there: two samples would cost a second CPU core
            self.soft = 2
            self.level = max(self.level, 2)

    def feed(self, w, gap, busy):
        """Once per drawn frame. gap: seconds since the previous one; busy: frames are wanted at full rate.
        Returns True when the level changed."""
        if self.fixed.isdigit():
            return False
        if not self.checked:
            self.first(w)
        if busy:
            self.gaps.append(gap)
        now = time.monotonic()
        if now < self.next:
            if not busy:
                self.gaps = []
            return False
        self.next = now + 1
        gaps, self.gaps = self.gaps, []
        if len(gaps) < 20:
            return False
        hz = (w.screen().refreshRate() if w.screen() else 0) or 60
        late = sum(g > 1.5 / hz for g in gaps) / len(gaps)
        self.strikes = self.strikes + 1 if late > .2 else 0
        old = self.level
        if self.trial and late > .7 * self.trial[1]:
            # the last step down did not help: something else (the compositor, the CPU) is slow, not our shader
            self.level = self.trial[0]
            self.useless_until = now + min(900, 120 * 2 ** self.useless)
            self.useless += 1
        elif self.strikes >= 2 and self.level < len(LEVELS) - 1 and now > self.useless_until:
            self.level += 1
            if now - self.raised < 20:          # the last step up did not hold
                self.best = self.level
                self.best_until = now + min(900, 60 * 2 ** self.best)
        elif late < .02 and self.level > 0 and now - self.changed > 60:
            if now > self.best_until:
                self.best = 0
            if self.level > max(self.best, self.soft):
                self.level -= 1
                self.raised = now
        self.trial = (old, late) if self.level > old else None
        if self.level != old:
            self.changed, self.strikes = now, 0
            self.next = now + 2                 # the change itself may cost a frame
        return self.level != old

    def apply(self, item, pixels):
        """Samples and texture size for one cat item; pixels: its physical edge length."""
        samples, scale = LEVELS[self.level]
        if item.property("pixel").width() > 0:
            return                     # pixel art: one sample per art pixel already, cheaper than any level
        v = item.property("pat2")
        if v is not None and v.w() != samples:
            v.setW(samples)
            item.setProperty("pat2", v)
        side = math.ceil(pixels * scale) if scale < 1 else 0
        if item.property("lowres") != QSizeF(side, side):
            item.setProperty("lowres", QSizeF(side, side))
        if scale < 1:                  # lines and soft edges are measured in texture pixels
            item.setProperty("unit", item.property("unit") / scale)


class Pacing:
    def __init__(self, app):
        self.app = app
        self.quality = Quality()
        self.lead = None               # the window whose refresh drives the engine
        self.showing = []              # windows the cat is drawn in
        self.stirred = 0.0             # last time the cursor moved or a button changed
        self.seen = None
        self.drawn = time.monotonic()
        self.hidden = False            # a full-screen program or the lock screen covers the desktop
        self.free = False              # no vsync (Xvfb, some VMs): frames would come as fast as the CPU allows
        self.quick = []
        self.watch = QTimer()
        self.watch.setInterval(2000)
        self.watch.timeout.connect(self.check_busy)
        if hasattr(app.bridge, "busy"):
            self.watch.start()

    # -- windows -------------------------------------------------------------
    def attach(self, w):
        w.afterAnimating.connect(lambda w=w: self.app.frame() if w is self.lead else None)

    def built(self):
        wins = [w for w, *_ in self.app.wins]
        self.lead = wins[0] if wins else None
        self.showing = list(wins)

    def hz(self):
        s = self.lead.screen() if self.lead else None
        return (s.refreshRate() if s else 0) or 60

    # -- pacing ----------------------------------------------------------------
    def every(self):
        """Draws every n-th refresh of the screen, so that the rhythm stays even: asleep about 30 frames a second,
        sitting still 50 or more, unless the processor has to do the drawing."""
        hz = self.hz()
        return max(1, round(hz / 30)) if self.app.cat.calm or self.quality.soft else max(1, math.floor(hz / 50))

    def resting(self):
        """Sitting or asleep with a still cursor: fewer frames are enough."""
        return self.every() > 1 and self.still()

    def still(self):
        c, a = self.app.cat, self.app
        if c.ball and (c.ball.speed > 0 or c.ball.hunting):
            return False
        if c.calm:
            return True
        return c.mode in ("sit", "nap") and not c.action and c.idle > 1 and time.monotonic() - self.stirred > 1 \
            and not c.particles and (c.home or a.pos == c.last_cursor)

    def skip(self, now):
        """True if this frame comes too soon: a resting cat waits for the timer, and so does every frame without vsync."""
        a, c = self.app, self.app.cat
        if a.queue:
            return False
        if self.resting() and now - a.last < (self.every() - .6) / self.hz() and (c.home or a.pos == c.last_cursor):
            return True
        return self.free and now - a.last < .8 * a.timer.interval() / 1000

    def stir(self):
        """Called before the engine update: notes cursor and button activity (at home: a hand over the cat)."""
        a, c = self.app, self.app.cat
        moved, self.seen = a.pos != self.seen, a.pos
        if c.home and c.x is not None:
            s = EXTENT * c.scale
            moved = moved and abs(a.pos[0] - c.x) < s and -s < c.y - a.pos[1] < 1.4 * s
        if moved or a.queue or a.buttons:
            self.stirred = time.monotonic()

    def nudge(self):
        """Timer: keeps a resting cat (or a window that gets no frames) alive."""
        a = self.app
        if a.st["paused"] or self.hidden:
            return
        if self.resting() or self.free or time.monotonic() - a.last > .1:
            for w in self.showing:
                w.update()

    def paint(self):
        """Puts the cat into the windows it touches and redraws those; the others stay untouched."""
        a, c = self.app, self.app.cat
        size = 2 * EXTENT * c.scale
        pad = 8 * c.scale
        rect = QRectF(c.x - size / 2 - pad, c.y - size * feet(c) - pad, size + 2 * pad, size + 2 * pad)
        rest = self.resting()
        now = time.monotonic()
        gap, self.drawn = now - self.drawn, now
        showing, lead = [], None
        for w, item, fx, things in a.wins:
            g = w.screen().geometry()
            dpr = w.effectiveDevicePixelRatio()
            k = grid(size * dpr)[0] if a.st["pixel"] else 0
            if c.home or c.yarn or things.isVisible():       # each piece repaints itself only when it changes
                things.put(c, item, g.x(), g.y(), k, dpr)
            on = rect.intersects(QRectF(g))
            if on:
                place(item, fx, c, a.st["coat"], c.x - g.x(), c.y - g.y(), dpr, a.st["pixel"])
                self.quality.apply(item, size * dpr)
                showing.append(w)
                if lead is None or g.contains(int(c.x), int(c.y)):
                    lead = w
            if item.isVisible() != on:
                item.setVisible(on)
                if not on:
                    fx.setVisible(False)
                w.update()             # one more frame to wipe the cat off
            elif on and not rest and not self.free:
                w.update()
        self.showing = showing
        if lead is not None:
            if lead is not self.lead and self.lead in showing:
                lead.update()          # hand over the frame clock
            self.lead = lead
            if self.quality.feed(lead, gap, not rest):
                for w in showing:
                    w.update()
        self.slow_input(rest)
        if not rest and not self.free:
            self.quick.append(gap)
            if len(self.quick) >= 60:   # steady frames far faster than the screen refreshes: pace them ourselves
                self.free = sorted(self.quick)[30] < .6 / self.hz()
                self.quick = []
        want = max(4, round(1000 * (self.every() - .5) / self.hz())) if rest else max(4, round(1000 / self.hz())) if self.free else 33
        if rest or a.timer.interval() != want:
            a.timer.start(want)        # counted from this very frame, it hits the same refresh every time

    def slow_input(self, rest):
        """Polling backends ask for the cursor less often while the cat rests."""
        clock = getattr(self.app.bridge, "clock", None)
        if clock is not None:
            want = 33 if rest else 8
            if clock.interval() != want:
                clock.setInterval(want)

    # -- full-screen programs and the lock screen ------------------------------
    def check_busy(self):
        a = self.app
        try:
            busy = bool(a.bridge.busy())
        except Exception:              # noqa: BLE001 - never let a platform probe stop the cat
            busy = False
        if a.st["paused"] or busy == self.hidden and (not busy or not any(w.isVisible() for w, *_ in a.wins)):
            return
        self.hidden = busy
        for w, *_ in a.wins:
            w.setVisible(not busy)
            if not busy:
                a.bridge.prepare(w)
        a.last = time.monotonic()
