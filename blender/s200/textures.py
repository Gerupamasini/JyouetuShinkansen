"""200 系の小さな画像をコードで描く（numpy + Pillow）。描き方の道具は E2 系 (../e2/textures.py) のもの。

  mark    車号、号車札、禁煙、四つ葉、ビュフェ、JR マーク、編成番号の透過画像
  led     更新車の側面の表示器（3 色 LED）    sign  登場時の側面の行先表示（字幕）
  seat_*  モケット（登場時の灰色、更新車の橙と緑、グリーン車）[写真 funini 09〜13]
  floor   客室の床    carpet  グリーン車の床
  grime   塗装に掛ける汚れと影。縦に ROWS 段、車体の種類ごとに 1 段
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import spec as S
from common import e2

_b = e2("textures")
LATIN, KANJI, SS = _b.LATIN, _b.KANJI, _b.SS
ATLAS = _b.ATLAS = (1600, 1000)
RECT = _b.RECT = {   # 名前: (x, y, 幅, 高さ)
    **{f"no{i + 1}": (116 * (i % 6), 110 * (i // 6), 110, 104) for i in range(12)},
    "nosmoke": (0, 230, 150, 150), "jr_small": (160, 230, 160, 96), "unit": (330, 230, 200, 92), "unit_front": (540, 230, 330, 104), "buffet": (880, 230, 300, 150),
    "clover": (720, 0, 220, 220), **{f"mark{i + 1}": (400 * (i % 3), 400 + 62 * (i // 3), 392, 52) for i in range(12)},
}
MARK_W = .050                                               # 車号の 1 文字の幅 [m] [写真 D]
rect_uv, _small, _fit = _b.rect_uv, _b._small, _b._fit
INK = {True: (84, 60, 36), False: (150, 132, 92)}           # 車号の色: 国鉄色は焦げ茶 [写真 D]、更新車の青の上では暗い金色 [写真 B]


def mark_atlas(var):
    v = S.VARIANTS[var]
    A = Image.new("RGBA", ATLAS, (*(S.CREAM if v["jnr"] else S.WHITE), 0))

    def put(name, im):
        x, y, w, h = RECT[name]
        A.paste(im if im.size == (w, h) else im.resize((w, h), Image.BOX), (x, y))
    plate = (34, 36, 40) if v["jnr"] else (70, 78, 104)     # 号車札 [写真 B・M]
    ink = INK[v["jnr"]]
    for no, car in S.CARS[var].items():
        im, d, w, h = _small(f"no{no}", (*plate, 0))
        d.rectangle((2, 2, w - 3, h - 3), fill=(*plate, 255))
        _fit(d, (8, 4, w - 8, h + 4), str(no), LATIN % "Bold", (248, 250, 250, 255), .80)
        put(f"no{no}", im)
        im, d, w, h = _small(f"mark{no}", (*ink, 0))
        f = ImageFont.truetype(LATIN % "Regular", 160)
        t = Image.new("L", (160 * len(car["form"]), 300), 0)
        ImageDraw.Draw(t).text((40, 40), car["form"], font=f, fill=255, stroke_width=3)
        t = t.crop(t.getbbox()).resize((w - 8, h - 8), Image.LANCZOS)
        a = Image.new("L", im.size, 0)
        a.paste(t, (4, 4))
        im.putalpha(a)
        put(f"mark{no}", im)
    red = (190, 62, 56, 255)
    im, d, w, h = _small("nosmoke", (*red[:3], 0))
    k = w / 440
    q = lambda *a: tuple(x * k for x in a)
    d.ellipse(q(6, 6, 434, 434), fill=red)
    d.ellipse(q(42, 42, 398, 398), fill=(236, 236, 232, 255))
    d.rectangle(q(96, 214, 268, 250), fill=(64, 60, 60, 255))
    d.rectangle(q(280, 214, 318, 250), fill=red)
    d.line(q(92, 92, 348, 348), fill=red, width=int(34 * k))
    put("nosmoke", im)
    im, d, w, h = _small("jr_small", (236, 238, 244, 0))
    t = Image.new("RGBA", (400, 200), (236, 238, 244, 0))
    _b.jr(t, ImageDraw.Draw(t), (236, 238, 244))
    put("jr_small", t.crop(t.getbbox()).resize((w, h), Image.LANCZOS))
    put("clover", clover())
    im, d, w, h = _small("buffet", (*ink, 0))
    _fit(d, (4, 4, w - 4, h - 4), "ビュフェ", KANJI, (*S.GREEN14, 255))
    put("buffet", im)
    for n, col, k in (("unit", (224, 232, 232), .9), ("unit_front", (176, 190, 182) if v["jnr"] else (206, 236, 226), .85)):
        im, d, w, h = _small(n, (*col, 0))
        _fit(d, (0, 0, w, h), v["unit"], LATIN % "Bold", (*col, 255), k)
        put(n, im)
    return A


def clover():
    """グリーン車の四つ葉"""
    col = (40, 150, 74)
    im, d, w, h = _small("clover", (*col, 0))
    c, r = w / 2, w / 2 - 6
    for a in np.arange(4) * np.pi / 2:
        t = np.linspace(-np.pi / 4 + .03, np.pi / 4 - .03, 40)
        rad = r * (1.0 - .07 * np.exp(-(t / .14) ** 2)) * (1.16 - .30 * np.clip((np.abs(t) - .45) / .30, 0, 1) ** 2) / 1.16
        p = np.stack([np.cos(t + a) * rad, np.sin(t + a) * rad], 1)
        d.polygon([(c, c)] + [(c + x, c + y) for x, y in p], fill=(*col, 255))
    return im


def sign(var):
    """登場時の側面の行先表示。紺の地に白い文字 [推]"""
    name, no, dest = S.TRAIN[var]
    k = 4
    im = Image.new("RGB", (240 * k, 68 * k), (26, 44, 96))
    d = ImageDraw.Draw(im)
    f = lambda n: ImageFont.truetype(KANJI, n * k)
    d.text((70 * k, 34 * k), name, font=f(34), fill=(240, 240, 234), anchor="mm", stroke_width=k // 2)
    d.text((176 * k, 34 * k), dest, font=f(38), fill=(240, 240, 234), anchor="mm", stroke_width=k // 2)
    return im.resize((480, 136), Image.LANCZOS)


def led(var):
    """更新車の側面の表示器"""
    kj = lambda n: ImageFont.truetype(KANJI, n)
    name, no, dest = S.TRAIN[var]
    n, k = (78, 32), 8
    im = Image.new("RGB", n, (4, 4, 5))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    d.text((20, 9), name, font=kj(14), fill=(255, 92, 30), anchor="mm")
    d.text((56, 9), no, font=kj(12), fill=(120, 230, 40), anchor="mm")
    d.text((39, 24), dest, font=kj(14), fill=(255, 150, 30), anchor="mm")
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    a = a * np.tile(np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0), (n[1], n[0]))[..., None]
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


# 名前: (地の色, [(線の色, 本数, 長さ, 太さ)])。1 枚 = 0.5 m 四方
CLOTH = {
    "seat_o": ((186, 138, 80), [((150, 108, 60), 130, 46, 3), ((92, 122, 108), 90, 40, 3), ((206, 92, 56), 46, 30, 3)]),           # 更新車の橙: 草の束のような短い線 [写真 12・13]
    "seat_n": ((126, 154, 118), [((90, 124, 84), 130, 46, 3), ((74, 132, 112), 90, 40, 3), ((186, 176, 96), 46, 30, 3)]),           # 更新車の緑
    "seat_gc": ((34, 46, 34), [((18, 22, 20), 170, 60, 5), ((120, 66, 34), 90, 52, 4), ((28, 128, 82), 120, 44, 3), ((60, 82, 48), 80, 40, 4)]),        # 更新車のグリーン席 [写真 09・10]
}


def cloth(kind):
    """更新車のモケット: 地の上に、数本ずつ束になった短い線を、継ぎ目なく散らす"""
    n = 512
    base, strokes = CLOTH[kind]
    rng = np.random.default_rng(sorted(CLOTH).index(kind) + 20)
    im = Image.new("RGB", (n * 3, n * 3), base)
    d = ImageDraw.Draw(im)
    for col, m, L, w in strokes:
        for _ in range(m // 3):
            c, a = rng.random(2) * n, rng.random() * np.pi
            for i in range(4):                              # 束
                b = a + rng.normal(0, .22)
                p = c + rng.normal(0, 13, 2)
                v = np.array([np.cos(b), np.sin(b)]) * L * (.6 + .6 * rng.random()) / 2
                for ox in (0, n, 2 * n):
                    for oy in (0, n, 2 * n):
                        o = np.array([ox, oy])
                        d.line([tuple(p - v + o), tuple(p + v + o)], fill=col, width=w)
    a = np.asarray(im.crop((n, n, 2 * n, 2 * n)), float)
    return Image.fromarray(np.uint8(np.clip(a * (.88 + .24 * rng.random((n, n)))[..., None], 0, 255)))


def build(var, shells, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。reuse なら、すでにあるファイルを描き直さない"""
    os.makedirs(outdir, exist_ok=True)
    jnr, sp = S.VARIANTS[var]["jnr"], _b.speckle
    make = {"mark": lambda: mark_atlas(var), "grime": lambda: _b.grime(shells)}
    if jnr:
        make.update(sign=lambda: sign(var), seat_f=lambda: sp((158, 148, 130), 31, 2, .26), seat_gc=lambda: sp((126, 84, 52), 32, 2, .30), floor=lambda: sp((118, 100, 80), 33, 3, .26), carpet=lambda: sp((120, 70, 46), 34, 2, .34))
    else:
        make.update(led=lambda: led(var), seat_o=lambda: cloth("seat_o"), seat_n=lambda: cloth("seat_n"), seat_gc=lambda: cloth("seat_gc"), floor=lambda: sp((92, 88, 78), 35, 2, .46), carpet=lambda: sp((134, 84, 50), 36, 2, .34))
    out = {}
    for k, f in make.items():
        path = os.path.join(outdir, f"s200_{var}_{k}.{'jpg' if k == 'grime' else 'png'}")
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=88)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out
