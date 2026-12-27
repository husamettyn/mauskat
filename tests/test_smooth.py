"""Nothing may pop, lurch or hiccup. A short version of smooth.py: python3 tests/test_smooth.py"""
import unittest

from smooth import jolts, life


class Smooth(unittest.TestCase):
    def test_no_breaks(self):
        for seed in (3, 8):
            w = life(seed, 12)
            self.assertEqual((w.found[:3], w.kinks[:3]), ([], []), seed)

    def test_no_hiccups_at_sixty_frames(self):
        for seed in (1, 2, 5):
            self.assertEqual(jolts(seed, 30)[:3], [], seed)


if __name__ == "__main__":
    unittest.main()
