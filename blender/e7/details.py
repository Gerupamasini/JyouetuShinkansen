"""外装の部品: 前照灯の灯具、ワイパー、側板と排障板、アンテナ、敷居と雨どい、台車まわりの覆い、車端の部品と幌、文字。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。1 両分は fittings、どの車端にも付く部品は end_gear、
文字は decals が作る。
"""
import math

import numpy as np

import spec as S
import textures as T
from lib import bl
from lib.shapes import EYE, UP, box, disc, extrude, lathe, tube
from lib.soup import Soup, resample, round_corners, rrect, unit
from surf import QE


def X(d):
    return S.X_TIP - d


def xyz(p):
    """(d, z, |y|) の並び → 座標"""
    p = np.asarray(p, float)
    return np.stack([X(p[..., 0]), p[..., 2], p[..., 1]], -1)


def bolts(sh, soup, pts, r=.008, mat="bolt", h=.003, seg=8):
    for p, n in zip(sh.pos(pts), sh.nor(pts)):
        disc(soup, p, n, r, mat, seg, h, .0012)


# ---- 先頭部 -----------------------------------------------------------------------
def lamps(b, soup):
    """前照灯の灯具 2 組。1 組は長円形の反射鏡の皿で、後ろの端に丸いレンズ、前の端に白く光るレンズがある [写真 c12・c14・c17]"""
    out = unit([.35, .66, .66])                                             # 皿の開く向き。カバーの外の向きに近い
    fw = unit([1.0, .10, -.02])
    for ball, end in S.LAMP_UNITS:
        p, e = (np.array([X(a[0]), a[1], a[2]]) for a in (ball, end))
        L = np.linalg.norm(e - p)
        u = (e - p) / L
        w = unit(out - u * (out @ u))
        c = np.cross(u, w)
        R, base = .062, p - w * .004 + c * np.sign(-c[2]) * .010
        # 皿: 両端が丸い、半円の樋。内側が反射面、外側は暗い灯具の箱
        s_ = np.concatenate([-R * np.cos(np.linspace(0, np.pi / 2, 7)), np.linspace(0, L, 8)[1:-1], L + R * np.sin(np.linspace(0, np.pi / 2, 7))])
        r_ = np.concatenate([R * np.sin(np.linspace(0, np.pi / 2, 7)), np.full(6, R), R * np.cos(np.linspace(0, np.pi / 2, 7))])
        th = np.linspace(-np.pi / 2, np.pi / 2, 19)
        dirs = np.sin(th)[:, None] * c - np.cos(th)[:, None] * w
        P = base + s_[:, None, None] * u + np.maximum(r_, .0015)[:, None, None] * dirs
        N = unit((base + np.clip(s_, 0, L)[:, None, None] * u) - P)
        i, j = [q.ravel() for q in np.mgrid[0:len(s_) - 1, 0:len(th) - 1]]
        for k, g, m in ((0, 1, "lamp_dish"), (.004, -1, "lamp_house")):
            Q = P - N * k
            for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
                soup.add(np.stack([Q[i + a, j + b_] for a, b_ in t], 1), g * np.stack([N[i + a, j + b_] for a, b_ in t], 1), None, m)
        rim = np.concatenate([base + s_[:, None] * u + np.maximum(r_, .0015)[:, None] * c, (base + s_[:, None] * u - np.maximum(r_, .0015)[:, None] * c)[::-1]])
        tube(soup, np.vstack([rim, rim[:1]]), .0035, "reflector", 6, False)
        # 後ろの丸いレンズ（銅色がかった輪つき）
        o = p + w * .004
        lathe(soup, o, fw, [(.047, -.055), (.047, .000), (.044, .007), (.041, .005)], "lamp_ring", 28)
        lathe(soup, o, fw, [(.041, .004), (.040, .010), (.034, .022), (.022, .031), (.010, .035), (0, .036)], "lens_ball", 28)
        lathe(soup, o - fw * .055, fw, [(0, 0), (.050, 0)], "lamp_house", 20, True)
        # 前の白いレンズ: 皿の端に納まる
        o = e - w * .004
        lathe(soup, o - fw * .012, fw, [(.044, .000), (.043, .014), (.037, .028), (.024, .039), (.010, .043), (0, .044)], "lens", 28)
        disc(soup, e + u * .078 + w * .012, w, .0075, "lens_ball", 12, .003, .002)             # 皿の先の小さな灯
    # 灯具を支える板と、奥の小さな箱
    (r1, f1), (r2, f2) = S.LAMP_UNITS
    m = np.array([X(.5 * (r2[0] + f1[0]) + .06), .5 * (r2[1] + f1[1]) - .03, .5 * (r2[2] + f1[2]) - .005])
    box(soup, m, np.array([[1, 0, 0], unit([0, 1, .3]), unit([0, -.3, 1])]), (.09, .045, .006), "lamp_house", .002)
    b_ = np.array([X(r1[0] + .13), r1[1] + .005, r1[2] + .012])
    box(soup, b_, np.array([unit([1, .3, 0]), unit([-.3, 1, 0]), UP]), (.075, .028, .020), "lamp_house", .005)
    # 尾灯: 暗い台に、赤い小さなレンズが 2 段 × 7 列。写真のとおり、ひし形に並ぶ
    q = np.array([(X(d), y, z) for d, y, z in S.LAMP_TAIL])
    at = lambda i, j: q[0] + (q[3] - q[0]) * i + (q[1] - q[0]) * j                              # noqa: E731
    n = unit(np.cross(q[3] - q[0], q[1] - q[0]))
    n = n if n @ out > 0 else -n

    def prism(i0, i1, j0, j1, lo, hi, mat):
        a = np.array([at(i0, j0), at(i1, j0), at(i1, j1), at(i0, j1)])
        lo, hi = a + n * lo, a + n * hi
        for f in [hi] + [np.array([lo[k], lo[(k + 1) % 4], hi[(k + 1) % 4], hi[k]]) for k in range(4)]:
            m = unit(np.cross(f[1] - f[0], f[2] - f[0]))
            m = m if m @ (f.mean(0) - lo.mean(0)) > 0 else -m
            for t in ((0, 1, 2), (0, 2, 3)):
                soup.add(f[None, list(t)], np.broadcast_to(m, (1, 3, 3)), None, mat)

    prism(-.05, 1.05, -.12, 1.12, -.012, -.002, "lamp_house")
    for i in range(7):
        for j in range(2):
            prism((i + .10) / 7, (i + .90) / 7, (j + .07) / 2, (j + .93) / 2, -.002, .004, "tail")


def wiper(sh, soup):
    """ワイパー（左右 1 本ずつ）。軸は窓の下の両端の近く、ブレードは窓の外寄りに縦に止まる [写真 c12]"""
    w = S.WIPER

    def on(d, y, h=0.0):
        q = sh.top([(d, y)])
        return sh.pos(q)[0] + sh.nor(q)[0] * h, sh.nor(q)[0]

    def path(pts, hs, m):
        """曲面の上の折れ線をなめらかにつなぐ"""
        k, g = np.linspace(0, 1, len(pts)), np.linspace(0, 1, m)
        d, y = (np.interp(g, k, [p[i] for p in pts]) for i in (0, 1))
        r = [on(a, b, h) for a, b, h in zip(d, y, np.interp(g, k, hs))]
        return np.array([a for a, _ in r]), np.array([n for _, n in r])
    pv = w["pivot"]
    p, n = on(*pv)
    lathe(soup, p, n, [(.046, -.004), (.044, .012), (.034, .026), (.030, .044), (.022, .054), (0, .058)], "black_plastic", 24)
    disc(soup, p + n * .056, n, .012, "alu", 10, .008, .003)
    # 洗浄液の管: 軸の足もとから車体の中心へ
    q, nq = path([(pv[0] - .035, pv[1] + .03), (pv[0] - .075, pv[1] - .06), (w["hose"][0] + .02, w["hose"][1] + .10), w["hose"]], [.012, .020, .018, .004], 16)
    tube(soup, q, .0055, "black_plastic", 6)
    disc(soup, q[-1], nq[-1], .011, "black_plastic", 10, .010, .003)
    q, _ = path([(pv[0] + .01, pv[1] - .03), w["hose"]], [.02, .012], 8)
    tube(soup, q, .0055, "black_plastic", 6)
    # 腕: 根元が太く、ひじへ向けて細くなる
    way, nn = path([pv, (.5 * (pv[0] + w["elbow"][0]), .5 * (pv[1] + w["elbow"][1]) + .004), w["elbow"]], [.050, .058, .040], 13)
    e = unit(np.gradient(way, axis=0))
    sd = unit(np.cross(nn, e))
    k = np.linspace(0, 1, 13)
    wd, th = (np.interp(k, [0, .12, .55, .7, 1], v)[:, None] for v in ([.018, .021, .016, .011, .009], [.012, .011, .010, .007, .006]))
    A, B, C, D = way - sd * wd - nn * th, way - sd * wd * .7 + nn * th, way + sd * wd * .7 + nn * th, way + sd * wd - nn * th
    for u, v, m in ((A, B, -sd + nn * .3), (B, C, nn), (C, D, sd + nn * .3), (D, A, -nn)):
        soup.quads(u, v, unit(m), None, "black_plastic")
    # ブレード
    P, N = path([w["heel"], (.5 * (w["heel"][0] + w["elbow"][0]) + .03, w["elbow"][1] - .002), (w["elbow"][0] + .14, .684), w["tip"]], [0, 0, 0, 0], 34)
    g = np.linspace(0, 1, 34)
    tube(soup, P + N * (.018 + .008 * np.sin(np.pi * g))[:, None], .0065, "black_plastic", 6)
    e = unit(np.gradient(P, axis=0))
    sd = np.cross(N, e)
    for a in (1, -1):
        soup.quads(P + N * .018 + sd * .004 * a, P + N * .002 + sd * .0015 * a, sd * a, None, "rubber")
    for a in (3, 11, 22, 30):
        box(soup, P[a] + N[a] * .021, [e[a], sd[a], N[a]], (.028, .008, .007), "black_plastic", .003)
    m = int(np.argmin(np.linalg.norm(P - way[-1], axis=1)))
    box(soup, .5 * (P[m] + N[m] * .028 + way[-1]), [e[m], sd[m], N[m]], (.045, .014, .012), "black_plastic", .005)


def plow(b, soup):
    """先頭の下: 上から見て V 字に開く平らな排障板と、その外側の白い側板。側板の前の縁は、内へ巻き込む三日月形の丸い縁になり、
    そこから排障板の外の端へつながる [写真 n1 = c12 の拡大]"""
    sh, p = b.sh, S.PLOW
    # 排障板
    f = lambda y, z, off=0.0: np.stack([X(p["tip"] + p["slope"] * y + off), y, np.broadcast_to(z, np.shape(y))], -1)
    n = unit([1.0, 1 / p["slope"], 0])
    n = unit([p["slope"] ** -1, 1.0, 0]) if n[0] < n[1] else n
    n = unit(np.cross(f(np.array(1.0), 0.0) - f(np.array(0.0), 0.0), UP))
    n *= np.sign(n[0])
    y = np.linspace(0, p["end"], 30)
    low = np.interp(y, [0, .25, 1.0], [p["tip_low"], p["low"], p["low"] - .002])
    ze = .485                                                                                  # 板の上の縁。その上は 4 cm 引っ込む
    A, B, C, D = f(y, low), f(y, ze), f(y, ze + .012, .045), f(y, p["top"], .045)
    for a, c, m in ((A, B, n), (B, C, unit(UP * 2 + n)), (C, D, n)):
        soup.quads(a, c, m, None, "plow")
    soup.quads(A, f(y, low, .06), -UP, None, "plow")
    soup.quads(f(y, low, .06), f(y, p["top"], .06), -n, None, "under_dark")
    tube(soup, [f(np.array(0.0), z) + [.0005, 0, 0] for z in (p["tip_low"], ze)], .0025, "gap", 6)
    t = unit(f(np.array(1.0), 0.0) - f(np.array(0.0), 0.0))
    for v in p["seams"]:
        q = np.array([f(np.array(v), z) + n * .0008 for z in (p["low"] + .001, ze - .001)])
        soup.quads(q - t * .002, q + t * .002, n, None, "gap")
    for v, z in p["holes"]:
        c, r = f(np.array(v), z), p["hole_r"]
        lathe(soup, c, n, [(r + .006, .0002), (r + .004, .003), (r, .003), (r - .001, .0010)], "plow", 18)
        disc(soup, c + n * .0009, n, r, "under_dark", 18)
        disc(soup, c + n * .001, n, r * .45, "bolt", 6, .004)
    # 側板。上の縁はカバーの下縁から 7 mm 離れる
    k = S.CHEEK
    lip = b.loops["lip"]
    L = sh.pos(lip)
    dl = X(L[:, 0])

    def edge(d, z):
        i = int(np.argmin(np.hypot(dl - d, L[:, 2] - z)))
        return L[i] * [1, 1, 1] + [0, -.002, -.009]
    a, d = edge(*k["front"][0][:2]), edge(*k["front"][1][:2])
    c = edge(*k["rear"][0][:2])
    top = [L[i] + [0, -.002, -.009] for i in range(len(L)) if S.LIP[1][0] + .03 < dl[i] < S.LIP[2][0] - .03 and L[i, 2] > .5]
    o, q = xyz(k["lip_out"]), xyz(k["lip_in"])
    o[0] = q[0] = d
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(o, axis=0), axis=1))])
    g = np.linspace(0, 1, 28)
    smooth = lambda v: np.stack([np.interp(g, s / s[-1], v[:, i]) for i in range(3)], 1)
    for _ in range(1):
        o, q = smooth(o), smooth(q)
    for v in (o, q):                                                                            # 折れ線の角をならす
        for _ in range(3):
            v[1:-1] = .25 * v[:-2] + .5 * v[1:-1] + .25 * v[2:]
    panel = np.vstack([[a], top, [c], o[::-1]])
    m = unit(np.cross(c - a, d - a))
    m *= np.sign(m[1])
    back = lambda v: v - m * .022
    soup.polygon(panel, m, None, "white")
    soup.polygon(back(panel), -m, None, "under_dark")
    rim = np.vstack([[d], [a], top, [c], o[-1:]])
    e = unit(np.cross(np.gradient(rim, axis=0), m))
    e *= np.sign(np.sum(e * (rim - panel.mean(0)), 1))[:, None]
    soup.quads(rim, back(rim), e, None, "white")
    # 前の丸い縁: 外の線から内の線へ、前へふくらみながら巻き込む
    v = np.linspace(0, 1, 11)[:, None, None]
    bulge = np.linalg.norm(o - q, axis=1)[None, :, None] * np.array([.30, 0, -.10])
    G = o[None] * (1 - v) + q[None] * v + bulge * 4 * v * (1 - v)
    N = unit(np.cross(np.gradient(G, axis=0), np.gradient(G, axis=1) + 1e-9))
    N *= np.sign(N[5, 14] @ np.array([1.0, .3, -.2]))
    N = np.where(np.linalg.norm(N, axis=-1, keepdims=True) > .5, N, m)
    i, j = [w.ravel() for w in np.mgrid[0:G.shape[0] - 1, 0:G.shape[1] - 1]]
    for t3 in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        soup.add(np.stack([G[i + u, j + w] for u, w in t3], 1), np.stack([N[i + u, j + w] for u, w in t3], 1), None, "white")
    r = np.vstack([q[-1:], q[-1:] + [-.30, .10, 0], q[-1:] + [-.30, .10, .30], q[len(q) // 2:len(q) // 2 + 1] + [-.20, .03, 0]])
    soup.quads(q, q + [-.16, .02, .02], unit([.3, -1, -.3]), None, "white")
    # 板の上と後ろの、暗い覆い（下や切り欠きからのぞいたときに車内が見えないように）
    ys = np.linspace(.002, 1.0, 16)
    h = sh.pos(sh.front(np.stack([ys, ys * 0 + p["top"]], 1)), -.05)
    h[:, 1] = ys
    soup.quads(h, f(ys, p["top"], .05), -UP, None, "under_dark")
    ds = np.linspace(p["tip"] + p["slope"] * .0, 3.24, 14)
    yo = sh.pos(sh.side(np.stack([ds, ds * 0 + .64], 1)))[:, 1] - .035
    yi = np.clip((ds - p["tip"] - .06) / p["slope"], 0, None)
    W = np.stack([X(ds), np.minimum(yo, yi), ds * 0 + .62], 1)
    soup.quads(W * [1, 0, 1], W, -UP, None, "under_dark")
    ds = np.linspace(2.0, 3.24, 10)
    yo = sh.pos(sh.side(np.stack([ds, ds * 0 + .60], 1)))[:, 1] - .032
    W = np.stack([X(ds), yo, ds * 0 + .60], 1)
    soup.quads(W * [1, .6, 1], W, -UP, None, "under_dark")


def antenna(soup):
    """屋根の後ろ寄りの、薄い板のアンテナ [写真 c09・c12]"""
    d, z0 = S.ANTENNA[S.KIND], S.HEIGHT - .01
    p = round_corners([(d, z0), (d + .20, z0 + .30), (d + .30, z0 + .385), (d + .86, z0 + .385), (d + .84, z0 + .315), (d + .60, z0 + .20), (d + .56, z0)], [.01, .10, .05, .02, .02, .10, .01], 6)
    t = .017
    c = p.mean(0)
    e = unit(np.roll(p, -1, 0) - np.roll(p, 1, 0))
    m = np.stack([e[:, 1], -e[:, 0]], 1)
    m *= np.sign(np.sum(m * (p - c), 1).mean())
    q = p - m * .006
    pt = lambda v, y: np.stack([X(v[:, 0]), np.full(len(v), y), v[:, 1]], 1)
    nn = np.stack([-m[:, 0], m[:, 0] * 0, m[:, 1]], 1)
    soup.quads(pt(p, 0), pt(p, t - .006), nn, None, "antenna", True)
    soup.quads(pt(p, t - .006), pt(q, t), unit(nn + [0, 1, 0]), None, "antenna", True)
    soup.polygon(pt(q, t), [0, 1, 0], None, "antenna")
    box(soup, (X(d + .28), 0, S.HEIGHT + .004), EYE, (.34, .07, .010), "roof", .004)


# ---- 側面 -----------------------------------------------------------------------
def strip(sh, soup, line, h, out, mat):
    """側面の線 (d, z) に沿った細長い張り出し"""
    p = np.asarray(line, float)
    a, b = sh.side(p - [0, h / 2]), sh.side(p + [0, h / 2])
    n = sh.nor(a)
    A, B = sh.pos(a), sh.pos(b)
    soup.quads(A + n * out, B + n * out * .8, n, None, mat)
    soup.quads(B, B + n * out * .8, UP, None, mat)
    soup.quads(A, A + n * out, -UP, None, mat)
    for k, s in ((0, 1), (-1, -1)):
        soup.quads(np.array([A[k], B[k]]), np.array([A[k] + n[k] * out, B[k] + n[k] * out * .8]), [s, 0, 0], None, mat)


def bump(sh, soup, o, prof, mat):
    """外板から盛り上がる覆い。o = 外周 (t, q)、prof = [(内側への寄り, 高さ)]"""
    rows = []
    for w, h in prof:
        q = sh.shift(o, w) if w else o
        rows.append(sh.pos(q) + sh.nor(q) * h)
    c = np.mean(rows[0], 0)
    nb = sh.nor(o)
    for i, (a, b) in enumerate(zip(rows[:-1], rows[1:])):
        e = unit(a - c - nb * np.sum((a - c) * nb, 1)[:, None])
        dw, dh = prof[i + 1][0] - prof[i][0], prof[i + 1][1] - prof[i][1]
        soup.quads(a, b, unit(e * dh + nb * dw), None, mat, True)
    soup.polygon(rows[-1], nb.mean(0), None, mat)


def side(sh, soup, b):
    st = S.STYLE
    drips = [(q["c"] - .475, q["c"] + .475, S.DRIP_Z) for q in st["doors"]] + ([S.CREW_DRIP] if S.HEAD else [])
    for d0, d1, z in drips:                                                                   # 雨どい: 両端の丸い細い棒
        g = np.linspace(d0, d1, 7)
        q = sh.side(np.stack([g, g * 0 + z], 1))
        strip(sh, soup, np.stack([g, g * 0 + z], 1), .012, .013, "drip")
        bolts(sh, soup, q[[0, -1]], .006, "drip", .009)
    for q in st["doors"]:
        x0, x1, z0, z1 = q["box"][:4]
        strip(sh, soup, [(x0 + .02, z0 - .024), (x1 - .02, z0 - .024)], .044, .006, "sill")           # 敷居の板
        o = sh.side(resample(rrect(x0 + .06, x1 - .06, z1 + .030, z1 + .082, .010, 3), .10, True))     # 上の点検ふた
        bump(sh, soup, o, [(0, 0), (0, .004), (.004, .006)], "white")
    if S.HEAD:                                                                                # 乗務員扉の後ろの握り棒: 溝の中に立つ
        x0, x1, z0, z1 = S.CREW_SLOT
        z = np.linspace(z0 + .012, z1 - .012, 12)
        q = sh.side(np.stack([z * 0 + .5 * (x0 + x1), z], 1))
        tube(soup, sh.pos(q, -.016), .0115, "alu", 12)
        for a in (0, 5, -1):
            p, n = sh.pos(q[[a]], -.016)[0], sh.nor(q[[a]])[0]
            tube(soup, [p, p - n * .026], .007, "alu", 8)
        q = sh.side([(7.56, 2.10)])                                                          # 扉の取っ手
        p, n = sh.pos(q, -S.CREW_DEEP)[0], sh.nor(q)[0]
        box(soup, p + n * .003, [unit(np.cross(n, UP)), UP, n], (.022, .060, .004), "alu", .002)
    # 車側灯
    q = sh.side([(st["lamp"], S.SIDE_LAMP_Z)])
    p, n = sh.pos(q)[0], sh.nor(q)[0]
    lathe(soup, p, n, [(.032, 0), (.032, .006), (.027, .010)], "gasket", 20)
    lathe(soup, p, n, [(.026, .008), (.024, .015), (.016, .021), (0, .024)], "side_lamp", 20)
    z0, z1 = S.COVER_Z                                                                        # 点検ふたの四隅のボルト
    for c in st["covers"]:
        bolts(sh, soup, sh.side([(a, e) for a in (c - .13, c + .13) for e in (z0 + .045, z1 - .045)]), .010, h=.004)
    # 車体とスカートのすき間の中の取り付けボルト
    x0, x1 = b.gaps()
    q = sh.side([(d, .5 * sum(S.GROOVE_Z)) for d in np.arange(x0 + .15, x1 - .05, .30)])
    for p, n in zip(sh.pos(q, -.026), sh.nor(q)):
        disc(soup, p, n, .012, "bolt", 8, .012, .002)
    # スカートの継ぎ目の両脇と、下端の縁のボルト
    lou = lambda d: any(a - .10 < d < c + .10 for a, c in b.S["louvers"])
    for a in b.S["seams"]:
        for e in (-.055, .055):
            if b.arch(a + e) == 0 and not lou(a + e):
                bolts(sh, soup, sh.side([(a + e, z) for z in (.690, .300)]), .008, h=.003)
    q = [d for d in np.arange(6.95 if S.HEAD else S.D0 + .15, S.D_END - .1, .30) if b.arch(d) == 0]
    bolts(sh, soup, sh.side([(d, S.FLANGE_Z) for d in q]), .008, h=.003)
    w, e, z0, z1 = S.BOGIE_COVER                                                              # 台車の開口の上の、台形の覆い
    for c in S.BOGIE_D:
        o = sh.side(resample(round_corners([(c - w, z0 + .055), (c + w, z0 + .055), (c + w - e, z1), (c - w + e, z1)], .02, 4), .08, True))
        bump(sh, soup, o, [(0, 0), (.004, .012), (.010, .016)], "white")
        bolts(sh, soup, sh.side([(c + g * (w - e - .05), z1 - .030) for g in (-1, 0, 1)]), .009, h=.020)


# ---- 台車の空間 -------------------------------------------------------------------
def wells(sh, soup, b):
    zc = 1.09
    for d0, d1, c in b.wells:
        P = sh.pos(c, -.03)
        Q = P.copy()
        Q[:, 2] = zc
        soup.quads(P, Q, [0, -1, 0], None, "under_dark")
        A = Q.copy()
        A[:, 1] = 0
        soup.quads(Q, A, [0, 0, -1], None, "under_dark")
        for d, s in ((d0, -1), (d1, 1)):
            # 端の壁。外板に近い縁は斜めに逃がす（外板のすぐ裏に、真横を向く薄い縁を残さない）
            z = np.linspace(.28, zc, 10)
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.18)
            o = sh.pos(sh.side(np.stack([z * 0 + d + s * .15, z], 1)), -.03)
            soup.polygon(np.vstack([[(X(d), 0, .24), (X(d), 1.1, .24)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")
            soup.quads(e, o, [s, -1, 0], None, "under_dark")
            soup.polygon(np.array([e[-1], o[-1], [X(d), o[-1, 1], zc]]), [0, 0, -1], None, "under_dark")


# ---- 連結面 ----------------------------------------------------------------------
# 連結面までは 0.17 m [写真 c09]。どの車端も同じ形にして、メッシュを共有する
GANG = (.40, 1.300, 3.200)                                 # 貫通口の半幅、下端、上端 [推]
Z_BLACK = 1.000                                            # 幌の色が変わる高さ [写真 c09]


def outline(sh, off, z0, n=160):
    """後端の半断面（屋根の中心から高さ z0 まで）。off だけ内側"""
    q = np.stack([np.full(n, S.D_END), np.linspace(0, 1.06, n)], 1)
    P, N = sh.pos(q), sh.nor(q)
    k = np.where(P[:, 2] >= z0)[0][-1]
    f = (P[k, 2] - z0) / (P[k, 2] - P[k + 1, 2])
    P = np.vstack([P[:k + 1], P[k] + (P[k + 1] - P[k]) * f])
    N = np.vstack([N[:k + 1], N[k]])
    N[-1] = [0, 1, 0]
    P = P - N * off
    P[0, 1] = 0
    return P[:, 1:], N


def bellows(sh, soup):
    """車体の間の幌。車体より 6 cm ほど奥まった蛇腹で、上は淡い色、床より下は黒。屋根の上に濃い色の輪がかかる [写真 c09・c16・t2]"""
    xe, xf = X(S.D_END), X(S.LENGTH)
    for z0, z1, mat, off in ((Z_BLACK, None, "hood", .060), (.34, Z_BLACK, "hood_low", .095)):
        o, N = outline(sh, 0, z0, 220)
        if z1:
            k = o[:, 1] <= z1 + .01
            o, N = o[k], N[k]
        o, N = o[::2], unit(N[::2, 1:])
        g = np.linspace(0, 1, 13)
        for i, (a, b_) in enumerate(zip(g[:-1], g[1:])):
            w = [off + .026 * (j % 2) for j in (i, i + 1)]
            A, B = (np.c_[np.full(len(o), xe + (xf - xe) * t), o - N * v] for t, v in ((a, w[0]), (b_, w[1])))
            s = .8 if i % 2 else -.8
            soup.quads(A, B, unit(np.c_[np.full(len(o), s), N]), None, mat)
    # 屋根の中央の、橙色の部分
    o, N = outline(sh, .056, 3.0, 220)
    k = o[:, 0] < .52
    P, n2 = o[k][::4], unit(N[k][::4, 1:])
    for a, b_ in ((.10, .30), (.42, .60), (.74, .92)):
        A, B = (np.c_[np.full(len(P), xe + (xf - xe) * t), P] for t in (a, b_))
        soup.quads(A, B, np.c_[np.zeros(len(P)), n2], None, "hood_orange")
    # 屋根をまたぐ輪
    o, N = outline(sh, -.012, 2.95, 200)
    tube(soup, np.c_[np.full(len(o[::5]), xe - .055), o[::5]], .020, "duct", 10)


def end(sh, soup, full):
    """妻面: 白い妻板、貫通口と扉"""
    xe, xf = X(S.D_END), X(S.LENGTH)
    hw, g0, g1 = GANG
    o, _ = outline(sh, .0, .34)
    path = np.vstack([o[::3], o[-1:], [(0, .34), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    soup.polygon(np.c_[np.full(len(path), xe + .002), path], [-1, 0, 0], None, "end_white")
    q = sh.pos(np.stack([np.full(24, S.D_END), np.linspace(.97, QE, 24)], 1))
    k = q[:, 2] <= .345
    soup.polygon(np.vstack([q[k], [(xe, 0, .345)]]) + [.004, 0, 0], [-1, 0, 0], None, "under_dark")

    def loop(off, r, x):
        q = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(q), x), q]
    c = np.array([0, 0, .5 * (g0 + g1)])
    for a, b_, mat in ((loop(0, .04, xf), loop(0, .04, xe + .30), "hood_in"),):                # 通路の内側
        full.quads(a, b_, unit((c - a) * [0, 1, 1]), None, mat, True)
    full.polygon(np.array([(xe + .30, -hw, g0), (xe + .30, hw, g0), (xe + .30, hw, g1), (xe + .30, -hw, g1)]), [-1, 0, 0], None, "end_white")
    box(full, (.5 * (xe + .30 + xf), 0, g0 + .004), EYE, (.5 * (xe + .30 - xf), hw, .004), "alu")


def coupler(coll, M):
    """密着連結器。原点 = 連結面の中心、-X を向く。黒い幌の奥で、ほとんど見えない [推]"""
    z = .93
    return [bl.box("head", coll, (.30, .36, .34), (.15, 0, z), M["coupling"], .018, 2),
            bl.box("neck", coll, (.75, .20, .22), (.62, 0, z), M["steel_dark"], .02, 2)]


def end_gear(sh):
    """車端に付く部品すべて。原点 = 連結面の中心・レール上面、車両は +X 側にある"""
    half, full = Soup(), Soup()
    bellows(sh, half)
    end(sh, half, full)
    out = half.merge(half.mirrored()).merge(full)
    out.P = [p - [X(S.LENGTH), 0, 0] for p in out.P]
    return out


# ---- 文字 -----------------------------------------------------------------------
def put(soup, P, N, uv, m, n):
    """格子点 (m+1) x (n+1) を画像つきの面にする"""
    w = n + 1
    i, j = [k.ravel() for k in np.mgrid[0:m, 0:n]]
    for tri in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        k = np.stack([(i + s) * w + j + t for s, t in tri], 1)
        soup.add(P[k], N[k], uv[k], "mark")


def decal(sh, soup, name, d0, d1, z0, z1, right, off=.0013, n=(1, 1)):
    """側面に貼る文字。right=True は右側面 (y < 0)。外から見て正しく読める向き"""
    u0, v0, u1, v1 = T.rect_uv(name)
    D, Z = np.meshgrid(np.linspace(d0, d1, n[0] + 1), np.linspace(z0, z1, n[1] + 1), indexing="ij")
    q = sh.side(np.stack([D.ravel(), Z.ravel()], 1))
    P, N = sh.pos(q) + sh.nor(q) * off, sh.nor(q)
    a = (D.ravel() - d0) / (d1 - d0)
    if right:                                              # 右側面では後ろが左
        a, P, N = 1 - a, P * [1, -1, 1], N * [1, -1, 1]
    put(soup, P, N, np.stack([u0 + (u1 - u0) * a, v0 + (v1 - v0) * (Z.ravel() - z0) / (z1 - z0)], 1), *n)


def decals(sh):
    """選ばれている車両の文字"""
    s, c = Soup(), S.STYLE["mark"]
    w = T.MARK_W * len(S.CAR["form"])
    for side in "LR":
        decal(sh, s, f"mark{S.NO}", c - w / 2, c + w / 2, *S.CAR_MARK_Z, side == "R")
    if S.HEAD:                                                                              # 前面窓の内側の編成番号（車の右上）
        u0, v0, u1, v1 = T.rect_uv("unit_front")
        (da, ya), (db, yb), h = S.UNIT_MARK
        a, b = np.meshgrid(np.linspace(0, 1, 13), np.linspace(-.5, .5, 5), indexing="ij")
        a, b = a.ravel(), b.ravel()
        q = sh.top(np.stack([da + (db - da) * a - .030 * np.sin(np.pi * a) + b * h, ya + (yb - ya) * a], 1))
        P, N = (sh.pos(q) - sh.nor(q) * .0006) * [1, -1, 1], sh.nor(q) * [1, -1, 1]
        put(s, P, N, np.stack([u0 + (u1 - u0) * a, v0 + (v1 - v0) * (b + .5)], 1), 12, 4)
    return s


def fittings(bl_, br):
    """1 両の外装の部品（車端の部品と屋根上の機器を除く）。bl_, br = 左右の Builder"""
    sh, out = bl_.sh, Soup()
    for b in (bl_, br):
        half = Soup()
        side(sh, half, b)
        wells(sh, half, b)
        out.merge(half if b.side == "L" else half.mirrored())
    if S.HEAD:
        half = Soup()
        lamps(bl_, half)
        plow(bl_, half)
        wiper(sh, half)
        antenna(half)
        out.merge(half).merge(half.mirrored())
    return out
