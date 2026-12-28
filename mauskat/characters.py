"""Reads and checks character files. No Qt here: the site build and the CI checks use it too.

One character = characters/<slug>.json. Every field is described in CONTRIBUTING.md.
"""
import json
import os
import re
import unicodedata

from .rig import SPECIES, kind_of

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ("fur", "shade", "belly", "mark", "collar", "eyes", "stage")
EXTRA = {"patch": "mark", "eyes2": "eyes", "horn": "collar"}       # optional colours, and the one each of them follows when left out
SHAPE = {                        # field: (default, min, max)
    "head": (1, .85, 1.15), "body": (1, .85, 1.3),
    "ear_length": (1, .5, 1.8), "ear_width": (1, .7, 1.3), "ear_round": (0, 0, 1),
    "tail_length": (1, .2, 1.12), "tail_width": (1, .7, 1.6), "tail_fluff": (0, 0, 1),
}
PATTERN = {"stripes": (1, 0, 1), "spots": (0, 0, 1), "mask": (0, 0, 1), "socks": (1, 0, 1), "rings": (0, 0, 1),
           "patches": (0, 0, 1), "crown": (0, 0, 1), "points": (0, 0, 1)}
TIPS = ("none", "mark", "belly")
HEX = re.compile(r"#[0-9a-f]{6}\Z")
SLUG = re.compile(r"[a-z][a-z0-9-]{1,23}\Z")
DEFAULT = "tekir"

# Coats that real cats have. "Surprise me" picks from these, in the app and on the website.
NATURAL = dict(
    coats=[dict(fur="#eda257", belly="#fdeacb", mark="#bf6a2c", pattern=dict(rings=1)),                                              # ginger tabby
           dict(fur="#d98d4a", belly="#fff8ee", mark="#b06228", pattern=dict(rings=1, mask=.8)),                                     # ginger and white
           dict(fur="#a5835f", belly="#ead9be", mark="#4f3a29", pattern=dict(rings=1)),                                              # brown tabby
           dict(fur="#93795c", belly="#fbf6ec", mark="#463527", pattern=dict(rings=1, mask=.7)),                                     # brown tabby and white
           dict(fur="#b9bec4", belly="#f1f2f3", mark="#565c66", pattern=dict(rings=1)),                                              # silver tabby
           dict(fur="#7f8794", belly="#9aa1ad", mark="#5f6673", pattern=dict(stripes=0, socks=0, tail_tip="none")),                  # blue
           dict(fur="#858c98", belly="#fbf8f3", mark="#666d7a", pattern=dict(stripes=0, mask=.65, tail_tip="none")),                 # blue and white
           dict(fur="#3d3b42", belly="#55525b", mark="#2b2a30", pattern=dict(stripes=0, socks=0, tail_tip="none")),                  # black
           dict(fur="#3f3e46", belly="#fbf8f3", mark="#2c2b32", pattern=dict(stripes=0, mask=.62, tail_tip="belly")),                # tuxedo
           dict(fur="#6b4a38", belly="#8a6550", mark="#4d3326", pattern=dict(stripes=0, socks=0, tail_tip="none")),                  # chocolate
           dict(fur="#ecd3ad", belly="#fdf4e3", mark="#d8b27f", pattern=dict(rings=.6)),                                             # cream
           dict(fur="#fbf5ea", belly="#ffffff", mark="#e2914a", patch="#45393a", pattern=dict(stripes=0, patches=1)),                # calico
           dict(fur="#fbf6ee", belly="#ffffff", mark="#e9c08f", patch="#8b919c", pattern=dict(stripes=0, patches=1)),                # dilute calico
           dict(fur="#4a3c3a", belly="#6a5650", mark="#c9773c", patch="#e0a062", pattern=dict(stripes=0, socks=0, patches=.8)),      # tortoiseshell
           dict(fur="#fbf7f0", belly="#ffffff", mark="#c97a3e", pale=True, pattern=dict(stripes=0, crown=1, rings=.6)),              # Van, auburn
           dict(fur="#fbf7f0", belly="#ffffff", mark="#4a474f", pale=True, pattern=dict(stripes=0, crown=1)),                        # Van, black
           dict(fur="#f7f3ee", belly="#ffffff", mark="#d8d0ca", pale=True, pattern=dict(stripes=0, tail_tip="none")),                # white
           dict(fur="#ecdcc4", belly="#f8efe0", mark="#5a4136", pale=True, pattern=dict(stripes=0, socks=0, points=1)),              # seal point
           dict(fur="#eef0f0", belly="#fafafa", mark="#8a93a3", pale=True, pattern=dict(stripes=0, socks=0, points=1))],             # blue point
    eyes=["#8fae3f", "#a9b84a", "#c9c23a", "#e0a030", "#d98a2e", "#7fb069"], pale=["#3f9be6", "#3a93e8", "#5fb0e0"],
    collars=["#17807e", "#c8553d", "#f0b429", "#d64f73", "#3f7fbf", "#5b8c4a", "#8a4f9d"],
    stages=["#14706e", "#2f6ba8", "#e0a21c", "#8c2a3a", "#8fcfca"])


def folder():
    """The folder at the repository root, or the copy inside a packaged app."""
    for p in (os.path.join(HERE, "characters"), os.path.join(os.path.dirname(HERE), "characters")):
        if os.path.isdir(p):
            return p
    raise RuntimeError("characters folder not found")


def rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def distance(a, b):
    """Rough perceptual colour distance, 0..1."""
    return sum(w * (x - y) ** 2 for w, x, y in zip((.3, .59, .11), rgb(a), rgb(b))) ** .5


def darker(colour, by=.84):
    return "#" + "".join(f"{round(255 * v * by):02x}" for v in rgb(colour))


def finish(colors):
    """Fills in what nobody has to choose: the shaded side of the fur, and a website stage the cat stands out from."""
    out = dict(colors, shade=darker(colors["fur"]))
    if distance(out["fur"], out.get("stage") or out["fur"]) < .16:
        out["stage"] = max(NATURAL["stages"], key=lambda s: distance(s, out["fur"]))
    return out


def surprise(rng):
    """(colors, shape, pattern) of a cat that could sit on any wall."""
    coat = rng.choice(NATURAL["coats"])
    def eye(kind):                       # only eyes that show on this fur
        return rng.choice([c for c in NATURAL[kind] if distance(c, coat["fur"]) > .16])
    eyes = eye("pale" if coat.get("pale") and rng.random() < .8 else "eyes")
    colors = {k: v for k, v in coat.items() if k not in ("pattern", "pale")}
    collar = rng.choice([c for c in NATURAL["collars"] if distance(c, coat["fur"]) > .2])
    colors.update(eyes=eyes, eyes2=eye("eyes") if coat.get("pale") and rng.random() < .3 else eyes, collar=collar)
    colors.setdefault("patch", colors["mark"])
    shape = {k: round(std + (rng.uniform(lo, hi) - std) * .4, 2) for k, (std, lo, hi) in SHAPE.items()}
    shape.update(ear_length=round(rng.uniform(.8, 1.15), 2), tail_length=round(rng.uniform(.85, 1.08), 2), ear_round=round(rng.uniform(0, .4), 2),
                 tail_fluff=round(max(0.0, rng.uniform(-1, 1)), 2))
    pattern = dict({k: v[0] for k, v in PATTERN.items()}, tail_tip="mark")
    pattern.update(coat["pattern"])
    return finish(colors), shape, pattern


def slugify(name):
    """A file name from any name, Turkish and accented letters included."""
    plain = unicodedata.normalize("NFD", name.lower().replace("\u0131", "i"))
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return re.sub(r"^[-0-9]+|-+$", "", re.sub(r"[^a-z0-9]+", "-", plain))[:24].rstrip("-")


def pack(c):
    """The other way round from parse(): what goes into the file, without everything that is at its default."""
    colors = {k: v for k, v in c["colors"].items() if k not in EXTRA or v != c["colors"][EXTRA[k]]}
    out = dict(name=c["name"], motto=c["motto"], author=c["author"])
    if c["species"] != "cat":
        out["species"] = c["species"]
    out["colors"] = colors
    for name, spec in (("shape", SHAPE), ("pattern", PATTERN)):
        changed = {k: round(c[name][k], 2) for k in spec if abs(c[name][k] - spec[k][0]) > .004}
        if name == "pattern" and c[name]["tail_tip"] != "mark":
            changed["tail_tip"] = c[name]["tail_tip"]
        if changed:
            out[name] = changed
    return out


def text(c):
    return json.dumps(pack(c), ensure_ascii=False, indent=2) + "\n"


def _numbers(d, spec, where, errors):
    out = {}
    if not isinstance(d, dict):
        errors.append(f"{where}: must be an object")
        return {k: v[0] for k, v in spec.items()}
    for k, (std, lo, hi) in spec.items():
        v = d.get(k, std)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            errors.append(f"{where}.{k}: must be a number from {lo} to {hi} (got {v!r})")
            v = std
        out[k] = v
    return out


def parse(slug, raw):
    """Returns (character, errors). Every field of the character is filled in with its default."""
    errors = []
    if not SLUG.match(slug):
        errors.append(f"file name: lowercase letters, digits and dashes, 2-24 characters ({slug!r})")
    if not isinstance(raw, dict):
        return None, ["the file must be a JSON object"]
    errors += [f"unknown field: {k}" for k in raw if k not in ("name", "motto", "author", "species", "colors", "shape", "pattern")]
    c = {"slug": slug, "species": raw.get("species", "cat")}
    if c["species"] not in SPECIES:
        errors.append(f"species: must be one of {', '.join(SPECIES)}")
        c["species"] = "cat"
    for k, hi in (("name", 16), ("motto", 48), ("author", 39)):
        v = raw.get(k)
        if not isinstance(v, str) or not v.strip() or len(v) > hi or any(x in v for x in "<>\n\r"):
            errors.append(f"{k}: must be plain text, 1-{hi} characters")
            v = slug
        c[k] = v.strip()
    if not re.match(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\Z", c["author"]):
        errors.append("author: must be your GitHub user name")
    colors = raw.get("colors") if isinstance(raw.get("colors"), dict) else {}
    c["colors"] = {}
    for k in (*COLORS, *EXTRA):
        v = colors.get(k, c["colors"][EXTRA[k]] if k in EXTRA else None)
        if not isinstance(v, str) or not HEX.match(v.lower()):
            errors.append(f"colors.{k}: must look like #rrggbb (got {v!r})")
            v = "#888888"
        c["colors"][k] = v.lower()
    c["shape"] = _numbers(raw.get("shape", {}), SHAPE, "shape", errors)
    pattern = raw.get("pattern", {})
    c["pattern"] = _numbers(pattern, PATTERN, "pattern", errors)
    tip = pattern.get("tail_tip", "mark") if isinstance(pattern, dict) else "mark"
    if tip not in TIPS:
        errors.append(f"pattern.tail_tip: must be one of {', '.join(TIPS)}")
        tip = "mark"
    c["pattern"]["tail_tip"] = tip
    for name, got, known in (("colors", colors, (*COLORS, *EXTRA)), ("shape", raw.get("shape"), SHAPE),
                             ("pattern", pattern, (*PATTERN, "tail_tip"))):
        if isinstance(got, dict):
            errors += [f"{name}: unknown field {k}" for k in got if k not in known]
    if not errors:
        r = c["colors"]
        if distance(r["fur"], r["stage"]) < .12:
            errors.append("colors.stage is too close to the fur: the character disappears into its stage")
        if distance(r["fur"], r["collar"]) < .1:
            errors.append("colors.collar is too close to the fur: the collar cannot be seen")
        if distance(r["eyes"], r["fur"]) < .15:
            errors.append("colors.eyes is too close to the fur: the eyes cannot be seen")
    return c, errors


def load(path):
    slug = os.path.splitext(os.path.basename(path))[0]
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        return None, [f"cannot be read: {e}"]
    return parse(slug, raw)


def load_all(*extra):
    """Tekir first, the other cats by name, then the other animals. A broken file is skipped so it can never stop the app."""
    out = {}
    for d in (folder(), *extra):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                c, errors = load(os.path.join(d, f))
                if c and not errors:
                    out.setdefault(c["slug"], c)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != DEFAULT, kv[1]["species"] != "cat", kv[1]["name"])))


def uniforms(c):
    """Shape and pattern numbers in the layout the shader expects."""
    b, d, k = c["shape"], c["pattern"], kind_of(c.get("species", "cat"))
    return dict(kind=(k["snout"], k["beak"], k["whisk"], 1 if k["droop"] or k["ear"] < .5 else 0), shape=(b["head"], b["ear_length"], b["ear_width"], b["tail_length"]),
                pat=(d["stripes"], d["spots"], d["mask"], d["socks"]),
                pat2=(d["rings"], TIPS.index(d["tail_tip"]), 1, 4), pat3=(d["patches"], d["crown"], d["points"], 0))
