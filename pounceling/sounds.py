"""Synthesises the sounds in code (no recordings) and writes WAV files to the cache."""
import array
import math
import os
import random
import wave

RATE = 32000


def _env(t, d, a=.02, r=.1):
    return min(1, t / a) * min(1, max(0, d - t) / r)


def _voice(dur, pitch, formant, breath=.02, seed=1):
    """Sawtooth-like source plus two moving resonances."""
    rng, out, ph = random.Random(seed), [], 0.0
    for i in range(int(dur * RATE)):
        t = i / RATE
        q = t / dur
        f0 = pitch(q) * (1 + .012 * math.sin(t * 38))
        ph += f0 / RATE
        f1, f2 = formant(q)
        v = 0.0
        for h in range(1, 15):
            f = f0 * h
            g = math.exp(-((f - f1) / 260) ** 2) + .55 * math.exp(-((f - f2) / 380) ** 2) + .07 / h
            v += g * math.sin(math.tau * ph * h)
        out.append((v * .5 + rng.uniform(-breath, breath)) * _env(t, dur, .05, .16))
    return out


def _meow():
    return _voice(.62, lambda q: 520 + 210 * math.sin(math.pi * min(1, q * 1.25)) - 90 * q,
                  lambda q: (560 + 620 * math.sin(math.pi * q), 2300 - 900 * q))


def _chirp():
    return _voice(.2, lambda q: 560 + 420 * q, lambda q: (800 + 500 * q, 2200), seed=2)


def _yawn():
    return _voice(.95, lambda q: 470 - 190 * q, lambda q: (950 - 450 * q, 1900 - 500 * q), .05, 3)


def _swat():
    rng, out, lp = random.Random(4), [], 0.0
    for i in range(int(.16 * RATE)):
        t = i / RATE
        lp += (rng.uniform(-1, 1) - lp) * (.08 + .3 * math.sin(math.pi * t / .16))
        out.append(lp * math.sin(math.pi * t / .16) * .8 + .35 * math.sin(math.tau * 150 * t) * math.exp(-t * 45))
    return out


def _dizzy():
    return [.3 * math.sin(math.tau * (620 * t + 9 * math.sin(t * 24))) * _env(t, .8, .02, .4)
            for t in (i / RATE for i in range(int(.8 * RATE)))]


def _purr():
    rng, out, lp = random.Random(5), [], 0.0
    d = 1.3
    for i in range(int(d * RATE)):
        t = i / RATE
        lp += (rng.uniform(-1, 1) - lp) * .035
        out.append(lp * (.5 + .5 * math.sin(math.tau * 25 * t)) ** 2 * math.sin(math.pi * t / d) * 1.4)
    return out


def _crunch():
    rng, out, lp = random.Random(6), [], 0.0
    for i in range(int(.13 * RATE)):
        t = i / RATE
        grain = 1.0 if rng.random() < .05 else .25
        lp += (rng.uniform(-1, 1) * grain - lp) * .42
        out.append(lp * (math.exp(-t * 34) + .7 * math.exp(-abs(t - .06) * 60)))
    return out


MAKERS = {"meow": _meow, "chirp": _chirp, "yawn": _yawn, "swat": _swat, "dizzy": _dizzy, "purr": _purr, "crunch": _crunch}
LEVEL = {"meow": .75, "chirp": .5, "yawn": .5, "swat": .45, "dizzy": .4, "purr": .35, "crunch": .16}


def ensure(folder):
    os.makedirs(folder, exist_ok=True)
    paths = {}
    for name, make in MAKERS.items():
        path = os.path.join(folder, f"v1-{name}.wav")
        if not os.path.exists(path):
            data = make()
            k = LEVEL[name] * 32000 / max(abs(v) for v in data)
            with wave.open(path + ".tmp", "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(RATE)
                f.writeframes(array.array("h", (int(v * k) for v in data)).tobytes())
            os.replace(path + ".tmp", path)
        paths[name] = path
    return paths


class Player:
    def __init__(self, folder):
        self.paths, self.fx, self.waiting = ensure(folder), None, set()

    def _load(self):
        # Qt Multimedia (FFmpeg) costs about 70 MB and half a second, so it loads with the first sound
        from PySide6.QtCore import QUrl
        from PySide6.QtMultimedia import QSoundEffect
        self.fx = {}
        for name, path in self.paths.items():
            e = QSoundEffect()
            e.statusChanged.connect(lambda e=e, n=name: self._ready(e, n))
            e.setSource(QUrl.fromLocalFile(path))
            self.fx[name] = e

    def _ready(self, e, name):
        if e.isLoaded() and name in self.waiting:
            self.waiting.discard(name)
            e.play()

    def play(self, name, volume):
        if volume <= 0:
            return
        if self.fx is None:
            self._load()
        e = self.fx.get(name)
        if e:
            e.setVolume(volume)
            if e.isLoaded():
                e.play()
            else:
                self.waiting.add(name)
