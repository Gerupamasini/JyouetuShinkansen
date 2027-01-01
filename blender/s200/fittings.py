"""200 系の外装の部品: 灯火の中、鼻先のつまみ、ワイパー、手すり、水切り、吸い込み口の羽根、ボルト、車端、文字。

位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。e2/details.py の基本の形を使う。
"""
import math

import numpy as np

import hull
import skirt
import spec as S
import textures as T
from common import e2
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import Soup, inside, resample, round_corners, rrect, unit

D = e2("details")
bolts, strip, bump, put = D.bolts, D.strip, D.bump, D.put
coupler = D.coupler
X = lambda d: S.X_TIP - d


def col():
    """裾から下の色"""
    return "blue" if S.NEW else "green14"


def base():
    return "white" if S.NEW else "cream"


def paint_at(sh, d, z):
    """側面の点の塗り色"""
    if z > S.ROOF_Z:
        return "roof"
    if S.NEW:
        t, b = (float(hull.line(n, d if S.HEAD else 9.0)) for n in ("band_top", "band_bottom"))
        return "white" if z > t else "line" if z > b else "blue"
    if z < float(hull.line("hem", d if S.HEAD else 9.0)):
        return "green14"
    if S.HEAD and d < 4.4:
        p = e2("body").spline(S.BLOB, .05)
        return "green14" if inside(np.vstack([p, [(4.4, S.BAND[1])], [(4.4, S.BAND[0])]]), np.array([(d, z)]))[0] else "cream"
    return "green14" if S.BAND[0] < z < S.BAND[1] or S.ROOF_LINE < z else "cream"


# ---- 先頭部 -----------------------------------------------------------------------
def pill(sh, soup, p0, p1, w, h, mat, n=10):
    """面の上に盛り上がる、両端の丸い棒。p = (d, z)"""
    p0, p1 = np.array(p0), np.array(p1)
    P = sh.pos(sh.side([p0, p1]))
    L = np.linalg.norm(P[1] - P[0])
    k = L / np.linalg.norm(p1 - p0)
    e = unit(p1 - p0)
    f = np.array([-e[1], e[0]])
    o = rrect(0, L, -w / 2, w / 2, w * .48, 7)
    rows = []
    for s, q in ((1.0, 0), (1.0, h * .45), (.93, h * .80), (.72, h * .97), (.40, h)):
        v = np.array([L / 2, 0]) + (o - [L / 2, 0]) * [1 - (1 - s) * w / L, s]
        g = sh.side(p0 + v[:, :1] / k * e + v[:, 1:] * f)
        rows.append(sh.pos(g) + sh.nor(g) * q)
    nb = sh.nor(sh.side([.5 * (p0 + p1)]))[0]
    c = rows[0].mean(0)
    N = []
    for i, r in enumerate(rows):
        out = unit((r - c) - nb * ((r - c) @ nb)[:, None])
        t = (0, .15, .6, 1.2, 9)[i]
        N.append(unit(out + nb * t))
    for a, b, na, nc in zip(rows[:-1], rows[1:], N[:-1], N[1:]):
        m = len(a)
        i, j = np.arange(m), (np.arange(m) + 1) % m
        soup.add(np.stack([a[i], a[j], b[j]], 1), np.stack([na[i], na[j], nc[j]], 1), None, mat)
        soup.add(np.stack([a[i], b[j], b[i]], 1), np.stack([na[i], nc[j], nc[i]], 1), None, mat)
    soup.polygon(rows[-1], nb, None, mat)


def nose(b, soup):
    """鼻先のカバーを外すときのつまみ、鍵の軸、警笛の吸い込み口の羽根とねじ"""
    sh = b.sh
    for p0, p1, w in S.KNOB:
        pill(sh, soup, p0, p1, w, .026, paint_at(sh, .28, p0[1]))
    c, n = b.loops["notch"]
    disc(soup, c, n, .013, "frame_metal" if not S.NEW else "bolt", 12, .020, .003)
    m = "slat" if S.NEW else "cream"                          # 更新車の羽根は塗っていない金属 [写真 B]
    z0, z1 = S.HORN["z"]
    for d0, d1, _r in S.HORN["holes"]:
        k = S.HORN["slats"]
        g = np.linspace(z0, z1, k + 1)
        for a, c in zip(g[:-1], g[1:]):
            h = c - a
            d = np.linspace(d0 + .002, d1 - .002, 6)
            row = lambda z, off: sh.pos(sh.side(np.stack([d, d * 0 + z], 1)), off)
            A, B_, C = row(a + .16 * h, .000), row(a + .62 * h, .001), row(a + .95 * h, -.022)
            nn = sh.nor(sh.side(np.stack([d, d * 0 + a + .4 * h], 1)))
            soup.quads(A, B_, nn, None, m)
            soup.quads(B_, C, unit(nn * .5 + UP), None, m)
            soup.quads(A, row(a + .10 * h, -.018), -UP, None, m)
    a, c, z0, z1, _r = S.HORN["plate"]
    q = [(a + .016, .5 * (z0 + z1)), (c - .016, .5 * (z0 + z1)), *[(d, z) for d in (a + .085, c - .095) for z in (z0 + .014, z1 - .014)]]
    bolts(sh, soup, sh.side(q), .0065, b.horn_mat(), .0015)
    q = sh.top(resample(b.loops["hatch"], .03))
    P, N = sh.pos(q), sh.nor(q)
    tube(soup, P - N * .002, .0062, base(), 8)
    (d0, y0), (d1, y1) = S.HATCH
    q = [(d, y0 - .022) for d in np.linspace(d0 + .05, d1 - .05, 9)] + [(d, y) for d in (d0 + .022, d1 - .022) for y in np.linspace(.08, y0 - .10, 5)]
    bolts(sh, soup, sh.top(q), .0055, base(), .0012)


def wipers_o(b, soup):
    """登場時: 片側 2 本。窓の下の枠に軸があり、ブレードは下の縁に沿って外側へ寝る [写真 D・F・K]"""
    P = b.loops["pane_front"]
    o, u, v, n = P["origin"], P["u"], P["v"], P["n"]
    v = v if v[2] > 0 else -v
    at = lambda s, t, h: o + u * s + v * t + n * h
    W = S.O_FRAME
    for s in S.O_WIPER_S:
        c = at(s, W["low"] * .45, .003)
        lathe(soup, c, n, [(.034, 0), (.034, .010), (.027, .022), (.025, .040), (.014, .050), (0, .052)], "wiper_base", 18)
        lathe(soup, c + n * .014, n, [(.046, 0), (.046, .006), (.036, .010)], "wiper_base", 18)
        # 平行な 2 本の腕
        e = at(s + .30, W["low"] + .075, .030)
        for k, r in ((0.0, .0062), (.030, .0042)):
            way = np.array([c + n * .036 + v * k * .6, at(s + .05, W["low"] + .030 + k, .046), at(s + .16, W["low"] + .070 + k * .8, .042), e + v * k * .3])
            tube(soup, e2("body").spline(way, .03), r, "steel_dark", 8)
        g = np.linspace(0, 1, 22)
        A = np.array([at(s + .06 + .46 * x, W["low"] + .040 + .060 * x + .010 * math.sin(math.pi * x), .004) for x in g])
        tube(soup, A + n * (.016 + .012 * np.sin(np.pi * g))[:, None], .0045, "black_plastic", 6)
        t = unit(A[-1] - A[0])
        w = np.cross(n, t)
        for q in (1, -1):
            soup.quads(A + n * .016 + w * .0045 * q, A + n * .001 + w * .0018 * q, w * q, None, "rubber")
        for i in (3, 8, 13, 18):
            box(soup, A[i] + n * .018, [t, w, n], (.018, .007, .009), "black_plastic", .002)


def wipers_n(b, soup):
    """更新車: 片側 1 本。軸は窓の下の外寄り、平行な 2 本の腕とブレードが柱に沿って立つ [写真 A・B]"""
    sh, W = b.sh, S.N_WIPER

    def on(d, y, h=0.0):
        q = sh.top([(d, y)])
        return sh.pos(q)[0] + sh.nor(q)[0] * h, sh.nor(q)[0]
    (pd, py), (td, ty), (hd, hy) = W["pivot"], W["tip"], W["heel"]
    p, n = on(pd, py)
    lathe(soup, p, n, [(.050, 0), (.048, .012), (.036, .020), (.034, .044), (.020, .056), (0, .058)], "black_plastic", 18)
    g = np.linspace(0, 1, 14)
    jd, jy = hd + (td - hd) * .45, hy + (ty - hy) * .45
    for off, r in ((0.0, .0095), (.046, .0060)):
        way = [on(pd + (jd - pd) * a + .006 * off, py + (jy - py) * a - off * (1 - .45 * a), .050 - .012 * a + .020 * math.sin(math.pi * a))[0] for a in g]
        tube(soup, way, r, "black_plastic", 8)
    pn = [on(hd + (td - hd) * a, hy + (ty - hy) * a) for a in np.linspace(0, 1, 26)]
    P, N = np.array([a for a, _ in pn]), np.array([c for _, c in pn])
    g = np.linspace(0, 1, 26)
    tube(soup, P + N * (.018 + .014 * np.sin(np.pi * g))[:, None], .0065, "black_plastic", 6)
    e = unit(np.gradient(P, axis=0))
    w = np.cross(N, e)
    for q in (1, -1):
        soup.quads(P + N * .018 + w * .005 * q, P + N * .001 + w * .002 * q, w * q, None, "rubber")
    for a in (3, 9, 16, 22):
        box(soup, P[a] + N[a] * .020, [e[a], w[a], N[a]], (.024, .008, .009), "black_plastic", .002)
    box(soup, P[11] + N[11] * .036, [e[11], w[11], N[11]], (.050, .020, .010), "black_plastic", .004)


def top(b, soup, mid):
    """屋根の前の方: 窓の上の取っ手、窓枠のねじ、板アンテナ"""
    sh = b.sh
    for p, n in b.screws:
        disc(soup, p, n, .0062, "screw", 8, .0008)
    if not S.NEW:
        d, y, k = S.O_GRIP                                    # 軒の線に沿って横に寝た、コの字の取っ手 [写真 F・K]
        g = np.array([-.078, -.078, -.062, 0, .062, .078, .078])
        q = sh.top(np.stack([d + k * g, y + g], 1))
        up = sh.nor(sh.top([(d + .05, y)]))[0]
        P = sh.pos(q) + up * np.array([-.012, .022, .044, .050, .044, .022, -.012])[:, None]
        tube(soup, e2("body").spline(P, .010), .0088, base(), 10)
    d0, d1, h = S.ANTENNA
    z = float(sh.pos(sh.top([(.5 * (d0 + d1), 0)]))[0, 2])
    # 板アンテナ: 後ろへ傾いた台形の薄い板。上の縁から、細い棒が後ろへ伸びる [写真 B・F]
    prof = [(d0 + .01, -.02), (d0 + .19, h - .015), (d0 + .205, h), (d1 + .05, h), (d1 - .02, -.02)]
    tube(mid, [(X(d0 + .22), 0, z + h - .006), (X(d1 + .05), 0, z + h - .005), (X(d1 + .30), 0, z + h + .004)], np.array([.0095, .0085, .0045]), base(), 8)
    o = np.array([(X(d), 0, z + a) for d, a in prof])
    for s in (-1, 1):
        mid.polygon(o + [0, .010 * s, 0], [0, s, 0], None, base())
    q = np.roll(o, -1, 0)
    for a, c in zip(o, q):
        t = unit(c - a)
        nn = np.array([-t[2], 0, t[0]])
        nn = nn * np.sign(nn @ (.5 * (a + c) - o.mean(0)))
        mid.quads(np.array([a - [0, .010, 0], a + [0, .010, 0]]), np.array([c - [0, .010, 0], c + [0, .010, 0]]), nn, None, base())
    r = rrect(-(d1 - d0) / 2 - .05, (d1 - d0) / 2 + .03, -.060, .060, .058, 9)                 # 根元の黒い目地材の盛り上がり [写真 F]
    w = 1 + .10 * np.sin(np.arange(len(r)) * 2.3) + .05 * np.sin(np.arange(len(r)) * 5.1)
    A = np.c_[X(.5 * (d0 + d1)) + r[:, 0], r[:, 1] * w, np.full(len(r), z - .014)]
    B = np.c_[X(.5 * (d0 + d1)) + r[:, 0] * .96, r[:, 1] * w * .62, z + .012 * w]
    mid.quads(A, B, unit(np.c_[r, np.full(len(r), .05)]), None, "gasket", True)
    mid.polygon(B, UP, None, "gasket")
    g = np.linspace(0, 1, 30)                                 # 運転台の上の板の継ぎ目 [写真 F]
    q = sh.top(np.stack([g * 0 + 5.55, g * 1.25], 1))
    P, N = sh.pos(q), sh.nor(q)
    soup.quads(P + N * .001 + [.003, 0, 0], P + N * .001 - [.003, 0, 0], N, None, "seam")


def crew(sh, soup):
    """乗務員扉: 両脇の握り棒、上の水切り（両端が下がる）、足掛け、取っ手"""
    _, _, z0, z1 = S.CREW_SLOT
    for d in S.CREW_RAIL_D:
        z = np.array([z0, z0, *np.linspace(z0 + .03, z1 - .03, 8), z1, z1])
        o = np.array([-.03, .020, *[.030] * 8, .020, -.03])
        q = sh.side(np.stack([z * 0 + d, z], 1))
        tube(soup, sh.pos(q) + sh.nor(q) * o[:, None], .0125, "alu", 10)
    a, c, z0, z1, r = S.CREW_HOOD
    g = [(a, z0), *round_corners([(a, z0), (a, z1), (c, z1), (c, z0)], [1e-4, r, r, 1e-4], 8)[9:27], (c, z0)]
    q = sh.side(resample(np.array(g), .05))
    P, N = sh.pos(q), sh.nor(q)
    tube(soup, P + N * .009, .0135, "drip" if S.NEW else "cream", 8)
    x0, x1, z0, z1, _r = S.CREW_DOOR
    strip(sh, soup, [(x0 + .03, z0 - .012), (x1 - .03, z0 - .012)], .018, .010, "alu")
    x0, x1, z0, z1 = S.CREW_STEP
    strip(sh, soup, [(x0 - .012, z0 - .008), (x1 + .012, z0 - .008)], .012, .008, "alu")
    x0, x1, z0, z1 = S.CREW_HANDLE
    p, n = sh.pos(sh.side([(.5 * (x0 + x1), .5 * (z0 + z1))]))[0], sh.nor(sh.side([(.5 * (x0 + x1), .5 * (z0 + z1))]))[0]
    box(soup, p - n * (S.CREW_DEEP + .012), [[1, 0, 0], n, np.cross([1, 0, 0], n)], (.040, .007, .012), "alu", .003)
    w0, w1, v0, v1, _ = S.CREW_WIN
    bolts(sh, soup, sh.side([(d, z) for d in (w0 - .0, w1 + .0) for z in ()]).reshape(-1, 2), .004)


# ---- 側面 -----------------------------------------------------------------------
def louver(sh, soup, q):
    """雪切り室の吸い込み口の縦の羽根と、横の桟 3 本 [写真 B]"""
    x0, x1, z0, z1, r = q
    m = 15
    cuts = np.array([z0, *(v for v in S.BAND if z0 < v < z1 and not S.NEW), z1])
    tone = ["slat" if S.NEW else paint_at(sh, 9.0, .5 * (a + b)) for a, b in zip(cuts[:-1], cuts[1:])]
    g = np.linspace(x0 + .012, x1 - .012, m)
    for d in g:
        e = max(0.0, r - min(d - x0, x1 - d))
        dz = r - math.sqrt(max(r * r - e * e, 0))
        for a, b, mat in zip(cuts[:-1], cuts[1:], tone):
            z = np.linspace(max(a, z0 + dz), min(b, z1 - dz), 4)
            P = sh.side(np.stack([z * 0 + d, z], 1))
            A, N = sh.pos(P), sh.nor(P)
            t = np.array([.0062, 0, 0])
            soup.quads(A - N * .004 - t, A - N * .004 + t, N, None, mat)
            for s in (-1, 1):
                soup.quads(A - N * .004 + t * s, A - N * .040 + t * s, [s, 0, 0], None, mat)
    for k in (.25, .5, .75):
        z = z0 + (z1 - z0) * k
        strip(sh, soup, [(x0 + .002, z), (x1 - .002, z)], .012, .002, "slat" if S.NEW else paint_at(sh, 9.0, z))
    o = [(d, z) for d in (x0 - .03, x1 + .03) for z in np.linspace(z0 + .10, z1 - .10, 5)] + [(.5 * (x0 + x1) + s * .06, z) for s in (-1, 1) for z in (z0 - .028, z1 + .028)]
    bolts(sh, soup, sh.side(o), .0055, "bolt", .0015, 6)


def cover_plate(sh, soup, x0, x1, z0, z1, mat=None):
    """ねじ止めの薄いふた。細い線とねじだけを付ける"""
    c = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
    for a, b_ in zip(c, c[1:] + c[:1]):
        q = sh.side(resample(np.array([a, b_]), .3))
        P, N = sh.pos(q), sh.nor(q)
        t = unit(np.gradient(P, axis=0))
        w = np.cross(N, t) * .0022
        soup.quads(P + N * .0008 + w, P + N * .0008 - w, N, None, "line_dark")
    bolts(sh, soup, sh.side([(d, z) for d in (x0 + .035, x1 - .035) for z in (z0 + .035, z1 - .035)]), .007, "bolt", .002, 8)


def outline_ring(sh, soup, box, out, w, mat):
    """扉の縁に沿う細い金属の線"""
    x0, x1, z0, z1, r = box[:5]
    q, p = (rrect(x0 - e, x1 + e, z0 - e, z1 + e, r + e, 7) for e in (out, out + w))
    k = np.maximum(1, np.ceil(np.linalg.norm(np.roll(q, -1, 0) - q, axis=1) / .12)).astype(int)
    q, p = (np.vstack([v[i] + (v[(i + 1) % len(v)] - v[i]) * np.arange(k[i])[:, None] / k[i] for i in range(len(v))]) for v in (q, p))
    A, B = sh.side(q), sh.side(p)
    soup.quads(sh.pos(A, .0016), sh.pos(B, .0016), sh.nor(A), None, mat, True)


def side(sh, soup, b):
    st = S.STYLE
    if S.HEAD:
        crew(sh, soup)
        cover_plate(sh, soup, 5.68, 6.22, 1.36, 1.67)
    for q in st["doors"]:
        x0, x1, z0, z1 = q["box"][:4]
        f = q["frame"]
        strip(sh, soup, [(x0 + .05, z0 - f * .45), (x1 - .05, z0 - f * .45)], .030, .006, "alu")                 # 敷居
        n = 9                                                                                                        # 額縁のねじ
        z = np.linspace(z0 + .05, z1 - .05, n)
        bolts(sh, soup, sh.side([(d, v) for d in (x0 - f - .012, x1 + f + .012) for v in z]), .0048, "bolt", .001, 6)
        g = np.linspace(x0 - f - .03, x1 + f + .03, 7)
        strip(sh, soup, np.stack([g, g * 0 + z1 + f + .016], 1), .012, .014, "drip" if S.NEW else "cream")
    for q in b.loops.get("louver", []):
        louver(sh, soup, q)
        c = .5 * (q[0] + q[1])
        cover_plate(sh, soup, c - .355, c + .355, 1.55, 2.00)
    for c in b.S["small_lou"]:                                                                                       # 小さな吸気口の羽根
        x0, x1 = c - .5 * S.SMALL_W + .024, c + .5 * S.SMALL_W - .024
        for z in np.linspace(S.SMALL_Z[0] + .032, S.SMALL_Z[1] - .032, 4):
            A, B_ = sh.side([(x0, z - .006), (x1, z - .006)]), sh.side([(x0, z + .006), (x1, z + .006)])
            soup.quads(sh.pos(A) - sh.nor(A) * .001, sh.pos(B_) - sh.nor(B_) * .012, unit(sh.nor(A) + UP * .7), None, "slat" if S.NEW else "cream")
    p, n, _, _ = D.frame(sh, sh.side([(st["lamp"], S.SIDE_LAMP_Z)]))                                               # 車側灯
    lathe(soup, p, n, [(.032, 0), (.032, .006), (.026, .010)], "gasket", 18)
    lathe(soup, p, n, [(.025, .008), (.023, .018), (.014, .026), (0, .028)], "side_lamp", 18)
    hem = lambda d: float(hull.line("hem", d if S.HEAD else 9.0))
    arch = lambda d: any(a[0][0] - .06 < d < a[-1][0] + .06 for a in b.S["arches"])
    busy = lambda d: any(a - .05 < d < c + .05 for a, c in [*b.S["louvers"], *b.S["panels"]])
    z0, z1 = S.BOLT_Z[1], S.BOLT_Z[0]
    d = np.arange(1.95 if S.HEAD else S.D0 + .15, S.D_END - .08, .42)
    bolts(sh, soup, sh.side([(a, z1) for a in d]), .0095, col(), .004, 8)                                           # スカートの留め金
    bolts(sh, soup, sh.side([(a, z0) for a in d if not arch(a)]), .0095, col(), .004, 8)
    for a in d[1::3]:                                                                                                # 長穴
        q = sh.side(rrect(a + .12, a + .22, z1 - .008, z1 + .008, .008, 4))
        soup.polygon(sh.pos(q, .0010), sh.nor(q).mean(0), None, "gap")
    for a in b.cuts:
        for e in (-.05, .05):
            if not arch(a + e) and not busy(a + e):
                bolts(sh, soup, sh.side([(a + e, z) for z in (.52, .68)]), .0085, col(), .003, 8)
    for x0, x1 in b.S["panels"]:
        bolts(sh, soup, sh.side([(x0 + .06, .5 * sum(S.PANEL_Z) + .03), (x1 - .06, .5 * sum(S.PANEL_Z) - .03)]), .010, "bolt", .002, 10)
    for c in S.BOGIE_D:                                                                                              # 台車の上の点検穴
        for d_, z, w, h in (S.HOLES if S.HEAD and c < 8 else [(c - .62, .775, .045, .040), (c + .18, .775, .045, .040)]):
            q = sh.side(rrect(d_ - w, d_ + w, z - h, z + h, .006, 2))
            soup.polygon(sh.pos(q, .0012), sh.nor(q).mean(0), None, "under_dark")
    d0 = 5.87 if S.HEAD else S.D0                                                                                    # 雨どい: 屋根の灰色の縁の下に張り出した段 [写真 G・H]
    g = np.r_[d0, d0 + .03, d0 + .10, np.linspace(6.3 if S.HEAD else d0 + .3, S.D_END, 30)]
    o = .024 * np.r_[0, .75, 1, np.ones(30)] if S.HEAD else np.full(33, .024)
    m = base() if S.NEW else "green14"
    lo, mid_, hi = (sh.side(np.stack([g, g * 0 + z], 1)) for z in (S.ROOF_LINE, S.ROOF_LINE + .006, S.ROOF_Z))
    A, B_, C = sh.pos(lo), sh.pos(mid_) + sh.nor(mid_) * o[:, None], sh.pos(hi) + sh.nor(hi) * o[:, None]
    soup.quads(A, B_, unit(sh.nor(lo) * .3 - UP), sh.tex(lo), m)
    soup.quads(B_, C, sh.nor(hi), sh.tex(hi), m)
    soup.quads(C, C - sh.nor(hi) * o[:, None] - sh.nor(hi) * .004 + [0, 0, .010], unit(UP + sh.nor(hi) * .3), sh.tex(hi), m)
    if S.NEW:                                                                                                        # 更新車の扉の額縁は無塗装の金属 [写真 B]
        for q in st["doors"]:
            outline_ring(sh, soup, q["box"], q["frame"], .009, "alu")
        if S.HEAD:
            outline_ring(sh, soup, S.CREW_DOOR, .004, .007, "alu")
    _ = hem


def wells(sh, soup, b):
    """台車の空間の天井と壁"""
    zc = 1.10
    for i, (d0, d1, c) in enumerate(b.wells):
        P, rows = sh.pos(c, -.03), []
        for k in np.linspace(0, 1, 6):
            z = P[:, 2] + (zc - P[:, 2]) * k
            y = sh.pos(sh.side(np.stack([c[:, 0], z], 1)), -.05)[:, 1] if k else P[:, 1]
            rows.append(np.stack([P[:, 0], np.minimum(y, rows[-1][:, 1]) if rows else y, z], 1))
        for A, Q in zip(rows[:-1], rows[1:]):
            soup.quads(A, Q, [0, -1, 0], None, "under_dark")
        A = Q * [1, 0, 1]
        soup.quads(Q, A, -UP, None, "under_dark")
        for d, s in ((d0, -1), (d1, 1)):
            if S.HEAD and i == 0 and s < 0:
                d = 1.72
            z = np.linspace(.30, zc, 10)
            e = sh.pos(sh.side(np.stack([z * 0 + d, z], 1)), -.05)
            if d == 1.72:                                                    # 排雪器の板より内側に収める
                e[:, 1] = np.minimum(e[:, 1], np.interp(z, [.30, .62, .70], [1.28, 1.36, 9]))
            soup.polygon(np.vstack([[(X(d), 0, .26)], e, [(X(d), 0, zc)]]), [s, 0, 0], None, "under_dark")
    for d in S.BOGIE_D:                                                                                              # 台枠の横ばり [推]
        for u in (-1.05, 1.05):
            box(soup, (X(d + u), .70, 1.055), EYE, (.11, .70, .045), "under_dark", .008)


# ---- 連結面 ----------------------------------------------------------------------
# 車体の端から連結面まで 0.25 m。妻面は車体色の板、貫通口に蛇腹の幌、左右に車体の線と続く風よけの板 [写真 ur_200]
GANG = (.42, 1.300, 3.230)


def end(sh, half, full, deck):
    """deck = パンタグラフの平らな床がある端（妻板の上が平らになる）"""
    xe = X(S.D_END)
    hw, g0, g1 = GANG
    z0 = .98
    o, N = D.outline(sh, .0, z0)
    if deck:
        k = o[:, 0] > S.DECK_W
        o, N = np.vstack([[(0, S.Z_DECK), (S.DECK_W, S.Z_DECK)], o[k | (o[:, 1] < 3)]]), np.vstack([[UP, UP], N[k | (o[:, 1] < 3)]])
    path = np.vstack([o, [(0, z0), (0, g0), (hw, g0), (hw, g1), (0, g1)]])
    half.polygon(np.c_[np.full(len(path), xe + .002), path], [-1, 0, 0], None, "end_body")
    # 側面の風よけ: 車体の外側の線をそのまま 0.15 m 延ばす。塗り分けは側面と同じ
    z = np.unique(np.r_[np.linspace(.34, 3.60, 22), S.BAND, hull.line("hem", 9.0), hull.line("band_top", 9.0), hull.line("band_bottom", 9.0), S.ROOF_LINE])
    z = z[z <= 3.63]
    q = sh.side(np.stack([z * 0 + S.D_END, z], 1))
    P, V = sh.pos(q), sh.nor(q)
    F0, F1 = P - V * .004, P - V * .010 - [.150, 0, 0]
    for a in range(len(z) - 1):
        m = paint_at(sh, S.D_END, .5 * (z[a] + z[a + 1]))
        r = slice(a, a + 2)
        half.quads(F0[r], F1[r], V[r], np.broadcast_to(sh.tex(q[[a]])[0], (2, 2)), m)
    half.quads(F1, F1 - V * .012, [-1, 0, 0], None, "gasket")
    half.quads(F1 - V * .012, P - V * .012, -V, None, "end_body")
    half.quads(np.array([F0[-1], F1[-1]]), np.array([F0[-1] - V[-1] * .012, F1[-1] - V[-1] * .012]), UP, None, "end_body")
    for zz in np.arange(1.28, 3.50, .165):                                                                           # 縁の細い切り込み [写真 222-35 の妻面]
        p = sh.side([(S.D_END, zz)])
        q_ = sh.pos(p)[0] - sh.nor(p)[0] * .0068 - [.105, 0, 0]
        box(half, q_, [[1, 0, 0], sh.nor(p)[0], np.cross([1, 0, 0], sh.nor(p)[0])], (.045, .0025, .005), "gap")
    for zz in np.linspace(1.2, 3.5, 7):
        p = sh.side([(S.D_END, zz)])
        disc(half, sh.pos(p)[0] - sh.nor(p)[0] * .004 - [.035, 0, 0], sh.nor(p)[0], .007, "bolt", 8, .003)
    # 屋根の端の縁
    k = (o[:, 1] > 3.66) & ((o[:, 0] > S.DECK_W + 1e-6) | (not deck))
    R0 = np.c_[np.full(k.sum(), xe), o[k]]
    nn = np.c_[np.zeros(k.sum()), unit(N[k][:, 1:])]
    half.quads(R0 + nn * .004, R0 + nn * .004 - [.045, 0, 0], nn, None, "roof")
    half.quads(R0 + nn * .004 - [.045, 0, 0], R0 - nn * .030 - [.045, 0, 0], [-1, 0, 0], None, "roof")

    # 貫通口の幌（ゴムの蛇腹）と枠、扉
    def loop(off, r, x):
        v = rrect(-hw - off, hw + off, g0 - off, g1 + off, r, 8)
        return np.c_[np.full(len(v), x), v]
    prof = [(.16, .12, .0)] + [(.16 - .024 * (i % 2), .12, .0235 * i) for i in range(1, 10)] + [(.14, .10, .236), (.05, .05, .236), (.05, .05, .0)]
    L = [loop(a, r, xe - h) for a, r, h in prof]
    c = np.array([0, 0, .5 * (g0 + g1)])
    for i, (p, v) in enumerate(zip(L[:-1], L[1:])):
        out = unit((p - c) * [0, 1, 1])
        dx, dw = prof[i + 1][2] - prof[i][2], prof[i + 1][0] - prof[i][0]
        n = out * dx + np.array([1.0, 0, 0]) * dw
        full.quads(p, v, unit(n) if dx >= 0 else -out, None, "rubber" if i < 10 else "hood_frame", True)
    a, b = L[-1], loop(0, .02, xe + .02)
    full.quads(a, b, [-1, 0, 0], None, "hood_frame", True)
    full.quads(b, b + [.30, 0, 0], unit((c - b) * [0, 1, 1]), None, "end_body", True)
    full.polygon(np.array([(xe + .32, -hw, g0), (xe + .32, hw, g0), (xe + .32, hw, g1), (xe + .32, -hw, g1)]), [-1, 0, 0], None, "door_in")
    box(full, (xe + .312, .02, 2.42), EYE, (.004, .15, .42), "gasket")
    box(full, (xe + .05, 0, g0 + .004), EYE, (.27, hw, .004), "alu")
    if deck:                                                                                                          # 床の縁
        v = np.array([(xe + .01, 0, S.Z_DECK + .002), (xe + .01, S.DECK_W, S.Z_DECK + .002)])
        half.quads(v, v - [.05, 0, 0], UP, None, "end_body")
        half.quads(v - [.05, 0, 0], v - [.05, 0, .05], [-1, 0, 0], None, "end_body")
        for y in (.35, -.72):                                                                                       # 上の縁の板と、つり手
            box(full, (xe - .012, y, S.Z_DECK - .14), EYE, (.012, .34, .10), "end_body", .004)
            for g in (-.28, .28):
                disc(full, (xe - .024, y + g, S.Z_DECK - .14), [-1, 0, 0], .009, "bolt", 8, .003)
    # 妻面の付きもの: 左に折れ曲がった配線の覆い、右の上に車体間ダンパと腕、左右にコの字の足掛け、右下に四角いふた [写真 222-35 の妻面]
    duct = [(.80, 3.66 if deck else 3.50, .115), (.80, 3.20, .115), (.80, 3.18, .080), (.80, 2.72, .080), (1.13, 2.26, .070), (1.13, 1.66, .070)]
    for (y0, a0, w0), (y1, a1, w1) in zip(duct[:-1], duct[1:]):
        F = np.array([(xe - .075, y0 - w0, a0), (xe - .075, y1 - w1, a1)]), np.array([(xe - .075, y0 + w0, a0), (xe - .075, y1 + w1, a1)])
        full.quads(*F, [-1, 0, 0], None, "end_body")
        for q, g in zip(F, (-1, 1)):
            d = unit(q[1] - q[0])
            full.quads(q, q + [.075, 0, 0], g * np.array([0, -d[2], d[1]]), None, "end_body")
    for yy, zz in ((.80, 3.5 if not deck else 3.66), (1.13, 1.66)):
        box(full, (xe - .040, yy, zz), EYE, (.042, .12 if zz > 3 else .075, .012), "end_body", .003)
    box(full, (xe - .012, -.89, 2.28), EYE, (.012, .085, .16), "end_body", .003)                                     # ダンパの下の座と、斜めの腕
    lathe(full, (xe - .085, -.89, 2.36), UP, [(.022, 0), (.022, .10), (.046, .11), (.046, .50), (.030, .52), (.030, .62)], "end_body", 18)
    lathe(full, (xe - .125, -.89, 2.37), [1, 0, 0], [(0, 0), (.035, 0), (.035, .09), (0, .09)], "steel_dark", 14)
    box(full, (xe - .012, -1.00, 2.98), EYE, (.012, .11, .15), "end_body", .003)
    tube(full, [(xe - .08, -.89, 2.96), (xe - .085, -.96, 3.02), (xe - .08, -.90, 3.27)], .024, "end_body", 10)
    lathe(full, (xe - .115, -.90, 3.27), [1, 0, 0], [(0, 0), (.040, 0), (.040, .07), (0, .07)], "gasket", 18)
    for g in ((-.06, .10), (.06, .10), (-.06, -.10), (.06, -.10)):
        for c in ((-.89, 2.28), (-1.00, 2.98)):
            disc(full, (xe - .024, c[0] + g[0], c[1] + g[1]), [-1, 0, 0], .012, "bolt", 6, .007)
    for y, zs in ((.69, (1.56, 2.07, 2.60)), (-.70, (1.56, 1.96, 2.22, 2.60, 3.00))):                                  # コの字の足掛け
        for zz in zs:
            tube(full, [(xe, y - .075, zz), (xe - .050, y - .070, zz - .012), (xe - .050, y + .070, zz - .012), (xe, y + .075, zz)], .0085, "end_body", 8)
            box(full, (xe - .003, y, zz + .018), EYE, (.003, .085, .012), "end_body", .001)
    o_ = rrect(-1.00, -.50, 1.63, 2.15, .03, 5)
    F = np.c_[np.full(len(o_), xe - .006), o_]
    full.polygon(F, [-1, 0, 0], None, "end_body")
    full.quads(F, F + [.008, 0, 0], unit(F - [xe - .006, -.75, 1.89]), None, "line_dark", True)
    for y in (-.965, -.535):
        for zz in (1.67, 1.89, 2.11):
            disc(full, (xe - .006, y, zz), [-1, 0, 0], .010, "bolt", 8, .003)
    for s in (-1, 1):                                                                                                # 貫通口の両脇の握り棒
        for y in (.335,):
            tube(full, [(xe + .30, y * s, 1.95), (xe + .20, y * s, 1.95), (xe + .20, y * s, 2.75), (xe + .30, y * s, 2.75)], .010, "end_metal", 8)
    # 床下
    ze = np.linspace(.27, z0, 12)
    s = sh.pos(sh.side(np.stack([ze * 0 + S.D_END, ze], 1)))
    half.polygon(np.vstack([[(xe, 0, .25)], s * [0, 1, 1] + [xe, 0, 0], [(xe, 0, z0)]]) + [.02, 0, 0], [-1, 0, 0], None, "under_dark")
    box(half, (xe - .03, .62, .92), EYE, (.05, .58, .07), "under", .012)
    for y in (.55, .75, .95):
        lathe(half, (xe + .01, y, .87), [-1, 0, 0], [(.040, .06), (.040, .10), (.030, .11), (.030, .15), (0, .152)], "steel_dark", 14)
        k = np.linspace(0, 1, 12)
        tube(half, np.stack([xe - .10 - .12 * np.sin(k * np.pi / 2), np.full(12, y), .87 - .34 * np.sin(k * np.pi / 2) ** 1.5], 1), .021, "rubber", 8)


def end_gear(sh, deck=False):
    """車端に付く部品すべて。原点 = 連結面の中心・レール上面、車両は +X 側"""
    half, full = Soup(), Soup()
    end(sh, half, full, deck)
    out = half.merge(half.mirrored()).merge(full)
    out.P = [p - [X(S.LENGTH), 0, 0] for p in out.P]
    return out


# ---- 文字 -------------------------------------------------------------------------
def decals(sh):
    s, st, no = Soup(), S.STYLE, S.NO
    k = S.LAYOUT[S.KIND]
    w = T.MARK_W * len(S.CAR["form"])

    def dec(name, d0, d1, z0, z1, right, **o):
        D.decal(sh, s, name, d0, d1, z0, z1, right, **o)
    for right in (False, True):
        for i, q in enumerate(st["doors"]):                                            # 号車札と禁煙: 扉の脇（客室側）
            sg = 1 if i == 0 and len(st["doors"]) > 1 else -1
            e = (q["box"][1] if sg > 0 else q["box"][0]) + sg * (q["frame"] + .075)
            a, b = sorted((e, e + sg * S.CAR_NO[0]))
            dec(f"no{no}", a, b, *S.CAR_NO[1], right)
            if S.NEW or no <= 1:
                c = e + sg * (S.CAR_NO[0] + .075)
                dec("nosmoke", c - .045, c + .045, 3.085, 3.175, right)
        if S.HEAD and not S.NEW:
            dec(f"mark{no}", 3.980 - w / 2, 3.980 + w / 2, 1.322, 1.380, right)           # 車号: 乗務員扉の前 [写真 D]
        elif S.HEAD:
            dec("jr_small", 4.549, 4.664, 1.380, 1.446, right)                          # [写真 B]
            x0, x1, z0, z1 = S.CREW_WIN[:4]
            dec("unit", x0 + .09, x1 - .05, z0 + .05, z0 + .125, right, off=-S.CREW_DEEP - .004)
        if S.NEW or not S.HEAD:                                                         # 客室の端の窓の下。更新車の先頭車は後ろの窓の下 [写真 B]
            a = st["rows"][-1 if S.HEAD else 0]
            dec(f"mark{no}", a - w / 2, a + w / 2, 1.500, 1.556, right)
        for c in k.get("clover", []):
            dec("clover", c - .155, c + .155, 2.35, 2.66, right)
        if "buffet" in k:
            dec("buffet", 11.215, 11.615, 2.46, 2.66, right)
    if S.HEAD:                                                                          # 前面窓の編成番号（車の右上の隅）
        u0, v0, u1, v1 = T.rect_uv("unit_front")
        m, n = 6, 2
        if S.NEW:
            yc, zc, w, h = S.UNIT_MARK
            Y, Z = np.meshgrid(np.linspace(-yc - w / 2, -yc + w / 2, m + 1), np.linspace(zc - h / 2, zc + h / 2, n + 1), indexing="ij")
            q = sh.front(np.stack([Y.ravel(), Z.ravel()], 1))
            P, N = (sh.pos(q) - sh.nor(q) * .0008) * [1, -1, 1], sh.nor(q) * [1, -1, 1]
            uv = np.stack([u0 + (u1 - u0) * (1 - (Y.ravel() + yc + w / 2) / w), v0 + (v1 - v0) * (Z.ravel() - zc + h / 2) / h], 1)
            put(s, P, N, uv, m, n)
        elif S.NEW is False and st.get("glass"):
            o, u, v, n_ = st["glass"]
            w, h = .31, .108
            A = np.array([o + u * a * w + v * b * h for a in (0, 1) for b in (0, 1)]) + n_ * -.0025
            put(s, A * [1, -1, 1], np.broadcast_to(n_ * [1, -1, 1], A.shape), np.array([(u0 + (u1 - u0) * (1 - a), v0 + (v1 - v0) * b) for a in (0, 1) for b in (0, 1)]), 1, 1)
    return s


def split_lid(b, soup):
    """分割・併合装置つきの先頭車（更新車の 222 形）: 鼻先の中央の四角いふたと、両脇のふた [写真 D・E]"""
    sh = b.sh

    def line(q, w=.004, mat="gap"):
        P, N = sh.pos(q), sh.nor(q)
        t = unit(np.gradient(P, axis=0))
        v = np.cross(N, t)
        soup.quads(P + N * .0010 + v * w, P + N * .0010 - v * w, N, None, mat)
    yz = round_corners([(0, 1.485), (.270, 1.485), (.255, 1.065), (0, 1.065)], [1e-4, .03, .02, 1e-4], 5)
    yz = resample(yz[yz[:, 0] > 1e-3], .025)
    yz = np.vstack([[(1e-4, 1.485)], yz[yz[:, 1] > 1.075]])
    line(sh.front(yz, 1.2), .0050)
    e = hull.seam()
    t = np.linspace(-np.pi / 2, np.pi / 2, 24)
    line(sh.side(np.stack([e - .004 - .085 * np.cos(t), 1.450 + .125 * np.sin(t)], 1)), .0035)
    line(sh.side(resample(round_corners([(e + .004, 1.625), (.505, 1.625), (.505, 1.315), (e + .004, 1.315)], [1e-4, .03, .05, 1e-4], 4), .05)), .0025)


def build(bl_, br):
    """1 両の外装の部品（車端と屋根上の機器を除く）"""
    sh, out = bl_.sh, Soup()
    for b in (bl_, br):
        h = Soup()
        side(sh, h, b)
        wells(sh, h, b)
        out.merge(h if b.side == "L" else h.mirrored())
    if S.HEAD:
        h = Soup()
        skirt.build(bl_, h)
        nose(bl_, h)
        (wipers_n if S.NEW else wipers_o)(bl_, h)
        top(bl_, h, out)
        if S.NEW and not S.FIRST:
            split_lid(bl_, h)
        out.merge(h).merge(h.mirrored())
        if not S.NEW:
            P = bl_.loops["pane_front"]
            v = P["v"] if P["v"][2] > 0 else -P["v"]
            g = P["up"](P["glass"], -.004)
            a, c = (g - P["origin"]) @ P["u"], (g - P["origin"]) @ v
            out_ = g[np.argmax(g[:, 1])] - P["origin"]                      # 外側の上の隅 [写真 F の「K31」]
            s = np.sign(out_ @ P["u"] - .5 * (a.min() + a.max()))
            e = a[c > c.max() - .16]
            S.STYLE["glass"] = (P["origin"] + P["u"] * ((e.max() - .36 if s > 0 else e.min() + .05)) + v * (c.max() - .150), P["u"], v, P["n"])
    return out
