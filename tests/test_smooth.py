"""Nothing may pop, lurch or hiccup. A short version of smooth.py: python3 tests/test_smooth.py"""
import math
import unittest

from smooth import Cat, Home, Watch, build, furnish, jolts, life


class Smooth(unittest.TestCase):
    def test_no_breaks(self):
        for seed in (3, 8):
            w = life(seed, 12)
            self.assertEqual((w.found[:3], w.kinks[:3]), ([], []), seed)

    def test_no_hiccups_at_sixty_frames(self):
        for seed in (1, 2, 5):
            self.assertEqual(jolts(seed, 30)[:3], [], seed)

    def test_legs_keep_their_length(self):
        far = [0]

        class Eye(Watch):
            def step(self, cursor, buttons=0, dt=1 / 60):
                super().step(cursor, buttons, dt)
                prims = build(self.c)["prims"]
                far[0] = max([far[0]] + [math.dist(prims[i][0], prims[i + 4][2]) for i in (3, 4, 5, 6)])

        for seed in (1012, 1016, 1050):              # these once pulled a leg out to ten times its length
            life(seed, 20, 60, Eye)
        self.assertLess(far[0], 52)

    def test_stays_within_its_walls(self):
        worst = high = 0
        for seed in (0, 4, 5):
            c = Cat(seed)
            for _ in range(30):
                c.update(1 / 60, (300, 400), 0)
            c.send_home(Home(*furnish(0, 1600, 900, .5, 1)))
            c.home.first = ["nap", "nap"]
            for _ in range(60 * 130):
                c.update(1 / 60, (5, 5), 0)
                if c.home.behind:
                    ends = [e for a, q, b, w in build(c)["prims"] for e in ((a, q), (b, w))]
                    worst = max([worst] + [abs(c.x - c.home.house + p[0]) + r for p, r in ends])
                    high = max([high] + [c.home.floor - c.y + p[1] + r for p, r in ends])
        self.assertLess(worst, 44)                   # half the width of the house, with its ink line
        self.assertLess(high, 70)                    # and nothing sticks out of the roof


if __name__ == "__main__":
    unittest.main()
