"""Nothing may pop, lurch or hiccup. A short version of smooth.py: python3 tests/test_smooth.py"""
import math
import unittest

from smooth import Watch, build, jolts, life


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


if __name__ == "__main__":
    unittest.main()
