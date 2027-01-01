"""屋根上の機器: AU725 集中式冷房装置、MR183 ブレーキ抵抗器、PS33G シングルアームパンタグラフ、アンテナ、配線。

位置と大きさは写真（A 編成の屋根、モハE128-18・22、クモハE128-14 ほか）から。車両の座標で作る。
"""
import math

import numpy as np

import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Soup, unit

ROOF = lambda y: S.Z_TOP - S.R_ROOF + math.sqrt(S.R_ROOF ** 2 - y * y)
W = .985                                                   # おおいの半幅
PANTA_D = 16.80                                            # 台枠の中心。すり板の真下


def arch(top, side, n, w=W):
    """おおいの断面 (y, z): まっすぐな側板の上に、平たい丸屋根"""
    a = np.linspace(-1, 1, n)
    y = w * np.sign(a) * (1 - (1 - np.abs(a)) ** 1.35)
    z = side + (top - side) * np.sqrt(np.clip(1 - np.abs(y / w) ** 2.7, 0, 1))
    return np.stack([y, z], 1)


def hull(s, d0, d1, top, side, m, n, caps=(True, True), z0=None):
    """断面を前後に伸ばしたおおい"""
    c = arch(top, side, n)
    zb = ROOF(W) - .02 if z0 is None else z0
    P = lambda d: np.stack([np.full(len(c), 10 - d), c[:, 0], c[:, 1]], 1)
    t = unit(np.gradient(c, axis=0))
    N = np.stack([0 * t[:, 0], -t[:, 1], t[:, 0]], 1)
    s.quads(P(d0), P(d1), N, None, m)
    for sg in (-1, 1):
        a = np.array([(10 - d0, sg * W, zb), (10 - d1, sg * W, zb)])
        s.quads(a, a * [1, 1, 0] + [0, 0, side], np.repeat([[0, sg, 0.0]], 2, 0), None, m)
    o = np.vstack([[(-W, zb)], c, [(W, zb)]])
    for d, sg, on in ((d0, 1, caps[0]), (d1, -1, caps[1])):
        if on:
            s.polygon(np.array([(10 - d, a, b) for a, b in o]), [sg, 0, 0], None, m)
    return P


def nose(s, d0, d1, top, side, m, n, k):
    """流線形の端のおおい: d0 で屋根の高さ、d1 で断面いっぱい"""
    rows = []
    for t in np.linspace(0, 1, k):
        h = math.sin(t * math.pi / 2) ** .85                 # 立ち上がりが急で、上でゆるむ
        c = arch(1.0, .40, n)
        y = c[:, 0]
        base = np.array([ROOF(q) - .012 for q in y])
        full = arch(top, side, n)[:, 1]
        rows.append(np.stack([np.full(n, 10 - (d0 + (d1 - d0) * t)), y, base + (full - base) * h], 1))
    P = np.array(rows)
    nn = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    nn *= np.sign(nn[k // 2, n // 2, 2])
    i, j = [q.ravel() for q in np.mgrid[0:k - 1, 0:n - 1]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + a, j + b] for a, b in tri], 1), np.stack([nn[i + a, j + b] for a, b in tri], 1), None, m)
    zb = ROOF(W) - .02
    for sg, e in ((-1, 0), (1, -1)):                          # わきの三角の板
        a = P[:, e]
        s.quads(a * [1, 1, 0] + [0, 0, zb], a, np.repeat([[0, sg, 0.0]], k, 0), None, m)


def cooler(s, lite=False):
    """AU725: 前が流線形の端おおい、まん中が本体（掛け金つき）、後ろが横長の穴の並ぶ吸い込み口"""
    n, k = (9, 4) if lite else (23, 10)
    top, side = 4.060, 3.800
    m = "cooler"
    nose(s, 7.85, 9.12, top - .005, side, "cooler_cap", n, k)
    hull(s, 9.12, 12.28, top, side, m, n, (False, False))
    # 後ろの下がる板（抵抗器との境）
    c, e = arch(top, side, n), arch(3.86, 3.70, n, W)
    A = np.stack([np.full(n, 10 - 12.28), c[:, 0], c[:, 1]], 1)
    B = np.stack([np.full(n, 10 - 12.66), e[:, 0], e[:, 1]], 1)
    s.quads(A, B, np.repeat([unit([-.55, 0, .85])], n, 0), None, "cooler_cap")
    for sg in (-1, 1):
        zb = ROOF(W) - .02
        s.polygon(np.array([(10 - 12.28, sg * W, zb), (10 - 12.66, sg * W, zb), (10 - 12.66, sg * W, 3.70), (10 - 12.28, sg * W, side)]), [0, sg, 0], None, "cooler_cap")
        box(s, (10 - 10.2, sg * (W + .004), zb + .035), EYE, (2.35, .012, .030), "cooler_base", 0 if lite else .004)
    f = lambda y: float(np.interp(y, c[:, 0], c[:, 1]))
    if lite:
        for sg in (-1, 1):
            box(s, (10 - 11.55, sg * (W + .002), 3.690), EYE, (.70, .003, .085), "gap")
        return
    for d in (9.12, 10.62, 12.28):                          # おおいの継ぎ目
        q = arch(top + .003, side, n, W + .003)
        tube(s, np.stack([np.full(n, 10 - d), q[:, 0], q[:, 1]], 1), .007, m, 5)
    for sg in (-1, 1):
        for x0, cols in ((10.86, 5), (11.62, 5)):            # わきの吸い込み口: 横長の穴が互い違いに並ぶ
            for r in range(5):
                for q in range(cols):
                    d = x0 + .07 + .13 * q + (.065 if r % 2 else 0)
                    box(s, (10 - d, sg * (W + .0015), 3.622 + .036 * r), EYE, (.048, .002, .0105), "gap")
        for d in (9.45, 10.10):                               # 掛け金
            c0 = np.array([10 - d, sg * (W + .004), 3.735])
            box(s, c0, EYE, (.022, .008, .045), "steel", .003)
            tube(s, [c0 + [0, sg * .010, -.045], c0 + [0, sg * .026, -.060], c0 + [0, sg * .026, -.020]], .006, "steel", 6)
        box(s, (10 - 9.78, sg * (W + .001), 3.70), EYE, (.030, .002, .030), "gap")
        for d in np.arange(9.3, 12.2, .42):                   # 上のおおいを留めるボルトと、継ぎ目の縁
            y = sg * .74
            disc(s, (10 - d, y, f(y)), unit([0, sg * .4, 1.0]), .011, "bolt", 6, .007)
        y = sg * .66
        tube(s, [(10 - 9.15, y, f(y) + .002), (10 - 12.25, y, f(y) + .002)], .007, m, 5)
    for x in np.arange(10.75, 12.2, .085):                    # 上面の吸い込み口: 横のすき間の列
        for sg in (-1, 1):
            a, b = f(sg * .12), f(sg * .58)
            u = unit([0, sg * .46, b - a])
            box(s, (10 - x, sg * .35, .5 * (a + b) + .012), np.array([[1.0, 0, 0], u, np.cross([1.0, 0, 0], u)]), (.016, .225, .003), "gap")
    for sg in (-1, 1):                                        # 前の端おおいのひれ（雪切り）
        for q in (.22, .55):
            a = np.array([(10 - d, sg * (q + .04 * t), 0) for t, d in zip(np.linspace(0, 1, 6), np.linspace(8.25, 8.95, 6))])
            for i in range(6):
                h = math.sin((8.25 + .14 * i - 7.85) / 1.27 * math.pi / 2) ** .85
                yy = a[i, 1]
                b0 = ROOF(yy) - .012
                a[i, 2] = b0 + (float(np.interp(abs(yy), c[n // 2:, 0], c[n // 2:, 1])) - b0) * h
            tube(s, a, .009, "cooler_cap", 5)


def resistor(s, lite=False, tall=False):
    """MR183 ブレーキ抵抗器のおおい。tall: モハE128 の、後ろが丸い妻板の高い箱"""
    n = 9 if lite else 21
    d0, d1, top, side = (12.66, 14.92, 4.12, 3.86) if tall else (12.66, 14.80, 3.865, 3.705)
    m = "resistor_box"
    if tall:                                                  # 前の立ち上がりの板
        a, b = arch(3.86, 3.70, n), arch(top, side, n)
        A, B = (np.stack([np.full(n, 10 - d), q[:, 0], q[:, 1]], 1) for d, q in ((12.66, a), (12.95, b)))
        s.quads(A, B, np.repeat([unit([.7, 0, .7])], n, 0), None, "cooler_cap")
        for sg in (-1, 1):
            zb = ROOF(W) - .02
            s.polygon(np.array([(10 - 12.66, sg * W, zb), (10 - 12.95, sg * W, zb), (10 - 12.95, sg * W, side), (10 - 12.66, sg * W, 3.70)]), [0, sg, 0], None, "cooler_cap")
        d0 = 12.95
    hull(s, d0, d1, top, side, m, n, (False, True), ROOF(W) + .055)
    for sg in (-1, 1):                                        # 下の風の通るすき間
        box(s, (10 - (d0 + d1) / 2, sg * (W - .05), ROOF(W) + .02), EYE, ((d1 - d0) / 2 - .01, .012, .05), "gap")
        if lite:
            continue
        for d in np.linspace(d0 + .12, d1 - .12, 6):          # 脚と、ふたの留め金
            box(s, (10 - d, sg * (W + .006), ROOF(W) + .040), EYE, (.022, .014, .060), "steel", .003)
            tube(s, [(10 - d, sg * (W + .012), ROOF(W) + .10), (10 - d, sg * (W + .034), ROOF(W) + .085), (10 - d, sg * (W + .020), ROOF(W) + .03)], .006, "steel", 5)
        c = arch(top, side, n)
        for d in np.linspace(d0 + .02, d1 - .02, 5):
            q = c[n // 2:] if sg > 0 else c[:n // 2 + 1]
            tube(s, np.stack([np.full(len(q), 10 - d), q[:, 0], q[:, 1] + .003], 1), .008, m, 5)
        for d in np.arange(d0 + .22, d1 - .1, .13):            # 上面の排気のすき間
            f = lambda y: float(np.interp(y, c[:, 0], c[:, 1]))
            a, b = f(sg * .10), f(sg * .62)
            u = unit([0, sg * .52, b - a])
            box(s, (10 - d, sg * .36, .5 * (a + b) + .008), np.array([[1.0, 0, 0], u, np.cross([1.0, 0, 0], u)]), (.020, .24, .002), "gap")


def stack(s, x, y, h, r=.066, sheds=5, seg=18):
    """がいし: 緑のひだ"""
    z0 = ROOF(y) - .02
    prof = [(r * .95, 0), (r * .95, .028), (r * .55, .032)]
    p = (h - .075) / sheds
    for k in range(sheds):
        a = .040 + p * k
        prof += [(r * .52, a), (r, a + p * .22), (r * .94, a + p * .45), (r * .52, a + p * .72)]
    prof += [(r * .5, h - .030), (r * .66, h - .028), (r * .66, h), (0, h)]
    lathe(s, (x, y, z0), [0, 0, 1], prof, "insulator", seg)
    return z0 + h


def pantograph(raise_to=5.05, lite=False):
    """PS33G 形シングルアームパンタグラフ。すり板の真下が原点、Z は車両と同じ。ひざは -X（後ろ）側へ折れる"""
    s = Soup()
    m, dk = "panta", "panta_dark"
    zb = S.Z_TOP + .255
    seg = 8 if lite else 14
    for x in (-.52, .52):                                    # がいし
        for y in (-.50, .50):
            stack(s, x, y, zb - ROOF(y) + .015, .068, 2 if lite else 4, seg)
    for y in (-.50, .50):                                    # 台枠
        box(s, (0, y, zb + .022), EYE, (.60, .030, .026), dk, 0 if lite else .005)
    for x in (-.52, .52, -.10):
        box(s, (x, 0, zb + .022), EYE, (.032, .50, .024), dk, 0 if lite else .005)
    piv = np.array([.34, 0, zb + .125])                       # 主軸（前寄り）
    box(s, (.34, 0, zb + .072), EYE, (.090, .14, .055), dk, 0 if lite else .010)
    tube(s, [piv - [0, .25, 0], piv + [0, .25, 0]], .044, dk, seg)
    zh = raise_to
    kh = (zh - .16 - piv[2]) * .50
    l1 = 1.62
    knee = piv + np.array([-math.sqrt(max(l1 ** 2 - kh ** 2, .05)), 0, kh])
    dz = zh - .13 - knee[2]
    head = np.array([0.0, 0, knee[2] + dz])
    tube(s, [piv, knee], [.052, .038], m, seg)                # 下枠
    tube(s, [piv + [-.16, .11, -.070], knee + [.060, .055, -.080]], .014, dk, 8)
    tube(s, [knee - [0, .12, 0], knee + [0, .12, 0]], .032, dk, seg)
    for sg in (-1, 1):                                       # 上枠（先で開く 2 本）
        tube(s, [knee + [0, sg * .06, 0], knee * .45 + head * .55 + [0, sg * .16, 0], head + [0, sg * .34, -.02]], [.023, .019, .015], m, 10)
    q = knee * .55 + head * .45
    tube(s, [q - [0, .14, 0], q + [0, .14, 0]], .011, m, 8)
    tube(s, [knee + [.02, 0, .048], head + [-.06, 0, -.05]], .008, dk, 6)
    tube(s, [head - [0, .42, .02], head + [0, .42, -.02]], .014, m, 10)
    for x in (-.175, .175):                                  # すり板 2 本と、両端のホーン
        box(s, (x, 0, zh - .018), EYE, (.026, .56, .018), "slider", 0)
        box(s, (x, 0, zh - .046), EYE, (.022, .59, .010), m, 0 if lite else .003)
        for sg in (-1, 1):
            tube(s, [(x, sg * .56, zh - .03), (x, sg * .70, zh - .045), (x * .92, sg * .82, zh - .11), (x * .85, sg * .90, zh - .22)], .013, m, 8)
    for sg in (-1, 1):
        tube(s, [(-.175, sg * .35, zh - .06), (0, sg * .35, zh - .085), (.175, sg * .35, zh - .06)], .010, dk, 8)
        lathe(s, (0, sg * .35, zh - .15), [0, 0, 1], [(.026, 0), (.026, .075)], dk, 10)
    # 上げばね（空気ばね）、降下のしくみ、かぎ
    lathe(s, piv + [-.18, -.20, -.02], [-1, 0, 0], [(0, 0), (.052, 0), (.052, .40), (.020, .41), (.020, .54)], dk, seg)
    lathe(s, piv + [-.14, .20, -.03], [-1, 0, 0], [(0, 0), (.036, 0), (.036, .50), (0, .50)], "panta_dark", seg)
    box(s, (-.42, 0, zb + .10), EYE, (.035, .05, .06), dk, .006)
    if lite:
        return s
    tube(s, [(.52, .30, zb + .04), (.60, .34, zb + .09), (.50, .30, zb + .15), (piv[0], .24, piv[2])], .008, "copper", 6)     # わたり線
    tube(s, [(knee[0], .12, knee[2]), (knee[0] - .09, .16, knee[2] + .02), (knee[0] - .05, .13, knee[2] + .11), (knee[0] + .10, .09, knee[2] + .06)], .007, "copper", 6)
    return s


def panta_gear(s, lite=False):
    """パンタグラフまわり: 避雷器、断路器、がいしと母線、後ろの丸い台と箱"""
    x = 10 - PANTA_D
    seg = 8 if lite else 18
    z = S.Z_TOP
    zc = z + .30
    for dx, y in ((-.95, .42), (-.95, -.42), (-1.28, .42)):
        stack(s, x + dx, y, zc - ROOF(y) + .02, .062, 2 if lite else 4, seg)
    lathe(s, (x - 1.28, -.30, ROOF(.30) - .02), [0, 0, 1], [(.052, 0), (.052, .05), (.040, .055), (.040, .30), (.052, .31), (.052, .34), (.018, .35), (.018, .39), (0, .39)], "roof_box", seg)      # 避雷器
    lathe(s, (x - 1.82, .12, z - .02), [0, 0, 1], [(.230, 0), (.230, .075), (.210, .095), (0, .105)], "roof_box", 12 if lite else 28)      # 丸く低い台
    box(s, (x - 2.42, -.10, z + .075), EYE, (.24, .30, .085), "roof_box", 0 if lite else .014)
    for sg in (-1, 1):                                       # 両わきの歩み板
        for y in (.80, .93):
            box(s, (x - .1, sg * y, ROOF(y) + .045), EYE, (1.25, .055, .012), "roof_box", 0 if lite else .003)
        for dx in (-1.1, -.1, .9) if not lite else ():
            box(s, (x + dx, sg * .865, ROOF(.865) + .012), EYE, (.02, .11, .028), "roof_box")
    if lite:
        return
    box(s, (x - 2.42, -.10, z + .164), EYE, (.255, .315, .008), "roof_box", .003)
    tube(s, [(x - .52, .42, z + .29), (x - .74, .42, zc + .06), (x - .95, .42, zc), (x - 1.28, .42, zc)], .011, "copper", 8)
    tube(s, [(x - .52, -.38, z + .29), (x - .76, -.42, zc + .05), (x - .95, -.42, zc), (x - 1.14, -.36, zc + .05), (x - 1.28, -.30, z + .37)], .011, "copper", 8)
    tube(s, [(x - 1.28, .42, zc), (x - 1.42, .38, zc - .06), (x - 1.52, .26, z + .10), (x - 1.68, .18, z + .085)], .018, "hose", 8)
    tube(s, [(x - 2.05, .12, z + .05), (x - 2.20, .0, z + .03), (x - 2.20, -.05, z + .04)], .016, "hose", 8)
    for k in range(6):
        a = math.radians(60 * k)
        disc(s, (x - 1.82 + .20 * math.cos(a), .12 + .20 * math.sin(a), z + .060), [0, 0, 1], .010, "bolt", 6, .022)


def build(car, lite=False):
    s = Soup()
    cooler(s, lite)
    resistor(s, lite, car == "Mp")
    if car in S.PANTO:
        panta_gear(s, lite)
    x = 10 - 6.47                                            # 前寄りの細い円筒のアンテナ
    box(s, (x, 0, S.Z_TOP + .008), EYE, (.16, .13, .014), "roof_metal", 0 if lite else .004)
    lathe(s, (x, 0, S.Z_TOP + .020), [0, 0, 1], [(.062, 0), (.062, .012), (.050, .020), (.046, .27), (.038, .29), (0, .295)], "antenna", 10 if lite else 20)
    if car == "Mp":                                          # 屋根の縁に沿って後ろへ延びる高圧の電線
        y = -.62
        q = [(10 - d, y, ROOF(y) + h) for d, h in ((14.92, .10), (15.3, .055), (16.5, .055), (18.0, .055), (19.3, .055), (19.66, .03))]
        tube(s, q, .026, "hose", 8)
        if not lite:
            for d in (15.35, 16.2, 17.05, 17.9, 18.75, 19.45):
                box(s, (10 - d, y, ROOF(y) + .030), EYE, (.022, .060, .034), "roof_metal", .004)
    if not lite:                                             # 屋根布の継ぎ目の押さえ
        for d in (5.0, 7.55, 15.4) + ((2.6,) if car in S.HEADS else ()):
            y = np.linspace(-1.12, 1.12, 13)
            tube(s, [(10 - d, a, ROOF(a) + .001) for a in y], .007, "roof", 5)
    return s
