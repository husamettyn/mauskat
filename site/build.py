"""Siteyi site/dist klasörüne üretir. Yalnızca standart kütüphane kullanır.

python3 site/build.py            üret
python3 site/build.py --serve      üret ve http://localhost:8123 adresinde aç
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
from transpile import convert, shader
from pounceling.characters import PATTERN, SHAPE, load_all

DEPO = os.environ.get("GITHUB_REPOSITORY") or "husamettyn/pounceling"
OUT = os.path.join(HERE, "dist")


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in ("index.html", "style.css", "scene.js", "cover.png"):
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), OUT)
    shutil.copytree(os.path.join(HERE, "fonts"), os.path.join(OUT, "fonts"), dirs_exist_ok=True)
    shutil.copy(os.path.join(ROOT, "pounceling", "icons", "apricot.png"), os.path.join(OUT, "favicon.png"))
    pkg = os.path.join(ROOT, "pounceling")
    with open(os.path.join(OUT, "engine.js"), "w", encoding="utf-8") as f:
        f.write(convert(os.path.join(pkg, "engine.py"), os.path.join(pkg, "rig.py")))
    data = dict(depo=DEPO, characters=list(load_all().values()), sinirlar=dict(bicim=SHAPE, desen=PATTERN),
                shader=shader(os.path.join(ROOT, "shader", "cat.frag")))
    with open(os.path.join(OUT, "data.js"), "w", encoding="utf-8") as f:
        f.write("window.VERI = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    print(f"site hazır: {OUT} ({len(data['characters'])} karakter, depo {DEPO})")


if __name__ == "__main__":
    main()
    if "--serve" in sys.argv:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        print("http://localhost:8123")
        ThreadingHTTPServer(("127.0.0.1", 8123), partial(SimpleHTTPRequestHandler, directory=OUT)).serve_forever()
