"""E7 系 先頭車の外板の形を式で表す（numpy / scipy だけで動く。bpy は使わない）。

座標（このモジュールの中）:
  d = 先端からの距離（後ろ向きが正）, y = 左が正, z = レール上面から上 [m]

曲面は 2 つのパラメータ (t, q) で表す。t は先端からの距離、q は断面のまわりの位置。
  q = 0      … 屋根（ボンネット）の中心
  q = QA     … 肩の稜線（青と銅色の塗り分けが沿う線）
  q = QB     … 先端を一周する折れ線（下の銅色の帯の上端が沿う線）。前では大きく張り出し、後ろでは側面の最も広い所になる
  q = 1      … スカートの下端
折れ線より上は、d = t の断面。3 つの点（中心、稜線、折れ線）と側面の中ほどの点を、向きを決めた 3 次曲線でつなぐ。
運転台のドームは、中心の高さから |y|^p で落ちる山を、上面に滑らかな最大値で重ねる。
折れ線より下は、折れ線に沿って縦断面（奥行き e、下がり）を動かした面。前では後ろ向き、横では内向きに引っ込む。

各係数は d の滑らかな関数で、節点の値は写真から最小二乗で決めた（photo.py → shape.json）。
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

QA, QB = .27, .76
END = 10.5          # これより後ろは断面が一定
NQ = 100            # 解くときの q の分割数。丸みの大きさもこの目盛で決める
TIP = .60           # 先端の放物線から、稜線のある断面へ移りおわる位置
ROUND = .75         # 折れ線・稜線の丸み（q の 1 目盛 = 約 3.5 cm に対する標準偏差）

_A = [0, 0.131, 0.438, 0.875, 1.488, 2.188, 2.887, 3.587, 4.375, 5.25, 6.125, 7, 7.875, 9.013, 10.5]
_B = [0, 0.263, 0.787, 1.488, 2.275, 3.15, 4.112, 5.25, 6.562, 8.05, 10.5]
KN = {
    "Ht": [0, 0.009, 0.035, 0.088, 0.175, 0.35, 0.612, 0.963, 1.4, 1.925, 2.538, 3.238, 4.025, 4.9, 5.775, 6.475, 7.087, 7.7, 8.4, 9.275, 10.5],  # 折れ線から中心の上面までの高さ
    "yb": [0, 0.009, 0.035, 0.088, 0.175, 0.35, 0.612, 0.963, 1.4, 2.012, 2.712, 3.587, 4.638, 5.95, 7.7, 10.5],                             # 折れ線の半幅
    "zb": [0, 0.175, 0.525, 1.05, 1.75, 2.625, 3.675, 4.9, 6.475, 8.225, 10.5],                                                     # 折れ線の高さ
    "ra": _A,        # 稜線の半幅 / yb
    "ha": _A,        # 稜線の高さ（折れ線から）/ Ht
    "a0": _A,        # 稜線での上面の傾き（外下がりが正、下がり / 横）
    "a1": _B,        # 稜線での側面の傾き [rad]
    "rm": _A,        # 側面の中ほどの点の半幅（稜線 0 〜 折れ線 1）
    "am": _B,        # 中ほどの点での傾き [rad]
    "b1": _B,        # 折れ線での側面の傾き [rad]
    "hA": _B, "hM": _B, "hN": _B, "hB": _B,   # 曲線の張り（弦の長さに対する割合）
    "zc": [0, 0.438, 1.05, 1.925, 2.975, 4.375, 7, 10.5],                                # スカートの下端の高さ
    "s0": _B, "e1": _B, "s1": _B,             # 折れ線より下の奥行き: 始まりの傾き、下端での値、下端での傾き [m]
    "zD": [2.275, 2.8, 3.325, 3.85, 4.375, 4.987, 5.6, 6.212, 6.825, 7.525, 8.4],               # ドームの中心の高さ
    "yD": [2.275, 3.15, 4.025, 4.9, 5.775, 6.65, 8.4],                                   # ドームが .35 m 下がる半幅
    "pD": [2.275, 4.375, 6.125, 8.4],                                                   # ドームの落ち方の指数
    "kv": [2.275, 3.938, 5.688, 8.4],                                                   # ドームの付け根の丸み
}
DOME = {"zD", "yD", "pD", "kv"}


class Hull:
    def __init__(self, coef):
        self.c = {k: np.asarray(v, float) for k, v in coef.items()}
        self.f = {}
        for k, kn in KN.items():
            x = np.sqrt(np.asarray(kn, float))
            bc = ((2, 0.0), (1, 0.0)) if k not in DOME else ((2, 0.0), (2, 0.0))
            self.f[k] = CubicSpline(x, self.c[k], bc_type=bc)

    def par(self, k, d):
        kn = KN[k]
        return self.f[k](np.sqrt(np.clip(d, kn[0], kn[-1])))

    def surface(self, t, m=1):
        """距離 t の並び × q の並び（NQ*m + 1 点）の点 (d, y, z)"""
        t = np.maximum(np.atleast_1d(np.asarray(t, float)), 0.0)
        p = {k: self.par(k, t)[:, None] for k in KN}
        n = NQ * m
        ka, kb = round(QA * n), round(QB * n)
        km = (ka + kb) // 2
        yb, zb, Ht = p["yb"], p["zb"], p["Ht"]
        ya, za = yb * p["ra"], zb + Ht * p["ha"]
        ym, zm = ya + (yb - ya) * p["rm"], .5 * (za + zb)
        # 上面
        u = np.linspace(0, 1, ka + 1)[None]
        z0 = zb + Ht + (za - zb - Ht) * (3 * u * u - 2 * u ** 3) - ya * p["a0"] * (u ** 3 - u * u)
        y0 = ya * u
        kn = KN["zD"]
        w = np.clip(np.minimum((t - kn[0]) / .4, (kn[-1] - t) / .6), 0, 1)[:, None]
        w = w * w * (3 - 2 * w)
        zD = p["zD"] - .35 * (np.sqrt(y0 * y0 + 1e-4) / p["yD"]) ** p["pD"]
        k = np.maximum(p["kv"], .01)
        h = np.maximum(k - np.abs(z0 - zD), 0) / k
        z1 = z0 + (np.maximum(z0, zD) + h ** 3 * k / 6 - z0) * w
        # 側面
        cs = lambda a: (np.cos(a), -np.sin(a))
        def bez(P, a, ha, Q, b, hb, n):
            c = np.hypot(P[0] - Q[0], P[1] - Q[1])
            s = np.linspace(0, 1, n + 1)[None, 1:]
            A, B = cs(a), cs(b)
            return [(1 - s) ** 3 * P[i] + 3 * (1 - s) ** 2 * s * (P[i] + A[i] * ha * c) + 3 * (1 - s) * s * s * (Q[i] - B[i] * hb * c) + s ** 3 * Q[i] for i in (0, 1)]
        yA, zA = bez((ya, za), p["a1"], p["hA"], (ym, zm), p["am"], p["hM"], km - ka)
        s = np.linspace(0, 1, km - ka + 1)[None, 1:]
        zA = zA + (z1[:, -1:] - z0[:, -1:]) * (1 - s) ** 3
        yB, zB = bez((ym, zm), p["am"], p["hN"], (yb, zb), p["b1"], p["hB"], kb - km)
        # 先端。稜線は、塗り分けが折れ線にぶつかる所（先端から約 .37 m）より前では消える。断面を放物線にすると、先端でも面の向きが 1 つに決まる
        Y, Z = np.concatenate([y0, yA, yB], 1), np.concatenate([z1, zA, zB], 1)
        w = np.clip(1 - t / TIP, 0, 1)[:, None]
        w = w * w * (3 - 2 * w)
        Z = Z + (zb + Ht * (1 - (Y / np.maximum(yb, 1e-9)) ** 2) - Z) * w
        # 折れ線より下
        x = np.sqrt(t)
        dy = np.where(t < END, self.f["yb"](np.minimum(x, np.sqrt(END)), 1), 0.0)            # 折れ線を上から見た曲線の、内向きの法線
        nd, ny = dy, -2 * x
        L = np.hypot(nd, ny) + 1e-12
        nd, ny = (nd / L)[:, None], (ny / L)[:, None]
        s = np.linspace(0, 1, n - kb + 1)[None, 1:]
        e = p["s0"] * (s ** 3 - 2 * s * s + s) + p["e1"] * (3 * s * s - 2 * s ** 3) + p["s1"] * (s ** 3 - s * s)
        D = np.repeat(t[:, None], n + 1, 1)
        D[:, kb + 1:] += e * nd
        G = np.stack([D, np.concatenate([Y, yb + e * ny], 1), np.concatenate([Z, zb + s * (p["zc"] - zb)], 1)], -1)
        return smooth(G, ROUND * m)


def smooth(G, s):
    """q の向きに丸める（中心線では左右対称、下端はそのまま延ばす）"""
    r = int(np.ceil(3.2 * s))
    w = np.exp(-.5 * (np.arange(-r, r + 1) / s) ** 2)
    w /= w.sum()
    top = G[:, r:0:-1] * [1, -1, 1]
    bot = 2 * G[:, -1:] - G[:, -2:-r - 2:-1]
    E = np.concatenate([top, G, bot], 1)
    out = sum(w[i] * E[:, i:i + G.shape[1]] for i in range(2 * r + 1))
    out[:, 0, 1] = 0.0
    return out


def load(path=None):
    with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as f:
        return Hull(json.load(f)["coef"])
