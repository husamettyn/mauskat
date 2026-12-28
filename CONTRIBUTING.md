# Contributing to Mauskat

The easiest contribution is the one we want most: **your own cat**. One small file, no code.

## Add a character

### In Mauskat itself

Open the settings, choose **Cat > Make your own** and save it. The cat lives on your computer. If you want everybody to have it, press **Share on GitHub**: your browser opens with the file filled in, then follow step 3 below.

### In the browser, without git

1. Design it in the [studio](https://husamettyn.github.io/mauskat/#studio).
2. Press **Send it on GitHub**. The file opens already filled in, and GitHub makes your copy of the project.
3. Press **Propose new file**, then **Create pull request**.

A check runs within a few minutes. It tests the fields and attaches a picture of your cat in six poses under **Checks > preview**.

### On your computer

```bash
git clone https://github.com/YOUR-NAME/mauskat               # fork the project first
cd mauskat
git checkout -b character/clementine
cp characters/tekir.json characters/clementine.json           # edit it
python3 tests/test_characters.py characters/clementine.json     # check it
git add characters/clementine.json
git commit -m "Character: Clementine"
git push -u origin character/clementine
```

Then open the pull request from the link GitHub prints. To try your cat first, put the file into `~/.config/mauskat/characters/` on Linux, `%APPDATA%\mauskat\characters\` on Windows or `~/Library/Application Support/mauskat/characters/` on macOS and restart Mauskat. It shows up in the settings.

### Inside the file

```json
{
  "name": "Clementine",
  "motto": "Peels out of every nap.",
  "author": "your-github-name",
  "colors": {
    "fur": "#c9764a", "shade": "#ad5d36", "belly": "#ffe9d2", "mark": "#7d3a22",
    "collar": "#3aa39a", "eyes": "#d9c04a", "stage": "#2c4a7c"
  },
  "shape": { "ear_length": 1.1, "tail_fluff": 0.7 },
  "pattern": { "mask": 0.8, "tail_tip": "belly" }
}
```

The file name is the short name: lowercase letters, digits and dashes (`clementine.json`). `shape` and `pattern` are optional, anything you leave out keeps its default.

`species` is optional too: `cat` when left out, or `dog`, `fox`, `rabbit`, `sealion`, `penguin`. Each animal has its own body, gait and voice; the colours, shape and pattern below work on all of them.

| Colour | Where |
|---|---|
| `fur`, `shade` | Body, and the side of it that lies in shadow |
| `belly` | Belly, muzzle, socks, face mask |
| `mark` | Stripes, spots, tail rings, Van cap, Siamese points |
| `patch` | Optional. Second colour of the patches, as on a calico. Same as `mark` when left out |
| `collar`, `eyes` | Collar and irises |
| `horn` | Optional. A penguin's beak and feet. Same as `collar` when left out |
| `eyes2` | Optional. The other eye, for odd-eyed cats |
| `stage` | Background on the website. Must stand apart from the fur |

| `shape` | Default | Range | What it does |
|---|---|---|---|
| `head` | 1 | 0.85 to 1.15 | Head size |
| `body` | 1 | 0.85 to 1.3 | Chubbiness |
| `ear_length` | 1 | 0.5 to 1.8 | 1.8 is a rabbit |
| `ear_width` | 1 | 0.7 to 1.3 | Ear width |
| `ear_round` | 0 | 0 to 1 | 0 pointed, 1 round |
| `tail_length` | 1 | 0.2 to 1.12 | 0.2 is a pompom |
| `tail_width` | 1 | 0.7 to 1.6 | Thickness |
| `tail_fluff` | 0 | 0 to 1 | Bushy in the middle, like a fox |

| `pattern` | Default | Range |
|---|---|---|
| `stripes`, `socks` | 1 | 0 to 1 |
| `spots`, `mask`, `rings` | 0 | 0 to 1 |
| `patches`, `crown`, `points` | 0 | 0 to 1. Calico patches, the cap of a Van cat, the dark face and legs of a Siamese |
| `tail_tip` | `"mark"` | `"none"`, `"mark"`, `"belly"` |

### What gets merged

- **It has to be original.** No characters from films, series, games, comics or brands, and nothing recognisable as one by colour and name. No characters aimed at a real person.
- It looks like a cat you could meet: coats and eyes in colours real cats have. Collars may be any colour.
- Name and motto are fine to read out loud in any company.
- One character per pull request. Ask the author before changing somebody else's.
- By opening the pull request you confirm that the file is yours and that it may be published under the MIT licence. Your name stays under your cat.

## Code

```bash
python3 tests/test_engine.py        # behaviour and physics, no Qt needed
python3 tests/test_smooth.py        # nothing pops or lurches; tests/smooth.py 100 searches much longer
python3 tests/test_characters.py
python3 tests/test_site.py          # does the cat on the site match the desktop one (needs Node)
python3 site/build.py --serve       # the site at http://localhost:8123
```

| To change | Edit |
|---|---|
| Behaviour, gait, timing | `mauskat/engine.py`, on the taskbar `mauskat/home.py` |
| Skeleton, proportions | `mauskat/rig.py` |
| Surface, line, pattern, face | `shader/cat.frag`, then run `shader/build.sh` |
| A new system or desktop | `mauskat/platforms/` |
| Website | `site/` (`engine.js` is generated, never edited) |

- `engine.py`, `home.py`, `yarn.py` and `rig.py` also run on the website. If you use Python that `site/transpile.py` does not know, the build stops and names the line.
- Add a short video to pull requests that change movement. It cannot be judged from text.
- No pose may jump within one frame. There is a test for that.
- Open an issue before starting something big, so no work is wasted.

Rules for behaving well: [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
