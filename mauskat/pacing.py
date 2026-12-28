"""Frame pacing and drawing quality for the overlay windows.

Only windows the cat touches are redrawn. A sleeping cat (and on fast screens a sitting one) is drawn on every
n-th refresh only, about 30 times a second. Those frames are asked for by a timer that keeps to the refresh rhythm
measured while frames came back to back, and the cat is moved in the frame's polish step: changes made after it
would make Qt draw a second, identical frame right behind each one.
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
from PySide6.QtQuick import QQuickItem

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


class Beat:
    """The screen's refresh rhythm, measured from frames drawn back to back. A resting cat asks for its frames
    with a timer; keeping to this rhythm puts each of them on the same refresh phase, so they come out evenly."""

    def __init__(self):
        self.prev = None               # time of the last frame that came with the refresh
        self.at = None                 # the last one that also came on the beat of the one before: a refresh happened then
        self.sum, self.n = 0.0, 0      # time and refreshes counted between such frames

    def tick(self, now, hz):
        p = self.period(hz)
        if self.prev is not None:
            gap = now - self.prev
            n = round(gap / p)
            if 1 <= n <= 2 and abs(gap - n * p) < .2 * p:
                self.at = now
                self.sum += gap
                self.n += n
                if self.n > 2000:      # forget slowly: the rhythm of the last half minute or so counts
                    self.sum, self.n = self.sum / 2, self.n // 2
        self.prev = now

    def period(self, hz):
        p = 1 / hz
        if self.n >= 120 and abs(self.sum / self.n - p) < .02 * p:
            return self.sum / self.n
        return p

    def due(self, base, every, hz):
        """When to ask for the frame `every` refreshes after the one at time base."""
        p = self.period(hz)
        if self.at is None:
            return base + every * p
        return self.at + (round((base - self.at) / p) + every) * p


class Clock(QQuickItem):
    """An empty item whose polish step moves the cat: whatever it changes is drawn in this very frame."""

    def __init__(self, parent, polished):
        super().__init__(parent)
        self.setParentItem(parent)
        self.polished = polished

    def updatePolish(self):
        self.polished()


class Pacing:
    def __init__(self, app):
        self.app = app
        self.quality = Quality()
        self.beat = Beat()
        self.clocks = {}               # id(window): its Clock
        self.polishing = False         # the engine runs inside a polish step right now
        self.moved = False             # a polish step ran in this frame: its afterAnimating must not step again
        self.polished_step = False     # the last step ran in a polish step
        self.later = []                # windows to redraw once the polish step is over (Qt ignores it during one)
        self.rest = False              # the last frame was a resting one
        self.kicked = None             # when the timer last asked for a resting frame
        self.due = None                # when the next resting frame is due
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
        self.clocks[id(w)] = Clock(w.contentItem(), lambda w=w: self.polished(w))
        w.afterAnimating.connect(lambda w=w: self.animated(w))

    def built(self):
        wins = [w for w, *_ in self.app.wins]
        self.clocks = {id(w): self.clocks[id(w)] for w in wins if id(w) in self.clocks}
        self.lead = wins[0] if wins else None
        self.showing = list(wins)

    def animated(self, w):
        """Every frame of every window, after the polish step and before the scene is synchronised."""
        if w is self.lead:
            if self.moved:             # the cat moved in this frame's polish step already
                self.moved = False
            else:
                self.app.frame()
            # a frame between two resting ones (the one right after the cat came to rest): ask for the next one
            # now, so that it comes with the very next refresh and not one late
            if self.rest and self.due is not None and time.monotonic() > self.due - 1.5 / self.hz():
                self.kick()
        later, self.later = self.later, []
        for v in later:
            v.update()

    def polished(self, w):
        if w is self.lead:
            self.polishing = self.moved = True
            try:
                self.app.frame(polish=True)
            finally:
                self.polishing = False

    def redraw(self, w):
        if self.polishing:
            self.later.append(w)
        else:
            w.update()

    def kick(self):
        """Asks for a frame in which the cat moves, without a second one behind it."""
        clock = self.clocks.get(id(self.lead))
        if clock is not None:
            clock.polish()

    def wake(self, *_):
        """The cursor, a button or the wheel stirred while the cat rests: answer now, not at the next timer tick."""
        if self.rest and not self.app.st["paused"] and not self.hidden:
            self.kick()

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

    def skip(self, now, polish=False):
        """True if this frame comes too soon: a resting cat waits for the timer, and so does every frame without vsync.
        polish: the frame was asked for by kick(), the engine runs in its polish step."""
        a, c = self.app, self.app.cat
        if a.queue:
            return False
        if self.resting() and (c.home or a.pos == c.last_cursor):
            # resting frames move the cat only in the polish step, so that no second frame follows
            return not polish or now - a.last < (self.every() - .6) / self.hz()
        if (polish or self.polished_step) and now - a.last < .5 / self.hz():
            # woken right after a resting frame, or the frames right behind a polish step, which come untimed for a
            # moment (nothing was waiting for a refresh): moving the cat by a sliver of a frame would only add jitter
            self.redraw(self.lead)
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
        if self.resting():
            self.kicked = time.monotonic()
            self.kick()
        elif self.free or time.monotonic() - a.last > .1:
            for w in self.showing:
                w.update()

    def paint(self):
        """Puts the cat into the windows it touches and redraws those; the others stay untouched."""
        a, c = self.app, self.app.cat
        size = 2 * EXTENT * c.scale
        pad = 8 * c.scale
        rect = QRectF(c.x - size / 2 - pad, c.y - size * feet(c) - pad, size + 2 * pad, size + 2 * pad)
        rest = self.resting()
        self.polished_step = self.polishing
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
                self.redraw(w)         # one more frame to wipe the cat off
            elif on and not rest and not self.free:
                self.redraw(w)
        self.showing = showing
        if lead is not None:
            if lead is not self.lead and self.lead in showing:
                self.redraw(lead)      # hand over the frame clock
            self.lead = lead
            if self.quality.feed(lead, gap, not rest):
                for w in showing:
                    self.redraw(w)
        self.slow_input(rest)
        if not rest and not self.free:
            if not self.polishing:     # a frame that came with the refresh, right behind the one before
                self.beat.tick(now, self.hz())
            self.quick.append(gap)
            if len(self.quick) >= 60:   # steady frames far faster than the screen refreshes: pace them ourselves
                self.free = sorted(self.quick)[30] < .6 / self.hz()
                self.quick = []
        self.rest = rest
        if rest:
            # the next resting frame, every-th refresh after this one; not counted from now, so it never drifts
            hz, kicked, self.kicked = self.hz(), self.kicked, None
            base = kicked if kicked is not None and now - kicked < .5 / hz else a.last     # when the timer asked
            self.due = due = base + self.every() / hz if self.free else self.beat.due(base, self.every(), hz)
            a.timer.start(max(1, round(1000 * (due - time.monotonic()))))
            return
        self.due = None
        want = max(4, round(1000 / self.hz())) if self.free else 33
        if a.timer.interval() != want:
            a.timer.start(want)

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
