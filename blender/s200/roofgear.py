"""屋根上の機器: 冷房装置のカバー、下枠交差形パンタグラフ PS201、碍子、平らな床、風よけの板。

位置と形は、鉄道博物館の 222-35 を上から写した写真（冷房装置・格子・丸い吹き出し口・碍子・パンタグラフ・風よけ）と、
更新車を上から写した写真から読んだ。前後の位置は国鉄の形式図の値（spec.LAYOUT）。高さのうち公表値は、屋根 4.000 m と
冷房装置 4.115 m だけで、ほかは写真の比から出した推定。

パンタグラフの側の車端に付くものの座標は、原点 = 連結面の中心・レール上面、車両は +X 側。x がそのまま連結面からの距離になる。
"""
import numpy as np

import spec as S
from common import e2
from lib.shapes import EYE, UP, box, disc, lathe, tube
from lib.soup import Soup, rrect, unit

roof, patch = e2("roofgear").roof, e2("roofgear").patch
X = lambda d: S.X_TIP - d
TOP_W, FOOT_W, END_L = .66, .775, .17                       # 冷房装置のカバー: 上の面と裾の半幅、端の斜面の長さ
FAN_R = .43
Z_HEAD = S.Z_DECK + .46                                    # 碍子の頭
ZB = Z_HEAD + .07                                          # 台枠の高さ
POSTS = [(S.PANTA + a, b) for a in (-.54, .54) for b in (-.77, .77)]
ENDS = [(.49, .80), (.49, -.27)]                           # 車端の碍子 2 本 [写真]


# ---- 冷房装置のカバー ------------------------------------------------------------------
def ac(s, rz, d0, d1, g0, g1):
    """低い台形の覆い。横に通る桟、丸い吹き出し口、その両脇に 3 つずつの格子、外側の屋根に楕円の穴の列"""
    zt = S.AC_TOP
    top = lambda y: zt - .012 * (y / TOP_W) ** 2
    ys = np.r_[np.linspace(-TOP_W, TOP_W, 9)]
    y = np.r_[-FOOT_W, -TOP_W - .014, ys, TOP_W + .014, FOOT_W]
    z = np.r_[rz(FOOT_W) - .01, zt - .034, top(ys), zt - .034, rz(FOOT_W) - .01]
    x0, x1 = X(d1), X(d0)
    full = np.stack([y, z], 1)
    foot = np.stack([y, np.r_[rz(y)] - .01], 1)
    L, R = [np.c_[np.full(len(y), x), p] for x, p in ((x0 + END_L, full), (x1 - END_L, full))]
    c = np.array([.5 * (x0 + x1), 0, 3.6])
    n = unit(np.stack([z * 0, -np.gradient(z), np.gradient(y)], 1))
    n[0], n[-1] = unit([0, -1, .6]), unit([0, 1, .6])
    hard = [0, 1, 2, len(y) - 3, len(y) - 2]                                 # 角の立つ所は面ごとの法線
    for i in range(len(y) - 1):
        m = unit(np.array([0, -(z[i + 1] - z[i]), y[i + 1] - y[i]])) if i in hard else n[[i, i + 1]]
        s.quads(L[[i, i + 1]], R[[i, i + 1]], m, None, "ac_cover")
    for E, F, sg in ((L, np.c_[np.full(len(y), x0), foot], -1), (R, np.c_[np.full(len(y), x1), foot], 1)):
        s.quads(E, F, unit([sg * .6, 0, .8]), None, "ac_cover")
    w = .5 * (g0 + g1)                                                       # 格子と丸い吹き出し口の中心
    half = .80
    bars = [d for d in np.r_[np.arange(w - half - .10, d0 + .25, -1.08), np.arange(w + half + .10, d1 - .25, 1.08)]]
    for d in bars:                                                           # 横に通る桟
        q = np.c_[np.full(len(ys) + 2, X(d)), np.r_[-TOP_W - .012, ys, TOP_W + .012], np.r_[zt - .030, top(ys), zt - .030]]
        for a, h in ((-.018, 1), (.018, -1)):
            s.quads(q + [a, 0, -.004], q + [a * .7, 0, .010], [np.sign(a), 0, .4], None, "ac_cover")
        s.quads(q + [-.0126, 0, .010], q + [.0126, 0, .010], UP, None, "ac_cover")
    f = np.array([X(w), 0, zt + .0015])                                      # 丸い吹き出し口
    lathe(s, f, UP, [(FAN_R + .020, -.002), (FAN_R + .016, .008), (FAN_R, .008), (FAN_R - .006, .001)], "ac_cover", 40)
    disc(s, f, UP, FAN_R - .004, "gap", 40)
    for v in np.linspace(-.38, .38, 17):
        h = np.sqrt((FAN_R - .006) ** 2 - v * v)
        box(s, f + [v, 0, .005], EYE, (.0070, h, .0025), "ac_slat")
    box(s, f + [0, 0, .010], EYE, (FAN_R, .012, .003), "ac_cover")
    for sg in (-1, 1):                                                       # 両脇の格子: 3 つの枠に、細い羽根が並ぶ
        for k in (-1, 0, 1):
            o = np.array([X(w) + k * .53, sg * .565, top(.565) + .0012])
            box(s, o, EYE, (.245, .092, .0004), "gap")
            for v in np.linspace(-.075, .075, 6):
                box(s, o + [0, v, .004], EYE, (.245, .0052, .004), "ac_slat")
            for v in (-.245, -.082, .082, .245):
                box(s, o + [v, 0, .0055], EYE, (.006, .096, .0045), "ac_cover")
        g = np.linspace(-.95, .95, 12)                                       # 外側の屋根にある楕円の穴の列
        yy = sg * .885
        nn = unit([0, sg * float(rz(.80) - rz(.97)), .17])
        box(s, (X(w), yy, float(rz(yy)) + .004), [[1, 0, 0], np.cross(nn, [1, 0, 0]), nn], (1.08, .072, .007), "roof", .004)
        for v in g:
            t = np.linspace(0, 2 * np.pi, 15)[:-1]
            p = np.array([X(w) + v, yy, float(rz(yy)) + .0122])
            s.polygon(p + np.cos(t)[:, None] * [.060, 0, 0] + np.sin(t)[:, None] * np.cross(nn, [1, 0, 0]) * .038, nn, None, "gap")


def top(sh):
    """車体の屋根に付くもの（パンタグラフの側の車端を除く）。車両自身の座標"""
    s, rz = Soup(), roof(sh)
    lay = S.LAYOUT[S.KIND]
    for (d0, d1), (g0, g1) in zip(lay["ac"], lay["grille"]):
        ac(s, rz, d0, d1, g0, g1)
    a, b = lay["ac"][0][1] + .25, lay["ac"][1][0] - .25                       # 2 つのカバーの間: 滑り止めの暗い帯と板の継ぎ目 [写真 funini 03]
    for sg in (-1, 1):
        for p, q in zip(np.linspace(a, b, 4)[:-1], np.linspace(a, b, 4)[1:]):
            x = np.array([X(q) + .03, X(p) - .03])
            s.quads(np.c_[x, x * 0 + sg * .20, x * 0 + rz(.20) + .0016], np.c_[x, x * 0 + sg * .48, x * 0 + rz(.48) + .0016], UP, None, "roof_dark")
        x = np.linspace(X(S.LENGTH - .9), X(6.3 if S.HEAD else .9), 2)
        nn = unit([0, sg * .25, 1])
        for v in (1.12,):                                                    # 縦に通る継ぎ目
            s.quads(np.c_[x, x * 0 + sg * (v - .006), x * 0 + rz(v - .006) + .0018], np.c_[x, x * 0 + sg * (v + .006), x * 0 + rz(v + .006) + .0018], nn, None, "roof_dark")
    y = np.linspace(-1.34, 1.34, 21)
    for d in np.arange(a, b + .1, (b - a) / 3):                               # 横の継ぎ目
        p = np.c_[np.full(21, X(d)), y, rz(y) + .0018]
        s.quads(p - [.005, 0, 0], p + [.005, 0, 0], unit(np.stack([y * 0, y * .22, y * 0 + 1], 1)), None, "roof_dark")
    if not S.PAN_D and S.NEW and S.NO < len(S.CARS[S.VARIANT]):                # 更新車: 向かい合う車両の端にも風よけが立つ [写真 funini 02]
        q = Soup()
        shield(q, rz, .78)
        q.P = [p * [1, 1, 1] + [X(S.LENGTH), 0, 0] for p in q.P]
        s.merge(q)
    return s


# ---- パンタグラフの側の車端（原点 = 連結面）--------------------------------------------------
def shield(s, rz, xb):
    """風よけの板: 上から見ると中央が引っ込んだ弧で、両端が低い。裏は斜めの覆い"""
    y = np.linspace(-1.10, 1.10, 25)
    k = np.abs(y) / 1.10
    x = xb - .20 * k ** 2.2
    zt = np.interp(k, [0, .70, .80, 1.0], [4.33, 4.315, 4.27, 3.985])
    low = np.minimum(rz(y), 4.0) - .02 if xb < 1 else np.where(k < .985, S.Z_DECK - .01, rz(y) - .02)
    A, B = np.stack([x, y, low], 1), np.stack([x + .05, y, zt], 1)
    t = unit(np.gradient(A, axis=0))
    n = unit(np.cross(t, B - A))
    n *= np.sign(-n[:, :1])
    s.quads(A, B, n, None, "roof_cover")
    C = B + np.c_[np.full(25, .022), y * 0, y * 0]
    s.quads(B, C, UP, None, "roof_cover")
    D = np.stack([x + .30, y, np.minimum(np.maximum(rz(y), S.AC_TOP * (k < .62)), zt - .02) - .01], 1)
    s.quads(C, D, unit([.75, 0, .65]), None, "roof_cover")
    for i, sg in ((0, -1), (-1, 1)):
        s.quads(np.array([A[i], B[i]]), np.array([D[i] * [1, 1, 0] + [0, 0, low[i]], D[i]]), [0, sg, 0], None, "roof_cover")
    for i in range(1, 25, 3):
        p = .93 * A[i] + .07 * B[i]
        disc(s, p, n[i], .010, "bolt", 6, .005)


def insulator(s, x, y, z0, h, r=.098, n=8):
    """ひだの深い碍子。下が少し太い。暗い丸穴の中から立つ [写真]"""
    disc(s, (x, y, S.Z_DECK + .0015), UP, .175, "gap", 30)
    prof = [(r * .78, 0)]
    for i in range(n):
        a = h * (i + .5) / n
        t = 1 - .20 * i / n
        prof += [(r * .74 * t, a - h * .34 / n), (r * t, a - h * .12 / n), (r * t, a + h * .05 / n), (r * .74 * t, a + h * .34 / n)]
    lathe(s, (x, y, z0), UP, prof + [(r * .60, h)], "insulator", 18)
    lathe(s, (x, y, z0 + h), UP, [(.062, -.006), (.062, .040), (.040, .048), (0, .050)], "panta_dark", 16)


def deck(sh):
    """平らな床、碍子、点検穴、風よけ"""
    s, rz = Soup(), roof(sh)
    a, b, w, z = S.END_GAP, S.DECK_X, S.DECK_W, S.Z_DECK
    y = np.linspace(-w, w, 9)
    s.quads(np.c_[y * 0 + a, y, y * 0 + z], np.c_[y * 0 + b, y, y * 0 + z], UP, None, "roof")
    for sg in (-1, 1):
        e = np.array([(a, sg * w), (b, sg * w)])
        s.quads(np.c_[e, [z, z]], np.c_[e, [rz(w)] * 2], [0, -sg, .3], None, "roof")
    s.quads(np.c_[y * 0 + b, y, y * 0 + z], np.c_[y * 0 + b, y, rz(y)], [-1, 0, 0], None, "roof")
    for x, v in ENDS:
        insulator(s, x, v, z - .05, .54)
    for x, v in POSTS:
        insulator(s, x, v, z - .04, Z_HEAD - z - .01)
    for x, v, p, q in ((1.50, .90, .22, .13), (1.42, -.93, .13, .11)):        # 四角い穴
        o = rrect(x - p, x + p, v - q, v + q, .03, 4)
        s.polygon(np.c_[o, np.full(len(o), z + .0015)], UP, None, "gap")
    x = np.array([a, b - .2])
    for v in (-.52, .52):                                                     # 床板の継ぎ目
        s.quads(np.c_[x, x * 0 + v - .004, x * 0 + z + .0012], np.c_[x, x * 0 + v + .004, x * 0 + z + .0012], UP, None, "roof_dark")
    for v in (-1.0, 1.0):
        for q in np.arange(a + .12, b, .30):
            disc(s, (q, v, z), UP, .010, "bolt", 6, .005)
    shield(s, rz, b + .20)
    return s


def pantograph():
    """下枠交差形。原点 = 連結面の中心・レール上面。使うときの高さまで上げた状態。
    写真は折りたたんだ状態なので、上げたときの腕の角度は、腕の長さからの推定"""
    s, Z, c = Soup(), S.Z_BOW, np.array([S.PANTA, 0, 0])
    at = lambda x, y, z: c + [x, y, z]
    for sx in (-1, 1):                                                        # 碍子の頭から中央の台枠への腕
        for sy in (-1, 1):
            tube(s, [at(.54 * sx, .77 * sy, Z_HEAD + .045), at(.50 * sx, .66 * sy, Z_HEAD + .050), at(.44 * sx, .50 * sy, ZB - .03)], .024, "panta_dark", 8)
        box(s, at(.44 * sx, 0, ZB - .03), EYE, (.030, .56, .026), "panta_dark", .006)
    o = rrect(-.56, .56, -.42, .42, .07, 6)                                   # 台枠を覆うクリーム色の板 [写真]
    A, B, C = [c + np.c_[o * k, np.full(len(o), z)] for k, z in ((1, ZB - .075), (1, ZB + .010), (.965, ZB + .024))]
    m = unit(np.c_[o, np.zeros(len(o))])
    s.quads(A, B, m, None, "roof_cover", True)
    s.quads(B, C, unit(m + UP), None, "roof_cover", True)
    s.polygon(C, UP, None, "roof_cover")
    s.polygon(A, -UP, None, "under_dark")
    for x in (-.50, -.17, .17, .50):
        for y in (-.36, .36):
            disc(s, at(x, y, ZB + .024), UP, .010, "bolt", 6, .004)
    px, ex, ez, tx, tz = .26, .47, ZB + .42, .09, Z - .060                     # 主軸、ひじ、頂点
    hw = .46
    for g in (-1, 1):
        x0 = -g * px
        tube(s, [at(x0, -.60, ZB + .035), at(x0, .60, ZB + .035)], .032, "panta_dark", 12)                # 主軸
        for h in (-1, 1):
            box(s, at(x0, .47 * h, ZB + .035), EYE, (.055, .030, .045), "panta_dark", .008)
            e = at(g * ex, h * hw, ez)
            tube(s, [at(x0, h * (.555 + .03 * g), ZB + .035), e + [0, h * .02 * g, 0]], np.array([.026, .020]), "panta", 10)       # 下枠: 前後の組が交差する
            tube(s, [e - [0, .05, 0], e + [0, .05, 0]], .025, "panta_dark", 10)
            tube(s, [e, at(g * tx, h * (hw + .10), tz)], np.array([.018, .014]), "panta", 8)                     # 上枠
        tube(s, [at(g * ex, -hw * g, ez), at(g * tx, (hw + .10) * g, tz)], .012, "panta", 6)                  # 斜めの控え
        tube(s, [at(x0, .12 * g, ZB + .05), at(-x0 * .2, .12 * g, ZB + .05)], .030, "panta_dark", 12)        # 主ばね
    for h in (-1, 1):
        box(s, at(0, h * (hw + .10), tz), EYE, (.17, .018, .016), "panta", .004)
    for g in (-1, 1):                                                         # 集電舟 2 本と、両端の下がったホーン
        x = .135 * g
        box(s, at(x, 0, Z - .026), EYE, (.026, .62, .013), "panta", .004)
        for y in np.arange(-6, 6) * .100 + .05:
            box(s, at(x, y, Z - .006), EYE, (.018, .048, .007), "panta_dark", .002)
        for h in (-1, 1):
            k = np.linspace(0, 1, 9)
            tube(s, np.stack([c[0] + x + 0 * k, h * (.60 + .36 * k), Z - .018 - .21 * k ** 2.2], 1), .013, "panta", 8)
            tube(s, [at(x, h * (hw + .10), Z - .035), at(x * .8, h * (hw + .10), tz)], .014, "panta_dark", 8)
    # 車端の碍子への導線
    (xa, ya), (xb, yb) = ENDS
    zt = S.Z_DECK + .54
    box(s, (xa, .5 * (ya + yb), zt + .03), EYE, (.020, .5 * (ya - yb), .010), "panta", .003)
    tube(s, [(xa, yb, zt + .03), (.80, -.35, zt + .01), at(-.44, -.30, ZB)], .014, "cable", 7)
    return s
