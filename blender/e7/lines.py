"""先頭部の曲面の上に引く線（塗り分け、前面窓の外周、前頭カバーの継ぎ目）。

線は曲面のパラメータ (t, q) の滑らかな関数で、節点の値は写真から最小二乗で決めた（photo.py → shape.json の lines）。
  U1   青と銅色の境（鼻先の折れ線から、肩の稜線に沿って屋根まで）
  U1b  その前の端。折れ線から下の帯の下端まで
  U2   銅色と、側面の白の境（上）
  L1   側面の白と、下の銅色の帯の境。U2 と同じ点から始まる
  L2   銅色・青と、下の白の境。先端を一周する
  GL   前面の黒いガラスの外周（前の中心から後ろの中心まで）
  H    前頭カバーの継ぎ目（上の中心から下端まで）
"""
import json
import os

import numpy as np
from scipy.interpolate import CubicSpline

from hull import END, QA, QB

WU = np.linspace(0, 1, 14)                            # 上の帯の節点（sqrt(t - t0) の割合）
K1 = np.array([.72, 1.1, 1.75, 2.6, 3.7, 4.8, 5.95, 6.8, 7.5, 8.1, 8.65, 9.2, 9.7, 10.3, 11.4])
K2 = np.array([0, .04, .17, .43, .87, 1.6, 2.4, 3.5, 4.8, 5.95, 6.8, 7.5, 8.1, 8.65, 9.2, 9.7, 10.3, 11.4])
W1 = np.sqrt((K1 - K1[0]) / (K1[-1] - K1[0]))        # 下の帯の上端の節点
AG = np.radians([0, 16, 32, 48, 62, 76, 90, 104, 118, 134, 150, 165, 180])
DG, LG = 5.25, 2.36
QH1, QH2 = np.linspace(0, QB, 7), np.linspace(QB, 1, 6)
COUNT = {"U1": 1 + 13, "U1b": 3, "U2": 1 + 14, "L1": len(K1) - 1, "L2": len(K2), "GL": len(AG), "H": 7 + 5}      # 線ごとの未知数の数


def spl(k, v, x, bc="natural"):
    return CubicSpline(k, v, bc_type=bc)(np.clip(x, k[0], k[-1]))


def curve(c, typ, s):
    """線の上の点の (t, q)。c = {線: 係数}、s は 0〜1"""
    v = c.get(typ)
    if typ == "U1":
        return v[0] + (END - v[0]) * s * s, spl(WU, np.r_[QB, v[1:]], s)
    if typ == "U2":
        return v[0] + (END - v[0]) * s * s, spl(WU, v[1:], s)
    if typ == "U1b":
        d0, (dm, de, qe) = c["U1"][0], v
        return d0 * (1 - s) * (1 - 2 * s) + dm * 4 * s * (1 - s) + de * s * (2 * s - 1), QB + (qe - QB) * s
    if typ == "L1":
        d0, q0 = c["U2"][:2]
        return d0 + (K1[-1] - d0) * s * s, spl(W1, np.r_[q0, v], s)
    if typ == "L2":
        k = np.sqrt(K2)
        r = k[0] + (k[-1] - k[0]) * s
        return r * r, spl(k, v, r)
    if typ == "GL":
        r, a = spl(AG, v, np.pi * s, ((1, 0.), (1, 0.))), np.pi * s
        return DG - LG * r * np.cos(a), QA * r * np.sin(a)
    if typ == "H":
        return np.where(s < QB, spl(QH1, v[:7], s, ((1, 0.), (2, 0.))), spl(QH2, v[6:], s)), s
    if typ == "CH":                                       # 折れ線
        return 5 * s * s, np.full(np.shape(s), QB)
    if typ == "SK":                                       # スカートの下端
        return .02 + 5 * s * s, np.ones(np.shape(s))
    raise KeyError(typ)


def load(path=None):
    """shape.json の {線: 係数}"""
    with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "shape.json")) as f:
        return {k: np.array(v, float) for k, v in json.load(f)["lines"].items()}
