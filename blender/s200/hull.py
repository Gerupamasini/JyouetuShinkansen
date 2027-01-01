"""200 系 先頭車（221 形・222 形）の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

先頭の形は、性格の違う 2 つの立体の和:
  船体   … 丸い鼻先から箱形の車体まで。最大幅 W とその高さ zw、上は「甲板＋丸い肩」、下は「丸い裾」。
            裾から下は、内側へ傾いた平らなスカートの面（FOLD）。0 系譲りの鼻の丸みはここで決まる。
  運転台 … 船体の甲板に載る箱。前面の左右の平面・側面の平面・屋根の滑らかな最小値で囲み、
            一般の車体断面（env）からはみ出さないようにする。
運転台の形は窓の違いで 2 種類:
  "o" 登場時 … 平らなガラスを金属の枠で組んだ、正面が V 字の窓。面の継ぎ目の丸みがほとんどない
  "n" 更新車 … 面一の曲面ガラス。正面も側面との角も丸い
船体は 2 種類で共通（更新工事は窓まわりだけを作り替えた）。

各係数は d の滑らかな関数で、節点の値は写真と図面から最小二乗で決めた（photo.py → shape.json）。
鼻の下の、ボルトで留めたスカートとスノープラウはこの面に含めず、別に作る（skirt.py）。
"""
import functools
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

# 船体の係数の節点（先端からの距離 m）。先端の近くは変化が急なので sqrt(d) を変数にして補間する
KN = {
    "W":  [0, .03, .12, .3, .6, 1.0, 1.5, 2.2, 3.0, 3.9, 5.0, 6.5],                       # 最大幅の半分
    "zw": [0, .3, 1.0, 1.9, 3.1, 4.7, 6.5],                                               # 最大幅の高さ
    "Hu": [0, .03, .12, .3, .6, 1.0, 1.5, 2.1, 2.8, 3.5, 4.3, 5.1, 5.9, 6.7, 7.6],        # zw から甲板まで
    "Hl": [0, .03, .12, .3, .6, 1.0, 1.5, 2.2, 3.0, 4.6],                                 # zw から底まで
    "fy": [0, .9, 1.6, 2.4, 3.3, 4.3, 5.3, 6.4, 7.6],                                     # 肩の丸みの横幅 [m]
    "fz": [0, .9, 1.6, 2.4, 3.3, 4.3, 5.3, 6.4, 7.6],                                     # 肩の丸みの高さ [m]
    "cr": [0, .9, 1.8, 2.8, 3.8, 5.0, 6.2, 7.6],                                          # 甲板の反り（中心から縁までの下がり）
    "ln": [0, .9, 1.8, 2.8, 4.0, 5.5, 7.0],                                               # 側面上部の内倒れ
    "gy": [0, .5, 1.0, 1.6, 2.4, 4.6],                                                    # 裾の丸みの横幅 [m]
    "gz": [0, .5, 1.0, 1.6, 2.4, 4.6],                                                    # 裾の丸みの高さ [m]
}
FOLD = ("zf", "kf")                     # スカートの面: 折れる高さと、内倒れの傾き（両形式・全長で一定）
# 運転台の係数。前面: 中心の下端 dw（高さ ZB）、後傾 rk（奥行/高さ）、V 字の開き sw、丸み cb。側面: 下端の半幅 ys、平面形の傾き tw、その丸み tc、内倒れ tl
CAB = ["dw", "rk", "sw", "cb", "ys", "tw", "tc", "tl", "kc", "kt", "kv"]                 # kc = 前面と側面の角の丸み、kt = 屋根との角の丸み、kv = 甲板とのつなぎ目の丸み
ZR = [3.0, 3.6, 4.3, 5.2, 6.3, 7.6]                                                       # 屋根の中心の高さ zr の節点
CR = [3.0, 4.3, 5.8, 7.6]                                                                 # 屋根の反り cw の節点（|y| = 1 m での下がり）
NC = len(CAB) + len(ZR) + len(CR)                                                         # 運転台の係数の数
ZB, DS = 3.28, 3.6                      # 前面の下端を測る高さと、側面の半幅 ys を測る d
VE = dict(o=.004, n=.25)                # V 字の中心の丸みの大きさ [m]
ROUND = (.05, 1.10)                     # 鼻先では断面を丸みだけの円に近い形にする（効ききる d と、消える d）
QU, QL = 2.25, 2.2                      # 肩・裾の丸みの指数（2 = 円弧）
EAVE = (.42, 1.4)                       # 登場時の軒先: 屋根が窓の上の縁から立ち上がる傾き（前の縁から後ろへ、横の縁から内側へ）
SKIRT_D = (1.0, 2.2)                    # スカートの面が効き始める d と、効ききる d
# 床下まで続くスカート（形を作るときだけ使い、計測では使わない）: 上端 z、床の下面 z、下の角の丸み、前側の面の張り出し（下へ 1 m あたり）、傾きが移り変わる d [写真の三角測量]
SKIRT = dict(top=1.0, bottom=.21, r=.24, flare=.19, d=(1.66, 3.2), start=(1.0, 1.6))
FADE = 5.8                              # 一定の断面へ移り始める d
END = 7.6                               # これより後ろは断面が一定


def _cap(x):
    """0〜∞ を 0〜1 に滑らかに頭打ちにする（小さい値はそのまま）"""
    x = np.maximum(x, .03)
    return x / (1 + x ** 6) ** (1 / 6)


def step(t):
    t = np.clip(t, 0, 1)
    return t * t * (3 - 2 * t)


def smin(a, b, k):
    """滑らかな最小値。差が k 以内のところだけ丸くつなぐ"""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h ** 3 * k / 6


def smax(a, b, k):
    return -smin(-a, -b, k)


class Hull:
    def __init__(self, coef, cab, kind):
        self.c = {k: np.atleast_1d(np.asarray(v, float)) for k, v in coef.items()}
        self.cab, self.kind = np.asarray(cab, float), kind
        self.f = {}
        for k, kn in KN.items():
            x, v = np.sqrt(kn), self.c[k]
            self.f[k] = CubicSpline(x, v, bc_type=("not-a-knot", (1, 0.0)) if k in ("W", "Hu", "Hl") else ((1, 0.0), (1, 0.0)))
        n = len(CAB)
        self.p = dict(zip(CAB, self.cab[:n]))
        for k in ("kc", "kt", "kv"):
            self.p[k] = max(self.p[k], .006)
        self.zr = CubicSpline(ZR, self.cab[n:n + len(ZR)], bc_type=("natural", (1, 0.0)))
        self.cw = CubicSpline(CR, self.cab[n + len(ZR):], bc_type=("natural", (1, 0.0)))
        self.end = {k: float(self.c[k][-1]) for k in KN}                     # 一般の車体断面
        self.yb = None                                                       # スカートの上端の半幅（load で決める）
        self.g = None                                                        # 登場時の平らな窓（glaze で決める）

    def params(self, d):
        return {k: self.f[k](np.sqrt(np.clip(d, 0.0, KN[k][-1]))) for k in KN}

    # ---- 船体（正 = 内側、境界の近くではおおよその距離 m） ----
    def body(self, d, y, z, q, w=0.0, up=0.0):
        """断面の係数 q の船体。w = 断面を円に近づける割合、up = 甲板を持ち上げる量"""
        u = z >= q["zw"]
        W = np.maximum(q["W"], 1e-4)
        t = y / W
        H = np.maximum(np.where(u, q["Hu"] + up - q["cr"] * t * t, q["Hl"]), 1e-4)
        ry, rz = (v + (e - v) * w for v, e in ((W * _cap(np.where(u, q["fy"], q["gy"]) / W), W), (H * _cap(np.where(u, q["fz"], q["gz"]) / H), H)))
        n = 2 + (np.where(u, QU, QL) - 2) * (1 - w)
        v = np.clip((z - q["zw"]) / np.maximum(q["Hu"], 1e-4), 0, 1.3)
        ds = W - q["ln"] * v * v - y
        dt = H - np.abs(z - q["zw"])
        a = np.maximum(1 - ds / ry, 0) ** n
        b = np.maximum(1 - dt / rz, 0) ** n
        g = (a + b) ** (1 / n)
        r = np.where(a + b > 0, (a * ry + b * rz) / np.maximum(a + b, 1e-12), np.minimum(ry, rz))
        return (1 - g) * r

    def fold(self, d, y, z, W):
        """スカートの面までの距離。折れ目は双曲線で丸める"""
        t, u = step((d - SKIRT_D[0]) / (SKIRT_D[1] - SKIRT_D[0])), self.c["zf"][0] - z
        return W - y - self.c["kf"][0] * t * .5 * (u + np.sqrt(u * u + .03 ** 2))

    # ---- 運転台 ----
    def glaze(self, pts):
        """登場時の窓: 枠の外側の角 6 点から、正面と側面の平らな窓の面と、折れた軒先を決める。4 点ずつが 1 つの平面に載る（ずれ 4 mm 以内）"""
        P = {k: np.asarray(pts[k], float) for k in ("OCT", "OCB", "OFT", "OFB", "OST", "OSB")}
        pl = []
        for ks, sg in ((("OCB", "OFB", "OFT", "OCT"), 1), (("OFB", "OSB", "OST", "OFT"), 1)):
            Q = np.array([P[k] for k in ks])
            c, n = Q.mean(0), np.linalg.svd(Q - Q.mean(0))[2][2]
            n = n * np.sign(n @ (np.array([8.0, 0, 2.6]) - c)) * sg
            pl.append((c, n))
        self.g = dict(front=pl[0], side=pl[1], OCT=P["OCT"], OFT=P["OFT"], OST=P["OST"])
        return self

    def planes(self, d, y, z):
        """前面・側面・屋根の面までの距離"""
        f, s, r = self._planes(d, y, z)
        if self.g is None:
            return f, s, r
        g, t = self.g, step((d - 4.70) / .95)                                # 窓の後ろでは、なめらかな面へ移る
        at = lambda c, n: (d - c[0]) * n[0] + (y - c[1]) * n[1] + (z - c[2]) * n[2]
        f, s = at(*g["front"]), at(*g["side"]) * (1 - t) + s * t
        a, b, c = g["OCT"], g["OFT"], g["OST"]
        e1 = a[2] + (b[2] - a[2]) * y / b[1] + EAVE[0] * (d - a[0] - (b[0] - a[0]) * y / b[1]) - z
        x = (d - b[0]) / (c[0] - b[0])
        e2 = b[2] + (c[2] - b[2]) * x + EAVE[1] * (b[1] + (c[1] - b[1]) * x - y) - z + .6 * t
        return f, s, smin(smin(r, e1, .03), e2, .03)

    def _planes(self, d, y, z):
        p, e = self.p, VE[self.kind]
        v = np.sqrt(y * y + e * e) - e
        f = ((d - p["dw"]) - p["sw"] * v - p["cb"] * y * y - p["rk"] * (z - ZB)) / np.sqrt(1 + p["rk"] ** 2 + p["sw"] ** 2)
        x = d - DS
        s = (p["ys"] + p["tw"] * x - p["tc"] * x * x - y - p["tl"] * (z - ZB)) / np.sqrt(1 + p["tl"] ** 2 + p["tw"] ** 2)
        x = np.clip(d, ZR[0] - .8, END)
        return f, s, self.zr(x) - self.cw(x) * y * y - z

    def canopy(self, d, y, z):
        p = self.p
        f, s, r = self.planes(d, y, z)
        kc, kt = (p["kc"], p["kt"]) if self.g is None else (.010, .014 + (p["kt"] - .014) * step((d - 4.70) / .95))
        g = smin(smin(smin(f, s, kc), r, kt), z - 2.55, .05)                  # 前面の面を下へ延ばした所（鼻の下）は使わない
        return smin(g, self.body(d, y, z, self.end, up=.10 * (1 - step((d - 5.2) / (END - 5.2)))), .06)

    def inside(self, d, y, z):
        """正 = 車体の内側。境界の近くでは、おおよその距離 [m]"""
        d, y, z = np.broadcast_arrays(d, np.abs(y), z)
        q = self.params(d)
        s = self.body(d, y, z, q, 1 - step((d - ROUND[0]) / (ROUND[1] - ROUND[0])))
        s = smax(s, self.canopy(d, y, z), self.p["kv"])
        w = step((d - FADE) / (END - FADE))                                   # 運転台とのつなぎ目の丸みを客室の手前で消し、そこから後ろは一定の断面にする
        s = s * (1 - w) + self.body(d, y, z, self.end) * w
        s = smin(s, self.fold(d, y, z, q["W"]), .012)
        if self.yb is not None:
            s = np.where((z < SKIRT["top"]) & (d > SKIRT["start"][0]), np.maximum(s, self.skirt(d, y, z)), s)
        return np.where(d < 0, np.minimum(s, d), s)

    def skirt(self, d, y, z):
        """床下を覆うスカートと、平らな底の内側"""
        k, kf = SKIRT, self.c["kf"][0]
        a = -k["flare"] + (kf + k["flare"]) * step((d - k["d"][0]) / (k["d"][1] - k["d"][0]))
        zb = k["top"] + (k["bottom"] - k["top"]) * step((d - k["start"][0]) / (k["start"][1] - k["start"][0]))
        return smin(self.yb(np.clip(d, .8, END)) + a * (z - k["top"]) - y, z - zb, k["r"])

    def hang(self):
        """スカートの面を、船体の裾につなぐ"""
        d = np.linspace(.8, END, 60)
        self.yb = CubicSpline(d, _root(lambda y: self.inside(d, y, np.full(60, SKIRT["top"])), np.zeros(60), np.full(60, 2.0)))
        return self

    def centre(self, d):
        """断面を放射状に求めるときの中心の高さ"""
        q = self.params(d)
        return q["zw"] + .25 * (q["Hu"] - q["Hl"])

    def section(self, d, n=97):
        return section(self, d, n)


def _root(f, a, b, it=32):
    """f(a) > 0 > f(b) となる区間を二分法で詰める（ベクトル）"""
    a, b = np.array(a, float), np.array(b, float)
    for _ in range(it):
        m = .5 * (a + b)
        s = f(m) > 0
        a, b = np.where(s, m, a), np.where(s, b, m)
    return .5 * (a + b)


def section(h, d, n=97, rays=361):
    """距離 d の左半分の断面 [(y, z)]。中の点から放射状に求め、中心の上端から下端まで弧長で等分に並べ直す"""
    d = np.atleast_1d(np.asarray(d, float))
    th = np.linspace(0, np.pi, rays)
    D, cz = np.repeat(d[:, None], rays, 1), h.centre(d)[:, None]
    sx, sz = np.sin(th)[None], np.cos(th)[None]
    r = _root(lambda t: h.inside(D, t * sx, cz + t * sz), np.zeros(D.shape), np.full(D.shape, 5.0))
    Y, Z = r * sx, cz + r * sz
    s = np.concatenate([np.zeros((len(d), 1)), np.cumsum(np.hypot(np.diff(Y), np.diff(Z)), 1)], 1)
    out = np.empty((len(d), n, 2))
    for i in range(len(d)):
        t = np.linspace(0, s[i, -1], n)
        out[i, :, 0] = np.interp(t, s[i], Y[i])
        out[i, :, 1] = np.interp(t, s[i], Z[i])
    return out


@functools.lru_cache
def shape():
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json"), encoding="utf-8") as f:
        return json.load(f)


KIND = "o"                              # load() が省略時に使う運転台の形。spec.use が編成ごとに選ぶ


@functools.lru_cache
def _load(kind):
    j = shape()
    h = Hull(j["coef"], j["cab_" + kind], kind)
    return (h.glaze(j["points"]) if kind == "o" else h).hang()


def load(kind=None):
    return _load(kind or KIND)


@functools.lru_cache
def _line(name):
    s = shape()
    return CubicSpline(s[name + "_d"], s[name], bc_type=("natural", (1, 0.0))), s[name + "_d"][-1]


def line(name, d):
    """塗り分けの高さ。band_top / band_bottom = 更新車の緑の帯の上端・下端、hem = 登場時のクリーム色の下端（スカートの上の縁）"""
    f, end = _line(name)
    return f(np.clip(d, 0, end))


def seam():
    """鼻先のカバーの継ぎ目の d。軸に直角な平面"""
    return shape()["seam"]
