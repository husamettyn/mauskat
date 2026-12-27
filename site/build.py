"""Builds the site into site/dist. Uses only the standard library.

python3 site/build.py            build
python3 site/build.py --serve      build and serve it at http://localhost:8123
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
from transpile import convert, shader
from mauskat import props
from mauskat.characters import NATURAL, PATTERN, SHAPE, load_all

REPO = os.environ.get("GITHUB_REPOSITORY") or "husamettyn/mauskat"
OUT = os.path.join(HERE, "dist")


def main():
    os.makedirs(OUT, exist_ok=True)
    owner, name = REPO.split("/")
    url = f"https://{owner}.github.io/{name}/"
    for f in ("style.css", "scene.js", "cover.png", "favicon.svg", "favicon-32.png", "apple-touch-icon.png"):
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), OUT)
    with open(os.path.join(HERE, "index.html"), encoding="utf-8") as f, open(os.path.join(OUT, "index.html"), "w", encoding="utf-8") as g:
        g.write(f.read().replace("@URL@", url))
    shutil.copytree(os.path.join(HERE, "fonts"), os.path.join(OUT, "fonts"), dirs_exist_ok=True)
    pkg = os.path.join(ROOT, "mauskat")
    with open(os.path.join(OUT, "engine.js"), "w", encoding="utf-8") as f:
        f.write(convert(*(os.path.join(pkg, f) for f in ("engine.py", "yarn.py", "home.py", "rig.py"))))
    data = dict(repo=REPO, characters=list(load_all().values()), limits=dict(shape=SHAPE, pattern=PATTERN), natural=NATURAL,
                props=dict(bowl=dict(props.BOWL, box=props.BOWL_BOX), house=dict(props.HOUSE, box=props.HOUSE_BOX), yarn=dict(props.YARN, box=props.YARN_BOX)),
                shader=shader(os.path.join(ROOT, "shader", "cat.frag")))
    with open(os.path.join(OUT, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.DATA = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    print(f"site ready: {OUT} ({len(data['characters'])} characters, repo {REPO})")


if __name__ == "__main__":
    main()
    if "--serve" in sys.argv:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        print("http://localhost:8123")
        ThreadingHTTPServer(("127.0.0.1", 8123), partial(SimpleHTTPRequestHandler, directory=OUT)).serve_forever()
