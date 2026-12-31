"""東京駅 丸の内駅舎（赤れんがの 3 階建て、南北のドーム）。

座標は tokyo.py と同じ（x = 新潟方、y = 西、z = 新幹線のレール面から）。各部の位置は空中写真 [写] から、ドームなどの高さは
OpenStreetMap の値（棟 22 m、塔 28 m、ドーム 36 m）から。窓割りと細部は推定。
"""
import numpy as np
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import unary_union

import parts as P
from lib.civil import polygons

EAVE, RIDGE = 17.0, 22.4                                   # 軒と棟（地面から）
MID = -129.8                                               # 本体の中心線の、下り線から右への距離
DOME = (-121.0, 78.4)                                      # 南北のドームの中心
SQUARE = [(-67.0, -138.0, 8.0), (27.6, -138.0, 8.0), (-36.4, -139.6, 6.6), (-6.4, -139.6, 6.6), (-187.0, -110.0, 8.0)]   # 角塔 (x, 右への距離, 幅)
ROUND = [(-157.4, -140.0, 4.4), (114.4, -140.4, 4.0), (114.4, -120.0, 4.0), (-192.4, -97.0, 5.8)]                         # 円塔 (…, 半径)
WING = ((-147.6, -128.6), (-186.0, -96.8), 23.0)           # 南の翼（45° に折れる）の中心線と幅
rect = lambda x0, x1, o0, o1: box(x0, -o1, x1, -o0)


def pavilion(cx):
    """ドームの下の八角形の張り出し。"""
    q = [(-13.5, -158), (13.5, -158), (27, -145.5), (27, -139), (21, -118), (12.5, -110), (-12.5, -110), (-21, -118), (-27, -139), (-27, -145.5)]
    return Polygon([(cx + a, -o) for a, o in q]).buffer(0)


def wing():
    a, b, w = np.array(WING[0]), np.array(WING[1]), WING[2]
    a, b = a * [1, -1], b * [1, -1]
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([-d[1], d[0]]) * w / 2
    return np.array([a - n, b - n, b + n, a + n])


def brick(m, g, z0, h=EAVE, bay=4.0):
    """図形のまわりに、赤れんがの外壁を立てる（画像 1 枚が幅 4 m の窓 1 つ分）。"""
    for q in polygons(g):
        l = np.array(q.exterior.coords)[:-1]
        if np.sum(l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]) < 0:
            l = l[::-1]
        for a, b in zip(l, np.roll(l, -1, 0)):
            L = np.linalg.norm(b - a)
            if L < .05:
                continue
            n = max(1, round(L / bay)) if L > 2.2 else L / bay
            m.quads("maru", [[(*a, z0), (*b, z0), (*b, z0 + h), (*a, z0 + h)]], [[(0, 0), (n, 0), (n, 1), (0, 1)]])


def cone(m, mat, c, prof, n=16, turn=0.0):
    """回転体。prof: [(半径, 高さ)] を下から。"""
    t = turn + np.arange(n + 1) * 2 * np.pi / n
    d = np.c_[np.cos(t), np.sin(t)]
    for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
        A, B = np.c_[c + d * r0, np.full(n + 1, z0)], np.c_[c + d * r1, np.full(n + 1, z1)]
        k = np.array([z1 - z0, r0 - r1])        # 法線（外, 上）
        k = k / (np.linalg.norm(k) or 1)
        N = np.c_[d * k[0], np.full(n + 1, k[1])]
        for p, q in (((A[:-1], A[1:], B[1:]), (N[:-1], N[1:], N[1:])), ((A[:-1], B[1:], B[:-1]), (N[:-1], N[1:], N[:-1]))):
            p = np.stack(p, 1)
            ok = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > 1e-6
            m.add(mat, p[ok], None, np.stack(q, 1)[ok])


def spire(m, c, r, z0, z1, square, lod):
    """塔の屋根と飾り。"""
    if square:
        q = [np.r_[c + np.array(k) * r, z0] for k in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
        for a, b in zip(q, q[1:] + q[:1]):
            m.add("roofdark", [[a, b, np.r_[c, z1]]])
        m.box("granite", (*(c - r - .3), z0 - .7), (*(c + r + .3), z0))
    else:
        cone(m, "granite", c, [(r + .4, z0 - .7), (r + .4, z0)], 12)
        k = (z1 - z0) / 8
        cone(m, "roofdark", c, [(r + .3, z0), (r * .97, z0 + 2.4 * k), (r * .72, z0 + 5 * k), (r * .3, z0 + 7.1 * k), (.12, z0 + 8 * k)], 12)
    if not lod:
        m.tube("verdigris", (*c, z1 - .4), (*c, z1 + 2.4), .09, 6)


def dome(m, cx, g, lod):
    c, poly, n = np.array([cx, -MID]), pavilion(cx), 16 if not lod else 12
    # 八角形の軒から、ドームの胴までの屋根
    v = np.array(poly.exterior.coords)[:-1] - c
    th = np.unique(np.round(np.r_[np.arctan2(v[:, 1], v[:, 0]), np.arange(n) * 2 * np.pi / n - np.pi], 4))
    th = np.r_[th, th[0] + 2 * np.pi]
    e = np.array([poly.exterior.intersection(LineString([c, c + 60 * np.array([np.cos(t), np.sin(t)])])).representative_point().coords[0] for t in th])
    i = np.c_[c[0] + 10.9 * np.cos(th), c[1] + 10.9 * np.sin(th)]
    z0, z1 = g + EAVE, g + 22.6
    m.quads("roofdark", np.stack([np.c_[e[:-1], np.full(len(th) - 1, z0)], np.c_[e[1:], np.full(len(th) - 1, z0)], np.c_[i[1:], np.full(len(th) - 1, z1)], np.c_[i[:-1], np.full(len(th) - 1, z1)]], 1))
    cone(m, "granite", c, [(11.0, z1 - .8), (11.0, g + 26.4), (11.9, g + 26.6), (11.9, g + 27.1), (11.2, g + 27.1)], n)
    cone(m, "roofdark", c, [(11.2, g + 27.0), (10.9, g + 29.0), (9.9, g + 31.0), (8.0, g + 32.9), (5.4, g + 34.2), (2.4, g + 34.8)], 24 if not lod else 12)
    cone(m, "granite", c, [(2.2, g + 34.5), (2.2, g + 36.0), (2.6, g + 36.1), (2.6, g + 36.4)], 10)
    cone(m, "verdigris", c, [(2.6, g + 36.4), (1.5, g + 37.4), (.1, g + 38.2)], 10)
    if not lod:
        m.tube("verdigris", (*c, g + 38), (*c, g + 40.4), .1, 6)
        for t in np.arange(16) * np.pi / 8:                # ドームの骨と、胴の窓
            d = np.array([np.cos(t), np.sin(t)])
            q = [np.r_[c + d * r, z] for r, z in ((11.3, g + 27.0), (11.0, g + 29.05), (10.0, g + 31.05), (8.1, g + 33.0), (5.5, g + 34.3), (2.4, g + 34.95))]
            m.beam("verdigris", q[:-1], q[1:], .32, .2, caps=False)
            u = t + np.pi / 16
            d, s = np.array([np.cos(u), np.sin(u)]), np.array([-np.sin(u), np.cos(u)])
            m.obox("glassdark", (*(c + d * 10.75), g + 24.7), (.2, 1.7, 2.3), u).obox("verdigris", (*(c + d * 10.72), g + 24.7), (.2, 2.3, 2.9), u)
    # 正面と斜めの面の破風
    for a, b, w in (((-13.5, -158), (13.5, -158), 12.0), ((13.5, -158), (27, -145.5), 10.0), ((-27, -145.5), (-13.5, -158), 10.0)):
        a, b = np.array([cx + a[0], -a[1]]), np.array([cx + b[0], -b[1]])
        k, s = (a + b) / 2, (b - a) / np.linalg.norm(b - a)
        o = k - c
        o = o - s * (o @ s)
        o /= np.linalg.norm(o)
        f, back, h = k + o * .35, k - o * 17.0, s * w / 2
        q = np.array([f - h, back - h, back + h, f + h])
        if np.sum(q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]) < 0:
            q = q[::-1][[0, 1, 2, 3]]                      # 反時計まわりに。はじめの辺は、棟と平行のまま
        P.gable(m, "roofdark", q, g + 18.6, g + 23.6, over=.25, wall="brick")
        r = np.array([[*(f + h), g + EAVE - 1], [*(f - h), g + EAVE - 1], [*(f - h), g + 18.7], [*(f + h), g + 18.7]])
        m.quads("brick", [r, r[::-1]])
        if not lod:
            y = np.arctan2(o[1], o[0])
            m.obox("granite", (*(f + o * .05), g + 18.2), (.5, w, .5), y)
            for r, mat, t in ((1.55, "granite", .16), (1.15, "glassdark", .24)):    # 丸窓
                m.tube(mat, (*(f - o * .1), g + 20.4), (*(f + o * t), g + 20.4), r, 14, caps=True)


def hip(m, r, z0, z1, over=.5):
    """棟が長い辺と平行な切妻屋根。"""
    P.gable(m, "roofdark", r, z0, z1, over=over, wall="brick")


def build(m, F, lod):
    x = np.linspace(-130, 90, 9)
    g = float(np.median(F.ground(x, x * 0 + 172)))         # 駅前の広場の地面
    body = rect(-147, 114, -141, -119.4)
    w = wing()
    center = rect(-39.5, -3.5, -144, -119.4)
    shape = unary_union([body, Polygon(w), center, *[pavilion(c) for c in DOME]]).buffer(.02)
    brick(m, shape.simplify(.1), g)
    for q in polygons(shape):                              # 軒の蛇腹と、地面ぎわの石積み
        l = np.array(q.exterior.coords)
        for a, b in zip(l, l[1:]):
            if np.linalg.norm(b - a) > .6:
                m.beam("granite", (*a, g + EAVE + .1), (*b, g + EAVE + .1), .9, .55)
                if not lod:
                    m.beam("granite", (*a, g + .5), (*b, g + .5), .5, 1.0)
    # 屋根
    hip(m, np.array([(-147, 119.4), (114, 119.4), (114, 141), (-147, 141)]), g + EAVE + .3, g + RIDGE)
    hip(m, w[[0, 1, 2, 3]], g + EAVE + .3, g + RIDGE)
    hip(m, np.array([(-12, 119.6), (-12, 144.6), (-31, 144.6), (-31, 119.6)]), g + EAVE + .5, g + 25.0)    # 中央の破風
    for c in DOME:
        dome(m, c, g, lod)
    for a, o, r in SQUARE:
        c = np.array([a, -o])
        brick(m, box(*(c - r / 2), *(c + r / 2)), g, 20.6)
        spire(m, c, r / 2, g + 20.9, g + 28.0, True, lod)
    for a, o, r in ROUND:
        brick(m, Point(a, -o).buffer(r, 3), g, 18.4)
        spire(m, np.array([a, -o]), r, g + 18.8, g + 26.0, False, lod)
    # ドームの前をめぐる平屋のひさし
    for c in DOME:
        q = pavilion(c)
        ring = q.buffer(8.2, join_style="mitre").difference(q).intersection(box(c - 60, 146.0, c + 60, 200))
        m.solid(ring, g + 4.5, g + 5.6, "galv", "granite", "roofwhite")
        l = np.array(q.buffer(7.5, join_style="mitre").exterior.coords)
        for a, b in zip(l, l[1:]):
            n = int(np.linalg.norm(b - a) / 4.5)
            for t in np.linspace(0, 1, max(2, n + 1))[:-1]:
                p = a + (b - a) * t
                if p[1] > 147:
                    m.box("granite", (*(p - .35), g - .5), (*(p + .35), g + 4.5), "t b")
    # 中央玄関の車寄せ
    c = Point(-21.4, 143.5).buffer(13.5, 8 if not lod else 4).intersection(box(-60, 143, 20, 170))
    m.solid(c, g + 5.6, g + 6.8, "roofdark", "granite", "roofwhite")
    l = np.array(c.exterior.coords)
    for p in l[::1 if not lod else 3]:
        if p[1] > 145:
            k = p + (np.array([-21.4, 143.5]) - p) * .06
            m.box("granite", (*(k - .4), g - .5), (*(k + .4), g + 5.6), "t b")
    if lod:
        return
    for x in [v for v in np.arange(-91, 60, 7.6) if not any(abs(v - q[0]) < q[2] / 2 + 1.6 for q in SQUARE[:4]) and not -33 < v < -10]:      # 屋根窓
        for s in (-1, 1):
            y = -MID + s * 7.2
            zr = g + EAVE + .3 + (RIDGE - EAVE - .3) * (10.8 - 7.2) / 10.8
            y0, y1 = sorted((y, y - s * 3.0))
            m.box("granite", (x - .9, y0, zr - .4), (x + .9, y1, zr + 1.5), "b t").box("glassdark", (x - .6, y + s * .02 - .03, zr + .1), (x + .6, y + s * .02 + .03, zr + 1.3))
            m.box("verdigris", (x - 1.15, y0 - .25, zr + 1.5), (x + 1.15, y1 + .25, zr + 1.7))
