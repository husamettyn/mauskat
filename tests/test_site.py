"""The JavaScript engine on the site must match the Python engine on the desktop. Needs Node."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "site")]
from transpile import convert
from mauskat.characters import load_all
from mauskat.engine import LEFT, MIDDLE, RIGHT, Cat
from mauskat.home import Home, furnish
from mauskat.rig import SPECIES, build
from mauskat.yarn import Yarn

# (frames, dx, dy, buttons)
PLAN = [(40, 6, 0, 0), (90, 0, 0, 0), (8, -7, 0, 0), (60, 0, 0, 0), (50, -14, 3, 0), (30, 0, -8, 0), (80, 0, 0, 0), (6, 0, 0, LEFT),
        (50, 0, 0, 0), (6, 0, 0, RIGHT), (100, 0, 0, 0), (6, 0, 0, MIDDLE), (70, 0, 0, 0), (60, 9, -5, LEFT), (150, 0, 0, LEFT),
        (60, 0, 0, 0)] + [(5, 24 * (-1) ** i, 0, 0) for i in range(9)] + [(600, 0, 0, 0), (40, 5, 5, 0)]
ROLL = PLAN[:2] + [(1, 0, 0, 0, 1)] + [(4, 0, 0, 0)] * 22 + PLAN[2:]      # a fifth 1: the wheel turns (a roll)


class Flat:
    """The same 'random' sequence in both languages."""
    n = 0

    def random(self):
        self.n = (self.n * 73 + 41) % 101
        return self.n / 101

    def uniform(self, a, b):
        return a + (b - a) * self.random()


def numbers(cat, shape):
    g = build(cat, shape)
    out = [cat.x, cat.y, *g["neck"], *g["axis"], *g["shadow"], *(cat.p[k] for k in sorted(cat.p))]
    for a, ra, b, rb in g["prims"]:
        out += [*a, ra, *b, rb]
    return out


@unittest.skipUnless(shutil.which("node"), "node not found")
class Parity(unittest.TestCase):
    def test_same_cat(self):
        shape = load_all()["pamuk"]["shape"]
        cat, rows, x, y = Cat(), [], 400, 300
        cat.rng, cat.nap_after = Flat(), 5
        for n, dx, dy, b in PLAN:
            for _ in range(n):
                x, y = x + dx, y + dy
                cat.update(1 / 60, (x, y), b)
            rows.append([cat.mode, numbers(cat, shape)])
        cat.yarn = Yarn(x + 150, y, [0, 0, 1600, 900])
        for i in range(240):
            for j in range(5):
                x += 9 if i < 10 else 0
                cat.update(1 / 60, (x, y), 0)
            rows.append([cat.mode, numbers(cat, shape) + [cat.yarn.x, cat.yarn.y]])
        cat.scroll()
        cat.yarn.leaving = True
        cat.send_home(Home(*furnish(0, 1600, 900, .75, 1)))
        cat.home.first = ["nap", "play", "eat"]
        for i in range(200):                                      # 200 s of home life with a stroke in the middle
            if i in (30, 70, 71, 110):                            # the taskbar moves, even while it sleeps in its house
                cat.home.fit(*furnish(0, 1600, 900 - i % 40, .2 + (i % 7) / 10, 1))
            if i in (90, 150):                                    # in the middle of everything: come, and off you go again
                cat.call()
                cat.send_home(Home(*furnish(0, 1600, 880, .5, 1)))
            if i == 120:
                cat.grow = 1.4
            if i % 23 == 0:
                cat.trick("meow")
            for j in range(60):
                hand = (cat.x + 20 * ((j // 6) % 2), cat.y - 30) if 40 < i < 46 else (10, 10)
                cat.update(1 / 60, hand, 0)
            rows.append([cat.mode, numbers(cat, shape)])
        js = convert(*(os.path.join(ROOT, "mauskat", f) for f in ("engine.py", "yarn.py", "home.py", "rig.py"))) + """
const {plan, shape} = JSON.parse(require('fs').readFileSync(0, 'utf8')), {Cat, Home, Yarn, furnish, build} = globalThis.Engine;
const c = new Cat(); c.nap_after = 5; let n = 0, x = 400, y = 300;
c.rng = {random() { n = (n * 73 + 41) % 101; return n / 101; }, uniform(a, b) { return a + (b - a) * this.random(); }};
const out = [];
function snap() {
  const g = build(c, shape), r = [c.x, c.y, ...g.neck, ...g.axis, ...g.shadow, ...Object.keys(c.p).sort().map(k => c.p[k])];
  for (const [a, ra, b, rb] of g.prims) r.push(...a, ra, ...b, rb);
  if (c.yarn) r.push(c.yarn.x, c.yarn.y);
  out.push([c.mode, r]);
}
for (const [k, dx, dy, b] of plan) {
  for (let i = 0; i < k; i++) { x += dx; y += dy; c.update(1 / 60, [x, y], b); }
  snap();
}
c.yarn = new Yarn(x + 150, y, [0, 0, 1600, 900]);
for (let i = 0; i < 240; i++) {
  for (let j = 0; j < 5; j++) { x += i < 10 ? 9 : 0; c.update(1 / 60, [x, y], 0); }
  snap();
}
c.scroll();
c.yarn.leaving = true;
c.send_home(new Home(...furnish(0, 1600, 900, .75, 1)));
c.home.first = ['nap', 'play', 'eat'];
for (let i = 0; i < 200; i++) {
  if ([30, 70, 71, 110].includes(i)) c.home.fit(...furnish(0, 1600, 900 - i % 40, .2 + (i % 7) / 10, 1));
  if (i === 90 || i === 150) { c.call(); c.send_home(new Home(...furnish(0, 1600, 880, .5, 1))); }
  if (i === 120) c.grow = 1.4;
  if (i % 23 === 0) c.trick('meow');
  for (let j = 0; j < 60; j++) c.update(1 / 60, 40 < i && i < 46 ? [c.x + 20 * (Math.floor(j / 6) % 2), c.y - 30] : [10, 10], 0);
  snap();
}
console.log(JSON.stringify(out));"""
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js)
        try:
            r = subprocess.run(["node", f.name], input=json.dumps(dict(plan=PLAN, shape=shape)), capture_output=True, text=True)
        finally:
            os.remove(f.name)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        got, seen = json.loads(r.stdout), set()
        for i, ((m1, a), (m2, b)) in enumerate(zip(rows, got)):
            self.assertEqual(m1, m2, i)
            self.assertLess(max(abs(p - q) for p, q in zip(a, b)), 1e-5, i)
            seen.add(m1)
        self.assertTrue({"sit", "run", "carry", "nap", "eat"} <= seen, seen)

    def test_same_animals(self):
        """Every other animal's body comes out the same on the site: hops, flippers, wings and wagging tails."""
        js = convert(*(os.path.join(ROOT, "mauskat", f) for f in ("engine.py", "yarn.py", "home.py", "rig.py"))) + """
const {plan, shape, kinds} = JSON.parse(require('fs').readFileSync(0, 'utf8')), {Cat, build} = globalThis.Engine;
const all = {};
for (const kind of kinds) {
  const c = new Cat(); c.nap_after = 5; let n = 0, x = 400, y = 300;
  c.rng = {random() { n = (n * 73 + 41) % 101; return n / 101; }, uniform(a, b) { return a + (b - a) * this.random(); }};
  const out = all[kind] = [];
  for (const [k, dx, dy, b, roll] of plan) {
    if (roll) c.scroll();
    for (let i = 0; i < k; i++) { x += dx; y += dy; c.update(1 / 60, [x, y], b); }
    const g = build(c, shape, kind), r = [...g.neck, ...g.axis, ...g.shadow];
    for (const [a, ra, b2, rb] of g.prims) r.push(...a, ra, ...b2, rb);
    out.push(r);
  }
}
console.log(JSON.stringify(all));"""
        shape, kinds = load_all()["tekir"]["shape"], list(SPECIES)       # every animal rolled up into a ball, too
        with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
            f.write(js)
        try:
            r = subprocess.run(["node", f.name], input=json.dumps(dict(plan=ROLL, shape=shape, kinds=kinds)), capture_output=True, text=True)
        finally:
            os.remove(f.name)
        self.assertEqual(r.returncode, 0, r.stderr[-1500:])
        got = json.loads(r.stdout)
        for kind in kinds:
            cat, x, y = Cat(), 400, 300
            cat.rng, cat.nap_after = Flat(), 5
            for i, (n, dx, dy, b, *roll) in enumerate(ROLL):
                if roll:
                    cat.scroll()
                    self.assertEqual(cat.action, "roll")
                for _ in range(n):
                    x, y = x + dx, y + dy
                    cat.update(1 / 60, (x, y), b)
                g = build(cat, shape, kind)
                mine = [*g["neck"], *g["axis"], *g["shadow"]] + [v for a, ra, b2, rb in g["prims"] for v in (*a, ra, *b2, rb)]
                self.assertLess(max(abs(p - q) for p, q in zip(mine, got[kind][i])), 1e-5, (kind, i))


if __name__ == "__main__":
    unittest.main()
