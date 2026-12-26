"""Siteyi site/cikti klasörüne üretir. Yalnızca standart kütüphane kullanır.

python3 site/derle.py            üret
python3 site/derle.py --sun      üret ve http://localhost:8123 adresinde aç
"""
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path[:0] = [ROOT, HERE]
from cevir import convert, shader
from patimlec.characters import PATTERN, SHAPE, load_all

DEPO = os.environ.get("GITHUB_REPOSITORY") or "husamettyn/patimlec"
OUT = os.path.join(HERE, "cikti")


def main():
    os.makedirs(OUT, exist_ok=True)
    for f in ("index.html", "stil.css", "sahne.js", "kapak.png"):
        if os.path.exists(os.path.join(HERE, f)):
            shutil.copy(os.path.join(HERE, f), OUT)
    shutil.copytree(os.path.join(HERE, "yazi"), os.path.join(OUT, "yazi"), dirs_exist_ok=True)
    shutil.copy(os.path.join(ROOT, "patimlec", "ikon", "zerdali.png"), os.path.join(OUT, "simge.png"))
    pkg = os.path.join(ROOT, "patimlec")
    with open(os.path.join(OUT, "motor.js"), "w", encoding="utf-8") as f:
        f.write(convert(os.path.join(pkg, "engine.py"), os.path.join(pkg, "rig.py")))
    data = dict(depo=DEPO, karakterler=list(load_all().values()), sinirlar=dict(bicim=SHAPE, desen=PATTERN),
                shader=shader(os.path.join(ROOT, "shader", "cat.frag")))
    with open(os.path.join(OUT, "veri.js"), "w", encoding="utf-8") as f:
        f.write("window.VERI = " + json.dumps(data, ensure_ascii=False).replace("</", "<\\/") + ";\n")
    print(f"site hazır: {OUT} ({len(data['karakterler'])} karakter, depo {DEPO})")


if __name__ == "__main__":
    main()
    if "--sun" in sys.argv:
        from functools import partial
        from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
        print("http://localhost:8123")
        ThreadingHTTPServer(("127.0.0.1", 8123), partial(SimpleHTTPRequestHandler, directory=OUT)).serve_forever()
