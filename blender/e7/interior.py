"""室内: 運転台、乗務員室、出入り台、客室（普通車 3 + 2 席、グリーン車 2 + 2 席、グランクラス 2 + 1 席）、便所・洗面所の仕切り。

座席の形と色、天井・荷棚・仕切りの作りは、車内の写真 c07・c21〜c24 を見て作った。席数・座席の間隔・設備の並びは公表値。
寸法は写真計測ではなく、窓と扉の位置から割り付けた推定（models/e7/REFERENCES.md）。
座席はどの車両でも東京方を向き、3 列席は海側（グランクラスは 1 人掛けが海側）。12 号車は 180 度回して置くので、車両自身の座標では後ろ向きになる。
"""
import math

import numpy as np

import spec as S
from lib.shapes import EYE, UP, box, disc, extrude, lathe, pad, tube
from lib.soup import Patch, Soup, inside, rrect, unit
from surf import SMEAN

WALL, WALL_CAB = .090, .055                     # 外板から内張りまで
D_FRONT = 3.02                                  # 内張りの前の端（前照灯の箱の後ろ）
D_CAB, D_CREW = 7.18, 8.36                      # 運転室の後ろの壁、乗務員室の後ろの壁 [推]
Z_F, Z_CAB, Z_ENT = S.Z_FLOOR, 1.66, 3.22       # 床、運転室の床 [推]、出入り台の天井
DESK_D, DESK_Z = .40, Z_CAB - 1.55              # 運転台の部品の位置の補正
SEAT_W, ARM = .436, .040                        # 普通車の座席の幅とひじ掛け
GREEN_W, GREEN_ARM = .475, .090                 # グリーン車 [推]
GRAN_W, GRAN_ARM = .560, .110                   # グランクラス [推]
RACK = .985                                     # 荷棚の前縁の半幅
PLACES = dict(Seats=5, Seats_ABC=3, Seats_AB=2, Green=4, Green_1=3, Gran=3)        # 1 列の席数


def ends():
    """客室の前後の端の区画 [(仕切りの d, 外の端の d, 客室を向く向き (x), [便所などの部屋の (始まり, 終わり)])]"""
    a, b = S.STYLE["saloon"]
    out = []
    for w, e, s in ((a, D_CREW if S.HEAD else S.D0 + .06, -1), (b, S.D_END - .06, 1)):
        q = [x for d in S.STYLE["doors"] for x in d["box"][:2] if min(w, e) < x < max(w, e)]
        parts = [(w + .10 * s, e)]
        if q:                                                         # 扉の前は出入り台として空ける
            n, f = sorted((min(q) - .17, max(q) + .17), key=lambda x: abs(x - w))
            parts = [(w + .02 * s, n), (f, e)]
        out.append((w, e, s, [p for p in parts if (p[1] - p[0]) * s > .85 and not (S.HEAD and s < 0)]))
    return out


def X(d):
    return S.X_TIP - d


# ---- 内張り ---------------------------------------------------------------------
def floor_z(d):
    return np.where(S.HEAD & (np.asarray(d, float) < D_CAB), Z_CAB, Z_F) - .03


def lining(b, soup):
    """窓と扉の開口がある内張り。面は室内を向く"""
    sh = b.sh
    a, e = D_FRONT if S.HEAD else S.D0 + .06, S.D_END - .06
    ds = np.concatenate([np.arange(D_FRONT, 10.5, .13), np.arange(10.5, 25.0, .9), [e]]) if S.HEAD else np.linspace(a, e, 28)
    us, vs = sh.uv(np.stack([ds, ds * 0], 1))[:, 0], np.linspace(0, SMEAN * .80, 50)
    patch, holes, frames = Patch(us, vs, .02), [], []

    def cut(loop, closed=True):
        uv = sh.uv(loop)
        patch.line(uv, closed)
        holes.append(uv)
    wins = [(*w, .018) for w in b.S["windows"]]
    n = len(wins)
    wins += [(*w, .018) for w in ([S.CREW_WIN] if S.HEAD else []) + ([S.STYLE["crew"]] if S.STYLE["crew"] else []) + [q["win"] for q in S.STYLE["doors"]]]
    for i, (x0, x1, z0, z1, r, f) in enumerate(wins):
        base = b.rr(x0, x1, z0, z1, r, 9, .12)
        c = sh.shift(base, f)
        o = sh.shift(base, -.030) if i < n else c                    # 客窓の内側は少し広がった丸い枠
        cut(o)
        P, Q = sh.pos(c, -.02), sh.pos(o, -WALL - .002)
        soup.quads(P, Q, unit(sh.pos(sh.shift(c, .02)) - sh.pos(c)), None, "reveal", True)
        if i < n and S.GRAN:                                         # グランクラスの窓の、幅の広い象牙色の枠
            g = sh.uv(sh.shift(base, -.095))
            patch.line(g, True)
            frames.append(g)
    if S.HEAD:
        q = b.loops["screen"]                                         # 前面のガラス。内張りの前の端 (D_FRONT) より後ろだけ切り抜く
        k = int(np.argmax(q[:, 0] > D_FRONT))
        f = (D_FRONT - q[k - 1, 0]) / (q[k, 0] - q[k - 1, 0])
        q = np.vstack([[(D_FRONT, q[k - 1, 1] + f * (q[k, 1] - q[k - 1, 1]))], q[k:]])
        cut(q, False)
        holes[-1] = np.vstack([sh.uv(np.array([(D_FRONT - .01, 0.0), (D_FRONT - .01, q[0, 1])])), holes[-1]])
        patch.line(sh.uv(np.stack([np.full(50, D_CAB), np.linspace(0, .80, 50)], 1)), False)
    uv, tri = patch.triangulate()
    c = uv[tri].mean(1)
    keep, ivory = np.ones(len(c), bool), np.zeros(len(c), bool)
    for p in holes:
        keep &= ~inside(p, c)
    for p in frames:
        ivory |= inside(p, c)
    pc = sh.pt(c)
    keep &= sh.pos(pc)[:, 2] > floor_z(pc[:, 0]) - .06
    tri, pc, ivory = tri[keep], pc[keep], ivory[keep]
    pt = sh.pt(uv)
    P, N = sh.pos(pt) - sh.nor(pt) * np.where(S.HEAD & (pt[:, 0] < D_CAB + .01), WALL_CAB, WALL)[:, None], -sh.nor(pt)
    a, e = S.STYLE["saloon"]
    room = S.GRAN & (pc[:, 0] > a) & (pc[:, 0] < e)
    soup.add(P[tri], N[tri], None, np.where(S.HEAD & (pc[:, 0] < D_CAB), "liner_cab", np.where(ivory, "reveal", np.where(room, "wall_plum", "liner"))))


def outline(sh, d, off):
    """d での内張りの半断面 (y, z)。屋根の中心から床の中心へ"""
    q = np.linspace(0, 1, 120)
    pt = np.stack([q * 0 + d, q], 1)
    p = sh.pos(pt) - sh.nor(pt) * off
    p[0, 1] = p[-1, 1] = 0
    return p[:, 1:]


def half_width(sh, d, z, off=WALL):
    o = outline(sh, d, off)
    k = np.where(o[:, 1] >= z)[0][-1]
    f = (o[k, 1] - z) / (o[k, 1] - o[k + 1, 1])
    return float(o[k, 0] * (1 - f) + o[k + 1, 0] * f)


def wall(sh, soup, d, z0, z1, door=None, mat="panel_grey", off=WALL, t=.05, back=None):
    """横の仕切り壁（z0〜z1）。door = (半幅, 上端)。back = (向き, 材質): その向きの面だけ材質を変える"""
    o = outline(sh, d, off + .001)
    top = [(0, z1), (half_width(sh, d, z1, off), z1)] if z1 < o[0, 1] else []
    o = o[(o[:, 1] > z0) & (o[:, 1] < z1)]
    path = np.vstack([p for p in (top, o, [(half_width(sh, d, z0, off), z0)]) if len(p)])
    if door:
        w, h = door
        path = np.vstack([path, [(w, z0), (w, h), (0, h)]])
        a = np.array([(X(d) - t / 2, w, z0), (X(d) - t / 2, w, h), (X(d) - t / 2, 0, h)])
        soup.quads(a[:2], a[:2] + [t, 0, 0], [0, -1, 0], None, mat)
        soup.quads(a[1:], a[1:] + [t, 0, 0], [0, 0, -1], None, mat)
    else:
        path = np.vstack([path, [(0, z0)]])
    for s in (-1, 1):
        soup.polygon(np.c_[np.full(len(path), X(d) + s * t / 2), path], [s, 0, 0], None, back[1] if back and back[0] == s else mat)


def slab(sh, soup, d0, d1, z, up, mat, off=WALL):
    """床（up = 1）または天井（up = -1）"""
    g = np.linspace(d0, d1, 8 if S.HEAD and d0 < 11 else 2)
    e = np.array([(X(d), half_width(sh, d, z, off) + .01, z) for d in g])
    soup.quads(e * [1, 0, 1], e, [0, 0, up], None, mat)


# ---- 部屋 -----------------------------------------------------------------------
def rooms(sh, soup, full):
    a, b = S.STYLE["saloon"]
    face = "wall_plum" if S.GRAN else "gold"                          # 客室の側から見た仕切り
    leaf = "wood_dark" if S.GREEN else "wall_plum" if S.GRAN else "door_in"
    if S.HEAD:
        slab(sh, soup, D_CAB, D_CREW, Z_F, 1, "floor_deck")
        slab(sh, soup, D_FRONT + .3, D_CAB, Z_CAB, 1, "floor_cab", WALL_CAB)
        wall(sh, soup, D_CAB, Z_F, 5, None, "liner_cab", WALL_CAB)
        wall(sh, soup, D_CREW, Z_F, 5, None, "panel_grey")
    slab(sh, soup, a, b, Z_F, 1, "seat_shell" if S.GRAN or S.GREEN else "floor_side")
    for d, e, s, lav in ends():                                       # 客室の仕切りと、その外側。s = 客室を向く側（x の向き）
        d0, d1 = sorted((d, e))
        slab(sh, soup, d0, d1, Z_F, 1, "floor_deck")
        slab(sh, soup, d0, d1, Z_ENT, -1, "ceiling")
        if not S.HEAD or s > 0:
            wall(sh, soup, e, Z_F, 5, (.40, 3.10), "end_white")
        for p, q in lav:                                              # 便所・洗面所・乗務員室・荷物置場: 通路の両側の壁と扉
            for g in (p, q):
                if abs(g - d) > .2 and abs(g - e) > .1:
                    wall(sh, soup, g, Z_F, 5, (.45, 3.05), "panel_grey")
            soup.polygon(np.array([(X(p), .47, Z_F), (X(q), .47, Z_F), (X(q), .47, Z_ENT), (X(p), .47, Z_ENT)]), [0, -1, 0], None, "panel_grey")
            n = max(1, int(abs(q - p) / 1.02))
            for c in p + (q - p) * (np.arange(n) + .5) / n:
                box(soup, (X(c), .468, 2.22), EYE, (.34, .006, .90), "gold" if n > 1 else "liner", .003)
                box(soup, (X(c) - .26, .456, 2.25), EYE, (.012, .010, .09), "alu", .003)
        for q in np.arange(d0 + .55, d1 - .3, 1.6):
            box(soup, (X(q), 0, Z_ENT - .004), EYE, (.30, .09, .006), "light")
        wall(sh, soup, d, Z_F, 5, (.38, 3.05), "panel_grey", back=(s, face))
        for k in (s, -s):                                             # 引き戸（中央に縦長の窓）[写真 c21・c24]
            x = X(d) + k * .012
            box(full, (x, 0, .5 * (Z_F + 3.05)), EYE, (.012, .378, .5 * (3.05 - Z_F) - .004), leaf, .003)
            if not S.GRAN:
                for r, m, o_ in ((.074, "alu", .0124), (.062, "gap", .0130)):
                    o = rrect(-r, r, 1.96 - (r - .062), 2.86 + (r - .062), .03, 6)
                    full.polygon(np.c_[np.full(len(o), x + k * o_), o], [k, 0, 0], None, m)
        x = X(d) + s * .025
        for y in (-.42, .42):                                         # 扉の両側の縦の縁
            box(full, (x + s * .006, y, .5 * (Z_F + 3.05)), EYE, (.006, .016, .5 * (3.05 - Z_F)), "alu" if not S.GRAN else "wood_dark", .003)
        # 扉の上の表示器: 列車名と行先
        box(full, (x + s * .030, 0, 3.150), EYE, (.030, .62, .070), "sign_dark", .016)
        c = [(-.15, -.050), (.15, -.050), (.15, .050), (-.15, .050)]
        full.polygon(np.array([(x + s * .0606, -s * y, 3.150 + z) for y, z in c]), [s, 0, 0], np.array([(0, 0), (1, 0), (1, 1), (0, 1.0)]), "led")
        for y in (-.80, .80):                                         # 案内と広告
            box(full, (x + s * .004, y, 2.62), EYE, (.004, .22, .155), "alu", .0015)
            q = np.array([(x + s * .0084, y + a_ * .205, 2.62 + b_ * .14) for a_, b_ in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
            full.polygon(q, [s, 0, 0], None, "sign" if y * s > 0 else "screen")


def saloon(sh, soup, full):
    d0, d1 = S.STYLE["saloon"][0] + .025, S.STYLE["saloon"][1] - .025
    x0, x1 = X(d1), X(d0)
    c = (.3, 2.2)
    yw = half_width(sh, 14, 2.90)
    ex = lambda prof, mat, to=c: extrude(soup, x0, x1, prof, mat, to)
    lamp = "light_warm" if S.GREEN else "light"
    if S.GRAN:                                                        # 天井は横向きの光の帯、両側は大きなふた付きの荷棚 [写真 c07・c22]
        ex([(0, 3.430), (.30, 3.422), (.56, 3.395)], "ceil_bronze")
        ex([(.56, 3.395), (.580, 3.380), (.76, 3.285), (.92, 3.150), (1.02, 3.010), (1.055, 2.930), (1.050, 2.895), (1.02, 2.880)], "bin", (0, 2.6))
        ex([(1.02, 2.880), (1.20, 2.862), (yw + .02, 2.800)], "sign_dark", (.8, 2.0))
        for d in S.STYLE["rows"]:
            y = np.linspace(-.54, .54, 13)
            P = np.c_[np.full(13, X(d)), y, 3.424 - .100 * (y / .56) ** 2 * .36]
            full.quads(P - [.026, 0, 0], P + [.026, 0, 0], -UP, None, "light_warm")
        for p, q in zip(S.STYLE["rows"][:-1], S.STYLE["rows"][1:]):   # ふたの継ぎ目
            m = X(.5 * (p + q))
            g = np.array([(.585, 3.376), (.762, 3.283), (.922, 3.148), (1.022, 3.008), (1.057, 2.930)]) + [-.0015, -.0015]
            soup.quads(np.c_[np.full(5, m - .002), g], np.c_[np.full(5, m + .002), g], unit([0, -.7, -.7]), None, "seam")
        for d in S.STYLE["rows"]:
            box(soup, (X(d) + .35, 1.040, 2.965), np.array([[1, 0, 0], unit([0, .39, .92]), unit([0, -.92, .39])]), (.055, .016, .003), "sign", .001)
    else:                                                             # 中央の平らな板、両側の光の線、荷棚の上の明るい曲面 [写真 c21・c23]
        ex([(0, 3.425), (.30, 3.418), (.46, 3.398)], "ceiling")
        ex([(.46, 3.398), (.470, 3.375), (.500, 3.360), (.555, 3.352), (.590, 3.372)], lamp)
        ex([(.590, 3.372), (.80, 3.335), (1.00, 3.265), (1.17, 3.165), (1.29, 3.060), (half_width(sh, 14, 2.985), 2.985)], "ceiling_cove", (0, 2.9))
        # 荷棚: 上の面、丸い前縁、金色の下面、細かい筋の吹き出し口
        ex([(RACK + .02, 2.990), (yw + .02, 2.965)], "rack", (1.2, 4.0))
        ex([(RACK + .02, 2.990), (RACK + .004, 2.984), (RACK, 2.970), (RACK + .004, 2.956), (RACK + .02, 2.950)], "gold", (0, 2.97))
        ex([(RACK + .02, 2.950), (1.10, 2.922), (1.20, 2.882), (1.29, 2.828)], "gold", (.8, 2.0))
        if S.GREEN:                                                   # 荷棚の縁に沿う光の線
            box(soup, (.5 * (x0 + x1), RACK + .06, 2.996), EYE, (.5 * (x1 - x0), .020, .005), "light_warm", .002)
        p = np.linspace(0, 1, 8)
        y, z = 1.29 + (half_width(sh, 14, 2.700) + .004 - 1.29) * p ** .8, 2.828 - .128 * p
        for i in range(7):
            ex([(y[i], z[i]), (y[i + 1] - .004, z[i + 1] + .002)], "liner", (.8, 2.0))
            ex([(y[i + 1] - .004, z[i + 1] + .002), (y[i + 1], z[i + 1])], "seam", (.8, 2.0))
        yn = half_width(sh, 14, 2.660)
        for d in S.STYLE["rows"]:
            box(soup, (X(d) - .02, yn - .004, 2.660), EYE, (.150, .004, .024), "sign", .002)            # 座席番号の札
            box(soup, (X(d) - .13, yn - .0085, 2.660), EYE, (.030, .001, .016), "seat_shell")
    yh = half_width(sh, 14, 2.45)
    z = np.array([1.42, 2.0, 2.5, 2.60])
    y = np.array([half_width(sh, 14, q) for q in z]) - .0015
    wins = S.STYLE["wins"]
    for p, q in zip(wins[:-1], wins[1:]):                             # 窓の間の帽子掛けと、縦の継ぎ目
        xx = X(.5 * (p + q))
        box(soup, (xx, yh - .010, 2.45), EYE, (.010, .014, .030), "alu", .005)
        if not S.GRAN:
            soup.quads(np.c_[np.full(4, xx - .002), y, z], np.c_[np.full(4, xx + .002), y, z], [0, -1, 0], None, "seam")
    y = min(half_width(sh, 14, q) for q in (Z_F, 1.38))               # 床の縁の暖房のふた
    box(soup, (.5 * (x0 + x1), y - .030, Z_F + .06), EYE, (.5 * (x1 - x0), .034, .06), "seat_shell", .008)
    # 通路の床。3 列席の反対側へ寄る
    ya, yb = aisle(sh)
    m, tile = ("carpet", .60) if S.GREEN else ("carpet_wine", .55) if S.GRAN else ("floor", .55)
    g = np.linspace(x0, x1, 38)
    A, B = np.c_[g, np.full(len(g), ya), np.full(len(g), Z_F + .002)], np.c_[g, np.full(len(g), yb), np.full(len(g), Z_F + .002)]
    for i in range(len(g) - 1):
        q = np.array([A[i], A[i + 1], B[i + 1], B[i]])
        uv = (q[:, :2] - [0, ya]) / tile
        full.add(q[[[0, 1, 2], [0, 2, 3]]], UP, uv[[[0, 1, 2], [0, 2, 3]]], m)
    if S.STYLE["abc1"]:
        luggage(sh, full, S.STYLE["rows"][0])


def luggage(sh, s, d):
    """1 列目の山側の荷物置場: ステンレスの丸棒の棚と、金色の側板 [写真 c24]"""
    y0, y1, x0, x1 = -seat_y(sh) + .02, -seat_y(sh) + 1.00, X(d) - .28, X(d) + .42
    for x in (x0, x1):
        o = rrect(y0, y1, Z_F + .02, Z_F + 1.22, .12, 8)
        for k in (-1, 1):
            s.polygon(np.c_[np.full(len(o), x + k * .010), o], [k, 0, 0], None, "gold")
        s.quads(np.c_[np.full(len(o), x - .010), o], np.c_[np.full(len(o), x + .010), o], np.c_[o[:, 0] * 0, unit(o - o.mean(0))], None, "seat_shell", True)
    xs = np.array([x0 + .05, x1 - .05])
    for z in (.10, .56, .98):
        for y in np.linspace(y0 + .06, y1 - .05, 7):
            tube(s, [(xs[0], y, Z_F + z), (xs[1], y, Z_F + z)], .010, "steel", 8)
        for x in xs:
            tube(s, [(x, y0 + .04, Z_F + z), (x, y1 - .03, Z_F + z)], .013, "steel", 8)
    for x in xs:
        tube(s, [(x, y1 - .03, Z_F), (x, y1 - .03, Z_F + 1.08), (x, y1 - .06, Z_F + 1.13), (x, y1 - .12, Z_F + 1.15), (x, y0 + .04, Z_F + 1.15)], .016, "steel", 10)


# ---- 座席 -----------------------------------------------------------------------
def seat_y(sh):
    return min(half_width(sh, 14, Z_F + h) for h in (.15, .62, 1.1)) - .035


def facing():
    """車両自身の座標での、座席の向き。海側が、+1 なら左 (y > 0)、-1 なら右"""
    return -1 if S.HEAD and not S.FIRST else 1


def widths(n, w=SEAT_W, a=ARM):
    return a + n * (w + a)


def aisle(sh):
    """通路の床の範囲 (y0, y1)"""
    y = seat_y(sh)
    m, s = (widths(2, GREEN_W, GREEN_ARM),) * 2 if S.GREEN else (widths(2, GRAN_W, GRAN_ARM), widths(1, GRAN_W, GRAN_ARM)) if S.GRAN else (widths(2), widths(3))
    a, b = -y + m - .06, y - s + .06
    return (a, b) if facing() > 0 else (-b, -a)


def skin(s, P, U, mat):
    """輪になった断面を並べた面。P (m, k, 3)、U (m, k, 2) は布の UV、mat (m - 1, k) は面ごとの材質"""
    a = np.roll(P, -1, 1) - np.roll(P, 1, 1)
    N = unit(np.cross(a, np.gradient(P, axis=0)) + 1e-12)
    m = len(P) // 2
    N *= np.sign(((P[m] - P[m].mean(0)) * N[m]).sum())
    i, j = [q.ravel() for q in np.mgrid[0:P.shape[0] - 1, 0:P.shape[1]]]
    j2, M = (j + 1) % P.shape[1], np.asarray(mat, object).ravel()
    for (a0, b0), (a1, b1), (a2, b2) in (((i, j), (i + 1, j), (i + 1, j2)), ((i, j), (i + 1, j2), (i, j2))):
        s.add(np.stack([P[a0, b0], P[a1, b1], P[a2, b2]], 1), np.stack([N[a0, b0], N[a1, b1], N[a2, b2]], 1), np.stack([U[a0, b0], U[a1, b1], U[a2, b2]], 1), M)


class Back:
    """背もたれ。高さ v と左右 yn (-1〜1) の関数で形を決める。at(f, y, u) = 前への距離・左右・高さ → 座席の座標"""

    def __init__(self, at, y, w, h, half, front, wing=0.0, r=.07, tile=.30, n=4.0):
        """w(v) = 半幅、half(v) = 厚みの半分、front(v) = 厚みの中心、wing = 両脇の前への張り出し、r = 上の縁の丸み"""
        self.at, self.y, self.w, self.h, self.half, self.front, self.wing, self.r, self.tile, self.n = at, y, w, h, half, front, wing, r, tile, n

    def point(self, px, yn, v):
        """px = 断面の前後 (-1〜1)"""
        c = np.sqrt(np.clip(1 - (np.maximum(v - (self.h - self.r), 0) / self.r) ** 2, 0, 1))
        y = yn * (self.w(v) - self.r * .55 * (1 - c))
        f = self.front(v) + self.half(v) * c * px + self.wing * np.clip(px, 0, 1) * np.abs(yn) ** 5 * np.clip(v / .15, 0, 1) * np.clip((self.h - v) / .25, 0, 1)
        return f, self.y + y, v

    def face(self, yn, v, off=0.0):
        """前の面の点"""
        px = (1 - np.abs(yn) ** self.n) ** (1 / self.n)
        f, y, u = self.point(px, np.asarray(yn, float), np.asarray(v, float))
        return self.at(f + off, y, u)

    def build(self, s, mat, split=None, rows=(5, 11), k=28):
        """mat(前か, 上か, yn) = 材質。split(yn) = 布が変わる高さ"""
        th = np.linspace(0, 2 * np.pi, k, endpoint=False) + np.pi / k
        px, yn = (np.sign(q) * np.abs(q) ** (2 / self.n) for q in (np.cos(th), np.sin(th)))
        cut = np.full(k, .3 * self.h) if split is None else split(yn)
        a, b = np.linspace(0, 1, rows[0] + 1), 1 - (1 - np.linspace(0, 1, rows[1] + 1)[1:]) ** 1.7
        v = np.vstack([cut * a[:, None], cut + (self.h - cut) * b[:, None]])
        f, y, u = self.point(px, yn, v)
        P = self.at(f, y, u)
        g = np.cumsum(np.r_[0, np.abs(np.diff(px)) * .05])                # 縁を回り込む分だけ布の柄をずらす
        U = np.stack([(np.broadcast_to(y - self.y, v.shape) + .5 + g * np.sign(yn)) / self.tile, v / self.tile], -1)
        ym, pm = .5 * (yn + np.roll(yn, -1)), .5 * (px + np.roll(px, -1))
        M = np.array([[mat(p > -.35, i >= rows[0], q) for p, q in zip(pm, ym)] for i in range(len(v) - 1)], object)
        skin(s, P, U, M)


def _frame(tilt):
    """背もたれの軸: at(f, y, u) と、その 3 本の軸"""
    k = math.radians(tilt)
    ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), (-math.sin(k), 0, math.cos(k))])
    piv = np.array([-.17, 0, .40])

    def at(f, y, u):
        f, y, u = np.broadcast_arrays(np.asarray(f, float), np.asarray(y, float), np.asarray(u, float))
        return piv + f[..., None] * ax[0] + u[..., None] * ax[2] + np.stack([y * 0, y, y * 0], -1)
    return at, ax


def _legs(s, length):
    box(s, (.03, -length / 2, .275), EYE, (.17, length / 2 - .05, .030), "seat_shell", .008)
    box(s, (.03, -length / 2, .13), EYE, (.12, .13, .13), "seat_shell", .012)
    box(s, (.03, -length / 2, .018), EYE, (.24, .15, .014), "seat_shell", .006)


CUSHION = np.array([[-math.sin(math.radians(5)), 0, math.cos(math.radians(5))], [0, 1.0, 0], [math.cos(math.radians(5)), 0, math.sin(math.radians(5))]])


def seat(n):
    """普通車の n 席並び。原点 = 床の上・壁側の端、+X を向き、-Y へ並ぶ。背もたれの上は赤い格子柄、下と座面は濃い灰色 [写真 c21・c24]"""
    s, W, A = Soup(), SEAT_W, ARM
    at, ax = _frame(11)
    H = .80
    L = widths(n)
    for i in range(n):
        y = -(A + W / 2 + i * (W + A))
        pad(s, (.075, y, .385), CUSHION, (.150, W - .004, .50), "seat_char", .05, .045, .15)
        b = Back(at, y, lambda v: W / 2 + .004 - .010 * np.clip(1 - v / .3, 0, 1), H, lambda v: .052 + .006 * np.sin(np.clip(v / H, 0, 1) * np.pi),
                 lambda v: .010 * np.cos(v / H * 2 * np.pi) + .014 * np.clip((v - .52) / .2, 0, 1), .022, tile=.36)
        b.build(s, lambda f, up, q: ("tartan" if up else "seat_char") if f else "seat_shell", lambda q: .275 + .075 * (1 - np.minimum(np.abs(q), 1) ** 2))
        c = at(b.point(1.0, 0, .605)[0] + .008, y, .605)
        pad(s, c, ax, (.026, .280, .270), "cover_white", .016, .010)      # 白い枕カバー
        for g in (-.07, .07):                                              # カバーを留める帯
            box(s, at(b.point(1.0, 0, .755)[0] + .001, y + g, .755), ax, (.002, .007, .024), "strap")
        pad(s, at(-.062, y, .34), ax, (.018, W - .08, .24), "seat_table", .02, .006)            # 背面のテーブル
        pad(s, at(-.064, y, .11), ax, (.022, W - .12, .13), "seat_net", .02, .008)              # 網袋
    for i in range(n + 1):
        y, end_ = -(A / 2 + i * (W + A)), i in (0, n)
        pad(s, (.055, y, .605), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.044, A + (.014 if end_ else 0), .43), "seat_arm", .022, .018)
        if end_:
            pad(s, (.02, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (A - .012, .40, .32), "seat_shell", .06, .014)
        else:
            box(s, (-.10, y, .49), EYE, (.030, .013, .11), "seat_shell", .004)
    _legs(s, L)
    # 通路側の肩の黒い取っ手
    c = -L + A + .052
    pad(s, at(.004, c, H + .012), np.array([ax[2], unit(ax[1] - .15 * ax[2]), ax[0]]), (.040, .098, .066), "seat_arm", .030, .019)
    return s


def green_seat(n):
    """グリーン車の n 席並び。肩の張った紺の座席に、柄のある中央の帯と金色の縁取り [写真 c23]"""
    s, W, A = Soup(), GREEN_W, GREEN_ARM
    at, ax = _frame(14)
    H = .84
    L = widths(n, W, A)
    wid = lambda v: W / 2 + np.interp(v, [0, .20, .42, .58, .70, .84], [-.012, -.016, -.006, .026, .034, .024])
    for i in range(n):
        y = -(A + W / 2 + i * (W + A))
        for g, w, m in ((0, .22, "navy_mid"), (-1, .125, "navy"), (1, .125, "navy")):          # 座面も 3 列に分かれる
            pad(s, (.085, y + g * (.11 + .0625), .390), CUSHION, (.160, w, .52), m, .02, .018 if g else .012, .15)
        pad(s, (.335, y, .255), np.array([unit([1, 0, -.18]), [0, 1, 0], unit([.18, 0, 1])]), (.050, W - .03, .25), "navy", .03, .018, .15)       # 足のせ
        b = Back(at, y, wid, H, lambda v: .056 + .008 * np.sin(np.clip(v / H, 0, 1) * np.pi), lambda v: .012 * np.cos(v / H * 2 * np.pi) + .020 * np.clip((v - .50) / .2, 0, 1), .050, .10, .15)
        b.build(s, lambda f, up, q: ("navy_mid" if abs(q) < .50 else "navy") if f else "seat_shell", rows=(6, 13), k=32)
        q = np.linspace(0, 1, 15)
        v = .06 + (H - .060) * q
        side_ = b.face(np.full(15, .945), v, .004), b.face(np.full(15, -.945), v, .004)
        yt = np.linspace(.945, -.945, 9)[1:-1]
        tube(s, np.vstack([side_[0], b.face(yt, yt * 0 + H - .0015, .004), side_[1][::-1]]), .0036, "brass", 6)
        c = at(b.point(1.0, 0, .610)[0] + .010, y, .610)
        pad(s, c, ax, (.030, .285, .260), "cover_white", .016, .012)
        g = 1 if i == 0 and n > 1 else -1                                  # 外側の肩の、丸い金色の飾り
        disc(s, b.face(g * .80, .700, .001), ax[0] * .9 + ax[1] * -g * .25, .021, "brass", 18, .004, .003)
        pad(s, at(-.070, y, .36), ax, (.020, W - .06, .26), "seat_table", .02, .006)
        pad(s, at(-.072, y, .12), ax, (.022, W - .10, .14), "seat_net", .02, .008)
    for i in range(n + 1):
        y = -(A / 2 + i * (W + A))
        pad(s, (.075, y, .612), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.040, A - .004, .46), "gold", .030, .017)
        pad(s, (.060, y, .420), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (A - .020, .44, .36), "navy", .07, .020, .15)
    _legs(s, L)
    c = -L + A + .050
    pad(s, at(.006, c, H + .004), np.array([ax[2], unit(ax[1] - .2 * ax[2]), ax[0]]), (.040, .100, .070), "wood_dark", .032, .019)
    return s


def gran_seat(n):
    """グランクラスの n 席並び。象牙色の革張りで、背に菱形の縫い目、厚い枕、包み込むひじ掛け [写真 c07・c22]"""
    s, W, A = Soup(), GRAN_W, GRAN_ARM
    at, ax = _frame(17)
    H = .90
    L = widths(n, W, A)
    wid = lambda v: W / 2 + np.interp(v, [0, .25, .50, .72, .90], [-.020, .0, .016, .010, -.030])
    for i in range(n):
        y = -(A + W / 2 + i * (W + A))
        pad(s, (.100, y, .395), CUSHION, (.170, W - .010, .56), "leather", .06, .050)
        for g in (-.17, 0, .17):                                           # 座面の縫い目
            tube(s, [(-.10, y + g, .470), (.10, y + g, .487), (.33, y + g, .505)], .0025, "leather_line", 4)
        pad(s, (.400, y, .260), np.array([unit([1, 0, -.22]), [0, 1, 0], unit([.22, 0, 1])]), (.070, W - .04, .29), "leather", .04, .026)            # 足のせ
        b = Back(at, y, wid, H, lambda v: .066 + .010 * np.sin(np.clip(v / H, 0, 1) * np.pi), lambda v: .012 * np.cos(v / H * 2 * np.pi) + .016 * np.clip((v - .55) / .2, 0, 1), .085, .13)
        b.build(s, lambda f, up, q: "leather" if f else "shell_white", rows=(6, 13), k=32)
        lo, hi, w = .13, .575, .66
        for g in (-1, 1):                                                  # 菱形の縫い目
            for c in np.arange(-1.6, 1.61, .32):
                v = np.linspace(lo, hi, 24)
                yn = c + g * (v - .5 * (lo + hi)) / (hi - lo) * 1.55
                k = np.abs(yn) < w
                if k.sum() > 2:
                    tube(s, b.face(yn[k], v[k], .0005), .0026, "leather_line", 4, False)
        for g in (-w, w):
            tube(s, b.face(np.full(12, g), np.linspace(.08, .74, 12), .0005), .0032, "leather_line", 4)
        yt = np.linspace(-w, w, 9)
        tube(s, b.face(yt, yt * 0 + hi, .0005), .0032, "leather_line", 4)
        pad(s, at(b.point(1.0, 0, .705)[0] + .022, y, .705), ax, (.082, .400, .205), "cover_white", .085, .038)        # 枕
        pad(s, at(-.088, y, .42), ax, (.024, W - .08, .50), "wood_dark", .05, .008)              # 背面の板
        for g in (-1, 1):                                                  # 体を包むひじ掛け
            yy = y + g * (W / 2 + .028)
            pad(s, (.060, yy, .640), np.array([unit([.20, 0, 1]), [0, 1, 0], unit([1, 0, -.20])]), (.090, .092, .56), "leather", .040, .034)
            pad(s, (.050, yy, .440), np.array([[0, 1.0, 0], [1, 0, 0], UP]), (.070, .58, .40), "leather", .09, .024)
    for i in range(n + 1):
        y = -(A / 2 + i * (W + A))
        pad(s, (.255, y, .600), np.array([unit([.20, 0, 1]), [0, 1, 0], unit([1, 0, -.20])]), (.030, A - .020, .17), "sign_dark", .030, .010)             # 操作盤
        box(s, (.06, y, .150), EYE, (.26, .030, .15), "sign_dark", .012)
    if n > 1:                                                              # 2 人掛けの間の仕切り
        y = -(A * 1.5 + W)
        o = np.array([(-.34, .55), (-.30, 1.10), (-.16, 1.17), (.02, 1.08), (.12, .90), (.16, .66), (.10, .55)])
        for g in (-1, 1):
            s.polygon(np.c_[o[:, 0], np.full(len(o), y + g * .010), o[:, 1]], [0, g, 0], None, "bin")
        tube(s, np.c_[o[:, 0], np.full(len(o), y), o[:, 1]], .012, "gold", 8)
    _legs(s, L)
    c = -L + A + .030                                                      # 通路側の肩の握り棒
    tube(s, [at(.02, c - .02, H - .05), at(.06, c - .035, H - .06), at(.10, c - .040, H - .10), at(.115, c - .040, H - .20)], .013, "bin", 10)
    return s


def seat_row(sh, name):
    """1 列分（海側 + 山側）の座席。原点 = 床の上・車体の中心、+X を向く。名前は seat_rows() のもの"""
    y = seat_y(sh)
    a, b = dict(Seats=(seat(3), 2), Seats_ABC=(seat(3), 0), Seats_AB=(seat(2), 0)).get(name, (None, 0)) if name.startswith("Seats") else (None, 0)
    if a is not None:
        sides = [a] + ([seat(b)] if b else [])
    elif name.startswith("Green"):
        sides = [green_seat(2), green_seat(1 if name.endswith("1") else 2)]
    else:
        sides = [gran_seat(1), gran_seat(2)]
    out = Soup()
    for s, sd in zip(sides, (1, -1)):
        s = s if sd > 0 else s.mirrored()
        s.P = [p + [0, sd * y, 0] for p in s.P]
        out.merge(s)
    return out


def seat_rows():
    """[(名前, d)]。1 列目が 3 列席だけの車両、7 号車の後ろ 2 列（車いすの場所）、11 号車の後ろの列は席が少ない [席数は公]"""
    st, n, f, out = S.STYLE, len(S.STYLE["rows"]), facing(), []
    for i, d in enumerate(st["rows"]):
        if S.GRAN:
            name = "Gran"
        elif S.GREEN:
            name = "Green_1" if i == n - 1 else "Green"
        else:
            name = "Seats_ABC" if i == 0 and st["abc1"] else "Seats_AB" if S.KIND == "e725_200" and i >= n - 2 else "Seats"
        out.append((name, d + .06 * f))
    return out


# ---- 運転台 ----------------------------------------------------------------------
def cab(sh, s):
    """計器盤、画面、ハンドル、運転席、後ろの壁の機器箱 [推]"""
    X = lambda d: S.X_TIP - d - DESK_D
    half = lambda d, z, o: half_width(sh, d + DESK_D, z, o)
    Z = lambda z: z + DESK_Z
    yd = .34                                                          # 運転席は左
    top = Z(2.350)
    # 窓の下から計器盤へ続く覆い（外板の内側に沿う）
    d = np.concatenate([np.linspace(2.88 - DESK_D, 3.42, 11), [3.48, 3.52]])
    k = np.linspace(-1, 1, 25)
    P = np.empty((len(d), len(k), 3))
    for i, e in enumerate(d):
        o = outline(sh, e + DESK_D, .07)
        z = top if i < len(d) - 2 else (top - .010, top - .055)[i - len(d) + 2]
        y = k * min(half(e, 2.20, .05), float(np.interp(e + DESK_D, [2.88, 3.10, 3.45, 3.80], [.40, .60, 1.00, 1.30])))
        m = int(np.argmax(o[:, 0])) + 1
        P[i] = np.stack([np.full(len(k), X(e)), y, np.minimum(np.interp(np.abs(y), o[:m, 0], o[:m, 1]), z)], 1)
    N = unit(np.cross(np.gradient(P, axis=1), np.gradient(P, axis=0)))
    N *= np.sign(N[..., 2:].mean())
    i, j = [a.ravel() for a in np.mgrid[0:len(d) - 1, 0:len(k) - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, "desk_dark")
    edge = [np.array([(X(e), g * (half(e, z, .06) - .01), z) for g in (-1, 1)])
            for e, z in ((3.52, Z(2.295)), (3.66, Z(2.115)), (4.06, Z(2.085)), (4.06, Z(2.035)), (3.94, Z(2.01)), (3.84, Z_CAB))]
    A, B, C, D, E, F = edge
    for a, b, n, m in ((A, B, (-.87, 0, .48), "desk"), (B, C, (0, 0, 1), "desk"), (C, D, (-1, 0, 0), "desk_dark"), (D, E, (0, 0, -1), "desk_dark"), (E, F, (-1, 0, .1), "desk")):
        s.quads(a, b, n, None, m)
    pn = unit([-.84, 0, .545])
    pa = np.array([pn, [0, 1.0, 0], unit(np.cross(pn, [0, 1.0, 0]))])
    pt = lambda y, u: (A[0] * (1 - u) + B[0] * u) * [1, 0, 1] + [0, y, 0]
    for y, hw in ((yd, .145), (yd - .32, .145), (yd - .64, .145), (yd + .29, .10)):
        box(s, pt(y, .48) + pn * .008, pa, (.010, hw, .095), "desk_dark", .004)
        c = pt(y, .48) + pn * .0188
        q = np.array([c + pa[1] * a * (hw - .018) + pa[2] * b * .078 for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        s.polygon(q, pn, None, "screen")
    for i in range(9):
        disc(s, pt(yd - .84 - .04 * (i % 5), .35 + .25 * (i // 5)), pn, .010, ("lever", "button_red", "seat_arm")[i % 3], 10, .008)
    for y in (yd + .25, yd - .27):                                    # 左右のハンドル
        lathe(s, (X(3.84), y, Z(2.100)), UP, [(.032, 0), (.030, .02), (.013, .03), (.013, .10)], "lever", 16)
        box(s, (X(3.85), y, Z(2.210)), EYE, (.016, .062, .014), "desk_dark", .006)
    disc(s, (X(3.80), yd + .02, Z(2.105)), UP, .030, "lever", 20, .008)
    box(s, (X(3.82), yd + .52, Z(2.125)), EYE, (.030, .10, .022), "seat_arm", .008)
    for y, dd in ((yd, 4.62), (-.50, 4.90)):                          # 運転席と助士席
        x = X(dd)
        k = math.radians(10)
        ax = np.array([(math.cos(k), 0, math.sin(k)), (0, 1.0, 0), (-math.sin(k), 0, math.cos(k))])
        pad(s, (x, y, Z_CAB + .415), np.array([UP, [0, 1, 0], [1, 0, 0]]), (.12, .46, .46), "cab_seat", .07, .045)
        pad(s, (x - .275, y, Z_CAB + .74), ax, (.10, .45, .56), "cab_seat", .09, .045)
        pad(s, (x - .340, y, Z_CAB + 1.09), ax, (.08, .27, .15), "cab_seat", .05, .035)
        lathe(s, (x, y, Z_CAB), UP, [(.19, 0), (.19, .02), (.06, .035), (.055, .36)], "desk_dark", 24)
        for g in (-1, 1):
            box(s, (x - .04, y + g * .265, Z_CAB + .62), EYE, (.15, .024, .018), "seat_arm", .008)
    # 後ろの壁: 扉と機器箱
    box(s, (X(D_CAB - DESK_D) + .035, 0, 2.36), EYE, (.012, .30, .80), "desk", .006)
    box(s, (X(D_CAB - DESK_D) + .050, 0, 2.74), EYE, (.003, .15, .19), "gap", .001)
    for y in (-.82, .82):
        box(s, (X(D_CAB - DESK_D) + .20, y, 2.10), EYE, (.17, .40, .54), "desk", .012)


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
