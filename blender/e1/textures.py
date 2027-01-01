"""E1 系の小さな画像。E4 系の描き方 (../e4/textures.py) に、E1 系のマーク・モケット・汚れを足す。

  mark   Max のマーク（新塗装はトキ入り、旧塗装は緑）、車両番号、号車、禁煙、四つ葉、編成番号
  led    行先・座席の表示器
  seat   モケット（2 階自由席の緑、普通席の紫、グリーン席の黄土の縞）[写真]
  grime  塗装に掛けるグレースケールの汚れ（12 両を縦に並べる）

マークの形は、写真の輪郭を読み取った点（1 画素 = spec.LOGO_PX）をベクトルとして描く。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageChops, ImageDraw

import spec as S
from common import e4

_b = e4("textures")
LATIN, KANJI, PAPER, NAVY = _b.LATIN, _b.KANJI, _b.PAPER, (26, 40, 104)
Canvas, spline, grow = _b.Canvas, _b.spline, _b.grow
led_rect, led, SEAT_CLOTH, SEAT_PLAIN, seat_uv = _b.led_rect, _b.led, _b.SEAT_CLOTH, _b.SEAT_PLAIN, _b.seat_uv

ATLAS = _b.ATLAS = (2800, 2040)
RECT = _b.RECT = {   # 名前: (x, y, 幅, 高さ)
    "max": (0, 0, 1880, 1300),
    "nosmoke": (1900, 0, 200, 200), "green": (2120, 0, 300, 300), "jr": (2440, 0, 300, 150), "unit": (2440, 170, 300, 200),
    "plate_a": (1900, 400, 420, 200), "plate_b": (2340, 400, 420, 200), "m1": (1900, 220, 200, 100),
    **{f"no{n}": (1900 + 220 * ((n - 1) % 4), 620 + 230 * ((n - 1) // 4), 200, 220) for n in range(1, 13)},
    **{f"number{n}": (20 + 620 * ((n - 1) % 4), 1320 + 90 * ((n - 1) // 4), 600, 78) for n in range(1, 13)},
}
rect_uv = _b.rect_uv
# マークの画像の範囲（写真の画素）と倍率
LOGO_ORG, LOGO_K = (280.0, 300.0), 2.0

# ---- 新塗装のマーク（写真 rk/2 から読み取った点）-------------------------------------------------
M_ = [(300, 846), (432, 395), (442, 395), (500, 652), (605, 392), (614, 392), (678, 847), (598, 847), (585, 607), (524, 748), (488, 843), (464, 746), (428, 604), (376, 847)]
M_LEFT = [(300, 846), (432, 395), (442, 395), (500, 652), (464, 746), (428, 604), (376, 847)]
RED_ = [(500, 658), (524, 748), (488, 843), (464, 746)]
A_ = [(723, 578), (736, 520), (760, 510), (800, 504), (840, 506), (868, 516), (882, 540), (885, 570), (888, 847), (806, 847), (740, 847), (700, 825), (684, 780), (690, 735), (710, 695), (740, 665), (800, 628), (822, 600), (831, 575),
      (825, 560), (800, 555), (760, 562)]
A_HOLE = [(827, 672), (790, 685), (755, 712), (742, 750), (746, 785), (758, 794), (790, 797), (820, 794)]
X_ = [(890, 507), (962, 505), (1010, 610), (1058, 505), (1128, 503), (1050, 665), (1136, 850), (1064, 850), (1010, 712), (954, 850), (880, 850), (970, 667)]
SHADOW, STRIPE_P = 36.0, 18.3                                # 影のずれと、横縞の周期
# トキ（手前の翼と体は 1 つの輪郭）
T_MAIN = [(826, 422), (822, 410), (812, 397), (800, 386), (782, 375), (750, 354), (714, 327), (714, 326), (748, 339), (782, 353), (758, 338), (739, 327), (740, 326), (764, 333), (788, 344), (774, 333), (762, 324), (763, 323.5), (782, 331),
          (800, 341.5), (791, 331), (784, 322.5), (786, 322.5), (800, 329), (813.5, 340), (806, 331), (801.5, 323.5), (803, 323), (815, 330), (826, 341), (821, 331), (819, 324), (820.5, 323.5), (830, 332), (839, 344.5), (834, 332), (832, 326), (834, 325),
          (842, 335), (850, 347.5), (861.5, 357), (880, 374), (897.5, 386), (909, 390.5), (917.5, 401), (924.5, 411), (930, 421), (940, 442.5), (950, 459), (959.5, 469.5), (955, 472), (937.5, 471.5), (919, 469), (900, 465.5), (865, 455),
          (830, 442.5), (810, 437), (790, 433), (772, 432), (760, 433), (745, 434), (748, 427), (760, 422.5), (775, 416.5), (790, 414), (800, 414.5), (790, 419), (806.5, 415.5), (793, 422.5), (815, 415), (798, 425), (807.5, 426)]
T_BACK = [(861.5, 357), (855, 344), (849, 332), (845, 322), (847, 320.5), (858, 328), (871, 343), (864, 329), (858.5, 317), (860, 315.5), (873, 326), (885.5, 344.5), (879, 328), (874, 315), (876, 314.5), (888, 326), (898, 342.5), (897, 328), (896.5, 319.5),
          (898, 318.5), (904, 332), (910, 349.5), (911, 339), (913, 335), (916, 336), (920, 347), (922.5, 358), (925, 349), (927.5, 347.5), (930, 350), (934, 369), (937, 363), (940, 362.5), (942, 368), (942.5, 387.5), (948, 379), (951, 379), (950, 392),
          (947, 408), (953, 405.5), (955.5, 407), (952, 416), (947.5, 425), (935, 419), (924.5, 411), (909, 390.5), (880, 374)]
T_TAIL = [(924.5, 411), (935, 415), (947.5, 425), (967.5, 437.5), (990, 446), (1015, 457), (1031, 463), (1030, 464.3), (1018, 463), (996, 458), (1022, 466), (1053, 479), (1051, 480), (1022, 475), (994, 467), (1025, 481), (1053, 497), (1051, 498.5), (1022, 490.5),
          (990, 484), (940, 476), (919, 469), (955, 472), (959.5, 469.5), (950, 459), (940, 442.5)]
T_RED = [(745.5, 432.5), (749, 426), (755, 422.5), (761, 422), (767, 427), (765, 431), (757, 433), (749, 434.2)]
T_BEAK = [(701, 451), (710, 444), (725, 436), (740, 429.5), (747, 428.5), (745, 434), (730, 439), (712, 448), (703, 452)]


def logo_toki():
    c = Canvas("max", LOGO_ORG, LOGO_K)
    j = np.vstack
    a = j([spline(A_[:8], 6), A_[8:10], spline(A_[10:], 6)])
    hole = spline(A_HOLE, 6)
    letters = lambda dx: (c.mask(*[np.array(q, float) + (dx, 0) for q in (M_, a, X_)], holes=[hole + (dx, 0)]))
    # 影: 字形を右へずらした濃灰の横縞
    y = np.arange(c.im.height) / (LOGO_K * _b.SS) + LOGO_ORG[1]
    st = Image.fromarray(np.uint8(np.where((((846 - y) % STRIPE_P) < STRIPE_P * .5)[:, None], 255, 0) * np.ones((1, c.im.width), np.uint8)), "L")
    c.paint(ImageChops.multiply(letters(SHADOW), st), (74, 80, 92))
    # 文字: 左の画は濃い青、右の画は青から淡い銀へ
    deep, silver = (34, 66, 146), (196, 208, 224)
    mid = (112, 140, 200)
    c.paint(c.mask([(500, 652), (605, 392), (614, 392), (585, 607), (524, 748)]), c.ramp((515, 690), (605, 430), deep, mid))
    c.paint(c.mask([(604, 392), (614, 392), (678, 847), (598, 847), (585, 607)]), c.ramp((604, 470), (640, 790), mid, silver))
    c.paint(c.mask(M_LEFT), deep)
    c.paint(c.mask(a, holes=[hole]), c.ramp((720, 700), (880, 660), deep, silver))
    c.paint(c.mask([(1058, 505), (1128, 503), (954, 850), (880, 850)]), c.ramp((990, 640), (1100, 515), deep, silver))
    c.paint(c.mask([(890, 507), (962, 505), (1136, 850), (1064, 850)]), c.ramp((1000, 660), (1100, 840), deep, silver))
    c.paint(c.mask(RED_), (214, 26, 46))
    # トキ: 黒い細い輪郭、白から薄桃へのぼかし
    white, pink = (252, 246, 246), (242, 142, 142)
    for q, r in ((T_BACK, ((866, 322), (938, 400), white, pink)), (T_TAIL, ((940, 430), (1040, 490), (252, 214, 212), pink)), (T_MAIN, ((790, 350), (920, 440), white, pink))):
        q = np.array(q, float)
        c.paint(grow(c.mask(q), .75 * LOGO_K * _b.SS), (70, 74, 84))
        c.paint(c.mask(q), c.ramp(*r))
    c.paint(c.mask(spline(T_RED, 3)), (214, 30, 34))
    c.paint(c.mask(spline(T_BEAK, 3)), (72, 80, 98))
    # 帯の中の 2 行
    c.text((471, 880, 946, 909), "Multi Amenity Express", LATIN % "Bold", NAVY)
    _b._jr(c, 490, 936, 15, (36, 140, 70))
    c.text((534, 920, 920, 936), "EAST JAPAN RAILWAY COMPANY", LATIN % "Bold", NAVY)
    return c.image()


# 登場時のマーク: 写真 jt/06 の 5 号車の端（8 倍に拡大した画素）で読んだ点。下の _old で実寸の座標に直す
G_M = [(165, 845), (213, 122), (218, 122), (291, 490), (343, 113), (349, 113), (416, 818), (368, 823), (343, 500), (322, 572), (297, 800), (270, 572), (243, 515), (212, 839)]
G_RED = [(270, 566), (294, 498), (322, 566), (297, 800)]
G_A = [(442, 402), (449, 350), (465, 315), (490, 296), (515, 300), (535, 330), (542, 400), (546, 600), (550, 806), (520, 808), (475, 811), (450, 792), (432, 742), (428, 662), (445, 590), (480, 540), (512, 494), (518, 440), (508, 398), (490, 377), (468, 382)]
G_HOLE = [(518, 556), (490, 600), (470, 650), (462, 700), (472, 730), (495, 740), (520, 737)]
G_X = [(550, 298), (592, 295), (626, 430), (655, 293), (696, 290), (650, 470), (641, 540), (701, 782), (664, 788), (622, 610), (590, 801), (548, 806), (600, 560), (598, 480)]


def _old(q):
    """写真の点 → (x, y)。横は遠近を直して車端からの位置に、縦は帯の線の高さで比例配分"""
    x, y = np.array(q, float).T
    top, bot = 535 - .0475 * x, 831 - .108 * x                # 白線の上 (z 2.662) と帯の下 (z 2.299)
    z = S.OLD_Z[2] + (S.OLD_Z[0] - S.OLD_Z[2]) * (bot - y) / (bot - top)
    i = lambda v: 1 / (296 - .0605 * v)
    return np.stack([300 + 874 * (i(x) - i(165)) / (i(697) - i(165)), 846 - (z - S.OLD_Z[1]) / S.LOGO_PX], 1)


def logo_green():
    """登場時のマーク [写真]: 緑の細い字に赤いひし形。帯はこの部分だけ切れ、下に灰色の文字が 2 行入る"""
    c = Canvas("max", (LOGO_ORG[0], S.LOGO_Y["green"]), LOGO_K)
    a, hole = spline(_old(G_A), 5), spline(_old(G_HOLE), 5)
    c.paint(c.mask(_old(G_M), a, _old(G_X), holes=[hole]), c.ramp((700, 480), (700, 1010), (26, 122, 66), (14, 92, 56)))
    c.paint(c.mask(_old(G_RED)), (222, 30, 34))
    c.text((478, 1072, 868, 1098), "Multi Amenity Express", LATIN % "Bold", (112, 116, 120))
    c.text((494, 1110, 850, 1127), "EAST JAPAN RAILWAY COMPANY", LATIN % "Bold", (112, 116, 120))
    return c.image()


def mark_atlas(var):
    v = S.VARIANTS[var]
    new = var == "toki"
    A = Image.new("RGBA", ATLAS, (*PAPER, 0))
    small, fit = _b._small, _b._fit

    def put(name, im):
        x, y, w, h = RECT[name]
        A.paste(im if im.size == (w, h) else im.resize((w, h), Image.BOX), (x, y))
    put("max", logo_toki() if new else logo_green())
    ink = (206, 210, 216) if new else (74, 86, 98)          # 下部の文字: 紺の地には銀、銀の地には濃い灰
    for no in S.CARS:
        im, d, w, h = small(f"number{no}", (*ink, 0))
        fit(d, (0, 0, w, h), S.number(no, var), LATIN % "Bold", (*ink, 255), .95)
        put(f"number{no}", im)
        im, d, w, h = small(f"no{no}", (30, 60, 150, 0))    # 号車の札: 青地に白
        d.rounded_rectangle((4, 4, w - 4, h - 4), 26, fill=(30, 62, 152, 255))
        fit(d, (30, 24, w - 30, h - 96), str(no), LATIN % "Bold", (250, 250, 250, 255), 1.0)
        fit(d, (40, h - 104, w - 40, h - 30), "号車", KANJI, (250, 250, 250, 255), .8)
        put(f"no{no}", im)
    im, d, w, h = small("nosmoke", (*PAPER, 0))
    red = (208, 52, 52, 255)
    d.ellipse((6, 6, w - 6, h - 6), fill=red)
    d.ellipse((40, 40, w - 40, h - 40), fill=(248, 248, 244, 255))
    d.rectangle((90, 190, 250, 226), fill=(60, 60, 62, 255))
    d.rectangle((262, 190, 296, 226), fill=red)
    d.line((82, 82, w - 82, h - 82), fill=red, width=34)
    put("nosmoke", im)
    im, d, w, h = small("green", (*PAPER, 0))
    _b.clover(d, w / 2, h / 2, w * .47, (*PAPER, 255), .0)
    _b.clover(d, w / 2, h / 2, w * .43, (120, 190, 60, 255) if new else (28, 160, 92, 255), 14)
    put("green", im)
    im, d, w, h = small("unit", (236, 238, 240, 0))
    fit(d, (0, 0, w, h), v["unit"], LATIN % "Bold", (236, 238, 240, 255), .8)
    put("unit", im)
    im, d, w, h = small("m1", (*ink, 0))
    fit(d, (0, 0, w, h), v["unit"], LATIN % "Bold", (*ink, 255), .8)
    put("m1", im)
    c = Canvas("jr", (0, 0), 1.0)
    c.im = Image.new("RGBA", c.im.size, (*ink, 0))
    _b._jr(c, 22, 138, 126, ink)
    put("jr", c.image())
    for n, t in (("plate_a", "川崎重工"), ("plate_b", "JR東日本")):
        im, d, w, h = small(n, (150, 150, 146, 0))
        d.ellipse((4, 4, w - 4, h - 4), fill=(150, 150, 146, 255))
        d.ellipse((22, 20, w - 22, h - 20), outline=(214, 214, 208, 255), width=12)
        fit(d, (110, 120, w - 110, h - 130), t, KANJI, (222, 222, 216, 255))
        put(n, im)
    return A


# ---- 座席 ----------------------------------------------------------------------
def moquette(kind, n=1536):
    """モケットの柄 [写真 fun/10〜15]。0.9 m 四方 = n 画素"""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    rng = np.random.default_rng(153)
    if kind == "seat_up":                                    # 自由席の緑: 青緑の地に、黄土色の短い斜めの線が散る
        k = _b._noise(n, n, (60, 60), rng)[..., None]
        a = np.array([66, 124, 112.]) * (1 - k) + np.array([92, 148, 118.]) * k
        im = Image.fromarray(np.uint8(a))
        d = ImageDraw.Draw(im)
        for i in range(2600):
            x, y = rng.random(2) * n
            t, L = rng.choice([.5, -.9, 1.3, 2.3]) + rng.normal(0, .15), rng.uniform(9, 26)
            d.line((x, y, x + L * np.cos(t), y + L * np.sin(t)), fill=tuple(int(v) for v in rng.choice([[172, 142, 62], [150, 128, 60], [54, 128, 142]])), width=5)
        a = np.asarray(im, float)
    elif kind == "seat_ord":                                 # 普通席の紫: 濃淡の紫が横に流れる
        k = _b._noise(n, n, (150, 34), rng)
        q = _b._noise(n, n, (300, 80), rng)
        t = np.clip((k * .65 + q * .5 - .32) * 1.7, 0, 1)[..., None]
        a = np.array([56, 40, 84.]) * (1 - t) + np.array([148, 124, 162.]) * t
    else:                                                    # グリーン席: 灰茶の地に、黄土と焦げ茶の波打つ横縞
        w = 26 * (_b._noise(n, n, (10, 7), rng) - .5) + 60 * (_b._noise(n, n, (4, 4), rng) - .5)
        s = np.sin((yy + w) * 2 * np.pi / 30)
        r = _b._noise(n, n, (70, 9), rng)
        a = np.full((n, n, 3), (118, 112, 100.))
        a[(s > .35) & (r > .52)] = (178, 158, 66)
        a[(s < -.45)] = (84, 74, 62)
        a[(s > .2) & (r < .30)] = (146, 142, 130)
    a = a * (0.94 + 0.06 * np.sign(np.sin(np.pi * xx / 2 + .4) * np.sin(np.pi * yy / 2 + .4)))[..., None]
    return Image.fromarray(np.uint8(np.clip(a, 0, 255)))


_b.moquette = moquette
SEAT_PLAIN.update(cover_yellow=(226, 178, 34), arm_grey=(128, 130, 118), arm_black=(44, 42, 42))
seat_atlas = _b.seat_atlas


# ---- 汚れ ----------------------------------------------------------------------
W, H = 4096, 341


def grime(sh):
    """1 両分。E4 系と同じ汚れ（裾・台車・妻面・屋根）に、先頭部の屋根の汚れと、屋根肩の格子の下の筋を足す"""
    im = np.asarray(_b.grime(sh).resize((W, H), Image.BOX), float) / 255
    from surf import TEX_L, TEX_M, TEX_S
    d = (np.arange(W) + .5) / W * TEX_L
    s = np.abs(((np.arange(H) + .5) / H - TEX_M) / (1 - 2 * TEX_M)) * TEX_S
    i = np.clip(np.searchsorted(sh.d, d), 0, len(sh.d) - 1)
    z = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 2]) for k in i], 1)
    y = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 1]) for k in i], 1)
    D = np.broadcast_to(d, (H, W))
    rng = np.random.default_rng(1530 + S.NO)
    n1, st = _b._noise(H, W, (10, 60), rng), _b._noise(H, W, (3, 900), rng)
    a = np.zeros((H, W))
    if S.HEAD:
        d0, d1, y1 = S.SOIL_F
        a += S.ROOF_SOIL[0] * .80 * (D > d0 + .16) * (D <= d1) * np.clip((y1 - y) / .05, 0, 1) * (z > 3.6) * (.8 + .3 * n1)
    for f, _s, cells in S.GRILLES3:                          # 格子から流れた汚れ
        c = f(.5 * (cells[0][0] + cells[-1][1]))
        a += .10 * np.clip(1.25 - np.abs(D - c) / 1.1, 0, 1) * np.clip((3.80 - z) / .1, 0, 1) * np.clip((z - 2.6) / 1.2, 0, 1) * (st > .52) * (.3 + n1)
    return Image.fromarray(np.uint8(np.clip(im * (1 - a)[..., None], 0, 1) * 255))


def grime_atlas(shells):
    """12 両分を縦に並べる（上から 1 号車）"""
    im = Image.new("RGB", (W, H * S.CARS_N), (255, 255, 255))
    for no in S.CARS:
        S.use(no)
        im.paste(grime(shells[no]), (0, H * (no - 1)))
    return im


def build(var, shells, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。reuse=True なら、書いてある画像をそのまま使う"""
    os.makedirs(outdir, exist_ok=True)
    out = {}
    for k, name, f in (("mark", f"e1_{var}_mark.png", lambda: mark_atlas(var)), ("led", "e1_led.png", led),
                       ("seat", "e1_seat.jpg", seat_atlas), ("grime", "e1_grime.jpg", lambda: grime_atlas(shells))):
        path = os.path.join(outdir, name)
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=90)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = name
        out[k] = b
    return out
