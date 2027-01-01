"""室内: 運転台、乗務員室、出入り台、客室（普通車 3 + 2 席、グリーン車 2 + 2 席）。

更新車は、座席の橙と緑・2 列の丸い蛍光灯・木目調の仕切り・窓の間の細い板を、K 編成の車内写真を見て作った。登場時の姿は、
鉄道博物館の 222-35 の車内写真から、灰色の座席・青いひじ掛け・窓の脇に束ねたカーテン・茶色の通路を写した。
席数は公表値。部屋の仕切りの位置と寸法は、窓と扉の位置から割り付けた推定（models/s200/REFERENCES.md）。

座席の向き: 更新車は全席が新潟方。登場時の 3 人掛けは向きが変わらず、車両の中央から外へ半分ずつ向く（集団離反型）[公]。
"""
import math

import numpy as np

import spec as S
from common import e2
from lib.shapes import EYE, UP, box, disc, extrude, lathe, pad, tube
from lib.soup import Patch, Soup, inside, rrect, unit
from surf import SMEAN

_i = e2("interior")
outline, half_width, wall, slab, panel = _i.outline, _i.half_width, _i.wall, _i.slab, _i.panel
WALL, WALL_CAB = .090, .055                                  # 外板から内張りまで
D_FRONT = 2.68                                               # 運転台の前端
D_CAB, D_CREW = 4.800, 5.800                                 # 運転室の後ろの壁、乗務員室の後ろの壁 [推]
Z_F, Z_CAB, Z_ENT = S.Z_FLOOR, 2.300, 3.300                  # 床、運転室の高い床 [推]、出入り台の天井
Z_SILL = 2.205                                               # 窓の下の見切り
SEAT_W, ARM = .430, .045                                     # 普通車の座席の幅とひじ掛け
GREEN_W, GREEN_ARM = .480, .095
RACK = .985                                                  # 荷棚の前縁の半幅
X = lambda d: S.X_TIP - d


def top(d):
    """壁の上端。パンタグラフの平らな床の下では、床の裏まで"""
    return S.Z_DECK - .05 if S.PAN_D and S.PAN_D[0] - .05 < d < S.PAN_D[1] + .05 else 5


def ends():
    """客室の前後の端の区画 [(仕切りの d, 外の端の d, 客室を向く向き, 便所などの始まりの d か None)]"""
    a, b = S.STYLE["saloon"]
    out = []
    for w, e, s in ((a, D_CREW if S.HEAD else S.D0 + .06, -1), (b, S.D_END - .06, 1)):
        q = [x for d in S.STYLE["doors"] for x in d["box"][:2] if min(w, e) < x < max(w, e)]
        lav = (max(q) if s > 0 else min(q)) + .17 * s if q else w + .10 * s
        out.append((w, e, s, lav if abs(e - lav) > .9 and not (S.HEAD and s < 0) else None))
    return out


# ---- 内張り ---------------------------------------------------------------------
def floor_z(d):
    return np.where(S.HEAD & (np.asarray(d, float) < D_CAB), Z_CAB, Z_F) - .03


def lining(b, soup):
    """窓と扉の開口がある内張り。面は室内を向く。窓の下から床までは別の色"""
    sh = b.sh
    e = S.D_END - .06
    ds = np.concatenate([np.arange(D_FRONT, 9.0, .13), np.arange(9.0, 24.8, .9), [e]]) if S.HEAD else np.linspace(S.D0 + .06, e, 28)
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], np.linspace(0, SMEAN * .80, 50)
    patch, holes = Patch(us, vs, .02), []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(*w[:5], .018) for w in b.S["windows"]]
    n = len(wins)
    wins += [(*q["box"], .018) for q in b.S["small"]] + [(*w, .018) for w in ([S.CREW_WIN] if S.HEAD else []) + [q["win"] for q in S.STYLE["doors"]]]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        c = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), f)
        o = sh.shift(b.rr(x0, x1, z0, z1, r, 9, .12), -.034) if i < n else c           # 客窓の内側は少し広がった丸い枠
        cut(o)
        soup.quads(sh.pos(c, -.02), sh.pos(o, -WALL - .002), unit(sh.pos(sh.shift(c, .02)) - sh.pos(c)), None, "reveal", True)
    a = D_CREW if S.HEAD else ds[0]
    g = np.linspace(a, e, 30)
    patch.line(sh.uv(sh.side(np.stack([g, g * 0 + Z_SILL], 1))), False)                # 見切り
    if S.HEAD:
        cut(sh.pt(b.clip(sh.uv(b.loops["screen"]))), False)
        patch.line(sh.uv(np.stack([np.full(50, D_CAB), np.linspace(0, .80, 50)], 1)), False)
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep = np.ones(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    pc = sh.pt(c)
    zc = sh.pos(pc)[:, 2]
    keep &= zc > floor_z(pc[:, 0]) - .06
    tri, pc, zc = tri[keep], pc[keep], zc[keep]
    pt = sh.pt(uv)
    P, N = sh.pos(pt) - sh.nor(pt) * np.where(S.HEAD & (pt[:, 0] < D_CAB + .01), WALL_CAB, WALL)[:, None], -sh.nor(pt)
    if S.PAN_D:
        P[:, 2] = np.where((pt[:, 0] > S.PAN_D[0] - .05) & (pt[:, 0] < S.PAN_D[1] + .05), np.minimum(P[:, 2], S.Z_DECK - .05), P[:, 2])
    m = np.where(zc < Z_SILL, "lower", "liner")
    soup.add(P[tri], N[tri], None, np.where(S.HEAD & (pc[:, 0] < D_CAB), "liner_cab", m).astype(object))


# ---- 部屋 -----------------------------------------------------------------------
def rooms(sh, soup, full):
    a, b = S.STYLE["saloon"]
    if S.HEAD:
        slab(sh, soup, D_CAB, D_CREW, Z_F, 1, "floor_deck")
        slab(sh, soup, D_FRONT + .2, D_CAB, Z_CAB, 1, "floor_cab", WALL_CAB)
        wall(sh, soup, D_CAB, Z_F, top(D_CAB), None, "liner_cab", WALL_CAB)
        wall(sh, soup, D_CREW, Z_F, top(D_CREW), None, "panel_grey")
    slab(sh, soup, a, b, Z_F, 1, "carpet" if S.GREEN else "floor_side")
    for d, e, s, lav in ends():                                       # 客室の仕切りと、その外側。s = 客室を向く側（x の向き）
        d0, d1 = sorted((d, e))
        slab(sh, soup, d0, d1, Z_F, 1, "floor_deck")
        slab(sh, soup, d0, d1, Z_ENT, -1, "ceiling_mid")
        if not S.HEAD or s > 0:
            wall(sh, soup, e, Z_F, top(e), (.40, 3.18), "panel_grey")
        if lav is not None:                                           # 便所・洗面所・機器室: 通路の両側の壁と扉
            if abs(lav - d) > .2:
                wall(sh, soup, lav, Z_F, top(lav), (.45, 3.12), "panel_grey")
            soup.polygon(np.array([(X(lav), .47, Z_F), (X(e), .47, Z_F), (X(e), .47, Z_ENT), (X(lav), .47, Z_ENT)]), [0, -1, 0], None, "panel_grey")
            n = max(1, int(abs(e - lav) / 1.02))
            for q in lav + (e - lav) * (np.arange(n) + .5) / n:
                box(soup, (X(q), .468, 2.25), EYE, (.34, .006, .90), "door_in", .003)
                box(soup, (X(q) - .26, .456, 2.25), EYE, (.012, .010, .09), "alu", .003)
        for q in np.arange(d0 + .55, d1 - .3, 1.6):
            box(soup, (X(q), 0, Z_ENT - .004), EYE, (.30, .09, .006), "light")
        wall(sh, soup, d, Z_F, top(d), (.38, 3.10), back=(-s, "panel_grey"))
        for k in (s, -s):                                             # 引き戸。縦長の丸い窓 [写真]
            x = X(d) + k * .012
            box(full, (x, 0, .5 * (Z_F + 3.10)), EYE, (.012, .378, .5 * (3.10 - Z_F) - .004), "partition" if S.NEW else "door_brown", .003)
            r, z0, z1 = (.080, 2.02, 2.80) if S.NEW else (.130, 1.95, 2.85)
            for g, m, o_ in ((.014, "alu", .0124), (0, "gap", .0130)):
                o = rrect(-r - g, r + g, z0 - g, z1 + g, (r + g) * (.98 if S.NEW else .55), 8)
                full.polygon(np.c_[np.full(len(o), x + k * o_), o], [k, 0, 0], None, m)
        x = X(d) + s * .025
        box(full, (x + s * .020, 0, 3.205), EYE, (.020, .58, .065), "sign_dark" if S.NEW else "liner", .010)         # 扉の上の表示器
        q = lambda y0, y1, h: np.array([(x + s * .0406, y, 3.205 + z) for y, z in ((y0, -h), (y1, -h), (y1, h), (y0, h))])
        if S.NEW:
            full.polygon(q(-.34, .34, .034), [s, 0, 0], None, "gap")
            full.polygon(q(-.28, .20, .022) + [s * .0004, 0, 0], [s, 0, 0], None, "screen_led")
        for y in (-.80, .80):                                         # 額の広告
            panel(full, x, s, y - .22, y + .22, 2.62, 2.93, "alu")
            panel(full, x + s * .004, s, y - .20, y + .20, 2.64, 2.91, "poster_g" if y * s > 0 else "poster")


def saloon(sh, soup, full):
    d0, d1 = S.STYLE["saloon"][0] + .025, S.STYLE["saloon"][1] - .025
    x0, x1 = X(d1), X(d0)
    c = (.3, 2.2)
    D = 14
    yw = half_width(sh, D, 3.02)
    ex = lambda prof, mat, to=c: extrude(soup, x0, x1, prof, mat, to)
    # 天井: 中央の板、2 列の蛍光灯、荷棚の奥へ丸く下がる側の天井
    ex([(0, 3.560), (.26, 3.556), (.335, 3.548)], "ceiling")
    if S.NEW:
        ex([(.335, 3.548), (.350, 3.520), (.395, 3.502), (.450, 3.498), (.505, 3.506), (.548, 3.526), (.560, 3.548)], "light")
    else:
        ex([(.335, 3.548), (.345, 3.540), (.550, 3.530), (.560, 3.546)], "light")
    ex([(.560, 3.547), (.80, 3.535), (.98, 3.500), (1.12, 3.430), (1.23, 3.325), (1.31, 3.20), (half_width(sh, D, 3.10), 3.10)], "ceiling_mid")
    p = S.SEAT_PITCH
    for d in np.arange(d0 + .6, d1 - .2, 1.18):                       # 蛍光灯の継ぎ目
        if S.NEW:
            box(soup, (X(d), .450, 3.512), EYE, (.050, .112, .018), "panel_grey", .010)
    for d in np.arange(d0 + .3, d1 - .2, .39 if S.NEW else 1.18):     # 中央の天井板の桟
        box(soup, (X(d), .165, 3.556), EYE, (.008, .165, .006), "ceiling_mid", .002)
    # 荷棚: 丸い前縁と、下面。窓の上の丸い幕板に座席番号の札が並ぶ
    ex([(RACK + .03, 3.082), (yw + .03, 3.060)], "rack", (1.2, 4.0))
    ex([(RACK + .03, 3.082), (RACK + .008, 3.074), (RACK, 3.052), (RACK, 3.030), (RACK + .010, 3.008), (RACK + .034, 2.998)], "rack", (0, 3.04))
    ex([(RACK + .034, 2.998), (1.27, 2.978)], "rack_low", (.8, 2.0))
    ex([(1.27, 2.978), (1.33, 2.975), (1.39, 2.960), (half_width(sh, D, 2.925), 2.925)], "liner", (.8, 2.0))
    for d in np.arange(d0 + .8, d1, 2 * p):                           # 荷棚の受け
        box(soup, (X(d), .5 * (RACK + yw), 3.055), EYE, (.012, .5 * (yw - RACK), .030), "rack", .004)
    yn = half_width(sh, D, 2.945) - .03
    for w in S.STYLE["rows"]:
        box(soup, (X(w) - .02, yn, 2.948), [[1, 0, 0], unit([0, 1, -.35]), unit([0, .35, 1])], (.110, .003, .016), "tag", .001)
    yh = lambda z: half_width(sh, D, z)
    wins = S.WINDOWS
    for p_, q in zip(wins[:-1], wins[1:]):
        m = .5 * (p_[1] + q[0])
        if q[0] - p_[1] > .7:
            continue
        xx = X(m)
        if S.NEW:                                                     # 窓の間の細い縦の板と、細長い穴 [写真]
            z = np.linspace(2.225, 2.915, 6)
            y = np.array([yh(v) for v in z])
            for g in (-.056, .056):
                e = np.c_[np.full(6, xx + g), y - .010, z]
                soup.quads(e, e + [0, .012, 0], [np.sign(g), 0, 0], None, "liner")
            soup.quads(np.c_[np.full(6, xx - .056), y - .010, z], np.c_[np.full(6, xx + .056), y - .010, z], [0, -1, 0], None, "reveal")
            box(soup, (xx, yh(2.60) - .0105, 2.60), EYE, (.007, .0012, .055), "gap")
        else:
            curtain(soup, xx, yh)
    y = yh(Z_SILL)                                                    # 窓の下の見切り
    box(soup, (.5 * (x0 + x1), y - .004, Z_SILL), EYE, (.5 * (x1 - x0), .012, .013), "liner", .004)
    for d in np.arange(d0 + .5, d1 - .1, p if S.NEW else 2 * p):      # 下の壁の継ぎ目
        z = np.array([1.42, 1.8, 2.19])
        y = np.array([yh(v) for v in z]) - .0015
        soup.quads(np.c_[np.full(3, X(d) - .003), y, z], np.c_[np.full(3, X(d) + .003), y, z], [0, -1, 0], None, "alu" if S.NEW else "door_brown")
    y = min(half_width(sh, D, q) for q in (Z_F, 1.38))                # 床の縁の暖房のふた
    box(soup, (.5 * (x0 + x1), y - .030, Z_F + .055), EYE, (.5 * (x1 - x0), .034, .055), "rack", .008)
    # 通路の床
    ya, yb = aisle(sh)
    g = np.linspace(x0, x1, 30)
    A, B = np.c_[g, np.full(len(g), ya), np.full(len(g), Z_F + .002)], np.c_[g, np.full(len(g), yb), np.full(len(g), Z_F + .002)]
    for i in range(len(g) - 1):
        q = np.array([A[i], A[i + 1], B[i + 1], B[i]])
        uv = (q[:, :2] - [0, ya]) / .55
        full.add(q[[[0, 1, 2], [0, 2, 3]]], UP, uv[[[0, 1, 2], [0, 2, 3]]], "carpet" if S.GREEN else "floor")


def curtain(s, xc, yh):
    """窓の間に束ねた横引きカーテンと、帽子掛け [写真 222-35]"""
    z = np.array([2.930, 2.80, 2.62, 2.47, 2.44, 2.41, 2.30])
    w = np.array([.082, .076, .062, .046, .042, .048, .070])
    k = np.linspace(-1, 1, 13)
    f = np.where(np.arange(13) % 2, .030, .004)
    P = np.stack([np.stack([xc + a * k, yh(v) - .012 - f * (a / .082), np.full(13, v)], 1) for v, a in zip(z, w)])
    for a, b in zip(P[:-1], P[1:]):
        for i in range(12):
            n = unit(np.cross(a[i + 1] - a[i], b[i] - a[i]))
            s.quads(a[[i, i + 1]], b[[i, i + 1]], n if n[1] < 0 else -n, None, "curtain")
    box(s, (xc, yh(2.44) - .034, 2.44), EYE, (.045, .010, .010), "cover_white", .004)
    box(s, (xc + .070, yh(2.86) - .020, 2.86), EYE, (.010, .022, .016), "alu", .004)


# ---- 座席 -----------------------------------------------------------------------
def seat_y(sh):
    return min(half_width(sh, 14, Z_F + h) for h in (.15, .62, 1.1)) - .030


def niigata():
    """車両自身の座標で、新潟方がどちらか（+1 = +x）。222 形だけが前を新潟へ向ける"""
    return 1 if S.HEAD and not S.FIRST else -1


def sea():
    """3 列席のある海側が、車両自身の座標の左（+1）か右（-1）か"""
    return -niigata()


def widths(n, green=False):
    w, a = (GREEN_W, GREEN_ARM) if green else (SEAT_W, ARM)
    return a + n * (w + a)


def aisle(sh):
    y, g = seat_y(sh), S.GREEN
    a, b = -y + widths(2, g) - .06, y - widths(2 if g else 3, g) + .06
    return (a, b) if sea() > 0 else (-b, -a)


def seat(n, mats, kind):
    """n 席並び。kind = "o" 登場時、"n" 更新車、"g" グリーン車。mats = 壁側からの布。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ"""
    s = Soup()
    g, old = kind == "g", kind == "o"
    W, A = (GREEN_W, GREEN_ARM) if g else (SEAT_W, ARM)
    h, k = (.86, math.radians(14)) if g else (.79, math.radians(11))
    deep = 1.15 if g else 1.0
    up = np.array([-math.sin(k), 0, math.cos(k)])
    ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), up])
    piv = np.array([-.17, 0, .40])
    at = lambda f, y, u: piv + ax[0] * f + up * u + [0, y, 0]
    a2 = math.radians(5)
    cu = np.array([[-math.sin(a2), 0, math.cos(a2)], [0, 1.0, 0], [math.cos(a2), 0, math.sin(a2)]])
    arm, top = ("arm_gold", "arm_brown") if g else ("seat_dark", "arm_blue") if old else ("seat_arm", "seat_arm")
    for i in range(n):
        y = -(A + W / 2 + i * (W + A))
        m = mats[i]
        pad(s, (.075, y, .385), cu, (.150 * deep, W - .004, .50), m, .05, .045, .30)
        if old:                                                                         # 両脇の暗い布と、間の明るい布
            pad(s, at(-.006, y, h / 2), ax, (.112, W + .014, h), "seat_dark", .085, .042)
            pad(s, at(.012, y, h / 2 - .03), ax, (.100, W - .110, h - .07), m, .03, .020, .30)
        else:
            pad(s, at(0, y, h / 2), ax, (.118 * deep, W + .012, h), m, .085, .042, .30, .05)
            pad(s, at(.046, y, .19), ax, (.045, W - .08, .28), m, .06, .022, .30)
        if g:                                                                           # 枕と、耳の張り出し
            pad(s, at(.060, y, h - .155), ax, (.090, .300, .170), "cover_white", .045, .038)
            for v in (-1, 1):
                pad(s, at(.045, y + v * (W / 2 - .030), h - .16), ax, (.110, .070, .26), m, .03, .030, .30)
        else:
            w = .335 if old else .290
            pad(s, at(-.002, y, h - .125), ax, (.132, w, .270), "cover_white", .012, .040)
        pad(s, at(-.062 * deep, y, .34), ax, (.022, W - .05, .50), "seat_side", .03, .008)                # 背面の板とテーブル
        box(s, at(-.075 * deep, y, .60), ax, (.006, .030, .012), "gap", .002)
        pad(s, at(-.070 * deep, y, .16), ax, (.022, W - .12, .14), "seat_net", .02, .008)                 # 網袋
    for i in range(n + 1):
        y = -(A / 2 + i * (W + A))
        edge = i in (0, n)
        pad(s, (.050, y, .612), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.046, A + (.012 if edge else 0), .44), top, .020, .018)
        if edge or g:
            pad(s, (.030, y, .440), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (A - .008, .42, .31), arm, .05, .014)
            if g:
                pad(s, (.245, y, .46), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (A - .002, .050, .33), "arm_gold", .02, .012)
        else:
            box(s, (-.10, y, .50), EYE, (.030, .015, .11), "seat_side", .004)
    L = A + n * (W + A)
    box(s, (.03, -L / 2, .275), EYE, (.17, L / 2 - .05, .030), "seat_side", .008)
    for y in (-.25 * L, -.75 * L):
        box(s, (.03, y, .13), EYE, (.06, .05, .13), "seat_side", .012)
        box(s, (.03, y, .016), EYE, (.22, .06, .012), "seat_side", .006)
    return s


def seat_row(sh, name):
    """1 列分の座席。原点 = 床の上・車体の中心。名前は seat_rows() のもの: 種類_3（2）人側の席数と向き_反対側の席数と向き"""
    y = seat_y(sh)
    kind, *sides = name.split("_")[1:]
    out = Soup()
    for q, sd in zip(sides, (sea(), -sea())):
        n, f = int(q[0]), 1 if q[1] == "F" else -1
        if not n:
            continue
        mats = ["seat_gc"] * n if kind == "g" else ["seat_f"] * n if kind == "o" else (["seat_o", "seat_n", "seat_o"] if n == 3 else ["seat_n", "seat_o"])[:n]
        s = seat(n, mats, kind)                                    # 壁が +y 側、+x を向く
        if f < 0:                                                  # 後ろ向き: 180 度回すと壁が -y 側になる
            s.P = [np.asarray(p) * [-1, -1, 1] for p in s.P]
            s.N = [np.asarray(p) * [-1, -1, 1] for p in s.N]
        if sd * f < 0:
            s = s.mirrored()
        s.P = [np.asarray(p) + [0, sd * y, 0] for p in s.P]
        out.merge(s)
    return out


def seat_rows():
    """[(メッシュの名前, d)]。F = 車両自身の +x を向く。席数は公表値になるように端の列を減らす"""
    ds, f = S.STYLE["rows"], niigata()
    n3, n2 = (2, 2) if S.GREEN else (3, 2)
    lack = len(ds) * (n3 + n2) - S.CAR["seats"]
    d = lambda v: "F" if v > 0 else "B"
    kind = "g" if S.GREEN else "n" if S.NEW else "o"
    mid = .5 * (ds[0] + ds[-1])
    out = []
    for i, c in enumerate(ds):
        b = n2 - (lack if i == len(ds) - 1 else 0)
        t = f
        if kind == "o":                                            # 集団離反型: 前半は前（+x）、後半は後ろを向く
            t = 1 if c < mid else -1
        out.append((f"Seats_{kind}_{n3}{d(t)}_{max(b, 0)}{d(f)}", c - .05 * f))
    return out


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """高い位置の運転台: 計器盤、ハンドル、運転席と助士席、後ろの壁の機器箱 [推]"""
    yd = .42                                                          # 運転席は左
    top = Z_CAB + .93
    d = np.concatenate([np.linspace(D_FRONT, 3.40, 9), [3.45, 3.48]])
    k = np.linspace(-1, 1, 25)
    P = np.empty((len(d), len(k), 3))
    for i, e in enumerate(d):
        o = outline(sh, e, .05)
        z = top if i < len(d) - 2 else (top - .010, top - .055)[i - len(d) + 2]
        y = k * half_width(sh, e, 2.95, .05)
        m = int(np.argmax(o[:, 0])) + 1
        P[i] = np.stack([np.full(len(k), X(e)), y, np.minimum(np.interp(np.abs(y), o[:m, 0], o[:m, 1]), z)], 1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., 2:].mean())
    i, j = [a.ravel() for a in np.mgrid[0:len(d) - 1, 0:len(k) - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, "desk_dark")
    edge = [np.array([(X(e), g * (half_width(sh, e, z, .06) - .01), z) for g in (-1, 1)])
            for e, z in ((3.48, top - .055), (3.56, top - .245), (3.86, top - .270), (3.86, top - .320), (3.76, top - .345), (3.68, Z_CAB))]
    A, B, C, D, E, F = edge
    for a, b, n, m in ((A, B, (-.87, 0, .48), "desk"), (B, C, (0, 0, 1), "desk"), (C, D, (-1, 0, 0), "desk_dark"), (D, E, (0, 0, -1), "desk_dark"), (E, F, (-1, 0, .1), "desk")):
        s.quads(a, b, n, None, m)
    pn = unit([-.92, 0, .39])
    pa = np.array([pn, [0, 1.0, 0], unit(np.cross(pn, [0, 1.0, 0]))])
    pt = lambda y, u: (A[0] * (1 - u) + B[0] * u) * [1, 0, 1] + [0, y, 0]
    if S.NEW:
        for y, hw in ((yd, .145), (yd - .32, .145), (yd - .64, .145)):
            box(s, pt(y, .5) + pn * .008, pa, (.010, hw, .085), "desk_dark", .004)
            c = pt(y, .5) + pn * .0188
            s.polygon(np.array([c + pa[1] * a * (hw - .018) + pa[2] * b * .068 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]), pn, None, "screen")
    else:                                                             # 丸い計器が並ぶ黒い盤
        box(s, pt(yd - .05, .5) + pn * .008, pa, (.010, .46, .092), "desk_dark", .004)
        for y, r in ((yd + .28, .055), (yd + .13, .055), (yd - .06, .078), (yd - .25, .055), (yd - .40, .055)):
            lathe(s, pt(y, .5) + pn * .018, pn, [(r, 0), (r, .006), (r - .008, .007)], "alu", 20)
            disc(s, pt(y, .5) + pn * .0195, pn, r - .008, "cover_white", 20)
            tube(s, [pt(y, .5) + pn * .022, pt(y, .5) + pn * .022 + pa[1] * r * .4 + pa[2] * r * .5], .003, "gap", 4)
    for i in range(9):
        disc(s, pt(yd - .84 - .04 * (i % 5), .35 + .25 * (i // 5)), pn, .010, ("lever", "tail_lamp", "seat_arm")[i % 3], 10, .008)
    zt = top - .262
    for y in (yd + .25, yd - .27):                                    # 左右のハンドル
        lathe(s, (X(3.70), y, zt), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(3.71), y, zt + .110), EYE, (.016, .062, .014), "desk_dark", .006)
    box(s, (X(3.68), yd + .52, zt + .02), EYE, (.030, .10, .022), "seat_arm", .008)
    for y, dd in ((yd, 4.28), (-.52, 4.40)):                          # 運転席と助士席
        x = X(dd)
        q = math.radians(10)
        ax = np.array([(math.cos(q), 0, math.sin(q)), (0, 1.0, 0), (-math.sin(q), 0, math.cos(q))])
        pad(s, (x, y, Z_CAB + .415), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.12, .46, .44), "cab_seat", .07, .045)
        pad(s, (x - .255, y, Z_CAB + .72), ax, (.10, .45, .54), "cab_seat", .09, .045)
        pad(s, (x - .315, y, Z_CAB + 1.05), ax, (.08, .27, .14), "cab_seat", .05, .035)
        lathe(s, (x, y, Z_CAB), UP, [(.19, 0), (.19, .02), (.06, .035), (.055, .36)], "desk_dark", 24)
        for g in (-1, 1):
            box(s, (x - .04, y + g * .265, Z_CAB + .62), EYE, (.15, .024, .018), "seat_arm", .008)
    w = X(D_CAB) + .035                                               # 後ろの壁: 扉と機器箱
    box(s, (w, -.05, Z_CAB + .68), EYE, (.012, .28, .66), "desk", .006)
    for y in (-.95, .75):
        box(s, (w + .06, y, Z_CAB + .95), EYE, (.07, .34, .32), "desk", .012)
        for v in np.linspace(-.22, .22, 7):
            box(s, (w + .131, y, Z_CAB + .90 + v * .5), EYE, (.0008, .20, .006), "gap")


def build(bl_, br):
    """1 両の内装（座席を除く）。bl_, br = 左右の Builder"""
    sh = bl_.sh
    half, full = Soup(), Soup()
    for b in (bl_, br):
        s = Soup()
        lining(b, s)
        full.merge(s if b.side == "L" else s.mirrored())
    rooms(sh, half, full)
    saloon(sh, half, full)
    if S.HEAD:
        cab(sh, full)
    return half.merge(half.mirrored()).merge(full)
