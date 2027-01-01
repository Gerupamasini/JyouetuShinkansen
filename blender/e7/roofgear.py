"""屋根上の機器: シングルアーム式パンタグラフ、車両の間のケーブルの覆い、屋根の中央を通るケーブルの管。

位置と大きさは写真 c08・c09・c16・t2 から読んだ（裏づけになる写真が少ない所は [推]）。色は写真で見えるとおり。
車端に付く部品の座標は、原点 = 連結面の中心・レール上面、車両は +X 側（details.end_gear と同じ）。x がそのまま連結面からの距離になる。
"""
import numpy as np
from scipy.interpolate import PchipInterpolator

import spec as S
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import Soup, round_corners, unit

Z_BOW = 5.09                                               # すり板の上面。架線の高さに合わせて上げてある（写真では 4.86 m）
Y_JOINT = .12                                              # ケーブルの覆いの中心 [写真 t2]


def roof(sh):
    """|y| → 客室部分の屋根の高さ"""
    i = min(int(np.searchsorted(sh.d, 20.0)), len(sh.d) - 1)
    k = int(np.argmax(sh.G[i, :, 1]))
    return lambda y: np.interp(np.abs(y), sh.G[i, :k, 1], sh.G[i, :k, 2])


def patch(s, P, N, mat):
    """格子点の面。法線は点ごと"""
    i, j = [q.ravel() for q in np.mgrid[0:P.shape[0] - 1, 0:P.shape[1] - 1]]
    for t in ([(0, 0), (1, 0), (1, 1)], [(0, 0), (1, 1), (0, 1)]):
        s.add(np.stack([P[i + u, j + v] for u, v in t], 1), np.stack([N[i + u, j + v] for u, v in t], 1), None, mat)


def loft(s, xs, wid, top, base, yc, mat, p=3.0, n=21, ends=(None, None), zmid=None):
    """x に沿って幅 wid・高さ top が変わる、丸い肩の覆い。断面は |v|^p で肩が落ちる。base(y) = 裾の高さ。zmid があれば下面もふさぐ"""
    v = np.linspace(-1, 1, n)
    P = []
    for x, w, z in zip(xs, wid, top):
        y = yc + w * np.sign(v) * np.abs(v) ** .8
        b = base(y) if callable(base) else np.full(n, base)
        P.append(np.stack([y * 0 + x, y, b + (z - b) * (1 - np.abs(v) ** p) ** (1 / 1.6)], 1))
    P = np.array(P)
    N = unit(np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)) + 1e-12)
    N *= np.sign(N[:, n // 2, 2])[:, None, None]
    patch(s, P, N, mat)
    for i, sg, m in ((0, -1, ends[0]), (-1, 1, ends[1])):
        if m:
            s.polygon(P[i], [sg, 0, 0], None, m)
    if zmid is not None:
        s.quads(P[:, 0], P[:, -1], -UP, None, mat)
    return P


# ---- パンタグラフ ------------------------------------------------------------------
def insulator(s, p, h, r=.043, n=7):
    """ひだのある碍子（縦置き）"""
    prof = [(r * .7, 0.0)]
    for i in range(n):
        z = h * (i + .5) / n
        prof += [(r * .7, z - h * .30 / n), (r, z - h * .10 / n), (r, z + h * .06 / n), (r * .7, z + h * .30 / n)]
    lathe(s, p, UP, prof + [(r * .7, h), (0, h)], "insulator", 16)


def pantograph(sh):
    """シングルアーム式。原点 = 集電舟の中心・レール上面。+X が東京方（7 号車では 180 度回して置く）。
    台枠を納めた流線形の箱、碍子 2 本、ひじ（赤い継ぎ手）、上枠、集電舟 [写真 c08・c16・t2]"""
    s, rz = Soup(), roof(sh)
    hx, hy, hz = 1.10, .03, 4.12                           # 主軸の位置（集電舟の中心からの距離）
    kx, kz = hx + .98, 4.44                                # ひじ
    # 箱: 東京方がとがる
    x = np.array([0, .10, .30, .60, .85, 1.0, 1.08, 1.12]) + hx - .06
    w = np.array([.235, .240, .240, .235, .200, .140, .070, .012])
    t = np.array([4.235, 4.250, 4.250, 4.235, 4.200, 4.160, 4.120, 4.085])
    loft(s, x, w, t, 4.040, .35, "cover_grey", ends=("cover_in", None), zmid=True)
    s.quads(np.array([(x[0], .13, 4.06), (x[3], .13, 4.06)]), np.array([(x[0], .13, 4.20), (x[3], .13, 4.20)]), [0, -1, 0], None, "cover_in")
    for y in (.18, .44):
        z0 = float(rz(y)) - .01
        lathe(s, (hx + .34, y, z0), UP, [(.085, 0), (.085, .030), (.060, .040), (.050, .050)], "panta_dark", 20)
        insulator(s, (hx + .34, y, z0 + .05), 4.045 - z0 - .05, .046)
    z0 = float(rz(.30)) - .01
    insulator(s, (hx + .80, .34, z0), 4.05 - z0, .040)
    # 主軸
    tube(s, [(hx, -.10, hz), (hx, .40, hz)], .046, "panta_dark", 16)
    box(s, (hx + .03, .13, hz), EYE, (.085, .040, .075), "panta_dark", .015)
    disc(s, (hx, -.10, hz), [0, -1, 0], .030, "alu", 14, .012, .004)
    tube(s, [(hx + .10, .17, hz + .02), (hx + .42, .17, hz + .05)], .028, "panta_dark", 12)                # ばね
    # 下枠と上枠
    a, k = np.array([hx, hy, hz + .01]), np.array([kx, hy, kz])
    top = np.array([.02, hy, Z_BOW - .105])
    tube(s, [a, a + (k - a) * .5, k], np.array([.040, .036, .030]), "panta", 14)
    tube(s, [a + [.06, .055, -.055], k + [-.05, .055, -.040]], .013, "panta_dark", 8)
    tube(s, [k - [0, .070, 0], k + [0, .075, 0]], .036, "panta_red", 16)
    e = k + [.05, 0, .035]
    tube(s, [k, e, e + (top - e) * .08], .026, "panta_red", 12)
    tube(s, [e, e + (top - e) * .5, top], np.array([.028, .024, .018]), "panta", 14)
    tube(s, [k + [.06, .05, -.01], top + [.03, .04, -.02]], .009, "panta_dark", 6)
    # 集電舟: 1 本のすり板と、端の下がった赤いホーン
    tube(s, [top - [0, .20, 0], top + [0, .20, 0]], .020, "panta_dark", 10)
    for y in (-.19, .19):
        box(s, (.0, hy + y, Z_BOW - .070), EYE, (.055, .014, .038), "panta_dark", .006)
    box(s, (0, hy, Z_BOW - .034), EYE, (.050, .50, .012), "panta", .006)
    for y in np.arange(-5, 6) * .090:
        box(s, (0, hy + y, Z_BOW - .012), EYE, (.030, .043, .012), "panta_dark", .003)
    g = np.linspace(0, 1, 12)
    for h in (-1, 1):
        y = .49 + .44 * np.sin(g * np.pi / 2 * .92)
        z = Z_BOW - .030 + .012 * np.sin(g * np.pi) - .235 * g ** 2.4
        for x_ in (-.030, .030):
            tube(s, np.c_[g * 0 + x_ * (1 - g ** 3), hy + h * y, z], .0125, "panta_red", 8)
    # 導線: 主軸から箱の中へ、箱の先から屋根の管へ
    tube(s, [(hx, .10, hz + .05), (hx + .15, .20, hz + .16), (hx + .30, .30, 4.24)], .012, "cable", 6)
    z0 = float(rz(.1))
    tube(s, [(hx + 1.0, .34, 4.10), (hx + 1.16, .30, 4.02), (hx + 1.30, .16, z0 + .16), (hx + 1.42, .06, z0 + .075)], .020, "cable", 8)
    return s


# ---- 車両の間のケーブル ---------------------------------------------------------------
def joint_blue(sh):
    """低い青い覆い: 連結面の側は灰色の半円筒の口、車両の側は丸くすぼまる青い鼻 [写真 t2]"""
    s, rz = Soup(), roof(sh)
    base = lambda y: rz(y) - .015
    z = float(rz(Y_JOINT))
    x = np.linspace(.50, .74, 4)
    loft(s, x, x * 0 + .175, x * 0 + z + .205, base, Y_JOINT, "cover_grey", 2.4, ends=("cover_in", None))
    x = np.array([.74, .76, 1.00, 1.25, 1.38, 1.47, 1.53, 1.56])
    loft(s, x, np.array([.176, .186, .186, .180, .160, .125, .080, .030]), z + np.array([.208, .216, .214, .195, .160, .115, .065, .015]), base, Y_JOINT, "cover_blue", 2.4)
    k = np.linspace(0, 1, 12)
    for y in (-.075, 0, .075):                             # 口から連結面へ出るケーブル（向かいの車両のものとつながる）
        tube(s, np.c_[.52 - .52 * k, Y_JOINT * (1 - k) + y, z + .10 + .035 * np.sin(k * np.pi) - .02 * k], .030, "cable", 10)
        lathe(s, (.50, Y_JOINT + y, z + .10), [-1, 0, 0], [(.046, -.02), (.046, .04), (.038, .06), (.030, .08)], "steel_dark", 12)
    q = np.array([(.62, -.05, z + .06), (.58, -.25, z + .07), (.60, -.48, float(rz(.48)) + .03), (.75, -.66, float(rz(.66)) + .015)])
    tube(s, PchipInterpolator(np.linspace(0, 1, 4), q)(np.linspace(0, 1, 14)), .016, "cable", 8)
    for x_ in (.80, 1.10, 1.36):
        for g in (-1, 1):
            y = Y_JOINT + g * .195
            disc(s, (x_, y, float(rz(y))), UP, .010, "bolt", 6, .006)
    return s


def joint_big(sh):
    """背の高い覆い: 上の丸い箱が連結面の両側に向き合い、車両の側では縦の刃のようにすぼまる [写真 c08・c16]"""
    s, rz = Soup(), roof(sh)
    base = lambda y: rz(y) - .015
    x = np.array([.14, .16, .60, 1.00, 1.16, 1.32, 1.46, 1.56, 1.60])
    w = np.array([.325, .330, .330, .325, .275, .180, .090, .030, .010])
    t = np.array([4.110, 4.118, 4.118, 4.112, 4.080, 4.020, 3.930, 3.830, 3.760])
    loft(s, x, w, t, base, 0.0, "cover_grey", 3.4, 25, ends=("cover_in", None))
    c = round_corners([(-.335, 3.62), (.335, 3.62), (.335, 4.125), (-.335, 4.125)], [.01, .01, .20, .20], 8)                # 口の濃い色の縁
    tube(s, np.c_[np.full(len(c), .145), c][list(range(len(c))) + [0]], .014, "panta_dark", 8)
    for y in (-.13, 0, .13):
        tube(s, [(.16, y, 3.90), (.08, y, 3.885), (0, y, 3.88)], .036, "cable", 10)
    for g in (-1, 1):
        for x_ in np.arange(.24, 1.1, .20):
            y = g * .350
            disc(s, (x_, y, float(rz(y))), UP, .010, "bolt", 6, .006)
    return s


def duct(sh, d0, d1, bend=True):
    """屋根の中央を通るケーブルの管。d0〜d1 は選ばれている車両の座標。bend = 東京方の端で、曲がって屋根へ下りる"""
    s, z = Soup(), float(roof(sh)(0))
    x = np.linspace(S.X_TIP - d0, S.X_TIP - d1, 12)
    P = np.array([[(a, y, z + h) for y, h in ((-.095, -.005), (-.090, .070), (-.070, .092), (.070, .092), (.090, .070), (.095, -.005))] for a in x])
    for i in range(5):
        A, B = P[:, i], P[:, i + 1]
        m = unit(np.array([0, *(np.array([-(B[0] - A[0])[2], (B[0] - A[0])[1]]))]))
        s.quads(A, B, m, None, "duct")
    for i, sg in ((0, 1), (-1, -1)):
        s.polygon(P[i], [sg, 0, 0], None, "duct")
    for q in np.arange(min(x) + .45, max(x) - .2, 1.20):   # 押さえの金具
        box(s, (q, 0, z + .050), EYE, (.024, .100, .047), "alu", .006)
        for g in (-1, 1):
            box(s, (q, g * .125, z + .003), EYE, (.030, .036, .005), "alu", .002)
            disc(s, (q, g * .135, z + .007), UP, .009, "bolt", 6, .006)
    if bend:
        k = np.linspace(0, np.pi / 2, 9)
        for y in (-.045, .045):
            tube(s, np.c_[S.X_TIP - d0 - .02 + .10 * np.sin(k), k * 0 + y, z + .045 - .08 * (1 - np.cos(k))], .036, "cover_blue", 12)
    return s


def slab(sh, d):
    """10 号車の、管の終わりにある斜めの平たい覆い。中央から屋根の縁へ延びる [写真 c08]"""
    s, rz = Soup(), roof(sh)
    k = np.linspace(0, 1, 13)
    c = np.c_[S.X_TIP - d - .55 * k, -1.02 * k]            # 中心線（後ろへ流れながら山側へ）
    t = unit(c[-1] - c[0])
    n = np.array([-t[1], t[0]])
    a, b = c + n * .20, c - n * .20
    h = .060 * np.clip(np.minimum(k / .12, (1 - k) / .12), .25, 1)
    up = lambda q, e: np.c_[q, rz(q[:, 1]) + e]
    A, B, A0, B0 = up(a, h), up(b, h), up(a, h * 0 - .01), up(b, h * 0 - .01)
    s.quads(A, B, UP, None, "roof_plate")
    s.quads(A, A0, [*n, .2], None, "roof_plate")
    s.quads(B, B0, [*-n, .2], None, "roof_plate")
    for i, g in ((0, -1), (-1, 1)):
        s.quads(np.array([A[i], B[i]]), np.array([A0[i], B0[i]]), [*(g * t), .2], None, "roof_plate")
    for q in (a - n * .03, b + n * .03):
        for p in up(q, h)[1:-1:2]:
            disc(s, p, UP, .009, "bolt", 6, .004)
    return s
