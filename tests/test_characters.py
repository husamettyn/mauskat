"""Checks the character files. For one file: python3 tests/test_characters.py characters/name.json"""
import copy
import glob
import json
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from mauskat.characters import DEFAULT, NATURAL, load, load_all, pack, parse, slugify, surprise
from mauskat.engine import Cat
from mauskat.rig import SPECIES, build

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
                for a, ra, b, rb in build(cat, c["shape"], c["species"])["prims"]:
                    self.assertTrue(all(abs(v) < 110 for v in (*a, ra, *b, rb)), c["slug"])

    def test_every_animal_has_a_voice(self):
        """Each other animal answers clicks and calls with its own recordings, and they are credited."""
        audio = os.path.join(ROOT, "mauskat", "audio")
        with open(os.path.join(audio, "CREDITS.md"), encoding="utf-8") as f:
            credits = f.read()
        for species in SPECIES:
            if species != "cat":
                for kind in ("meow", "chirp"):
                    self.assertTrue(os.path.exists(os.path.join(audio, f"{species}-{kind}-1.wav")), (species, kind))
                self.assertIn(f"- {species}:", credits)
        self.assertEqual(parse("sample", dict(name="Ayı", motto="Too big.", author="husamettyn", species="bear",
                                              colors=load_all()[DEFAULT]["colors"]))[1][:1], ["species: must be one of " + ", ".join(SPECIES)])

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

    def test_files_survive_the_maker(self):
        """Opening a cat and saving it unchanged gives the same cat."""
        for slug, c in load_all().items():
            again, errors = parse(slug, json.loads(json.dumps(pack(c))))
            self.assertEqual((again, errors), (c, []))

    def test_every_surprise_can_be_saved(self):
        for seed in range(400):
            colors, shape, pattern = surprise(random.Random(seed))
            self.assertEqual(parse("sample", dict(name="Sample", motto="One line.", author="local", colors=colors, shape=shape, pattern=pattern))[1], [], seed)
        self.assertEqual(len({c["fur"] + c["mark"] for c in NATURAL["coats"]}), len(NATURAL["coats"]))

    def test_names_become_file_names(self):
        for name, slug in {"Fındık": "findik", "Paşa": "pasa", "İnci": "inci", "Mr. Müezza 2": "mr-muezza-2", "42 cats": "cats", "ğ" * 30: "g" * 24,
                           "a" * 23 + " b": "a" * 23, "!!": ""}.items():
            self.assertEqual(slugify(name), slug)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        failed = False
        for f in sys.argv[1:]:
            errors = load(f)[1]
            failed |= bool(errors)
            print(f"{f}: {'ok' if not errors else ''}", *(f"  - {e}" for e in errors), sep="\n" if errors else "")
        sys.exit(failed)
    unittest.main()
