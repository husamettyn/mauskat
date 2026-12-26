"""Karakter dosyalarını denetler. Tek dosya için: python3 tests/test_characters.py karakterler/adi.json"""
import copy
import glob
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from patimlec.characters import DEFAULT, load, load_all, parse
from patimlec.engine import Cat
from patimlec.rig import build

FILES = sorted(glob.glob(os.path.join(ROOT, "karakterler", "*")))


class T(unittest.TestCase):
    def test_every_file_is_valid(self):
        for f in FILES:
            with self.subTest(os.path.basename(f)):
                self.assertTrue(f.endswith(".json"), "bu klasöre yalnızca .json girer")
                self.assertEqual(load(f)[1], [])

    def test_names_are_unique(self):
        names = [c["ad"].casefold() for c in load_all().values()]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual(len(names), len(FILES))

    def test_bodies_hold_together(self):
        """Hiçbir biçim çizim karesinden taşmaz ya da sayı bozulması üretmez."""
        for c in load_all().values():
            cat = Cat(seed=1)
            for i in range(200):
                cat.update(1 / 60, (i * 6, 0))
                for a, ra, b, rb in build(cat, c["bicim"])["prims"]:
                    self.assertTrue(all(abs(v) < 110 for v in (*a, ra, *b, rb)), c["slug"])

    def test_bad_files_are_explained(self):
        with open(os.path.join(ROOT, "karakterler", DEFAULT + ".json"), encoding="utf-8") as f:
            good = json.load(f)
        self.assertEqual(parse("deneme", good)[1], [])
        for change in (lambda d: d["renkler"].update(tuy="turuncu"), lambda d: d.update(bicim={"bas": 9}), lambda d: d.update(ad="<b>"),
                       lambda d: d.update(yapan="iki kelime"), lambda d: d.update(fazla=1), lambda d: d.update(desen={"kuyruk_ucu": "mavi"}),
                       lambda d: d["renkler"].update(zemin=d["renkler"]["tuy"]), lambda d: d.update(bicim=[1])):
            bad = copy.deepcopy(good)
            change(bad)
            self.assertTrue(parse("deneme", bad)[1])
        self.assertTrue(parse("Büyük Harf", good)[1])


if __name__ == "__main__":
    if len(sys.argv) > 1:
        failed = False
        for f in sys.argv[1:]:
            errors = load(f)[1]
            failed |= bool(errors)
            print(f"{f}: {'tamam' if not errors else ''}", *(f"  - {e}" for e in errors), sep="\n" if errors else "")
        sys.exit(failed)
    unittest.main()
