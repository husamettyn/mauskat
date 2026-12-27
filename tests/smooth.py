"""Hunts for anything that pops, flickers or lurches.

A real motion gets smaller when time is cut into smaller steps; a break does not. So the cat lives through random and
nasty situations at 960 steps a second, and every number that ends up on the screen is compared with the step before.

  python3 tests/smooth.py [seeds] [first seed]      prints the worst breaks and where they happened
"""
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mauskat.engine import ACTIONS, LEFT, MIDDLE, RIGHT, Cat
from mauskat.home import Home, furnish, layers
from mauskat.rig import build, feet
from mauskat.yarn import Yarn

HZ = 960
# the largest honest change per step at 960 Hz, in the cat's units (or radians, or shares)
LIMITS = dict(place=4.2, lift=.9, joint=1.7, radius=.12, head=.07, tail=1.8, shadow=1.2, air=.04, eye=.12, ears=1.5, face=.05,
              feet=.004, prop=.06, ball=2.2, turn=.08)


def snapshot(c):
    """Everything the renderer draws, by group."""
    r, s = build(c), c.scale
    out = dict(place=[[c.x, c.y]], feet=[[feet(c)]], lift=[[c.lift]], air=[[r["shadow"][3]]],
               shadow=[[r["shadow"][0], r["shadow"][1], r["shadow"][2]]], joint=[], radius=[], tail=[],
               head=[list(v) for v in r["head"][:3]], turn=[list(v) for v in r["body"][:3]],
               eye=[[c.p["eye"]]], face=[[c.p[k]] for k in ("mouth", "happy", "wide")] + [[c.dizzy.x], [c.wait.x]], ears=[])
    n = len(r["prims"])
    for i, (a, ra, b, rb) in enumerate(r["prims"]):
        kind = "tail" if 15 <= i < 21 else "ears" if 21 <= i < 23 else "joint"
        out[kind] += [list(a), list(b)]
        out["radius"] += [[ra], [rb]]
    assert n == 24, n
    h, y = c.home, c.ball
    out["prop"] = [[h.shown.x if h else 0.0]]
    out["yarn"] = [[y.x / s, y.y / s]] if y and y.shown.x > .03 else None
    out["order"] = layers(c)
    return out


class Watch:
    """Feeds a cat and notes every break."""

    def __init__(self, c):
        self.c, self.was, self.found, self.log, self.t = c, None, [], [], 0.0
        self.v = self.was_v = None
        self.kinks = []
        self.mode = ""

    def note(self, kind, size, i=0):
        c = self.c
        self.found.append((size / LIMITS.get(kind, 1), kind, i, round(size, 3), round(self.t, 3), c.mode, c.action,
                           round(c.at, 3), c.home and (c.home.plan, c.home.door), self.log[-1:] and self.log[-1]))

    def step(self, cursor, buttons=0, dt=1 / HZ):
        c = self.c
        c.update(dt, cursor, buttons)
        c.drain_sounds()
        self.t += dt
        now = snapshot(c)
        k = dt * HZ
        if self.was:
            glides = c.home and [c.home.left, c.home.right, c.home.floor, c.home.bowl, c.home.house] != c.home.place
            for kind, limit in LIMITS.items():
                if (glides or c.mode == "carry") and kind in ("place", "ball"):
                    continue
                if kind == "ball":
                    a, b = self.was["yarn"], now["yarn"]
                    if a and b and math.dist(a[0], b[0]) > limit * k:
                        self.note("ball", math.dist(a[0], b[0]))
                    continue
                for i, (a, b) in enumerate(zip(self.was[kind], now[kind])):
                    d = math.dist(a, b)
                    if d > limit * k:
                        self.note(kind, d, i)
            v = [(now["place"][0][j] - self.was["place"][0][j]) / dt for j in (0, 1)]
            if self.v:
                kick = math.hypot(v[0] - self.v[0], v[1] - self.v[1])
                if kick > 100 and "carry" not in (c.mode, self.mode):                  # a speed changes over time, never at once
                    self.kinks.append((round(kick), round(self.t, 3), c.mode, c.action, round(c.at, 3), c.home and (c.home.plan, c.home.door), self.log[-1:] and self.log[-1]))
            self.v = v
            if self.was["order"] != now["order"] and c.home and c.home.shown.x > .02 and "cat" in now["order"]:
                a, b = self.was["order"], now["order"]
                if ("front" in a and "front" in b) and (a.index("cat") < a.index("front")) != (b.index("cat") < b.index("front")) and not c.home.door:
                    self.note("layer", 9)
        self.was, self.mode = now, c.mode


class Hand:
    """A hand on the mouse: strolls, flicks, circles, trembles, stops dead, and reports only 125 times a second."""

    def __init__(self, rng, x=700.0, y=500.0):
        self.rng, self.x, self.y = rng, x, y
        self.shown, self.clock, self.left = (round(x), round(y)), 0.0, 0.0
        self.plan = "rest"

    def pick(self):
        r = self.rng
        self.plan = r.choice(("rest", "rest", "glide", "flick", "circle", "shake", "wiggle", "tremble", "orbit", "jump"))
        self.left = r.uniform(.05, 1.6) if self.plan not in ("rest", "glide") else r.uniform(.2, 3)
        self.age, self.a = 0.0, r.uniform(0, math.tau)
        self.v = dict(rest=0, glide=r.uniform(30, 900), flick=r.uniform(1500, 6000), circle=r.uniform(100, 1500), shake=r.uniform(600, 3000),
                      wiggle=r.uniform(100, 500), tremble=r.uniform(10, 60), orbit=r.uniform(1, 12), jump=0)[self.plan]
        if self.plan == "flick":
            self.left = r.uniform(.03, .2)
        if self.plan == "jump":                    # another program moves the cursor
            self.x, self.y, self.left = r.uniform(50, 1850), r.uniform(100, 1000), .05
        self.turn = r.uniform(-8, 8) if self.plan == "circle" else 0

    def move(self, dt, c):
        self.left -= dt
        if self.left <= 0:
            self.pick()
        self.age += dt
        if self.plan == "orbit" and c.x is not None:       # wanders closely around the cat
            self.a += self.v * dt
            tx, ty = c.x + math.cos(self.a) * 60 * c.scale, c.y + math.sin(self.a) * 25 * c.scale
            k = 1 - math.exp(-20 * dt)
            self.x, self.y = self.x + (tx - self.x) * k, self.y + (ty - self.y) * k
        elif self.plan in ("shake", "wiggle", "tremble"):
            self.x += self.v * dt * (1 if self.age * (3 if self.plan == "wiggle" else 7) % 1 < .5 else -1)
        else:
            self.a += self.turn * dt
            self.x += math.cos(self.a) * self.v * dt
            self.y += math.sin(self.a) * self.v * dt * .7
        self.x, self.y = min(1919.0, max(0.0, self.x)), min(1079.0, max(0.0, self.y))
        self.clock += dt
        if self.clock >= .008:
            self.clock -= .008
            self.shown = (round(self.x), round(self.y))
        return self.shown


def life(seed, seconds=40, hz=HZ, watch=Watch):
    """One random life with every feature thrown in at the worst moments."""
    rng = random.Random(seed)
    c = Cat(seed)
    c.scale, c.nap_after = rng.choice((.6, 1.0, 1.0, 1.6, 2.5)), rng.choice((3, 6, 14))
    w, hand, buttons, until, nxt = watch(c), Hand(rng), 0, 0.0, 1.0
    floor = 1034
    while w.t < seconds:
        if w.t > nxt:
            nxt = w.t + rng.choice((.02, .1, .3, 1, 2, 4))
            what = rng.choice(("click", "click", "click", "hold", "scroll", "act", "act", "home", "home", "yarn", "wait", "fit", "size"))
            w.log.append((round(w.t, 2), what))
            if what in ("click", "hold"):
                buttons, until = rng.choice((LEFT, LEFT, RIGHT, MIDDLE, LEFT | RIGHT)), w.t + (.05 if what == "click" else rng.uniform(.3, 3))
            elif what == "scroll":
                c.scroll()
            elif what == "act" and c.x is not None:
                name = rng.choice([a for a in ACTIONS if a not in ("land", "wake")])
                w.log[-1] = (*w.log[-1], name)
                c.trick(name)
            elif what == "home" and c.x is not None:
                if c.home and not c.home.leaving and not c.home.calling:
                    c.call()
                else:
                    c.send_home(Home(*furnish(0, 1920, floor, rng.random(), c.scale)))
                    if rng.random() < .5:
                        c.home.first = [rng.choice(("nap", "eat", "play", "wash", "look"))]
            elif what == "yarn" and c.x is not None and not c.home:
                c.yarn, _ = (c.yarn, setattr(c.yarn, "leaving", True)) if c.yarn else (Yarn(hand.x + 60, min(hand.y, 900), (0, 100, 1920, 1076)), 0)
            elif what == "wait":
                c.waiting = not c.waiting
            elif what == "fit" and c.home and not c.home.leaving:
                floor = rng.choice((1034, 1034, 1000, 1076))
                c.home.fit(*furnish(0, 1920, floor, rng.random(), c.scale))
        if w.t > until:
            buttons = 0
        w.step(hand.move(1 / hz, c), buttons, 1 / hz)
    return w


def jolts(seed, seconds=40):
    """The same life at 60 frames a second, the way it is seen: a single frame in which something moves much farther than in
    the frames before and after it. Such a hiccup is invisible at 960 steps a second."""
    rows, found = [], []

    class Eye(Watch):
        def step(self, cursor, buttons=0, dt=1 / 60):
            super().step(cursor, buttons, dt)
            c = self.c
            pts = [p for a, _, b, _ in build(c)["prims"] for p in (a, b)]
            rows.append((pts, (c.x / c.scale, c.y / c.scale), c.mode, c.action, round(self.t, 3), c.home and (c.home.plan, c.home.door), self.log[-1:]))
            if len(rows) < 4:
                return
            p, q, r, s = rows[-4:]
            for name, get in (("body", lambda w, i: w[0][i]), ("place", lambda w, i: w[1])):
                for i in range(len(pts)) if name == "body" else (0,):
                    a, b, d = math.dist(get(p, i), get(q, i)), math.dist(get(q, i), get(r, i)), math.dist(get(r, i), get(s, i))
                    if b > 1.8 * max(a, d) + (1.5 if name == "body" else 1.2) and "carry" not in (p[2], q[2], r[2], s[2]):
                        found.append((round(b - max(a, d), 2), name, i, seed, r[4], r[2], r[3], r[5], (round(a, 2), round(b, 2), round(d, 2)), r[6]))
            rows.pop(0)

    life(seed, seconds, 60, Eye)
    return found


def main():
    n, first = int(sys.argv[1]) if len(sys.argv) > 1 else 20, int(sys.argv[2]) if len(sys.argv) > 2 else 0
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor() as pool:
        lives = list(pool.map(run, range(first, first + n)))
    groups, kinks = {}, {}
    for seed, found, ks in lives:
        for f in found:
            groups.setdefault((f[1], f[5], f[6]), []).append((f[0], seed, *f[2:]))
        for k in ks:
            kinks.setdefault((k[2], k[3], k[5]), []).append((k[0], seed, *k[1:]))
    with ProcessPoolExecutor() as pool:
        hiccups = [x for some in pool.map(jolts, range(first, first + n)) for x in some]
    print(f"{n} lives, {len(hiccups)} hiccups, {sum(len(f) for _, f, _ in lives)} breaks, {sum(len(k) for *_, k in lives)} kinks")
    kinds = {}
    for x in hiccups:
        kinds.setdefault((x[1], x[5], x[6]), []).append(x)
    print("HICCUPS")
    for key, v in sorted(kinds.items(), key=lambda kv: -max(kv[1], key=lambda q: q[0])[0])[:30]:
        print("  ", *key, "x", len(v), "worst", max(v, key=lambda q: q[0]))
    for name, table in (("BREAKS", groups), ("KINKS", kinks)):
        print(name)
        for key, v in sorted(table.items(), key=lambda kv: -max(kv[1])[0])[:45]:
            print("  ", *key, "x", len(v), "worst", max(v, key=lambda q: q[0]))
    return 1 if groups or kinks or hiccups else 0


def run(seed):
    w = life(seed)
    return seed, w.found, w.kinks


if __name__ == "__main__":
    sys.exit(main())
