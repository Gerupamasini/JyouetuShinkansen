"""上越新幹線の駅・高架橋・街並みのマテリアル（glTF にそのまま出せる PBR）。

コンクリート・壁・舗装・屋根は、同じ 1 組の画像（汚れ・しみ入り）に色を掛けて使い回す。
"""
import os

from PIL import Image, ImageDraw, ImageFont

from lib import bl, pbr, tactile, tiles

HERE = os.path.dirname(os.path.abspath(__file__))
SHARED = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "shared", "textures")
TEX = os.path.join(os.path.dirname(os.path.dirname(HERE)), "models", "joetsu", "textures")

# 画像に掛ける色（0〜1）。写真から拾った見た目の色
TINT = dict(concrete=(.93, .92, .89), concrete2=(.70, .69, .66), asphalt=(.50, .50, .50), road=(.66, .66, .66), stone=(.72, .68, .62), brown=(.50, .36, .28), pave=(.80, .74, .66))
# 塗装した面（パネル・屋根）: 汚れのごく薄い画像に掛ける色
PAINT = dict(panel=(.93, .89, .80), wall=(.96, .96, .94), roofwhite=(.95, .95, .94), roofred=(.60, .29, .25), roofgray=(.55, .57, .59), roofdark=(.33, .34, .36), roofblue=(.34, .45, .60), roofbrown=(.45, .37, .32), roofgreen=(.33, .47, .41),
             beige=(.86, .80, .70))
# 街並みの外壁: (画像, 色)
FACADE = dict(house_white=("house", (1, 1, .98)), house_cream=("house", (.95, .89, .77)), house_gray=("house", (.74, .75, .76)), house_brown=("house", (.70, .62, .54)),
              rc_white=("rc", (1, 1, .98)), rc_beige=("rc", (.93, .84, .72)), rc_tan=("rc", (.90, .77, .64)), rc_yellow=("rc", (.95, .85, .60)), rc_gray=("rc", (.70, .71, .72)), rc_slate=("rc", (.42, .46, .52)), rc_brick=("rc", (.66, .47, .38)))
# 単色: 色 (sRGB)、粗さ、金属
FLAT = dict(red=((178, 84, 76), .55, 0), fascia=((92, 34, 34), .5, .1), dark=((42, 38, 37), .5, .2), black=((22, 23, 25), .4, .1), frame=((196, 190, 170), .55, .1), galv=((150, 156, 158), .5, .7),
            white=((236, 236, 232), .5, 0), alu=((206, 210, 212), .38, .7), louvre=((88, 86, 82), .6, .3), pink=((205, 150, 152), .6, 0), wood=((124, 96, 70), .8, 0), green=((24, 110, 66), .5, 0),
            blue=((38, 72, 140), .5, 0), yellow=((236, 186, 40), .5, 0), rust=((106, 72, 54), .85, .2), insul=((196, 186, 168), .3, 0), granite=((206, 200, 188), .8, 0), brick=((152, 76, 58), .85, 0), verdigris=((132, 164, 150), .6, .1), bench=((38, 98, 150), .45, 0), copper=((92, 74, 58), .5, .8),
            galared=((196, 30, 44), .45, 0), ochre=((186, 140, 76), .6, 0), paleblue=((160, 184, 204), .55, 0), purple=((88, 62, 72), .6, 0), orange=((190, 104, 62), .6, 0), leaf=((58, 88, 40), .9, 0))
TILE = {**{k: 3.0 for k in TINT}, **{k: 6.0 for k in PAINT}, "tactile": .30, "u_tile": 2.4, "u_floor": 2.4}   # 街並みの外壁の UV は、窓 1 つを 1 とする


def _save(im, path):
    """並んで動くほかのプロセスが、書きかけの画像を読まないように、書き終えてから入れ替える。"""
    q = f"{path}.{os.getpid()}.png"
    im.save(q, optimize=True)
    os.replace(q, path)


def signs():
    """看板・駅名標の画像。(ファイル, 名前 → (u0, v0, u1, v1)) を返す。"""
    import bpy
    import glob
    f = glob.glob(os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Noto Sans CJK*"))[0]
    W, H = 2048, 2048
    im = Image.new("RGB", (W, H), (240, 240, 238))
    d = ImageDraw.Draw(im)
    uv = {}
    y = 0

    def cell(name, w, h, bg):
        nonlocal y
        uv[name] = (0, 1 - (y + h) / H, w / W, 1 - y / H)
        d.rectangle([0, y, w - 1, y + h - 1], fill=bg)
        y0, y = y, y + h
        assert y <= H, "看板の画像が足りません"
        return y0

    def text(s, x, yc, size, fill, anchor="mm", bold=0, squeeze=1.0):
        ft = ImageFont.truetype(f, size)
        if squeeze == 1:
            return d.text((x, yc), s, font=ft, fill=fill, anchor=anchor, stroke_width=bold, stroke_fill=fill)
        b = ft.getbbox(s, anchor="ls", stroke_width=bold)
        t = Image.new("L", (b[2] - b[0] + 8, int(size * 1.5)))
        ImageDraw.Draw(t).text((4 - b[0], size * 1.12), s, font=ft, fill=255, anchor="ls", stroke_width=bold, stroke_fill=255)
        t = t.resize((max(1, int(t.width * squeeze)), t.height), Image.LANCZOS)
        px = int(x - t.width / 2) if anchor[0] == "m" else int(x)
        im.paste(Image.new("RGB", t.size, fill), (px, int(yc - size * .76)), t)
        return t.width

    dark, white, jr = (40, 36, 35), (238, 238, 234), (0, 128, 66)
    # 越後湯沢: 西口・東口のひさしの文字
    q = cell("west", 1400, 100, dark)
    text("越後湯沢駅", 20, q + 50, 78, white, "lm", 2, .82)
    text("ECHIGO YUZAWA STATION", 500, q + 52, 66, white, "lm", 2, .82)
    q = cell("east", 1400, 100, dark)
    text("ECHIGO YUZAWA STATION", 20, q + 54, 62, white, "lm", 2, .80)
    text("越後湯沢駅", 830, q + 50, 82, white, "lm", 3, .82)
    # 駅名標（JR 東日本の新幹線の様式）
    for key, name, kana, en, prev, nxt in (("nb_yuzawa", "越後湯沢", "えちごゆざわ", "Echigo-Yuzawa", "上毛高原  Jōmō-Kōgen", "浦 佐  Urasa"), ("nb_gala", "ガーラ湯沢", "がーらゆざわ", "Gala-Yuzawa", "越後湯沢  Echigo-Yuzawa", ""),
                                          ("nb_urasa", "浦 佐", "うらさ", "Urasa", "越後湯沢  Echigo-Yuzawa", "長 岡  Nagaoka")):
        q = cell(key, 760, 230, (248, 248, 246))
        text(name, 380, q + 62, 76, (20, 20, 20), "mm", 2)
        text(kana, 380, q + 122, 28, (20, 20, 20))
        text(en, 380, q + 156, 26, (20, 20, 20))
        d.rectangle([0, q + 176, 759, q + 190], fill=(120, 184, 60))
        d.rectangle([330, q + 172, 430, q + 194], fill=jr)
        text(prev, 14, q + 210, 22, (20, 20, 20), "lm")
        text(nxt, 746, q + 210, 22, (20, 20, 20), "rm")
    # 発車案内（ホームの吊り下げ）
    q = cell("led", 760, 130, (62, 68, 74))
    text("発車ごあんない  Departures", 380, q + 18, 22, white)
    for i in (0, 1):
        x = 16 + i * 376
        d.rectangle([x, q + 36, x + 352, q + 120], fill=(12, 12, 12))
        text("とき 3 1 3 号   新 潟" if i else "とき 3 1 4 号   東 京", x + 12, q + 58, 24, (255, 120, 30), "lm")
        text("自由席  1 〜 5 号車", x + 12, q + 96, 22, (120, 220, 60), "lm")
    # JR の駅名看板（緑のマーク）
    q = cell("jr_urasa", 700, 110, (246, 246, 244))
    text("JR", 70, q + 54, 84, jr, "mm", 4)
    text("浦 佐 駅", 160, q + 54, 82, (30, 30, 30), "lm", 2)
    text("Urasa Station", 470, q + 60, 32, (30, 30, 30), "lm", 1)
    q = cell("urasa_e", 700, 90, (150, 78, 44))
    text("浦 佐 駅", 350, q + 44, 66, white, "mm", 2)
    q = cell("gala", 900, 220, (248, 248, 246))
    text("GALA", 450, q + 92, 190, (200, 24, 40), "mm", 10)
    text("YUZAWA  SNOW RESORT", 450, q + 194, 34, (200, 24, 40), "mm", 1)
    q = cell("gala_st", 900, 80, (36, 104, 74))
    text("ガーラ湯沢駅   Gala-Yuzawa Station", 450, q + 40, 46, white, "mm", 1)
    q = cell("busstop", 300, 90, (240, 240, 238))
    text("BUS STOP", 150, q + 45, 46, (60, 40, 40), "mm", 2)
    q = cell("ad", 700, 220, (238, 236, 228))
    text("岩 原", 180, q + 90, 110, (24, 24, 24), "mm", 3)
    text("スキー場・温泉", 500, q + 80, 44, (150, 30, 30), "mm", 1)
    text("越後湯沢  魚沼の里", 500, q + 150, 36, (24, 24, 24), "mm", 1)
    # 出入口の案内（緑）
    q = cell("exit", 700, 70, (0, 128, 66))
    text("新幹線のりば   Shinkansen Tracks", 350, q + 35, 36, white, "mm", 1)
    q = cell("ykiosk", 700, 70, (250, 250, 248))
    text("待合室   Waiting Room", 350, q + 35, 36, (30, 30, 30), "mm", 1)
    os.makedirs(TEX, exist_ok=True)
    p = os.path.join(TEX, "signs_basecolor.png")
    _save(im, p)
    return p, uv


def signs2():
    """大宮〜新潟の 8 駅の看板。(ファイル, 名前 → (u0, v0, u1, v1)) を返す。"""
    import bpy
    import glob
    from stations_spec import STATIONS
    f = glob.glob(os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Noto Sans CJK*"))[0]
    W, H = 2048, 1536
    im = Image.new("RGB", (W, H), (240, 240, 238))
    d = ImageDraw.Draw(im)
    uv, jr, ink = {}, (0, 128, 66), (20, 20, 20)
    box = lambda k, x, y, w, h: uv.__setitem__(k, (x / W, 1 - (y + h) / H, (x + w) / W, 1 - y / H))

    def text(s, x, y, size, fill, anchor="mm", bold=0, width=None):
        while width and size > 10 and d.textlength(s, ImageFont.truetype(f, size)) > width:
            size -= 2
        d.text((x, y), s, font=ImageFont.truetype(f, size), fill=fill, anchor=anchor, stroke_width=bold, stroke_fill=fill)

    for i, (k, q) in enumerate(STATIONS.items()):
        x, y = (i % 2) * 1024, (i // 2) * 232                # 駅名標（JR 東日本の新幹線の様式）
        box("nb_" + k, x, y, 760, 230)
        d.rectangle([x, y, x + 759, y + 229], fill=(248, 248, 246))
        text(q["name"], x + 380, y + 62, 76, ink, "mm", 2)
        text(q["kana"], x + 380, y + 122, 28, ink)
        text(q["en"], x + 380, y + 156, 26, ink)
        d.rectangle([x, y + 176, x + 759, y + 190], fill=(120, 184, 60))
        d.rectangle([x + 330, y + 172, x + 430, y + 194], fill=jr)
        text(q["prev"], x + 14, y + 210, 22, ink, "lm", width=350)
        text(q["nxt"], x + 746, y + 210, 22, ink, "rm", width=350)
        y = 940 + (i // 2) * 112                             # 駅舎の駅名
        box("st_" + k, x, y, 1000, 110)
        d.rectangle([x, y, x + 999, y + 109], fill=(246, 246, 244))
        text("JR", x + 70, y + 54, 84, jr, "mm", 4)
        text(q["name"] + "駅", x + 150, y + 54, 78, (30, 30, 30), "lm", 2, 460)
        text(q["en"] + " Station", x + 985, y + 58, 38, (30, 30, 30), "rm", 1, 350)
    box("led", 0, 1400, 760, 130)                            # 発車案内
    d.rectangle([0, 1400, 759, 1529], fill=(62, 68, 74))
    text("発車ごあんない  Departures", 380, 1418, 22, (238, 238, 234))
    for i, (a, b) in enumerate((("Maxとき 3 1 4 号   東 京", "自由席  1 〜 5 号車"), ("Maxとき 3 1 3 号   新 潟", "自由席  1 〜 5 号車"))):
        x = 16 + i * 376
        d.rectangle([x, 1436, x + 352, 1520], fill=(12, 12, 12))
        text(a, x + 12, 1458, 24, (255, 120, 30), "lm")
        text(b, x + 12, 1496, 22, (120, 220, 60), "lm")
    os.makedirs(TEX, exist_ok=True)
    p = os.path.join(TEX, "signs2_basecolor.png")
    _save(im, p)
    return p, uv


# 東京・上野の看板: 名前 → (幅, 高さ, 地の色)
TRACK_NO = {"tokyo": (20, 21, 22, 23), "ueno": (19, 20, 21, 22)}


def signs3():
    """東京・上野の看板。(ファイル, 名前 → (u0, v0, u1, v1)) を返す。"""
    import bpy
    import glob
    f = glob.glob(os.path.join(bpy.utils.resource_path("LOCAL"), "datafiles", "fonts", "Noto Sans CJK*"))[0]
    W, H = 2048, 1024
    im = Image.new("RGB", (W, H), (240, 240, 238))
    d = ImageDraw.Draw(im)
    uv, jr, ink, white = {}, (0, 128, 66), (20, 20, 20), (240, 240, 236)

    def cell(k, x, y, w, h, bg):
        uv[k] = (x / W, 1 - (y + h) / H, (x + w) / W, 1 - y / H)
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=bg)

    def text(s, x, y, size, fill, anchor="mm", bold=0, width=None):
        while width and size > 10 and d.textlength(s, ImageFont.truetype(f, size)) > width:
            size -= 2
        d.text((x, y), s, font=ImageFont.truetype(f, size), fill=fill, anchor=anchor, stroke_width=bold, stroke_fill=fill)

    for i, (k, name, kana, en, prev, nxt) in enumerate((("tokyo", "東京", "とうきょう", "Tokyo", "", "上 野  Ueno"), ("ueno", "上野", "うえの", "Ueno", "東 京  Tokyo", "大 宮  Omiya"))):
        x = i * 1024                                     # 駅名標（JR 東日本の新幹線の様式）
        cell("nb_" + k, x, 0, 760, 230, (248, 248, 246))
        text(name, x + 380, 62, 76, ink, "mm", 2)
        text(kana, x + 380, 122, 28, ink)
        text(en, x + 380, 156, 26, ink)
        d.rectangle([x, 176, x + 759, 190], fill=(120, 184, 60))
        d.rectangle([x + 330, 172, x + 430, 194], fill=jr)
        text(prev, x + 14, 210, 22, ink, "lm", width=350)
        text(nxt, x + 746, 210, 22, ink, "rm", width=350)
        cell("st_" + k, x, 236, 1000, 110, (246, 246, 244))    # 駅舎の駅名
        text("JR", x + 70, 290, 84, jr, "mm", 4)
        text(name + "駅", x + 150, 290, 78, (30, 30, 30), "lm", 2, 460)
        text(en + " Station", x + 985, 294, 38, (30, 30, 30), "rm", 1, 350)
        cell("led_" + k, x, 352, 760, 130, (62, 68, 74))       # 発車案内
        text("発車ごあんない  Departures", x + 380, 370, 22, white)
        rows = (("Maxとき 3 1 5 号   新 潟", "自由席  1 〜 5 号車"), ("Maxたにがわ 4 0 5 号   越後湯沢", "自由席  1 〜 6 号車")) if k == "tokyo" else (("Maxとき 3 1 4 号   東 京", "自由席  1 〜 5 号車"), ("Maxとき 3 1 5 号   新 潟", "自由席  1 〜 5 号車"))
        for j, (a, b) in enumerate(rows):
            u = x + 16 + j * 376
            d.rectangle([u, 388, u + 352, 472], fill=(12, 12, 12))
            text(a, u + 12, 410, 24, (255, 120, 30), "lm", width=330)
            text(b, u + 12, 448, 22, (120, 220, 60), "lm")
        for j, n in enumerate(TRACK_NO[k]):                    # 番線
            u = x + j * 250
            cell(f"no_{n}" if k == "tokyo" else f"un_{n}", u, 488, 244, 120, (0, 110, 60))
            text(str(n), u + 66, 548, 96, white, "mm", 3)
            text("新幹線", u + 178, 530, 34, white, "mm", 1)
            text("Shinkansen", u + 178, 572, 20, white)
    cell("exit_w", 0, 614, 500, 70, (250, 196, 30))
    text("丸の内口   Marunouchi Exit", 250, 649, 34, ink, "mm", 1, 480)
    cell("exit_e", 510, 614, 500, 70, (250, 196, 30))
    text("八重洲口   Yaesu Exit", 760, 649, 34, ink, "mm", 1, 480)
    cell("up", 1024, 614, 500, 70, (250, 250, 248))
    text("改札口・のりかえ   Exit / Transfer", 1274, 649, 32, ink, "mm", 1, 480)
    cell("tokaido", 1534, 614, 500, 70, (24, 72, 150))
    text("東海道・山陽新幹線", 1784, 649, 40, white, "mm", 1, 480)
    cell("yaesu", 0, 690, 1000, 110, (246, 246, 244))
    text("東京駅  八重洲口", 24, 744, 74, (30, 30, 30), "lm", 2)
    text("Tokyo Station Yaesu", 985, 750, 34, (30, 30, 30), "rm", 1, 330)
    for i, (a, b, bg, fg) in enumerate((("越後のコシヒカリ", "とれたて新米フェア", (238, 226, 186), (110, 40, 30)), ("谷川岳へ", "上越新幹線で 雪国へ", (58, 112, 150), (244, 246, 248)), ("湯沢の雪", "駅から すぐ ゲレンデ", (206, 224, 238), (24, 60, 120)))):
        cell(f"ad{i}", i * 340, 806, 330, 212, bg)              # 壁の広告（架空）
        text(a, i * 340 + 165, 806 + 84, 42, fg, "mm", 1, 310)
        text(b, i * 340 + 165, 806 + 150, 26, fg, "mm", 0, 310)
    os.makedirs(TEX, exist_ok=True)
    p = os.path.join(TEX, "signs3_basecolor.png")
    _save(im, p)
    return p, uv


def station_images():
    """東京駅の赤れんがの外壁、枕木の並ぶ道床、上野駅の床と壁のタイル。"""
    import numpy as np
    os.makedirs(TEX, exist_ok=True)
    out = {k: os.path.join(TEX, f"{k}_basecolor.png") for k in ("maru", "sleeper", "utile", "ufloor")}
    r = np.random.default_rng(1914)
    # 赤れんがの外壁: 幅 4 m（窓 1 つ）× 高さ 17 m（3 階建て）。1 m = 64 画素
    K, W, H = 64, 256, 1088
    a = np.full((H, W, 3), (152., 76., 58.))
    a += r.normal(0, 5, (H // 4, W // 8))[:, :, None].repeat(4, 0).repeat(8, 1)
    a[::4] -= 9
    im = Image.fromarray(a.clip(0, 255).astype(np.uint8))
    d = ImageDraw.Draw(im)
    stone, shade, glass = (226, 220, 206), (186, 178, 164), (44, 52, 60)
    R = lambda x0, x1, z0, z1, c: d.rectangle([round(x0 * K), round(H - z1 * K), round(x1 * K) - 1, round(H - z0 * K) - 1], fill=c)
    R(0, 4, 0, 1.25, (190, 184, 172))
    R(0, 4, 1.15, 1.25, shade)
    for z in (2.0, 2.75, 3.5, 4.25):                       # 1 階の白い帯
        R(0, 4, z, z + .2, stone)
    for z0, z1 in ((5.35, 5.95), (6.55, 6.75), (10.5, 10.75), (11.15, 11.35), (15.2, 17.0)):
        R(0, 4, z0, z1, stone)
        R(0, 4, z0, z0 + .07, shade)
    R(0, 4, 16.2, 16.32, shade)
    for x in np.arange(.1, 4, .4):                         # 軒の歯形
        R(x, x + .2, 15.75, 16.1, shade)
    for x0, x1 in ((0, .28), (3.72, 4)):                   # 柱形
        R(x0, x1, 1.25, 15.2, (164, 88, 68))
        for z in (5.0, 10.2, 14.8):
            R(x0, x1, z, z + .5, stone)
    for z0, z1, w, arch in ((1.9, 4.7, 1.7, True), (7.1, 9.8, 1.5, False), (11.8, 14.0, 1.4, False)):
        R(2 - w / 2 - .28, 2 + w / 2 + .28, z0 - .25, z1 + .3, stone)
        R(2 - w / 2 - .4, 2 + w / 2 + .4, z0 - .32, z0 - .12, stone)
        if arch:
            d.pieslice([(2 - w / 2 - .28) * K, H - (z1 + .75) * K, (2 + w / 2 + .28) * K, H - (z1 - .55) * K], 180, 360, fill=stone)
        elif z0 < 10:                                      # 2 階の窓の上の三角
            d.polygon([((2 - w / 2 - .4) * K, H - (z1 + .3) * K), ((2 + w / 2 + .4) * K, H - (z1 + .3) * K), (2 * K, H - (z1 + .72) * K)], fill=stone)
        R(2 - w / 2, 2 + w / 2, z0, z1, glass)
        R(2 - w / 2 + .1, 1.95, z0 + .1, z1 - .1, (64, 76, 88))
        R(2.05, 2 + w / 2 - .1, z0 + .1, z1 - .1, (56, 66, 78))
        R(1.96, 2.04, z0, z1, (214, 210, 200))
        R(2 - w / 2, 2 + w / 2, z0 + (z1 - z0) * .62, z0 + (z1 - z0) * .62 + .08, (214, 210, 200))
    _save(im, out["maru"])
    # 枕木の並ぶ道床: 線路の向きに 2.4 m（枕木 4 本）× 幅 4.8 m
    a = 118 + r.normal(0, 20, (512, 256))
    a = (a + np.roll(a, 1, 0) + np.roll(a, 1, 1)) / 3
    b = np.stack([a * 1.0, a * .94, a * .86], -1)
    for i in range(4):
        x = i * 64 + 20
        b[146:366, x:x + 24] = np.array((160, 156, 148)) + r.normal(0, 4, (220, 24, 1))
    _save(Image.fromarray(b.clip(0, 255).astype(np.uint8)), out["sleeper"])
    # 上野: 壁の白いタイル（30 cm 角）、床の御影石（60 cm 角）。どちらも 2.4 m 四方
    for k, n, c, j, s in (("utile", 8, (226, 226, 220), (186, 186, 180), 3), ("ufloor", 4, (168, 164, 158), (132, 128, 122), 6)):
        a = np.full((256, 256, 3), c, float) + r.normal(0, s, (n, n, 1)).repeat(256 // n, 0).repeat(256 // n, 1) + r.normal(0, s * .8, (256, 256, 1))
        for i in range(n):
            a[i * 256 // n] = a[:, i * 256 // n] = j
        _save(Image.fromarray(a.clip(0, 255).astype(np.uint8)), out[k])
    return out


def paints():
    """塗装した面・家とビルの外壁の画像。"""
    import numpy as np
    os.makedirs(TEX, exist_ok=True)
    out = {k: os.path.join(TEX, f"{k}_basecolor.png") for k in ("paint", "house", "rc")}
    c = Image.open(os.path.join(SHARED, "concrete_basecolor.png")).convert("L").resize((512, 512), Image.LANCZOS)
    a = np.asarray(c, float)
    a = (a - a.mean()) / a.std()
    _save(Image.fromarray(np.clip(236 + a * 3.2, 0, 255).astype(np.uint8)).convert("RGB"), out["paint"])
    # 木造の家: 幅 3.6 m × 階高 3 m に窓 1 つ
    im = Image.new("RGB", (256, 216), (226, 226, 222))
    d = ImageDraw.Draw(im)
    for y in range(0, 216, 18):
        d.line([0, y, 255, y], fill=(204, 204, 200))
    d.rectangle([68, 62, 188, 146], fill=(200, 202, 204))
    d.rectangle([74, 68, 182, 140], fill=(52, 60, 68))
    d.polygon([(74, 68), (120, 68), (84, 140), (74, 140)], fill=(76, 88, 98))
    d.rectangle([125, 68, 131, 140], fill=(200, 202, 204))
    d.rectangle([0, 206, 255, 215], fill=(190, 188, 182))
    _save(im, out["house"])
    # 鉄筋コンクリートの建物: 幅 3.6 m × 階高 3.1 m に窓 1 つと、腰壁の陰
    im = Image.new("RGB", (256, 220), (228, 226, 220))
    d = ImageDraw.Draw(im)
    d.rectangle([30, 50, 226, 146], fill=(52, 58, 66))
    d.rectangle([38, 58, 218, 138], fill=(66, 78, 90))
    d.polygon([(38, 58), (110, 58), (64, 138), (38, 138)], fill=(92, 106, 118))
    d.rectangle([124, 54, 131, 142], fill=(206, 206, 204))
    d.rectangle([22, 148, 234, 156], fill=(196, 194, 188))
    d.rectangle([0, 0, 255, 7], fill=(202, 200, 194))
    _save(im, out["rc"])
    return out


def _image_mat(name, path, tint, rough):
    """ベースカラーの画像だけを使うマテリアル。"""
    import bpy
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b, t = nt.nodes["Principled BSDF"], nt.nodes.new("ShaderNodeTexImage")
    t.image = pbr._image(path, False)
    b.inputs["Roughness"].default_value = rough
    if tuple(tint) == (1, 1, 1):
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
        return m
    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
    mix.inputs["Factor"].default_value = 1.0
    nt.links.new(t.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (*bl.srgb_to_lin(tint), 1.0)
    nt.links.new(mix.outputs[2], b.inputs["Base Color"])
    return m


_uv = None


def sign_uv():
    global _uv
    if _uv is None:
        _uv = signs()
    return _uv


def _lit(m, k):
    """地下の駅の材質: 照明に照らされているように、面の色をそのまま弱く光らせる。"""
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    l = b.inputs["Base Color"].links
    if l:
        nt.links.new(l[0].from_socket, b.inputs["Emission Color"])
    else:
        b.inputs["Emission Color"].default_value = b.inputs["Base Color"].default_value
    b.inputs["Emission Strength"].default_value = k
    return m


# 上野駅（地下）の単色: 色 (sRGB)、粗さ、金属、明るさ
UNDER = dict(u_ceil=((214, 214, 208), .8, 0, .42), u_panel=((236, 236, 230), .5, 0, .5), u_beam=((168, 168, 164), .8, 0, .3), u_bed=((112, 110, 106), .9, 0, .16), u_dark=((40, 42, 46), .6, .2, .12), u_steel=((186, 190, 194), .35, .7, .22),
             u_green=((34, 122, 72), .5, 0, .4), u_red=((178, 60, 50), .5, 0, .35), u_yellow=((232, 184, 44), .6, 0, .42), u_white=((238, 238, 234), .5, 0, .48), u_glass=((92, 112, 122), .1, 0, .3), u_wood=((150, 112, 78), .6, 0, .32))


_uv3 = None


def sign3_uv():
    global _uv3
    if _uv3 is None:
        _uv3 = signs3()
    return _uv3[1]


_uv2 = None


def sign2_uv():
    global _uv2
    if _uv2 is None:
        _uv2 = signs2()
    return _uv2[1]


def build():
    import bpy
    f = [os.path.join(SHARED, f"concrete_{k}.png") for k in ("basecolor", "normal", "orm")]
    if not all(os.path.exists(p) for p in f):
        tiles.concrete(SHARED)
    m = {k: pbr.textured("Joetsu_" + k, f, tint=c, normal=.6) for k, c in TINT.items()}
    w = [os.path.join(SHARED, f"weathered_{k}.png") for k in ("basecolor", "normal", "orm")]
    if not all(os.path.exists(p) for p in w):
        tiles.weathered(SHARED)
    m["weathered"] = pbr.textured("Joetsu_weathered", w, tint=TINT["concrete"], normal=.6)
    img = paints()
    m |= {k: _image_mat("Joetsu_" + k, img["paint"], c, .55) for k, c in PAINT.items()}
    m |= {k: _image_mat("Joetsu_" + k, img[i], c, .7) for k, (i, c) in FACADE.items()}
    m |= {k: bl.principled("Joetsu_" + k, c, r, met, srgb=True) for k, (c, r, met) in FLAT.items()}
    m["tactile"] = pbr.textured("Joetsu_tactile", tactile.make(SHARED))
    m["lamp"] = bl.principled("Joetsu_lamp", (255, 248, 232), .4, srgb=True, emission=(255, 248, 232), emission_strength=2.2)
    m["glass"] = bl.principled("Joetsu_glass", (46, 58, 64), .06, 0, srgb=True, alpha=.50, spec=.8)     # 中が見える窓
    m["glassdark"] = bl.principled("Joetsu_glassdark", (30, 36, 40), .08, 0, srgb=True, spec=.8)        # 中が見えない窓
    for k in ("glass",):
        m[k].surface_render_method = "BLENDED"
    p, _ = sign_uv()
    m["signs"] = _image_mat("Joetsu_signs", p, (1, 1, 1), .45)
    sign2_uv()
    m["signs2"] = _image_mat("Joetsu_signs2", _uv2[0], (1, 1, 1), .45)
    sign3_uv()
    m["signs3"] = _image_mat("Joetsu_signs3", _uv3[0], (1, 1, 1), .45)
    si = station_images()
    m["maru"] = _image_mat("Joetsu_maru", si["maru"], (1, 1, 1), .8)
    m["sleeper"] = _image_mat("Joetsu_sleeper", si["sleeper"], (1, 1, 1), .95)
    m |= {k: _lit(bl.principled("Joetsu_" + k, c, q, met, srgb=True), e) for k, (c, q, met, e) in UNDER.items()}
    m["u_tile"] = _lit(_image_mat("Joetsu_u_tile", si["utile"], (1, 1, 1), .35), .42)
    m["u_floor"] = _lit(_image_mat("Joetsu_u_floor", si["ufloor"], (1, 1, 1), .4), .34)
    m["u_signs"] = _lit(_image_mat("Joetsu_u_signs", _uv3[0], (1, 1, 1), .45), .75)
    m["u_lamp"] = bl.principled("Joetsu_u_lamp", (255, 250, 238), .4, srgb=True, emission=(255, 250, 238), emission_strength=3.0)
    return m
