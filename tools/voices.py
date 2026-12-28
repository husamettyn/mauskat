"""Cuts the voices of the other animals out of real recordings: audio/<species>-<kind>-<n>.wav.

The cat's own sounds are synthesised by make_sounds.py. A dog, a fox or a sea lion made that way sounds like a toy,
so these come from field recordings, each under CC0 or CC BY (see audio/CREDITS.md, which this script writes too).

python3 tools/voices.py          needs ffmpeg, numpy and the network the first time (the downloads are cached)
"""
import json
import os
import subprocess
import urllib.request
import wave

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "mauskat", "audio")
CACHE = os.path.join(os.environ.get("XDG_CACHE_HOME", os.path.expanduser("~/.cache")), "mauskat-voices")
SR = 32000

FS = "https://freesound.org/people/{}/sounds/{}/"
CC0, BY4 = "CC0 1.0", "CC BY 4.0"
# name: (download, page, title, author, license)
SOURCES = {
    "dog-single": ("https://cdn.freesound.org/previews/277/277058_4486188-hq.mp3", FS.format("kwahmah_02", 277058), "Single Dog Bark", "kwahmah_02", CC0),
    "dog-big1": ("https://cdn.freesound.org/previews/420/420450_2402876-hq.mp3", FS.format("Mrthenoronha", 420450), "Barking 1", "Mrthenoronha", CC0),
    "dog-big4": ("https://cdn.freesound.org/previews/420/420447_2402876-hq.mp3", FS.format("Mrthenoronha", 420447), "Barking 4", "Mrthenoronha", CC0),
    "dog-small": ("https://cdn.freesound.org/previews/163/163459_2965892-hq.mp3", FS.format("LittleBigSounds", 163459), "Small Alert Bark", "LittleBigSounds", CC0),
    "dog-puppy": ("https://cdn.freesound.org/previews/583/583142_3403708-hq.mp3", FS.format("AntumDeluge", 583142), "Puppy Bark", "AntumDeluge", CC0),
    "dog-yawn": ("https://cdn.freesound.org/previews/826/826022_71257-hq.mp3", FS.format("qubodup", 826022), "Dog Yawning", "qubodup", CC0),
    "dog-yelp": ("https://cdn.freesound.org/previews/827/827539_71257-hq.mp3", FS.format("qubodup", 827539), "Dog Long Greeting Yelp", "qubodup", CC0),
    "sealion-growl": ("https://cdn.freesound.org/previews/849/849186_18601704-hq.mp3", FS.format("Diim_1", 849186), "Growling Sea Lion", "Diim_1", CC0),
    "sealion-quick": ("https://cdn.freesound.org/previews/503/503658_9619518-hq.mp3", FS.format("RavenWolfProds", 503658), "Quick sea lion bark", "RavenWolfProds", CC0),
    "sealion-1": ("https://cdn.freesound.org/previews/680/680733_14831112-hq.mp3", FS.format("nifvimp", 680733), "Sea Lion 1", "nifvimp", CC0),
    "fox-cry": ("https://cdn.freesound.org/previews/485/485009_5121236-hq.mp3", FS.format("InspectorJ", 485009), "Fox, Vocal Cry, Distant, 01", "InspectorJ", BY4),
    "penguin-african": ("https://upload.wikimedia.org/wikipedia/commons/2/29/Vocal-individuality-cues-in-the-African-penguin-%28Spheniscus-demersus%29-a-source-filter-theory-srep17255-s2.oga",
                        "https://commons.wikimedia.org/wiki/File:Vocal-individuality-cues-in-the-African-penguin-(Spheniscus-demersus)-a-source-filter-theory-srep17255-s2.oga",
                        "African penguin call (Vocal individuality cues in the African penguin, Sci. Rep. 5, 17255)", "Favaro L, Gamba M, Alfieri C, Pessani D, McElligott AG", BY4),
    "rabbit-sneeze": ("https://cdn.freesound.org/previews/205/205576_769765-hq.mp3", FS.format("lucyve", 205576), "bunny sneeze", "lucyve", CC0),
    "rabbit-thump": ("https://cdn.freesound.org/previews/386/386007_4521595-hq.mp3", FS.format("kessir", 386007), "Rabbit Thump on Soil", "kessir", CC0),
}
# (species, kind, source, start s, end s[, speed]). Kinds are the cat's: meow is the main call, chirp the quick answer to
# a click, yawn, dizzy. A speed under 1 plays a take slower and lower, the way a sleepy or dizzy animal sounds.
# Animals without a purr stay silent there.
TAKES = [
    ("dog", "meow", "dog-single", 0, .3), ("dog", "meow", "dog-big1", 0, .34), ("dog", "meow", "dog-big4", 0, .28),
    ("dog", "meow", "dog-small", .27, .62),
    ("dog", "chirp", "dog-puppy", .07, .3), ("dog", "chirp", "dog-puppy", .58, .8), ("dog", "chirp", "dog-puppy", 1.03, 1.26),
    ("dog", "yawn", "dog-yawn", 0, 1.3), ("dog", "dizzy", "dog-yelp", .45, 1.6),
    ("sealion", "meow", "sealion-growl", .78, 1.32), ("sealion", "meow", "sealion-growl", 2.17, 2.72), ("sealion", "meow", "sealion-quick", .16, .69),
    ("sealion", "chirp", "sealion-1", .02, .7), ("sealion", "chirp", "sealion-quick", .16, .46, 1.12),
    ("sealion", "yawn", "sealion-growl", .78, 1.32, .72), ("sealion", "dizzy", "sealion-growl", 2.17, 2.72, .82),
    ("fox", "meow", "fox-cry", 0, .8), ("fox", "meow", "fox-cry", 0, .8, 1.08), ("fox", "chirp", "fox-cry", 0, .3, 1.15),
    ("fox", "chirp", "fox-cry", 0, .26, 1.3), ("fox", "yawn", "fox-cry", 0, .8, .75), ("fox", "dizzy", "fox-cry", 0, .8, .85),
    ("penguin", "meow", "penguin-african", .47, 1.1), ("penguin", "meow", "penguin-african", .47, 1.1, 1.07),
    ("penguin", "chirp", "penguin-african", .47, .72, 1.15), ("penguin", "chirp", "penguin-african", .47, .68, 1.3),
    ("penguin", "yawn", "penguin-african", .47, 1.1, .78), ("penguin", "dizzy", "penguin-african", .47, 1.1, .88),
    ("rabbit", "meow", "rabbit-sneeze", .5, .9), ("rabbit", "chirp", "rabbit-thump", .6, .78), ("rabbit", "chirp", "rabbit-thump", 3.83, 4.01),
]
LOUD = {"meow": -21.0, "chirp": -24.0, "yawn": -25.0, "dizzy": -27.0}       # level of the loud part, like the cat's takes


def fetch(name):
    os.makedirs(CACHE, exist_ok=True)
    url = SOURCES[name][0]
    path = os.path.join(CACHE, name + os.path.splitext(url)[1])
    if not os.path.exists(path):
        req = urllib.request.Request(url, headers={"User-Agent": "MauskatVoices/1.0 (https://github.com/husamettyn/mauskat)"})
        with urllib.request.urlopen(req, timeout=60) as r, open(path + ".part", "wb") as f:
            f.write(r.read())
        os.replace(path + ".part", path)
    return path


def decode(path, a, b, speed=1.0):
    rate = f"asetrate={round(SR * speed)},aresample={SR}," if speed != 1 else ""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(a), "-t", str(b - a), "-i", path, "-ac", "1", "-ar", str(SR),
                          "-af", rate + "highpass=f=90,lowpass=f=11000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, "<f4").astype(float)


def shape(x, kind):
    """Gate the room out between calls, soft edges, the loud part at the level of the cat's takes."""
    b = SR // 200
    env = np.array([np.sqrt((x[i:i + b] ** 2).mean()) for i in range(0, len(x), b)])
    db = 20 * np.log10(env + 1e-9)
    gate = np.clip((db - (db.max() - 30)) / 10, 0, 1)            # 30 dB under the peak is gone, 20 dB under is whole
    gate = np.convolve(gate, np.ones(5) / 5, "same")
    x = x * np.interp(np.arange(len(x)), np.arange(len(gate)) * b, gate)
    n = len(x)
    x *= np.minimum(1, np.arange(n) / (.008 * SR)) * np.minimum(1, (n - np.arange(n)) / (.05 * SR))
    loud = env[db > db.max() - 12]
    x *= 10 ** ((LOUD[kind] - 20 * np.log10(np.sqrt((loud ** 2).mean()) + 1e-9)) / 20)
    return x * min(1, 10 ** (-3 / 20) / (np.abs(x).max() + 1e-9))


def main():
    count = {}
    for f in os.listdir(OUT):
        if f.split("-")[0] in {s for s, *_ in TAKES}:
            os.remove(os.path.join(OUT, f))                       # only this script's own files
    for species, kind, src, a, b, *speed in TAKES:
        n = count[species, kind] = count.get((species, kind), 0) + 1
        x = shape(decode(fetch(src), a, b, *speed), kind)
        with wave.open(os.path.join(OUT, f"{species}-{kind}-{n}.wav"), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes((np.clip(x, -1, 1) * 32767).astype("<i2").tobytes())
    used = sorted({t[2] for t in TAKES})
    lines = ["# Recorded voices", "", "The cat's sounds are synthesised (tools/make_sounds.py). The other animals speak with",
             "pieces of these recordings, cut by tools/voices.py. Thank you to everyone who shared them.", ""]
    for name in used:
        _, page, title, author, lic = SOURCES[name]
        lines.append(f"- {name.split('-')[0]}: \"{title}\" by {author}, {lic}, {page}")
    with open(os.path.join(OUT, "CREDITS.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(json.dumps({f"{s}-{k}": n for (s, k), n in sorted(count.items())}))


if __name__ == "__main__":
    main()
