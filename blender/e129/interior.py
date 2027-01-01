"""客室と運転台。扉 1・2 の間がロングシート、扉 2・3 の間がボックス席 2 組と 2 人がけ、車端は優先席・便所。

座席の数は公表値（54・60・60・46 席）と合い、ボックスの間隔は窓割りから 1,610 mm。形と色は車内写真から。
座席・つり手は同じ形を 1 つだけ作り、furnish() が並べる（メッシュの共有）。座標は左側（y > 0）で作り、右側は鏡にする。
"""
import math

import numpy as np

import shell as H
import spec as S
import textures as T
from lib import parts
from lib.shapes import EYE, box, disc, lathe, pad, tube
from lib.soup import Patch, Soup, inside, offset_loop, resample, round_corners, rrect, unit

DEEP = .110                                                # 内張りの深さ（外板から）
YW = S.HALF - DEEP
ZF = S.Z_FLOOR
ZH = 2.985                                                 # 側の内張りの上端（扉の上端と同じ）
D_CAB, D_END = 2.020, 19.62                                # 乗務員室の仕切り、車端の仕切り
D_F = 20 - D_END                                           # 中間車の前の仕切り
MID = (S.DOORS[1] + S.DOORS[2]) / 2                        # 背中合わせの座席の中心
PITCH = 1.610
SLEEVE = .790                                              # 扉の中心から、そで仕切りまで
Y_BOX = .435                                               # ボックス席の通路側の端
CEIL = [(YW, ZH), (YW - .020, 3.060), (YW - .075, 3.150), (1.180, 3.225), (1.050, 3.275), (.880, 3.312), (.735, 3.330)]        # 天井の断面（灯具まで）
YL, ZL = .640, 3.330                                       # 灯具の中心
RAIL_Y, RAIL_Z = .800, 2.970                               # つり手の棒
yw = lambda z: np.minimum(YW, H.half(z) - DEEP)             # 高さ z での内張りの面


# ---- 下請け ------------------------------------------------------------------------
def cut(outer, holes, gap=.001):
    """輪郭 outer から穴を抜いた三角形 (n, 3, 2)"""
    o = np.asarray(outer, float)
    pt = Patch([o[:, 0].min(), o[:, 0].max()], [o[:, 1].min(), o[:, 1].max()], gap).line(o, True)
    for h in holes:
        pt.line(np.asarray(h, float), True)
    q, tri = pt.triangulate()
    q = q[tri]
    c = q.mean(1)
    k = inside(o, c)
    for h in holes:
        k &= ~inside(np.asarray(h, float), c)
    return q[k]


def flat(s, x, n, outer, holes, mat):
    """x = 一定の壁。outer, holes = (y, z) の輪郭"""
    q = cut(outer, holes)
    s.add(np.stack([np.full(q.shape[:2], x), q[..., 0], q[..., 1]], -1), [n, 0, 0], None, mat)


def ring(s, lp, x0, x1, mat="gasket"):
    """x = 一定の壁にあいた穴の、内側の面"""
    lp = np.asarray(lp, float)
    t = unit(np.roll(lp, -1, 0) - np.roll(lp, 1, 0))
    n = np.stack([0 * t[:, 0], -t[:, 1], t[:, 0]], 1)
    n *= np.sign(np.einsum("ij,ij->i", n[:, 1:], lp.mean(0) - lp))[:, None]
    f = lambda x: np.stack([np.full(len(lp), x), lp[:, 0], lp[:, 1]], 1)
    s.quads(f(x0), f(x1), n, None, mat, True)


def trim(s, x, n, lp, w, mat="gasket", t=.004):
    """窓のふちどり（x = 一定の壁）"""
    flat(s, x + n * t, n, offset_loop(lp, -w), [lp], mat)
    o = offset_loop(lp, -w)
    c = unit(np.stack([0 * o[:, 0], *(o - o.mean(0)).T], 1))
    f = lambda q: np.stack([np.full(len(o), q), o[:, 0], o[:, 1]], 1)
    s.quads(f(x), f(x + n * t), c, None, mat, True)


def picture(s, c, u, v, name, mat="sign", uv=None):
    """案内の画像を貼った四角。c = 中心、u, v = 右向き・上向きの半分の長さ"""
    c, u, v = (np.asarray(q, float) for q in (c, u, v))
    u0, v0, u1, v1 = (uv or T.sign_uv(name)[:4])
    if getattr(s, "flip", False):                              # あとで鏡にする側では、文字が裏返らないように
        u0, u1 = u1, u0
    s.polygon(np.array([c - u - v, c + u - v, c + u + v, c - u + v]), np.cross(u, v), np.array([(u0, v0), (u1, v0), (u1, v1), (u0, v1)]), mat)


def ad(k, low=True):
    """広告の画像の中の 1 枚"""
    return (.25 * (k % 4), 0 if low else .5, .25 * (k % 4) + .25, .5 if low else 1.0)


def slab(s, prof, x0, x1, mat, edge=None, e=.012):
    """(y, z) の輪郭を x0〜x1 の厚みにした、縁の丸い板。edge = 縁の材質"""
    a = np.asarray(prof, float)
    i = offset_loop(a, e)
    o = unit(np.stack([0 * a[:, 0], *(a - offset_loop(a, .01)).T], 1))
    P = lambda q, x: np.stack([np.full(len(q), x), q[:, 0], q[:, 1]], 1)
    s.quads(P(a, x0 + e), P(a, x1 - e), o, None, edge or mat, True)
    for x, xe, sg in ((x0, x0 + e, -1), (x1, x1 - e, 1)):
        n = np.array([sg, 0, 0.0])
        A, B = P(a, xe), P(i, x)
        s.quads(A, B, unit(o + n), None, mat, True)
        s.polygon(B, n, None, mat)


def section(lo=ZF):
    """室内の断面の輪郭（左右とも）"""
    z = np.linspace(lo, S.Z_TUCK, 6)
    h = np.vstack([np.stack([yw(z), z], 1), CEIL])
    return np.vstack([h, (h * [-1, 1])[::-1]])


# ---- 側の内張りと扉 --------------------------------------------------------------------
def on_wall(q, d=0.0):
    """(d, z) の点を内張りの面へ。d = 面からの出っ張り"""
    q = np.asarray(q, float)
    return np.stack([10 - q[..., 0], yw(q[..., 1]) - d, q[..., 1]], -1)


def side_wall(s, w, d0, d1):
    """側の内張りと、客用扉の内側"""
    pt = Patch([d0, d1], np.r_[np.linspace(ZF, S.Z_TUCK, 6), ZH], .003)
    holes = []
    for a, b, _bar in w["win"]:
        if a > d0 and b < d1:
            holes.append(offset_loop(rrect(a, b, *S.Z_WIN, S.R_WIN, 8), .016))
    h, _z0, z1 = S.DOOR
    e = h + .012
    for d in S.DOORS:
        holes.append(np.array([(d - e, ZF - .01), (d + e, ZF - .01), (d + e, ZH + .01), (d - e, ZH + .01)]))
    for q in holes:
        pt.line(np.clip(q, [d0, ZF], [d1, ZH]), True)
    uv, tri = pt.triangulate()
    q = uv[tri]
    c = q.mean(1)
    k = np.ones(len(c), bool)
    for lp in holes:
        k &= ~inside(lp, c)
    s.add(on_wall(q[k]), [0, -1, 0], None, "wall")
    for lp in holes[:-3]:                                    # 窓のふち
        a, b = offset_loop(lp, -.045), offset_loop(lp, -.038)
        s.quads(on_wall(a), on_wall(b, .007), np.stack([-(b - a)[:, 0] * 0, -np.ones(len(a)), 0 * a[:, 0]], 1), None, "panel", True)
        s.add(on_wall(cut(b, [lp]), .007), [0, -1, 0], None, "panel")
    x = lambda d: 10 - d
    for d in S.DOORS:                                        # 扉の内側: 白い板、角の丸い窓、黄色い縦の帯、足もとのステンレス
        a, b, w0, w1, r = S.DOOR_WIN
        zz = np.linspace(ZF, z1, 9)
        for sg in (-1, 1):
            o = np.array([(d + sg * .010, ZF), (d + sg * e, ZF), (d + sg * e, ZH), (d + sg * .010, ZH)])
            p0, p1 = sorted((d + sg * a, d + sg * b))
            win = offset_loop(rrect(p0, p1, w0, w1, r, 7), .015)
            rows = [q_ for q_ in zz[1:-1]]
            f = Patch([o[:, 0].min(), o[:, 0].max()], np.r_[ZF, rows, ZH], .002).line(win, True)
            uv, tri = f.triangulate()
            q = uv[tri]
            q = q[~inside(win, q.mean(1))]
            P = lambda v, dd=0.0: np.stack([10 - v[..., 0], np.minimum(S.HALF, H.half(v[..., 1])) - .085 - dd, v[..., 1]], -1)
            s.add(P(q), [0, -1, 0], None, "door_in")
            o1 = offset_loop(win, -.026)
            s.add(P(cut(o1, [win]), .004), [0, -1, 0], None, "gasket")
            s.quads(P(o1), P(o1, .004), unit(np.stack([-(o1 - o1.mean(0))[:, 0], 0 * o1[:, 0], (o1 - o1.mean(0))[:, 1]], 1)), None, "gasket", True)
            for u0, u1, m, dd in ((0, .034, "gasket", .008), (.042, .084, "door_yellow", .0015)):
                A = np.array([[(d + sg * u, z) for z in zz] for u in (u0, u1)])
                s.quads(P(A[0], dd), P(A[1], dd), np.repeat([[0, -1.0, 0]], len(zz), 0), None, m)
            A = np.array([[(d + sg * u, z) for z in (ZF, ZF + .150)] for u in (.036, e)])
            s.quads(P(A[0], .003), P(A[1], .003), np.repeat([[0, -1.0, 0]], 2, 0), None, "steel")
            yb = float(H.half(2.0)) - .087
            u = .055 * sg
            box(s, (x(d + sg * .118), yb - .002, 2.03), EYE, (.006, .003, .045), "steel", .002)      # 引き手
            picture(s, (x(d + sg * .345), yb + .018, 2.020), (.088, 0, 0), (0, 0, .034), "sticker")
            s.polygon(np.array([(x(d + sg * .345) + a, yb + .0185, 2.020 + b) for a, b in ((-.088, -.034), (.088, -.034), (.088, .034), (-.088, .034))]), [0, 1, 0], None, "panel")       # 札の裏（外から見える）
            xx = x(d + sg * e)                                # 戸袋の柱: 内張りから扉の面までの縁（ステンレス）
            A = np.stack([np.full(9, xx), yw(zz) - .004, zz], 1)
            B = np.stack([np.full(9, xx), np.minimum(S.HALF, H.half(zz)) - .080, zz], 1)
            s.quads(A, B, np.repeat([[sg, 0, 0.0]], 9, 0), None, "steel")
            C = np.stack([np.full(9, x(d + sg * (e + .050))), yw(zz) - .004, zz], 1)
            s.quads(A, C, np.repeat([[0, -1.0, 0]], 9, 0), None, "steel")
        box(s, (x(d), YW + .012, ZH - .004), EYE, (e, .016, .004), "steel", .002)
        sg = 1 if d != S.DOORS[2] else -1                     # 押しボタン（開・閉）
        c = np.array([x(d + sg * .735), YW - .014, 2.180])
        box(s, c, EYE, (.040, .012, .120), "device", .004)
        picture(s, c - [0, .0125, 0], (.034, 0, 0), (0, 0, .104), "button")


def header(s, d, k):
    """扉の上の点検ぶた: 前へ傾いた白い箱に、文字の表示器か広告、その下に銀の枠の広告"""
    x0, x1 = 10 - d - 1.02, 10 - d + 1.02
    a, b, c = np.array([YW - .060, ZH + .002]), np.array([YW - .070, ZH + .020]), np.array([1.035, 3.262])
    L = [np.array([YW, ZH]), a, b, c, np.array([1.020, 3.288])]
    P = lambda x: np.array([(x, *q) for q in L])
    t = np.diff(np.array(L), axis=0)
    for i in range(4):
        n = unit([0, t[i][1], -t[i][0]])
        n = n if n @ [0, -1, -1] > 0 else -n
        s.quads(P(x0)[i:i + 2], P(x1)[i:i + 2], np.repeat(n[None], 2, 0), None, "panel")
    for x, sg in ((x0, -1), (x1, 1)):                          # 両端は天井の曲面までふさぐ
        q = np.vstack([L, np.array(CEIL)[::-1][2:]])
        s.polygon(np.stack([np.full(len(q), x), q[:, 0], q[:, 1]], 1), [sg, 0, 0], None, "panel")
    v = np.array([0, *(c - b)])
    n = unit([0, v[2], -v[1]])
    n = n if n[1] < 0 else -n
    v = unit(v)
    at = lambda u, h, o=.0015: np.array([10 - d + u, *b]) + v * h + n * o
    R = np.array([-1.0, 0, 0]) if np.cross([-1.0, 0, 0], v) @ n > 0 else np.array([1.0, 0, 0])
    A = np.array([R, v, n])
    box(s, at(0, .088, .004), A, (.42, .062, .004), "steel", .002)                          # 広告の枠
    box(s, at(0, .088, .0082), A, (.405, .049, .0005), "wall")
    if k % 2:
        box(s, at(0, .255, .002), A, (.275, .052, .003), "gasket", .001)
        picture(s, at(0, .255, .0055), R * .262, v * .041, "led", "led_in")
    else:
        for u in (-.115, .115):
            box(s, at(u, .250, .002), A, (.098, .070, .002), "steel", .001)
            picture(s, at(u, .250, .0045), R * .092, v * .064, None, "poster", ad(k + (u > 0), False))
    for u in (-.62, .62):                                     # 開け閉めする小さな戸と注意書き
        for p, q in (((-.155, -.105), (.155, -.105)), ((.155, -.105), (.155, .105)), ((.155, .105), (-.155, .105)), ((-.155, .105), (-.155, -.105))):
            tube(s, [at(u + p[0], .170 + p[1], 0), at(u + q[0], .170 + q[1], 0)], .0022, "gap", 4, False)
    picture(s, at(R[0] * .62, .185, .003), R * .098, v * .046, "ext")
    for u in (-.80, -.35, .35, .80):
        box(s, at(u, .335, .002), A, (.035, .006, .004), "steel", .002)


# ---- 天井 ---------------------------------------------------------------------------
def ceiling(s, d0, d1):
    """なめらかな天井、2 列の LED 灯、中央の板、冷房の吹き出し口"""
    x0, x1 = 10 - d1, 10 - d0
    c = np.array(CEIL)
    t = unit(np.gradient(c, axis=0))
    n = np.stack([0 * t[:, 0], -np.abs(t[:, 1]), -np.abs(t[:, 0])], 1)
    P = lambda x: np.stack([np.full(len(c), x), c[:, 0], c[:, 1]], 1)
    s.quads(P(x0), P(x1), n, None, "ceiling")
    zc, zu = 3.322, 3.372                                      # 中央の板、灯具のくぼみの奥
    q = np.array([(.735, 3.330), (.728, zu), (.552, zu), (.545, zc), (.215, zc), (0, zc)])
    m = ("ceiling_mid", "ceiling_mid", "ceiling_mid", "ceiling", "ceiling")
    nn = ([0, -1, 0], [0, 0, -1], [0, 1, 0], [0, 0, -1], [0, 0, -1])
    for i in range(5):
        A = np.array([(x0, *p) for p in q[i:i + 2]])
        s.quads(A, A + [x1 - x0, 0, 0], np.repeat([np.array(nn[i], float)], 2, 0), None, m[i])
    for y in (.215, .535):                                    # 板の継ぎ目
        box(s, (.5 * (x0 + x1), y, zc - .0005), EYE, ((x1 - x0) / 2, .0025, .001), "gap")
    for d in np.arange(np.ceil(d0 / 1.2) * 1.2, d1 - .2, 1.2):
        box(s, (10 - d, .270, zc - .0005), EYE, (.002, .270, .001), "gap")
    n = int((d1 - d0 - .3) // 1.235)                           # 灯
    for i in range(n):
        xc = 10 - (d0 + d1) / 2 + (i - (n - 1) / 2) * 1.235
        box(s, (xc, YL, 3.352), EYE, (.612, .034, .014), "panel", .004)
        tube(s, [(xc - .590, YL, 3.322), (xc + .590, YL, 3.322)], .0155, "light", 10)
        for e in (-1, 1):
            box(s, (xc + e * .600, YL, 3.328), EYE, (.012, .021, .022), "panel", .004)
    for d in S.DOORS:                                         # 吹き出し口（扉の前後の、穴のあいた黒っぽい板）
        for y, hw in ((.905, .110), (.375, .115)):
            z = float(np.interp(y, c[::-1, 0], c[::-1, 1])) if y > .7 else zc
            tl = math.atan2(.041, .17) if y > .7 else 0
            ax = np.array([[1, 0, 0], [0, math.cos(tl), -math.sin(tl)], [0, math.sin(tl), math.cos(tl)]])
            for u in (-.56, .56) if y > .7 else (0,):
                box(s, (10 - d + u, y, z - .003), ax, (.50 if y > .7 else .30, hw, .003), "grille", .002)
                m = 7
                for k in range(m):
                    box(s, np.array([10 - d + u, y, z - .0065]) + ax[1] * (k - (m - 1) / 2) * hw * 2 / (m + .6), ax, (.485 if y > .7 else .285, .0055, .0012), "gap")


# ---- 荷棚、つり手の棒、握り棒 --------------------------------------------------------------
def runs(d0, d1):
    """扉の前後のそで仕切りの間 [(前, 後)]"""
    e = [d0] + [q for d in S.DOORS for q in (d - SLEEVE, d + SLEEVE)] + [d1]
    return [(a, b) for a, b in zip(e[::2], e[1::2]) if b - a > .5]


def racks(s, d0, d1):
    """荷棚: ステンレスの管を並べた棚と、先端でつり手の棒を支える腕"""
    for a, b in runs(d0, d1):
        x0, x1 = 10 - b + .02, 10 - a - .02
        for y, z, r in ((1.035, 2.935, .0145), (1.105, 2.915, .007), (1.170, 2.908, .007), (1.235, 2.903, .007), (1.300, 2.900, .007)):
            tube(s, [(x0, y, z), (x1, y, z)], r, "steel", 8 if r > .01 else 6)
        n = max(2, round((x1 - x0) / .92) + 1)
        for x in np.linspace(x0 + .02, x1 - .02, n):
            q = [(YW, 2.945), (YW, 2.835), (YW - .035, 2.850), (1.060, 2.905), (1.015, 2.925), (1.030, 2.950), (1.070, 2.930)]
            slab(s, q, x - .008, x + .008, "alu", e=.002)
            tube(s, [(x, 1.035, 2.935), (x, .92, 2.952), (x, RAIL_Y, RAIL_Z)], .0095, "steel", 6)


def rails(s, d0, d1):
    """通路と平行なつり手の棒と、扉のところで天井からつる横の棒"""
    x0, x1 = 10 - d1, 10 - d0
    tube(s, [(x0, RAIL_Y, RAIL_Z), (x1, RAIL_Y, RAIL_Z)], .0145, "steel", 10)
    for d in S.DOORS:
        for u in (-.42, .42):
            x = 10 - d + u
            tube(s, [(x, 0, 3.010), (x, .560, 3.010)], .0135, "steel", 8)
            q = [(.500, 3.330), (.590, 3.330), (.578, 3.000), (.566, 2.984), (.542, 2.984), (.530, 3.000)]
            slab(s, q, x - .017, x + .017, "panel", e=.004)
        for u in (-.70, .70):                                  # 天井からの受け
            x = 10 - d + u
            tube(s, [(x, RAIL_Y, RAIL_Z), (x, RAIL_Y + .005, 3.18), (x, .84, 3.31)], .011, "steel", 6)


def sleeve(s, d, sg, orange=False):
    """そで仕切り（黒い縁の白い大きな板）と、そこから上がる曲がった握り棒。sg = 扉から見た向き"""
    x = 10 - d
    q = [(yw(ZF + .26) - .002, ZF + .26), (YW - .400, ZF + .185), (YW - .560, ZF + .330), (YW - .605, ZF + .600), (YW - .560, ZF + .960), (YW - .330, ZF + 1.140), (YW - .090, ZF + 1.215), (YW - .004, ZF + 1.215)]
    q = round_corners(q, [.01, .10, .10, .16, .12, .12, .05, .01], 4)
    slab(s, q, x - .026, x + .026, "panel", "gasket", .009)
    for e in (-1, 1):                                         # 中央の、四角くふくらんだところと丸い点
        c = np.array([x + e * .0265, YW - .300, ZF + .640])
        box(s, c, EYE, (.003, .125, .095), "panel", .0025)
        for i in range(5):
            for j in range(4):
                disc(s, c + [e * .003, -.088 + .044 * i, -.060 + .040 * j], [e, 0, 0], .0085, "panel", 8, .002, .001)
    m = "pole_yellow" if orange else "steel"
    y1 = YW - .520
    p = [(YW - .330, ZF + 1.120), (YW - .480, ZF + 1.045), (YW - .575, ZF + 1.085), (YW - .625, ZF + 1.220), (YW - .620, ZF + 1.420), (YW - .560, ZF + 1.680), (.930, 2.905), (.985, 2.932), (1.035, 2.935)]
    c = np.array([(x, *v) for v in smooth(p)])
    tube(s, c, .0165, m, 10)
    if orange:
        for v in c[14:30:2]:
            tube(s, [v - [0, 0, .008], v + [0, 0, .008]], .0185, m, 10, False)


def smooth(p):
    return S.smooth([tuple(q) for q in p], 5)


def stanchion(s, d, m="steel"):
    """ロングシートの前の、弓なりの握り棒"""
    x = 10 - d
    p = [(YW - .460, ZF + .300), (YW - .580, ZF + .330), (YW - .640, ZF + .500), (YW - .690, ZF + .900), (YW - .680, ZF + 1.300), (.735, ZF + 1.620), (RAIL_Y, RAIL_Z)]
    tube(s, np.array([(x, *v) for v in smooth(p)]), .0165, m, 10)
    lathe(s, (x, RAIL_Y, RAIL_Z), [1, 0, 0], [(.0145, -.028), (.021, -.026), (.021, .026), (.0145, .028)], "steel", 10)


def strap(mat="strap"):
    """つり手: 帯、樹脂のおおい、角の丸い三角の握り。原点は棒の中心、横の棒なら 90° 回す"""
    s = Soup()
    tube(s, [(0, -.018, .004), (0, -.013, .015), (0, 0, .019), (0, .013, .015), (0, .018, .004), (0, .010, -.020)], .0045, mat, 5)
    box(s, (0, 0, -.060), EYE, (.0115, .0040, .052), mat, .002)
    box(s, (0, 0, -.135), EYE, (.0165, .0125, .036), mat, .006)
    a = round_corners([(0, -.150), (.092, -.318), (-.092, -.318)], [.020, .030, .030], 4)
    tube(s, [(x, 0, z) for x, z in np.vstack([a, a[:2]])], .0088, mat, 7, False)
    return s


def strap_row(xs, mat="strap", turn=False):
    s, one = Soup(), strap(mat)
    k = np.array([[0, 1, 0], [-1, 0, 0], [0, 0, 1.0]]) if turn else EYE
    for x in xs:
        for i in range(len(one.P)):
            s.add(one.P[i] @ k + ([0, x, 0] if turn else [x, 0, 0]), one.N[i] @ k, one.T[i], one.M[i])
    return s


# ---- 座席（床が Z = 0、内張りの面が y = 0、通路は -Y の側） ------------------------------------------
W_BOX = YW - Y_BOX


def _cushion(s, x, y0, w, n, mat, back, foot=.030):
    """壁に背を付けた n 人がけの座ぶとんと背"""
    p = w / n
    lean = math.radians(13)
    for i in range(n):
        xc = x - w / 2 + (i + .5) * p
        ax = np.array([[0, .050, 1.0], [1, 0, 0], [0, 1, -.050]])
        pad(s, (xc, -.300, .385), ax, (.120, p - .003, .500), mat, .050, .040, .40)
        ax = np.array([[0, -math.cos(lean), math.sin(lean)], [1, 0, 0], [0, math.sin(lean), math.cos(lean)]])
        pad(s, (xc, -.088, .640), ax, (.095, p - .003, .440), back, .050, .038, .40)


def bench(n, length, mat="seat_cushion", back="seat", heater=False):
    """ロングシート。原点は長さの中心。足もとは、片持ちの受けか、暖房器の箱"""
    s = Soup()
    _cushion(s, 0, 0, length, n, mat, back)
    L = length / 2 - .01
    a = np.array([(-.010, .110), (-.200, .150), (-.470, .285), (-.530, .318), (-.530, .345), (-.010, .345)])       # 受けの断面
    c = np.diff(a, axis=0)
    for (p0, p1), t in zip(zip(a[:-1], a[1:]), c):
        m = unit([0, t[1], -t[0]])
        m = m if m @ [0, -.3, -1] > 0 else -m
        A = np.array([(-L, *p0), (-L, *p1)])
        s.quads(A, A + [2 * L, 0, 0], np.repeat(m[None], 2, 0), None, "seat_shell")
    s.quads(np.array([(-L, *a[-2]), (-L, *a[-1])]), np.array([(L, *a[-2]), (L, *a[-1])]), np.repeat([[0, 0, 1.0]], 2, 0), None, "seat_shell")       # 座ぶとんのすき間から見える上の面
    for sg in (-1, 1):
        s.polygon(np.array([(sg * L, *q) for q in a]), [sg, 0, 0], None, "seat_shell")
    if heater:                                                # 穴のあいたステンレスの箱
        box(s, (0, -.215, .150), EYE, (L - .02, .185, .135), "seat_base", .006)
        for k in range(8):
            box(s, (0, -.4005, .055 + .026 * k), EYE, (L - .06, .0015, .0065), "grille")
    else:
        for x in np.arange(-L + .3, L, .92):
            box(s, (x, -.120, .190), EYE, (.020, .110, .080), "steel_dark", .004)
        box(s, (0, -.030, .080), EYE, (L, .026, .055), "steel", .004)
    return s


def box_seat(s, sg):
    """2 人がけの 1 脚。背の中心が x = 0、向き sg"""
    X = lambda x, y, z: (sg * x, y, z)
    w = (W_BOX - .055) / 2
    lean = math.radians(8)
    for i in range(2):
        yc = -.012 - (i + .5) * w
        ax = np.array([[-.075 * sg, 0, 1.0], [0, 1, 0], [sg, 0, .075]])
        pad(s, X(.330, yc, .385), ax, (.120, w - .003, .450), "seat_cushion", .050, .042, .40)
        ax = np.array([[sg * math.cos(lean), 0, math.sin(lean)], [0, 1, 0], [-sg * math.sin(lean), 0, math.cos(lean)]])
        pad(s, X(.143, yc, .620), ax, (.090, w - .003, .420), "seat", .045, .036, .40)
        pad(s, X(.092, yc, .960), ax, (.100, w - .004, .430), "seat_head", .055, .034, None, .10)
    # 灰色の受け: 背から下へ回りこみ、前へ反り上がる
    y0, y1 = -.006, -W_BOX + .004
    prof = smooth([(.030, .800), (.040, .560), (.075, .330), (.170, .215), (.330, .205), (.480, .255), (.560, .330)])
    prof = np.array(prof)
    t = unit(np.gradient(prof, axis=0))
    n = np.stack([-t[:, 1], t[:, 0]], 1)
    for k, m in ((.022, 1), (0, -1)):                          # 外側（後ろと下）の面と、内側の面
        q = prof + n * k * -1
        A = np.stack([sg * q[:, 0], np.full(len(q), y0), q[:, 1]], 1)
        nn = np.stack([sg * n[:, 0], 0 * n[:, 0], n[:, 1]], 1)
        nn *= m * np.sign(np.sum(nn * (A - np.array([sg * .30, y0, .50])), 1))[:, None]
        s.quads(A, A + [0, y1 - y0, 0], nn, None, "seat_shell")
    q = np.vstack([prof, [(.562, .352), (.300, .372), (.205, .420), (.165, .560), (.140, .800)]])          # 通路側の側板
    q = round_corners(q[::3] if len(q) > 40 else q, .008, 1)
    for y, m in ((y1 - .024, -1), (y1, 1)):
        s.polygon(np.array([X(a, y, b) for a, b in q]), [0, m, 0], None, "seat_shell")
    o = unit(np.stack([sg * (q - offset_loop(q, .01))[:, 0], 0 * q[:, 0], (q - offset_loop(q, .01))[:, 1]], 1))
    s.quads(np.array([X(a, y1 - .024, b) for a, b in q]), np.array([X(a, y1, b) for a, b in q]), o, None, "seat_shell", True)
    a = np.array([(.085, .575), (.085, .655), (.400, .640), (.440, .618), (.440, .595), (.410, .575)])                # ひじ掛け
    a = round_corners(a, [.01, .01, .03, .015, .012, .02], 3)
    c = a - offset_loop(a, .01)
    o = unit(np.stack([sg * c[:, 0], 0 * c[:, 0], c[:, 1]], 1))
    ya, yb = y1 - .046, y1 + .012
    s.quads(np.array([X(u, ya, v) for u, v in a]), np.array([X(u, yb, v) for u, v in a]), o, None, "armrest", True)
    for y, m in ((ya, -1), (yb, 1)):
        s.polygon(np.array([X(u, y, v) for u, v in a]), [0, m, 0], None, "armrest")


def grip(s, x, z=1.045):
    """背の角の、角の丸い輪の握り"""
    a = rrect(x - .080, x + .080, z - .115, z + .115, .045, 5)
    y = -W_BOX - .020
    tube(s, [(u, y, v) for u, v in np.vstack([a, a[:2]])], .0155, "grip", 8, False)
    for v in (z - .06, z + .06):
        box(s, (x, y + .012, v), EYE, (.050, .016, .014), "grip", .005)


def seat_double():
    """背中合わせの 2 脚"""
    s = Soup()
    for sg in (-1, 1):
        box_seat(s, sg)
    grip(s, 0)
    box(s, (0, -.10, .10), EYE, (.050, .08, .10), "steel_dark", .006)
    return s


def seat_single(sg):
    """ボックスの端の 1 脚。背に、ロングシートとの間の白い仕切り"""
    s = Soup()
    box_seat(s, sg)
    q = round_corners([(-.006, .165), (-W_BOX + .070, .165), (-W_BOX - .012, .260), (-W_BOX - .012, 1.080), (-W_BOX + .130, 1.165), (-.006, 1.165)], [.01, .05, .05, .10, .10, .01], 4)
    slab(s, q, *sorted((-sg * .046, sg * .010)), "panel", None, .012)
    box(s, (-sg * .047, -W_BOX * .55, .66), EYE, (.003, .19, .24), "panel", .003)
    grip(s, sg * .030)
    return s


def layout(car):
    """[(種類, 中心 d)]。左右とも同じ。クモハE128 の後ろは便所と車いすの場所"""
    a, b = S.DOORS[1] + SLEEVE + .030, MID - PITCH - .050
    out = [("long", (S.DOORS[0] + S.DOORS[1]) / 2), ("bench2", (a + b) / 2), ("single_r", MID - PITCH), ("double", MID), ("single_f", MID + PITCH), ("bench2", 2 * MID - (a + b) / 2)]
    if car not in S.HEADS:
        out.append(("bench3", (D_F + S.DOORS[0] - SLEEVE) / 2 + .005))
    if car != "Mcp":
        out.append(("priority", (S.DOORS[2] + SLEEVE + D_END) / 2 - .16))
    return out


def seat_makers():
    long = S.DOORS[1] - S.DOORS[0] - 2 * SLEEVE - .060
    b2 = MID - PITCH - .050 - S.DOORS[1] - SLEEVE - .030
    return {"long": lambda: bench(11, long), "bench2": lambda: bench(2, b2, heater=True), "bench3": lambda: bench(3, S.DOORS[0] - SLEEVE - D_F - .070, heater=True),
            "priority": lambda: bench(4, 1.96, "seat_black", "seat_stripe"), "double": seat_double, "single_f": lambda: seat_single(1), "single_r": lambda: seat_single(-1)}


# ---- 仕切り --------------------------------------------------------------------------
def extinguisher(s, c, n):
    """消火器。c = 底の中心、n = 正面の向き (x)"""
    c = np.asarray(c, float)
    lathe(s, c, [0, 0, 1], [(0, 0), (.066, 0), (.070, .015), (.070, .330), (.052, .385), (.022, .405), (.022, .430), (0, .430)], "tag_red", 20)
    box(s, c + [0, 0, .445], EYE, (.022, .020, .022), "steel_dark", .005)
    tube(s, [c + [n * .01, 0, .455], c + [n * .055, .035, .475], c + [n * .06, .08, .490]], .009, "knob_dark", 6)
    tube(s, [c + [0, -.02, .440], c + [n * .03, -.080, .40], c + [n * .045, -.085, .25], c + [n * .045, -.075, .12]], .010, "hose", 6)
    s.polygon(np.array([c + [n * .0712, y, z] for y, z in ((-.030, .12), (.030, .12), (.030, .27), (-.030, .27))]), [n, 0, 0], None, "panel")


def end_wall(s, sign, car):
    """車端の仕切り: 窓の大きな引き戸、ステンレスの柱、消火器のくぼみ、車号の札"""
    x, n = sign * (D_END - 10), -sign
    L = lambda y: sign * y                                     # 室内から壁を見て、左を + とした位置 → 実際の y
    way = rrect(-.42, .42, ZF, 3.02, .03, 3)
    fire = sorted((L(-.80), L(-.60)))
    hole = rrect(*fire, ZF + .150, ZF + .760, .012, 2)
    flat(s, x, n, section(), [way, hole], "wall")
    ring(s, hole, x, x - n * .10, "panel")
    s.polygon(np.array([(x - n * .10, y, z) for y, z in hole]), [n, 0, 0], None, "panel_gray")
    trim(s, x, n, hole, .012, "steel")
    extinguisher(s, (x - n * .050, sum(fire) / 2, ZF + .160), n)
    for y in (-.438, .438):
        box(s, (x + n * .003, y, 2.075), EYE, (.010, .020, .945), "steel", .003)
    box(s, (x + n * .003, 0, 3.035), EYE, (.010, .458, .018), "steel", .003)
    win = rrect(-.235, .235, ZF + .420, 2.880, .085, 6)
    o = rrect(-.42, .42, ZF, 3.02, .03, 3)
    ring(s, o, x, x - n * .060, "steel")
    for k, xx in ((1, x - n * .018), (-1, x - n * .052)):
        flat(s, xx, n * k, o, [win], "door_in")
        trim(s, xx, n * k, win, .026, "gasket")
    ring(s, win, x - n * .018, x - n * .052)
    s.polygon(np.array([(x - n * .035, y, z) for y, z in win]), [n, 0, 0], None, "glass_in")
    box(s, (x - n * .016, 0, ZF + .075), EYE, (.003, .418, .075), "steel", .001)
    box(s, (x - n * .010, L(.325), ZF + .930), EYE, (.012, .016, .130), "steel", .005)
    box(s, (x + n * .004, 0, ZF + .055), EYE, (.004, YW - .06, .055), "steel", .001)
    u = np.array([0, L(-1.0), 0])
    picture(s, (x + n * .004, L(.900), 2.905), u * .230, (0, 0, .063), "number_" + car)
    picture(s, (x + n * .004, L(-.720), 2.600), u * .085, (0, 0, .085), "no_smoke")
    picture(s, (x + n * .004, L(-.870), 2.905), u * .200, (0, 0, .074), "exit")
    box(s, (x + n * .010, L(.760), 2.230), EYE, (.012, .250, .185), "steel", .004)             # 広告の枠
    picture(s, (x + n * .0225, L(.760), 2.230), u * .235, (0, 0, .170), None, "poster", ad(S.CARS.index(car)))


def cab_back(s, car, one_man):
    """乗務員室との仕切り: 左に運転士の後ろの窓、中央にステンレスの引き戸、右に大きな窓と戸棚・消火器"""
    x = 10 - D_CAB
    wd = rrect(-.215, .335, ZF + .420, 2.870, .020, 3)          # 戸の窓
    wl, wr = rrect(.690, 1.215, 2.230, 2.880, .060, 5), rrect(-1.235, -.395, 2.200, 2.930, .020, 3)
    fire = rrect(-1.235, -1.045, ZF + .210, ZF + .930, .012, 2)
    f = np.array([.999, .97, .90, .75, .50, .25])                # 乗務員室の側は、内張りと天井の端まで
    cw = np.vstack([[(float(H.half(z)) - .067, z) for z in (ZF, 1.45, 1.75, 2.02, 2.5, 3.0, ZC)], np.stack([f * (float(H.half(ZC)) - .067), ZC + .002 + .150 * np.sqrt(1 - f ** 2)], 1)])
    cw = np.vstack([cw, (cw * [-1, 1])[::-1]])
    flat(s, x, -1, section(), [wl, wr, wd, fire], "wall")
    flat(s, x + .070, 1, cw, [wl, wr, wd], "cab_wall")
    for w in (wl, wr):
        trim(s, x, -1, w, .022, "gasket" if w is wr else "panel")
        ring(s, w, x, x + .070)
        s.polygon(np.array([(x + .030, y, z) for y, z in w]), [-1, 0, 0], None, "glass_in")
    ring(s, wd, x - .010, x + .070, "steel")
    flat(s, x - .010, -1, [(-.300, ZF), (.420, ZF), (.420, 2.960), (-.300, 2.960)], [wd], "steel_door")            # 戸
    for y in (-.312, .432):
        box(s, (x - .008, y, 2.045), EYE, (.014, .012, .915), "steel", .003)
    box(s, (x - .008, .060, 2.972), EYE, (.014, .384, .012), "steel", .003)
    s.polygon(np.array([(x + .030, y, z) for y, z in wd]), [-1, 0, 0], None, "glass_in")
    box(s, (x - .020, -.255, ZF + .950), EYE, (.010, .016, .095), "steel_dark", .005)                                  # 引き手
    for k in range(7):                                         # 戸の下の通風口
        box(s, (x - .013, .060, ZF + .110 + .032 * k), EYE, (.004, .190, .010), "alu", .002)
    box(s, (x - .003, .060, ZF + .205), EYE, (.008, .215, .130), "steel_dark", .001)
    ring(s, fire, x, x + .066, "panel")
    s.polygon(np.array([(x + .066, y, z) for y, z in fire]), [-1, 0, 0], None, "lining")
    trim(s, x, -1, fire, .014, "steel")
    extinguisher(s, (x + .010, -1.140, ZF + .230), -1)
    for a, b in (((-1.265, 2.175), (-.365, 2.175)), ((-.365, ZF + .05), (-.365, 2.175)), ((-1.010, ZF + .09), (-1.010, 2.090)), ((-.400, ZF + .09), (-.400, 2.090)), ((-1.010, 2.090), (-.400, 2.090)), ((-1.010, ZF + .09), (-.400, ZF + .09)),
                 ((.560, ZF + .09), (.560, 2.960)), ((1.255, ZF + .09), (1.255, 2.960)), ((.560, 2.960), (1.255, 2.960))):   # 戸棚と点検ぶたの継ぎ目
        tube(s, [(x, *a), (x, *b)], .0025, "gap", 4, False)
    box(s, (x - .012, -.830, 2.182), EYE, (.014, .460, .010), "alu", .003)
    box(s, (x - .005, -.945, ZF + .520), EYE, (.005, .018, .050), "steel", .002)
    box(s, (x - .003, 0, ZF + .045), EYE, (.003, YW - .08, .045), "steel", .001)
    u = np.array([0, -1.0, 0])
    c = np.array([x - .060, .020, 3.110])                      # 運賃表の液晶（天井からつる）
    ax = np.array([[1, 0, .10], [0, 1, 0], [-.10, 0, 1]])
    box(s, c, ax, (.026, .335, .176), "alu", .006)
    v = unit([-.10, 0, 1.0])
    picture(s, c - unit([1, 0, .10]) * .0268, u * .322, v * .164, "fare", "led_in")
    picture(s, (x - .004, 1.000, 3.040), u * .230, (0, 0, .055), "number_" + car)
    picture(s, (x - .004, .640, 3.045), u * .060, (0, 0, .060), "no_smoke")
    picture(s, (x - .004, -.900, 3.045), u * .075, (0, 0, .085), "sos")
    box(s, (x - .008, -1.300, 2.560), EYE, (.008, .040, .110), "panel", .004)
    for y in (1.30, -1.30):
        tube(s, [(x, y, 2.05), (x - .045, y, 2.05), (x - .045, y, 1.62), (x, y, 1.62)], .0095, "steel", 7)              # 手すり
    if one_man:                                               # 運賃箱（戸の奥に立つ）
        c = np.array([x + .30, .060, ZF])
        box(s, c + [0, 0, .430], EYE, (.170, .235, .400), "device_gray", .014)
        box(s, c + [0, 0, .905], EYE, (.160, .235, .075), "fare_blue", .012)
        box(s, c + [-.02, -.145, .990], EYE, (.120, .085, .012), "tag_red", .004)
        box(s, c + [-.172, 0, .52], EYE, (.004, .10, .045), "panel", .002)
        box(s, c + [-.172, 0, .22], EYE, (.004, .13, .10), "steel_dark", .003)


# 便所の丸い壁 (d, |y|)
WC = [(17.125, 1.060), (17.170, .800), (17.330, .500), (17.600, .270), (17.960, .150), (18.380, .115), (18.780, .180), (19.080, .330), (19.260, .470), (19.330, .560)]


def toilet(s):
    """クモハE128 の右後ろの、丸い大型の便所（y < 0）。桃色の壁、弓なりの引き戸、足もとのステンレス"""
    c = np.array(smooth(WC))
    P = lambda z, k=0.0: np.stack([10 - c[:, 0], -c[:, 1], np.full(len(c), z)], 1) + n * k
    t = unit(np.gradient(c, axis=0))
    n = np.stack([t[:, 1], -t[:, 0], 0 * t[:, 0]], 1)          # (10 - d, -|y|) の曲線に垂直
    n *= np.sign(np.einsum("ij,ij->i", n, P(0, 0) * [1, 1, 0] - np.array([10 - 18.5, -1.2, 0])))[:, None]
    ztop = 3.02
    s.quads(P(ZF + .110), P(ztop), n, None, "toilet")
    s.quads(P(ZF, .003), P(ZF + .110, .003), n, None, "steel")
    s.quads(P(ztop, .030), P(3.33, .030), n, None, "toilet")          # 上の張り出し
    s.quads(P(ztop), P(ztop, .030), np.repeat([[0, 0, -1.0]], len(c), 0), None, "toilet")
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]

    def at(f, z, k=0.0):
        i = np.clip(np.searchsorted(L, f * L[-1]) - 1, 0, len(L) - 2)
        a = (f * L[-1] - L[i]) / (L[i + 1] - L[i])
        p, m = c[i] * (1 - a) + c[i + 1] * a, unit(n[i] * (1 - a) + n[i + 1] * a)
        return np.array([10 - p[0], -p[1], z]) + m * k, m
    for f, w, m_ in ((.030, .012, "steel"), (.715, .014, "steel"), (.735, .004, "gap")):        # 引き戸の枠と縁
        tube(s, [at(f, ZF + .02, .004)[0], at(f, ztop, .004)[0]], w, m_, 6)
    p, m = at(.105, ZF + 1.00, .010)
    tube(s, [p - [0, 0, .12], p + m * .03 - [0, 0, .12], p + m * .03 + [0, 0, .12], p + [0, 0, .12]], .010, "steel", 7)
    p, m = at(.27, ZF + 1.38, .003)
    picture(s, p, np.array([-m[1], m[0], 0]) * .055, (0, 0, .092), "toilet")
    # 手前の白い壁（スイッチの板）と、後ろの白い壁
    x = 10 - WC[0][0]
    yy = [(yw(z), z) for z in np.linspace(ZF, S.Z_TUCK, 5)] + [q for q in CEIL if q[0] > WC[0][1]] + [(WC[0][1], 3.272)]
    s.polygon(np.array([(x, -y, z) for y, z in yy + [(WC[0][1], ZF)]]), [1, 0, 0], None, "wall")
    box(s, (x + .004, -1.215, 2.350), EYE, (.004, .080, .130), "panel", .003)
    box(s, (x + .006, -1.215, 1.960), EYE, (.006, .030, .090), "tag_yellow", .003)
    disc(s, (x + .012, -1.215, 1.990), [1, 0, 0], .018, "tag_red", 14, .008, .002)
    disc(s, (x + .012, -1.215, 1.935), [1, 0, 0], .018, "button_ring", 14, .006, .002)
    box(s, (x + .003, -1.215, ZF + .055), EYE, (.003, .135, .055), "steel", .001)
    x = 10 - WC[-1][0]
    s.polygon(np.array([(10 - D_END, -WC[-1][1], ZF), (x, -WC[-1][1], ZF), (x, -WC[-1][1], 3.33), (10 - D_END, -WC[-1][1], 3.33)]), [0, 1, 0], None, "wall")


def wheelchair_space(s):
    """クモハE128 の左後ろ: 車いすの場所。手すり、暖房器、非常通報器"""
    d0, d1 = S.DOORS[2] + SLEEVE + .12, D_END - .05
    x0, x1 = 10 - d1, 10 - d0
    tube(s, [(x0 + .08, YW, ZF + .73), (x0 + .08, YW - .060, ZF + .74), (x1 - .08, YW - .060, ZF + .74), (x1 - .08, YW, ZF + .73)], .014, "steel", 8)
    box(s, (.5 * (x0 + x1), YW - .075, ZF + .190), EYE, ((x1 - x0) / 2 - .02, .062, .150), "panel", .010)
    for k in range(5):
        box(s, (.5 * (x0 + x1), YW - .1375, ZF + .090 + .045 * k), EYE, ((x1 - x0) / 2 - .10, .0015, .009), "grille")
    picture(s, (x1 - .14, YW - .003, 2.33), (.075, 0, 0), (0, 0, .085), "sos")


def fittings(s, car, w, left):
    """壁の広告・優先席の札・SOS の札"""
    first = D_CAB if car in S.HEADS else D_F
    for j, d in enumerate(S.DOORS):
        for sg in (-1, 1):
            c = d + sg * 1.085
            if c - .27 < first or c + .27 > D_END or any(a - .06 < c + .21 and b + .06 > c - .21 for a, b, _q in w["win"]):
                continue
            box(s, (10 - c, YW - .008, 2.560), EYE, (.205, .010, .150), "steel", .004)
            picture(s, (10 - c, YW - .0185, 2.560), (.190, 0, 0), (0, 0, .135), None, "poster", ad(j * 2 + (sg > 0) + 2 * left, bool(sg > 0)))
    if car != "Mcp":
        picture(s, (10 - 17.36, YW - .003, 2.812), (.108, 0, 0), (0, 0, .085), "priority")


def saloon(car, one_man=False):
    """1 両の客室（座席とつり手を除く）"""
    s = Soup()
    head = car in S.HEADS
    d0, d1 = (D_CAB if head else D_F), D_END
    for side in "LR":
        h, w = Soup(), S.side(car, side)
        h.flip = side == "R"
        wc = car == "Mcp" and side == "R"
        e = WC[0][0] if wc else d1
        side_wall(h, w, d0, e)
        ceiling(h, d0, d1)
        racks(h, d0, 17.02 if car == "Mcp" else e)
        rails(h, d0, e if wc else d1)
        for i, d in enumerate(S.DOORS):
            header(h, d, i + (side == "L"))
            for sg in (-1, 1):
                if (i == 0 and sg < 0 and head) or (i == 2 and sg > 0 and car == "Mcp"):
                    continue
                sleeve(h, d + sg * SLEEVE, sg, i == 2 and sg > 0)
        for d in (4.96, 7.44):
            stanchion(h, d)
        if car != "Mcp":
            for d in (17.68, 18.60):
                stanchion(h, d, "pole_yellow")
        fittings(h, car, w, side == "L")
        if car == "Mcp" and side == "L":
            wheelchair_space(h)
        s.merge(h if side == "L" else h.mirrored())
    x0, x1 = 10 - d1, 10 - d0
    yf = float(yw(ZF)) + .004
    s.quads(np.array([(x0, -yf, ZF), (x0, yf, ZF)]), np.array([(x1, -yf, ZF), (x1, yf, ZF)]), np.repeat([[0, 0, 1.0]], 2, 0), None, "floor")
    for d in S.DOORS:                                        # 扉の前の黄色い床
        for sg in (-1, 1):
            q = [(d - SLEEVE + .03, yf), (d + SLEEVE - .03, yf), (d + SLEEVE - .03, yf - .330), (d - SLEEVE + .03, yf - .330)]
            s.polygon(np.array([(10 - a, sg * b, ZF + .0015) for a, b in q]), [0, 0, 1], None, "floor_yellow")
            for k in range(9):                               # 足もとのすべり止めの点
                box(s, (10 - d - .56 + .14 * k, sg * (yf - .060), ZF + .002), EYE, (.045, .020, .0015), "door_yellow")
            box(s, (10 - d, sg * (yf + .020), ZF + .001), EYE, (S.DOOR[0], .030, .003), "steel", .001)
    a = S.DOORS[2] + SLEEVE - .02                             # 優先席の前の赤いしま（車いすの場所も）
    b = D_END - .01
    n = 11
    for k in range(n):
        u0, u1 = a + (b - a) * k / n, a + (b - a) * (k + 1) / n
        y0, y1 = (-.86, .86) if car != "Mcp" else (.02, 1.20)
        s.polygon(np.array([(10 - u, y, ZF + .001) for u, y in ((u0, y0), (u0, y1), (u1, y1), (u1, y0))]), [0, 0, 1], None, "floor_red" if k % 2 == 0 else "floor_pink")
    for d in (4.3, 8.1, 11.2, 14.6):                          # 床の点検ぶた
        for p, q in (((-.26, -.30), (.26, -.30)), ((-.26, .30), (.26, .30)), ((-.26, -.30), (-.26, .30)), ((.26, -.30), (.26, .30))):
            box(s, (10 - d + (p[0] + q[0]) / 2, (p[1] + q[1]) / 2, ZF + .0008), EYE, (abs(q[0] - p[0]) / 2 + .004, abs(q[1] - p[1]) / 2 + .004, .0010), "steel")
        disc(s, (10 - d, .20, ZF), [0, 0, 1], .026, "steel", 14, .0018)
    for j, d in enumerate((4.55, 7.85, 11.15, 14.60)):         # 中づりの広告
        for sg in (-1, 1):
            for k, y in enumerate((.265, -.265)):
                picture(s, (10 - d + sg * .0008, y, 3.120), (0, sg * .255, 0), (0, 0, .178), None, "poster", ad(j + k + (sg > 0), False))
        tube(s, [(10 - d, -.535, 3.304), (10 - d, .535, 3.304)], .007, "steel", 6)
        for y in (-.40, .40):
            box(s, (10 - d, y, 3.313), EYE, (.012, .012, .012), "steel", .002)
    end_wall(s, -1, car)
    if head:
        cab_back(s, car, one_man)
    else:
        end_wall(s, 1, car)
    if car == "Mcp":
        toilet(s)
    return s


# ---- 乗務員室 -------------------------------------------------------------------------
ZC, DOOR_IN = 3.170, .400                                     # 乗務員室の天井のまわりの高さ、貫通扉の内側の幅の半分


def cab(skl, skr):
    """乗務員室: 内張り、計器台、左手 1 本の主幹制御器、運転士席、助士席の側の棚、上の機器"""
    s = Soup()
    P0, dp = S.P0, .070
    end = P0 + D_CAB - .070
    for sk in (skl, skr):                                    # 外板に沿った内張り
        h = Soup()
        ps = np.unique(np.r_[np.linspace(0, S.U1, 9), np.linspace(S.U1, S.U2, 13), np.linspace(S.U2, P0 + S.D_MASK, 4), np.linspace(P0 + S.D_MASK, end, 5)])
        vs = H.v_of(np.array([ZF, 1.45, 1.75, 2.02, 2.27, 2.5, 2.75, 3.0, ZC, 3.460]))
        pt = Patch(ps, vs, .006)
        for u in ps[(ps > S.U1 - .001) & (ps < P0 + S.D_MASK - .001)]:      # 隅の丸みは縦の線で区切る（平らな三角形がまたがないように）
            pt.line(np.stack([np.full(28, u), np.linspace(H.v_of(ZF), H.v_of(3.460), 28)], 1))
        pt.line(np.stack([np.linspace(0, end, 60), np.full(60, H.v_of(ZC))], 1))
        g = round_corners(S.GLASS, [.045, .055] + [.12] * 6 + [.03], 5)
        w0, w1, y0, y1, r = S.CREW_WIN
        door = [(0, ZF - .02), (DOOR_IN, ZF - .02), (DOOR_IN, 3.080), (0, 3.080)]          # 貫通扉のところは、別に張る
        holes = []
        for q in (offset_loop(H.face(resample(g, .05, True)), .027), offset_loop(rrect(P0 + w0, P0 + w1, y0, y1, r, 5), .014), H.face(resample(door, .2, True))):
            q = np.stack([np.clip(q[:, 0], 0, end), np.clip(H.v_of(q[:, 1]), H.v_of(ZF), H.v_of(3.460))], 1)
            pt.line(q, True)
            holes.append(q)
        uv, tri = pt.triangulate()
        q = uv[tri]
        c = q.mean(1)
        low = c[:, 1] < H.v_of(ZC)
        k = low.copy()
        for lp in holes:
            k &= ~inside(lp, c)
        P, N = sk.sh.base(q[..., 0], q[..., 1]), sk.sh.nor(q[..., 0], q[..., 1])
        h.add((P - N * dp)[k], -N[k], None, "cab_wall")
        k = ~low & inside(offset_loop(holes[0], -.045), c)                       # 天井より上の、窓の奥の黒い板（前から見える）
        h.add((P - N * dp)[k], N[k], None, "cab_dark")
        s.merge(h if sk is skl else h.mirrored())
    xf = 10 - float(H.face_d(2.4)) - dp                        # 前の内張りの面
    xw = 10 - S.FACE_X - .150                                  # 貫通扉の内側の面
    hw = S.FWIN["half"] - .020
    y0, y1 = -.028 - hw, -.028 + hw
    way = np.array([(y0, S.FWIN["z0"] + .02), (y1, S.FWIN["z0"] + .02), (y1, S.FWIN["z1"] - .02), (y0, S.FWIN["z1"] - .02)])
    leaf = np.array([(-DOOR_IN - .012, ZF), (DOOR_IN + .012, ZF), (DOOR_IN + .012, 3.092), (-DOOR_IN - .012, 3.092)])
    flat(s, xw, -1, leaf, [way], "cab_wall")
    s.quads(np.array([(xw, *q) for q in leaf[[1, 2]]]), np.array([(xf + .03, *q) for q in leaf[[1, 2]]]), np.repeat([[0, 1.0, 0]], 2, 0), None, "cab_dark")
    s.quads(np.array([(xw, *q) for q in leaf[[2, 3]]]), np.array([(xf + .03, *q) for q in leaf[[2, 3]]]), np.repeat([[0, 0, 1.0]], 2, 0), None, "cab_dark")
    s.quads(np.array([(xw, *q) for q in leaf[[3, 0]]]), np.array([(xf + .03, *q) for q in leaf[[3, 0]]]), np.repeat([[0, -1.0, 0]], 2, 0), None, "cab_dark")
    ring(s, way, xw - .003, 10 - S.FACE_X - .118, "cab_dark")
    trim(s, xw + .002, -1, way, .022, "steel_dark")
    x0 = 10 - D_CAB + .070
    ps = np.r_[np.linspace(0, S.U1, 6), np.linspace(S.U1, S.U2, 13)[1:], end]                    # 床と天井: 外板に沿った形
    plan = lambda z, p: skl.sh.base(p, H.v_of(z)) - skl.sh.nor(p, H.v_of(z)) * dp
    P = plan(ZF, ps)
    P[:, 2] = ZF
    s.polygon(np.vstack([P[::-1], P[1:] * [1, -1, 1]]), [0, 0, 1], None, "floor_cab")
    f = np.linspace(-1, 1, 17)                                 # 天井: まわりは内張りの上の端、中央は丸く高い。前では平らになる
    p = plan(ZC, np.r_[np.linspace(S.U1, S.U2, 13), np.linspace(S.U2, end, 8)[1:]])
    crown = np.clip((p[0, 0] - p[:, 0]) / .40, 0, 1)
    crown = .150 * crown ** 2 * (3 - 2 * crown)
    g = np.array([np.stack([np.full(17, a), b * f, ZC + c * np.sqrt(1 - f ** 2)], 1) for (a, b, _z), c in zip(p, crown)])
    e = plan(ZC, np.abs(f) * S.U1)                             # 前の端は、前面のゆるい丸みに沿わせる
    e[:, 1] *= np.sign(f)
    e[:, 2] = ZC
    g = np.concatenate([e[None], g])
    n = unit(np.cross(np.gradient(g, axis=1), np.gradient(g, axis=0)))
    n = np.where(np.isfinite(n).all(-1, keepdims=True), n, 0)
    n *= np.where(n[..., 2:] > 0, -1, 1)
    n = unit(n + [0, 0, -1e-6])
    for i in range(len(g) - 1):
        for tri in (((0, 0), (1, 0), (1, 1)), ((0, 0), (1, 1), (0, 1))):
            s.add(np.stack([g[i + a, b:16 + b] for a, b in tri], 1), np.stack([n[i + a, b:16 + b] for a, b in tri], 1), None, "cab_ceiling")
    g, dk = "desk", "cab_dark"
    zp = ZF + .140                                            # 運転台の踏み台
    box(s, (8.96, .840, (ZF + zp) / 2), EYE, (.62, .440, (zp - ZF) / 2), dk, .008)
    # 計器台: 足もとの箱、傾いた机、立った計器板とひさし
    yc, hw = .855, .445
    box(s, (9.36, yc, 1.560), EYE, (.215, hw, .430), g, .015)
    lean = math.radians(68)                                   # 机
    ax = np.array([[-math.cos(lean), 0, math.sin(lean)], [0, 1, 0], [math.sin(lean), 0, math.cos(lean)]])
    c = np.array([9.105, yc, 2.040])
    box(s, c, ax, (.030, hw, .175), g, .010)
    u = np.array([0, -hw + .025, 0])                          # 運転士から見て左が +Y
    q, v = c + ax[0] * .0312, ax[2] * .125
    s.polygon(np.array([q - u - v, q + u - v, q + u + v, q - u + v])[:, :] + ax[2] * .035, ax[0], np.array([(0, 0), (1, 0), (1, .5), (0, .5)]), "gauges")
    lean = math.radians(24)                                   # 計器板
    ay = np.array([[-math.cos(lean), 0, math.sin(lean)], [0, 1, 0], [math.sin(lean), 0, math.cos(lean)]])
    c = np.array([9.345, yc, 2.215])
    box(s, c, ay, (.045, hw, .145), g, .012)
    q, v = c + ay[0] * .0462, ay[2] * .130
    s.polygon(np.array([q - u - v, q + u - v, q + u + v, q - u + v]), ay[0], np.array([(0, .5), (1, .5), (1, 1), (0, 1)]), "gauges")
    pad(s, (9.330, yc, 2.372), np.array([[.10, 0, 1.0], [0, 1, 0], [1, 0, -.10]]), (.024, hw * 2 + .02, .270), dk, .03, .010)
    box(s, (9.500, yc, 2.05), EYE, (.085, hw, .10), g, .01)
    # 左手で操作する 1 本の主幹制御器
    c = np.array([9.075, 1.165, 2.075])
    box(s, c, ax * [1, 1, 1], (.022, .070, .120), dk, .008)
    tube(s, [c + [0, 0, .010], c + [-.045, 0, .105], c + [-.060, 0, .150]], .014, "steel", 10)
    pad(s, c + [-.064, 0, .175], np.array([[1, 0, .3], [0, 1, 0], [-.3, 0, 1]]), (.040, .115, .050), "knob_dark", .018, .015)
    box(s, (9.030, .560, 2.052), ax, (.020, .055, .060), dk, .006)            # 逆転ハンドル
    tube(s, [(9.02, .560, 2.06), (9.00, .560, 2.115)], .011, "steel", 8)
    lathe(s, (9.00, .560, 2.110), [0, 0, 1], [(0, 0), (.018, .002), (.020, .018), (0, .026)], "knob_dark", 14)
    for k, m in enumerate(("tag_red", "tag_yellow", "device", "device")):       # 机の右の押しボタン
        disc(s, np.array([9.10, .480 + .0 * k, 2.075]) + ax[2] * (.04 * k - .06) + ax[0] * .03, ax[0], .013, m, 12, .010, .002)
    box(s, (9.330, .345, 1.750), EYE, (.150, .065, .620), "device", .012)          # 計器台のわきの箱
    s.polygon(np.array([(9.1795, .395, 2.14), (9.1795, .295, 2.14), (9.1795, .295, 2.27), (9.1795, .395, 2.27)]), [-1, 0, 0], None, "screen")
    for k in range(5):
        disc(s, (9.180, .345, 2.05 - .055 * k), [-1, 0, 0], .014, ("tag_red", "device", "tag_yellow", "knob_dark", "knob_dark")[k], 12, .010)
    # 運転士席、助士席（折りたたみ）
    c = np.array([8.430, .855, zp])
    lathe(s, c, [0, 0, 1], [(.150, 0), (.150, .022), (.050, .035), (.050, .430)], "steel_dark", 18)
    pad(s, c + [0, 0, .485], np.array([[0, 0, 1.0], [0, 1, 0], [1, 0, 0]]), (.110, .460, .440), "cab_seat", .07, .045)
    pad(s, c + [-.235, 0, .820], np.array([[1, 0, .14], [0, 1, 0], [-.14, 0, 1]]), (.085, .440, .520), "cab_seat", .09, .036)
    pad(s, c + [-.290, 0, 1.150], np.array([[1, 0, .14], [0, 1, 0], [-.14, 0, 1]]), (.070, .260, .150), "cab_seat", .06, .030)
    for sg in (-1, 1):
        box(s, c + [-.03, sg * .245, .690], EYE, (.140, .022, .018), "armrest", .009)
        tube(s, [c + [-.16, sg * .245, .690], c + [-.20, sg * .235, .60]], .010, "steel_dark", 6)
    pad(s, (8.080, -.900, ZF + .720), np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1.0]]), (.055, .420, .380), "cab_seat", .05, .025)
    # 助士側: 低い棚、機器の箱、列車無線
    box(s, (9.370, -.860, 1.500), EYE, (.210, .440, .370), "device", .015)
    box(s, (9.345, -.860, 1.885), EYE, (.240, .455, .014), g, .005)
    for y_, h_ in ((-.62, .13), (-1.02, .20)):
        box(s, (9.440, y_, 1.900 + h_), EYE, (.105, .140, h_), dk, .014)
        s.polygon(np.array([(9.3345, y_ + .11, 1.93 + h_ * .5), (9.3345, y_ - .11, 1.93 + h_ * .5), (9.3345, y_ - .11, 1.88 + h_ * 1.9), (9.3345, y_ + .11, 1.88 + h_ * 1.9)]), [-1, 0, 0], None, "screen")
    box(s, (8.330, -1.225, 2.480), EYE, (.070, .055, .150), "device", .012)
    tube(s, [(8.330, -1.165, 2.52), (8.325, -1.130, 2.50), (8.330, -1.130, 2.40), (8.335, -1.165, 2.38)], .013, "knob_dark", 8)
    tube(s, [(8.33, -1.17, 2.34), (8.36, -1.14, 2.18), (8.32, -1.16, 2.06), (8.29, -1.19, 2.20), (8.30, -1.20, 2.33)], .006, "knob_dark", 6)
    # 左の壁の圧力計 2 つと時刻表の枠
    box(s, (9.020, 1.290, 2.480), EYE, (.075, .040, .160), "device", .012)
    for z_ in (2.400, 2.555):
        lathe(s, (9.020, 1.252, z_), [0, -1, 0], [(.066, 0), (.066, .012), (.058, .014), (.056, .009), (0, .009)], dk, 24)
        disc(s, (9.020, 1.2425, z_), [0, -1, 0], .054, "panel", 24, .0006)
        tube(s, [(9.020, 1.2405, z_), (9.020 + .030, 1.2405, z_ + .028)], .0024, "tag_red", 4)
    # 上の機器、日よけ、ワンマンの監視モニター
    for y_, w_ in ((.62, .11), (1.02, .13)):
        box(s, (9.420, y_, 3.030), EYE, (.055, w_, .095), dk, .012)
        s.polygon(np.array([(9.3645, y_ + w_ - .02, 2.955), (9.3645, y_ - w_ + .02, 2.955), (9.3645, y_ - w_ + .02, 3.105), (9.3645, y_ + w_ - .02, 3.105)]), [-1, 0, 0], None, "screen")
    box(s, (9.330, .060, 3.120), EYE, (.120, .330, .090), "device", .014)
    for k in range(9):
        box(s, (9.2055, .300 - .060 * k, 3.115), EYE, (.010, .012, .022), "tag_red" if k == 0 else "knob_dark", .003)
    for y_ in (.930, -.930):
        pad(s, (9.500, y_, 2.990), np.array([[1, 0, .30], [0, 1, 0], [-.30, 0, 1]]), (.010, .600, .230), "visor", .03, .004)
        tube(s, [(9.560, y_ - .32, 3.115), (9.560, y_ + .32, 3.115)], .008, "steel_dark", 6)
    tube(s, [(8.95, 1.335, 3.05), (8.93, 1.340, 2.75), (8.96, 1.335, 2.64)], .011, "conduit", 6)
    tube(s, [(8.10, 0, 3.290), (8.70, 0, 3.290)], .018, "light", 8)
    return s


# ---- 並べる ---------------------------------------------------------------------------
def furnish(t, car, sk):
    """客室・運転台・座席・つり手を編成に置く"""
    t.put(car, "Interior", t.mesh("Interior_" + car, lambda: saloon(car, t.variant == "a")))
    if car in S.HEADS:
        t.put(car, "Cab", t.mesh("Cab_" + car, lambda: cab(*sk)))
    make = seat_makers()
    turn = {"single_f": "single_r", "single_r": "single_f"}          # 右側は 180° 回すので、前後が入れかわる
    for i, (kind, d) in enumerate(layout(car)):
        for side in (1, -1):
            k = kind if side > 0 else turn.get(kind, kind)
            t.put(car, f"Seat{'L' if side > 0 else 'R'}{i + 1:02d}", t.mesh("Seat_" + k, make[k]), parts.at((10 - d, side * YW, ZF), 0 if side > 0 else 180))
    p = .315
    rows = {"long": (lambda: strap_row((np.arange(14) - 6.5) * .340), [(S.DOORS[0] + S.DOORS[1]) / 2]),
            "mid": (lambda: strap_row((np.arange(5) - 2) * p), [S.DOORS[1] + 1.55, S.DOORS[2] - 1.55]),
            "end": (lambda: strap_row((np.arange(5) - 2) * p, "strap_orange"), [18.15] if car != "Mcp" else [])}
    if car not in S.HEADS:
        rows["front"] = (lambda: strap_row((np.arange(4) - 1.5) * p), [1.27])
    for name, (fn, ds) in rows.items():
        for j, d in enumerate(ds):
            for side in (1, -1):
                t.put(car, f"Straps_{name}{j + 1}{'L' if side > 0 else 'R'}", t.mesh("Straps_" + name, fn), parts.at((10 - d, side * RAIL_Y, RAIL_Z), 0 if side > 0 else 180))
    for j, d in enumerate(S.DOORS):                                  # 扉の前の横の棒
        for e in (-1, 1):
            t.put(car, f"Straps_door{j + 1}{'a' if e < 0 else 'b'}", t.mesh("Straps_door", lambda: strap_row((np.arange(4) - 1.5) * .270, turn=True)), parts.at((10 - d + e * .42, 0, 3.010), 0))
