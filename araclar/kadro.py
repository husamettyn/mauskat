"""README'deki kadro tablosunu karakterler/ klasöründen yeniler. Simgeler: python3 tests/studio.py icons patimlec/ikon"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from patimlec.characters import load_all

A, B, COLS = "<!-- kadro:basla -->", "<!-- kadro:bitir -->", 5


def table():
    cells = []
    for s, c in load_all().items():
        icon = f"patimlec/ikon/{s}.png"
        img = f'<img src="{icon}" width="104" alt="{c["ad"]}"><br>' if os.path.exists(os.path.join(ROOT, icon)) else ""
        cells.append(f'<td align="center" width="20%">{img}<b>{c["ad"]}</b><br><sub>{c["slogan"]}<br>'
                     f'<a href="https://github.com/{c["yapan"]}">@{c["yapan"]}</a></sub></td>')
    rows = [cells[i:i + COLS] for i in range(0, len(cells), COLS)]
    return "<table>\n" + "\n".join("<tr>\n" + "\n".join(r) + "\n</tr>" for r in rows) + "\n</table>"


p = os.path.join(ROOT, "README.md")
with open(p, encoding="utf-8") as f:
    s = f.read()
i, j = s.index(A) + len(A), s.index(B)
new = s[:i] + "\n" + table() + "\n" + s[j:]
if "--denetle" in sys.argv:
    sys.exit(0 if new == s else "README kadrosu eski: python3 araclar/kadro.py çalıştır")
with open(p, "w", encoding="utf-8") as f:
    f.write(new)
