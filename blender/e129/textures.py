"""E129 系の小さな画像をコードで描く（numpy + Pillow）。

  mark         車番、所属と定員、JR マーク、編成番号、号車の札などの透過画像（編成ごと）
  dest         前面と側面の行先表示（フルカラー LED の点、編成ごと）
  grime        ステンレスのヘアラインと、側板・屋根に掛ける汚れ（4 両分）
  dust         床下・台車の鉄粉とほこり（くり返し）
  seat, stripe モケット（一般席と、優先席の背）
  gauges       運転台の計器・モニターとスイッチ
  sign         車内の案内（液晶、LED、扉のステッカー、押しボタン、車号札、消火器など）
  poster       車内の広告（架空のもの）
"""
import math
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import shell as H
import spec as S

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (2048, 1024)
RECT = {   # 名前: (x, y, 幅, 高さ)
    "number_Mc": (0, 0, 1000, 110), "number_Mp": (0, 120, 1000, 110), "number_M": (0, 240, 1000, 110), "number_Mcp": (0, 360, 1000, 110),
    "depot_Mc": (1020, 0, 300, 150), "depot_Mp": (1020, 160, 300, 150), "depot_M": (1020, 320, 300, 150), "depot_Mcp": (1020, 480, 300, 150),
    "jr_green": (1340, 0, 340, 200), "jr_gray": (1340, 210, 340, 200), "unit": (0, 480, 360, 140), "p": (380, 480, 230, 120), "one": (620, 480, 120, 120),
    "two": (750, 480, 120, 120), "arrow": (880, 480, 100, 130), "wheel": (1700, 0, 200, 200), "plate": (1700, 210, 200, 250), "crew": (1700, 470, 200, 60),
    "door": (0, 640, 420, 150), "wheel_big": (440, 640, 300, 300), "hatch": (760, 640, 200, 60), "warn": (760, 710, 200, 90), "sustina": (980, 640, 300, 90),
}
SIGN = {   # 車内の案内（1024×1024 の画像の中の x, y, 幅, 高さ）
    "fare": (0, 0, 560, 320), "led": (0, 330, 560, 80), "lcd": (570, 0, 320, 200), "sticker": (570, 210, 150, 60), "button": (730, 210, 80, 240),
    "priority": (820, 210, 190, 150), "sos": (570, 280, 150, 170), "no_smoke": (820, 370, 190, 190), "toilet": (900, 0, 120, 200),
    "exit": (0, 420, 270, 100), "ext": (280, 420, 270, 130), "number_Mc": (0, 560, 400, 110), "number_Mp": (0, 680, 400, 110), "number_M": (0, 800, 400, 110), "number_Mcp": (0, 910, 400, 110),
    "map": (420, 570, 590, 440),
}


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1, 横/縦)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1], w / h


def sign_uv(name):
    x, y, w, h = SIGN[name]
    return x / 1024, 1 - (y + h) / 1024, (x + w) / 1024, 1 - y / 1024, w / h


def word(s, font, size, bold=0, sx=1.0):
    """文字列の形（白い部分が文字）。sx = 横の縮み"""
    f = ImageFont.truetype(font, size)
    im = Image.new("L", (int(size * (len(s) + 1) * 1.1), int(size * 1.6)), 0)
    ImageDraw.Draw(im).text((size // 2, size // 5), s, font=f, fill=255, stroke_width=bold)
    im = im.crop(im.getbbox())
    return im.resize((max(1, int(im.width * sx)), im.height), Image.LANCZOS)


def put(im, mask, x, y, col, h=None):
    """mask を (x, y) に。h = 高さを合わせる。右端の x を返す"""
    if h:
        mask = mask.resize((max(1, round(mask.width * h / mask.height)), int(h)), Image.LANCZOS)
    im.paste(Image.new(im.mode, mask.size, (*col, 255)[:len(im.mode)]), (int(x), int(y)), mask)
    return x + mask.width


def center(im, mask, x, y, w, col, h):
    return put(im, mask, x + (w - mask.width * h / mask.height) / 2, y, col, h)


def jr(w, h, col):
    """JR マーク（J と R の角ばった形）"""
    m = Image.new("L", (w * 4, h * 4), 0)
    q = ImageDraw.Draw(m)
    kx, ky = 4 * w / 100, 4 * h / 60
    P = lambda *a: [(p * kx, r * ky) for p, r in a]
    q.polygon(P((26, 2), (44, 2), (44, 40), (40, 52), (28, 58), (2, 58), (2, 45), (22, 45), (26, 41)), fill=255)
    q.polygon(P((50, 2), (84, 2), (96, 8), (98, 18), (96, 28), (86, 34), (99, 58), (80, 58), (66, 34), (66, 24), (76, 24), (80, 21), (80, 16), (76, 13), (66, 13), (66, 58), (50, 58)), fill=255)
    m = m.resize((w, h), Image.LANCZOS)
    im = Image.new("RGBA", (w, h), (*col, 0))
    im.paste(Image.new("RGBA", (w, h), (*col, 255)), (0, 0), m)
    return im


def wheelchair(d, x, y, k, fg, bg):
    """車いすの図"""
    d.rounded_rectangle((x, y, x + 100 * k, y + 100 * k), 9 * k, fill=bg)
    P = lambda *a: [(x + p * k, y + q * k) for p, q in a]
    d.ellipse((x + 37 * k, y + 9 * k, x + 51 * k, y + 23 * k), fill=fg)
    d.line(P((44, 26), (47, 52), (67, 53), (75, 76), (84, 73)), fill=fg, width=int(7 * k), joint="curve")
    d.line(P((46, 37), (64, 37)), fill=fg, width=int(6 * k))
    d.arc((x + 22 * k, y + 38 * k, x + 70 * k, y + 88 * k), 25, 262, fill=fg, width=int(6 * k))


def mark_atlas(var):
    V = S.VARIANTS[var]
    ink, green = (52, 54, 56), (32, 132, 78)
    im = Image.new("RGBA", ATLAS, (*ink, 0))
    d = ImageDraw.Draw(im)
    R = lambda n: RECT[n]
    for car, no in V["cars"]:
        x, y, w, h = R("number_" + car)                      # 「クモハE129-6」
        kana, num = word(S.FORM[car], KANJI, 200, 5), word(no, LATIN % "Bold", 220, 0, .92)
        tw = kana.width * 74 / kana.height + 10 + num.width * 92 / num.height
        a = put(im, kana, x + (w - tw) / 2, y + 24, ink, 74)
        put(im, num, a + 10, y + 8, ink, 92)
        x, y, w, h = R("depot_" + car)                       # 「新ニイ / 定員 140」
        a = put(im, word("新", KANJI, 200, 4), x + 14, y + 6, ink, 66)
        put(im, word("ニイ", KANJI, 200, 4), a + 10, y + 30, ink, 40)
        a = put(im, word("定員", KANJI, 200, 4), x + 14, y + 90, ink, 44)
        put(im, word(str(S.CAPACITY[car]), LATIN % "Bold", 200, 0, .9), a + 12, y + 92, ink, 42)
    for n, c in (("jr_green", green), ("jr_gray", (128, 130, 132))):
        x, y, w, h = R(n)
        im.paste(jr(w, h, c), (x, y))
    x, y, w, h = R("unit")
    center(im, word(" ".join(V["unit"]), LATIN % "Regular", 220, 5, .92), x, y + 16, w, (232, 236, 240), 104)
    x, y, w, h = R("p")
    d.rectangle((x + 4, y + 8, x + w - 5, y + h - 9), outline=(*ink, 255), width=5)
    center(im, word("P Ps", LATIN % "Bold", 200, 0, .95), x, y + 30, w, ink, 62)
    for n, s in (("one", "1"), ("two", "2")):
        x, y, w, h = R(n)
        d.ellipse((x + 8, y + 8, x + w - 8, y + h - 8), outline=(*ink, 255), width=7)
        center(im, word(s, LATIN % "Bold", 200), x, y + 28, w, ink, 64)
    x, y, w, h = R("arrow")                                   # ジャッキの位置
    d.polygon([(x + 50, y + 10), (x + 88, y + 60), (x + 62, y + 60), (x + 62, y + 118), (x + 38, y + 118), (x + 38, y + 60), (x + 12, y + 60)], fill=(*ink, 255))
    x, y, w, h = R("wheel")
    wheelchair(d, x + 2, y + 2, 1.96, (248, 248, 248, 255), (28, 90, 172, 255))
    x, y, w, h = R("plate")                                   # 半自動扉の案内（押しボタンの上の板）
    d.rounded_rectangle((x + 4, y + 4, x + w - 5, y + h - 5), 8, fill=(206, 204, 198, 255), outline=(140, 138, 132, 255), width=3)
    center(im, word("ランプ点灯中", KANJI, 100, 2, .9), x, y + 26, w, (196, 40, 40), 26)
    center(im, word("ボタンを押せば", KANJI, 100, 1, .9), x, y + 62, w, (40, 40, 44), 24)
    center(im, word("ドアが開きます", KANJI, 100, 1, .9), x, y + 96, w, (40, 40, 44), 24)
    c = x + w // 2
    d.polygon([(c - 7, y + 134), (c + 7, y + 134), (c + 7, y + 192), (c + 30, y + 178), (c + 30, y + 196), (c, y + 230), (c - 30, y + 196), (c - 30, y + 178), (c - 7, y + 192)], fill=(222, 168, 20, 255))
    for px in (x + 16, x + w - 17):
        for py in (y + 16, y + h - 17):
            d.ellipse((px - 6, py - 6, px + 6, py + 6), fill=(120, 118, 112, 255))
    x, y, w, h = R("crew")
    center(im, word("乗務員室", KANJI, 160, 4), x, y + 8, w, ink, 40)
    x, y, w, h = R("door")                                    # 扉の「ひらくドアにご注意」
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 14, fill=(232, 184, 30, 255))
    d.rounded_rectangle((x + 8, y + 8, x + w - 9, y + 96), 10, fill=(24, 24, 26, 255))
    center(im, word("ひらくドアにご注意", KANJI, 160, 5), x, y + 32, w, (240, 196, 40), 40)
    center(im, word("Watch your hands", LATIN % "Bold", 100), x, y + 108, w, (30, 30, 32), 26)
    x, y, w, h = R("wheel_big")
    wheelchair(d, x + 2, y + 2, 2.94, (248, 248, 248, 255), (28, 90, 172, 255))
    x, y, w, h = R("hatch")
    center(im, word("ドアコック", KANJI, 160, 3), x, y + 10, w, (180, 40, 36), 34)
    x, y, w, h = R("warn")
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(240, 200, 30, 255))
    d.polygon([(x + 45, y + 12), (x + 82, y + 78), (x + 8, y + 78)], fill=(20, 20, 20, 255))
    d.line([(x + 45, y + 32), (x + 45, y + 58)], fill=(240, 200, 30, 255), width=8)
    center(im, word("高圧", KANJI, 160, 5), x + 86, y + 26, 110, (20, 20, 20), 42)
    x, y, w, h = R("sustina")
    d.rounded_rectangle((x + 2, y + 2, x + w - 3, y + h - 3), 26, fill=(196, 194, 188, 255), outline=(120, 118, 112, 255), width=3)
    center(im, word("sustina", LATIN % "BoldItalic", 160), x, y + 22, w, (150, 124, 60), 44)
    return im


# ---- 行先表示（LED） ---------------------------------------------------------------
def led(im, box, dots, draw, back=(10, 12, 16)):
    """dots = (横, 縦) の点の絵を描いて、丸い発光点の並びに広げる"""
    x0, y0, x1, y1 = box
    a = Image.new("RGB", dots, (0, 0, 0))
    draw(a)
    W, Hh = x1 - x0, y1 - y0
    b = np.asarray(a.resize((W, Hh), Image.NEAREST), float)
    u, v = (np.arange(W) + .5) / W * dots[0] % 1 - .5, (np.arange(Hh) + .5) / Hh * dots[1] % 1 - .5
    k = np.clip((.52 - np.hypot(u[None], v[:, None])) / .16, 0, 1)[..., None]
    glow = np.asarray(Image.fromarray(np.uint8(b)).filter(ImageFilter.GaussianBlur(5)), float)
    out = np.array(back, float) + (np.array([26, 27, 30.0]) - back) * k * (b.sum(2, keepdims=True) < 30) + b * k + .22 * glow
    im.paste(Image.fromarray(np.uint8(np.clip(out, 0, 255))), (x0, y0))


def pix(a, s, x, y, h, col, w=None, bold=0, font=KANJI):
    """点の絵に文字を入れる（2 値）"""
    m = word(s, font, 160, bold)
    m = m.resize((w or max(1, round(m.width * h / m.height)), h), Image.LANCZOS).point(lambda q: 255 if q > 96 else 0)
    a.paste(Image.new("RGB", m.size, col), (x, y), m)
    return x + m.width


def dest(var):
    """上半分: 前面、下半分: 側面。2 両はワンマン運転の水上行、4 両は普通の長岡行"""
    im = Image.new("RGB", (1024, 768), (8, 9, 12))
    amber, white, pink, blue = (255, 176, 60), (240, 246, 255), (226, 40, 120), (30, 70, 210)
    name, roman = ("水上", "MINAKAMI") if var == "a" else ("長岡", "NAGAOKA")

    def front(a):
        d = ImageDraw.Draw(a)
        if var == "a":
            d.rectangle((1, 1, 39, 46), fill=pink)
            pix(a, "ワン", 5, 6, 16, white, 31, 4)
            pix(a, "マン", 5, 26, 16, white, 31, 4)
        else:
            d.rectangle((1, 1, 39, 46), fill=blue)
            pix(a, "普", 11, 3, 19, white, 19, 3)
            pix(a, "通", 11, 25, 19, white, 19, 3)
        for i, c in enumerate(name):
            pix(a, c, 46 + 42 * i, 3, 31, white, 34, 5)
        pix(a, roman, 52, 38, 8, white, 66, 4, LATIN % "Bold")

    def side(a):
        d = ImageDraw.Draw(a)
        d.rectangle((1, 1, 40, 30), fill=pink if var == "a" else blue)
        pix(a, "ワンマン" if var == "a" else "普通", 3, 6 if var == "b" else 9, 20 if var == "b" else 13, white, 36, 3)
        for i, c in enumerate(name):
            pix(a, c, 47 + 25 * i, 1, 17, white, 19, 3)
        pix(a, "行", 104, 6, 12, white, 13, 2)
        pix(a, "上越線" if var == "b" else "上越線経由", 47, 20, 11, amber, None, 0)
    led(im, (0, 0, 1024, 384), (128, 48), front)
    led(im, (0, 384, 1024, 768), (128, 32), side)
    return im


DEST_UV = {"dest_front": (0, .5, 1, 1), "dest_side": (0, 0, 1, .5)}


def _noise(h, w, cells, rng, wrap=False):
    g = rng.random((cells[0] + (0 if wrap else 2), cells[1] + (0 if wrap else 2)))
    if wrap:
        g = np.pad(g, 3, "wrap")
        k = np.asarray(Image.fromarray(np.uint8(g * 255)).resize((round(w * g.shape[1] / cells[1]), round(h * g.shape[0] / cells[0])), Image.BICUBIC), float) / 255
        y, x = round(3 * h / cells[0]), round(3 * w / cells[1])
        return k[y:y + h, x:x + w]
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(car, W=4096, Hh=768):
    """1 両分。横 = (p + .1) / 21.2、縦 = 断面に沿った長さ (shell.tex)。

    側板: 横向きのヘアラインの濃淡、板のつなぎの明るさの差、裾と台車まわりの鉄粉、扉や窓の角の雨だれ。屋根: すすと足跡のむら"""
    rng = np.random.default_rng(1290 + S.CARS.index(car))
    p = (np.arange(W) + .5) / W * 21.2 - .1
    v = np.clip(((np.arange(Hh) + .5) / Hh - .01) / .98, 0, 1) * H.VMAX
    z = H.z_of(v)
    head = car in S.HEADS
    roof = np.clip((v - H.v_of(3.236)) / .03, 0, 1)[:, None]
    d = p - S.P0
    D, Z = np.meshgrid(d, z)
    n1, n2 = _noise(Hh, W, (6, 60), rng), _noise(Hh, W, (14, 150), rng)
    st, st2 = _noise(Hh, W, (2, 900), rng), _noise(Hh, W, (3, 2000), rng)
    hair = .5 * _noise(Hh, W, (380, 26), rng) + .5 * _noise(Hh, W, (190, 60), rng)      # 横のヘアライン
    steel = (Z < 3.24) & (D > (S.D_MASK if head else -9))
    dark = np.zeros((Hh, W))
    dark += .13 * (hair - .5) * steel + .05 * (n1 - .5) * steel
    dark += .13 * np.clip((1.40 - Z) / .45, 0, 1) ** 1.5 * (.4 + .9 * n1)
    for c in S.BOGIES:
        dark += .13 * np.clip(1.1 - np.hypot((D - c) / 1.9, (Z - .95) / .70), 0, 1) * (.3 + 1.0 * n2)
    for e, sg in ((19.45, 1),) + (() if head else ((.55, -1),)):
        dark += .12 * np.clip((D - e) * sg / .35, 0, 1) * (.4 + .9 * n2)
    dark += .040 * np.clip(st - .55, 0, 1) * 2.2 * steel * np.clip((Z - 1.5) / 1.4, .1, 1)
    dark += .030 * np.clip(st2 - .62, 0, 1) * 2.4 * steel

    def edge(x0, x1, z0, z1, r, wd, k):
        """角の丸い四角の縁につく影"""
        c = slice(*np.searchsorted(d, (x0 - 4 * wd, x1 + 4 * wd)))
        ax, az = np.maximum(x0 + r - D[:, c], D[:, c] - x1 + r), np.maximum(z0 + r - Z[:, c], Z[:, c] - z1 + r)
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0) - r
        dark[:, c] = np.maximum(dark[:, c], k * np.exp(-(o / wd) ** 2))
    w = S.side(car, "L")
    for c in S.DOORS:
        edge(c - .65, c + .65, 1.13, 2.985, .1, .026, .20)
        for s in (-1, 1):                                    # 扉の角から下へのすじ
            x = c + s * .70
            k = slice(*np.searchsorted(d, (x - .1, x + .1)))
            dark[:, k] += .10 * np.exp(-((D[:, k] - x) / .018) ** 2) * np.clip(1 - (2.9 - Z[:, k]) / 1.6, 0, 1) * (Z[:, k] < 2.9) * (.4 + st[:, k])
    for q in w["win"]:
        edge(q[0] - .038, q[1] + .038, S.Z_WIN[0] - .038, S.Z_WIN[1] + .038, .15, .012, .10)
        for x in (q[0] + .10, q[1] - .10):
            k = slice(*np.searchsorted(d, (x - .12, x + .12)))
            ln = rng.uniform(.2, .5)
            dark[:, k] += .10 * np.exp(-((D[:, k] - x) / rng.uniform(.015, .03)) ** 2) * np.clip(1 - (1.89 - Z[:, k]) / ln, 0, 1) * (Z[:, k] < 1.89)
    if head:                                                 # 前面: 裾の水あか
        dark += .05 * np.clip((1.2 - Z) / .3, 0, 1) * (D < S.D_MASK) * n2
    soot = .04 + .16 * n1 * _noise(Hh, W, (5, 22), rng) + .12 * np.clip(_noise(Hh, W, (30, 260), rng) - .5, 0, 1) + .06 * st2
    if car in S.PANTO:
        soot += .20 * np.clip(1.2 - np.abs(D - 17.2) / 2.0, 0, 1) * (.5 + .7 * n2)
    soot += .08 * np.clip(1.2 - np.abs(D - 11) / 3.4, 0, 1) * n2
    g = np.clip(.965 - dark, .45, 1)
    side = np.stack([g ** .93, g, g ** 1.10], -1)
    rf = np.clip(1 - soot, .35, 1)
    rf = np.stack([rf ** .98, rf, rf ** 1.03], -1)
    out = side * (1 - roof[..., None]) + rf * roof[..., None]
    return Image.fromarray(np.uint8(np.clip(out, 0, 1) * 255)[::-1])


def grime_atlas():
    """4 両分を縦に並べる（上から S.CARS の順）"""
    im = Image.new("RGB", (4096, 768 * len(S.CARS)))
    for i, car in enumerate(S.CARS):
        im.paste(grime(car), (0, 768 * i))
    return im


def dust(n=1024):
    """床下の鉄粉・泥はね・さび。1 m 四方のくり返し"""
    rng = np.random.default_rng(129)
    N = lambda c, w=None: _noise(n, n, (c, w or c), rng, True)
    a = .5 * N(4) + .3 * N(11) + .2 * N(37)
    b = np.clip((N(9) * .6 + N(48) * .4 - .56) * 4, 0, 1)
    s = N(3, 64)
    fine = rng.normal(0, .030, (n, n))
    base = np.array([134, 128, 121.0])
    c = base[None, None] * (.56 + .54 * a + .12 * s + fine)[..., None]
    c = c * (1 - .20 * b[..., None]) + np.array([118, 98, 80.0]) * .20 * b[..., None]
    spots = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(spots)
    for _ in range(420):                                     # 泥はねの白い点
        x, y, r = *rng.uniform(6, n - 6, 2), rng.exponential(1.2) + .6
        d.ellipse((x - r, y - r, x + r, y + r), fill=int(rng.uniform(40, 130)))
    k = np.asarray(spots.filter(ImageFilter.GaussianBlur(.6)), float)[..., None] / 255
    return Image.fromarray(np.uint8(np.clip(c * (1 - k) + np.array([176, 168, 156.0]) * k, 0, 255)))


def moquette(n=512):
    """淡い赤の地に、赤紫と橙の四角が散る織り柄（一般席）。0.4 m のくり返し"""
    rng = np.random.default_rng(129)
    im = Image.new("RGB", (n, n), (207, 126, 121))
    d = ImageDraw.Draw(im)
    k = 16
    s = n // k
    pal = [(204, 118, 116), (209, 128, 122), (199, 111, 114), (184, 104, 116), (176, 100, 116), (213, 138, 114), (215, 142, 120), (193, 102, 108)]
    for i in range(k):
        for j in range(k):
            c = pal[rng.choice(len(pal), p=[.22, .2, .16, .12, .08, .09, .06, .07])]
            d.rectangle((i * s, j * s, i * s + s - 1, j * s + s - 1), fill=c)
            e = tuple(int(q * .86) for q in c)
            for m in range(4, s, 8):                         # 織り目
                (d.line([(i * s + m, j * s), (i * s + m, j * s + s - 1)], fill=e, width=1) if (i + j) % 2 else d.line([(i * s, j * s + m), (i * s + s - 1, j * s + m)], fill=e, width=1))
    a = np.asarray(im.filter(ImageFilter.GaussianBlur(.7)), float)
    return Image.fromarray(np.uint8(np.clip(a * (1 + rng.normal(0, .05, (n, n, 1))), 0, 255)))


def stripe(n=512):
    """優先席の背: 赤と黒の波打つ斜めの縞"""
    rng = np.random.default_rng(130)
    y, x = np.mgrid[0:n, 0:n] / n
    q = (x * 3 + y * 3 + .07 * np.sin(2 * np.pi * (x * 6 + y * 3))) % 1
    k = np.clip((np.abs(q - .5) - .22) / .03, 0, 1)[..., None]
    a = np.array([44, 24, 30.0]) * (1 - k) + np.array([172, 28, 50.0]) * k
    return Image.fromarray(np.uint8(np.clip(a * (1 + rng.normal(0, .07, (n, n, 1))), 0, 255)))


def gauges():
    """上半分: 計器盤（圧力計、速度計、表示灯、右の車両情報モニター）、下半分: スイッチと札"""
    im = Image.new("RGB", (2048, 1024), (40, 46, 54))
    d = ImageDraw.Draw(im)
    f, fs = ImageFont.truetype(LATIN % "Regular", 34), ImageFont.truetype(KANJI, 26)

    def meter(x, y, r, top, step, val, unit, sub=5):
        d.ellipse((x - r - 14, y - r - 14, x + r + 14, y + r + 14), fill=(20, 22, 26))
        d.ellipse((x - r, y - r, x + r, y + r), fill=(18, 20, 22), outline=(130, 132, 134), width=5)
        n = int(top / step) * sub
        for k in range(n + 1):
            a = math.radians(135 + 270 * k / n)
            q = .80 if k % sub == 0 else .87
            d.line([(x + r * .95 * math.cos(a), y + r * .95 * math.sin(a)), (x + r * q * math.cos(a), y + r * q * math.sin(a))], fill=(240, 240, 236), width=6 if k % sub == 0 else 3)
            if k % sub == 0:
                d.text((x + r * .62 * math.cos(a), y + r * .62 * math.sin(a)), str(k // sub * step), font=f, fill=(240, 240, 236), anchor="mm")
        d.text((x, y + r * .38), unit, font=f, fill=(200, 200, 196), anchor="mm")
        a = math.radians(135 + 270 * val / top)
        d.line([(x - 22 * math.cos(a), y - 22 * math.sin(a)), (x + r * .80 * math.cos(a), y + r * .80 * math.sin(a))], fill=(240, 90, 40), width=9)
        d.ellipse((x - 16, y - 16, x + 16, y + 16), fill=(90, 92, 96))
    meter(230, 250, 165, 1000, 200, 760, "kPa", 4)
    meter(690, 250, 205, 140, 20, 0, "km/h", 4)
    for i, (t, c) in enumerate((("戸じめ", (250, 214, 120)), ("ATS-P", (90, 220, 120)), ("ATS-Ps", (90, 220, 120)), ("事故", (70, 30, 30)), ("定速", (60, 62, 66)), ("回生", (60, 62, 66)))):
        x, y = 960, 74 + 62 * i
        d.rounded_rectangle((x, y, x + 150, y + 50), 6, fill=c, outline=(16, 18, 20), width=3)
        d.text((x + 75, y + 25), t, font=fs, fill=(24, 24, 24) if sum(c) > 250 else (190, 190, 190), anchor="mm")
    x0, y0, x1, y1 = 1190, 44, 1980, 470                      # 車両情報モニター
    d.rounded_rectangle((x0 - 18, y0 - 18, x1 + 18, y1 + 18), 18, fill=(18, 20, 22))
    d.rectangle((x0, y0, x1, y1), fill=(14, 28, 62))
    d.rectangle((x0, y0, x1, y0 + 48), fill=(40, 88, 170))
    d.text((x0 + 16, y0 + 24), "運転情報", font=fs, fill=(250, 250, 250), anchor="lm")
    d.text((x1 - 16, y0 + 24), "12:29  上越線", font=fs, fill=(250, 250, 250), anchor="rm")
    for i in range(4):
        q = x0 + 40 + 185 * i
        d.rounded_rectangle((q, y0 + 80, q + 165, y0 + 170), 8, fill=(28, 58, 110), outline=(120, 170, 230), width=3)
        d.text((q + 82, y0 + 106), f"{i + 1}号車", font=fs, fill=(230, 240, 250), anchor="mm")
        d.rectangle((q + 18, y0 + 130, q + 147, y0 + 152), fill=(70, 200, 120))
    for i in range(3):
        d.line([(x0 + 40, y0 + 216 + 52 * i), (x1 - 40, y0 + 216 + 52 * i)], fill=(60, 100, 160), width=2)
        d.text((x0 + 50, y0 + 242 + 52 * i), ("主回路電圧  1500 V", "空気だめ     780 kPa", "車内温度     24 ℃")[i], font=fs, fill=(220, 232, 246), anchor="lm")
    d.rectangle((x0, y1 - 46, x1, y1), fill=(30, 60, 116))
    for i in range(5):
        d.rounded_rectangle((x0 + 20 + 152 * i, y1 - 40, x0 + 160 + 152 * i, y1 - 6), 5, fill=(190, 204, 222))
    d.rectangle((0, 512, 2048, 1024), fill=(48, 54, 62))
    for i in range(14):                                      # スイッチとボタン
        x = 130 + 138 * i
        if i % 3 == 0:
            d.ellipse((x - 34, 640, x + 34, 708), fill=((170, 40, 36), (220, 218, 212), (40, 130, 70))[i // 3 % 3], outline=(14, 16, 16), width=6)
        else:
            d.rounded_rectangle((x - 24, 620, x + 24, 724), 8, fill=(18, 20, 20))
            d.rectangle((x - 9, 636, x + 9, 676), fill=(200, 200, 194))
        d.rectangle((x - 50, 752, x + 50, 784), fill=(222, 222, 218))
        d.text((x, 768), ("前灯", "室内灯", "冷房", "暖房", "放送", "ブザ", "ワイパ")[i % 7], font=ImageFont.truetype(KANJI, 24), fill=(30, 30, 32), anchor="mm")
    for i in range(5):
        d.rounded_rectangle((180 + 350 * i, 850, 460 + 350 * i, 950), 10, fill=(30, 34, 38), outline=(120, 124, 128), width=4)
    return im


def signs(var):
    """車内の案内。1024×1024"""
    im = Image.new("RGB", (1024, 1024), (236, 234, 228))
    d = ImageDraw.Draw(im)
    F = lambda n: ImageFont.truetype(KANJI, n)
    end = "水上" if var == "a" else "長岡"
    x, y, w, h = SIGN["fare"]                                  # 運賃表の液晶（仕切りの上）
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(246, 248, 250))
    d.text((x + 16, y + 34), "次は  越後湯沢", font=F(36), fill=(24, 28, 40), anchor="lm")
    d.text((x + w - 14, y + 36), "Echigo-Yuzawa", font=ImageFont.truetype(LATIN % "Bold", 26), fill=(60, 90, 170), anchor="rm")
    rng = np.random.default_rng(1)
    for r in range(6):
        for c in range(9):
            a, b = x + 8 + c * 61, y + 72 + r * 40
            d.rectangle((a, b, a + 57, b + 36), fill=(28, 60, 140) if c == 0 else (250, 250, 250), outline=(120, 140, 180))
            if c == 0:
                d.text((a + 28, b + 18), f"{r * 8 + 1}", font=F(20), fill=(250, 250, 250), anchor="mm")
            elif rng.random() < .8:
                d.text((a + 28, b + 18), str(int(rng.integers(15, 118)) * 10), font=F(18), fill=(30, 34, 60), anchor="mm")
    x, y, w, h = SIGN["led"]                                   # かもいの LED

    def f(a):
        pix(a, "この電車は", 4, 5, 13, (255, 150, 40), None, 1)
        pix(a, end + "行です", 76, 5, 13, (255, 150, 40), None, 1)
    led(im, (x, y, x + w, y + h), (168, 24), f, (16, 14, 14))
    x, y, w, h = SIGN["lcd"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(20, 60, 130))
    d.rectangle((x, y + 40, x + w - 1, y + 150), fill=(244, 246, 250))
    d.text((x + 14, y + 21), "上越線  " + end + "行", font=F(24), fill=(250, 250, 250), anchor="lm")
    d.text((x + w / 2, y + 90), "越後湯沢", font=F(56), fill=(20, 24, 40), anchor="mm")
    d.text((x + w / 2, y + 134), "Echigo-Yuzawa", font=ImageFont.truetype(LATIN % "Regular", 20), fill=(60, 64, 80), anchor="mm")
    d.line([(x + 20, y + 176), (x + w - 20, y + 176)], fill=(250, 210, 60), width=7)
    for i in range(6):
        c = x + 24 + i * 54
        d.ellipse((c - 9, y + 167, c + 9, y + 185), fill=(250, 250, 250), outline=(230, 80, 60) if i == 1 else (120, 140, 180), width=3)
    x, y, w, h = SIGN["sticker"]                               # 扉の窓の下の注意
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(22, 22, 24))
    d.rectangle((x, y + 42, x + w - 1, y + h - 1), fill=(236, 190, 30))
    d.text((x + w / 2, y + 21), "ドアにご注意", font=F(20), fill=(240, 200, 50), anchor="mm")
    x, y, w, h = SIGN["button"]                                # 半自動扉の開閉ボタン
    d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 6, fill=(186, 184, 178), outline=(120, 118, 114), width=2)
    for k, (c, t, zz) in enumerate((((40, 170, 90), "あける", 72), ((210, 50, 70), "しめる", 172))):
        d.ellipse((x + 14, y + zz - 26, x + 66, y + zz + 26), fill=c)
        d.ellipse((x + 21, y + zz - 19, x + 59, y + zz + 19), fill=(238, 238, 234))
        q = 1 if k == 0 else -1
        for e in (-1, 1):
            a, b = x + 40 + e * 5 * (1 if q > 0 else 2.2), x + 40 + e * 5 * (2.6 if q > 0 else 1)
            d.line([(a, y + zz - 9), (b, y + zz), (a, y + zz + 9)], fill=(24, 24, 26), width=5)
        d.text((x + 40, y + (26 if k == 0 else 218)), t, font=F(20), fill=(20, 110, 60) if k == 0 else (190, 30, 50), anchor="mm")
    x, y, w, h = SIGN["priority"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(36, 134, 70))
    d.text((x + w / 2, y + 34), "優先席", font=F(44), fill=(250, 250, 250), anchor="mm")
    d.rectangle((x + 8, y + 66, x + w - 9, y + 124), fill=(246, 248, 246))
    for i in range(4):
        c = x + 30 + i * 44
        d.ellipse((c - 6, y + 72, c + 6, y + 84), fill=(36, 80, 150))
        d.line([(c, y + 86), (c + 2, y + 102), (c + 13, y + 103), (c + 15, y + 119)], fill=(36, 80, 150), width=8)
    d.text((x + w / 2, y + 138), "Priority Seat", font=ImageFont.truetype(LATIN % "Bold", 17), fill=(250, 250, 250), anchor="mm")
    x, y, w, h = SIGN["sos"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(200, 30, 36))
    d.text((x + w / 2, y + 46), "SOS", font=ImageFont.truetype(LATIN % "Bold", 58), fill=(252, 252, 252), anchor="mm")
    d.text((x + w / 2, y + 100), "非常通報器", font=F(26), fill=(252, 252, 252), anchor="mm")
    d.text((x + w / 2, y + 138), "Emergency", font=ImageFont.truetype(LATIN % "Bold", 20), fill=(252, 252, 252), anchor="mm")
    x, y, w, h = SIGN["no_smoke"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(104, 110, 118))
    d.ellipse((x + 25, y + 25, x + 165, y + 165), fill=(244, 244, 244), outline=(210, 40, 44), width=15)
    d.rectangle((x + 58, y + 98, x + 120, y + 110), fill=(30, 30, 32))
    d.line([(x + 48, y + 48), (x + 142, y + 142)], fill=(210, 40, 44), width=13)
    x, y, w, h = SIGN["toilet"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(226, 200, 200))
    for i, c in enumerate(((40, 40, 44),) * 2):
        q = x + 36 + 48 * i
        d.ellipse((q - 10, y + 14, q + 10, y + 34), fill=c)
        d.polygon([(q - 15, y + 38), (q + 15, y + 38), (q + 9, y + 88), (q - 9, y + 88)] if i == 0 else [(q - 8, y + 38), (q + 8, y + 38), (q + 19, y + 74), (q - 19, y + 74)], fill=c)
    wheelchair(d, x + 30, y + 110, .62, (250, 250, 250), (40, 40, 44))
    x, y, w, h = SIGN["exit"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(250, 250, 250), outline=(180, 180, 176))
    d.text((x + w / 2, y + 50), "非常用ドアコック", font=F(28), fill=(200, 40, 40), anchor="mm")
    x, y, w, h = SIGN["ext"]
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(196, 28, 32))
    d.text((x + w / 2, y + 42), "消火器", font=F(48), fill=(252, 252, 252), anchor="mm")
    d.text((x + w / 2, y + 98), "Fire Extinguisher", font=ImageFont.truetype(LATIN % "Bold", 24), fill=(252, 252, 252), anchor="mm")
    for car, no in S.VARIANTS[var]["cars"]:                  # 車内の車号札
        x, y, w, h = SIGN["number_" + car]
        d.rounded_rectangle((x, y, x + w - 1, y + h - 1), 12, fill=(92, 98, 106))
        a = put(im, word(S.FORM[car], KANJI, 160, 4), x + 26, y + 42, (246, 246, 246), 32)
        put(im, word(no, LATIN % "Bold", 160), a + 8, y + 36, (246, 246, 246), 38)
    x, y, w, h = SIGN["map"]                                   # 路線図（架空の図案。線の形だけ）
    d.rectangle((x, y, x + w - 1, y + h - 1), fill=(250, 250, 248), outline=(150, 150, 150), width=3)
    d.rectangle((x + 3, y + 3, x + w - 4, y + 56), fill=(34, 110, 70))
    d.text((x + 20, y + 30), "路線のご案内", font=F(32), fill=(250, 250, 250), anchor="lm")
    for c, pts in (((230, 140, 40), ((40, 380), (140, 330), (300, 300), (420, 210), (550, 110))), ((60, 140, 210), ((300, 300), (330, 380), (430, 410))), ((60, 170, 100), ((140, 330), (200, 230), (330, 180), (420, 210))), ((210, 60, 90), ((40, 250), (140, 330)))):
        q = [(x + a, y + b) for a, b in pts]
        d.line(q, fill=c, width=12, joint="curve")
        for (a, b), (e, g) in zip(q[:-1], q[1:]):
            for t in (0, .33, .66, 1):
                u, v2 = a + (e - a) * t, b + (g - b) * t
                d.ellipse((u - 7, v2 - 7, u + 7, v2 + 7), fill=(252, 252, 252), outline=(60, 60, 60), width=2)
    return im


def poster():
    """架空の広告。上段: 中づり 4 種、下段: 窓の上と戸袋の広告 4 種。それぞれ実物の縦横比で描いてから 512 角に縮める"""
    im = Image.new("RGB", (2048, 1024), (236, 234, 226))
    rng = np.random.default_rng(129)

    def hills(d, box, sky, cols, snow=False):
        x0, y0, x1, y1 = box
        for y in range(y0, y1):
            k = (y - y0) / (y1 - y0)
            d.line([(x0, y), (x1 - 1, y)], fill=tuple(int(a + (b - a) * k) for a, b in zip(sky[0], sky[1])))
        for i, c in enumerate(cols):
            base = y0 + (y1 - y0) * (.45 + .17 * i)
            xs = np.linspace(x0, x1 - 1, 24)
            ys = base - (y1 - y0) * (.18 - .03 * i) * np.convolve(rng.random(28), np.ones(5) / 5, "valid") * 1.6
            d.polygon([(x0, y1)] + list(zip(xs, ys)) + [(x1 - 1, y1)], fill=c)
            if snow and i == 0:
                d.line(list(zip(xs, ys)), fill=(250, 250, 252), width=12)

    def text(d, s, xy, size, col, bold=2):
        d.text(xy, s, font=ImageFont.truetype(KANJI, size), fill=col, stroke_width=bold, stroke_fill=col)
    A = [("雪どけの魚沼へ", "山菜と温泉の旅", ((120, 176, 220), (232, 242, 246)), [(204, 218, 230), (120, 164, 120), (86, 132, 74)], True),
         ("新米のたより", "棚田を歩く秋", ((130, 184, 214), (246, 236, 200)), [(126, 158, 120), (166, 180, 84), (226, 188, 70)], False),
         ("海へ沈む夕日", "越後の海辺の駅", ((236, 150, 90), (250, 214, 150)), [(150, 96, 96), (92, 80, 110), (52, 62, 96)], False),
         ("花火の夜", "信濃川の夏まつり", ((16, 20, 52), (52, 48, 96)), [(34, 34, 64), (26, 28, 52), (18, 20, 40)], False)]
    for i, (a, b, sky, cols, snow) in enumerate(A):
        p = Image.new("RGB", (1020, 720), (246, 244, 236))
        d = ImageDraw.Draw(p)
        hills(d, (20, 20, 1000, 540), sky, cols, snow)
        if i == 3:
            for cx, cy, r, c in ((640, 150, 110, (250, 200, 90)), (820, 230, 84, (240, 110, 130)), (470, 230, 64, (120, 210, 240))):
                for k in range(26):
                    q = 2 * math.pi * k / 26
                    d.line([(cx + r * .25 * math.cos(q), cy + r * .25 * math.sin(q)), (cx + r * math.cos(q), cy + r * math.sin(q))], fill=c, width=5)
        text(d, a, (56, 56), 112, (250, 250, 250), 5)
        text(d, b, (56, 570), 88, (60, 60, 70), 3)
        d.rectangle((830, 590, 980, 680), fill=cols[1])
        im.paste(p.resize((512, 512), Image.LANCZOS), (512 * i, 0))
    B = [("ワンマン運転のご案内", (196, 60, 110)), ("車内ではお静かに", (38, 96, 160)), ("きっぷは駅で", (30, 122, 82)), ("忘れ物にご注意", (186, 72, 40))]
    for i, (a, c) in enumerate(B):
        p = Image.new("RGB", (1100, 700), (250, 249, 244))
        d = ImageDraw.Draw(p)
        d.rectangle((16, 16, 1084, 190), fill=c)
        text(d, a, (48, 56), 92, (250, 250, 250), 3)
        for k in range(6):
            d.rectangle((48, 240 + 66 * k, 460 + int(rng.integers(0, 200)), 264 + 66 * k), fill=(150, 150, 152))
        hills(d, (720, 230, 1070, 660), ((200, 220, 236), (240, 240, 240)), [c])
        im.paste(p.resize((512, 512), Image.LANCZOS), (512 * i, 512))
    return im


def _files(var):
    return (("mark", f"e129_{var}_mark.png", lambda: mark_atlas(var)), ("dest", f"e129_{var}_dest.png", lambda: dest(var)), ("sign", f"e129_{var}_sign.png", lambda: signs(var)),
            ("grime", "e129_grime.jpg", grime_atlas), ("dust", "e129_dust.jpg", dust), ("seat", "e129_seat.jpg", moquette), ("stripe", "e129_stripe.jpg", stripe),
            ("gauges", "e129_gauges.jpg", gauges), ("poster", "e129_poster.jpg", poster))


def write(var, outdir, reuse=False, only=None):
    """画像を outdir に書き、{名前: 場所} を返す。mark, dest, sign のほかは編成によらず同じ"""
    os.makedirs(outdir, exist_ok=True)
    out = {}
    for k, name, f in _files(var):
        path = os.path.join(outdir, name)
        if not (reuse and os.path.exists(path)) and (only is None or k in only):
            f().save(path, quality=88)
        out[k] = path
    return out


def build(var, outdir, reuse=False):
    """write() した画像を Blender に読み込み、{名前: bpy の画像} を返す"""
    import bpy
    out = {}
    for k, path in write(var, outdir, reuse).items():
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out

