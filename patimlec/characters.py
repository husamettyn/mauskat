"""Karakter dosyalarını okur ve denetler. Qt'siz; site ve otomatik kontroller de bunu kullanır.

Bir karakter = karakterler/<kisa-ad>.json. Alanların açıklaması CONTRIBUTING.md içindedir.
"""
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
COLORS = ("tuy", "golge", "acik", "desen", "tasma", "goz", "zemin")
SHAPE = {                        # alan: (varsayılan, en az, en çok)
    "bas": (1, .85, 1.15), "govde": (1, .85, 1.3),
    "kulak_boy": (1, .5, 1.8), "kulak_en": (1, .7, 1.3), "kulak_yuvarlak": (0, 0, 1),
    "kuyruk_boy": (1, .2, 1.25), "kuyruk_kalin": (1, .7, 1.6), "kuyruk_kabarik": (0, 0, 1),
}
PATTERN = {"cizgi": (1, 0, 1), "benek": (0, 0, 1), "maske": (0, 0, 1), "corap": (1, 0, 1), "halka": (1, 0, 1)}
TIPS = ("yok", "desen", "acik")
HEX = re.compile(r"#[0-9a-f]{6}\Z")
SLUG = re.compile(r"[a-z][a-z0-9-]{1,23}\Z")
DEFAULT = "zerdali"


def folder():
    """Depoda kökteki klasör, paketlenmiş uygulamada pakete kopyalanmış olanı."""
    for p in (os.path.join(HERE, "karakterler"), os.path.join(os.path.dirname(HERE), "karakterler")):
        if os.path.isdir(p):
            return p
    raise RuntimeError("karakterler klasörü bulunamadı")


def rgb(h):
    return [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]


def distance(a, b):
    """Kaba algısal renk uzaklığı, 0..1."""
    return sum(w * (x - y) ** 2 for w, x, y in zip((.3, .59, .11), rgb(a), rgb(b))) ** .5


def _numbers(d, spec, where, errors):
    out = {}
    if not isinstance(d, dict):
        errors.append(f"{where}: nesne olmalı")
        return {k: v[0] for k, v in spec.items()}
    for k, (std, lo, hi) in spec.items():
        v = d.get(k, std)
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not lo <= v <= hi:
            errors.append(f"{where}.{k}: {lo} ile {hi} arasında bir sayı olmalı (gelen: {v!r})")
            v = std
        out[k] = v
    return out


def parse(slug, raw):
    """(karakter, hatalar) döndürür. Karakterde bütün alanlar varsayılanlarıyla dolu olur."""
    errors = []
    if not SLUG.match(slug):
        errors.append(f"dosya adı: küçük harf, rakam ve tire; 2-24 karakter ({slug!r})")
    if not isinstance(raw, dict):
        return None, ["dosya bir JSON nesnesi olmalı"]
    for k in raw:
        if k not in ("ad", "slogan", "yapan", "renkler", "bicim", "desen"):
            errors.append(f"bilinmeyen alan: {k}")
    c = {"slug": slug}
    for k, hi in (("ad", 16), ("slogan", 60), ("yapan", 39)):
        v = raw.get(k)
        if not isinstance(v, str) or not v.strip() or len(v) > hi or any(x in v for x in "<>\n\r"):
            errors.append(f"{k}: 1-{hi} karakterlik düz yazı olmalı")
            v = slug
        c[k] = v.strip()
    if not re.match(r"[A-Za-z0-9](?:[A-Za-z0-9-]*[A-Za-z0-9])?\Z", c["yapan"]):
        errors.append("yapan: GitHub kullanıcı adın olmalı")
    colors = raw.get("renkler") if isinstance(raw.get("renkler"), dict) else {}
    c["renkler"] = {}
    for k in COLORS:
        v = colors.get(k)
        if not isinstance(v, str) or not HEX.match(v.lower()):
            errors.append(f"renkler.{k}: #rrggbb biçiminde olmalı (gelen: {v!r})")
            v = "#888888"
        c["renkler"][k] = v.lower()
    c["bicim"] = _numbers(raw.get("bicim", {}), SHAPE, "bicim", errors)
    pattern = raw.get("desen", {})
    c["desen"] = _numbers(pattern, PATTERN, "desen", errors)
    tip = pattern.get("kuyruk_ucu", "desen") if isinstance(pattern, dict) else "desen"
    if tip not in TIPS:
        errors.append(f"desen.kuyruk_ucu: {', '.join(TIPS)} değerlerinden biri olmalı")
        tip = "desen"
    c["desen"]["kuyruk_ucu"] = tip
    for name, got, known in (("renkler", colors, COLORS), ("bicim", raw.get("bicim"), SHAPE),
                             ("desen", pattern, (*PATTERN, "kuyruk_ucu"))):
        if isinstance(got, dict):
            errors += [f"{name}: bilinmeyen alan {k}" for k in got if k not in known]
    if not errors:
        r = c["renkler"]
        if distance(r["tuy"], r["zemin"]) < .12:
            errors.append("renkler.zemin tüy rengine çok yakın: karakter sahnede kaybolur")
        if distance(r["tuy"], r["tasma"]) < .1:
            errors.append("renkler.tasma tüy rengine çok yakın: tasma görünmez")
        if distance(r["goz"], r["tuy"]) < .15:
            errors.append("renkler.goz tüy rengine çok yakın: gözler görünmez")
    return c, errors


def load(path):
    slug = os.path.splitext(os.path.basename(path))[0]
    try:
        with open(path, encoding="utf-8") as f:
            raw = json.load(f)
    except (OSError, ValueError) as e:
        return None, [f"okunamadı: {e}"]
    return parse(slug, raw)


def load_all(*extra):
    """Zerdali başta, sonra ada göre. Hatalı dosya atlanır; uygulama yüzünden açılmamazlık etmez."""
    out = {}
    for d in (folder(), *extra):
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".json"):
                c, errors = load(os.path.join(d, f))
                if c and not errors:
                    out.setdefault(c["slug"], c)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] != DEFAULT, kv[1]["ad"])))


def uniforms(c):
    """Shader'ın beklediği biçim ve desen sayıları."""
    b, d = c["bicim"], c["desen"]
    return dict(shape=(b["bas"], b["kulak_boy"], b["kulak_en"], b["kuyruk_boy"]),
                pat=(d["cizgi"], d["benek"], d["maske"], d["corap"]),
                pat2=(d["halka"], TIPS.index(d["kuyruk_ucu"]), 1, 4))
