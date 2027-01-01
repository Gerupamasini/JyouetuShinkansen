"""E7 系の小さな画像をコードで描く（numpy + Pillow）。

  mark        車号と編成番号の透過画像
  led*        行先と座席種別の表示器（フルカラー LED のドット表示）
  tartan      普通車の座席の背の、赤い格子縞。charcoal は座面と背の下
  navy*       グリーン車の座席。carpet はその床
  carpet_wine グランクラスの床。floor は普通車の床
  grime       塗装に掛ける汚れと影。縦に ROWS 段、車体の種類ごとに 1 段

実車の側面にある図柄のマークと会社のロゴは描いていない。文字は車号などの事実だけを、ふつうの書体で入れる。
"""
import os

import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

import spec as S
import surf

LATIN = "/usr/share/fonts/truetype/liberation/LiberationSans-%s.ttf"
KANJI = "/usr/share/fonts/opentype/ipafont-gothic/ipag.ttf"
ATLAS = (1200, 304)
RECT = {**{f"mark{i + 1}": (4 + 296 * (i % 4), 4 + 62 * (i // 4), 284, 46) for i in range(12)}, "unit_front": (4, 194, 420, 104)}       # 名前: (x, y, 幅, 高さ)
MARK_W = .052                                               # 車号の 1 文字の幅 [m] [写真 c12]
SS = 2                                                      # 縮小前の倍率
INK = (70, 66, 64)


def _stretch(name, text, col, font, gaps=0):
    """枠いっぱいに伸ばして描いた文字（板の大きさは文字数で決まる）"""
    w, h = (a * SS for a in RECT[name][2:])
    f = ImageFont.truetype(font, 160)
    t = Image.new("L", (190 * len(text) + 200, 300), 0)
    d, x = ImageDraw.Draw(t), 60
    for c in text:
        d.text((x, 40), c, font=f, fill=255)
        x += d.textlength(c, font=f) + gaps
    t = t.crop(t.getbbox()).resize((w - 8, h - 8), Image.LANCZOS)
    im = Image.new("RGBA", (w, h), (*col, 0))
    a = Image.new("L", im.size, 0)
    a.paste(t, (4, 4))
    im.putalpha(a)
    return im


def mark_atlas(var):
    v = S.VARIANTS[var]
    A = Image.new("RGBA", ATLAS, (*S.WHITE, 0))

    def put(name, im):
        x, y, w, h = RECT[name]
        A.paste(im if im.size == (w, h) else im.resize((w, h), Image.BOX), (x, y))
    for no, car in S.CARS[var].items():
        put(f"mark{no}", _stretch(f"mark{no}", car["form"], INK, LATIN % "Bold"))
    put("unit_front", _stretch("unit_front", v["unit"], (170, 238, 226), LATIN % "Bold", 60))      # 横に広い文字 [写真 c12]
    return A


def led(kind, var):
    """フルカラー LED の表示器。1 ドットずつ描く"""
    kj = lambda n: ImageFont.truetype(KANJI, n)
    name, no, dest = S.VARIANTS[var]["train"]
    white, amber = (250, 250, 250), (255, 170, 40)
    n = (128, 42) if kind == "led" else (64, 20)
    im = Image.new("RGB", n, (4, 4, 5))
    d = ImageDraw.Draw(im)
    d.fontmode = "1"
    if kind == "led":
        d.rectangle((0, 0, 40, 41), fill=(236, 96, 120))               # 列車名の色の帯
        d.text((21, 21), name, font=kj(17), fill=white, anchor="mm")
        d.text((84, 11), no, font=kj(15), fill=amber, anchor="mm")
        d.text((84, 31), dest, font=kj(17), fill=white, anchor="mm")
    else:
        text, col = {"led_small": ("自由席", (90, 230, 90)), "led_res": ("指定席", (255, 120, 60)), "led_green": ("グリーン", (90, 230, 90)), "led_gran": ("GranClass", (240, 200, 120))}[kind]
        d.text((32, 10), text, font=kj(15 if len(text) < 6 else 13), fill=col, anchor="mm")
    k = 8
    a = np.asarray(im, float).repeat(k, 0).repeat(k, 1)
    q = np.arange(k) - (k - 1) / 2
    a = a * np.tile(np.clip(1.3 - 0.085 * (q[:, None] ** 2 + q[None] ** 2), 0.10, 1.0), (n[1], n[0]))[..., None]
    out = Image.new("RGB", (int(n[0] * k * 1.02), int(n[1] * k * 1.05)), (5, 5, 6))
    out.paste(Image.fromarray(np.uint8(a)), ((out.width - n[0] * k) // 2, (out.height - n[1] * k) // 2))
    return out


def _weave(n, rng, k=.22):
    """織物の細かいむら"""
    y, x = np.mgrid[0:n, 0:n]
    return (1 - k / 2 + k * rng.random((n, n))) * (1 - .06 * ((x + y) % 4 < 2))


def _checks(n, c, k):
    """細かい市松の織り柄。c = 1 目の画素数、k = 明るさの差"""
    y, x = np.mgrid[0:n, 0:n] // c
    return 1 + k * (((x + y) % 2) - .5)


def tartan():
    """赤い地に、灰色の大きな菱形と、斜めに交わる 2 本組みの濃い線 [写真 c21・c24]。1 枚が 36 cm 四方で、縦横に継ぎ目なくつながる"""
    n = 512
    y, x = np.mgrid[0:n, 0:n] + .5
    p, q = (x + y) / n, (x - y) / n
    a = np.ones((n, n, 3)) * (170, 52, 50)
    odd = (np.floor(p) + np.floor(q)) % 2 == 0                     # 菱形は 1 つおきに灰色
    e = lambda t: .5 - np.abs(t - np.floor(t) - .5)                # いちばん近い線までの距離（線の間隔を 1 とする）
    a[odd & (np.minimum(e(p), e(q)) > .13)] = (84, 80, 84)
    for t in (p, q):
        w = np.clip((.016 - np.abs(e(t) - .030)) * 120 + .5, 0, 1)[..., None] * .9
        a = a * (1 - w) + np.array((62, 46, 52.)) * w
    return Image.fromarray(np.uint8(np.clip(a * (_checks(n, 8, .10) * _weave(n, np.random.default_rng(1), .16))[..., None], 0, 255)))


def charcoal():
    """座席の下側と座面: 濃い灰色の細かい市松 [写真 c21]"""
    n = 256
    return Image.fromarray(np.uint8(np.clip(np.array((70, 70, 75.)) * (_checks(n, 16, .24) * _weave(n, np.random.default_rng(2), .16))[..., None], 0, 255)))


def cloth(col, seed, k=.22):
    n = 256
    return Image.fromarray(np.uint8(np.clip(np.array(col, float) * _weave(n, np.random.default_rng(seed), k)[..., None], 0, 255)))


def navy_mid():
    """グリーン車の座席の中央: 紺の地に、黒い矢羽根のような柄 [写真 c23]"""
    n = 256
    y, x = np.mgrid[0:n, 0:n]
    a = np.ones((n, n, 3)) * (34, 40, 74)
    u = np.abs((x % 32) - 16)
    a[((y + u) % 32) < 13] = (15, 16, 28)
    a[(x % 32) < 2] = (58, 62, 98)
    return Image.fromarray(np.uint8(np.clip(a * _weave(n, np.random.default_rng(4))[..., None], 0, 255)))


def carpet():
    """グリーン車の床: 灰紫の地に、うすい斜めの格子（2 本組みの線）[写真 c23]。1 枚が 60 cm 四方"""
    n = 512
    y, x = np.mgrid[0:n, 0:n] + .5
    a = np.ones((n, n, 3)) * (96, 86, 100)
    for t in ((x + y) / (n / 2), (x - y) / (n / 2)):
        e = .5 - np.abs(t - np.floor(t) - .5)
        w = np.clip((.010 - np.abs(e - .026)) * 90 + .5, 0, 1)[..., None] * .7
        a = a * (1 - w) + np.array((148, 134, 138.)) * w
    return Image.fromarray(np.uint8(np.clip(a * _weave(n, np.random.default_rng(5), .26)[..., None], 0, 255)))


def speckle(col, seed, cell=3, k=.40):
    """細かい斑のある床"""
    n = 384
    rng = np.random.default_rng(seed)
    g = np.asarray(Image.fromarray(np.uint8(rng.random((n // cell, n // cell)) * 255)).resize((n, n), Image.BICUBIC), float) / 255
    return Image.fromarray(np.uint8(np.clip(np.array(col, float) * (1 - k / 2 + k * g)[..., None], 0, 255)))


def _noise(h, w, cells, rng):
    g = rng.random((cells[0] + 2, cells[1] + 2))
    return np.asarray(Image.fromarray(np.uint8(g * 255)).resize((w, h), Image.BICUBIC), float) / 255


def grime(shells):
    """塗装に掛ける画像。屋根の茶色い汚れ、床下カバーの砂ぼこり、縁の影。
    鼻先は d の方向に模様が伸びてしまうので汚さない。shells = {号車: Shell}。車体の種類ごとに 1 段。
    横 = d / TEX_D、縦 = (段 + (屋根の中心からの弧長 + TEX_PAD) / TEX_S) / ROWS (surf.Shell.tex と同じ)"""
    W, H = 2048, 384
    out = np.full((H * surf.ROWS, W, 3), 255, np.uint8)
    done = set()
    for no, sh in shells.items():
        if sh.row in done:
            continue
        done.add(sh.row)
        S.use(no)
        out[H * sh.row:H * (sh.row + 1)] = _grime_row(sh, W, H, np.random.default_rng(700 + sh.row))
    return Image.fromarray(out)


def _grime_row(sh, W, H, rng):
    d = (np.arange(W) + .5) / W * surf.TEX_D
    s = (np.arange(H) + .5) / H * surf.TEX_S - surf.TEX_PAD
    i = np.clip(np.searchsorted(sh.d, d), 0, len(sh.d) - 1)
    z = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 2]) for k in i], 1)
    y = np.stack([np.interp(s, sh.s[k], sh.G[k, :, 1]) for k in i], 1)
    D = np.broadcast_to(d, (H, W))
    up = np.broadcast_to(s[:, None], (H, W)) < 2.4
    n1, n2, st = _noise(H, W, (10, 60), rng), _noise(H, W, (16, 110), rng), _noise(H, W, (150, 24), rng)
    nose = np.clip((D - 8.2) / 1.6, 0, 1) if S.HEAD else 1.0
    r = nose * np.clip((1.20 - y) / .26, 0, 1) * up                     # 屋根（先頭車では灰色の屋根の始まりから、肩で消える）
    roof = r * (.05 + .10 * n1 + .10 * st)
    low = np.clip((.80 - z) / .45, 0, 1) * (np.clip((D - 1.8) / 5, 0, 1) if S.HEAD else 1.0) * ~up
    dust = low * (.08 + .12 * n1 + .06 * n2)
    for c in S.BOGIE_D:
        dust += .14 * np.clip(1.15 - np.hypot((D - c) / 2.4, (z - .30) / .45), 0, 1) * (.4 + .8 * n2) * ~up
    dust += .03 * np.clip((1.5 - z) / .6, 0, 1) * (np.clip((D - 2) / 2, 0, 1) if S.HEAD else 1.0) * n1 * ~up
    a = np.zeros((H, W))

    def edge(x0, x1, z0, z1, w, k):
        ax, az = np.maximum(x0 - D, D - x1), np.maximum(z0 - z, z - z1)
        o = np.hypot(np.maximum(ax, 0), np.maximum(az, 0)) + np.minimum(np.maximum(ax, az), 0)
        return k * np.exp(-(o / w) ** 2) * (y > 1.0)
    for q in ([S.CREW_DOOR] if S.HEAD else []) + [q["box"] for q in S.STYLE["doors"]]:
        a = np.maximum(a, edge(*q[:4], .022, .08))
    for q in S.SIDES["L"]["windows"]:
        a = np.maximum(a, edge(*q[:4], .020, .06))
    tone = np.array([[.72, 1.0, 1.24], [.70, 1.0, 1.30]])               # 屋根の茶色い汚れ、砂ぼこり（赤は残り、青が減る）
    g = 1 - roof[..., None] * tone[0] - dust[..., None] * tone[1] - a[..., None]
    return np.uint8(np.clip(g, .30, 1.0) * 255)


def build(var, shells, outdir, reuse=False):
    """画像を outdir に書き、{名前: bpy の画像} を返す。reuse なら、すでにあるファイルを描き直さない"""
    os.makedirs(outdir, exist_ok=True)
    make = {"mark": lambda: mark_atlas(var), **{k: lambda k=k: led(k, var) for k in ("led", "led_small", "led_res", "led_green", "led_gran")},
            "floor": lambda: speckle((112, 66, 56), 7), "carpet_wine": lambda: speckle((104, 32, 42), 8, 2, .30), "carpet": carpet, "tartan": tartan, "navy_mid": navy_mid,
            "charcoal": charcoal, "navy": lambda: cloth((42, 50, 86), 3), "grime": lambda: grime(shells)}
    out = {}
    for k, f in make.items():
        path = os.path.join(outdir, f"e7_{var}_{k}.{'jpg' if k == 'grime' else 'png'}" if k in ("mark", "led", "grime") else f"e7_{k}.png")
        if not (reuse and os.path.exists(path)):
            f().save(path, quality=88)
        b = bpy.data.images.load(path, check_existing=True)
        b.name = os.path.basename(path)
        out[k] = b
    return out


def rect_uv(name):
    """画像の中の (u0, v0, u1, v1)（v は上向き）"""
    x, y, w, h = RECT[name]
    return x / ATLAS[0], 1 - (y + h) / ATLAS[1], (x + w) / ATLAS[0], 1 - y / ATLAS[1]
