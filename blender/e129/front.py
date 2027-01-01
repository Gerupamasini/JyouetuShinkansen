"""前面の部品: 貫通路の枠と貫通扉、行先表示、灯具、ワイパー、手すり、幌（クモハE129）、渡り板、
連結器と電気連結器、スカートと排雪器、屋根の前端のアンテナ・信号炎管・笛。

すべて車両の座標（+X が前）で作る。左右対称の物は y > 0 側を作って鏡像にする。
"""
import math

import numpy as np

import shell as H
import spec as S
from lib.shapes import EYE, box, disc, lathe, tube
from lib.soup import Patch, Soup, inside, offset_loop, resample, round_corners, rrect, unit

SH = H.Shell(True)
FX = np.array([1.0, 0, 0])
XF = 10 - S.FACE_X                                         # 貫通路の枠の前の面


def surf(y, z, out=0.0):
    """前面の (|y|, z) の点と法線。out = 面からの浮き"""
    q = H.face((y, z))
    n = SH.normal(q)
    return SH.at(q) + n * out, n


class Plate:
    """x = 一定の平らな板。座標は (y, z)"""

    def __init__(self, soup, x):
        self.s, self.x = soup, x

    def P(self, yz, x=None):
        yz = np.asarray(yz, float)
        return np.stack([np.full(yz.shape[:-1], self.x if x is None else x), yz[..., 0], yz[..., 1]], -1)

    def fill(self, outer, holes=(), mat="steel", x=None, n=1, uv=None):
        """穴のあいた板"""
        o = np.asarray(outer, float)
        lo, hi = o.min(0), o.max(0)
        pt = Patch([lo[0], hi[0]], [lo[1], hi[1]], .001).line(o, True)
        for h in holes:
            pt.line(np.asarray(h, float), True)
        q, tri = pt.triangulate()
        q = q[tri]
        c = q.mean(1)
        k = inside(o, c)
        for h in holes:
            k &= ~inside(np.asarray(h, float), c)
        self.s.add(self.P(q[k], x), FX * n, None if uv is None else uv(q[k]), mat)

    def wall(self, loop, x0, x1, mat, out=True, closed=True):
        """縁の厚み。out = 外向き"""
        lp = np.asarray(loop, float)
        if closed:
            t = unit(np.roll(lp, -1, 0) - np.roll(lp, 1, 0))
        else:
            t = unit(np.gradient(lp, axis=0))
        n = np.stack([t[:, 1], -t[:, 0]], 1)
        c = lp.mean(0)
        n *= np.sign(np.sum((lp - c) * n)) * (1 if out else -1)
        self.s.quads(self.P(lp, x0), self.P(lp, x1), np.stack([0 * n[:, 0], n[:, 0], n[:, 1]], 1), None, mat, closed)

    def edge(self, loop, x, r, mat, depth=.05, n=3):
        """丸めた縁つきの出っ張り: 前の面の輪郭を返す"""
        prev, px = np.asarray(loop, float), x - r
        self.wall(prev, x - depth, px, mat)
        area = np.sum(prev[:, 0] * np.roll(prev[:, 1], -1) - np.roll(prev[:, 0], -1) * prev[:, 1])
        for i in range(1, n + 1):
            a = math.radians(90 * i / n)
            q, qx = offset_loop(loop, r * (1 - math.cos(a))), x - r + r * math.sin(a)
            t = unit(np.roll(prev, -1, 0) - np.roll(prev, 1, 0))
            am = math.radians(90 * (i - .5) / n)
            nn = np.stack([t[:, 1], -t[:, 0]], 1) * (1 if area > 0 else -1)
            N = np.stack([np.full(len(nn), math.sin(am)), nn[:, 0] * math.cos(am), nn[:, 1] * math.cos(am)], 1)
            self.s.quads(self.P(prev, px), self.P(q, qx), N, None, mat, True)
            prev, px = q, qx
        return prev


def loft(s, A, B, mat, out=True, closed=True):
    """2 本の輪の間の面。法線は輪の中心から外へ（out=False なら内へ）"""
    A, B = np.asarray(A, float), np.asarray(B, float)
    t = unit(np.roll(A, -1, 0) - np.roll(A, 1, 0)) if closed else unit(np.gradient(A, axis=0))
    N = unit(np.cross(t, B - A))
    c = A.mean(0)
    N *= np.sign(np.einsum("ij,ij->i", N, A - c) + 1e-12)[:, None] * (1 if out else -1)
    s.quads(A, B, N, None, mat, closed)


def rail(s, a, b, mat, out=.045, r=.009, n=(1.0, 0, 0)):
    """両端を曲げて留めた手すり"""
    a, b, n = np.asarray(a, float), np.asarray(b, float), unit(n)
    u = unit(b - a)
    tube(s, [a, a + n * out * .7, a + n * out + u * .014, b + n * out - u * .014, b + n * out * .7, b], r, mat, 8)
    for p in (a, b):
        disc(s, p, n, r * 1.9, mat, 10, .004)


# ---- 貫通路 -----------------------------------------------------------------------
def doorway(s, glass, car, lite=False):
    """張り出したステンレスの枠、奥の貫通扉、扉のわきの溝のある柱、行先表示"""
    f, h = S.FDOOR, S.FHOLE
    n = 3 if lite else 6
    pl = Plate(s, XF)
    outer = resample(rrect(-f["half"], f["half"], f["z0"], f["z1"], .030, n), .3, True)
    inner = resample(rrect(-h["half"], h["half"], h["z0"], h["z1"], .012, n), .3, True)
    if lite:
        pl.wall(outer, XF - .14, XF, "steel_lip")
        pl.fill(outer, [inner], "steel_lip")
    else:
        front = pl.edge(outer, XF, .008, "steel_lip", .14)
        pl.fill(front, [offset_loop(inner, -.012)], "steel_lip")
        q = [(offset_loop(inner, -.012), XF), (offset_loop(inner, -.004), XF - .003), (inner, XF - .012)]     # 内側の縁の丸み
        for (a, xa), (b, xb) in zip(q[:-1], q[1:]):
            loft(s, pl.P(a, xa), pl.P(b, xb), "steel_lip", False)
        for z in np.arange(1.25, 3.05, .15):                # 枠のリベット
            for sg in (-1, 1):
                disc(s, (XF, sg * (f["half"] - .030), z), FX, .006, "bolt", 6, .003)
        for y in np.arange(-.36, .37, .12):
            disc(s, (XF, y, f["z1"] - .030), FX, .006, "bolt", 6, .003)
    xd = XF - .105                                         # 扉の面
    pl.wall(inner, xd, XF - .012 if not lite else XF, "steel_lip", False)
    post = .118                                            # 向かって右（車の左）の柱
    w = S.FWIN
    yc = -.028                                             # 扉は助士側へ寄っている
    win = resample(rrect(yc - w["half"], yc + w["half"], w["z0"], w["z1"], .055, n), .3, True)
    dr = Plate(s, xd)
    dr.fill(inner, [win], "door_front")
    g1 = offset_loop(win, .020)
    if lite:
        dr.fill(win, (), "glass_cab")
    else:
        o = offset_loop(win, -.014)                         # 窓の押さえ金
        loft(s, dr.P(o, xd), dr.P(offset_loop(win, -.010), xd + .006), "steel", True)
        dr.fill(offset_loop(win, -.010), [win], "steel", xd + .006)
        dr.wall(win, xd - .010, xd + .006, "gasket", False)
        dr.fill(win, [g1], "gasket", xd - .004)
        dr.wall(g1, xd - .030, xd - .004, "gasket", False)
        Plate(glass, xd - .010).fill(g1, (), "glass_cab")
        y0 = h["half"] - post
        box(s, (xd + .022, .5 * (y0 + h["half"]) + .012, 2.11), EYE, (.024, post / 2 - .016, .925), "steel_lip", .006)       # 戸袋側の柱と溝
        for dy in (.030, .062, .094):
            box(s, (xd + .046, y0 + dy + .006, 2.11), EYE, (.003, .005, .900), "steel_dark")
        box(s, (xd + .004, yc, 1.36), EYE, (.005, .29, .15), "door_front", .004)       # 扉の下の蹴板
        for z in np.arange(1.24, 3.03, .13):                 # 扉の縁のリベット
            for y in (-.345, .235):
                disc(s, (xd, y, z), FX, .0055, "bolt", 6, .003)
        for z in (1.72, 3.00):
            box(s, (xd + .003, yc, z), EYE, (.004, .32, .004), "steel_dark")
        P = np.array([xd, .222, 1.80])                      # 取っ手
        box(s, P + FX * .006, EYE, (.006, .020, .060), "steel", .003)
        tube(s, [P + [0, 0, .01], P + [.044, 0, .012], P + [.050, -.014, .012], P + [.050, -.110, .010]], .0085, "steel", 8)
        disc(s, P + [0, 0, -.075], FX, .011, "steel_dark", 10, .010)
    # 渡り板: 半円の板を立ててある。ちょうつがいと補強
    zb, rr = 1.170, .300
    a = np.radians(np.linspace(0, 180, 7 if lite else 19))
    lp = np.vstack([[(-rr, zb - .02), (rr, zb - .02)], np.stack([rr * np.cos(a), zb + .012 + .285 * np.sin(a) ** .9], 1)])
    ap = Plate(s, XF + .004)
    if lite:
        ap.fill(lp, (), "apron")
    else:
        ap.fill(ap.edge(lp, XF + .006, .004, "apron", .020), (), "apron", XF + .006)
        rim = lp[2:]
        tube(s, ap.P(offset_loop(lp, .012)[2:], XF + .007), .006, "steel", 6)
        del rim
        for y in (-.20, 0, .20):
            box(s, (XF + .012, y, zb + .030), EYE, (.008, .034, .040), "steel", .004)
            tube(s, [(XF + .018, y - .045, zb - .004), (XF + .018, y + .045, zb - .004)], .010, "steel", 8)
            for dz in (.018, .050):
                disc(s, (XF + .020, y, zb + dz), FX, .006, "bolt", 6, .004)
        for y in (-.10, .10):
            tube(s, [(XF + .008, y, zb + .10), (XF + .020, y, zb + .11), (XF + .020, y, zb + .17), (XF + .008, y, zb + .18)], .006, "steel", 6)
    box(s, (XF - .010, 0, f["z0"] + .075), EYE, (.020, .30, .055), "steel_lip", .006)             # 枠の下のふみ段
    if not lite:
        for y in np.linspace(-.25, .25, 7):
            box(s, (XF + .012, y, f["z0"] + .130), EYE, (.006, .030, .003), "steel_dark")


def destination(s, lite=False):
    """枠の上の LED 行先表示"""
    d = S.LED
    x = 10 - float(H.face_d(3.22)) + .008
    n = 3 if lite else 5
    pl = Plate(s, x)
    lp = resample(rrect(-d["half"], d["half"], d["z0"], d["z1"], .030, n), .3, True)
    gw, z0, z1 = d["glass"]
    gl = resample(rrect(-gw, gw, z0, z1, .012, n), .3, True)
    if lite:
        pl.wall(lp, x - .06, x, "black")
        pl.fill(lp, [gl], "black")
    else:
        pl.fill(pl.edge(lp, x, .006, "black", .07), [gl], "black")
        pl.wall(gl, x - .010, x, "gap", False)
    uv = lambda q: np.stack([(q[..., 0] + gw) / (2 * gw), .5 + .5 * (q[..., 1] - z0) / (z1 - z0)], -1)     # 画像の上半分
    pl.fill(gl, (), "dest_front", x - (.010 if not lite else 0), uv=uv)


# ---- 灯具 -------------------------------------------------------------------------
def lamps(s, lead, lite=False):
    """前面窓の内側に付く 2 灯の LED 前照灯と丸い尾灯。y > 0 側"""
    seg = 12 if lite else 24
    (y0, y1), z = S.HEADLIGHT
    P, _n = surf(.5 * (y0 + y1), z)
    back = -.030 if not lite else .004                       # 窓のガラスの奥（軽量版は不透明なので手前）
    c = P + FX * back
    box(s, c + [-.030 if lite else -.066, 0, 0], EYE, (.030, .100, .060), "lamp_case", 0 if lite else .010)
    for y in (y0, y1):
        q = np.array([c[0], y, z])
        if lite:
            disc(s, q, FX, .043, "reflector" if lead else "reflector_off", seg, .003)
            disc(s, q, FX, .029, "lamp" if lead else "lamp_off", seg, .005)
            continue
        lathe(s, q, FX, [(.045, -.036), (.045, .004), (.041, .006), (.039, .002), (.034, -.012), (.022, -.024), (0, -.028)], "reflector" if lead else "reflector_off", seg)
        disc(s, q - FX * .024, FX, .027, "lamp" if lead else "lamp_off", 14, .012, .008)
    y, z = S.TAILLIGHT
    q = surf(y, z)[0] + FX * back
    if lite:
        disc(s, q, FX, .050, "tail_lens" if lead else "tail_lit", seg, .004)
        return
    lathe(s, q - FX * .03, FX, [(.060, 0), (.060, .034), (.052, .036), (.050, .030)], "lamp_case", seg)
    disc(s, q, FX, .050, "tail_lens" if lead else "tail_lit", seg, .002, .006)
    for r in (.018, .034):
        a = np.linspace(0, 2 * np.pi, 19)
        tube(s, np.stack([np.full(19, q[0] + .006), y + r * np.cos(a), z + r * np.sin(a)], 1), .0025, "tail_lens" if lead else "tail_lit", 4, False)


# ---- 前面のこまかい部品 ---------------------------------------------------------------
def fittings(s):
    """ワイパー、足掛け、裾の段のふち。y > 0 側"""
    # ワイパー: 黒い帯の中の軸、2 本の腕、縦のブレード
    q, n = surf(.990, 1.795, .004)
    disc(s, q - n * .01, n, .026, "wiper", 14, .034, .006)
    q2, _ = surf(.940, 1.788, .004)
    disc(s, q2 - n * .01, n, .016, "wiper", 12, .028, .004)
    top = surf(.620, 2.375, .046)[0]
    a, b = q + n * .030, q2 + n * .026
    tube(s, [a, a * .55 + top * .45 + FX * .012, top + [0, .012, 0]], [.0105, .009, .006], "wiper", 8)
    tube(s, [b, b * .55 + top * .45 + FX * .008, top + [0, -.014, .012]], [.006, .006, .005], "wiper", 6)
    box(s, top + [.002, 0, 0], EYE, (.010, .024, .030), "wiper", .004)
    zz = np.linspace(2.105, 2.645, 9)
    B = np.array([surf(.612, z, .010)[0] for z in zz])
    s.quads(B + [0, -.004, 0], B + [0, .004, 0], np.repeat([[1.0, 0, 0]], 9, 0), None, "gasket")
    tube(s, B + [.008, 0, 0], .006, "gasket", 6)
    tube(s, B[1:-1] + [.018, 0, 0], .005, "wiper", 6)
    # 窓の下の黒い面の、横に細い板（ワイパーの軸の内側と外側）
    for y0, y1, z0, z1 in ((.555, .880, 1.792, 1.782), (1.085, 1.285, 1.800, 1.822)):
        yy = np.linspace(y0, y1, 5)
        lo = np.array([surf(y, z0 + (z1 - z0) * i / 4 - .010, .001)[0] for i, y in enumerate(yy)])
        hi = np.array([surf(y, z0 + (z1 - z0) * i / 4 + .012, .001)[0] for i, y in enumerate(yy)])
        d = FX * .014
        s.quads(lo + d, hi + d, np.repeat(FX[None], 5, 0), None, "sash")
        s.quads(hi, hi + d, np.repeat([[0, 0, 1.0]], 5, 0), None, "sash")
        s.quads(lo, lo + d, np.repeat([[0, 0, -1.0]], 5, 0), None, "sash")
        for i, sg in ((0, -1), (-1, 1)):
            s.polygon(np.array([lo[i], lo[i] + d, hi[i] + d, hi[i]]), [0, sg, 0], None, "sash")
    # 裾の段の上に出る細い水切り
    lo = np.array([surf(y, 1.022 - .008 * (y - .53) / .72, .004)[0] for y in np.linspace(.545, 1.235, 9)])
    tube(s, lo, .006, "white", 6)
    # 前面の裾を車体の内側へ折り込む
    y = np.linspace(.476, S.U1, 12)
    e = np.array([SH.base(H.face((min(a_, 1.31), S.Z_BOT + .02))[0], 0) for a_ in y])
    s.quads(e, e - [.09, 0, 0], np.repeat([[0, 0, -1.0]], 12, 0), None, "gap")


def gangway_hood(s, lite=False):
    """灰色の貫通幌（クモハE129 だけ）: 折りたたんだ布の枠と、先端のゴムの付いた金属の枠、上の吊り金具"""
    w, z0, z1 = .432, 1.095, 3.140
    x1 = 10 - .022                                          # 先端
    pl = Plate(s, XF)
    n = 3 if lite else 6
    base = lambda o, r: resample(rrect(-w - o, w + o, z0 - o, z1 + o, r, n), .5, True)
    folds = 2 if lite else 5
    dx = (x1 - .040 - XF) / folds
    for i in range(folds):                                    # 布のひだ
        x = XF + dx * i
        a, b, ia = base(-.006, .10), base(.016, .11), base(-.060, .06)
        prof = ((a, x), (b, x + dx * .35), (b, x + dx * .65), (a, x + dx))
        for (u, xa), (v, xb) in zip(prof[:-1], prof[1:]):
            loft(s, pl.P(u, xa), pl.P(v, xb), "hood")
        loft(s, pl.P(ia, x), pl.P(ia, x + dx), "hood", False)
    o, i = base(.012, .11), base(-.062, .06)
    q = Plate(s, x1)
    q.fill(q.edge(o, x1, .014, "hood_frame", .040, 1 if lite else 4), [i], "hood_frame")
    q.wall(i, x1 - .040, x1, "hood_frame", False)
    if lite:
        return
    g0, g1 = base(-.026, .08), base(-.044, .07)            # 当たり面のゴム
    q.fill(g0, [g1], "gasket", x1 + .004)
    q.wall(g0, x1 - .002, x1 + .004, "gasket")
    q.wall(g1, x1 - .002, x1 + .004, "gasket", False)
    for z in (1.40, 1.95, 2.50, 2.95):                        # 内側の留め金
        for sg in (-1, 1):
            box(s, (x1 - .030, sg * (w - .075), z), EYE, (.016, .014, .032), "steel", .004)
            tube(s, [(x1 - .030, sg * (w - .092), z - .030), (x1 - .010, sg * (w - .098), z), (x1 - .030, sg * (w - .092), z + .030)], .006, "steel", 6)
    for sg in (-1, 1):                                        # 上の吊り金具と座金
        y = sg * .204
        box(s, (x1 - .030, y, z1 + .030), EYE, (.012, .034, .045), "hood_frame", .006)
        disc(s, (x1 - .018, y, z1 + .057), FX, .030, "steel", 18, .006)
        disc(s, (x1 - .012, y, z1 + .057), FX, .012, "bolt", 6, .008)
        tube(s, [(x1 - .030, y, z1 + .062), (XF + .02, y, z1 + .050)], .008, "hood_frame", 6)
        for z in (1.25, 1.75, 2.25, 2.75):                    # 枠の外側の留め金
            box(s, (x1 - .026, sg * (w + .018), z), EYE, (.014, .010, .030), "hood_frame", .003)


# ---- 連結器のまわり -------------------------------------------------------------------
def coupler(s, reach=0.0, electric=True, lite=False):
    """密着連結器と、その下の電気連結器の箱。面は x = 10 - reach"""
    x, z = 10 - reach, .860
    m = "coupler"
    o = rrect(-.188, .188, z - .175, z + .160, .030, 3)
    pl = Plate(s, x)
    f = pl.edge(o, x, .008, m, .08) if not lite else o
    if lite:
        pl.wall(o, x - .08, x, m)
    hole = rrect(-.120, .040, z - .080, z + .080, .014, 3)
    pl.fill(f, [hole], "coupler_face")
    loft(s, pl.P(hole, x), pl.P(offset_loop(hole, .022), x - .14), m, False)
    s.polygon(pl.P(offset_loop(hole, .022), x - .14), FX, None, "gap")
    c0, c1 = rrect(.010, .150, z - .070, z + .070, .012, 3), rrect(.045, .118, z - .038, z + .038, .010, 3)
    loft(s, pl.P(c0, x - .001), pl.P(c1, x + .115), m)         # 突き出た頭
    s.polygon(pl.P(c1, x + .115), FX, None, "coupler_face")
    if not lite:
        for zz in (z + .122, z - .142):                       # 上下の空気管の口
            lathe(s, (x, 0, zz), FX, [(.030, 0), (.030, .008), (.017, .008), (.015, -.004)], "brass", 16)
            disc(s, (x - .003, 0, zz), FX, .016, "gap", 12)
        for y, zz in ((-.150, .115), (.150, .115), (-.150, -.140), (.150, -.140)):
            disc(s, (x, y, z + zz), FX, .015, "steel_dark", 6, .010)
        tube(s, [(x - .10, -.20, z + .12), (x - .06, -.26, z + .10), (x - .05, -.27, z - .02)], .010, "steel", 6)     # 解放てこ
    lathe(s, (x - .08, 0, z), -FX, [(.130, 0), (.120, .05), (.088, .10), (.082, .62)], m, 12 if lite else 20)
    box(s, (x - .74, 0, z), EYE, (.10, .24, .16), "under", 0 if lite else .01)
    box(s, (x - .46, 0, z - .130), EYE, (.045, .30, .022), "under", 0 if lite else .006)
    for y in (-.27, .27):
        box(s, (x - .46, y, z + .02), EYE, (.035, .016, .155), "under", 0 if lite else .004)
    if not electric:
        return
    # 電気連結器: 横長の箱に、上へ開くふた。左右の案内の穴
    zc, xe = .535, x - .035
    box(s, (xe - .16, 0, zc), EYE, (.16, .250, .130), "coupler_box", 0 if lite else .012)
    lathe(s, (xe - .012, -.165, zc - .012), [0, 1, 0], [(0, 0), (.078, 0), (.084, .006), (.084, .324), (.078, .330), (0, .330)], "coupler_box", 10 if lite else 28)
    if lite:
        return
    for sg in (-1, 1):
        lathe(s, (xe - .02, sg * .215, zc - .095), FX, [(.030, 0), (.030, .070), (.020, .074), (.018, .040), (0, .040)], "steel_dark", 14)
        box(s, (xe + .010, sg * .120, zc + .130), EYE, (.022, .050, .012), "steel_dark", .003)
        box(s, (xe - .06, sg * .272, zc + .03), EYE, (.055, .020, .055), "under", .005)
        lathe(s, (xe - .10, sg * .05, zc + .128), [0, 0, 1], [(.028, 0), (.028, .024), (.018, .030), (.018, .052), (0, .052)], "coupler_face", 14)
        disc(s, (xe - .012, sg * .208, zc - .012), [1, 0, 0], .016, "steel", 10, .018)
        for z in (-.105, .105):
            disc(s, (xe, sg * .232, zc + z), FX, .010, "bolt", 6, .007)
    for y in (-.13, .02, .16):                                 # 後ろへ延びる電線の束
        tube(s, [(xe - .30, y, zc + .02), (xe - .42, y * 1.2, zc - .06), (xe - .62, y * 1.5, zc + .08), (xe - .78, y * 1.7, .92)], .022, "hose", 8)


def around(s, lite=False):
    """連結器のわき: 受けの金具、空気管のコック、線の束。y > 0 側"""
    x = 10 - .36
    box(s, (x - .14, .28, 1.03), EYE, (.03, .29, .10), "gap")
    box(s, (x, .53, .82), EYE, (.055, .050, .125), "under", 0 if lite else .010)
    if lite:
        return
    box(s, (x + .058, .53, .85), EYE, (.008, .035, .060), "steel_dark", .003)
    lathe(s, (x + .05, .53, .745), FX, [(.026, 0), (.026, .050), (.018, .054), (0, .054)], "cock", 12)
    tube(s, [(x + .06, .40, .93), (x + .10, .40, .86), (x + .06, .41, .74), (x - .06, .42, .66), (x - .25, .40, .70)], .018, "hose", 8)
    tube(s, [(x + .02, .62, .95), (x + .05, .62, .86), (x + .02, .60, .76), (x - .20, .58, .72)], .013, "conduit", 6)


def skirt(s, lite=False):
    """スカート: 連結器の両わきの板（すそが内側へ張り出す）と、折れ目から下のくぼんだ排雪器。y > 0 側"""
    m = "skirt_front"
    a = np.linspace(0, np.pi / 2, 4 if lite else 9)
    corner = np.stack([10 - .52 + .20 * np.cos(a), 1.215 + .205 * np.sin(a)], 1)              # 隅の丸み (x, y)
    path = np.vstack([[(10 - .300, .530), (10 - .302, .640), (10 - .304, .700), (10 - .310, .95)], corner, [(10 - .76, 1.425)]])
    t = np.gradient(path, axis=0)
    n2 = unit(np.stack([t[:, 1], -t[:, 0]], 1))
    N = np.stack([n2[:, 0], n2[:, 1], 0 * n2[:, 0]], 1)
    fold = .405 + .012 * np.clip((path[:, 1] - .53) / .9, 0, 1)
    top = np.where(path[:, 1] < .69, .560, .955)
    P = lambda k, z, q=0.0: np.stack([path[k, 0], path[k, 1], np.broadcast_to(z, len(path))[k]], 1) - N[k] * q
    foot, main = np.arange(0, 3), np.arange(2, len(path))
    for k, z in ((foot, np.full(len(path), .560)), (main, top * 0 + .955)):
        for q, sg in ((0, 1), (.010, -1)):
            s.quads(P(k, fold, q), P(k, z, q), N[k] * sg, None, m)
        s.quads(P(k, z), P(k, z, .010), np.repeat([[0, 0, 1.0]], len(k), 0), None, m)
    for i, z0, z1 in ((0, .405, .560), (2, .560, .955)):         # 中央の側の縁の折り返し
        e = np.array([(path[i, 0], path[i, 1], z) for z in (z0, z1)])
        s.quads(e, e - [.07, 0, 0], np.repeat([[0, -1.0, 0]], 2, 0), None, m)
    if not lite:
        for y, z in ((.78, .915), (1.12, .915)):
            disc(s, (10 - .304, y, z), FX, .010, "bolt", 6, .005)
    # 排雪器: 折れ目から下がいったん引っ込み、すそで前へ張り出す。中央はとがり、外の角から斜めに立ち上がる
    prof = [(0.0, 0.0), (.16, -.022), (.36, -.012), (.58, .035), (.80, .090), (1.0, .125)]        # (下への割合, 前への出)
    n = 5 if lite else 11
    yy = np.linspace(0, 1, n)
    nose = .055 * np.clip(1 - yy / .50, 0, 1)
    up = np.stack([10 - .300 + nose - .02 * yy ** 3, yy * 1.215, .385 + .020 * np.clip(yy / .45 - .5, 0, 1)], 1)
    lo = np.stack([10 - .300 + nose - .05 * yy ** 2, yy * 1.070, 0 * yy + .118], 1)
    rows = np.array([up + (lo - up) * q + [f, 0, 0] for q, f in prof])

    def sheet(g, out):
        nn = unit(np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)))
        nn *= np.where(nn @ np.asarray(out, float) < 0, -1, 1)[..., None]
        i, j = [q.ravel() for q in np.mgrid[0:g.shape[0] - 1, 0:g.shape[1] - 1]]
        back = unit(np.asarray(out, float))                      # 裏の面は水平にずらす（上の縁の高さがそろう）
        s.quads(g[0], g[0] - back * .012, np.repeat([[0, 0, 1.0]], g.shape[1], 0), None, "plow")
        for q, sg in ((0, 1), (.012, -1)):
            for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
                s.add(np.stack([(g - back * q)[i + a_, j + b_] for a_, b_ in tri], 1), np.stack([nn[i + a_, j + b_] * sg for a_, b_ in tri], 1), None, "plow")
    sheet(rows, [1, 0, 0])
    # 外の角の稜線から、側板の折れ目に沿って後ろへ回る面。下の縁は後ろほど上がる
    e = P(np.arange(4, len(path)), fold)
    t = np.linspace(0, 1, len(e))[:, None]
    foot = rows[-1, -1] + (np.array([10 - .78, 1.395, .345]) - rows[-1, -1]) * t
    side = np.array([e + (foot - e) * q + (rows[i, -1] - (e[0] + (foot[0] - e[0]) * q)) * (1 - t) ** 2 for i, (q, _f) in enumerate(prof)])
    sheet(side, [.5, 1, 0])
    s.quads(rows[-1], rows[-1] - [.05, 0, 0], np.repeat([[0, 0, -1.0]], n, 0), None, "plow")
    if lite:
        return
    kk = np.array([[np.interp(.56, r[:, 1], r[:, i]) for i in range(3)] for r in rows])                 # 板のつなぎ目
    tube(s, kk + [.001, 0, 0], .0035, "gap", 4, False)
    for y in (.42, .98):                                         # 後ろの支え
        box(s, (10 - .56, y, .47), EYE, (.03, .02, .30), "under", .004)
        tube(s, [(10 - .54, y, .30), (10 - .95, y, .80)], .022, "under", 6)
    box(s, (10 - .54, .69, .74), EYE, (.05, .69, .035), "under", .006)


def steps(s):
    """乗務員扉の下のはしご。y > 0 側"""
    x0, x1, y = 10 - 1.30, 10 - .93, 1.335
    for x in (x0, x1):
        box(s, (x, y, .74), EYE, (.010, .018, .30), "steel_dark", .003)
    for z in (.47, .72, .95):
        box(s, (.5 * (x0 + x1), y - .015, z), EYE, ((x1 - x0) / 2, .050, .008), "steel_dark", .002)
        for x in np.linspace(x0 + .04, x1 - .04, 5):
            box(s, (x, y - .015, z + .010), EYE, (.004, .042, .003), "steel")


def roof_front(s, car, lite=False):
    """屋根の前端: 無線アンテナ（円すい台）、笛のおおい、信号炎管、ふちの金具"""
    R = lambda y: S.Z_TOP - S.R_ROOF + math.sqrt(S.R_ROOF ** 2 - y * y)
    seg = 12 if lite else 24
    x, y = 10 - 1.15, -.53
    z = R(y)
    box(s, (x, y, z + .010), EYE, (.17, .15, .016), "roof_metal", 0 if lite else .005)
    lathe(s, (x, y, z + .022), [0, 0, 1], [(.105, 0), (.105, .014), (.082, .030), (.064, .27), (.056, .295), (.030, .306), (0, .308)], "antenna", seg)
    x, y = 10 - 1.10, .07                                     # 笛のおおい: 前が開いた半円の筒
    z = R(y)
    a = np.linspace(0, np.pi, 7 if lite else 15)
    ring = lambda r, xx: np.stack([np.full(len(a), xx), y + r * np.cos(a), z + .012 + r * np.sin(a)], 1)
    N = np.stack([0 * a, np.cos(a), np.sin(a)], 1)
    s.quads(ring(.095, x - .25), ring(.095, x + .22), N, None, "roof_box")
    s.quads(ring(.086, x - .24), ring(.086, x + .22), -N, None, "gap")
    s.quads(ring(.086, x + .22), ring(.095, x + .22), np.repeat([[1.0, 0, 0]], len(a), 0), None, "roof_box")
    s.polygon(ring(.095, x - .25), [-1, 0, 0], None, "roof_box")
    s.polygon(ring(.085, x - .10), [1, 0, 0], None, "gap")
    if not lite:
        box(s, (x, y, z + .004), EYE, (.27, .125, .008), "roof_metal", .003)
        lathe(s, (x - .02, y, z + .050), FX, [(.018, 0), (.020, .10), (.036, .20), (.034, .20), (.016, .10), (0, .09)], "brass", 16)
        for dx in (-.21, .18):
            for sg in (-1, 1):
                disc(s, (x + dx, y + sg * .110, z + .010), [0, 0, 1], .009, "bolt", 6, .006)
    x, y = 10 - 1.12, .52                                     # 信号炎管: 台と筒
    z = R(y)
    box(s, (x, y, z + .030), EYE, (.075, .075, .045), "roof_metal", 0 if lite else .010)
    lathe(s, (x, y, z + .072), [0, 0, 1], [(.050, 0), (.050, .015), (.036, .025), (.036, .16), (.040, .165), (.040, .185), (.020, .20), (0, .20)], "roof_box", seg)
    if lite:
        return
    for yy in (-.92, .92):                                     # 前の縁の吊り金具
        z = R(yy)
        tube(s, [(10 - .78, yy, z - .004), (10 - .78, yy, z + .040), (10 - .90, yy, z + .040), (10 - .90, yy, z - .004)], .009, "roof_box", 6)


def build(car, lite=False):
    """前面の部品 (不透明の Soup, ガラスの Soup)。クモハE129 が前を走る姿で、クモハE128 は尾灯がつく"""
    s, g = Soup(), Soup()
    doorway(s, g, car, lite)
    destination(s, lite)
    h = Soup()
    lamps(h, car == "Mc", lite)
    if not lite:
        fittings(h)
        steps(h)
    around(h, lite)
    skirt(h, lite)
    s.merge(h).merge(h.mirrored())
    if car == "Mc":
        gangway_hood(s, lite)
    coupler(s, 0.0, True, lite)
    roof_front(s, car, lite)
    return s, g
