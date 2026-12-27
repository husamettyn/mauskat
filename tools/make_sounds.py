"""Synthesises every sound of the cat into pounceling/audio. No recordings are used. Needs numpy.

python3 tools/make_sounds.py
"""
import os
import wave

import numpy as np

RATE = 32000
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pounceling", "audio")


def axis(sec):
    return np.arange(int(sec * RATE)) / RATE


def fade(x, a=.004, r=.03):
    n, i, o = len(x), int(a * RATE), int(r * RATE)
    env = np.ones(n)
    env[:i] = np.sin(np.linspace(0, np.pi / 2, i)) ** 2
    env[n - o:] = np.cos(np.linspace(0, np.pi / 2, o)) ** 2
    return x * env


def band(noise, lo, hi, soft=.35):
    """Noise between two frequencies with soft edges."""
    f = np.fft.rfft(noise)
    q = np.log2(np.maximum(np.fft.rfftfreq(len(noise), 1 / RATE), 1))
    f *= 1 / (1 + np.exp(-(q - np.log2(lo)) / soft * 4)) / (1 + np.exp((q - np.log2(hi)) / soft * 4))
    return np.fft.irfft(f, len(noise))


def curve(points, n):
    """Smooth curve through (position 0..1, value) points."""
    x, y = zip(*points)
    out = np.interp(np.linspace(0, 1, n), x, y)
    k = max(3, n // 14)
    return np.convolve(np.pad(out, k, mode="edge"), np.hanning(k) / np.hanning(k).sum(), "same")[k:-k]


def voice(rng, sec, pitch, f1, f2, breath=.04, trill=0.0, loud=((0, .2), (.18, 1), (.7, .8), (1, .15))):
    """A small throat: harmonics of a moving pitch, shaped by three moving resonances."""
    t = axis(sec)
    n = len(t)
    f0 = curve(pitch, n) * (1 + .012 * np.sin(t * 2 * np.pi * rng.uniform(5, 7)) + .006 * curve([(i / 20, rng.normal()) for i in range(21)], n))
    a, b = curve(f1, n), curve(f2, n)
    phase = 2 * np.pi * np.cumsum(f0) / RATE
    out = np.zeros(n)
    for h in range(1, 26):
        f = f0 * h
        gain = np.exp(-((f - a) / (90 + .16 * a)) ** 2) + .5 * np.exp(-((f - b) / (130 + .11 * b)) ** 2) \
            + .16 * np.exp(-((f - 3400) / 500) ** 2) + .05 / h
        out += gain * np.sin(phase * h + h * h * .7) * (f < RATE * .45)
    out += breath * band(rng.normal(size=n), 900, 5200) * 3
    if trill:
        out *= 1 - trill * (.5 + .5 * np.sin(2 * np.pi * 27 * t))
    return fade(out * curve(loud, n), .02, .05)


def pat(rng):
    """A soft paw on a mat."""
    t = axis(.17)
    top = rng.uniform(120, 185)
    thump = np.sin(2 * np.pi * (top * t - top * 1.1 * t * t)) * np.exp(-t * rng.uniform(34, 48))
    felt = band(rng.normal(size=len(t)), 180, rng.uniform(700, 1500)) * np.exp(-t * rng.uniform(55, 85))
    return fade(thump + felt * rng.uniform(1.6, 2.6), .0015)


def double_pat(rng):
    a, b = pat(rng), pat(rng) * rng.uniform(.45, .7)
    out = np.zeros(len(a) + int(.085 * RATE))
    out[:len(a)] += a
    out[-len(b):] += b
    return out


def brush(rng):
    """Fur sliding past, nearly nothing."""
    t = axis(rng.uniform(.13, .2))
    x = band(rng.normal(size=len(t)), rng.uniform(900, 1400), rng.uniform(3000, 4600))
    return fade(x * np.sin(np.pi * t / t[-1]) ** 2, .01)


def bell(rng):
    """The collar bell gives one small tinkle."""
    t = axis(.5)
    base, out = rng.uniform(2300, 2900), np.zeros(int(.5 * RATE))
    for shift, loud in ((0, 1), (rng.uniform(.05, .08), .55)):
        k = int(shift * RATE)
        s = np.arange(len(t) - k) / RATE
        for ratio, g, d in ((1, 1, 13), (1.51, .55, 17), (2.27, .3, 25), (2.94, .16, 34)):
            out[k:] += loud * g * np.sin(2 * np.pi * base * ratio * s) * np.exp(-s * d)
    return fade(out, .002, .1)


def purr(rng):
    """25 beats a second, breathing in and out."""
    sec = rng.uniform(1.7, 2.3)
    t = axis(sec)
    rate = rng.uniform(23, 27)
    beat = (.5 + .5 * np.cos(2 * np.pi * rate * t)) ** 4
    body = band(rng.normal(size=len(t)), 60, 420) + .25 * band(rng.normal(size=len(t)), 500, 1500)
    breath = .55 + .45 * np.sin(np.pi * (2 * t / sec - .5)) ** 2
    return fade(body * (.12 + beat) * breath, .25, .35)


def crunch(rng):
    """Two or three bits of kibble breaking."""
    t = axis(.16)
    out = np.zeros(len(t))
    for _ in range(rng.integers(3, 6)):
        k = rng.integers(0, int(.09 * RATE))
        s = np.arange(len(t) - k) / RATE
        out[k:] += band(rng.normal(size=len(t)), 700, rng.uniform(2200, 4200))[k:] * np.exp(-s * rng.uniform(90, 200)) * rng.uniform(.4, 1)
    return fade(out, .001)


def woozy(rng):
    t = axis(.9)
    base = rng.uniform(420, 560)
    return fade(np.sin(2 * np.pi * np.cumsum(base * (1 - .3 * t) * (1 + .13 * np.sin(2 * np.pi * 4.3 * t))) / RATE) * np.exp(-t * 1.6), .03, .3)


R = np.random.default_rng
# kind: list of (maker, relative loudness)
SOUNDS = {
    "swat": [(lambda i=i: pat(R(10 + i)), (1, .7, .5, .8, .45)[i]) for i in range(5)]
    + [(lambda i=i: double_pat(R(20 + i)), .55) for i in range(2)]
    + [(lambda i=i: brush(R(30 + i)), .4) for i in range(3)]
    + [(lambda i=i: bell(R(40 + i)), .3) for i in range(2)],
    "chirp": [
        (lambda: voice(R(1), .24, [(0, 430), (1, 760)], [(0, 500), (1, 900)], [(0, 1700), (1, 2300)], trill=.55), 1),
        (lambda: voice(R(2), .19, [(0, 560), (1, 880)], [(0, 700), (1, 1000)], [(0, 2000), (1, 2500)]), .7),
        (lambda: voice(R(3), .3, [(0, 390), (.5, 520), (1, 690)], [(0, 450), (1, 800)], [(0, 1500), (1, 2100)], trill=.7), .8),
        (lambda: voice(R(4), .22, [(0, 700), (.4, 820), (1, 640)], [(0, 800), (1, 700)], [(0, 2300), (1, 1900)]), .6)],
    "meow": [
        (lambda: voice(R(5), .62, [(0, 480), (.35, 690), (1, 430)], [(0, 420), (.4, 980), (1, 480)], [(0, 2300), (.4, 1650), (1, 950)]), 1),
        (lambda: voice(R(6), .4, [(0, 620), (.5, 760), (1, 600)], [(0, 450), (.45, 850), (1, 600)], [(0, 2500), (.5, 1900), (1, 1400)]), .8),
        (lambda: voice(R(7), .85, [(0, 430), (.3, 600), (.7, 560), (1, 370)], [(0, 380), (.4, 900), (1, 420)], [(0, 2200), (.45, 1500), (1, 800)]), .8),
        (lambda: voice(R(8), .5, [(0, 520), (.5, 560), (1, 840)], [(0, 420), (.6, 820), (1, 700)], [(0, 2300), (1, 2000)]), .75)],
    "yawn": [
        (lambda: voice(R(9), 1.1, [(0, 420), (.35, 520), (1, 250)], [(0, 500), (.4, 1000), (1, 420)], [(0, 1800), (.5, 1400), (1, 800)], .16), 1),
        (lambda: voice(R(10), .9, [(0, 500), (.3, 560), (1, 320)], [(0, 600), (.4, 1050), (1, 500)], [(0, 1900), (1, 900)], .22), .75)],
    "purr": [(lambda i=i: purr(R(50 + i)), 1) for i in range(3)],
    "crunch": [(lambda i=i: crunch(R(60 + i)), (1, .8, .6, .9, .7)[i]) for i in range(5)],
    "dizzy": [(lambda i=i: woozy(R(70 + i)), (1, .8)[i]) for i in range(2)],
}
LEVEL = {"swat": .1, "chirp": .1, "meow": .13, "yawn": .09, "purr": .085, "crunch": .045, "dizzy": .06}     # loudness (RMS of the loud part)


def main():
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for kind, takes in SOUNDS.items():
        for i, (make, loud) in enumerate(takes, 1):
            x = make()
            power = np.sort(x ** 2)[::-1]
            x = x * LEVEL[kind] * loud / np.sqrt(power[:max(1, len(x) // 4)].mean())
            x = np.tanh(x * 1.1) / 1.1
            path = os.path.join(OUT, f"{kind}-{i}.wav")
            with wave.open(path, "wb") as f:
                f.setnchannels(1)
                f.setsampwidth(2)
                f.setframerate(RATE)
                f.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
            total += os.path.getsize(path)
            print(f"{kind}-{i}: {len(x) / RATE:.2f} s, peak {abs(x).max():.2f}")
    print(f"{total // 1024} KB in {OUT}")


if __name__ == "__main__":
    main()
