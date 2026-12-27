"""A ball of yarn on the desktop. The cursor pushes it, the cat runs after it and bats it away.

Qt-free; the site runs this very file too.
"""
import math

from .engine import NEAR, TILT, Spring, clamp

R = 10.0                                # radius, in the cat's units


class Yarn:
    def __init__(self, x, y, area):
        self.x, self.y, self.vx, self.vy = x, y, 0.0, 0.0
        self.area = area                # left, top, right, bottom it stays within
        self.angle = 0.0
        self.shown = Spring(0.0)
        self.hand = None                # where the cursor was
        self.fun = 0                    # how often the cat still wants to bat it
        self.wait = 0.0                 # until its next go
        self.still = 9.0                # seconds since it last rolled
        self.hunting = False

    @property
    def speed(self):
        return math.hypot(self.vx, self.vy / TILT)

    def kick(self, a, v):
        """Sends it off. a: direction on the ground, v: speed."""
        self.vx, self.vy, self.still = math.cos(a) * v, math.sin(a) * v * TILT, 0.0

    def _roll(self, dt, s):
        left, top, right, bottom = self.area
        slow = math.exp(-1.15 * dt)
        self.x, self.y = self.x + self.vx * dt, self.y + self.vy * dt
        self.angle += self.vx * dt / (R * s) + self.vy * dt / (R * s)
        self.vx, self.vy = self.vx * slow, self.vy * slow
        if self.speed < 14 * s:
            self.vx, self.vy = 0.0, 0.0
        r = R * s
        if self.x < left + r or self.x > right - r:
            self.x, self.vx = clamp(self.x, left + r, right - r), -.65 * self.vx
        if self.y < top + 2 * r or self.y > bottom - r / 2:
            self.y, self.vy = clamp(self.y, top + 2 * r, bottom - r / 2), -.65 * self.vy
        self.still = 0.0 if self.speed > 0 else self.still + dt

    def _push(self, dt, hand, s):
        """The cursor is solid: running into the ball sends it ahead."""
        was, self.hand = self.hand or hand, hand
        mx, my = hand[0] - was[0], hand[1] - was[1]
        v = math.hypot(mx, my) / dt
        if v < 30:
            return False
        ux, uy = mx / dt / v, my / dt / v
        far = math.hypot(mx, my)
        bx, by = self.x - was[0], self.y - R * s - was[1]
        along = clamp(bx * ux + by * uy, 0.0, far)          # closest the cursor came since the last frame
        gx, gy = bx - ux * along, by - uy * along
        if math.hypot(gx, gy) > (R + 5) * s:
            return False
        side = math.atan2(uy / .6 + gy / (R * s) * .5, ux + gx / (R * s) * .5)
        self.kick(side, clamp(v * 1.15, 160 * s, 1700 * s))
        return True

    def drive(self, cat, dt, hand):
        """Returns what the cat should follow now: the ball while it is exciting, otherwise the cursor."""
        s = cat.scale
        self.shown.to(1.0, 11, dt)
        if self._push(dt, hand, s):
            self.fun = 4
        self._roll(dt, s)
        was = self.hunting
        self.hunting = self.fun > 0 and cat.mode != "carry" and not cat.home and not cat.buttons
        if self.hunting:
            cat.pace = max(cat.pace, 430 * s)
            dx, dy = self.x - cat.x, (self.y - cat.y) / TILT
            near = math.hypot(dx, dy) < (NEAR + 13) * s
            if not near and cat.planted and self.speed < 60 * s:
                cat.planted = cat.turning = False         # one more step
            self.wait = self.wait - dt if near and self.speed < 60 * s else .3
            if cat.action == "swipe" and near and cat.at > .16 and self.still > .1:
                self.fun -= 1
                self.kick(math.atan2(dy, dx) + cat.rng.uniform(-.5, .5), cat.rng.uniform(330, 620) * s)
            elif self.wait <= 0 and not cat.action:
                self.wait = .8
                cat.act("swipe")
        now = (self.x, self.y) if self.hunting else hand
        if was != self.hunting:
            cat.last_cursor = now               # a change of mind is not a jerk of the cursor
        return now
