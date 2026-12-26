"""Checks the character files. For one file: python3 tests/test_characters.py characters/name.json"""
import copy
import glob
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pounceling.characters import DEFAULT, load, load_all, parse
from pounceling.engine import Cat
from pounceling.rig import build

FILES = sorted(glob.glob(os.path.join(ROOT, "characters", "*")))


class T(unittest.TestCase):
    def test_every_file_is_valid(self):
        for f in FILES:
            with self.subTest(os.path.basename(f)):
                self.assertTrue(f.endswith(".json"), "only .json files belong in this folder")
                self.assertEqual(load(f)[1], [])

    def test_names_are_unique(self):
        names = [c["name"].casefold() for c in load_all().values()]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), len(FILES))

    def test_bodies_hold_together(self):
        """No shape spills out of the drawing square or produces broken numbers."""
        for c in load_all().values():
            cat = Cat(seed=1)
            for i in range(200):
                cat.update(1 / 60, (i * 6, 0))
                for a, ra, b, rb in build(cat, c["shape"])["prims"]:
                    self.assertTrue(all(abs(v) < 110 for v in (*a, ra, *b, rb)), c["slug"])

    def test_bad_files_are_explained(self):
        with open(os.path.join(ROOT, "characters", DEFAULT + ".json"), encoding="utf-8") as f:
            good = json.load(f)
        self.assertEqual(parse("sample", good)[1], [])
        for change in (lambda d: d["colors"].update(fur="orange"), lambda d: d.update(shape={"head": 9}), lambda d: d.update(name="<b>"),
                       lambda d: d.update(author="two words"), lambda d: d.update(extra=1), lambda d: d.update(pattern={"tail_tip": "blue"}),
                       lambda d: d["colors"].update(stage=d["colors"]["fur"]), lambda d: d.update(shape=[1])):
            bad = copy.deepcopy(good)
            change(bad)
            self.assertTrue(parse("sample", bad)[1])
        self.assertTrue(parse("Capital Letters", good)[1])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        failed = False
        for f in sys.argv[1:]:
            errors = load(f)[1]
            failed |= bool(errors)
            print(f"{f}: {'ok' if not errors else ''}", *(f"  - {e}" for e in errors), sep="\n" if errors else "")
        sys.exit(failed)
    unittest.main()
