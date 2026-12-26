"""Reads and checks character files. No Qt here: the site build and the CI checks use it too.

One character = characters/<slug>.json. Every field is described in CONTRIBUTING.md.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ("fur", "shade", "belly", "mark", "collar", "eyes", "stage")
SHAPE = {                        # field: (default, min, max)
    "head": (1, .85, 1.15), "body": (1, .85, 1.3),
    "ear_length": (1, .5, 1.8), "ear_width": (1, .7, 1.3), "ear_round": (0, 0, 1),
    "tail_length": (1, .2, 1.12), "tail_width": (1, .7, 1.6), "tail_fluff": (0, 0, 1),
}
PATTERN = {"stripes": (1, 0, 1), "spots": (0, 0, 1), "mask": (0, 0, 1), "socks": (1, 0, 1), "rings": (0, 0, 1)}
TIPS = ("none", "mark", "belly")
HEX = re.compile(r"#[0-9a-f]{6}\Z")
SLUG = re.compile(r"[a-z][a-z0-9-]{1,23}\Z")
DEFAULT = "apricot"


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
    errors += [f"unknown field: {k}" for k in raw if k not in ("name", "motto", "author", "colors", "shape", "pattern")]
    c = {"slug": slug}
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
    for k in COLORS:
        v = colors.get(k)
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
    for name, got, known in (("colors", colors, COLORS), ("shape", raw.get("shape"), SHAPE),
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
    """Apricot first, the rest by name. A broken file is skipped so it can never stop the app from starting."""
    out = {}
    for d in (folder(), *extra):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                c, errors = load(os.path.join(d, f))
                if c and not errors:
                    out.setdefault(c["slug"], c)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != DEFAULT, kv[1]["name"])))


def uniforms(c):
    """Shape and pattern numbers in the layout the shader expects."""
    b, d = c["shape"], c["pattern"]
    return dict(shape=(b["head"], b["ear_length"], b["ear_width"], b["tail_length"]),
                pat=(d["stripes"], d["spots"], d["mask"], d["socks"]),
                pat2=(d["rings"], TIPS.index(d["tail_tip"]), 1, 4))
