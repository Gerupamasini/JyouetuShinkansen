"""JR 東日本 E129 系（新潟車両センター、2 両の A 編成と 4 両の B 編成）の寸法・位置・塗り分け。

単位は m。1 両の座標は、+X が前（運転台、または 3 人がけの車端）、+Y が左、Z = 0 がレール上面、車体の中心が x = 0。
部品の前後の位置は「前の連結面からの距離」d（0〜20）で書く。x = 10 - d。
塗り分けは、展開面 (p, z) の多角形で書く。p は前面の中心からの距離で、側面では p = d + P0。

出どころ: 公表値（全長・車体幅・車体高・床面高さ・座席数など）のほかは、4 枚の写真でカメラの位置と
窓・扉・帯の位置を同時に解いて計測した（models/e129/REFERENCES.md）。
"""
import numpy as np

# 形: Mc = クモハE129、Mp = モハE128（M'）、M = モハE129、Mcp = クモハE128（Mc'）。新潟・吉田方から並べる
VARIANTS = {   # 編成: (名前, 編成番号, [(形, 番号)])
    "a": dict(label="A 編成（2両）", unit="A6", cars=[("Mc", "E129-106"), ("Mcp", "E128-106")]),
    "b": dict(label="B 編成（4両）", unit="B16", cars=[("Mc", "E129-16"), ("Mp", "E128-16"), ("M", "E129-16"), ("Mcp", "E128-16")]),
}
CARS = ("Mc", "Mp", "M", "Mcp")
FORM = {"Mc": "クモハ", "Mp": "モハ", "M": "モハ", "Mcp": "クモハ"}
ROMAN = {"Mc": "Kumoha", "Mp": "Moha", "M": "Moha", "Mcp": "Kumoha"}
CAPACITY = {"Mc": 140, "Mp": 154, "M": 154, "Mcp": 133}
SEATS = {"Mc": 54, "Mp": 60, "M": 60, "Mcp": 46}
HEADS, TURNED, PANTO = ("Mc", "Mcp"), ("Mp", "Mcp"), ("Mc", "M")
LENGTH, BODY_END = 20.0, 0.25                              # 連結面間、連結面から妻面まで

# ---- 断面 -----------------------------------------------------------------------
HALF, HALF_LOW = 1.475, 1.388                              # 側板の半幅、裾の半幅
Z_BOT, Z_TUCK, Z_TOP = 0.955, 2.02, 3.620                  # 裾、裾絞りの始まり、屋根の上端
R_ROOF, R_SHOULDER = 5.3, 0.24
Z_GUTTER, Z_FLOOR = 3.236, 1.130
Z_IN = 3.05

# ---- 前面 -----------------------------------------------------------------------
BOW = .014                                                 # 前面の丸み（隅での下がり）
R_EDGE, R_CROWN = .050, .060                               # 隅の折り目の丸み、上の縁の丸み
STRIP = .016                                               # 隅の帯の傾き（折り目での細り）
FACE = [(.95, .200), (1.12, .202), (1.45, .222), (1.80, .253), (2.3, .258), (3.0, .262), (3.35, .268), (3.56, .285)]   # 高さと、連結面からの距離
U1 = 1.405                                                 # p のうち、平らな前面の幅
U2 = U1 + .0785                                            # 折り目の丸みの終わり
D_MASK = .575                                              # 白い前面部材と、ステンレスの側板の境目
P0 = U2 - .332                                             # 側面での p - d
FACE_X = .185                                              # 貫通路の枠の前の面

FDOOR = dict(half=.466, z0=.985, z1=3.152)                 # 貫通路の枠（ステンレス）
FHOLE = dict(half=.372, z0=1.165, z1=3.060)                # 枠の開口
FWIN = dict(half=.205, z0=1.84, z1=2.90)                   # 貫通扉の窓
LED = dict(half=.357, z0=3.217, z1=3.512, glass=(.308, 3.252, 3.480))
# 前面の黒い部分と窓。(|y|, z)


def smooth(p, n=5):
    """点を通るなめらかな曲線（Catmull-Rom）"""
    q = [tuple(2 * a - b for a, b in zip(p[0], p[1]))] + list(p) + [tuple(2 * a - b for a, b in zip(p[-1], p[-2]))]
    out = [p[0]]
    for a, b, c, d in zip(q, q[1:], q[2:], q[3:]):
        for i in range(1, n + 1):
            t = i / n
            out.append(tuple(.5 * (2 * v + (w - u) * t + (2 * u - 5 * v + 4 * w - x) * t * t + (3 * v - u - 3 * w + x) * t ** 3) for u, v, w, x in zip(a, b, c, d)))
    return out


BLACK_TOP = smooth([(0, 3.528), (.49, 3.508), (.71, 3.487), (.97, 3.447), (1.165, 3.396), (1.285, 3.318), (1.352, 3.205), (1.383, 3.05), (1.392, 2.5), (1.402, 1.812)], 3)
BLACK_LOW = smooth([(1.402, 1.812), (1.27, 1.789), (1.12, 1.752), (.90, 1.677), (.72, 1.590), (.58, 1.508), (.466, 1.440)]) + [(0, 1.440)]
GLASS = [(.535, 1.935), (1.325, 1.935), (1.322, 2.6), (1.314, 3.05), (1.280, 3.200), (1.190, 3.302), (1.02, 3.369), (.815, 3.410), (.535, 3.442)]
YEL_TOP, YEL_LOW, PINK_LOW = [(.466, 1.438), (.95, 1.590), (1.44, 1.751)], [(.466, 1.313), (.95, 1.474), (1.44, 1.633)], [(.466, 1.105), (.95, 1.262), (1.44, 1.425)]
HEADLIGHT, TAILLIGHT = ((1.035, 1.122), 3.215), (.895, 3.210)
LEDGE = [(.530, .975), (1.300, .975), (1.215, 1.012), (.560, 1.018)]          # 裾の段

# ---- 側面 -----------------------------------------------------------------------
DOORS = (2.86, 9.54, 16.22)                                # 客用扉の中心
DOOR = (0.65, 1.130, 2.985)                                # 半幅、下端、上端
FRAME = (.738, .985, 3.036)                                # 扉のまわりの枠: 半幅、下端、上端
DOOR_WIN = (0.150, 0.540, 1.935, 2.862, .105)              # 扉の窓: 中心からの範囲、高さ、角の丸み
Z_WIN = (1.930, 2.893)                                     # 窓の開口
R_WIN = .125
YEL, PINK, TOP = (1.678, 1.811), (1.437, 1.678), (3.056, 3.209)               # 帯の高さ
RIBS = [(1.823, 1.836), (3.030, 3.040), (3.221, 3.233)]    # 側板の細い折り目（光って見える線）
CREW = (.915, 1.505, 1.130, 2.965)                         # 乗務員扉
CREW_WIN = (1.055, 1.352, 2.120, 2.878, .035)
Z_LED = (3.050, 3.216)
MULLION = .335                                             # 窓の中の縦の桟（下降窓と固定窓の境目）の、窓の端からの位置


def side(car, s):
    """1 両の片側の割り付け。s = "L" か "R"（その車両の進行方向に向かって）。
    win = [(前, 後, 桟の位置か None)]、led = (前, 後)、louver = (前, 後)、speaker = 中心の並び、lamp = 車側灯の並び"""
    A, B, C, D = (4.34, 5.94), (6.44, 8.04), (11.02, 12.62), (13.12, 14.72)
    m = MULLION
    if s == "R":                                           # 外から見て右の窓に桟がある
        win = [(*A, A[0] + m), (*B, None), (*C, C[0] + m), (*D, None)]
    else:
        win = [(*A, None), (*B, B[1] - m), (*C, None), (*D, D[1] - m)]
    o = dict(win=win, led=[], louver=[], crew=car in HEADS)
    if car not in HEADS:
        win.insert(0, (.75, 1.41, None))
    if not (car == "Mcp" and s == "R"):                    # クモハE128 の右後ろは便所で、窓がない
        win.append((17.72, 18.85, None))
    if s == "L":
        o["led"].append((17.93, 18.49) if car == "Mcp" else (18.08, 18.64))
        o["louver"].append((18.90, 19.38) if car == "Mcp" else (17.02, 17.49))
    else:
        o["louver"].append((14.95, 15.42))
        if car not in HEADS:
            o["led"].append((4.67, 5.22))
    o["speaker"], o["lamp"] = ((5.62, 12.42), (6.35, 13.22)) if s == "L" else ((6.58, 13.30), (5.80, 12.52))
    return o


# ---- 台車 -----------------------------------------------------------------------
GAUGE, WHEELBASE, BOGIES = 1.067, 2.10, (3.10, 16.90)
WHEEL_R = {"DT71": .430, "TR255": .430}
KIND = ("TR255", "DT71")                                   # 前・後ろの台車の形

# ---- 色（sRGB） -------------------------------------------------------------------
COLORS = dict(steel_body=(180, 180, 178), yellow=(248, 204, 22), pink=(246, 146, 150), white=(238, 239, 238), black=(15, 17, 21), rib=(214, 213, 208))


def face_poly(up, low):
    """(|y|, z) の上の線と下の線で囲んだ多角形"""
    return list(up) + list(low)[::-1]


def zones(car, s):
    """[(色の役割, 多角形 [(p, z)], 前面か)]。あとの物が上に重なる。前面の多角形は (|y|, z)"""
    w, z = side(car, s), []
    head = car in HEADS
    D = lambda d: d + P0
    box = lambda role, a, b, z0, z1: z.append((role, [(D(a), z0), (D(b), z0), (D(b), z1), (D(a), z1)], False))
    a, e = (D_MASK if head else BODY_END), LENGTH - BODY_END - .085
    if not head:
        a += .085                                          # 端の柱は無塗装
    cuts = [(d - FRAME[0], d + FRAME[0]) for d in DOORS]
    if head:
        cuts.insert(0, (CREW[0] - .045, CREW[1] + .045))
    x = [a] + [q for c in cuts for q in c] + [e]
    for r0, r1 in zip(x[::2], x[1::2]):
        if r1 - r0 > .02:
            box("yellow", r0, r1, *YEL)
            box("pink", r0, r1, *PINK)
            box("rib", r0, r1, *RIBS[0])
    cuts = sorted([(q[0] - .10, q[1] + .10) for q in w["led"]] + [(q[0] - .025, q[1] + .025) for q in w["louver"]])
    x = [a] + [q for c in cuts for q in c] + [e]
    for r0, r1 in zip(x[::2], x[1::2]):
        if r1 - r0 > .06:
            box("pink", r0, r1, *TOP)
    for q in RIBS[1:]:
        box("rib", a, e, *q)
    if head:
        z.append(("white", [(0, 0), (D(D_MASK), 0), (D(D_MASK), 9), (0, 9)], False))
        z.append(("yellow", face_poly(YEL_TOP, YEL_LOW), True))
        z.append(("pink", face_poly(YEL_LOW, PINK_LOW), True))
        z.append(("black", BLACK_TOP + BLACK_LOW[1:], True))
    return z
