"""Plays the cat's sounds: never the same take twice in a row, and quieter the more often you click.

The cat's takes in audio/ are synthesised by tools/make_sounds.py. The other animals' voices (audio/<species>-<kind>-n.wav)
are cut from real recordings by tools/voices.py; paws and food sound the same for everyone.
"""
import glob
import math
import os
import random
import time

CHANNELS = {"paws": ("swat",), "voice": ("chirp", "meow", "yawn", "dizzy"), "purr": ("purr",), "food": ("crunch",)}
CHANNEL = {kind: name for name, kinds in CHANNELS.items() for kind in kinds}
CLICKED = ("swat", "chirp")          # answers to a mouse button: these wear out
SPECIES = ("dog", "fox", "rabbit", "sealion", "penguin")


class Chooser:
    """Decides which take plays and how loud. Knows nothing about Qt."""

    def __init__(self, takes, rng=None):
        self.takes, self.rng = takes, rng or random.Random()
        self.recent = {k: [] for k in takes}
        self.tired, self.then = 0.0, 0.0

    def pick(self, kind, now, hush=True):
        """Returns (take, gain) or None for a deliberately silent one."""
        r, gain = self.rng, self.rng.uniform(.6, 1.0)
        if kind.split("-")[-1] in CLICKED:
            self.tired = self.tired * math.exp(-(now - self.then) / 14) + 1
            self.then = now
            if hush:
                gain /= 1 + .8 * (self.tired - 1)
                if self.tired > 3 and r.random() < .5:
                    return None
        if not self.takes.get(kind):
            return None                  # a rabbit does not purr
        old = self.recent[kind]
        take = r.choice([t for t in self.takes[kind] if t not in old] or self.takes[kind])
        self.recent[kind] = (old + [take])[-min(3, len(self.takes[kind]) - 1):]
        return take, gain


def takes():
    here = os.path.join(os.path.dirname(os.path.abspath(__file__)), "audio")
    out = {k: sorted(glob.glob(os.path.join(here, k + "-[0-9]*.wav"))) for k in CHANNEL}
    for s in SPECIES:
        for k in CHANNELS["voice"] + CHANNELS["purr"]:
            out[f"{s}-{k}"] = sorted(glob.glob(os.path.join(here, f"{s}-{k}-[0-9]*.wav")))
    return out


def voice(kind, species):
    """The take kind for an animal: its own voice, the cat's paws and food."""
    return f"{species}-{kind}" if species in SPECIES and CHANNEL.get(kind) in ("voice", "purr") else kind


class Player:
    def __init__(self):
        self.chooser, self.fx = Chooser(takes()), {}

    def play(self, kind, volume, hush=True):
        """volume: 0..1, master times channel."""
        got = self.chooser.pick(kind, time.monotonic(), hush) if volume > 0 else None
        if not got:
            return
        path, gain = got
        e = self.fx.get(path)
        if e is None:
            # Qt Multimedia costs about 70 MB and half a second, so it loads with the first sound
            from PySide6.QtCore import QUrl
            from PySide6.QtMultimedia import QSoundEffect
            e = self.fx[path] = QSoundEffect()
            e.statusChanged.connect(lambda e=e: e.isLoaded() and e.property("wanted") and (e.setProperty("wanted", False), e.play()))
            e.setProperty("wanted", True)
            e.setVolume(volume * gain)
            e.setSource(QUrl.fromLocalFile(path))
            return
        e.setVolume(volume * gain)
        if e.isLoaded():
            e.play()
        else:
            e.setProperty("wanted", True)
