"""The cat's behaviour and motion physics. No Qt dependency, tested on its own.

Local axes: x forward, y up, z sideways. Unit: the cat is about 60 units tall.
Facing angle (psi): 0 right, pi/2 toward the viewer, pi left, -pi/2 away from the viewer.
There are no cuts between poses: every value is a critically damped spring that keeps its velocity.
"""
import math
import random

LEFT, RIGHT, MIDDLE = 1, 2, 4
PI, TAU = math.pi, math.tau

BASE = dict(
    rx=-12, ry=20.5, rr=11.8,                 # hip: position, radius
    cx=11, cy=21.5, cr=10.6,                  # chest
    my=19, mr=12.2,                           # belly
    hx=20, hy=37, hz=0, hp=0, hr=0, hw=0,     # head: position, pitch, roll, extra turn
    f1x=12, f1y=0, f1z=5.6, f2x=12, f2y=0, f2z=-5.6,
    b1x=-12, b1y=0, b1z=6.2, b2x=-12, b2y=0, b2z=-6.2,
    tw=PI, tp=.22, tcw=0, tcp=.31,            # tail: direction, pitch and curl per segment
    eye=1, mouth=0, ear=0, happy=0, wide=0, bell=1,
)


def pose(**kw):
    p = dict(BASE)
    p.update(kw)
    return p


SIT = dict(rx=-6, ry=11.8, rr=13, cx=3.5, cy=25.5, cr=10.4, my=16, mr=12.6, hx=8, hy=43.5,
           f1x=10, f1z=4.4, f2x=10, f2z=-4.4, b1x=4, b1z=10.5, b2x=4, b2z=-10.5,
           tw=PI * .93, tp=-.34, tcw=-.17, tcp=.33)
POSES = {
    "stand": pose(),
    "sit": pose(**SIT),
    "groom": pose(**{**SIT, "hx": 10, "hy": 40.5, "hp": -.38, "hr": .12, "eye": 0, "happy": 1}),
    "nap": pose(rx=-9, ry=11.5, rr=12.2, cx=7, cy=10.8, cr=11.2, my=11.5, mr=12.8, hx=15, hy=12.5, hz=7,
                hp=-.2, hr=.16, hw=.5, f1x=14, f1y=1, f1z=7, f2x=14, f2y=1, f2z=-7, b1x=-4, b1y=1, b1z=9.5,
                b2x=-4, b2y=1, b2z=-9.5, tw=PI * .84, tp=-.1, tcw=-.44, tcp=.02,
                eye=0, happy=1, ear=-.3, bell=0),
    "flop": pose(rx=-12, ry=11, rr=11.8, cx=9, cy=10.4, cr=10.4, my=10.6, mr=12, hx=21, hy=14.5, hp=-.04,
                 f1x=21, f1y=1, f1z=14, f2x=21, f2y=1, f2z=-14, b1x=-16, b1y=1, b1z=14, b2x=-16, b2y=1, b2z=-14,
                 tp=-.05, tcp=.03, bell=0),
    "stretch": pose(rx=-13, ry=26, cx=11, cy=13, cr=9.8, my=19, mr=11.2, hx=23, hy=18, hp=.3,
                    f1x=31, f2x=31, b1x=-14, b2x=-14, tp=1.25, tcp=.2, eye=0, happy=1),
    # roll: curled up into a ball around (0, BALL): chin on the chest, paws tucked in, the tail wrapped over the back
    "roll": pose(rx=-3, ry=18.5, rr=13.4, cx=3, cy=19.5, cr=12.6, my=16.5, mr=16, hx=4.5, hy=15.5, hp=-1.35,
                 f1x=6, f1y=6.5, f1z=4.5, f2x=6, f2y=6.5, f2z=-4.5, b1x=-1.5, b1y=4, b1z=6.5, b2x=-1.5, b2y=4, b2z=-6.5,
                 tw=PI * .9, tp=1.75, tcw=0, tcp=.5, eye=0, happy=1, ear=-1.3),
    "startle": pose(rx=-9, ry=25, cx=8, cy=28, my=26, hx=15, hy=45, hp=.1, tp=1.35, tcp=0, wide=1, ear=.5),
    "carry": pose(rx=6, ry=13, rr=12, cx=2, cy=32.5, cr=9.8, my=22, mr=11.6, hx=-1.5, hy=45, hp=.24,
                  f1x=2.6, f1y=62.3, f1z=3.6, f2x=2.6, f2y=62.3, f2z=-3.6, b1x=12, b1y=0, b1z=6.5, b2x=12, b2y=0, b2z=-6.5,
                  tp=-1.0, tcp=.3, wide=.55, ear=-.25),
    "eat": pose(rx=-10, ry=14, rr=12.4, cx=8, cy=16.5, cr=10.6, my=14.5, mr=12.4, hx=19.5, hy=25.5, hp=-.36,
                f1x=11, f1z=6.4, f2x=11, f2z=-6.4, b1x=-3, b1z=9.5, b2x=-3, b2z=-9.5, tw=PI * .9, tp=-.3, tcw=-.2, tcp=.24, ear=-.1),
    "wait": pose(**{**SIT, "hp": .12, "hy": 44}),
    "dizzy": pose(**{**SIT, "f1z": 8, "f2z": -8, "eye": 1, "ear": -.5}),
}
ACTIONS = {"swipe": .5, "roll": 1.3, "hop": .95, "dizzy": 3.6, "startle": .5, "yawn": 1.9, "meow": .8,
           "spin": 1.35, "stretch": 1.7, "poke": 1.1, "land": .52, "pounce": .6, "purr": 1.7, "pat": .58, "wake": .3}
SOUND = {"swipe": "swat", "roll": "chirp", "hop": "chirp", "dizzy": "dizzy", "meow": "meow",
         "startle": "chirp", "yawn": "yawn", "spin": "chirp", "stretch": "yawn", "poke": None, "land": None, "pounce": None,
         "purr": "purr", "pat": "swat", "wake": None}
WALK_OFF = (.25, .75, 0, .5)          # f1 f2 b1 b2
RUN_OFF = (.5, .62, 0, .12)
TROT_OFF = (.5, 1.0, 0, .5)           # head-on, left and right have to alternate or the run cannot be seen


def lerp(a, b, t):
    return a + (b - a) * t


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def ease(t):
    t = clamp(t)
    return t * t * t * (t * (6 * t - 15) + 10)


def ramp(a, b, v):
    return ease((v - a) / (b - a))


def coast(u, a=.3):
    """0..1 over u = 0..1 at an even pace in the middle; the pace builds up and dies down smoothly over the first and
    the last share a (no jerk at either end). Used for the turn of a roll: a ball has no corners in its motion."""
    u = clamp(u)
    if u < a:
        x = u / a
        d = a * (x * x * x - x * x * x * x / 2)
    elif u > 1 - a:
        x = (1 - u) / a
        d = 1 - a - a * (x * x * x - x * x * x * x / 2)
    else:
        d = a / 2 + u - a
    return d / (1 - a)


def hit_(q):
    """How much of a swat's weight is on the paw at share q of its time."""
    return ease((q - .3) / .2) * (1 - ease((q - .7) / .3))


def grip(v):
    """How firmly a cat moving at v follows and brakes: the faster, the longer the way to a halt."""
    return min(13.0 + v / 110, 22.0, 22000.0 / max(v, 1.0))


def wrap(a):
    return (a + PI) % TAU - PI


class Spring:
    """Closed-form critically damped spring: independent of frame rate, no overshoot."""
    __slots__ = ("x", "v")

    def __init__(self, x=0.0):
        self.x, self.v = x, 0.0

    def to(self, target, w, dt):
        y = self.x - target
        j = self.v + w * y
        e = math.exp(-w * dt)
        self.x = target + (y + j * dt) * e
        self.v = (self.v - w * j * dt) * e
        return self.x


class Particle:
    __slots__ = ("kind", "x", "y", "vx", "vy", "age", "life", "size")

    def __init__(self, kind, x, y, vx, vy, life, size):
        self.kind, self.x, self.y, self.vx, self.vy = kind, x, y, vx, vy
        self.age, self.life, self.size = 0.0, life, size


TAIL = 6
SPINS = ("spin_h", "spin_c", "spin_r")
ANGLES = ("barrel", "flip", "spin_h", "spin_c", "spin_r")
FEET = ("f1y", "f2y", "b1y", "b2y")
LIMBS = ("f1x", "f1y", "f1z", "f2x", "f2y", "f2z", "b1x", "b1y", "b1z", "b2x", "b2y", "b2z")
ROUND = ("hp", "hr", "hw", "tw", "tp", "tcw", "tcp", "mouth", "ear", "happy", "wide")      # angles and shares
GRIP_X, GRIP_Y = 5.0, 66.0        # where the paws grip the cursor while hanging (forward, up)
TILT = math.sin(.33)              # on-screen share of ground depth (same angle as rig.PITCH)
REACH = 30.0                      # the cursor rests on the ground this far ahead of the body centre
NEAR = 34.0                       # stops this far from the cursor
REAR, REAR_REACH = -1.05, 38.0    # back-turned stance: angle and cursor distance
FRONT, FRONT_REACH = 1.36, 36.0   # the same for coming straight at the viewer
STAY = 72.0                       # cursor within this radius: no walking, the cat turns in place
PAW = 48.0                        # the paw reaches this far; to hit beyond it, the cat takes a step
COIL = .1                         # time spent crouching and coiling before a pounce
BURST = 800.0                     # sudden cursor acceleration (units/s) that makes the cat pounce; anything gentler is walked or run
LEAP_NEAR, LEAP_FAR = 85.0, 150.0 # length of a pounce, by how hard the cursor was yanked; the rest of the way it runs
LEAP_FROM = 230.0                 # a cursor closer than this is never pounced at, however fast it moves
# A forward roll rolls like a ball: it curls up while it starts to turn, turns once around the middle of the ball
# and covers exactly as much ground as that turn (angle times radius), then unfolds onto its feet.
TIP = .15                         # it picks its way and its length this early on, while it has barely started to turn
ROLL_AT, ROLL_FOR = .04, 1.02     # the turn starts and lasts this long
BALL = 16.5                       # radius of the ball: also the height of its middle, which the body turns around
CURL_IN, CURL_OUT = .4, .38       # curling up at the start, unfolding at the end
STROLL = 120.0                    # slowest pace; otherwise the cat goes a little faster than the cursor did
SPRINT = 2300.0                   # fastest pace in pixels per second
PUSH = 15000.0                    # hardest push or braking of the legs in pixels per second squared
ROOTED = ("dizzy", "purr", "spin", "stretch", "yawn", "roll", "meow")      # done on the spot
LEAVES = ("purr", "spin", "stretch", "yawn", "meow")                       # but these are dropped when the cursor moves off
REST = .62                        # resting angle, turned slightly from profile toward the viewer


class Cat:
    """Call update(dt, cursor, buttons); rig.build() turns the result into drawing data."""

    def __init__(self, seed=None):
        self.rng = random.Random(seed)
        self.x = self.y = None
        self.px, self.py = Spring(), Spring()
        self.scale, self.gap, self.nap_after = 1.0, 1.0, 14.0
        self.facing = 1
        self.s = {k: Spring(v) for k, v in BASE.items()}
        self.p = dict(BASE)
        self.head_to = .6                       # unwrapped target heading
        self.yaw_h, self.yaw_c, self.yaw_r = Spring(.6), Spring(.6), Spring(.6)
        self.lock = None                        # tests only: holds the body at a fixed angle
        self.cvx, self.cvy = Spring(), Spring() # smoothed cursor velocity
        self.svx, self.svy = Spring(), Spring() # the same, much slower: the difference is how sudden a move is
        self.surge = 0.0                        # strongest recent burst, quickly forgotten
        self.leapt = -9.0                       # when it last pounced
        self.mean = Spring()
        self.pace = 0.0                         # how fast the cursor has been moving lately: sets the cat's own speed
        self.top = Spring(0.0)                  # its speed limit right now; rises and falls gradually
        self.source = "hand"                    # what the cat is following
        self.grow = None                        # size it is growing or shrinking to
        self.pending = None                     # the next home, while the last one is still being packed away
        self.near_ball = True                   # the ball of yarn is drawn in front of the cat
        self.since = -9.0                       # when the mode last changed
        self.turned = -9.0                      # when it last changed sides
        self.far_off = False                    # the cursor was out of reach when this action began
        self.slow_x, self.slow_y = Spring(), Spring()      # the cursor as the body sees it; the head is quicker
        self.serial = 0                         # counts actions
        self.fwd, self.lat = Spring(30.0), Spring()     # where the paws reach for the cursor
        self.mark = self.push = (0.0, 0.0)      # where the pounce will land, and the speed it starts with
        self.kick = 0.0                         # phase of the hind legs while hanging
        self.backing = False                    # stepping off the cursor
        self.waiting = False                    # the computer shows its busy cursor
        self.wait = Spring(0.0)                 # the little loader over its head
        self.leg, self.leg_t, self.purred = 0.0, 0.0, -9.0     # one stroke of a cursor being shaken
        self.yarn = None                        # a yarn.Yarn lying around
        self.wheel = -9.0                       # when the wheel last turned
        self.rail = None                        # led along exactly this path (through the door of its house)
        self.thread, self.aloft = Spring(0.0), Spring(0.0)      # 1 while it passes through a door; 1 while it turns around indoors
        self.duck, self.duck_to = Spring(0.0), 0.0      # head and tail low, to fit through the door
        self.planted = False                    # feet planted: only looks and turns
        self.anchor = (0.0, 0.0)
        self.turning = False
        self.took = 0.0                         # moment of takeoff
        self.drift = (0.0, 0.0)                 # how fast the landing spot moves while in the air
        self.leap = 0.0                         # pounce length: 0 in place, 1 longest
        self.aimed = False                      # whether the pounce goes somewhere or stays in place
        self.under = 0.0                        # how long the cursor has been under the body
        self.away = False                       # cursor went up: the cat turns its back to us
        self.rear = Spring(0.0)
        self.toward = False                     # cursor went down: the cat comes toward us
        self.front = Spring(0.0)
        self.trail = [0.0, 0.0]                 # recent cursor path, slowly forgotten
        self.toy = (REACH, 0.0)                 # cursor position on the ground: (forward, side)
        self.walk, self.run = Spring(), Spring()
        self.turn, self.depth = Spring(), Spring()
        self.lean = Spring()
        self.look_y = Spring()
        self.gaze = Spring()                    # head turn relative to the body
        self.dizzy = Spring()
        self.mir = Spring(1.0)                  # side of the tail and sleeping head that faces the viewer
        self.sq, self.sq_v = 0.0, 0.0           # squash and stretch, underdamped
        self.lift = self.barrel = self.flip = 0.0
        self.curl = 0.0                         # 1 while it is rolled up into a ball (rig.py rounds every animal off)
        self.area = None                        # (left, top, right, bottom) a roll must not leave
        self.tour, self.glide = 0.0, (0.0, 0.0) # length of the roll, and the speed it moves the cat at
        self.pivot = 18.0
        self.spin_h = self.spin_c = self.spin_r = 0.0
        self.paw = "f1"
        self.mirror = 1
        self.tail_side = Spring(1.0)            # with its back turned, the tail wraps to the far side of the cursor
        self.sig, self.raw, self.res = None, {}, {}    # leftover offset of an interrupted motion
        self.out, self.out_v, self.raw_v = {}, {}, {}  # what was shown last, how fast it changed, how fast the plan changed
        self.fresh = False
        self.phase = self.t = self.idle = self.at = 0.0
        self.mode, self.action = "stand", None
        self.blink_t, self.next_blink = 9.0, 2.0
        self.next_fidget = 5.0
        self.groom_left = 0.0
        self.swing = self.swing_v = 0.0         # pendulum angle while hanging
        self.bend = self.bend_v = 0.0           # lag of the body below the waist
        self.hold = Spring(0.0)
        self.hold_t, self.slip_t, self.next_slip, self.slip_paw = 0.0, 9.0, 3.0, "f2"
        self.grip = {"f1": 0.0, "f2": 0.0}
        self.home = None                        # home.Home while the cat is off duty
        self.gentle = False                     # walks where it would otherwise pounce
        self.eat_to, self.pet_to, self.pet_side = 0.0, 0.0, 0.0
        self.pet, self.stroked = Spring(0.0), Spring(0.0)
        self.pacing = Spring(1.0)               # which way the feet go around: 1 forward, -1 backward
        self.buttons = 0
        self.held = self.drag = 0.0
        self.lost = False                       # slipped off the cursor
        self.clicks, self.flips = [], []
        self.last_dir, self.last_cursor = 0, None
        self.puff = self.zed = 0.0
        self.tail = [[-1.0, 0.0, 0.0] for _ in range(TAIL)]
        self.tail_v = [[0.0, 0.0, 0.0] for _ in range(TAIL)]
        self.particles, self.sounds = [], []

    # -- input ------------------------------------------------------------
    def act(self, name):
        self.action, self.at = name, 0.0
        self.serial += 1
        self.idle = 0.0
        self.groom_left = 0.0
        if SOUND[name]:
            self.sounds.append(SOUND[name])
        for q in self.particles:                 # on waking, leftover z's fade quickly
            if q.kind == "zed":
                q.life = min(q.life, q.age + .25)
        self._near_paw()
        if name == "swipe":
            self.sq_v -= .9
        elif name == "pounce":
            self.leap = .6
        elif name in ("hop", "startle"):
            self.sq_v -= 2.6
        elif name == "meow":
            self.emit("meow", 16 if math.cos(self.yaw_c.x) >= 0 else -16, -86, 0, -3, 1.1, 1)
        elif name == "purr":
            for i in range(4):
                self.emit("heart", (i - 1.5) * 15, -58 - 8 * (i % 2), (i - 1.5) * 9, -17 - 4 * i, 1.5, 4.2)
        if name == "hop":
            for i in range(5):
                a = -PI / 2 + (i - 2) * .45
                self.emit("heart", (i - 2) * 11, -70 + abs(i - 2) * 4, math.cos(a) * 30, math.sin(a) * 40, 1.1, 5)

    def trick(self, name):
        """A trick on request; not while it hangs, or squeezes through its own door."""
        if self.mode != "carry" and not (self.home and (self.home.door or self.home.behind)):
            self.act(name)

    def _near_paw(self):
        self.paw = "f1" if math.cos(self.yaw_c.x) >= 0 else "f2"

    def press(self, new):
        if new & LEFT:
            self.clicks = [c for c in self.clicks if self.t - c < 1.1] + [self.t]
            if len(self.clicks) >= 4:
                self.clicks = []
                self.act("meow")
            else:
                self._swat(-1)
        elif new & RIGHT:
            self._swat(1)
        elif new & MIDDLE:
            self.act("pat")

    def _swat(self, side):
        """Left button, left paw. side: which paw as seen on the screen, whatever way the cat is facing."""
        self.act("swipe")
        self.paw = "f1" if (side < 0) == (math.sin(self.yaw_c.x) >= 0) else "f2"

    def scroll(self):
        """The wheel turned: a forward roll, once per turn of the wheel."""
        fresh, self.wheel = self.t - self.wheel > .4, self.t
        if fresh and self.planted and not self.home and self.mode not in ("nap", "carry") and self.action in (None, "poke"):
            self.act("roll")
            self.sounds.pop()                    # quietly: people scroll all day

    @property
    def ball(self):
        """The ball of yarn in sight: the one at home, or the one on the desktop."""
        return self.yarn or (self.home.yarn if self.home else None)

    # -- used by home.py ----------------------------------------------------------
    def rest(self):
        """Stops right here."""
        self.planted, self.turning, self.under = True, False, 0.0
        k = grip(math.hypot(self.px.v, self.py.v))
        self.anchor = (self.x + self.px.v / k, self.y + self.py.v / k)       # using up the remaining speed

    def carry_along(self, dx, dy):
        self.x, self.y = self.x + dx, self.y + dy
        self.px.x, self.py.x = self.x, self.y
        self.anchor = (self.anchor[0] + dx, self.anchor[1] + dy)

    def let_go(self):
        """The cat is free again; the furniture disappears."""
        self.home.leaving = True
        self.px.v += self.home.drift
        self.gentle, self.eat_to, self.pet_to, self.duck_to, self.lock, self.rail = False, 0.0, 0.0, 0.0, None, None
        self.flips, self.trail = [], [0.0, 0.0]

    def emit(self, kind, x, y, vx, vy, life, size):
        self.particles.append(Particle(kind, x, y, vx, vy, life, size))

    def send_home(self, home):
        """Off duty: `home` (a home.Home) leads the cat until call()."""
        if self.yarn:
            self.yarn.leaving = True
        if self.home and not self.home.leaving:  # changed our mind while it was on its way out: stay
            self.home.calling = False
            self.home.fit(*home.place)
        elif self.home and self.home.shown.x > .02:
            self.pending = home                  # first the old furniture has to go
        else:
            self.home, self.pending = home, None

    def call(self):
        self.pending = None
        if self.home and not self.home.leaving:
            if self.home.behind or self.home.door:       # not through the wall: it comes out of the door first
                self.home.calling = True
                return
            self.let_go()
            if self.mode == "nap":
                self.act("wake")

    # -- every frame ------------------------------------------------------
    def update(self, dt, cursor, buttons=0):
        dt = min(max(dt, 1e-4), .05)
        self.t += dt
        if self.grow is not None:
            self.scale += (self.grow - self.scale) * (1 - math.exp(-11 * dt))
            if abs(self.grow - self.scale) < .001:
                self.scale, self.grow = self.grow, None
        s, source = self.scale, "hand"
        if self.x is None:                       # first of all: whatever was switched on last time needs to know where it is
            self.x, self.y, self.last_cursor = cursor[0] - REACH * s, cursor[1], cursor
            self.px.x, self.py.x = self.x, self.y
            self.slow_x.x, self.slow_y.x = cursor[0], cursor[1]
        if self.home:
            if not self.home.leaving:
                cursor, buttons = self.home.drive(self, dt, cursor), 0
                source = "hand" if self.home.leaving else "home"
            else:
                self.home.yarn.shown.x = self.home.shown.to(0.0, 14, dt)
                if self.home.shown.x < .02:
                    self.home, self.pending = self.pending, None
        if self.yarn:
            if self.yarn.leaving and self.yarn.shown.x < .02:
                self.yarn = None
            elif not self.home:
                cursor = self.yarn.drive(self, dt, cursor)
                source = "ball" if self.yarn.hunting else source
            else:
                self.yarn.drive(self, dt, (-9999.0, -9999.0))
        if self.ball:                            # changes sides only while it does not touch the cat
            by, bx = (self.ball.y - self.y) / s, abs(self.ball.x - self.x) / s
            if self.near_ball != (by > 0) and (bx > 52 or abs(by) > 26):
                self.near_ball = by > 0
        cx, cy = cursor
        if source != self.source:                # a change of mind is not a jerk of the cursor
            self.source, self.last_cursor = source, cursor
        mx, my = cx - self.last_cursor[0], cy - self.last_cursor[1]
        self.last_cursor = cursor
        moved = math.hypot(mx, my)
        self._shake(mx, dt)

        new = buttons & ~self.buttons
        if new:
            if self.mode == "nap":
                self.act("startle")
            else:
                self.press(new)
        self.buttons = buttons
        if buttons & LEFT:
            self.held += dt
            self.drag += moved
        else:
            self.held = self.drag = 0.0
        if self.mode == "carry" and moved > 260:  # the cursor was snatched away in an instant: loses its grip
            self.mode, self.lost = "stand", True
            self.act("land")
        near = math.hypot(cx - self.x, cy - self.y) < 95 * s      # out of reach it runs there first
        self.lost = self.lost and not near
        carrying = self.held > .16 and self.drag > 16 and not self.lost and (near or self.mode == "carry")
        if carrying and self.mode != "carry":    # lunges at the cursor and grabs it
            self.sq_v += 2.4
            self.hold_t, self.slip_t, self.next_slip = 0.0, 9.0, self.rng.uniform(2.2, 3.6)
            self.sounds.append("chirp")
        elif self.mode == "carry" and not carrying:
            self.mode = "stand"
            self.act("land")
            self.sq_v += 1.6

        # The cursor is an object on the ground: the cat moves so that it sits right in front of its paws.
        hx, hy = clamp(mx / dt, -9000, 9000), clamp(my / dt, -9000, 9000)
        ux, uy = self.cvx.to(hx, 30, dt), self.cvy.to(hy, 30, dt)
        lx, ly = self.svx.to(hx, 8, dt), self.svy.to(hy, 8, dt)
        self.surge = max(self.surge * math.exp(-9 * dt), min(math.hypot(ux - lx, uy - ly), math.hypot(ux, uy)) / s)
        self.pace = max(0.0, self.mean.to(math.hypot(ux, uy), 5, dt))
        gap = .8 + .2 * self.gap
        fade = math.exp(-3.2 * dt)
        self.trail = [self.trail[0] * fade + mx / s, self.trail[1] * fade + my / s]
        wx, wy = self.trail
        self._plant(carrying, cx, cy, math.hypot(ux, uy), gap, dt)
        flying = not carrying and self.action == "pounce" and self.at < self.touch
        if not carrying and not self.planted and self.surge > BURST and abs(ux) > .7 * abs(uy) \
                and math.hypot(cx - self.x, cy - self.y) > (60 if self.home else LEAP_FROM) * s and math.hypot(self.px.v, self.py.v) < 900 * s:
            self._leap(clamp((self.surge - BURST) / 1500))
        if math.hypot(wx, wy) > 22 and not self.planted:
            if wy < -.6 * abs(wx):
                self.away = True
            elif wy > -.2 * abs(wx):
                self.away = False
            if wy > .8 * abs(wx):
                self.toward = True
            elif wy < .35 * abs(wx):
                self.toward = False
        if self.home and not self.home.leaving and (self.home.goal is None or self.home.plan != "come"):
            self.toward = False                  # on the taskbar it always stands sideways
        rear = self.rear.to(1.0 if self.away else 0.0, 13, dt)
        front = self.front.to(1.0 if self.toward and not self.away else 0.0, 9, dt)
        offx = lerp(lerp(REACH * math.cos(REST), FRONT_REACH * math.cos(FRONT), front), REAR_REACH * math.cos(REAR), rear) * gap
        offy = lerp(lerp(REACH * math.sin(REST), FRONT_REACH * math.sin(FRONT), front), REAR_REACH * math.sin(REAR), rear) * gap * TILT
        ahead = (cx - self.x) * self.facing / s
        if not carrying and not self.planted and not self.rail and (ahead < -4 or (ahead < 12 and ux * self.facing < -60 * s)):
            if self.t - self.turned > .25 and self.action != "dizzy" and not flying:       # makes up its mind, no dithering
                self.facing, self.turned = -self.facing, self.t           # cursor passed underneath: turn in place
        self.slow_x.to(cx, 16, dt)
        self.slow_y.to(cy, 16, dt)
        if carrying:
            yaw = self.yaw_c.x
            tx = cx - GRIP_X * math.cos(yaw) * s
            ty = cy + (GRIP_Y * math.cos(.33) - GRIP_X * math.sin(yaw) * TILT) * s
            k = lerp(18.0, 42.0, ease(self.hold_t / .25))      # keep the paws on the cursor
            self.hold_t += dt
            self.away = self.toward = False
            if abs(ux) > 220 * s:
                self.facing = 1 if ux > 0 else -1
        else:
            lead = .025                          # don't fall behind fast moves
            if self.rail:
                tx, ty = self.rail
                self.planted = False
            elif self.home and not self.home.leaving:       # walks up to it from whatever side it is on, never backwards
                gap_x = abs(cx - self.x) - offx * s
                tx = self.x + math.copysign(gap_x, cx - self.x) if gap_x > 0 else self.x
                ty = cy - offy * s
            else:                               # heads straight for it and stops within reach; never makes room for it
                gx, gy = cx + ux * lead - self.x, (cy + uy * lead - self.y) / TILT
                d, near = math.hypot(gx, gy), NEAR * gap * s
                if self.under > .2 or self.backing:          # standing right on it: one step aside
                    self.backing = d < .8 * near
                    a = math.atan2(gy, gx) if d > 3 * s else REST if self.facing > 0 else PI - REST
                    gx, gy = (gx - near * math.cos(a), gy - near * math.sin(a)) if self.backing else (0.0, 0.0)
                elif d > near:                              # arrives a little behind it, so that it lies toward the viewer
                    a = REAR if self.away else FRONT if self.toward else REST
                    to = math.atan2(gy, gx)
                    to += wrap((a if self.facing > 0 else PI - a) - to) * .7 * ramp(1.25, 2.2, d / near)
                    gx, gy = gx - near * math.cos(to), gy - near * math.sin(to)
                else:
                    gx, gy = 0.0, 0.0
                tx, ty = self.x + gx, self.y + gy * TILT
            k = grip(math.hypot(self.px.v, self.py.v)) * (lerp(.45, 1, ease(self.at / .4)) if self.action == "land" else 1)
            leaping = self.action == "pounce" and self.at < self.touch
            err = math.hypot(tx - self.x, ty - self.y)
            if self.planted or (leaping and self.at < COIL):
                tx, ty = self.anchor
            elif not self.rail and err < (1.2 if self.home else 6) * s and math.hypot(ux, uy) < 60 * s and self.action != "land" and not leaping:
                self.planted, self.under = True, 0.0         # arrived: stop softly, using up the remaining speed
                self.anchor = tx, ty = self.x + self.px.v / k, self.y + self.py.v / k
        ovx, ovy = self.px.v, self.py.v
        if flying and self.at < COIL:
            self.aimed = not self.planted
        if flying and self.at >= COIL and self.aimed:       # near-constant airspeed; corrects its path if the cursor moves
            if self.at - dt < COIL:
                self.anchor = self.mark = (self.x, self.y)
                self.drift = (0.0, 0.0)
                self.took = self.at
                self.push = (self.px.v, self.py.v)
            span = self.touch - self.took
            u = clamp((self.at + dt - self.took) / span)
            far = math.hypot(tx - self.anchor[0], ty - self.anchor[1])
            part = min(1.0, lerp(LEAP_NEAR, LEAP_FAR, self.leap) * s / max(far, 1.0))
            gx, gy = lerp(self.anchor[0], tx, part) - self.mark[0], lerp(self.anchor[1], ty, part) - self.mark[1]
            if self.at - dt >= COIL:                 # hardly steers once in the air, and never with a jerk
                w, soft = min(9 * (1 - u), 260 * s / max(math.hypot(gx, gy), 1.0)), 1 - math.exp(-20 * dt)
                self.drift = (lerp(self.drift[0], gx * w, soft), lerp(self.drift[1], gy * w, soft))
                gx, gy = self.drift[0] * dt, self.drift[1] * dt
            self.mark = (self.mark[0] + gx, self.mark[1] + gy)
            for p, o, to, v0 in ((self.px, self.anchor[0], self.mark[0], self.push[0]), (self.py, self.anchor[1], self.mark[1], self.push[1])):
                m0, m1, d = v0 * span, .55 * (to - o), to - o       # leaves with the speed it had, lands still running
                p.x = o + ((u - 2) * u + 1) * u * m0 + (3 - 2 * u) * u * u * d + (u - 1) * u * u * m1
                p.v = (((3 * u - 4) * u + 1) * m0 + 6 * u * (1 - u) * d + (3 * u - 2) * u * m1) / span
            was = (self.x, self.y)
            over = max(0.0, self.at + dt - self.touch)           # the rest of the frame it touches down in
            self.px.x, self.py.x = self.px.x + self.px.v * over, self.py.x + self.py.v * over
            self.x, self.y = self.px.x, self.py.x
            self.px.v, self.py.v = (self.x - was[0]) / dt, (self.y - was[1]) / dt
            self.top.x, self.top.v = math.hypot(self.px.v, self.py.v), 0.0
        else:
            ox, oy = self.x, self.y
            self.px.to(tx, k, dt)
            self.py.to(ty, k, dt)
            if not carrying:                                     # legs have a top speed and need time to reach it
                v = math.hypot(self.px.v, self.py.v)
                # keeps the hand's average speed and only hurries when it falls behind; a trembling hand must not show
                pace = max(STROLL * s, self.pace + 4.2 * (math.hypot(tx - ox, ty - oy) - .07 * self.pace))
                if not self.home and not self.backing and v > 1:       # turns toward it first, then goes
                    along = (self.px.v * math.cos(self.yaw_c.x) + self.py.v / TILT * math.sin(self.yaw_c.x)) / math.hypot(self.px.v, self.py.v / TILT)
                    pace *= lerp(.12, 1, max(ramp(-.2, .6, along), ramp(220, 420, math.hypot(cx - self.x, cy - self.y) / s)))
                if self.planted:
                    pace = STROLL * s
                top = max(self.top.to(min(pace, SPRINT * max(s, .7)), 12, dt), math.hypot(ovx, ovy) - PUSH * dt)
                if self.action == "land":
                    top = max(top, v)
                nvx, nvy = (self.px.v * top / v, self.py.v * top / v) if v > top else (self.px.v, self.py.v)
                old, sp = math.hypot(ovx, ovy), math.hypot(nvx, nvy)
                gain = old + (2400 * max(s, .7) + 9 * old) * dt       # gets going within a few steps, never from a standstill to full speed
                if sp > gain and not self.rail:
                    nvx, nvy = nvx * gain / sp, nvy * gain / sp
                kick = math.hypot(nvx - ovx, nvy - ovy)
                push = min(PUSH, (3500 + 25 * old) * max(s, .7)) * dt        # a slow cat also changes its mind gently
                if kick > push:
                    nvx, nvy = ovx + (nvx - ovx) * push / kick, ovy + (nvy - ovy) * push / kick
                if nvx != self.px.v or nvy != self.py.v:
                    self.px.v, self.py.v = nvx, nvy
                    self.px.x, self.py.x = ox + nvx * dt, oy + nvy * dt
            self.x, self.y = self.px.x, self.py.x
        if carrying:                             # once gripped, the paws are locked to the cursor
            w = ease(self.hold_t / .2)
            self.px.x, self.py.x = lerp(self.x, tx, w), lerp(self.y, ty, w)
            self.px.v, self.py.v = lerp(self.px.v, ux, w), lerp(self.py.v, uy, w)
            self.x, self.y = self.px.x, self.py.x
        vx, vy = self.px.v, self.py.v
        ax = (vx - ovx) / dt

        gait = math.hypot(vx, 1.7 * vy) / max(s, .1)       # depth is foreshortened: moving up or down is a longer walk than it looks
        moving = gait > (14 if self.mode in ("walk", "run") else 30)
        if moving and self.mode == "nap" and self.action not in ("startle", "wake"):
            self.act("wake")                     # gets up and walks; only a click makes it jump
        self.idle = 0.0 if (moving or buttons) else self.idle + dt
        if moved > 0 and self.mode == "sit" and not self.action:
            self.idle = min(self.idle, 1.5)      # no sleeping while the toy is moving
        if self.action:
            self.at += dt
            if self.action in ("swipe", "pat") and buttons:              # button held down: the paw stays on the cursor
                self.at = min(self.at, .58 * ACTIONS[self.action])
            if self.at >= (self.touch + .14 if self.action == "pounce" else ACTIONS[self.action]):
                done, self.action = self.action, None
                if done == "yawn":
                    self.mode, self.idle = "nap", self.nap_after + 1
                elif done in ("hop", "startle", "land"):
                    self.sq_v -= 1.6
        self._tumble(carrying, cx, cy, dt)
        self._choose(carrying, moving, gait, dt)
        self._heading(dt, vx, vy, gait, moving, carrying, cx, cy)
        self._pose(dt, gait, ax / max(s, .1), vx / max(s, .1))
        self._tail(dt, vx / max(s, .1), vy / max(s, .1))
        self._fx(dt, gait, vx)

    def _tumble(self, carrying, cx, cy, dt):
        """A roll covers ground like a rolling ball: one turn moves it once around the ball (angle times radius)."""
        s, want = self.scale, (0.0, 0.0)
        if self.action == "roll" and not self.home:
            c, k = math.cos(self.yaw_c.x), math.sin(self.yaw_c.x) * TILT
            if self.at < TIP:                    # one turn of the ball: rolls without sliding
                self.tour = TAU * BALL
            if self.at < TIP and self.area:      # but never off the screen (near an edge it rolls a little on the spot)
                left, top, right, bottom = self.area
                room = ((right - self.x) if c > 0 else (self.x - left)) / s - 34
                self.tour = min(self.tour, max(0.0, room) / max(abs(c), .2))
                room = ((bottom - self.y) if k > 0 else (self.y - top)) / s - (8 if k > 0 else 60)
                self.tour = min(self.tour, max(0.0, room) / max(abs(k), .05))
            a, b = (self.at - dt - ROLL_AT) / ROLL_FOR, (self.at - ROLL_AT) / ROLL_FOR
            v = self.tour * (coast(b) - coast(a)) / dt * s
            want = v * c, v * k
        soft = 1.0 if self.action == "roll" else 1 - math.exp(-11 * dt)       # broken off, it slides to a halt
        self.glide = lerp(self.glide[0], want[0], soft), lerp(self.glide[1], want[1], soft)
        if carrying:
            self.glide = 0.0, 0.0
        elif abs(self.glide[0]) + abs(self.glide[1]) > .01:
            self.carry_along(self.glide[0] * dt, self.glide[1] * dt)

    def _ball(self, turned):
        """How far the rolled-up body has to rise so that its lowest point just touches the ground. turned: like self.flip."""
        p, c, k, total = self.p, math.cos(turned), math.sin(turned), 0.0
        for x, y, r in ((p["rx"], p["ry"], p["rr"]), ((p["rx"] + p["cx"]) / 2, p["my"], p["mr"]), (p["cx"], p["cy"], p["cr"]),
                        (p["hx"], p["hy"], 13.0), (p["f1x"], p["f1y"] + 3.7, 3.9), (p["b1x"], p["b1y"] + 3.7, 3.9)):
            total += math.exp((r - self.pivot - x * k - (y - self.pivot) * c) * .8)
        return max(0.0, math.log(total) / .8 - .9)

    def _plant(self, carrying, cx, cy, speed, gap, dt):
        """Like a real cat: no walking to a cursor it can reach. Gets up when it moves away or ends up underneath."""
        gx, gy = (cx - self.x) / self.scale, (cy - self.y) / self.scale
        far = math.hypot(gx, gy / .6)
        if self.action in ROOTED and not carrying and not self.rail:      # stops first, then does it right there
            if self.at == 0:
                self.far_off = far > STAY * gap
            if self.action not in LEAVES or far < (STAY + 25) * gap or self.far_off:
                if not self.planted:
                    self.rest()
                return
            self.action = None
        if not self.planted:
            return
        r = math.hypot(gx, gy / .5)
        self.under = self.under + dt if r < 6 and speed < 90 * self.scale else 0.0
        reach = PAW if self.action in ("swipe", "poke") else STAY
        if carrying or far > reach * gap or self.under > .2:
            self.planted = self.turning = False                  # simply gets up and goes; a burst turns it into a pounce

    @property
    def touch(self):
        """Moment the paws touch the ground in a pounce."""
        return COIL + lerp(.25, .36, self.leap)

    def _leap(self, size):
        """Coils and pounces, at most every second and a half."""
        if self.gentle or self.mode == "nap" or self.t - self.leapt < 1.5:
            return
        if self.action == "pounce" and self.at < self.touch:
            if self.at < COIL:
                self.leap = max(self.leap, size)
        elif self.action in (None, "poke", "meow", "yawn", "stretch", "pounce"):
            self.act("pounce")
            self.leap, self.leapt = size, self.t
            if not self.planted:
                k = grip(math.hypot(self.px.v, self.py.v))
                self.anchor = (self.x + self.px.v / k, self.y + self.py.v / k)

    def _shake(self, mx, dt):
        """Shaken hard it gets dizzy; wiggled gently it is delighted."""
        v = mx / dt
        d = 1 if v > 90 else -1 if v < -90 else 0
        if d and d != self.last_dir:
            if self.last_dir and abs(self.leg) > 10:
                self.flips.append([self.t, abs(self.leg) / max(self.t - self.leg_t, dt)])      # mean speed of that stroke
            self.leg, self.leg_t, self.last_dir = 0.0, self.t - dt, d
        self.leg += mx
        self.flips = [f for f in self.flips if self.t - f[0] < 1.5]
        hard = [f for f in self.flips if self.t - f[0] < 1.0 and f[1] > 700]
        if self.action == "dizzy" or self.home or self.mode == "carry":
            return
        if len(hard) >= 6:
            self.flips = []
            self.act("dizzy")
        elif len(self.flips) >= 5 and not hard and self.planted and self.mode != "nap" and self.action in (None, "poke") and self.t - self.purred > 5:
            self.flips, self.purred = [], self.t
            self.act("purr")

    def _choose(self, carrying, moving, gait, dt):
        was = self.mode
        self._settle(carrying, moving, gait, dt)
        steps = ("stand", "walk", "run")
        if self.mode != was:                     # no dithering between two gaits
            if self.mode in steps and was in steps and self.t - self.since < .16:
                self.mode = was
            else:
                self.since = self.t

    def _settle(self, carrying, moving, gait, dt):
        if carrying:
            self.mode, self.action = "carry", None
        elif self.action == "dizzy":
            self.mode = "dizzy"
        elif moving and not (self.home and self.home.behind and not self.home.door):       # indoors it is already settling down
            hi = 320 if self.mode == "run" else 440
            self.mode = "run" if gait > hi else "walk"
            self.groom_left = 0.0
        elif self.waiting and self.planted and not self.action:
            self.mode, self.idle = "wait", min(self.idle, 1.0)
        elif self.eat_to > 0 and self.planted and not self.action:
            self.mode = "eat"
        elif self.mode == "nap" and self.idle > 0 and not self.action:
            pass
        elif self.idle >= self.nap_after and not self.action:
            self.act("yawn")
            self.idle, self.mode = self.nap_after, "sit"
        elif self.idle > .55:
            self.groom_left -= dt
            self.next_fidget -= dt
            if self.next_fidget <= 0 and not self.action:
                self._fidget()
            self.mode = "groom" if self.groom_left > 0 else "sit"
        elif self.mode != "sit" or not self.action:
            self.mode = "stand"

    def _fidget(self):
        """Never changes heading while waiting: either grooms or pokes the cursor in front with a paw."""
        self.next_fidget = self.rng.uniform(5, 10)
        if self.rng.random() < .6:
            self.groom_left = 2.8
            self._near_paw()
        else:
            keep = self.idle
            self.act("poke")
            self.idle = keep

    # -- heading: head first, then chest, hips last ---------------------------
    def _aim(self, a):
        d = wrap(a - self.head_to)
        if abs(d) > 2.2 and math.sin(self.head_to) > -.3 and math.sin(self.head_to + d / 2) < 0:
            d -= math.copysign(TAU, d)           # big turns pass in front of the viewer
        self.head_to += d
        if abs(self.head_to - self.yaw_c.x) > 4:  # changed its mind several times mid-turn: never winds itself up
            self.head_to -= math.copysign(TAU, self.head_to - self.yaw_c.x)

    def _heading(self, dt, vx, vy, gait, moving, carrying, cx, cy):
        s = max(self.scale, .1)
        gx, gy = (cx - self.x) / s, (cy - self.y) / s
        rest = REAR if self.away else FRONT if self.toward else REST
        rest = rest if self.facing > 0 else PI - rest
        far = math.hypot(gx, gy)
        if self.lock is not None:
            self._aim(self.lock)
        elif carrying:
            self._aim(1.22 if self.facing > 0 else PI - 1.22)
        elif self.action == "dizzy" or self.action == "pounce" and COIL <= self.at < self.touch:
            pass                                 # lies there, or is in the air
        elif self.action == "land":
            self._aim(rest)
        elif self.action == "roll":              # toward the cursor, but sideways enough for the roll to be seen
            if self.at < TIP and not self.home:
                to = math.asin(clamp(gy / max(math.hypot(gx * TILT, gy), .01), -.45, .6))
                if abs(gx) > 6:
                    self.facing = 1 if gx > 0 else -1
                self._aim(to if self.facing > 0 else PI - to)
        elif self.planted:
            # the head covers small differences; bigger ones turn the body in place with small steps
            want = math.atan2((self.slow_y.x - self.y) / s / TILT, (self.slow_x.x - self.x) / s)
            want += .5 * math.cos(want) * ramp(-.8, -.2, math.sin(want))         # three quarters rather than a flat profile
            d = abs(wrap(want - self.head_to))
            if self.mode not in ("nap", "groom") or d > 1.2:
                if d > .55:
                    self.turning = True
                    self.groom_left = 0.0
                    if abs(wrap(want - self.yaw_c.x)) > 1.5:
                        self.idle = 0.0          # a big turn needs standing up
                elif d < .05 and math.hypot(self.slow_x.v, self.slow_y.v) < 15 * s:
                    self.turning = False
                if self.turning and self.mode != "nap":
                    self._aim(want)
            c = math.cos(self.head_to)
            if abs(c) > .25 and (c > 0) != (self.facing > 0):
                self.facing, self.turned = -self.facing, self.t
            up = math.sin(self.head_to)
            self.away = up < (-.2 if self.away else -.4)
            self.toward = up > (.87 if self.toward else .95)
        else:
            # run toward a distant cursor, settle beside it when close
            chase = ramp(38, 95, far)
            to = math.atan2(gy / .7, gx)
            to += .16 * math.cos(to)             # show a bit of the face even in full profile
            self._aim(rest + wrap(to - rest) * chase)
        # the head looks at the cursor on the ground
        yaw = self.yaw_c.x
        gz = gy / lerp(TILT, .7, ramp(35, 110, far))
        hx, hz = gx - 15 * math.cos(yaw), gz - 15 * math.sin(yaw)
        dist = math.hypot(hx, hz)
        self.toy = (gx * math.cos(yaw) + gz * math.sin(yaw), -gx * math.sin(yaw) + gz * math.cos(yaw))
        self.fwd.to(clamp(self.toy[0], 10, 50), 26, dt)
        self.lat.to(clamp(self.toy[1], -16, 16), 26, dt)
        look, nod = 0.0, 0.0
        if self.lock is None and self.mode in ("sit", "stand", "walk", "run") and self.action not in ("hop", "roll", "land", "purr"):
            to = math.atan2(hz, hx)
            up = math.sin(to)                    # beside it, the face stays in three quarters instead of a bare profile
            to += .42 * wrap(PI / 2 - to) * ramp(-.5, .2, up) + .3 * math.cos(to) * ramp(-.75, -.1, up) * (1 - ramp(.2, .8, up))
            look = wrap(to - self.yaw_h.x)
            if abs(look) > 2.3 and look * self.gaze.x < 0:       # right behind it: keeps looking over the same shoulder
                look = -look
            look = clamp(look, -1.15, 1.15) * ramp(1, 9, dist)
            nod = -clamp(.42 * math.atan2(34, dist), .06, .3)
        elif self.lock is None and self.mode == "dizzy":
            look = clamp(wrap(PI / 2 - yaw), -.8, .8)
        self.look_y.to(nod, 16, dt)
        self.gaze.to(look, 18, dt)
        self.yaw_h.to(self.head_to, 18.0, dt)
        slow = self.planted and self.lock is None     # turning in place: head first, then chest, hips last
        self.yaw_c.to(self.head_to, 10.0 if slow else 13.0, dt)
        self.yaw_r.to(lerp(self.head_to, self.yaw_c.x, .35), 8.0 if slow else 10.5, dt)

    def _pose(self, dt, gait, ax, vx):
        t, m, a = self.t, self.mode, self.action
        target = dict(POSES.get(m, BASE))
        rate = {"nap": 4.6, "groom": 9.0, "sit": 9.5, "wait": 9.5, "carry": 15.0, "dizzy": 9.0, "eat": 8.0}.get(m, 15.0)
        add = dict.fromkeys(("rx", "ry", "cx", "cy", "my", "hx", "hy", "hp", "hr", "mr", "eye", "mouth"), 0.0)
        paws = {k: [0.0, 0.0] for k in ("f1", "f2", "b1", "b2")}
        q = clamp(self.at / ACTIONS[a]) if a else 0
        env = math.sin(PI * q) if a else 0
        self.lift = self.barrel = self.flip = self.curl = 0.0
        self.spin_h = self.spin_c = self.spin_r = 0.0

        # gait: feet don't slide, the phase follows distance travelled
        turn = self.turn.to(abs(self.yaw_c.v), 20, dt)
        ground = m in ("walk", "run", "stand") and a not in ("roll", "hop", "startle", "stretch", "yawn", "land") and not (a == "pounce" and self.at < self.touch)
        wk = self.walk.to(max(ramp(10, 80, gait), ramp(1.2, 4, turn) * .8) if ground else 0, 20, dt)
        rn = self.run.to(ramp(280, 620, gait) if ground else 0, 15, dt)
        stride, duty = lerp(7.5, 16, rn), lerp(.62, .42, rn)
        back = -1 if vx * math.cos(self.yaw_c.x) < -20 and gait < 200 else 1     # small steps backward
        self.phase += self.pacing.to(back, 14, dt) * min((gait + turn * 7) * duty / (2 * stride), lerp(3.4, 5.4, rn)) * dt
        depth = self.depth.to(math.sin(self.yaw_c.x) ** 2, 8, dt)         # 1 when seen from the front or from behind
        for i, k in enumerate(paws):
            u = (self.phase + lerp(WALK_OFF[i], lerp(RUN_OFF[i], TROT_OFF[i], depth), rn)) % 1
            if u < duty:
                fx, fy = 1 - 2 * u / duty, 0.0
            else:
                h = (u - duty) / (1 - duty)
                fx, fy = -1 + 2 * ease(h), math.sin(PI * h) ** 1.3
            paws[k][0] += fx * stride * wk
            paws[k][1] += fy * lerp(5.5, 10, rn) * lerp(1, 1.55 if k[0] == "f" else 1.2, depth) * wk
        if m == "sit" and turn > .5:
            sh = ramp(.5, 2.5, turn)
            self.phase += min(turn * .55, 2.4) * dt
            for i, k in enumerate(("f1", "f2")):
                u = math.sin(TAU * (self.phase + i * .5))
                paws[k][1] += 4.2 * sh * max(0, u)
                paws[k][0] += 1.6 * sh * math.cos(TAU * (self.phase + i * .5))
        w1, w2 = math.sin(TAU * self.phase), math.sin(TAU * (self.phase + .5))
        walk_bob = math.sin(2 * TAU * self.phase + .6)
        add["ry"] += wk * lerp(walk_bob * .9, w1 * 3.4 + 1, rn)
        add["cy"] += wk * lerp(-walk_bob * .9, w2 * 3.4 + 1, rn)
        add["my"] += wk * rn * 1.5
        add["cx"] += wk * rn * (2 + 3 * w1)
        add["rx"] -= wk * rn * (2 + 3 * w1)
        add["hx"] += wk * rn * (6 + 2 * w1)
        add["hy"] += wk * lerp(-walk_bob * .7, w2 * 1.8 - 5, rn)
        add["hp"] += wk * rn * -.08 * w2
        sway = wk * depth * lerp(1, .7, rn) * math.sin(TAU * (self.phase + .1))    # seen head-on, a walk is a waddle
        self.spin_c, self.spin_r = .1 * sway, -.17 * sway
        add["hr"] += .07 * sway
        add["hy"] += depth * wk * .9 * walk_bob
        add["my"] += depth * wk * .8 * walk_bob
        if m == "run":
            target.update(tp=.02, tcp=.13, ear=-.5)

        # breathing
        if m in ("stand", "sit", "groom", "dizzy", "nap", "wait"):
            slow = m == "nap"
            b = math.sin(t * (1.5 if slow else 2.3))
            add["mr"] += b * (.85 if slow else .35)
            add["cy"] += b * (.5 if slow else .3)
            add["hy"] += math.sin(t * (1.5 if slow else 2.3) - .5) * (.55 if slow else .45)
        if m == "groom":
            lick = math.sin(t * 9.5)
            k, sg = self.paw, 1 if self.paw == "f1" else -1
            target[k + "x"], target[k + "y"], target[k + "z"] = 20, 28 + lick * 2.2, 5.5 * sg
            add["hp"] += lick * .13
            target["mouth"] = .3 + .15 * lick
        elif m == "eat":
            chew = math.sin(t * 11)
            add["hp"] += .05 * chew + .04 * math.sin(t * 2.3)
            add["hy"] += .9 * chew
            add["hx"] += .8 * math.sin(t * 1.7)
            target["mouth"] = .4 + .35 * chew
        elif m == "dizzy":
            add["hx"] += math.cos(t * 6.5) * 3
            add["hr"] += math.sin(t * 6.5) * .3
            sway = math.sin(t * 6.5) * .28
            self.spin_h, self.spin_c = sway * 1.6, sway
        elif m == "carry":
            # hind legs search the air for a foothold; the harder the swing, the more they flail
            wild = clamp(abs(self.swing_v) / 5)
            self.kick += dt * lerp(4.2, 11, wild)      # accumulated, so a change of pace never makes the legs jump
            for i, k in enumerate(("b1", "b2")):
                a1 = self.kick + i * PI
                paws[k][0] += math.sin(a1) * lerp(2.4, 8, wild)
                paws[k][1] += max(0, math.cos(a1)) * lerp(2, 7, wild)
            tug = math.sin(t * 2.1)              # pulls itself up a little, then relaxes
            for k, v in (("ry", 1.7), ("my", 1.5), ("cy", 1.2), ("hy", .9)):
                add[k] += tug * v
            add["hr"] += clamp(self.swing_v * -.05, -.25, .25)
            add["mouth"] += .55 * wild
            target["ear"] = lerp(-.15, -.9, wild)
            target["wide"] = lerp(.45, 1, wild)
        # one paw slips, flails, grips again
        self.slip_t += dt
        if m == "carry" and self.hold_t > self.next_slip:
            self.next_slip = self.hold_t + self.rng.uniform(2.6, 5)
            self.slip_paw = "f1" if self.slip_paw == "f2" else "f2"
            self.slip_t = 0.0
            self.swing_v += 1.5 if self.slip_paw == "f1" else -1.5
        sq_ = self.slip_t / .95
        slip = ease(sq_ / .2) * (1 - ease((sq_ - .62) / .38)) if sq_ < 1 else 0.0
        if slip:
            k = self.slip_paw
            paws[k][0] += slip * (3 + 3 * math.sin(t * 17))
            paws[k][1] -= slip * (27 + 5 * math.cos(t * 17))
            add["cy"] -= 3 * slip
            add["hy"] -= 3.5 * slip
            add["ry"] -= 3.5 * slip
            add["hr"] += .22 * slip * (1 if k == "f1" else -1)
            target["wide"] = 1
        hold = self.hold.to(1.0 if m == "carry" else 0.0, 16, dt)
        for k in self.grip:
            self.grip[k] = hold * (1 - (slip if k == self.slip_paw else 0))

        pivot, reachz = 18.0, 0.0
        if a in ("swipe", "poke"):
            # the paw lifts and comes down right on the cursor
            k, soft = self.paw, a == "poke"
            fwd, lat = clamp(self.fwd.x, 17, 42) - 2.8, clamp(self.lat.x, -11, 11)
            own = 1 if k == "f1" else -1         # comes down on its own side and takes the shoulder along
            lat += own * (2 if soft else lerp(6, 13, self.depth.x))
            up = ease(q / .34) * (1 - ease((q - .34) / .2))
            on = ease(q / .3) * (1 - ease((q - .68) / .32))
            high = 17 if soft else 34
            paws[k][0] += (lerp(fwd, fwd - 6, up) - self.s[k + "x"].x) * on
            paws[k][1] += high * up
            reachz = (lat - self.s[k + "z"].x) * on
            if not soft:
                self.spin_c, self.spin_h = self.spin_c - .2 * own * on, self.spin_h - .1 * own * on
                add["hr"] += own * (.13 * hit_(q) - .1 * up)
            hit = hit_(q)
            add["cx"] += 4.5 * hit - 1.5 * up
            add["cy"] += (0 if soft else 3 * up) - 3.5 * hit
            add["hx"] += 3 * hit - 2 * up
            add["hy"] += (0 if soft else 3 * up) - 3 * hit
            target["wide"], rate = .5, max(rate, 14)
        elif a == "pat":                         # rears up a little, then both paws come down
            up = ease(q / .34) * (1 - ease((q - .34) / .2))
            on = ease(q / .3) * (1 - ease((q - .68) / .32))
            hit = hit_(q)
            fwd = clamp(self.fwd.x, 17, 38) - 2.8
            for k in ("f1", "f2"):
                paws[k][0] += (lerp(fwd, fwd - 6, up) - self.s[k + "x"].x) * on
                paws[k][1] += 36 * up
            add["cx"] += 5 * hit - 3 * up
            add["cy"] += 7 * up - 4.5 * hit
            add["hx"] += 3 * hit - 3 * up
            add["hy"] += 7 * up - 4 * hit
            target["wide"], rate = .7, max(rate, 14)
        elif a == "dizzy":                       # whirls around, then flops onto its belly with all paws spread
            whirl, down = ease(self.at / 1.2), ease((self.at - 1.1) / .3) * (1 - ease((self.at - 3.05) / .4))
            self.spin_h = self.spin_c = self.spin_r = 2 * TAU * whirl
            if self.at < 3.1:
                target, rate = dict(POSES["flop" if self.at > 1.1 else "stand"]), 13.0
            target.update(eye=1, happy=0, wide=.6, ear=-.5)
            if self.at - dt < 1.32 <= self.at:   # belly meets floor
                self.sq_v -= 2.4
                for f in (-1, 1):
                    self.emit("dust", 16 * f, -2, 30 * f, -8, .45, 4)
            self.phase += dt * 3 * (1 - whirl)
            add["hr"] += .16 * down * math.sin(t * 5)
            add["hy"] += .8 * down * math.sin(t * 5 + 1)
            for i, k in enumerate(paws):
                paws[k][1] += 4 * (1 - whirl) * max(0, math.sin(TAU * (self.phase + WALK_OFF[i])))
        elif a == "roll":
            # curls up into a ball while it starts to turn, rolls over once around the middle of the ball, unfolds
            # onto its feet; the paws leave the ground last and are back on it first
            end = ROLL_AT + ROLL_FOR
            curl = ease(self.at / CURL_IN) * (1 - ease((self.at - end + .14) / CURL_OUT))
            tuck = ease((self.at - .06) / (CURL_IN - .02)) * (1 - ease((self.at - end + .18) / (CURL_OUT - .04)))
            ball = POSES["roll"]
            for k, v in ball.items():
                target[k] = lerp(target[k], v, tuck if k in LIMBS else curl)
            rate, self.curl = lerp(rate, 24.0, curl), curl     # back at its own pace by the end: no change of pace
            self.flip, pivot = -TAU * coast((self.at - ROLL_AT) / ROLL_FOR), BALL
            if self.at - dt < end - .02 <= self.at:       # back on its feet
                self.sq_v -= 1.5
                for f in (-1, 1):
                    self.emit("dust", 12 * f, -2, 22 * f, -7, .4, 3)
        elif a == "hop":
            air = clamp((q - .16) / .7)
            self.lift = 44 * 4 * air * (1 - air)
            self.flip = TAU * ease(air)
            pivot = 24
            crouch = math.sin(PI * clamp(q / .2)) + .8 * math.sin(PI * clamp((q - .84) / .16))
            for k in ("ry", "cy", "my", "hy"):
                add[k] -= 5 * crouch
            tuck = math.sin(PI * air)
            for k in paws:
                paws[k][1] += 8 * tuck
            target.update(happy=1, eye=0)
        elif a == "startle":
            target, rate = dict(POSES["startle"]), 12.0
            self.lift = 20 * env
        elif a == "land":                        # on release, hops up and lands next to the cursor
            target, rate = dict(POSES["stand"]), 14.0
            air = clamp(q / .78)
            self.lift = 15 * 4 * air * (1 - air) * ease(q / .15)
            tuck = math.sin(PI * air)
            for k in paws:
                paws[k][1] += 6 * tuck
            add["hp"] += .12 * tuck
            crouch = math.sin(PI * clamp((q - .74) / .26))
            for k in ("ry", "cy", "my", "hy"):
                add[k] -= 3.5 * crouch
        elif a == "pounce":                      # coils, flies stretched out, lands on the front paws
            if self.at < self.touch + .02:
                target = dict(POSES["stand"])
            rate = 14.0
            far, fly = self.leap, self.touch - COIL
            air = clamp((self.at - COIL) / fly)
            self.lift = lerp(10, 23, far) * 4 * air * (1 - air)
            coil = ease(self.at / COIL) * (1 - ease((self.at - COIL) / .09))
            reach = ease(air / .4) * (1 - ease((air - .5) / .4))
            down = ease((air - .5) / .4) * (1 - ease((self.at - self.touch) / .12))
            give = math.sin(PI * clamp((self.at - self.touch + .04) / .17))
            big = lerp(.45, 1, far)
            add["cy"] += (7 * reach - 4 * down) * big - 5 * coil - 3.5 * give
            add["ry"] += (-3 * reach + 5 * down) * big - 1.5 * coil - 2 * give
            add["my"] += 1.5 * reach * big - 3 * coil - 3 * give
            add["hx"] += 5 * reach * big + 2 * coil
            add["hy"] += (6 * reach - 4 * down) * big - 7 * coil - 4 * give
            add["hp"] += (.12 * reach - .1 * down) * big
            for k in ("f1", "f2"):
                paws[k][0] += (15 * reach + 8 * down) * big
                paws[k][1] += (11 * reach + 1.5 * down) * big
            for k in ("b1", "b2"):
                paws[k][0] += (-12 * reach + 7 * down) * big
                paws[k][1] += (1 * reach + 8 * down) * big
            target.update(wide=.8, eye=1, happy=0, ear=lerp(-.45, .1, down), tp=.35, tcp=.1)
            if self.at - dt < COIL <= self.at:   # takeoff
                self.sq_v += 1.9 * big
            if self.at - dt < self.touch <= self.at:
                self.sq_v -= 2.2 * big
                for f in (-1, 1):
                    self.emit("dust", 13 * f, -2, 26 * f, -9, .42, lerp(2.5, 4.5, far))
        elif a in ("yawn", "stretch"):
            target = dict(POSES["stretch"] if q < .62 or a == "stretch" else POSES["sit"])
            target.update(eye=0, happy=1)
            rate = 6.5
            add["mouth"] += math.sin(PI * clamp((q - .15) / .6))
            add["rx"] -= 2 * env
        elif a == "meow":
            add["mouth"] += env
            add["hp"] += .3 * env
            add["hy"] += 1.5 * env
        elif a in ("spin", "purr"):
            target = dict(POSES["stand"])
            if a == "purr":                      # one slow, delighted turn
                target.update(happy=1, eye=0, tp=1.0, tcp=.12)
            self.spin_h = TAU * ease(q * 1.12)
            self.spin_c = TAU * ease(q * 1.05 - .02)
            self.spin_r = TAU * ease(q * 1.04 - .04)
            self.phase += dt * 2.4 * env
            for i, k in enumerate(paws):
                paws[k][1] += 5 * env * max(0, math.sin(TAU * (self.phase + WALK_OFF[i])))
        self.pivot = pivot

        # lean forward/back with acceleration
        ln = self.lean.to(clamp(ax * math.cos(self.yaw_c.x) * .0011, -3.5, 3.5), 9, dt)
        add["cy"] += ln
        add["ry"] -= ln
        add["hx"] -= ln * .6
        nod = clamp(-self.look_y.x / .3) * (1 - self.curl)       # rolled up, the head stays tucked in
        add["hp"] += self.look_y.x * (1 - self.curl)
        add["hx"] += 3.5 * nod                   # stretches the neck when looking down
        add["hy"] -= (5.5 if m == "sit" else 3.5) * nod

        p = self.p
        for k, v in target.items():
            w = rate * (1.5 if k[0] == "h" and k != "happy" else .8 if k in ("rr", "mr", "cr", "my") else 1)
            if k in ("eye", "happy", "wide", "ear"):
                w = max(w, 12)
            p[k] = self.s[k].to(v, w, dt) + add.get(k, 0)
        for k, (dx, dy) in paws.items():
            slide = math.hypot(self.s[k + "x"].v, self.s[k + "z"].v)      # lift the feet while the pose changes
            p[k + "x"] += dx
            p[k + "y"] = max(p[k + "y"] + dy + min(4.5, slide * .06), 0)
        p[self.paw + "z"] += reachz
        p[self.slip_paw + "z"] += slip * 14 * (1 if self.slip_paw == "f1" else -1)   # keep it from crossing the face
        p["mouth"] = clamp(p["mouth"])
        love = self.pet.to(self.pet_to, 7, dt)
        self.stroked.to(self.pet_side, 9, dt)
        if love > .004:                          # pushes its head into the hand, eyes shut
            lean = love * self.stroked.x
            p["happy"], p["ear"] = max(p["happy"], love), p["ear"] - .35 * love
            p["hy"] += 1.6 * love + .8 * love * math.sin(t * 3.1)
            p["hr"] += .26 * lean * math.sin(self.yaw_c.x)
            p["hp"] += .16 * love
            p["hx"] += 1.8 * lean * math.cos(self.yaw_c.x)
        low = self.duck.to(self.duck_to, 11, dt)
        h = self.home
        line = self.thread.to(1.0 if h and (h.door == "out" or h.door and h.depth < 7) else 0.0, 11, dt)
        up = self.aloft.to(1.0 if h and h.behind and (h.door == "in" and h.depth >= 7 or self.action == "yawn" and self.mode != "nap") else 0.0, 11, dt)
        if low > .004:
            p["hy"] -= low * max(0.0, p["hy"] - 22)
            p["hx"] += 2 * low
            for k in ("cy", "ry", "my"):
                p[k] -= 2.5 * low * clamp((p[k] - 12) / 8)
            p["ear"] -= .7 * low
            p["tw"], p["tcw"] = lerp(p["tw"], 4.0, low), lerp(p["tcw"], .62, low)     # indoors the tail is wrapped close around the body
            p["tp"] -= low * max(0.0, p["tp"] - .2)          # and low
            p["tcp"] -= low * max(0.0, p["tcp"] - .1)
        if line > .004:                          # through the doorway the tail trails straight behind
            p["tw"], p["tcw"] = lerp(p["tw"], PI, line), lerp(p["tcw"], 0.0, line)
            p["tp"], p["tcp"] = lerp(p["tp"], -.15, line), lerp(p["tcp"], .06, line)
        if up > .004:                            # and indoors it goes up while the cat turns around, clear of the walls
            p["tw"], p["tcw"] = lerp(p["tw"], PI, up), lerp(p["tcw"], 0.0, up)
            p["tp"], p["tcp"] = lerp(p["tp"], 0.9, up), lerp(p["tcp"], 0.6, up)
        c = math.cos(self.yaw_c.x)
        if abs(c) > .15:
            self.mirror = 1 if c > 0 else -1
        mr = self.mir.to(self.mirror, 6, dt)
        self.tail_side.to(-self.mirror if self.away else self.mirror, 7, dt)
        p["hz"] *= mr
        p["hw"] *= mr
        p["hr"] *= mr if m in ("nap", "groom") else 1

        if a == "roll":                          # rolls on the ground, neither above nor below it
            w = 1 - ease((self.at - ROLL_AT - ROLL_FOR + .05) / .2)
            self.lift = w * self._ball(self.flip) if w > 0 else 0.0
        self._bridge(dt)
        self.dizzy.to(1.0 if m == "dizzy" else 0.0, 14, dt)
        self.wait.to(1.0 if m == "wait" else 0.0, 14, dt)
        # blinking
        self.blink_t += dt
        self.next_blink -= dt
        if self.next_blink <= 0:
            self.blink_t = 0.0
            self.next_blink = self.rng.uniform(1.8, 5) if self.rng.random() > .2 else .36
        p["eye"] = clamp(p["eye"]) * (1 - ease(self.blink_t / .1) * (1 - ease((self.blink_t - .11) / .17))) * (1 - love)

        # squash-stretch and pendulum
        n = 3
        for _ in range(n):
            h = dt / n
            self.sq_v += (-self.sq * 260 - self.sq_v * 15) * h
            self.sq += self.sq_v * h
            if m == "carry":
                # hanging pendulum: when the pivot accelerates the body lags, the waist lags even more
                drag = clamp(-vx * .0007, -.8, .8)
                self.swing_v += (-52 * math.sin(self.swing - drag) - 2.6 * self.swing_v - clamp(ax, -9000, 9000) * .0062) * h
                want = clamp(-self.swing_v * .13, -.75, .75)
                self.bend_v += ((want - self.bend) * 95 - self.bend_v * 9) * h
            else:
                self.swing_v += (-self.swing * 150 - self.swing_v * 20) * h
                self.bend_v += (-self.bend * 150 - self.bend_v * 20) * h
            self.swing_v = clamp(self.swing_v, -9, 9)
            self.swing = clamp(self.swing + self.swing_v * h, -1.35, 1.35)
            self.bend += self.bend_v * h
        self.sq = clamp(self.sq, -.2, .2)

    def _bridge(self, dt):
        """Whenever the plan changes abruptly, goes on from the shown value at the shown speed and eases over to the plan."""
        p, angles, around, twisted = self.p, ANGLES, 0.0, False
        now = {k: v for k, v in p.items() if k not in ("eye", "bell")}
        now["lift"], now["pivot"], now["curl"] = self.lift, self.pivot, self.curl
        now.update((k, getattr(self, k)) for k in angles)
        sig = ("walk" if self.mode == "run" else self.mode, self.serial,     # one gait, it only gets faster
               self.action is None, self.paw, self.slip_paw)
        event, fresh = self.sig is not None and sig != self.sig, self.fresh
        self.sig, self.fresh = sig, event
        step = max(dt * 60, .15)
        for k, v in now.items():
            was = self.raw.get(k, v)
            d = v - was
            if k in angles:
                d = wrap(d)
            speed = d / dt
            before = self.raw_v.get(k, speed)
            loose = 9.0 if k in LIMBS else .3 if k in angles or k in ROUND else 3.0
            broke = event or not fresh and abs(d - before * dt) > loose * step          # the second is a safety net for whatever has no name
            if self.raw and (broke or fresh and k in self.res):
                gap = self.out[k] + clamp(self.out_v.get(k, 0.0), -600, 600) * dt - v
                if k in SPINS:                   # head, chest and hips unwind the same way round
                    if not twisted:
                        around, twisted = wrap(gap) - gap, True
                    gap += around
                elif k in angles:
                    gap = wrap(gap)
                r = self.res.setdefault(k, Spring())
                if broke:                        # one frame later the speed of the new plan is known too
                    r.x, r.v = gap, 0.0
                    speed = 0.0 if event else before
                else:
                    r.x, r.v = gap, clamp(self.out_v.get(k, 0.0), -600, 600) - speed
            self.raw[k], self.raw_v[k] = v, speed
        for k in list(self.res):
            r = self.res[k]
            now[k] += r.x
            if not event:
                r.to(0, 13, dt)
                if k in LIMBS and r.v * r.x > 0:     # one change on top of another must not fling a leg away
                    r.v *= math.exp(-20 * dt)
            if abs(r.x) < 1e-3 and abs(r.v) < 1e-2:
                del self.res[k]
        for k in ("f1", "f2", "b1", "b2"):       # legs only get so long, whatever comes together
            hx, hy = (now["cx"] + 1, now["cy"] - 4) if k[0] == "f" else (now["rx"] + 1, now["ry"] - 3)
            hz = (5.2 if k[0] == "f" else 6.0) * (1 if k[1] == "1" else -1)
            dx, dy, dz = now[k + "x"] - hx, now[k + "y"] + 3.7 - hy, now[k + "z"] - hz
            far, free = math.sqrt(dx * dx + dy * dy + dz * dz), 42.0 if k[0] == "f" else 24.0
            if far > free:
                f = (free + 6 * (1 - math.exp((free - far) / 6))) / far
                now[k + "x"], now[k + "y"], now[k + "z"] = hx + dx * f, hy + dy * f - 3.7, hz + dz * f
        for k, v in now.items():
            d = v - self.out.get(k, v)
            self.out_v[k] = (wrap(d) if k in angles else d) / dt
            if k in angles or k in ("lift", "pivot", "curl"):
                setattr(self, k, max(v, 0.0) if k == "lift" else clamp(v) if k == "curl" else v)     # landing must not sink into the ground
            else:
                p[k] = max(v, 0.0) if k in FEET else v
        self.out = now

    # -- tail: each segment follows the previous one with a lag ----------------
    def _tail(self, dt, vx, vy):
        p, t = self.p, self.t
        sway = {"nap": .05, "run": .25, "walk": .3, "carry": .4}.get(self.mode, .36) * (1 - .8 * self.duck.x) * (1 - self.curl)
        yaw, n = self.yaw_r.x + self.spin_r, 2
        for i in range(TAIL):
            w = PI + (p["tw"] - PI + p["tcw"] * i) * self.tail_side.x + sway * math.sin(t * 2.2 - i * .55) * (.4 + i * .16)
            e = p["tp"] + p["tcp"] * i + sway * .45 * math.sin(t * 1.7 - i * .7)
            c = math.cos(e)
            f, u, z = math.cos(w) * c, math.sin(e), math.sin(w) * c
            tx, ty, tz = f * math.cos(yaw) - z * math.sin(yaw), u, f * math.sin(yaw) + z * math.cos(yaw)
            tx -= clamp(vx * .0009, -.8, .8) * (.3 + i * .14)
            tz -= clamp(vy * .0009, -.8, .8) * (.3 + i * .14)
            d, v = self.tail[i], self.tail_v[i]
            k, damp = 190 * .74 ** i * (1 + 1.6 * self.duck.x), 17 * .84 ** i * (1 + .6 * self.duck.x)      # held closer in narrow places
            k, damp = k * (1 + 3 * self.curl), damp * (1 + 1.6 * self.curl)     # and wrapped tight around a rolling ball
            for _ in range(n):
                h = dt / n
                for j, g in enumerate((tx, ty, tz)):
                    v[j] += ((g - d[j]) * k - v[j] * damp) * h
                    d[j] += v[j] * h
                ln = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2) or 1
                d[0], d[1], d[2] = d[0] / ln, d[1] / ln, d[2] / ln
                out = v[0] * d[0] + v[1] * d[1] + v[2] * d[2]      # a tail swings around, it never shrinks through its root
                for j in range(3):
                    v[j] -= out * d[j]

    def _fx(self, dt, gait, vx):
        if self.mode == "run" and self.lift < 2:
            self.puff -= dt
            if self.puff <= 0:
                self.puff = .1
                if abs(math.cos(self.yaw_c.x)) > .5:
                    f = 1 if vx > 0 else -1
                    self.emit("dust", -20 * f, -2, -26 * f, -12, .5, 4)
                else:                            # head-on, the dust stays behind on both sides
                    f = self.rng.uniform(-11, 11)
                    self.emit("dust", f, -9 if self.toward else 3, f, -8 if self.toward else 4, .5, 4)
        if self.mode == "nap" and not self.action:
            self.zed -= dt
            if self.zed <= 0:
                self.zed = 1.6
                self.emit("zed", 20 if math.cos(self.yaw_c.x) > 0 else -20, -30, 6, -13, 2.6, 9)
                if self.rng.random() < .5:
                    self.sounds.append("purr")
        else:
            self.zed = .5
        for q in self.particles:
            q.age += dt
            q.x += q.vx * dt
            q.y += q.vy * dt
        self.particles = [q for q in self.particles if q.age < q.life]

    @property
    def head_yaw(self):
        # the neck turns at most this much from the chest; the body does the rest
        # rolled up into a ball (curl), it looks where its body goes
        return self.yaw_c.x + clamp(self.yaw_h.x + self.gaze.x - self.yaw_c.x, -1.25, 1.25) * (1 - self.curl)

    @property
    def calm(self):
        """The frame rate can drop while asleep."""
        return self.mode == "nap" and not self.action and self.idle > self.nap_after + 3

    def drain_sounds(self):
        out, self.sounds = self.sounds, []
        return out
