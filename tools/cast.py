"""README'deki kadro tablosunu characters/ klasöründen yeniler. Simgeler: python3 tests/studio.py icons pounceling/icons"""
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from pounceling.characters import load_all

A, B, COLS = "<!-- kadro:basla -->", "<!-- kadro:bitir -->", 5


def table():
    cells = []
    for s, c in load_all().items():
        icon = f"pounceling/icons/{s}.png"
        img = f'<img src="{icon}" width="104" alt="{c["name"]}"><br>' if os.path.exists(os.path.join(ROOT, icon)) else ""
        cells.append(f'<td align="center" width="20%">{img}<b>{c["name"]}</b><br><sub>{c["motto"]}<br>'
                     f'<a href="https://github.com/{c["author"]}">@{c["author"]}</a></sub></td>')
    rows = [cells[i:i + COLS] for i in range(0, len(cells), COLS)]
    return "<table>\n" + "\n".join("<tr>\n" + "\n".join(r) + "\n</tr>" for r in rows) + "\n</table>"


p = os.path.join(ROOT, "README.md")
with open(p, encoding="utf-8") as f:
    s = f.read()
i, j = s.index(A) + len(A), s.index(B)
new = s[:i] + "\n" + table() + "\n" + s[j:]
if "--check" in sys.argv:
    sys.exit(0 if new == s else "README kadrosu eski: python3 tools/cast.py çalıştır")
with open(p, "w", encoding="utf-8") as f:
    f.write(new)
