"""Home mode: the cat leaves the cursor alone and lives on top of the taskbar.

It drives the cat with an imaginary toy, so walking, sitting and turning stay in engine.py. Qt-free, and the
site runs this very file too.
"""
import math

from .engine import REACH, REST, TILT, Spring, clamp, ease

HALF = 95                              # beyond this distance the cat no longer overlaps its house
LOW = REACH * math.sin(REST) * TILT    # the toy lies this far below the feet
BESIDE = REACH * math.cos(REST)        # and this far in front of them
# plan: (chance, shortest, longest) stay in seconds
PLANS = {"look": (3, 4, 9), "wash": (2, 3, 4), "eat": (2, 5, 8), "nap": (1.4, 25, 60), "play": (1.4, 3, 5)}


def furnish(left, right, floor, at, s):
    """Where everything stands. at: 0..1 along the taskbar. Returns left, right, floor, bowl, house."""
    house = clamp(left + (right - left) * at, left + 72 * s, right - 72 * s)
    bowl = house - 130 * s if house - left > 230 * s else house + 130 * s
    return [left, right, floor, bowl, house]


class Home:
    def __init__(self, left, right, floor, bowl, house):
        self.left, self.right, self.floor, self.bowl, self.house = left, right, floor, bowl, house
        self.behind = False                 # the cat is behind the front wall of its house
        self.indoors = False                # this nap happens in the house
        self.toy = None
        self.goal, self.pace = None, 0.0
        self.plan, self.there, self.stay = "come", False, 0.0
        self.beat = 0.0                     # time until the next small thing within a plan
        self.level = 1.0                    # food in the bowl
        self.shown = Spring(0.0)            # the bowl pops up when the cat moves in
        self.hand, self.stroke, self.love = None, 0.0, 0.0
        self.leaving = False                # called back: the bowl is packed away, the cat is free again

    def fit(self, left, right, floor, bowl, house):
        """The taskbar moved or the screen changed."""
        if self.goal:
            self.goal = (clamp(self.goal[0], left, right), self.goal[1] + floor - self.floor)
        elif self.toy and self.there and not left < self.toy[0] < right:
            self.stay = 0.0                     # its spot is gone, move on
        self.left, self.right, self.floor, self.bowl, self.house = left, right, floor, bowl, house

    def _go(self, cat, x, pace):
        s = cat.scale
        x = clamp(x, self.left + 62 * s, self.right - 62 * s)
        ahead = 1 if x > cat.x else -1
        self.goal, self.pace, self.there = (x + ahead * BESIDE * s, self.floor + LOW * s), pace, False

    def _free(self, x, s):
        """Moves a resting place away from the bowl and out of the doorway."""
        way = 1 if self.bowl > self.house else -1           # the side the bowl is on
        if abs(x - self.house) < HALF * s:
            x = self.house - way * (HALF + 8) * s
        if abs(x - self.bowl) < 66 * s:
            x = self.bowl + way * 92 * s
        if x < self.left + 62 * s or x > self.right - 62 * s:
            x = (self.bowl + self.house) / 2 + way * 200 * s
        return x

    def _next(self, cat):
        s, rng = cat.scale, cat.rng
        names = [k for k in PLANS if k != self.plan and (k != "eat" or self.level > .3)]
        pick = rng.random() * sum(PLANS[k][0] for k in names)
        for k in names:
            pick -= PLANS[k][0]
            self.plan = k
            if pick <= 0:
                break
        low, high = PLANS[self.plan][1], PLANS[self.plan][2]
        self.stay, self.beat = rng.uniform(low, high), 0.0
        self.indoors = self.plan == "nap" and rng.random() < .85
        low = self.floor + LOW * s
        if self.plan == "eat":
            side = 1 if cat.x < self.bowl else -1
            self.goal, self.pace, self.there = (self.bowl, low), 125, False
            if abs(cat.x - self.bowl) < 20 * s:          # standing in its own bowl: step aside first
                self.goal = (self.bowl - side * 90 * s, low)
        elif self.indoors:
            side = 1 if cat.x < self.house else -1
            self.goal, self.pace, self.there = (self.house + side * BESIDE * s, low), 120, False
            if not self.behind and abs(cat.x - self.house) < HALF * s:      # goes around to get in
                self.goal = (self.house - side * (HALF + 30) * s, low)
        elif rng.random() < .75 or self.behind or abs(self._free(cat.x, s) - cat.x) > 2 * s:
            x = self.bowl + rng.uniform(-420, 420) * s if rng.random() < .7 else rng.uniform(self.left, self.right)
            self._go(cat, self._free(x, s), rng.uniform(85, 150))
        else:
            self.there = False                   # stays where it is

    def _pet(self, cat, dt, hand):
        """Stroking: the hand moves back and forth over the cat. Returns True while it is being petted."""
        s = cat.scale
        dx, dy = (hand[0] - cat.x) / s, (cat.y - hand[1]) / s
        moved = math.hypot(hand[0] - self.hand[0], hand[1] - self.hand[1]) / s if self.hand else 0.0
        self.hand = hand
        over = abs(dx) < 36 and -8 < dy < 68
        self.stroke = self.stroke * math.exp(-1.5 * dt) + (min(moved, 30.0) if over else 0.0)
        petted = over and self.stroke > 24 and self.plan != "come"
        cat.pet_to, cat.pet_side = 1.0 if petted else 0.0, clamp(dx / 22, -1, 1)
        if petted:
            self.love += dt
            if self.love > .9:
                self.love = 0.0
                cat.sounds.append("purr")
                cat.emit("heart", dx * .6, -72, cat.rng.uniform(-8, 8), -26, 1.2, 4.5)
        return petted

    def drive(self, cat, dt, hand):
        """Returns where the imaginary toy is now; the cat follows that instead of the cursor."""
        s, rng = cat.scale, cat.rng
        if self.toy is None:
            self.toy = [cat.x + cat.facing * BESIDE * s, cat.y + LOW * s]
            x = clamp(cat.x, self.left + 60 * s, self.right - 60 * s)
            if abs(self.house - cat.x) > 300 * s:    # moves in next to its house
                x = self.house + (150 * s if cat.x > self.house else -240 * s)
                x = clamp(x, self.left + 62 * s, self.right - 62 * s)
            self.goal = (x, self.floor + LOW * s)
            self.pace = clamp(math.hypot(x - cat.x, self.floor - cat.y) / s / 2.6, 230, 760)
        self.shown.to(0.0 if self.plan == "come" else 1.0, 9, dt)
        cat.gentle = not (self.plan == "play" and self.there)
        cat.next_fidget = 9.0
        if self.plan != "nap":
            cat.idle = min(cat.idle, 2.0)
        cat.eat_to = 0.0
        self.level = min(1.0, self.level + dt / 90)          # somebody keeps refilling it
        away = abs(cat.x - self.house) > HALF * s            # slips behind the wall only where nobody can see the switch
        if away:
            self.behind = self.indoors and self.plan == "nap"
        if self._pet(cat, dt, hand) and self.plan != "nap":
            self.stay = max(self.stay, 1.0)
            return (self.toy[0], self.toy[1])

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
            if self.plan == "eat" and abs(self.toy[0] - self.bowl) > s:
                self.goal = (self.bowl, self.floor + LOW * s)
                return (self.toy[0], self.toy[1])
            if self.indoors and abs(cat.x - self.house) > 14 * s:
                side = 1 if cat.x < self.house else -1
                self.behind = True
                self.goal, self.pace = (self.house + side * BESIDE * s, self.floor + LOW * s), 95
                return (self.toy[0], self.toy[1])
            self.there = True
            if self.plan == "nap":
                cat.act("yawn")

        d = clamp(self.floor - cat.anchor[1], -22 * s * dt, 22 * s * dt)      # settles exactly onto the edge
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
        elif self.plan == "look" and self.beat <= 0:
            self.beat = rng.uniform(1.1, 2.8)
            near = math.hypot(hand[0] - cat.x, hand[1] - cat.y) < 320 * s
            a = math.atan2(max((hand[1] - cat.y) / TILT, 40 * s), hand[0] - cat.x) if near else rng.uniform(.35, math.pi - .35)
            self.toy = [cat.x + math.cos(a) * 27 * s, cat.y + math.sin(a) * 27 * TILT * s]
        elif self.plan == "play" and self.beat <= 0:
            self.beat = rng.uniform(1.0, 1.5)                # something invisible runs along the taskbar
            way = 1 if rng.random() < .5 else -1
            if cat.x < self.left + 220 * s:                  # near an end only toward the middle
                way = 1
            elif cat.x > self.right - 220 * s:
                way = -1
            x = cat.x + way * rng.uniform(80, 130) * s
            if x < self.left + 50 * s or x > self.right - 50 * s or abs(x - self.bowl) < 60 * s or abs(x - self.house) < HALF * s:
                x = cat.x - way * 105 * s
            x = clamp(x, self.left + 70 * s, self.right - 70 * s)
            self.toy = [x, self.floor + LOW * s]
        if self.stay <= 0:
            if self.plan == "nap" and cat.mode == "nap":     # wakes slowly instead of being startled
                cat.mode, cat.idle = "sit", 0.0
                cat.act("stretch")
                self.stay = 2.2
                self.plan = "look"
            elif self.plan != "play" or cat.planted:
                self.toy = [self.toy[0], self.floor + LOW * s]
                self._next(cat)
        return (self.toy[0], self.toy[1])
