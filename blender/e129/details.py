"""側面と妻面の部品: 肩の水切り、乗務員扉の手すり、縦どい、妻板、車間の幌と転落防止板、床下の台枠、標記。"""
import numpy as np

import front
import shell as H
import spec as S
from lib.shapes import EYE, box, disc, tube
from lib.soup import Patch, Soup, inside, rrect, unit


def gutter(s, skin, lite=False):
    """屋根の肩の下を通る細い水切り。左側"""
    x0 = -(10 - S.BODY_END) + .01
    x1 = 10 - (S.D_MASK + .01) if skin.head else -x0
    y, z = S.HALF, S.Z_GUTTER
    prof = np.array([(y - .004, z - .006), (y + .009, z - .003), (y + .010, z + .004), (y - .006, z + .014)])
    for a, b in zip(prof[:-1], prof[1:]):
        t = b - a
        n = unit([0, t[1], -t[0]])
        A = np.array([(x0, *a), (x1, *a)])
        s.quads(A, A + [0, *t], np.repeat((n if n[1] > 0 else -n if n[2] < 0 else n)[None], 2, 0), None, "steel")
    for x, sg in ((x0, -1), (x1, 1)):
        s.polygon(np.array([(x, *p) for p in prof]), [sg, 0, 0], None, "steel")


def side_fittings(s, skin):
    """乗務員扉の手すり、縦どいと妻の角の部品。左側の座標"""
    sh, P0 = skin.sh, S.P0
    if skin.head:
        c0, c1 = S.CREW[0], S.CREW[1]
        for d in (c0 - .100, c1 + .100):                     # 乗務員扉の両わきの長い手すり
            a, b = sh.at((d + P0, 1.300)), sh.at((d + P0, 2.500))
            front.rail(s, a, b, "steel", .052, .012, (0, 1, 0))
            m = sh.at((d + P0, 1.90))
            tube(s, [m, m + [0, .050, 0]], .008, "steel", 8)
    for sg in (-1,) if skin.head else (-1, 1):               # 妻の角: 縦どいと、その留め金
        x = sg * (10 - S.BODY_END)
        q = [(x + sg * .022, S.HALF - .055 + dy, z) for dy, z in ((.02, 3.28), (.005, 3.16), (0, 3.0), (0, 2.2), (0, 1.5), (-.03, 1.10), (-.05, .96))]
        tube(s, q, .019, "end_wall", 8)
        for z in (3.02, 2.35, 1.70, 1.20):
            box(s, (x + sg * .012, S.HALF - .055, z), EYE, (.014, .030, .010), "steel_dark", .003)


def gable(s, sign, car, lite=False):
    """妻板: 中央に貫通路。sign = +1 で +X 側の妻、-1 で -X 側"""
    x = sign * (10 - S.BODY_END)
    n = np.array([sign, 0, 0.0])
    half = H.SEC[::4] if not lite else H.SEC[::12]
    half = np.vstack([half, H.SEC[-1:]])
    o = np.vstack([half, (half * [-1, 1])[-2::-1]])
    way = rrect(-.43, .43, 1.12, 3.06, .06, 5)
    pt = Patch([-1.45, 1.45], [S.Z_BOT, S.Z_TOP], .001).line(o, True).line(way, True)
    uv, tri = pt.triangulate()
    c = uv[tri].mean(1)
    k = inside(o, c) & ~inside(way, c)
    q = uv[tri][k]
    s.add(np.stack([np.full(q.shape[:2], x), q[..., 0], q[..., 1]], -1), n, None, "end_wall")
    P = lambda yz, xx: np.stack([np.full(len(yz), xx), yz[:, 0], yz[:, 1]], 1)
    # 車間の幌（車両 1 両分。連結面まで）: 四角い枠と、折り目のそろった灰色の布
    pl = front.Plate(s, x + sign * .03)
    fr = rrect(-.51, .51, 1.06, 3.14, .06, 4)
    pl.fill(fr, [way], "hood_frame", n=sign)
    pl.wall(fr, x, x + sign * .03, "hood_frame")
    m = 2 if lite else 6
    w = .22 / m
    for i in range(m):
        a, b, e = (x + sign * (.03 + w * q) for q in (i, i + .5, i + 1))
        lo, hi = rrect(-.500, .500, 1.07, 3.13, .07, 4), rrect(-.545, .545, 1.03, 3.175, .10, 4)
        front.loft(s, P(lo, a), P(hi, b), "hood")
        front.loft(s, P(hi, b), P(lo, e), "hood")
    pl.wall(way, x + sign * .25, x - sign * .09, "lining", False)
    for sg in (-1, 1):                                       # 転落防止の板: 車端の両わきから連結面へ張り出す
        z0, z1 = 1.16, 2.36
        box(s, (x + sign * .105, sg * 1.335, .5 * (z0 + z1)), EYE, (.105, .014, (z1 - z0) / 2), "gap_cover", 0 if lite else .010)
        if not lite:
            box(s, (x + sign * .012, sg * 1.310, .5 * (z0 + z1)), EYE, (.012, .035, (z1 - z0) / 2), "steel", .004)
            for z in np.linspace(z0 + .08, z1 - .08, 6):
                disc(s, (x + sign * .024, sg * 1.312, z), n, .008, "bolt", 6, .005)
    if lite:
        return
    for sg in (-1, 1):
        for z in (1.45, 1.80, 2.15, 2.50, 2.85) if sg * sign > 0 else ():                      # 昇降用の踏み段（片側）
            tube(s, [(x, sg * .72, z), (x + sign * .06, sg * .72, z), (x + sign * .06, sg * 1.04, z), (x, sg * 1.04, z)], .010, "steel", 6)
        box(s, (x + sign * .030, sg * .88, 1.02), EYE, (.030, .16, .070), "under", .008)       # ジャンパ線の受け
        box(s, (x + sign * .012, sg * .86, 3.02), EYE, (.012, .15, .09), "end_wall", .004)      # 点検ふた
    t = np.linspace(0, 1, 11)
    for y, r in ((-.99, .026), (-.90, .020), (-.80, .026), (.80, .026), (.90, .020), (.99, .026)):    # 車間のジャンパ線（連結面まで）
        q = np.stack([x + sign * (.04 + .21 * t), np.full(11, y), 1.00 - .50 * np.sin(np.pi / 2 * t)], 1)
        tube(s, q, r, "hose", 8)
    if car == "Mp":                                          # 屋根から降りる太い電線
        a, b, y = x + sign * .035, x + sign * .055, .62 * sign
        tube(s, [(a, y, 3.45), (b, y, 3.30), (b, y, 2.3), (b, y, 1.3), (a, y, 1.05)], .024, "hose", 8)
        for z in (3.1, 2.5, 1.9, 1.35):
            box(s, (a, y, z), EYE, (.020, .040, .012), "steel", .003)


def rear_coupler(s, sign, lite=False):
    """中間の連結器（連結面まで）"""
    t = Soup()
    front.coupler(t, electric=False, lite=lite)
    for p, n, u, m in zip(t.P, t.N, t.T, t.M):
        k = p[..., 0].max(1) < 10 + 1e-6                     # 突き出た頭は相手に重なるので省く
        s.P.append(p[k] * ([sign, sign, 1])), s.N.append(n[k] * ([sign, sign, 1])), s.T.append(u[k]), s.M.append(m[k])


def underframe(s, car, lite=False):
    """台枠の下面、横ばり、側ばりの内側、車端のはしご"""
    x0, x1 = -9.74, 9.74 if car not in S.HEADS else 9.62
    z, yy = 1.035, float(H.half(1.0)) - .012
    s.add([[(x0, -yy, z), (x1, -yy, z), (x1, yy, z)], [(x0, -yy, z), (x1, yy, z), (x0, yy, z)]], [0, 0, -1], None, "under")
    for sg in (-1, 1):                                       # 裾の内側と下面
        a, b = np.array([(x0, sg * yy, S.Z_BOT), (x1, sg * yy, S.Z_BOT)]), np.array([(x0, sg * yy, z), (x1, sg * yy, z)])
        s.quads(a, b, np.repeat([[0, -sg, 0.0]], 2, 0), None, "under")
        c = a * [1, 0, 1] + [0, sg * float(H.half(S.Z_BOT)), 0]
        s.quads(a, c, np.repeat([[0, 0, -1.0]], 2, 0), None, "under")
    for x in np.arange(-9.2, 9.25, 1.15):
        box(s, (x, 0, .990), EYE, (.035, 1.30, .045), "under")
    for y in (-.45, .45):
        box(s, (.5 * (x0 + x1), y, .985), EYE, ((x1 - x0) / 2, .05, .055), "under")
    if lite:
        return
    for sg in (-1, 1):                                       # 連結部のわきのはしご
        xx, y = -9.66, sg * 1.30
        for dx in (-.0, .30):
            box(s, (xx + dx, y, .64), EYE, (.010, .016, .33), "steel_dark", .003)
        for zz in (.34, .60, .86):
            box(s, (xx + .15, y, zz), EYE, (.15, .040, .008), "steel_dark", .002)


# ---- 標記（透過画像の板） ---------------------------------------------------------------
def decals(skin_l, skin_r, car, rect_uv):
    """車番、所属と定員、JR マーク、編成番号、号車の札、保安装置の札、扉の案内"""
    s = Soup()

    def on_side(sk, name, d, z, h, depth=-.0018):
        """側面に貼る。d = 中心、z = 中心の高さ、h = 高さ"""
        u0, v0, u1, v1, asp = rect_uv(name)
        w = h * asp
        n = 5
        zz = np.linspace(z - h / 2, z + h / 2, n)
        A = np.stack([np.full(n, d - w / 2 + S.P0), zz], 1)
        B = np.stack([np.full(n, d + w / 2 + S.P0), zz], 1)
        P0_, P1, N = sk.sh.at(A, depth), sk.sh.at(B, depth), sk.sh.normal(A)
        vv = v0 + (v1 - v0) * (zz - zz[0]) / h
        ua, ub = (u0, u1) if sk.side == "L" else (u1, u0)    # 左側面は外から見て前が左、右側面は前が右
        q = Soup()
        i, j = np.arange(n - 1), np.arange(1, n)
        Ta, Tb = np.stack([np.full(n, ua), vv], 1), np.stack([np.full(n, ub), vv], 1)
        q.add(np.stack([P0_[i], P1[i], P1[j]], 1), np.stack([N[i], N[i], N[j]], 1), np.stack([Ta[i], Tb[i], Tb[j]], 1), "mark")
        q.add(np.stack([P0_[i], P1[j], P0_[j]], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([Ta[i], Tb[j], Ta[j]], 1), "mark")
        s.merge(q if sk.side == "L" else q.mirrored())

    def on_face(name, y0, z, h, out=.0025):
        """前面に貼る。y0 = 左端（+Y の側が向かって右）"""
        u0, v0, u1, v1, asp = rect_uv(name)
        n = 5
        yy, uu = np.linspace(y0, y0 + h * asp, n), np.linspace(u0, u1, n)
        f = lambda y, zz: (lambda p, nn: (p * [1, np.sign(y), 1], nn * [1, np.sign(y), 1]))(*front.surf(abs(y), zz, out))
        lo, hi = [f(y, z - h / 2) for y in yy], [f(y, z + h / 2) for y in yy]
        A, B, N = np.array([q[0] for q in lo]), np.array([q[0] for q in hi]), np.array([q[1] for q in lo])
        i, j = np.arange(n - 1), np.arange(1, n)
        a, b = np.stack([uu, np.full(n, v0)], 1), np.stack([uu, np.full(n, v1)], 1)
        s.add(np.stack([A[i], A[j], B[j]], 1), np.stack([N[i], N[j], N[j]], 1), np.stack([a[i], a[j], b[j]], 1), "mark")
        s.add(np.stack([A[i], B[j], B[i]], 1), np.stack([N[i], N[j], N[i]], 1), np.stack([a[i], b[j], b[i]], 1), "mark")
    for sk in (skin_l, skin_r):
        head = car in S.HEADS
        sg = 1 if sk.side == "L" else -1
        on_side(sk, "number_" + car, 7.60, 1.222, .100)
        on_side(sk, "depot_" + car, .745 if head else 1.05, 1.195 if head else 1.215, .100 if head else .115)
        for i, d in enumerate(S.DOORS):
            on_side(sk, "plate", d + sg * .80, 2.198, .150)
            for e in (-1, 1):                                # 扉のガラスの下の「ひらくドアにご注意」
                on_side(sk, "door", d + e * .345, 1.995, .060, .053)
        if head:
            on_side(sk, "jr_green", 1.915, 1.375, .105)
            on_side(sk, "p", .745, 1.330, .050)
            on_side(sk, "two" if car == "Mcp" else "one", .745, 1.420, .060)
            on_side(sk, "crew", .5 * (S.CREW[0] + S.CREW[1]), 1.985, .036, .0402)
        else:
            on_side(sk, "jr_green", .585, 1.375, .100)
        on_side(sk, "arrow", 19.24, 1.375, .075)
        on_side(sk, "arrow", 4.55, 1.215, .070)
        on_side(sk, "sustina", 18.30, 1.215, .060)
        if car == "Mcp":                                      # 車いす対応の便所とスペースのある後ろの扉
            on_side(sk, "wheel_big", S.DOORS[2] + .93, 2.50, .200)
    if car in S.HEADS:
        on_face("unit", -1.262, 2.800, .098)
        on_face("jr_gray", 1.115, 1.262, .115)
    return s

