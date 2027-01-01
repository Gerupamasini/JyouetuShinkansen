"""東京駅: 新幹線 20〜23 番線（tokyo）、丸の内側の在来線ホームと中央線（tokyo_west）、丸の内駅舎（tokyo_maru）、東海道新幹線と八重洲口（tokyo_east）。

x は駅の中心（下り線の距離）から新潟方、y は西（丸の内側）が正、z は新幹線のレール面から。新幹線のホームだけは stations.py と同じく下り線に沿って曲げ、
ほかは、OpenStreetMap の線路とホームの縁（data/tokyo.json。tools/joetsu/tokyo.py が作る）を、まっすぐな座標のまま使う。
高さは [推]: 在来線と東海道新幹線のレール面は新幹線と同じ、中央線は 1 階分（7.4 m）上。
"""
import json
import os

import numpy as np
from shapely import contains_xy
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

import marunouchi
import parts as P
from data import HERE, Frame, T
from lib.civil import Model, polygons
from materials import TILE, sign3_uv
from stations import TOP, Station

C = float(T["center"]["東京"])
F = Frame("D", C)
J = json.load(open(os.path.join(HERE, "data", "tokyo.json"), encoding="utf-8"))
SPEC = dict(name="東京", roofs=[], base=dict(left=-26.0, right=24.0), stairs=(-150, -105, -60, -15, 30, 75, 120), waiting=(-82, 52))
HALL = (-228.0, 205.0)                                     # 1 階に外壁のある範囲（ほかは柱だけの高架橋）
UPPER = 7.4                                                # 中央線のレール面
rise = lambda x: np.interp(x, [260, 640], [UPPER, UPPER - 4.6])     # 中央線は、北へ下っていく


def loc(p):
    a = np.asarray(p, float).reshape(-1, 2) / 10
    return F.local(np.c_[a[:, 0], -a[:, 1]])


class Side:
    """線路とホームの、曲がった帯を作る道具。"""

    def __init__(self, lod):
        self.m, self.lod = Model(TILE), lod
        self.g = float(np.median(F.ground(np.linspace(-150, 150, 7), np.zeros(7))))
        self.tracks = [(k, loc(p)) for k, p in J["track"]]
        self.plat = {n: [(lambda q: q[np.argsort(q[:, 0])])(loc(p)) for p in e] for n, e in J["platform"].items()}
        self.deck = [Polygon(loc(p)).buffer(0) for p in J["deck"]]

    # ---- 帯 ----

    def ribbon(self, mat, x, ya, yb, za, zb, down=False):
        """x に沿った帯。ya（西）と yb（東）の間。"""
        za, zb = np.broadcast_to(za, len(x)), np.broadcast_to(zb, len(x))
        q = np.stack([np.c_[x[:-1], yb[:-1], zb[:-1]], np.c_[x[1:], yb[1:], zb[1:]], np.c_[x[1:], ya[1:], za[1:]], np.c_[x[:-1], ya[:-1], za[:-1]]], 1)
        self.m.quads(mat, q[:, ::-1] if down else q)

    def curb(self, mat, x, y, z0, z1, s):
        """x に沿った縦の面。s: 外の向き（1 西、−1 東）"""
        z0, z1 = np.broadcast_to(z0, len(x)), np.broadcast_to(z1, len(x))
        q = np.stack([np.c_[x[:-1], y[:-1], z0[:-1]], np.c_[x[1:], y[1:], z0[1:]], np.c_[x[1:], y[1:], z1[1:]], np.c_[x[:-1], y[:-1], z1[:-1]]], 1)
        self.m.quads(mat, q[:, ::-1] if s > 0 else q)

    def edges(self, n, step):
        """ホーム n の (x, 西の縁, 東の縁)"""
        a, b = self.plat[n]
        x0, x1 = max(a[0, 0], b[0, 0]), min(a[-1, 0], b[-1, 0])
        x = np.linspace(x0, x1, max(3, round((x1 - x0) / step)))
        return x, np.interp(x, *a.T), np.interp(x, *b.T)

    # ---- 線路 ----

    def rails(self, kinds):
        m = self.m
        for i, (k, p) in enumerate(self.tracks):
            if k not in kinds:
                continue
            l = LineString(p)
            v = np.linspace(0, l.length, max(2, round(l.length / (14 if not self.lod else 40)) + 1))
            q = np.array([l.interpolate(s).coords[0] for s in v])
            d = np.gradient(q, axis=0)
            d /= np.linalg.norm(d, axis=1)[:, None]
            n = np.c_[-d[:, 1], d[:, 0]]                   # 左
            z = rise(q[:, 0]) if k == 2 else np.zeros(len(q))
            zb = z - .17 - (i % 6) * .006                  # となりの線路の道床と、同じ高さで重ならないようにする
            w = 2.0
            L, R = np.c_[q + n * w, zb], np.c_[q - n * w, zb]
            u, a, b = v / 2.4, .5 - w / 4.8, .5 + w / 4.8
            uv = np.stack([np.stack([u[:-1], a + 0 * u[1:]], -1), np.stack([u[1:], a + 0 * u[1:]], -1), np.stack([u[1:], b + 0 * u[1:]], -1), np.stack([u[:-1], b + 0 * u[1:]], -1)], 1)
            m.quads("sleeper", np.stack([R[:-1], R[1:], L[1:], L[:-1]], 1), uv)
            g = (1.435 if k == 1 else 1.067) / 2 + .035
            for s in (-1, 1):
                c = np.c_[q + n * g * s, z - .075]
                m.beam("galv", c[:-1], c[1:], .07, .15, caps=False)
            if not self.lod:                               # 電車線
                for h, r in ((5.0, .012), (5.85, .012)):
                    c = np.c_[q, z + h]
                    m.beam("black", c[:-1], c[1:], .03, .03, caps=False)

    def floor(self, side):
        """高架の床と柱、1 階の外壁。"""
        from stations_spec import BASE
        m, g = self.m, self.g
        for d in self.deck:
            if (d.centroid.y > 0) != (side > 0):
                continue
            m.solid(d, -1.35, -.26, "asphalt", "concrete", "concrete2")
            l = np.array(d.exterior.coords)[:-1]
            if np.sum(l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]) < 0:
                l = l[::-1]
            rows = [(g + a - (1.5 if a == 0 else 0), -1.35 if b is None else min(g + b, -1.35), mat, dict(win=w[0]) if w else {}) for a, b, mat, *w in BASE["shop"]]
            hall = d.intersection(box(HALL[0], -300, HALL[1], 300))
            for q in polygons(hall):
                l = np.array(q.simplify(.4).exterior.coords)[:-1]
                if np.sum(l[:, 0] * np.roll(l[:, 1], -1) - np.roll(l[:, 0], -1) * l[:, 1]) < 0:
                    l = l[::-1]
                for a, b in zip(l, np.roll(l, -1, 0)):
                    if np.linalg.norm(b - a) > .5:
                        P.facade(m, a, b, rows, 1 if self.lod else 0, 0)
            X, Y = np.meshgrid(np.arange(-425, 640, 10.0 if not self.lod else 20.0), np.arange(-90, 125, 6.5))
            X, Y = X.ravel(), Y.ravel()
            k = contains_xy(d.buffer(-.8), X, Y) & ((X < HALL[0] - 2) | (X > HALL[1] + 2))
            if k.any():
                z = F.ground(X[k], Y[k]) - .5
                c = np.c_[X[k], Y[k]]
                m.box("concrete", np.c_[c - .45, z], np.c_[c + .45, np.full(len(c), -1.35)], "b t")

    # ---- ホーム ----

    def platform(self, n, top=TOP, z=0.0, mat="roofgray", tall=5.3):
        m, lod = self.m, self.lod
        x, a, b = self.edges(n, 8.0 if not lod else 30.0)
        a, b = np.maximum(a, b), np.minimum(a, b)
        zt = z + top
        self.ribbon("asphalt", x, a, b, zt, zt)
        for y, s in ((a, 1), (b, -1)):
            self.curb("concrete", x, y, z - .3, zt, s)
            u, v = y - s * .8, y - s * 1.1
            self.ribbon("concrete", x, *((y, u) if s > 0 else (u, y)), zt + .006, zt + .006)
            self.ribbon("tactile", x, *((u, v) if s > 0 else (v, u)), zt + .009, zt + .009)
        for i in (0, -1):
            m.quads("concrete", [[(x[i], a[i], z - .3), (x[i], b[i], z - .3), (x[i], b[i], zt), (x[i], a[i], zt)][::1 if i == 0 else -1]])
        # 上屋
        c, zc, ze = (a + b) / 2, z + tall, z + tall + .45
        ya, yb = a + .5, b - .5
        for h, down, k in ((0, False, mat), (-.18, True, "roofwhite")):
            self.ribbon(k, x, ya, c, ze + h, zc + h, down)
            self.ribbon(k, x, c, yb, zc + h, ze + h, down)
        self.curb("frame", x, ya, ze - .5, ze + .05, 1)
        self.curb("frame", x, yb, ze - .5, ze + .05, -1)
        self.curb("frame", x, ya - .02, ze - .5, ze + .05, -1)
        self.curb("frame", x, yb + .02, ze - .5, ze + .05, 1)
        f = lambda q, v: float(np.interp(v, x, q))
        wide = float(np.median(a - b)) > 8.5
        for v in np.arange(x[0] + 6, x[-1] - 3, 10.0 if not lod else 20.0):
            for o in ((-2.1, 2.1) if wide else (0,)):
                y = f(c, v) + o
                m.box("frame", (v - .17, y - .17, zt), (v + .17, y + .17, zc - .15 + abs(o) * .06), "b t")
            if not lod:
                m.beam("frame", (v, f(ya, v) - .3, ze - .38), (v, f(c, v), zc - .38), .18, .34, caps=False).beam("frame", (v, f(c, v), zc - .38), (v, f(yb, v) + .3, ze - .38), .18, .34, caps=False)
        if lod:
            return
        for o in (.27, .73):                               # 照明
            y = a * o + b * (1 - o)
            for v in np.arange(x[0] + 3, x[-1] - 4, 6.0):
                w = float(np.interp(v + 1.2, x, y))
                m.box("lamp", (v, w - .07, zc - .22), (v + 2.4, w + .07, zc - .14), "t")
        for i, v in enumerate(np.arange(x[0] + 24, x[-1] - 24, 38.0)):    # 階段の囲い・売店・ベンチ
            w = f(c, v)
            if i % 2 == 0:
                m.box("alu", (v, w - 1.7, zt), (v + 9, w - 1.6, zt + 1.1), "b").box("alu", (v, w + 1.6, zt), (v + 9, w + 1.7, zt + 1.1), "b").box("alu", (v, w - 1.7, zt), (v + .1, w + 1.7, zt + 1.1), "b")
                m.quads("dark", [[(v + .1, w - 1.6, zt + .012), (v + 9, w - 1.6, zt + .012), (v + 9, w + 1.6, zt + .012), (v + .1, w + 1.6, zt + .012)]])
            else:
                m.box(("green", "wall", "blue")[i // 2 % 3], (v, w - 1.3, zt), (v + 6, w + 1.3, zt + 2.6), "b").box("glassdark", (v + .5, w - 1.32, zt + 1), (v + 5.5, w + 1.32, zt + 2.2), "b t")
            m.box("bench", (v + 14, w - .25, zt + .4), (v + 17, w + .25, zt + .46))
            uv = sign3_uv()["nb_tokyo"]
            k = v + 20
            y = f(c, k)
            m.box("black", (k - .06, y - 1.25, zt + 2.55), (k + .06, y + 1.25, zt + 3.3))
            for d in (-1, 1):
                m.sign("signs3", (k + d * .07, y, zt + 2.92), 2.4, .7, (0, d, 0), uv)
            m.tube("frame", (k, y - 1, zt + 3.3), (k, y - 1, zc - .1), .03, 5).tube("frame", (k, y + 1, zt + 3.3), (k, y + 1, zc - .1), .03, 5)

    def gantries(self, y0, y1, xs, z=0.0):
        """線路をまたぐ架線の梁。"""
        m = self.m
        for v in xs:
            a, b = y0(v) if callable(y0) else y0, y1(v) if callable(y1) else y1
            for h in (6.9, 7.7):
                m.beam("galv", (v, a, z + h), (v, b, z + h), .13, .13)
            for y in (a, b):
                m.box("galv", (v - .17, y - .17, z - .3), (v + .17, y + .17, z + 7.8), "b")
            n = max(2, int((a - b) / 1.6))
            w = np.linspace(a, b, n + 1)
            if not self.lod:
                e = np.arange(n) % 2
                m.beam("galv", np.c_[np.full(n, v), w[:-1], z + np.where(e, 6.9, 7.7)], np.c_[np.full(n, v), w[1:], z + np.where(e, 7.7, 6.9)], .07, .07, caps=False)


def west(lod):
    """在来線 3〜10 番線と、その上の中央線 1・2 番線。"""
    S = Side(lod)
    m = S.m
    S.floor(1)
    S.rails((0, 2))
    for n in ("3-4", "5-6", "7-8", "9-10"):
        S.platform(n, 1.1)
    out = lambda s: (lambda v: float(max((np.interp(v, *q[np.argsort(q[:, 0])].T) for k, q in S.tracks if k == 0 and q[:, 0].min() <= v <= q[:, 0].max()), key=lambda y: s * y)) + s * 2.6)
    S.gantries(out(1), out(-1), np.arange(-400, 630, 45.0 if not lod else 90.0))
    # 中央線: 高い高架橋と、かまぼこ形の屋根のホーム
    up = [LineString(p) for k, p in S.tracks if k == 2]
    x, a, b = S.edges("1-2", 8.0 if not lod else 30.0)
    a, b = np.maximum(a, b), np.minimum(a, b)
    deck = unary_union([l.buffer(2.9, cap_style="flat") for l in up] + [Polygon(np.r_[np.c_[x, a], np.c_[x, b][::-1]])]).buffer(2).buffer(-2)
    for lo, hi in ((-430, 260), (260, 640)):
        g = deck.intersection(box(lo, 0, hi, 300))
        m.solid(g, lambda p: rise(p[:, 0]) - 1.5, lambda p: rise(p[:, 0]) - .26, "asphalt", "concrete", "concrete2")
    for q in polygons(deck):
        l = np.array(q.simplify(.1).exterior.coords)
        l = np.concatenate([p + (r - p) * np.linspace(0, 1, max(1, int(np.linalg.norm(r - p) / 20)) + 1)[:-1, None] for p, r in zip(l, l[1:])] + [l[-1:]])
        k = rise(l[:, 0])
        m.beam("concrete", np.c_[l[:-1], k[:-1] + .25], np.c_[l[1:], k[1:] + .25], .2, 1.1, caps=False)          # 高欄
        r = np.array(q.buffer(-1.0).exterior.coords)
        L = LineString(r)
        for s in np.arange(0, L.length, 12.0 if not lod else 24.0):
            p = np.array(L.interpolate(s).coords[0])
            z = float(F.ground(p[:1], p[1:])[0])
            m.box("concrete" if p[0] > 125 or p[0] < -140 else "frame", (*(p - .42), z - .5), (*(p + .42), float(rise(p[0])) - 1.5), "b t")
    S.platform("1-2", 1.1, UPPER, "roofwhite", 4.3)
    tr = [np.concatenate([q for k, q in S.tracks if k == 2 and s * (q[:, 1].mean() - np.interp(q[:, 0].mean(), x, (a + b) / 2)) > 0 and q[:, 0].min() < 100]) for s in (1, -1)]
    ya, yb = [np.interp(x, *q[np.argsort(q[:, 0])].T) + s * 2.3 for q, s in zip(tr, (1, -1))]
    t = np.linspace(-1, 1, 9 if not lod else 5)
    Z = UPPER + 6.0 + 2.2 * (1 - t ** 2)
    Y = [ya + (yb - ya) * (k + 1) / 2 for k in t]
    for i in range(len(t) - 1):
        S.ribbon("verdigris", x, Y[i], Y[i + 1], Z[i], Z[i + 1])
        S.ribbon("roofwhite", x, Y[i], Y[i + 1], Z[i] - .16, Z[i + 1] - .16, True)
    for v in np.arange(x[0], x[-1] + 1, 12.0 if not lod else 24.0):
        y = np.array([np.interp(v, x, q) for q in Y])
        m.beam("white", np.c_[np.full(len(t) - 1, v), y[:-1], Z[:-1] + .1], np.c_[np.full(len(t) - 1, v), y[1:], Z[1:] + .1], .3, .4, caps=False)
        for k in (0, -1):
            m.box("frame", (v - .16, y[k] - .16, UPPER - .3), (v + .16, y[k] + .16, Z[0]), "b t")
    c = [(-36, 97.5), (-8.6, 97.5), (-8.6, 119), (-36, 119)]                     # 中央の、白く高い屋根 [写]
    m.solid(Polygon(c), UPPER + 8.4, UPPER + 9.6, "roofwhite", "roofwhite", "roofwhite")
    for i in range(4):
        P.facade(m, c[i], c[(i + 1) % 4], [(UPPER + 5.9, UPPER + 8.4, "glassdark", dict(win=(2.4, 1)))], lod, 0)
    return m, F.item()


def maru(lod):
    m = Model(TILE)
    marunouchi.build(m, F, lod)
    return m, F.item()


def east(lod):
    """東海道新幹線 14〜19 番線と、八重洲口（グランルーフ）。"""
    S = Side(lod)
    m, g, uv = S.m, S.g, sign3_uv()
    S.floor(-1)
    S.rails((1,))
    for n in ("14-15", "16-17", "18-19"):
        S.platform(n, 1.25, mat="roofwhite", tall=5.5)
    S.gantries(lambda v: float(np.interp(v, *S.plat["14-15"][0].T)) + 4.2 if v < 200 else -10.0, lambda v: float(np.interp(v, *S.plat["18-19"][1].T)) - 4.4, np.arange(-185, 205, 48.0))
    # 八重洲側の建物: ホームの外側に立つ壁と、グランルーフ
    x = np.linspace(-222, 200, 48 if not lod else 16)
    y = np.interp(x, *S.plat["18-19"][1].T) - 5.0
    zt = g + 19.5
    S.curb("panel", x, y, -.3, zt, 1)
    if not lod:
        for z in (2.2, 5.4, 8.6):
            S.curb("glassdark", x, y + .04, z, z + 1.5, 1)
    G = loc(J["granroof"])
    l = Polygon(G).buffer(0)
    k = x[(x > l.bounds[0] + 1) & (x < l.bounds[2] - 1)]
    k = np.linspace(l.bounds[0] + 1.2, l.bounds[2] - 1.2, 72 if not lod else 24)
    s = [l.intersection(LineString([(v, -300), (v, 300)])).bounds for v in k]
    hi, lo = np.array([q[3] for q in s]), np.array([q[1] for q in s])            # 建物側、広場側
    wall = np.interp(k, x, y) - 5.0
    # 建物側の壁（全面ガラス）と、壁の上の屋根
    n = len(k) - 1
    st = 3 if not lod else 1
    for i in range(0, n, st):
        j = min(i + st, n)
        P.facade(m, (k[i], wall[i]), (k[j], wall[j]), [(g - .5, g + 5.0, "glassdark", dict(win=(3.0, 1))), (g + 5.0, g + 6.2, "alu"), (g + 6.2, g + 17.6, "glassdark", dict(win=(2.4, 4))), (g + 17.6, zt, "panel")], lod, 0)
    S.ribbon("roofgray", k, np.interp(k, x, y), wall, zt, zt)
    q = x[x > k[-1]]
    if len(q) > 1:                                         # グランルーフより北は、壁 1 枚でふさぐ
        S.curb("panel", np.r_[k[-1], q], np.r_[np.interp(k[-1], x, y), np.interp(q, x, y)] - .3, g - .5, zt, -1)
        S.ribbon("alu", np.r_[k[-1], q], np.r_[np.interp(k[-1], x, y), np.interp(q, x, y)], np.r_[np.interp(k[-1], x, y), np.interp(q, x, y)] - .3, zt, zt)
    # 歩行者デッキ
    dk = wall - 9.5
    S.ribbon("pave", k, wall, dk, g + 6.2, g + 6.2)
    S.ribbon("roofwhite", k, wall, dk, g + 5.5, g + 5.5, True)
    S.curb("alu", k, dk, g + 5.4, g + 6.3, -1)
    S.curb("glass", k, dk + .05, g + 6.3, g + 7.4, -1)
    # 帆のような白い膜の大屋根: 建物側が高く、広場側へ下がり、柱と柱の間がたわむ
    T_ = np.linspace(0, 1, 9 if not lod else 4)
    zf = lambda v, t: g + 24.5 - 8.0 * t ** 1.4 + 1.6 * np.sin(np.pi * t) - 1.3 * t * np.abs(np.sin(np.pi * (v - k[0]) / 29.0)) + 1.5 * np.sin((v + 109) / 234 * np.pi)
    top = np.maximum(hi, wall + 1.0)
    for a, b in zip(T_, T_[1:]):
        ya, yb = top + (lo - top) * a, top + (lo - top) * b
        S.ribbon("roofwhite", k, ya, yb, zf(k, a), zf(k, b))
        S.ribbon("wall", k, ya, yb, zf(k, a) - .1, zf(k, b) - .1, True)
    S.curb("white", k, lo, zf(k, 1.0) - .35, zf(k, 1.0) + .05, -1)
    for v in np.arange(k[0] + .3, k[-1], 14.5):            # 傾いた柱と、膜を受ける梁
        a, b, w = np.interp(v, k, top), np.interp(v, k, lo), np.interp(v, k, wall)
        f = (w - 8.0, .55)
        yt = a + (b - a) * f[1]
        m.tube("white", (v, f[0], g - .3), (v, yt, float(zf(v, f[1])) - .2), .28, 8 if not lod else 5, r2=.18)
        p = np.array([(v, a + (b - a) * t, float(zf(v, t)) - .3) for t in T_])
        m.beam("white", p[:-1], p[1:], .22, .4, caps=False)
    v = k[0] + .3 + 14.5 * (np.round((-108.0 - k[0]) / 14.5 - .5) + .5)       # 看板は、柱と柱の間に収める
    for u, n, l, h in ((v, "yaesu", 12.4, 1.364), (v + 29.0, "tokaido", 9.8, 1.372)):
        m.sign("signs3", (u, float(np.interp(u, k, wall)) - .25, g + 9.6), l, h, (1, 0, 0), uv[n])
    return m, F.item()


class Tokyo(Station):
    """新幹線 20〜23 番線。ホームと上屋を下り線に沿って曲げる。"""
    board, leds = "signs3", ("led_tokyo",)

    def uv(self):
        return sign3_uv()

    def roof(self, a, b, left, right, no):
        """幅が変わるホームの上屋: 中央の低い、線路の上まで張り出す屋根と、2 列の柱。"""
        m, lod = self.m, self.lod
        x = np.linspace(a + 2, b, 48 if not lod else 14)
        l, r = self.edge(left, 1)(x) - 1.3, self.edge(right, -1)(x) + 1.3
        c, ze, zc = (l + r) / 2, 6.9, 6.4
        for h, down, mat in ((0, False, "roofwhite"), (-.2, True, "wall")):
            for u, v, zu, zv in ((l, c, ze, zc), (c, r, zc, ze)):
                q = np.stack([np.c_[x[:-1], -v[:-1], np.full(len(x) - 1, zv + h)], np.c_[x[1:], -v[1:], np.full(len(x) - 1, zv + h)], np.c_[x[1:], -u[1:], np.full(len(x) - 1, zu + h)], np.c_[x[:-1], -u[:-1], np.full(len(x) - 1, zu + h)]], 1)
                m.quads(mat, q[:, ::-1] if down else q)
        for u in (l, r):
            m.beam("alu", np.c_[x[:-1], -u[:-1], np.full(len(x) - 1, ze - .22)], np.c_[x[1:], -u[1:], np.full(len(x) - 1, ze - .22)], .12, .62, caps=False)
        f = lambda q, v: float(np.interp(v, x, q))
        for v in np.arange(a + 8, b - 3, 9.0 if not lod else 18.0):
            o = min(3.2, (f(r, v) - f(l, v)) / 2 - 3.6)
            for s in (-1, 1):
                if o > .6:
                    m.box("frame", (v - .19, -f(c, v) - s * o - .19, TOP), (v + .19, -f(c, v) - s * o + .19, zc), "b t")
            if o <= .6:
                m.box("frame", (v - .19, -f(c, v) - .19, TOP), (v + .19, -f(c, v) + .19, zc), "b t")
            if not lod:
                m.beam("frame", (v, -f(l, v) - .3, ze - .45), (v, -f(c, v), zc - .45), .2, .4, caps=False).beam("frame", (v, -f(c, v), zc - .45), (v, -f(r, v) + .3, ze - .45), .2, .4, caps=False)
        if lod:
            return
        uv = self.uv()
        for v in np.arange(a + 5, b - 4, 5.0):
            for t in (.3, .5, .7):
                y = -(f(l, v) * t + f(r, v) * (1 - t))
                m.box("lamp", (v, y - .07, zc - .5), (v + 3.2, y + .07, zc - .4), "t")
        for v in np.arange(a + 30, b - 20, 48.0):          # 番線と出口の案内
            for s, n, e in ((1, no[0], l), (-1, no[1], r)):
                y = -f(e, v) - s * 4.2
                m.box("black", (v - .07, y - 1.05, TOP + 2.75), (v + .07, y + 1.05, TOP + 3.75))
                for d in (-1, 1):
                    m.sign("signs3", (v + d * .08, y, TOP + 3.25), 1.95, .9, (0, d, 0), uv[f"no_{n}"])
                m.tube("frame", (v, y, TOP + 3.75), (v, y, zc - .2), .035, 5)
            y = -f(c, v + 24)
            m.box("black", (v + 23.93, y - 1.75, TOP + 2.75), (v + 24.07, y + 1.75, TOP + 3.3))
            for d in (-1, 1):
                m.sign("signs3", (v + 24 + d * .08, y, TOP + 3.02), 3.4, .476, (0, d, 0), uv["exit_e" if d > 0 else "exit_w"])

    def build(self):
        for p, no in zip(T["platform"]["東京"], ((20, 21), (22, 23))):
            self.platform(*p)
            self.roof(*p, no)
        self.beams()
        m = self.m
        m.box("concrete", (-274, 21.8, -1.3), (-272.2, 14.4, 1.4), "b").box("concrete", (-274, 13.2, -1.3), (-272.2, -4, 1.4), "b")     # 線路の終わりの壁
        self.bend()
        return m, self.F.item()

    def bend(self):
        """下り線の始まり（22 番線の車止め）より南は、線形をまっすぐ延ばす。"""
        from data import LINES
        D = LINES["D"]
        if D.l[0] > self.c - 400:
            k, th = 60.0, D.th[0]
            D.l, D.X, D.Y = np.r_[D.l[0] - k, D.l], np.r_[D.X[0] - k * np.cos(th), D.X], np.r_[D.Y[0] - k * np.sin(th), D.Y]
            D.z, D.th = np.r_[D.z[0], D.z], np.r_[th, D.th]
        super().bend()


def build(key, lod=0):
    return dict(tokyo_west=west, tokyo_maru=maru, tokyo_east=east)[key](lod) if key != "tokyo" else Tokyo(key, lod, SPEC).build()
