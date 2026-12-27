"""Home mode: the cat leaves the cursor alone and lives on top of the taskbar, with a house, a bowl and a ball of yarn.

It drives the cat with an imaginary toy, so walking, sitting and turning stay in engine.py. Qt-free, and the
site runs this very file too.
"""
import math

from .engine import REACH, REST, TILT, Spring, clamp, ease, wrap
from .yarn import R, Yarn

HALF = 90                              # beyond this distance the cat no longer overlaps its house
DOOR = 32                              # half the width of the doorway
DEPTH = 12.0                           # how far inside it sleeps, measured up the screen
LOW = REACH * math.sin(REST) * TILT    # the toy lies this far below the feet
BESIDE = REACH * math.cos(REST)        # and this far in front of them
SHY = 8.0                              # stands this much farther from the bowl, so that the food stays in sight
# plan: (chance, shortest, longest) stay in seconds
PLANS = {"look": (2.6, 4, 9), "wash": (1.8, 3, 4), "eat": (2.2, 5, 8), "nap": (1.4, 25, 60), "play": (2.4, 9, 14)}


def furnish(left, right, floor, at, s):
    """Where everything stands. at: 0..1 along the taskbar. Returns left, right, floor, bowl, house."""
    house = clamp(left + (right - left) * at, left + 58 * s, right - 58 * s)
    bowl = house - 104 * s if house - left > 260 * s or house - left > right - house else house + 104 * s
    return [left, right, floor, bowl, house]


def layers(cat):
    """What lies in front of what, from back to front. This is the only place that decides it; every renderer asks here.

    The cat is in front of everything. The one exception is a cat inside its house: then the front wall covers it."""
    h = cat.home
    if h and h.shown.x > .02:
        return ["back", "cat", "front", "bowl", "yarn"] if h.behind else ["back", "front", "bowl", "yarn", "cat"]
    return ["cat", "yarn"] if cat.near_ball and not h else ["yarn", "cat"]


class Home:
    def __init__(self, left, right, floor, bowl, house):
        self.left, self.right, self.floor, self.bowl, self.house = left, right, floor, bowl, house
        self.toy = None
        self.goal, self.pace = None, 0.0
        self.plan, self.there, self.stay = "come", False, 0.0
        self.first = ["play", "eat"]        # what it does right after moving in, last one first
        self.beat = 0.0                     # time until the next small thing within a plan
        self.level = 1.0                    # food in the bowl
        self.shown = Spring(0.0)            # the furniture pops up when the cat moves in
        self.hand, self.stroke, self.love = None, 0.0, 0.0
        self.indoors = False                # this nap happens in the house
        self.door = ""                      # "in" or "out" while it goes through the doorway
        self.depth = 0.0                    # how far inside it is
        self.place = [left, right, floor, bowl, house]       # where everything is gliding to
        self.sliding = [Spring() for _ in range(5)]
        self.calling = False                # called back while inside: comes out of the door first
        self.leaving = False                # called back: everything is packed away, the cat is free again
        self.yarn = Yarn(house + (106 if bowl < house else -106), floor, [left, floor, right, floor])
        self.drift = 0.0                    # how fast it is being taken along
        self.riding = False                 # goes along with its house while that is being moved
        self.around = False                 # walking around the ball
        self.hits = 0                       # how often it still wants to bat the ball

    @property
    def behind(self):
        """The cat is behind the front wall. It only ever gets there through the doorway."""
        return self.depth > 1.5

    def fit(self, left, right, floor, bowl, house):
        """The taskbar moved or the screen changed: everything glides over there."""
        self.place = [left, right, floor, bowl, house]

    def _glide(self, cat, dt):
        now = [self.left, self.right, self.floor, self.bowl, self.house]
        if now == self.place:
            self.riding, self.drift = False, 0.0
            return
        if self.plan == "come":                 # nobody has seen it yet
            new = list(self.place)
        else:
            for i, spring in enumerate(self.sliding):
                to = self.place[i]
                spring.x, was = now[i], spring.v
                spring.to(to, 7, dt)
                gain = abs(was) + 9000 * dt      # sets off gently, however far it has to go
                if abs(spring.v) > gain:
                    spring.v = math.copysign(gain, spring.v)
                    spring.x = now[i] + (was + spring.v) / 2 * dt
                if abs(to - spring.x) < .05 and abs(spring.v) < 1:
                    spring.x, spring.v = to, 0.0
            new = [spring.x for spring in self.sliding]
        dy, dx = new[2] - now[2], new[4] - now[4]
        self.left, self.right, self.floor, self.bowl, self.house = new
        self.yarn.y += dy
        if self.goal:                           # what it is heading for is moving too
            along = new[3] - now[3] if self.plan == "eat" else dx if self.indoors else 0.0
            self.goal = (clamp(self.goal[0] + along, new[0], new[1]), self.goal[1] + dy)
        elif self.plan == "eat" and self.there and abs(new[3] - self.place[3]) > 4 * cat.scale:
            self.stay = 0.0                     # the bowl slides away
        elif self.toy and self.there and not new[0] < self.toy[0] < new[1]:
            self.stay = 0.0                     # its spot is gone, move on
        if self.plan != "come":
            self.riding = self.riding or self.behind or self.door != ""
            self.drift = dx / dt if self.riding else 0.0
            cat.carry_along(dx if self.riding else 0.0, dy)          # stands on the taskbar, or in the house
            self.toy = [self.toy[0] + (dx if self.riding else 0.0), self.toy[1] + dy]

    def _go(self, cat, x, pace):
        s = cat.scale
        x = clamp(x, self.left + 62 * s, self.right - 62 * s)
        ahead = 1 if x > cat.x else -1
        self.goal, self.pace, self.there = (x + ahead * BESIDE * s, self.floor + LOW * s), pace, False

    def _taken(self, x, s):
        """Would a cat resting here stand in front of its things?"""
        return abs(x - self.house) < HALF * s or abs(x - self.bowl) < 62 * s or abs(x - self.yarn.x) < 48 * s

    def _free(self, x, s):
        """The resting place nearest to x that hides neither house, bowl nor ball."""
        low, high = self.left + 62 * s, self.right - 62 * s
        x = clamp(x, low, high)
        for i in range(60):
            for way in (1, -1):
                at = x + way * i * 16 * s
                if low <= at <= high and not self._taken(at, s):
                    return at
        return x

    def _next(self, cat):
        s, rng = cat.scale, cat.rng
        if self.first:
            self.plan = self.first.pop()
        else:
            names = [k for k in PLANS if k != self.plan and (k != "eat" or self.level > .3)]
            pick = rng.random() * sum(PLANS[k][0] for k in names)
            for k in names:
                pick -= PLANS[k][0]
                self.plan = k
                if pick <= 0:
                    break
        self.stay, self.beat = rng.uniform(PLANS[self.plan][1], PLANS[self.plan][2]), 0.0
        self.indoors = self.plan == "nap" and rng.random() < .85
        self.there = False
        low = self.floor + LOW * s
        if self.plan == "eat":                   # from the far side, facing the house
            side = 1 if self.house > self.bowl else -1
            self.goal, self.pace = (self.bowl - side * SHY * s, low), 125
            if (self.bowl - cat.x) * side < 20 * s:
                self.goal = (self.bowl - side * (74 - BESIDE) * s, low)
        elif self.plan == "play":
            self.hits = 3 + math.floor(rng.random() * 3)
        elif self.indoors:
            side = 1 if cat.x < self.house else -1
            self.goal, self.pace = (self.house + side * BESIDE * s, low), 120
        elif rng.random() < .75 or self._taken(cat.x, s):
            x = self.bowl + rng.uniform(-420, 420) * s if rng.random() < .7 else rng.uniform(self.left, self.right)
            self._go(cat, self._free(x, s), rng.uniform(85, 150))

    def _pet(self, cat, dt, hand):
        """Stroking: the hand moves back and forth over the cat. Returns True while it is being petted."""
        s = cat.scale
        dx, dy = (hand[0] - cat.x) / s, (cat.y - hand[1]) / s
        moved = math.hypot(hand[0] - self.hand[0], hand[1] - self.hand[1]) / s if self.hand else 0.0
        self.hand = hand
        over = abs(dx) < 36 and -8 < dy < 68
        self.stroke = self.stroke * math.exp(-1.5 * dt) + (min(moved, 30.0) if over else 0.0)
        petted = over and self.stroke > 24 and self.plan != "come" and not self.door
        cat.pet_to, cat.pet_side = 1.0 if petted else 0.0, clamp(dx / 22, -1, 1)
        if petted:
            self.love += dt
            if self.love > .9:
                self.love = 0.0
                cat.sounds.append("purr")
                cat.emit("heart", dx * .6, -72, cat.rng.uniform(-8, 8), -26, 1.2, 4.5)
        return petted

    # -- the doorway: turns its back, walks in, comes out facing us ----------------
    def _pass(self, cat, dt):
        s, inward = cat.scale, self.door == "in"
        cat.lock = -math.pi / 2 if inward else math.pi / 2
        if abs(wrap(cat.yaw_c.x - cat.lock)) < .3 and abs(wrap(cat.yaw_r.x - cat.lock)) < .12 and cat.duck.x > .85:
            step = (52 if self.calling else 25) * dt
            self.depth = clamp(self.depth + (step if inward else -step), 0.0, DEPTH)
        cat.rail = (self.house, self.floor - self.depth * s)
        cat.idle = min(cat.idle, .4)
        if self.depth == (DEPTH if inward else 0.0) and (not inward or cat.thread.x < .12):      # tail in, then turns around
            self.door, cat.rail, cat.lock = "", None, None
            cat.rest()
            self.toy = [cat.x + cat.facing * BESIDE * s, cat.y + LOW * s]
            if inward:
                self.there = True
                cat.mode, cat.idle = "sit", .6       # sits down while it turns around: there is no room to stand sideways
                cat.act("yawn")
        return (cat.x, cat.y + (-30 if inward else 30) * s * TILT)

    # -- the ball ------------------------------------------------------------------
    def _roll(self, cat, dt, hand):
        s, y = cat.scale, self.yarn
        y.area = [self.left + 2 * s, self.floor - 2 * R * s, self.right - 2 * s, self.floor + R * s / 2]
        if y.shove(dt, hand, s) and self.plan in ("look", "wash", "play") and not self.door:
            self.plan, self.hits, self.there, self.goal = "play", max(self.hits, 3), False, None
            self.stay = max(self.stay, 8.0)
        y.roll(dt, s)
        y.y, y.vy = self.floor, 0.0
        for at, room in ((self.house, (DOOR + 22) * s), (self.bowl, 32 * s)):      # never stops in front of door or bowl
            d = y.x - at
            if abs(d) < room and y.speed < 90 * s:
                way = (1 if y.vx > 0 else -1) if y.speed > 0 else (1 if d > 0 else -1)
                y.vx, y.still = way * 90 * s, 0.0

    def _play(self, cat, dt):
        """Walks up to the ball, bats it, runs after it."""
        s, y = cat.scale, self.yarn
        if self.hits <= 0:                       # that was the last swat: watches it roll away
            if not cat.action:
                self._next(cat)
            return (self.toy[0], self.toy[1])
        side = 1 if y.x > cat.x else -1
        if not self.left + 40 * s < y.x - side * 32 * s < self.right - 40 * s:
            side = -side                         # no room on this side
        spot = y.x - side * (32 - BESIDE) * s
        self.around = (y.x - side * (44 if self.around else 20) * s - cat.x) * side < 0
        if self.around:                          # it is on the wrong side of the ball: walks past it, then turns
            spot = y.x - side * 80 * s
        d = spot - self.toy[0]
        step = clamp(y.speed / s, 170, 420) * s * dt
        self.toy = [spot if abs(d) < step else self.toy[0] + math.copysign(step, d), self.floor + LOW * s]
        near = abs(cat.x - (y.x - side * 32 * s)) < 12 * s and y.speed < 30 * s and cat.facing == side
        if cat.planted and not near and not cat.action and y.speed < 30 * s and abs(cat.x - (y.x - side * 32 * s)) > 10 * s:
            cat.planted = cat.turning = False    # one more step
        self.beat = self.beat - dt if near and cat.planted else .22
        if cat.action == "swipe" and near and cat.at > .16 and y.still > .1 and self.hits > 0:
            self.hits -= 1
            y.kick(0.0 if side > 0 else math.pi, cat.rng.uniform(190, 520) * s)
        elif self.beat <= 0 and not cat.action and self.hits > 0:
            self.beat = .7
            cat.act("swipe")
        self.stay -= dt
        if not cat.action and self.stay <= 0 and (cat.planted or self.stay < -5):
            self._next(cat)
        return (self.toy[0], self.toy[1])

    def drive(self, cat, dt, hand):
        """Returns where the imaginary toy is now; the cat follows that instead of the cursor."""
        s, rng = cat.scale, cat.rng
        if self.toy is None:
            self.toy = [cat.x + cat.facing * BESIDE * s, cat.y + LOW * s]
            x = clamp(cat.x, self.left + 60 * s, self.right - 60 * s)
            if abs(self.house - cat.x) > 300 * s:    # moves in next to its house
                x = self.house + (112 * s if cat.x > self.house else -214 * s)
            x = self._free(x, s)
            self.goal = (x, self.floor + LOW * s)
            self.pace = clamp(math.hypot(x - cat.x, self.floor - cat.y) / s / 2.6, 230, 760)
        if self.calling and not self.behind and not self.door:
            self.calling = False
            cat.let_go()
            return hand
        self._glide(cat, dt)
        self.shown.to(0.0 if self.plan == "come" or cat.yarn else 1.0, 9, dt)
        cat.gentle = True
        cat.next_fidget = 9.0
        if self.plan != "nap":
            cat.idle = min(cat.idle, 2.0)
        cat.eat_to = 0.0
        cat.duck_to = 1.0 if self.door or self.behind else 0.0
        self.level = min(1.0, self.level + dt / 90)          # somebody keeps refilling it
        self._roll(cat, dt, hand)
        self.yarn.shown.x = self.shown.x
        if self.calling:
            if self.door != "out":
                self.door = "out"
                if cat.mode == "nap":
                    cat.act("wake")
        if self.door:
            self._pet(cat, dt, hand)
            return self._pass(cat, dt)
        if self._pet(cat, dt, hand) and self.plan != "nap":
            self.stay = max(self.stay, 1.0)
            return (self.toy[0], self.toy[1])
        if self.plan == "play":
            return self._play(cat, dt)

        if self.goal:
            gx, gy = self.goal[0] - self.toy[0], self.goal[1] - self.toy[1]
            d, step = math.hypot(gx, gy), self.pace * s * dt
            if d <= step:
                self.toy, self.goal = [self.goal[0], self.goal[1]], None
            else:
                self.toy = [self.toy[0] + gx / d * step, self.toy[1] + gy / d * step]
            return (self.toy[0], self.toy[1])
        if not self.there:
            if not cat.planted:
                return (self.toy[0], self.toy[1])
            dish = self.bowl - (1 if self.house > self.bowl else -1) * SHY * s
            if self.plan == "eat" and abs(self.toy[0] - dish) > s:
                self.goal = (dish, self.floor + LOW * s)
                return (self.toy[0], self.toy[1])
            if self.plan == "eat" and abs(abs(dish - cat.x) - BESIDE * s) > 2.5 * s:
                cat.planted = cat.turning = False            # one more step
                if abs(dish - cat.x) < BESIDE * s:           # too close: makes a little round and comes back
                    self.goal = (self.bowl - (1 if self.house > self.bowl else -1) * (74 + BESIDE) * s, self.floor + LOW * s)
                return (self.toy[0], self.toy[1])
            if self.indoors:
                if [self.left, self.right, self.floor, self.bowl, self.house] == self.place:
                    if abs(cat.x - self.house) < 8 * s:
                        self.door = "in"
                    else:                        # the house has moved meanwhile
                        side = 1 if cat.x < self.house else -1
                        self.goal = (self.house + side * BESIDE * s, self.floor + LOW * s)
                        cat.planted = cat.turning = False
                return (self.toy[0], self.toy[1])
            self.there = True
            if self.plan == "nap":
                cat.act("yawn")

        line = self.floor - self.depth * s
        d = clamp(line - cat.anchor[1], -22 * s * dt, 22 * s * dt)            # settles exactly onto the edge
        cat.anchor = (cat.anchor[0], cat.anchor[1] + d)
        self.toy[1] += d
        self.stay -= dt
        self.beat -= dt
        if self.plan == "come":
            self._next(cat)
        elif self.plan == "eat":
            cat.eat_to = 1.0 if self.stay > .6 else 0.0
            if self.beat <= 0 and self.stay > .6:
                self.beat = rng.uniform(.38, .62)
                cat.sounds.append("crunch")
            self.level = max(0.0, self.level - dt * .11)
        elif self.plan == "wash":
            cat.idle, cat.groom_left = max(cat.idle, .6), self.stay
        elif self.plan == "look" and self.beat <= 0 and not self.behind:
            self.beat = rng.uniform(1.1, 2.8)
            near = math.hypot(hand[0] - cat.x, hand[1] - cat.y) < 320 * s
            a = math.atan2(max((hand[1] - cat.y) / TILT, 40 * s), hand[0] - cat.x) if near else rng.uniform(.35, math.pi - .35)
            self.toy = [cat.x + math.cos(a) * 27 * s, cat.y + math.sin(a) * 27 * TILT * s]
        if self.stay <= 0:
            if self.plan == "nap" and cat.mode == "nap":     # wakes slowly instead of being startled
                cat.mode, cat.idle = "sit", 0.0
                cat.act("stretch")
                self.stay = 2.2
                self.plan, self.first = "look", ["play"]       # up and about for a while
            elif self.behind:
                if not cat.action:
                    self.door = "out"
            else:
                self.toy = [self.toy[0], self.floor + LOW * s]
                self._next(cat)
        return (self.toy[0], self.toy[1])
