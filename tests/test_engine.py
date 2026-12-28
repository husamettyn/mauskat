import math
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mauskat.engine import LEFT, MIDDLE, RIGHT, Cat
from mauskat.home import Home, furnish, layers
from mauskat.rig import build
from mauskat.yarn import Yarn


class Sim:
    def __init__(self):
        self.c, self.pos, self.modes, self.acts = Cat(seed=1), [400, 400], set(), set()

    def go(self, sec, v=(0, 0), b=0):
        for _ in range(int(sec * 60)):
            self.pos = [self.pos[0] + v[0], self.pos[1] + v[1]]
            self.c.update(1 / 60, tuple(self.pos), b)
            self.modes.add(self.c.mode)
            self.acts.add(self.c.action)
        return self


class T(unittest.TestCase):
    def test_gaits_and_facing(self):
        s = Sim().go(1, (3, 0))
        self.assertEqual((s.c.mode, s.c.facing), ("walk", 1))
        s.go(1, (-14, 0))
        self.assertEqual((s.c.mode, s.c.facing), ("run", -1))

    def test_catches_cursor(self):
        s = Sim().go(1, (9, 4)).go(1.5)
        self.assertAlmostEqual(s.pos[0] - s.c.x, 30, delta=10)        # cursor in front of the paws
        self.assertAlmostEqual(s.pos[1], s.c.y, delta=9)              # and on the same ground

    def test_fast_follow(self):
        s = Sim().go(1.2, (16, 0))                                     # 960 pixels per second
        self.assertLess(s.pos[0] - s.c.x, 100)
        s.go(.3)
        self.assertLess(abs(s.pos[0] - s.c.x), 42)

    def test_never_turns_while_waiting(self):
        s = Sim().go(.5, (6, 0)).go(1.5)
        s.c.nap_after = 60
        yaw = s.c.yaw_c.x
        for _ in range(40):
            s.go(1)
            self.assertLess(abs(s.c.yaw_c.x - yaw), .05)
        self.assertNotIn("spin", s.acts)

    def test_turns_its_back(self):
        sin = __import__("math").sin
        for speed in (2, 8, 20):                      # slow as well as fast
            for side in (1, -1):
                s = Sim().go(.5, (6 * side, 0)).go(.6)
                self.assertGreater(sin(s.c.yaw_c.x), .3)
                s.go(1, (0, -speed)).go(2)
                self.assertLess(sin(s.c.yaw_c.x), -.65)             # waits with its back turned
                self.assertEqual(s.c.facing, side)
                self.assertLess(abs(s.pos[0] - s.c.x), 30)
                s.go(1, (0, speed)).go(1)
                self.assertGreater(sin(s.c.yaw_c.x), .3)            # faces us again when the cursor comes down

    def test_turns_in_place(self):
        """When the cursor crosses to the other side, the cat stays put and turns in place."""
        import math
        s = Sim().go(.5, (6, 0)).go(1.5)
        x, y = s.c.x, s.c.y
        self.assertTrue(s.c.planted)
        for v, side in ((-8, -1), (8, 1), (-8, -1)):
            s.go(.1, (v, 0)).go(1.2)
            self.assertEqual(s.c.facing, side)
            self.assertGreater(math.cos(s.c.yaw_c.x) * side, .45)
            self.assertLess(math.hypot(s.c.x - x, s.c.y - y), 1)
        s.go(.3, (-8, 0)).go(1)                       # walks once the cursor moves away
        self.assertGreater(x - s.c.x, 60)

    def test_small_moves_never_walk(self):
        """A cat that just stopped only turns for a 30 px shift in any direction; it steps closer to hit far away."""
        for d in ((5, 0), (-5, 0), (0, 5), (0, -5), (3.5, 3.5), (3.5, -3.5), (-3.5, 3.5), (-3.5, -3.5)):
            s = Sim().go(.5, (6, 0)).go(1.5)
            x, y = s.c.x, s.c.y
            s.go(.1, d).go(1.5)
            self.assertLess(math.hypot(s.c.x - x, s.c.y - y), 1, d)
        s = Sim().go(.5, (6, 0)).go(1.5)
        x = s.c.x
        s.go(.1, (5, 0)).go(.5).go(.06, b=LEFT).go(1)
        self.assertGreater(s.c.x - x, 5)

    def test_ordinary_moves_never_pounce(self):
        """Walks after a slow cursor, runs after a fast one. Up and down it never pounces at all."""
        for v, n in (((1, 0), 120), ((2, 1), 90), ((5, 0), 80), ((-8, 2), 80), ((0, 3), 80), ((0, 14), 50), ((1, 25), 40), ((0, -14), 50)):
            s = Sim().go(.5, (3, 0)).go(1.5)
            s.acts = set()
            for _ in range(n):
                s.go(1 / 59, v)
            s.go(1.5)
            self.assertNotIn("pounce", s.acts, v)
            self.assertLess(abs(s.pos[0] - s.c.x), 67, v)
        s = Sim().go(.5, (3, 0)).go(1.5)                        # fast, but built up gradually
        for i in range(70):
            s.go(1 / 59, (i * .4, 0))
        self.assertNotIn("pounce", s.acts)

    def test_yank_pounces_a_fixed_distance_then_runs(self):
        for v, n in ((30, 8), (-60, 10), (190, 9), (-250, 9)):
            s = Sim().go(.5, (6, 0)).go(1.5)
            count, start, longest, was, ran = 0, 0, 0, None, 0
            for i in range(150):
                s.go(1 / 59, (v, 0) if i < n else (0, 0))
                if s.c.action == "pounce":
                    if was != "pounce":
                        count, start = count + 1, s.c.x
                    if s.c.at < s.c.touch:
                        longest = max(longest, abs(s.c.x - start))
                elif s.c.mode == "run":
                    ran += 1
                was = s.c.action
            self.assertEqual(count, 1, v)
            self.assertLess(longest, 185, v)
            self.assertGreater(longest, 60, v)
            if abs(v * n) > 500:
                self.assertGreater(ran, 6, v)
            self.assertLess(abs(s.pos[0] - s.c.x), 67, v)       # and it gets there

    def test_comes_toward_the_viewer(self):
        sin = __import__("math").sin
        for v in (2, 8):
            s = Sim().go(.5, (4, 0)).go(.8, (0, v))
            self.assertGreater(sin(s.c.yaw_c.x), .93)
            s.go(.6, (7, 0))
            self.assertLess(sin(s.c.yaw_c.x), .8)

    def test_every_move_fits_the_drawing_square(self):
        """The square reaches 78 units to each side; a tail sticking out of it would be cut off."""
        from mauskat import engine
        from mauskat.rig import build, feet
        for act in engine.ACTIONS:
            for look in (1.0, 1.36, -1.05):
                c = Cat(3)
                c.lock = look
                c.update(1 / 60, (400, 400), 0)
                c.act(act)
                for _ in range(100):
                    c.update(1 / 60, (400, 400), 0)
                    for a, ra, b, rb in build(c)["prims"]:
                        for p, r in ((a, ra), (b, rb)):
                            self.assertLess(p[1] + r, 156 * feet(c), act)
                            self.assertLess(r - p[1], 156 * (1 - feet(c)), act)
                            self.assertLess(abs(p[0]) + r, 78, act)

    def test_dizzy_lands_on_its_belly(self):
        """Whirls, then lies flat: low to the ground, but never on its back."""
        for v in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            s = Sim().go(.5, v).go(1.5)
            s.c.act("dizzy")
            low = 99
            for _ in range(240):
                s.go(1 / 59)
                self.assertLess(max(abs(s.c.barrel), abs(s.c.flip)), .05, v)
                low = min(low, s.c.p["hy"])
            self.assertLess(low, 20)
            self.assertGreater(s.c.p["hy"], 35)                 # and gets up again

    def test_hanging_legs_never_flicker(self):
        """The longer the program ran, the worse it was: a phase computed from the clock jumps when the pace changes."""
        math = __import__("math")
        from mauskat.rig import build
        s = Sim().go(.5)
        s.c.t = 5000.0
        s.go(.6, (5, 0), LEFT)
        s.c.next_slip = 99
        prev, before = None, None
        for i in range(400):
            s.go(1 / 59, (9 * math.sin(i / 22), -.8 * math.cos(i / 40)), LEFT)
            now = [c for a, _, b, _ in build(s.c)["prims"][5:15] for c in (*a, *b)]
            if before:
                self.assertLess(max(abs(x - 2 * y + z) for x, y, z in zip(now, prev, before)), 2.2, i)
            before, prev = prev, now

    def test_big_turn_in_place(self):
        """A cursor put behind the cat, slowly or in a flash: it turns on the spot and keeps its paws on the ground."""
        for v, n in ((-3, 16), (-24, 2)):
            s = Sim().go(.5, (6, 0)).go(1.5)
            x, high = s.c.x, 0
            for i in range(60):
                s.go(1 / 59, (v, 0) if i < n else (0, 0))
                high = max(high, s.c.lift)
            self.assertLess(high, 1, v)
            self.assertLess(abs(s.c.x - x), 1)
            self.assertEqual(s.c.facing, -1)

    def test_nothing_near_is_pounced_at(self):
        """However fast the cursor moves within 160 pixels, the paws stay on the ground."""
        for d in (30, 60, 90, 120, 160):
            for frames in (1, 3, 8):
                for a in range(0, 360, 45):
                    s = Sim().go(.5, (6, 0)).go(1.5)
                    s.acts, high = set(), 0
                    v = (d / frames * math.cos(math.radians(a)), d / frames * math.sin(math.radians(a)))
                    for i in range(80):
                        s.go(1 / 59, v if i < frames else (0, 0))
                        high = max(high, s.c.lift)
                    self.assertLess(high, 1, (d, frames, a))
                    self.assertNotIn("pounce", s.acts, (d, frames, a))

    def test_never_backs_away_from_a_cursor_wandering_around_it(self):
        for r in (45, 60, 80, 110):
            for w in (2, 5):
                c, walked, back = Cat(1), 0, 0
                for i in range(400):
                    t, x, y = max(0, i - 60) / 60, c.x, c.y
                    c.update(1 / 60, (400 + r * math.cos(w * t), 400 + .6 * r * math.sin(w * t)), 0)
                    if x is not None:
                        dx, dy = c.x - x, (c.y - y) / .5
                        ahead = dx * math.cos(c.yaw_c.x) + dy * math.sin(c.yaw_c.x)
                        walked, back = walked + math.hypot(dx, dy), back + max(0, -ahead)
                self.assertLess(back, 25 + .03 * walked, (r, w))

    def test_walks_as_fast_as_the_cursor_was_moved(self):
        """The same 400 pixels: strolls after a slow hand, runs after a fast one."""
        top = []
        for frames in (200, 100, 50, 25):
            s = Sim().go(.5, (6, 0)).go(3)
            fast = 0
            for i in range(300):
                x = s.c.x
                s.go(1 / 59, (400 / frames, 0) if i < frames else (0, 0))
                fast = max(fast, (s.c.x - x) * 60)
            self.assertLess(abs(s.pos[0] - s.c.x), 45)
            top.append(fast)
        self.assertLess(top[0], 260)
        self.assertTrue(all(b > 1.3 * a for a, b in zip(top, top[1:])), top)

    def test_gentle_and_hard_shake(self):
        for v, n, want in ((5, 8, "purr"), (24, 5, "dizzy")):
            s = Sim().go(.5, (6, 0)).go(1.5)
            s.acts = set()
            for i in range(10):
                s.go(n / 59.9, (v * (-1) ** i, 0))
            self.assertIn(want, s.acts)
            self.assertEqual(len({"purr", "dizzy"} & s.acts), 1)

    def test_paws(self):
        s = Sim().go(.5, (6, 0)).go(1.5)
        for b, act in ((LEFT, "swipe"), (RIGHT, "swipe"), (MIDDLE, "pat")):
            s.go(1, b=b)
            self.assertEqual(s.c.action, act)               # held down: the paw stays there
            s.go(.8)
            self.assertIsNone(s.c.action)

    def test_waits_with_the_computer(self):
        s = Sim().go(.5, (6, 0)).go(1.5)
        s.c.waiting = True
        s.go(20)
        self.assertEqual(s.c.mode, "wait")                  # does not even fall asleep
        s.c.waiting = False
        s.go(1)
        self.assertEqual(s.c.mode, "sit")

    def test_yarn(self):
        """Pushed by the cursor it rolls, stays on the screen, and the cat bats it a few times before losing interest."""
        from mauskat.yarn import Yarn
        s = Sim().go(.5, (6, 0)).go(1)
        y = s.c.yarn = Yarn(s.pos[0] + 200, 402, (0, 0, 1200, 700))
        s.go(1)
        self.assertFalse(y.hunting)
        s.go(.5, (12, 0))
        self.assertTrue(y.hunting)
        swats, was = 0, None
        for _ in range(40 * 60):
            s.go(1 / 59)
            swats += s.c.action == "swipe" and was != "swipe"
            was = s.c.action
            self.assertTrue(0 <= y.x <= 1200 and 0 <= y.y <= 700)
        self.assertGreater(swats, 2)
        self.assertFalse(y.hunting)
        self.assertLess(abs(s.pos[0] - s.c.x), 45)          # back at the cursor

    def test_small_glances_do_not_leap(self):
        s = Sim().go(.5, (6, 0)).go(1.5)
        s.acts.clear()
        for d in ((2, 0), (0, 1), (-2, 0), (0, -1)):
            s.go(.1, d).go(.6)
        self.assertNotIn("pounce", s.acts)

    def test_head_does_not_overshoot(self):
        """When turning, the head does not overshoot the cursor and look back; head first, then chest, then hips."""
        import math
        s = Sim().go(.5, (6, 0)).go(1.5)
        s.go(.1, (-8, 0))
        led = False
        for _ in range(70):
            s.go(1 / 59)
            self.assertGreater(math.sin(s.c.head_yaw), -.15)           # goes as far as profile, never turns back
            self.assertLess(abs(s.c.head_yaw - s.c.yaw_c.x), 1.26)
            led |= s.c.head_yaw > s.c.yaw_c.x + .15 and s.c.yaw_c.x > s.c.yaw_r.x + .05
        self.assertTrue(led)

    def test_circling_pivots(self):
        """Follows a cursor circling close around it without getting up."""
        import math
        s = Sim().go(.5, (6, 0)).go(1.5)
        x, y, seen = s.c.x, s.c.y, []
        for i in range(360):
            a = .62 + math.tau * i / 180
            s.pos = [x + 32 * math.cos(a), y + 32 * math.sin(a) * .33]
            s.c.update(1 / 60, tuple(s.pos), 0)
            seen.append(math.sin(s.c.yaw_c.x))
        self.assertLess(math.hypot(s.c.x - x, s.c.y - y), 1)
        self.assertGreater(max(seen), .9)             # seen from both the front and the back
        self.assertLess(min(seen), -.9)

    def test_small_moves_only_move_head(self):
        s = Sim().go(.5, (6, 0)).go(2)
        x, look = s.c.x, s.c.gaze.x
        s.go(.1, (0, 1)).go(.5)
        self.assertLess(abs(s.c.x - x), 1.5)
        self.assertGreater(abs(s.c.gaze.x - look), .05)
        self.assertEqual(s.c.mode, "sit")

    def test_sleep_cycle(self):
        s = Sim()
        s.c.nap_after = 3
        s.go(9)
        self.assertIn("yawn", s.acts)
        self.assertEqual(s.c.mode, "nap")
        self.assertTrue(s.c.calm)
        s.go(.2, (6, 0))
        self.assertIn("wake", s.acts)
        s.go(1, (6, 0))
        self.assertNotEqual(s.c.mode, "nap")

    def test_buttons(self):
        """Left button, left paw; right button, right paw; as seen on the screen, whichever way the cat faces."""
        for v in ((6, 0), (-6, 0), (0, 6), (0, -6)):
            for b, side in ((LEFT, -1), (RIGHT, 1)):
                c = Sim().go(.5, v).go(1.5).go(.05, b=b).c
                self.assertEqual(c.action, "swipe")
                across = {"f1": -math.sin(c.yaw_c.x), "f2": math.sin(c.yaw_c.x)}[c.paw]     # where that paw is on the screen
                self.assertGreater(across * side, 0, (v, b))
        self.assertEqual(Sim().go(.3).go(.05, b=MIDDLE).c.action, "pat")

    def test_scroll_rolls_once(self):
        s = Sim().go(.5, (6, 0)).go(1.5)
        rolls, was = 0, None
        for i in range(90):
            if i < 60:
                s.c.scroll()
            s.go(1 / 59)
            rolls += s.c.action == "roll" and was != "roll"
            was = s.c.action
        self.assertEqual(rolls, 1)

    def test_roll_goes_forward_along_the_ground(self):
        """A forward roll: one full turn, head first, past the cursor, with something touching the ground all the way."""
        import math
        from mauskat.rig import CP, SP, build
        for way in (1, -1):
            s = Sim().go(.5, (6 * way, 0)).go(1.5)
            c, start, turned = s.c, s.c.x, 0.0
            c.scroll()
            self.assertEqual(c.action, "roll")
            while c.action == "roll":
                s.go(1 / 59)
                if c.action != "roll":
                    break
                self.assertGreaterEqual(-c.flip, turned - 1e-6)       # never turns back
                turned = max(turned, -c.flip)
                self.assertLess(abs(c.barrel), .01)
                g = build(c)
                low = min(p[1] * CP + p[2] * SP - r for i, (a, ra, b, rb) in enumerate(g["prims"]) if i < 15 for p, r in ((a, ra), (b, rb)))
                head = g["head"][3]
                low = min(low, head[1] * CP + head[2] * SP - 12.5)
                self.assertTrue(-3.5 < low < 1.5, (way, round(c.at, 2), low))
            self.assertAlmostEqual(turned, math.tau, delta=.05)
            self.assertGreater((c.x - start) * way, 40)

    def test_roll_stays_on_the_screen(self):
        for way in (1, -1):
            s = Sim().go(.5, (6 * way, 0)).go(1.5)
            edge = s.c.x + 45 * way
            s.c.area = (edge, 0, 5000, 5000) if way < 0 else (-5000, 0, edge, 5000)
            s.c.scroll()
            s.go(1.5)
            self.assertLess((s.c.x - edge) * way, -25)

    def test_roll_is_a_ball(self):
        """Rolled up, every animal is round: as wide as it is tall, nothing sticking out, and it turns around the
        middle of the ball, which never leaves the ground or sinks into it."""
        from mauskat.engine import BALL
        from mauskat.rig import CP, PLAIN, SP, SPECIES
        for sp in SPECIES:
            s = Sim().go(.5, (6, 0)).go(1.5)
            s.c.scroll()
            seen = 0
            while s.c.action == "roll":
                s.go(1 / 60)
                if s.c.curl > .99:
                    seen += 1
                    g = build(s.c, PLAIN, sp)
                    body = [(p, r) for a, ra, b, rb in g["prims"][:15] for p, r in ((a, ra), (b, rb))]
                    h = g["head"][3]
                    body.append((h, 12.5))
                    left, right = min(p[0] - r for p, r in body), max(p[0] + r for p, r in body)
                    low, high = min(p[1] - r for p, r in body), max(p[1] + r for p, r in body)
                    self.assertLess(abs((right - left) / (high - low) - 1), .2, (sp, s.c.at))
                    self.assertLess(max(right - left, high - low), 2 * BALL + 9, (sp, s.c.at))
                    ground = min(p[1] * CP + p[2] * SP - r for p, r in body)
                    self.assertTrue(-1.5 < ground < 1.5, (sp, s.c.at, ground))
            self.assertGreater(seen, 30, sp)

    def test_roll_does_not_slide(self):
        """Like a ball: the ground covered is the angle turned times the radius, at every moment of the turn."""
        from mauskat.engine import BALL, TILT
        for way in (1, -1):
            s = Sim().go(.5, (6 * way, 0)).go(1.5)
            c = s.c
            c.scroll()
            x, y, flip, total = c.x, c.y, 0.0, 0.0
            while c.action == "roll":
                s.go(1 / 60)
                if c.action != "roll":
                    break
                step = math.hypot(c.x - x, (c.y - y) / TILT) / c.scale
                turn = flip - c.flip
                self.assertAlmostEqual(step, turn * BALL, delta=.05, msg=(way, c.at))
                x, y, flip, total = c.x, c.y, c.flip, total + step
            self.assertAlmostEqual(total, math.tau * BALL, delta=1)

    def test_roll_is_smooth(self):
        """Curling up, rolling and unfolding without a jerk anywhere, for every animal: no part of it speeds up or
        slows down from one frame to the next more than a walking cat's paws do. (Afterwards it turns around to the
        cursor it rolled past, as after anything else.)"""
        from mauskat.rig import PLAIN, SPECIES
        for sp in SPECIES:
            for way in (1, -1):
                s = Sim().go(.5, (6 * way, 0)).go(1.5)
                s.c.scroll()
                seen, worst, after = [], 0.0, 0
                while after < 2:
                    s.go(1 / 60)
                    after += s.c.action != "roll"
                    g = build(s.c, PLAIN, sp)
                    seen.append([v for a, ra, b, rb in g["prims"][:23] for v in (a[0] + s.c.x, a[1], b[0] + s.c.x, b[1])])
                    if len(seen) > 2:
                        worst = max(worst, max(abs(u - 2 * v + w) for u, v, w in zip(*seen[-3:])))
                self.assertLess(worst, 3.0, (sp, way))

    def test_click_burst_meows(self):
        s = Sim().go(.3)
        for _ in range(4):
            s.go(.06, b=LEFT).go(.06)
        self.assertIn("meow", s.acts)

    def test_drag_carries(self):
        s = Sim().go(.3).go(.8, (4, 0), LEFT)
        self.assertEqual(s.c.mode, "carry")
        self.assertNotEqual(s.go(1).c.mode, "carry")

    def test_grip_stays_on_cursor(self):
        """Even while swinging, the paws stay on the cursor."""
        import math
        from mauskat.rig import build
        s = Sim().go(.3).go(.5, (4, 0), LEFT)
        s.c.next_slip = 99
        for v in ((18, 0), (-18, 6), (0, 0), (0, -15)):
            for _ in range(30):
                s.go(1 / 59, v, LEFT)
                paws = build(s.c)["prims"][11:13]
                x = s.c.x + sum(q[0][0] for q in paws) / 2
                y = s.c.y - sum(q[0][1] for q in paws) / 2
                self.assertLess(math.hypot(x - s.pos[0], y - s.pos[1]), 11)

    def test_shake_dizzy(self):
        s = Sim().go(.3)
        for i in range(9):
            s.go(.07, (22 if i % 2 else -22, 0))
        self.assertIn("dizzy", s.acts)

    def test_turn_passes_front_and_is_continuous(self):
        s = Sim().go(1, (8, 0))
        s.go(.05, (-8, 0))
        seen, last = [], None
        for _ in range(70):
            s.go(1 / 59, (-8, 0))
            y = s.c.yaw_c.x
            if last is not None:
                self.assertLess(abs(y - last), .36)          # no jump on any frame
            last = y
            seen.append(y)
        self.assertTrue(any(abs(y - 1.57) < .25 for y in seen))   # passes in front of the viewer
        self.assertLess(__import__("math").cos(seen[-1]), -.78)    # turned left (resting angle pi - .62)

    def test_pose_never_jumps(self):
        """No body value jumps in a single frame, state changes included."""
        s = Sim()
        s.c.nap_after = 2
        plan = [(1, (4, 0), 0), (1, (-14, 0), 0), (6, (0, 0), 0), (.5, (9, 3), 0), (.6, (0, 0), 0), (.1, (0, 0), RIGHT),
                (2, (0, 0), 0), (.1, (0, 0), LEFT), (1, (0, 0), 0), (.8, (6, 0), LEFT), (1, (0, 0), 0), (.1, (0, 0), RIGHT),
                (.4, (0, 0), 0), (.1, (0, 0), MIDDLE), (.35, (0, 0), 0), (.1, (0, 0), LEFT), (1, (0, 0), 0)]
        last, worst = None, (0, "")
        for sec, v, b in plan:
            for _ in range(int(sec * 60)):
                s.go(1 / 59, v, b)
                now = {k: s.c.p[k] for k in ("rx", "ry", "cx", "cy", "hx", "hy", "hz")}
                now["lift"] = s.c.lift
                now["barrel"] = 12 * __import__("math").sin(s.c.barrel)
                now["flip"] = 12 * __import__("math").sin(s.c.flip)
                if last:
                    worst = max(worst, max((abs(now[k] - last[k]), k + " " + s.c.mode) for k in now))
                last = now
        self.assertLess(worst[0], 4.5, worst)      # includes the natural speed of flips and hops

    def at_home(self, seed=1, scale=1.0, start=(300, 200)):
        c = Cat(seed=seed)
        c.scale, c.nap_after = scale, 14
        for _ in range(60):
            c.update(1 / 60, start, 0)
        c.send_home(Home(*furnish(0, 1920, 1034, .78, scale)))
        return c

    def test_home_life(self):
        """Walks to the taskbar, stays on it, does everything it should, and is never behind anything but its own front wall."""
        for seed, scale in ((1, 1.0), (2, 1.6), (3, .6), (4, 2.2)):
            c, modes, acts, inside, was, hits = self.at_home(seed, scale), set(), set(), 0, False, 0
            for i in range(60 * 600):
                c.update(1 / 60, (50, 50), 0)
                h, order = c.home, layers(c)
                if i > 60 * 9:
                    self.assertLess(abs(c.y - 1034), 9 * scale + h.depth * scale, (seed, i / 60, h.plan))
                    self.assertTrue(10 * scale < c.x < 1920 - 10 * scale, c.x)
                    modes.add(c.mode)
                    acts.add(c.action)
                    if c.mode == "nap" and h.indoors:
                        inside += 1
                        self.assertTrue(h.behind)
                if h.shown.x > .02:
                    self.assertLess(order.index("bowl"), order.index("cat") if not h.behind else 99)
                    self.assertLess(order.index("back"), order.index("cat"))
                    if h.behind:                                      # only ever inside its own doorway
                        self.assertLess(abs(c.x - h.house), 8 * scale)
                if was != h.behind:                                   # and it goes through the door, back or face to us
                    self.assertEqual(h.door, "in" if h.behind else "out")
                    self.assertLess(abs(math.cos(c.yaw_c.x)), .3)
                was = h.behind
                if c.mode == "eat":
                    self.assertLess(abs(abs(c.x - h.bowl) - 34 * scale), 8 * scale)
            self.assertTrue({"walk", "sit", "eat", "nap", "groom"} <= modes, (seed, modes))
            self.assertTrue({"swipe", "stretch"} <= acts, (seed, acts))
            self.assertGreater(inside, 600, seed)

    def test_petting(self):
        c = self.at_home()
        for _ in range(60 * 12):
            c.update(1 / 60, (50, 50), 0)
        x, sounds, best = c.x, [], 0
        for i in range(240):
            c.update(1 / 60, (c.x + 18 * (1 if i // 9 % 2 else -1), c.y - 35), 0)
            sounds += c.drain_sounds()
            best = max(best, c.p["happy"])
        self.assertIn("purr", sounds)
        self.assertGreater(best, .9)
        self.assertLess(abs(c.x - x), 60)

    def test_called_back(self):
        c = self.at_home()
        for _ in range(60 * 40):
            c.update(1 / 60, (50, 50), 0)
        c.call()
        for _ in range(60 * 3):
            c.update(1 / 60, (700, 300), 0)
        self.assertIsNone(c.home)
        self.assertLess(abs(c.x - 700), 45)
        self.assertLess(abs(c.y - 300), 20)

    def test_starts_on_turkish_systems(self):
        """PySide cannot resolve keyword arguments that start with an i there: QTimer(interval=5) raises."""
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "mauskat")
        for folder, _, files in os.walk(root):
            for f in files:
                if f.endswith(".py"):
                    with open(os.path.join(folder, f), encoding="utf-8") as src:
                        self.assertNotIn("interval=", src.read(), f"{f}: use setInterval()")

    def test_every_sound_has_takes_and_a_channel(self):
        import re
        from mauskat import engine
        from mauskat.sounds import CHANNEL, takes
        have = takes()
        for kind in {v for v in engine.SOUND.values() if v} | {"chirp", "purr", "crunch"}:
            self.assertIn(kind, CHANNEL)
            self.assertGreaterEqual(len(have[kind]), 2, kind)
            self.assertTrue(all(re.search(r"-\d+\.wav$", p) for p in have[kind]))

    def test_sounds_vary_and_wear_out(self):
        """Never the same take twice in a row; many clicks get quieter and sometimes silent; a pause restores them."""
        import random
        from mauskat.sounds import Chooser
        c = Chooser({"swat": list("abcdef"), "purr": ["p", "q"]}, random.Random(4))
        got = [c.pick("swat", i * .5) for i in range(60)]
        heard = [g for g in got if g]
        self.assertLess(len(heard), 50)
        self.assertTrue(all(a[0] != b[0] for a, b in zip(heard, heard[1:])))
        self.assertLess(max(g for _, g in heard[20:]), .5 * heard[0][1] + .2)
        self.assertGreater(c.pick("swat", 500)[1], .55)
        self.assertTrue(all(c.pick("swat", 600 + i * .2, False)[1] >= .6 for i in range(20)))
        self.assertNotEqual(c.pick("purr", 0)[0], c.pick("purr", 0)[0])

    def test_sounds_drain(self):
        s = Sim().go(.1, b=LEFT)
        self.assertIn("swat", s.c.drain_sounds())
        self.assertEqual(s.c.drain_sounds(), [])


    def test_starts_with_anything_switched_on(self):
        """Yarn, home, a click or a trick may all come before the very first frame."""
        firsts = dict(yarn=lambda c: setattr(c, "yarn", Yarn(500, 600, (0, 0, 1920, 1080))), scroll=lambda c: c.scroll(),
                      home=lambda c: c.send_home(Home(*furnish(0, 1920, 1034, .78, 1))), call=lambda c: c.call(), press=lambda c: c.press(1),
                      wait=lambda c: setattr(c, "waiting", True), trick=lambda c: c.trick("roll"), grow=lambda c: setattr(c, "grow", 1.6))
        for n in range(1 << len(firsts)):
            c = Cat(3)
            for i, begin in enumerate(firsts.values()):
                if n >> i & 1:
                    begin(c)
            for i in range(90):
                c.update(1 / 60, (400 + i, 500), i % 2 if n % 3 == 0 else 0)
                build(c)
            self.assertTrue(math.isfinite(c.x) and math.isfinite(c.y), n)


if __name__ == "__main__":
    unittest.main()
