"""E1 系の外装の部品: 前面窓のワイパー、排障器、手すり、格子、屋根の機器、連結面、標記。

基本の形と、E4 系と同じ作りの部品（車端・大扉の通風口・ルーバー）は ../e4/details.py のものを使う。
位置はすべて車体の曲面 (surf.Shell) と spec.py の寸法から決まる。
"""
import math

import numpy as np

import body
import details as D
import spec as S
import textures as T
from details import UP, X, bolts, box, disc, grid, lathe, row, strip, thin, tube
from mesh import Soup, resample, unit
from skin import tones

AX = lambda n: [[1, 0, 0], n, np.cross([1, 0, 0], n)]
D.STRIP = (1.36, 1.40, 3.25, None)                          # 外幌の板: 切れ目は z 3.21〜3.29 [写真]


def plate(sh, soup, x0, x1, z0, z1, off, slope=0.0):
    """側面に沿う四角い板。塗り分けの線のところで色を変える。slope = 下端をさらに出す量"""
    for a, c, mat in tones(.5 * (x0 + x1)):
        a, c = max(a, z0), min(c, z1)
        if c - a < 1e-4:
            continue
        P, Q = sh.side([(x0, a), (x1, a)]), sh.side([(x0, c), (x1, c)])
        o = lambda z: off + slope * (z1 - z) / (z1 - z0)
        A, B = sh.pos(P) + sh.nor(P) * o(a), sh.pos(Q) + sh.nor(Q) * o(c)
        n = unit(np.cross(A[1] - A[0], B[0] - A[0]))
        soup.quads(A, B, n if n[1] > 0 else -n, None, mat)


D.plate = plate


# ---- 先頭部 ---------------------------------------------------------------------
def wiper(sh, soup):
    """左のワイパー。軸は窓の外側の下にあり、止まっているときは窓の下の縁に沿って中央を向く [写真]"""
    on = lambda d, y, h: (lambda q: sh.pos(q)[0] + sh.nor(q)[0] * h)(sh.top([(d, y)]))
    n = lambda d, y: sh.nor(sh.top([(d, y)]))[0]
    p0 = S.WIPER
    lathe(soup, on(*p0, 0), n(*p0), [(.036, 0.0), (.035, .022), (.027, .036), (.015, .044), (0.0, .046)], "black_plastic", 20)
    for dd, r, mat in ((0.0, .0105, "steel_dark"), (.034, .005, "black_plastic")):   # 管の腕と、平行な棒
        way = [(p0[0] + dd * .6, p0[1] - .01, .034), (3.690 + dd, .640, .050), (3.735 + dd * .8, .520, .046), (3.752 + dd * .5, .400, .036)]
        tube(soup, body.spline([on(*w) for w in way], .03), r, mat, 8)
    y = np.linspace(.735, .040, 28)                          # ブレード。窓の下の縁から少し上
    lo = np.array([(q[0], q[1]) for q in S.GLASS_LO])[::-1]
    d = np.interp(y, lo[:, 1], lo[:, 0]) + .052
    q = sh.top(np.stack([d, y], 1))
    P, N = sh.pos(q), sh.nor(q)
    g = np.linspace(0, 1, len(y))
    tube(soup, P + N * (.016 + .024 * np.sin(np.pi * g))[:, None], .0052, "black_plastic", 6)       # 弓
    t = unit(np.gradient(P, axis=0))
    s = np.cross(N, t)
    for k in (1, -1):
        soup.quads(P + N * .015 + s * .004 * k, P + N * .002 + s * .0015 * k, s * k, None, "rubber")
    for k in (3, 9, 18, 24):
        box(soup, P[k] + N[k] * (.012 + .012 * math.sin(math.pi * g[k])), [t[k], s[k], N[k]], (.016, .006, .006 + .012 * math.sin(math.pi * g[k])), "black_plastic", .002)
    m = int(np.argmin(np.abs(y - .400)))
    box(soup, P[m] + N[m] * .038, [t[m], s[m], N[m]], (.040, .012, .010), "black_plastic", .004)


def plow(sh, soup):
    """V 字の排障器の左半分: 鼻の下から出る青い板、先の細い銀色の刃、途中の補助板 [写真]"""
    from scipy.interpolate import PchipInterpolator as Pc
    R = np.array(S.PLOW)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(R[:, :2], axis=0), axis=1))] / 1.0
    g = np.unique(np.r_[np.linspace(0, s[1], 5), np.linspace(s[1], s[-1], 46)])
    C = np.stack([Pc(s, R[:, k])(g) for k in range(4)], 1)
    C[0, 1] = 0

    def under(d, y):
        """車体の下面の高さ"""
        r, _ = sh._row(d)
        k = int(np.argmax(r[:, 0]))
        lo = r[k:][::-1]
        return float(np.interp(y, lo[:, 0], lo[:, 1]))
    zt = np.array([under(max(a, .20), min(b, 1.30)) for a, b in C[:, :2]]) + .012
    zt[g < s[2]] = np.interp(g[g < s[2]], [0, s[2]], [under(.66, .02) + .01, zt[np.argmin(np.abs(g - s[2]))]])
    top = np.stack([X(C[:, 0]), C[:, 1], zt], 1)
    low = np.stack([X(C[:, 0] + C[:, 3]), C[:, 1], C[:, 2]], 1)
    t = unit(np.gradient(C[:, :2], axis=0))
    o = np.stack([t[:, 1], t[:, 0], 0 * g], 1)
    k = np.linspace(0, 1, 7)[:, None, None]
    P = low + (top - low) * k
    N = grid(soup, P, "plow", np.array([.6, .8, 0]))
    ins = low - o * .030
    ins[:, 1] = np.maximum(ins[:, 1], 0)
    soup.quads(low, ins, [0, 0, -1], None, "plow")
    up = top - o * .030
    up[:, 1] = np.maximum(up[:, 1], 0)
    soup.quads(ins, up, -o, None, "under_dark")
    soup.quads(np.array([low[-1], ins[-1]]), np.array([top[-1], up[-1]]), [-1, 0, 0], None, "plow")
    # 銀色の刃（正面の細い三角形）
    n = np.array([.96, 0, -.27])
    a, b, c = top[0] + [.012, 0, -.004], top[0] + [.006, .066, -.004], low[0] + [.014, 0, -.004]
    for q, m in (((c, b, a), n), ((c, b, b - [.05, 0, 0]), [0, .97, -.2]), ((c, b - [.05, 0, 0], c - [.05, 0, 0]), [0, .97, -.2])):
        soup.add(np.array([q], float), np.array(m, float), None, "plow_edge")
    # ねじ止めの補助板 [写真 fun/05。位置は推]
    i = np.where((C[:, 0] > 1.30) & (C[:, 0] < 1.98))[0]
    A = lambda h: low[i] + (top[i] - low[i]) * h + o[i] * .006
    soup.quads(A(.10), A(.52), o[i], None, "bogie")
    for h, w in ((.10, [0, 0, -1]), (.52, [0, 0, 1])):
        soup.quads(A(h), A(h) - o[i] * .006, w, None, "bogie")
    for j in i[1:-1:4]:
        for h in (.18, .44):
            disc(soup, low[j] + (top[j] - low[j]) * h + o[j] * .006, o[j], .014, "bolt", 8, .008)
    # 上の縁のボルト
    for j in range(8, len(g) - 1, 5):
        disc(soup, P[5, j], N[5, j], .012, "bolt", 8, .006)


def crew_door(sh, soup, b):
    """乗務員扉: 太い黒いゴムの縁、黒い手すり、後ろ寄りの取っ手（半円のくぼみに横向きのレバー）と鍵 [写真 fun/06]"""
    x0, x1, z0, z1, r = S.CREW_DOOR
    q = b.rr(x0 + .001, x1 - .001, z0 + .001, z1 - .001, r, 6, .12)
    sh.ring(soup, q, sh.shift(q, .024), -.0125, "gasket")
    a, c, z0, z1 = S.RAILS
    for d in (a, c):
        z = np.array([z0, z0, z0 + .03, *np.linspace(z0 + .1, z1 - .1, 6), z1 - .03, z1, z1])
        o = np.array([-.055, -.012, .004, *[.004] * 6, .004, -.012, -.055])
        q = sh.side(np.stack([z * 0 + d, z], 1))
        tube(soup, sh.pos(q) + sh.nor(q) * o[:, None], .0135, "black_plastic", 10)
    on = lambda d, z, h: (lambda q: sh.pos(q)[0] + sh.nor(q)[0] * h)(sh.side([(d, z)]))
    n = sh.nor(sh.side([(7.30, 2.05)]))[0]
    t = np.radians(np.linspace(-90, 90, 15))
    soup.polygon(np.array([on(7.342 - .115 * math.cos(k), 2.050 + .095 * math.sin(k), -.0128) for k in t]), n, None, "gap")
    box(soup, on(7.322, 2.065, -.004), AX(n), (.018, .007, .052), "alu", .004)
    tube(soup, [on(7.322, 2.052, 0), on(7.322, 2.052, .022), on(7.300, 2.050, .026), on(7.225, 2.036, .024)], .0085, "handrail", 8)
    box(soup, on(7.326, 2.215, -.008), AX(n), (.014, .006, .024), "alu", .003)
    box(soup, on(7.105, 2.330, -.0125), AX(n), (.028, .003, .030), "alu", .001)


def slats(sh, soup, a, c, z0, z1, n, m=22):
    """吸込口 (d0, d1, z0, z1, 縦の列の数): 車体色の縦の桟の間に、細い横の羽根が m 段。両端の列だけ上下が短い [写真 fun/06]"""
    w = (c - a) / n
    zs = np.linspace(z0, z1, 6)

    def bar(d0, d1, za, zb, mat, h0, h1=None):
        z = zs[(zs > za) & (zs < zb)]
        z = np.r_[za, z, zb]
        A, B = sh.side(np.stack([z * 0 + d0, z], 1)), sh.side(np.stack([z * 0 + d1, z], 1))
        Pa, Pb = sh.pos(A) + sh.nor(A) * h0, sh.pos(B) + sh.nor(B) * (h0 if h1 is None else h1)
        soup.quads(Pa, Pb, sh.nor(A), None, mat)
        return A, B, Pa, Pb
    for i in range(n + 1):                                      # 縦の桟
        d0, d1 = max(a, a + w * (i - .17)), min(c, a + w * (i + .17))
        A, B, Pa, Pb = bar(d0, d1, z0, z1, "white", -.0015)
        soup.quads(Pa, Pa - sh.nor(A) * .022, [1, 0, 0], None, "white")
        soup.quads(Pb, Pb - sh.nor(B) * .022, [-1, 0, 0], None, "white")
    e = (z1 - z0) * .085
    for d0, d1 in ((a, a + w), (c - w, c)):                     # 両端の列の、ふさがった上下
        for za, zb in ((z0, z0 + e), (z1 - e, z1)):
            bar(d0, d1, za, zb, "white", -.0014)
    h = (z1 - z0) / m
    for k in range(m):
        za, zb = z0 + h * (k + .10), z0 + h * (k + .62)
        P, Q = sh.side([(a, za), (c, za)]), sh.side([(a, zb), (c, zb)])
        soup.quads(sh.pos(P) - sh.nor(P) * .004, sh.pos(Q) - sh.nor(Q) * .016, unit(sh.nor(P) + UP * .4), None, "white")


# ---- 側面 -----------------------------------------------------------------------
def shoulder(sh, soup, b):
    """屋根肩の格子: 横の羽根と、縦の桟、まわりのねじ"""
    for f, b0, b1, z0, z1, cut in b.shoulder_grilles:
        n = 8
        h = (z1 - z0) / n
        edge = lambda z: b0 + (.24 * max(0.0, 1 - (z - z0) / .115) if cut else 0)
        for k in range(n):
            za, zb = z0 + h * (k + .14), z0 + h * (k + .72)
            c0, c1 = edge(za) + .004, edge(zb) + .004
            P, Q = sh.side([(f(c0), za), (f(b1 - .004), za)]), sh.side([(f(c1), zb), (f(b1 - .004), zb)])
            A, B = sh.pos(P) - sh.nor(P) * .004, sh.pos(Q) - sh.nor(Q) * .030
            soup.quads(A, B, unit(sh.nor(P) + UP * .5), None, "slat_dark")
            soup.quads(A, A - sh.nor(P) * .008, -UP, None, "slat")
            e = sh.side([(f(c0), za + .006), (f(b1 - .004), za + .006)])
            soup.quads(A, sh.pos(e) - sh.nor(e) * .004, sh.nor(P), None, "slat")
        for u in (.33, .67):
            d = f(b0 + (b1 - b0) * u)
            q = sh.side([(d, z0 + .004), (d, z1 - .004)])
            P = sh.pos(q) - sh.nor(q) * .010
            box(soup, P.mean(0), [[1, 0, 0], sh.nor(q).mean(0), P[1] - P[0]], (.007, .008, .5 * np.linalg.norm(P[1] - P[0])), "slat", .002)


def side(sh, soup, b):
    """片側の部品（b.side の側だけに付くものを含む）。左側面の座標で作る"""
    for x0, x1, z in S.DRIPS:
        strip(sh, soup, x0, x1, z, .016, .020, "drip")
    if S.HEAD:
        crew_door(sh, soup, b)
        for sc in b.screws:
            bolts(sh, soup, np.array([sc]), .0050, "bolt", .0008, 8)
        bolts(sh, soup, sh.side(row(7.10, 9.35, 1.050, .187)), .0075)
        for q in S.SLATS_F:
            slats(sh, soup, *q)
        d0, d1, z0, z1, _m = S.GRILLE_F
        bolts(sh, soup, sh.side([(d, z) for d in np.linspace(d0 + .04, d1 - .04, 9) for z in (z0 + .030, z1 - .030)]), .007, seg=6)
        for d0, d1, z0, z1 in S.HOLES_F:                       # 裾の四角い穴の中の金具
            q = sh.side([(.5 * (d0 + d1), .5 * (z0 + z1))])
            box(soup, sh.pos(q)[0] - sh.nor(q)[0] * .030, AX(sh.nor(q)[0]), (.35 * (d1 - d0), .010, .25 * (z1 - z0)), "steel_dark", .004)
    for (x0, x1, *_z), _w in S.DOORS[1 if S.HEAD else 0:]:     # 客用扉の敷居
        z0, z1 = S.DOOR_SILL
        d = np.linspace(x0 - .01, x1 + .01, 6)
        A, B = sh.side(np.stack([d, d * 0 + z0], 1)), sh.side(np.stack([d, d * 0 + z1], 1))
        P, Q, n = sh.pos(A) + sh.nor(A) * .007, sh.pos(B) + sh.nor(B) * .004, sh.nor(A)
        soup.quads(P, Q, n, None, "alu")
        soup.quads(Q, Q - n * .025, UP, None, "alu")
        soup.quads(P, P - n * .010, -UP, None, "alu")
    q = sh.side([S.SIDE_LAMP])                                 # 車側灯
    p, n = sh.pos(q)[0], sh.nor(q)[0]
    lathe(soup, p, n, [(.040, 0), (.040, .008), (.033, .012)], "gasket", 20)
    lathe(soup, p, n, [(.032, .010), (.030, .022), (.020, .032), (0, .036)], "side_lamp", 20)
    for x0, x1, z0, z1, _r, m, sides in S.WINDOWS:             # 大窓の縦桟
        if m and b.on(sides):
            q = sh.side([(.5 * (x0 + x1), z0 + .02), (.5 * (x0 + x1), z1 - .02)])
            P, N = sh.pos(q), sh.nor(q)
            box(soup, P.mean(0) - N[0] * .040, AX(N[0]), (.020, .014, .5 * (z1 - z0) - .02), "reveal", .004)
    # 車端のボルト: 裾の継ぎ目の下、屋根肩のパネル、車体の縁の縦の列
    z_ = np.arange(1.44, 4.02, .170)
    for f, _e, _s in S.ENDS:
        at = lambda bs, z: np.array([(f(u), z) for u in np.atleast_1d(bs)])
        bolts(sh, soup, sh.side(at(np.linspace(1.540, 3.505, 7), 1.050)), .009, seg=6)
        bolts(sh, soup, sh.side(at(np.linspace(1.98, 3.50, 5), .315)), .009, seg=6)
        bolts(sh, soup, sh.side(np.stack([z_ * 0 + f(S.B_END - .022), z_], 1)), .0080, seg=5)
        zb = S.E_SHOULDER[3]
        for a, c in ((.26, 1.62), (1.70, 2.94), (3.02, 3.47)):
            bolts(sh, soup, sh.side(at(np.arange(a, c, .218), zb + .032)), .0085, seg=6)
            bolts(sh, soup, sh.top(np.array([(f(u), S.ROOF_PANEL_Y + .028) for u in np.arange(a, c, .218)])), .0085, seg=6)
        for u in np.arange(-.86, .20, .218):
            z = np.interp(-u, [-p[0] for p in S.E_PANEL], [p[1] for p in S.E_PANEL])
            bolts(sh, soup, sh.side(at(u, z + .034)), .0085, seg=6)
        for u in S.E_PANEL_V:
            for s in (-.030, .030):
                bolts(sh, soup, sh.side(np.array([(f(u + s), z) for z in (3.86, 3.98, 4.10, 4.21)])), .008, seg=6)
    shoulder(sh, soup, b)
    for d, z in S.LATCHES:                                     # 裾の留め金
        strip(sh, soup, d - .30, d + .30, z, .006, .0012, "seam", .3)
        bolts(sh, soup, sh.side([(d - .33, z), (d + .33, z)]), .014, "bolt", .002, 12)
    for x0, x1, z0, z1 in S.MARKS:                             # 扉のわきの破線の四角（転落防止の標記）
        c = [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]
        bolts(sh, soup, sh.side(c), .008, "mark_line", .002, 6)
        for (p0, q0), (p1, q1) in zip(c, c[1:] + c[:1]):
            for u, v in ((.12, .30), (.41, .59), (.70, .88)):
                thin(sh, soup, (p0 + (p1 - p0) * u, q0 + (q1 - q0) * u), (p0 + (p1 - p0) * v, q0 + (q1 - q0) * v), .006, "mark_line")
    for (x0, x1, z0, z1), sides in S.VENTS:
        if b.on(sides):
            D.vent(sh, soup, x0, x1, z0, z1, max(8, round((z1 - z0) / .038)))
    for (x0, x1, z0, z1), sides in S.SKIRT:
        if b.on(sides):
            D.louver(sh, soup, [(x0, z1), (x1, z1), (x1, z0), (x0, z0)], 12)
    if S.COVER and b.on("b"):
        D.cable_cover(sh, soup, *S.COVER, 1.462, 4.225, 4.180)


# ---- 屋根 -----------------------------------------------------------------------
def roof(sh, soup):
    """屋根の左半分（左右対称）"""
    def slab(d0, d1, y0, y1, h0, h1, mat, ny=4):
        """屋根の面に沿う板（h0〜h1 の高さ）"""
        y = np.linspace(y0, y1, ny)
        A, B = sh.top(np.stack([y * 0 + d0, y], 1)), sh.top(np.stack([y * 0 + d1, y], 1))
        a, b, n = sh.pos(A), sh.pos(B), sh.nor(A)
        soup.quads(a + n * h1, b + n * h1, n, None, mat)
        for p, s in ((a, 1), (b, -1)):
            soup.quads(p + n * h0, p + n * h1, [s, 0, 0], None, mat)

    def grille(d0, d1, y0, y1, n):
        """1 ます: 横の羽根と、まわりの細い縁、網"""
        w = (d1 - d0) / n
        for k in range(n):
            slab(d0 + w * (k + .18), d0 + w * (k + .66), y0, y1, -.026, -.006, "grille", 2)
        for u in (.33, .67):
            y = y0 + (y1 - y0) * u
            slab(d0, d1, y - .006, y + .006, -.030, -.004, "ac_frame", 2)
    y = S.E_AC_Y
    for _a0, a1, a2, _a3 in S.AIRCONS:
        g, h = np.sign(a2 - a1), (a2 - a1) / 2
        for i in range(2):
            for j in range(2):
                e = sorted((a1 + h * j + g * .018, a1 + h * (j + 1) - g * .018))
                grille(*e, i * y / 2 + .035, (i + 1) * y / 2 - .035, 9)
        q = np.array([(d, v) for d in np.linspace(min(a1, a2) - .03, max(a1, a2) + .03, 4) for v in (y + .02,)] + [(d, v) for d in (a1 - g * .03, a2 + g * .03) for v in (.12, .45, .78)])
        bolts(sh, soup, sh.top(q), .008, "bolt", .004, 6)
    if S.HEAD:
        a, c, y0, y1, nx, ny = S.AC_F
        w, h = (y1 - y0) / nx, (c - a) / ny
        for i in range(nx):
            for j in range(ny):
                grille(a + h * j + .022, a + h * (j + 1) - .022, y0 + w * i + .020, y0 + w * (i + 1) - .020, 8)
        bolts(sh, soup, sh.top([(d, v) for d in (a - .04, c + .04) for v in np.linspace(.10, .86, 5)] + [(d, y1 + .04) for d in np.linspace(a, c, 5)]), .008, "bolt", .004, 6)
        a, c, y = S.LID_F                                      # ねじ止めの蓋のねじ
        q = [(d, y - .06) for d in np.arange(a + .20, c - .10, .125)] + [(a + .045, v) for v in np.arange(.06, .60, .125)] + [(c - .045, v) for v in np.arange(.06, y - .22, .125)]
        bolts(sh, soup, sh.top(q), .0085, "bolt", .004, 6)
        a, c, y = S.LIGHT_F
        bolts(sh, soup, sh.top([(d, v) for d in (a + .04, c - .04) for v in np.linspace(.08, y - .06, 6)]), .008, "bolt", .004, 6)
        q = sh.top([(4.500, .490), (4.500, .505), (4.515, .550), (4.530, .600), (4.535, .628), (4.535, .640)])      # 前面窓の上の短い取っ手 [写真]
        tube(soup, sh.pos(q) + sh.nor(q) * np.array([-.01, .030, .040, .040, .030, -.01])[:, None], .008, "bolt", 8)
        f = S.ENDS[-1][0]                                      # 検電アンテナ
        d0, d1, _y = S.H_ANT
        q = sh.top([(f(d0 + .05), 0), (f(d0 + .09), 0), (f(d1 - .09), 0), (f(d1 - .05), 0)])
        P, N = sh.pos(q), sh.nor(q)
        P[:, 1] = 0
        tube(soup, P + N * np.array([-.055, .030, .030, -.055])[:, None], .013, "insulator", 10)
        for b0, b1, w in S.H_LIDS:
            bolts(sh, soup, sh.top([(f(u), w - .045) for u in np.linspace(b0 + .06, b1 - .06, 5)] + [(f(u), v) for u in (b0 + .05, b1 - .05) for v in (.10, .34)]), .007, "bolt", .004, 6)
    for f, e, _s in S.ENDS:
        if S.HEAD:
            continue
        if e.get("lid"):                                       # 四角いふたのねじ
            b0, b1, w = S.E_LID
            q = [(f(b0 + .05 + (b1 - b0 - .1) * k / 7), w - .045) for k in range(8)] + [(f(u), v) for u in (b0 + .05, b1 - .05) for v in (.10, .34, .58)]
            bolts(sh, soup, sh.top(q), .007, "bolt", .004, 6)
        elif not e.get("pit"):                                 # 屋根板の継ぎ目のねじ
            b, y = S.E_PLATE
            q = [(b - .03, v) for v in (.10, .30, .55, 1.05)] + [(b - .20 - .25 * k, y + .03) for k in range(4)]
            bolts(sh, soup, sh.top([(f(p[0]), p[1]) for p in q]), .007, "bolt", .004, 6)


# ---- 標記 -----------------------------------------------------------------------
def logo(sh, s, f, right):
    """Max のマーク。外から見て M がいつも左に来る。車端からの位置 b で置く [写真]"""
    k = S.LOGO_PX
    w, h = T.RECT["max"][2] / T.LOGO_K, T.RECT["max"][3] / T.LOGO_K
    y0 = S.LOGO_Y[S.LIVERY]
    a, c = sorted((f(S.LOGO_B[0]), f(S.LOGO_B[1])))
    zt = S.OLD_Z[1] if S.LIVERY == "green" else float(body.band_z(a, 0))
    z1 = zt + (846 - y0) * k
    left = (300 - T.LOGO_ORG[0]) * k                           # 画像の左の余白
    # 左側面では前（d の小さい方）が左、右側面では後ろが左
    d0, d1 = (c + left - w * k, c + left) if right else (a - left, a - left + w * k)
    D.decal(sh, s, "max", d0, d1, z1 - h * k, z1, right, False, .003, (6, 10))


def decals(sh, variant):
    """1 両分の標記"""
    s = Soup()
    for right in (False, True):
        put = lambda name, d0, d1, z0, z1, **k: D.decal(sh, s, name, d0, d1, z0, z1, right, **k)
        for d, z in S.NOSMOKE:
            put("nosmoke", d - .048, d + .048, z - .048, z + .048)
        for q in S.CARNO:
            put(f"no{S.NO}", *q)
        put(f"number{S.NO}", *S.NUMBER)
        for d in S.CLOVER:
            put("green", d - .122, d + .122, 3.500 - .122, 3.500 + .122, n=(1, 3))
        for f in S.LOGOS:
            logo(sh, s, f, right)
        if S.HEAD:
            put("jr", *S.JR_F)
            put("m1", 7.000, 7.100, .735, .785)
            if right:                                          # 前面窓の編成番号（向かって左の上）
                g = np.linspace(0, 1, 5)
                a, b, c, e = np.array(S.SCREEN_NO)
                u0, v0, u1, v1 = T.rect_uv("unit")
                (P0, N, t0), (P1, _n, t1) = [(sh.pos(q, .0015) * [1, -1, 1], sh.nor(q) * [1, -1, 1], np.stack([u0 + (u1 - u0) * g, g * 0 + v], 1))
                                             for q, v in ((sh.top((p + (r - p) * g[:, None]) * [1, -1]), v) for p, r, v in ((a, b, v0), (e, c, v1)))]
                i, j = np.arange(4), np.arange(1, 5)
                for A, B, C, ta, tb, tc in ((P0[i], P0[j], P1[j], t0[i], t0[j], t1[j]), (P0[i], P1[j], P1[i], t0[i], t1[j], t1[i])):
                    s.add(np.stack([A, B, C], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([ta, tb, tc], 1), "mark")
    return s


def build(bl_, br_):
    """1 両分の外装の部品 (soup)。bl_, br_ = 左右の skin.Builder"""
    sh = bl_.sh
    sym, out = Soup(), Soup()
    D.wells(sh, sym, bl_)
    for d in S.BOGIE_D:                                        # 台車の上の台枠（向こう側の切り欠きを隠す）[推]
        box(sym, (X(d), .30, 1.040), np.eye(3), (1.62, .30, .098), "under_dark", .010)
        for u in (-1.0, 1.0):
            box(sym, (X(d + u * .62), .76, 1.070), np.eye(3), (.10, .76, .068), "under_dark", .008)
    roof(sh, sym)
    if S.HEAD:
        plow(sh, sym)
        wiper(sh, sym)
    out.merge(sym).merge(sym.mirrored())
    for b in (bl_, br_):
        s = Soup().merge(b.trim)
        side(sh, s, b)
        out.merge(s if b.side == "L" else s.mirrored())
    return out


end_gear, coupler = D.end_gear, D.coupler
_ = resample
