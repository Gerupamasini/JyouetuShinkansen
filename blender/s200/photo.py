"""200 系の先頭形状の計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/s200/photo.py             今の解で、写真ごとの誤差を表示する
  python3 blender/s200/photo.py --solve     解き直して photos.json と shape.json を書き直す（約 20 秒）
  python3 blender/s200/photo.py --holdout [A B …]   一つ抜き検証。写真を 1 枚ずつ外して解き直し、外した写真とのずれを表示する（1 枚 約 15 秒）

photos.json の点と線（写真 13 枚から読み取った画素）と、国鉄の形式図の輪郭に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の船体と、2 種類の運転台の係数、塗り分けの高さ、鼻先のカバーの継ぎ目
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み、画像の中心）と、灯火・窓・扉・点検ふたの角の位置

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類（名前の頭文字）: S = 輪郭（視線が曲面に接する）、QR / QL = 右 / 左のレールの頭の中心（高さの基準）、
  BU / BL = 更新車の緑の帯の上端 / 下端、G = クリーム色の下端、H = 鼻先のカバーの継ぎ目
点の名前の末尾: .R = 右側（y < 0）、.L = 左側、.C = 中心線の上
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.optimize import least_squares
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hull                                       # noqa: E402
from hull import CAB, CR, KN, ZB, ZR, Hull        # noqa: E402

FILE = os.path.join(HERE, "photos.json")
BK = np.array([0, .15, .5, 1.0, 1.7, 2.5, 3.3, 4.1, 5.0, 6.0, 7.6])              # 緑の帯の高さの節
GK = np.array([0, .15, .5, 1.0, 1.7, 2.5, 3.5, 4.6])                            # クリーム色の下端の節
FIX = {("W", 0), ("Hu", 0), ("Hl", 0)}
COEF = [(k, i) for k in [*KN, *hull.FOLD] for i in range(len(KN[k]) if k in KN else 1) if (k, i) not in FIX]
KINDS = "on"
TYPES = {"S": 0, "BU": 1, "BL": 2, "H": 3, "G": 4, "QR": 5, "QL": 6}
NC = 10                                            # カメラの未知数: 焦点距離の対数、回転 3、位置 3、歪み、画像の中心のずれ 2（幅との比）
OFFSKIN = {"HL": .03}                              # 曲面から少し離れてよい点（灯火の平らなガラス）[m]
CREASE = {n: .015 for n in ("OCT", "OCB", "OFT", "OFB", "OST", "OSB", "RCb", "RCt")}      # 窓枠の角
RAIL = .75                                         # レールの頭の中心の |y|（軌間 1.435 m の内側から 32 mm）
_JOB = None

# 図面から読んだ出発点
TOP = dict(zip(KN["Hu"], [1.79, 1.99, 2.22, 2.42, 2.70, 2.92, 3.11, 3.24, 3.33, 3.42, 3.56, 3.75, 3.90, 3.98, 4.0]))
LOW = dict(zip(KN["Hl"], [1.79, 1.60, 1.42, 1.22, 1.05, .90, .70, .45, .25, .20]))
START = dict(W=[0, .20, .36, .55, .79, 1.03, 1.245, 1.465, 1.62, 1.68, 1.69, 1.69], zw=[1.79, 1.65, 1.5, 1.42, 1.36, 1.35, 1.35],
             fy=[2, 1.6, 1.3, 1.1, .95, .8, .65, .55, .5], fz=[1.4, 1.3, 1.2, 1.1, 1.0, .8, .65, .55, .5], cr=[.03, .05, .08, .1, .12, .12, .12, .12],
             ln=[.03, .05, .07, .09, .11, .12, .12], gy=[2, 1.1, .8, .6, .5, .35], gz=[.7, .6, .6, .5, .4, .3], zf=[1.05], kf=[.33])
_zw = lambda k: np.interp(np.sqrt(KN[k]), np.sqrt(KN["zw"]), START["zw"])
START["Hu"] = np.array(list(TOP.values())) - _zw("Hu")
START["Hl"] = _zw("Hl") - np.array(list(LOW.values()))
#            dw    rk   sw   cb   ys    tw   tc    tl   kc   kt   kv    zr (6)                              cw (4)
START_CAB = dict(o=[2.58, .98, .55, .0, 1.33, .28, .0, .45, .03, .03, .03, 3.90, 4.00, 4.06, 4.07, 4.04, 4.0, .12, .10, .09, .09],
                 n=[2.55, 1.0, .45, .08, 1.36, .28, .02, .42, .25, .25, .08, 3.90, 4.02, 4.08, 4.09, 4.05, 4.0, .12, .10, .09, .09])
SD_CAB = dict(o=[.2, .3, .2, .03, .2, .12, .03, .2, .02, .04, .03] + [.15, .08, .06, .05, .04, .004] + [.06] * 3 + [.02],
              n=[.2, .3, .2, .08, .2, .12, .05, .2, .12, .12, .06] + [.15, .08, .06, .05, .04, .004] + [.06] * 3 + [.02])
POINTS = dict(HL=(.81, .96, 1.69), AF=(1.61, .68, 3.06), AR=(2.45, .70, 3.18), CDtf=(4.905, 1.66, 3.06), CDtr=(5.395, 1.66, 3.06), CDbf=(4.905, 1.68, 1.35), CDbr=(5.395, 1.69, 1.35),
              OCT=(3.15, 0, 3.86), OCB=(2.6, 0, 3.3), OFT=(3.79, 1.12, 3.72), OFB=(3.36, 1.27, 3.24), OST=(4.55, 1.38, 3.65), OSB=(4.75, 1.56, 3.28),
              RT=(5.0, 1.52, 3.36), RPb=(3.95, 1.42, 3.25), RPt=(4.15, 1.2, 3.68), RCb=(2.7, 0, 3.36), RCt=(3.2, 0, 3.86))
SECTION = ((1.16, 3.92), (1.39, 3.822), (1.52, 3.745), (1.61, 3.64), (1.658, 3.43), (1.62, .63), (1.44, .22))      # 一般断面の (|y|, z)。上の 5 点は車端の写真（222-35、鉄道博物館）、下の 2 点は形式図


class Problem:
    def __init__(self, P, drop=()):
        self.P, self.cams = P, [k for k in P["photos"] if k not in drop]
        self.names = P["names"]
        self.nS = len(COEF)
        self.iA = self.nS                                       # 運転台 2 種類
        self.iB = self.iA + 2 * hull.NC                         # 帯の上端・下端
        self.iG = self.iB + 2 * len(BK)
        self.iH = self.iG + len(GK)                             # 継ぎ目
        self.iC = self.iH + 1
        self.iP = self.iC + NC * len(self.cams)
        self.n = self.iP + 3 * len(self.names)
        uv, cid, typ, w = [], [], [], []
        ph = P["photos"]
        for j, k in enumerate(self.cams):
            for n, c in ph[k]["curves"].items():
                uv += c
                cid += [j] * len(c)
                typ += [TYPES[n[:2] if n[0] in "BQ" else n[0]]] * len(c)
                w += [ph[k].get("weight", 1.)] * len(c)
        self.uv, self.cid, self.typ, self.w = np.array(uv, float), np.array(cid), np.array(typ), np.array(w)
        pt = [(j, self.names.index(n.split(".")[0]), n.split(".")[1], v) for j, k in enumerate(self.cams) for n, v in ph[k]["pts"].items()]
        self.pt, self.pj, self.pi = pt, np.array([p[0] for p in pt]), np.array([p[1] for p in pt])
        self.ps, self.pv = np.array([{"R": -1, "L": 1, "C": 0}[p[2]] for p in pt]), np.array([p[3] for p in pt], float)
        self.pw = np.array([ph[self.cams[j]].get("weight", 1.) for j in self.pj])
        self.size = np.array([ph[k]["size"] for k in self.cams], float)
        self.unit = self.size[:, 0] / 1024                      # 読み取りの粗さは画像の大きさに比例するとみなす
        self.kind = np.array([KINDS.index(ph[k]["kind"]) for k in self.cams])
        self.pkind = np.array([{"O": 0, "R": 1}.get(n[0], 2) if n != "HL" else 2 for n in self.names])        # 窓の点は、その形式の曲面の上にある
        self.D = {k: np.array(v, float) for k, v in P["drawing"].items()}

    # ---- 未知数 ----
    def start(self):
        x = np.zeros(self.n)
        x[:self.nS] = [START[k][i] for k, i in COEF]
        for i, k in enumerate(KINDS):
            x[self.iA + i * hull.NC:self.iA + (i + 1) * hull.NC] = START_CAB[k]
        x[self.iB:self.iB + len(BK)] = np.interp(BK, [0, 1, 3.5, 7.6], [1.62, 1.72, 2.0, 2.08])
        x[self.iB + len(BK):self.iG] = np.interp(BK, [0, 1, 3.5, 7.6], [1.5, 1.58, 1.85, 1.9])
        x[self.iG:self.iH] = 1.1
        x[self.iH] = .36
        x[self.iP:] = np.array([POINTS[n] for n in self.names]).ravel()
        return x

    def hulls(self, x):
        c = {k: np.zeros(len(KN[k]) if k in KN else 1) for k in [*KN, *hull.FOLD]}
        for v, (k, i) in zip(x[:self.nS], COEF):
            c[k][i] = v
        hs = [Hull(c, x[self.iA + i * hull.NC:self.iA + (i + 1) * hull.NC], k) for i, k in enumerate(KINDS)]
        hs[0].glaze(dict(zip(self.names, self.points(x))))
        return hs

    def cam(self, x):
        return x[self.iC:self.iP].reshape(-1, NC)

    def points(self, x):
        return x[self.iP:].reshape(-1, 3)

    def lines(self, x):
        bc, n = ("natural", (1, 0.)), len(BK)
        return CubicSpline(BK, x[self.iB:self.iB + n], bc_type=bc), CubicSpline(BK, x[self.iB + n:self.iG], bc_type=bc), CubicSpline(GK, x[self.iG:self.iH], bc_type=bc)

    # ---- 視線 ----
    def rays(self, x, uv, cid):
        c = self.cam(x)
        R = Rotation.from_rotvec(c[:, 1:4]).as_matrix()
        p = (uv - self.size[cid] / 2 - c[cid, 8:10] * self.size[cid, :1]) / np.exp(c[cid, 0])[:, None]
        p = p * (1 + c[cid, 7] * (p * p).sum(1))[:, None]
        q = np.einsum("ij,ijk->ik", np.c_[p, np.ones(len(uv))], R[cid])
        return c[cid, 4:7] * [-1, 1, 1], q * [-1, 1, 1], np.exp(c[cid, 0])

    def project(self, x, X, cid):
        c = self.cam(x)
        R = Rotation.from_rotvec(c[:, 1:4]).as_matrix()
        q = np.einsum("ij,ikj->ik", X * [-1, 1, 1] - c[cid, 4:7], R[cid])
        p = q[:, :2] / q[:, 2:]
        r2 = (p * p).sum(1)[:, None]
        k = c[cid, 7][:, None]
        return np.exp(c[cid, 0])[:, None] * p * (1 - k * r2 + 3 * (k * r2) ** 2) + self.size[cid] / 2 + c[cid, 8:10] * self.size[cid, :1]

    def F(self, hs, X, kind):
        """それぞれの行の形式の曲面までの距離"""
        out = np.empty(X.shape[:-1])
        for i, h in enumerate(hs):
            m = kind == i
            if m.any():
                out[m] = h.inside(X[m][..., 0], X[m][..., 1], X[m][..., 2])
        return out

    def march(self, x, n=160):
        """視線ごとに、曲面にいちばん近い点（輪郭）か、最初に当たる点までの距離"""
        hs, kd = self.hulls(x), self.kind[self.cid]
        o, r, _ = self.rays(x, self.uv, self.cid)
        q = np.where(abs(r) < 1e-9, 1e-9, r)
        a, b = (np.array([-.3, -1.9, .2]) - o) / q, (np.array([14, 1.9, 4.5]) - o) / q
        t0, t1 = np.maximum(np.minimum(a, b).max(1), .3), np.maximum(a, b).min(1)
        t1 = np.maximum(t1, t0 + .05)
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, n)[None]
        V = self.F(hs, o[:, None] + r[:, None] * T[..., None], kd)
        i, S = np.arange(len(o)), self.typ == 0
        w, t = (t1 - t0) / (n - 1), T[i, V.argmax(1)]
        for _ in range(4):
            TT = t[:, None] + w[:, None] * np.linspace(-1, 1, 11)[None]
            t = np.where(S, TT[i, self.F(hs, o[:, None] + r[:, None] * TT[..., None], kd).argmax(1)], t)
            w = w / 5
        pos = V > 0
        j = pos.argmax(1)
        ok = pos.any(1) & (j > 0)
        lo, hi = T[i, np.maximum(j - 1, 0)], T[i, j]
        for _ in range(22):
            m = .5 * (lo + hi)
            s = self.F(hs, o + r * m[:, None], kd) > 0
            lo, hi = np.where(s, lo, m), np.where(s, m, hi)
        return np.where(S, t, np.where(ok, hi, t)), S | ok

    # ---- 誤差 ----
    def residual(self, x, st):
        """[写真の線, 点, 条件]。線と点は画素（幅 1024 の画像に換算）、条件は許容値で割った値"""
        hs, (t, ok), kd = self.hulls(x), st, self.kind[self.cid]
        o, r, f = self.rays(x, self.uv, self.cid)
        X = o + r * t[:, None]
        e = self.F(hs, X, kd)
        L = np.linalg.norm(r, axis=1)
        eps = (3e-4 / L)[:, None]
        g = (self.F(hs, X + r * eps, kd) - self.F(hs, X - r * eps, kd)) / (2 * eps[:, 0])
        g = np.where(abs(g) < .03 * L, .03 * L * np.sign(g + 1e-12), g)
        t2 = t - e / g
        X, ppm = o + r * t2[:, None], f / t2
        out = e * f / t
        for q, fn in zip((1, 2, 4), self.lines(x)):
            m = self.typ == q
            d = np.clip(X[m, 0], 0, fn.x[-1])
            out[m] = (X[m, 2] - fn(d)) / np.hypot(1, fn(d, 1)) * ppm[m]
        m = self.typ == 3
        out[m] = (X[m, 0] - x[self.iH]) * ppm[m] * .6
        m = self.typ >= 5                                                    # レールとの最短距離
        y0, v = np.where(self.typ[m] == 5, -RAIL, RAIL), r[m]
        out[m] = (v[:, 2] * (y0 - o[m, 1]) - v[:, 1] * (0 - o[m, 2])) / np.hypot(v[:, 1], v[:, 2]) * f[m] / np.maximum(-o[m, 2] / np.minimum(v[:, 2], -1e-3), 1)
        ok = ok | m
        out = np.where(ok, out, 0) * self.w / self.unit[self.cid]
        Q = self.points(x)[self.pi].copy()
        Q[:, 1] *= self.ps
        p = (self.project(x, Q, self.pj) - self.pv) * (self.pw / self.unit[self.pj])[:, None]
        return np.r_[out, p.ravel(), self.prior(x, hs)]

    def prior(self, x, hs):
        """公表寸法・形式図の輪郭と、滑らかさの条件"""
        c, e, h = hs[0].c, [], hs[0]
        Q, ix = self.points(x), {n: i for i, n in enumerate(self.names)}
        tol = np.array([OFFSKIN.get(n, CREASE.get(n, .006)) for n in self.names])
        for i in range(2):
            m = np.isin(self.pkind, (i, 2))
            e.append(self.F(hs, Q[m], np.full(m.sum(), i)) / tol[m] * np.where(self.pkind[m] == 2, .7, 1))
        e.append([Q[ix[n], 1] / .001 for n in ("OCT", "OCB", "RCb", "RCt")])
        for o, n in (hs[0].g["front"], hs[0].g["side"]):                      # 平らなガラスの枠の角は、4 つずつ 1 つの平面に載る
            e.append([(Q[ix[k]] - o) @ n / .003 for k in (("OCB", "OFB", "OFT", "OCT") if n is hs[0].g["front"][1] else ("OFB", "OSB", "OST", "OFT"))])
        e.append([(Q[ix[n], k] - POINTS[n][k]) / s for n in ("CDtf", "CDtr", "CDbf", "CDbr") for k, s in ((0, .012), (2, .08))])          # 乗務員扉（形式図）
        for a, b in (("CDtf", "CDbf"), ("CDtr", "CDbr")):
            e.append([(Q[ix[a], 0] - Q[ix[b], 0]) / .008])
        # 公表の寸法: 全幅 3.38 m、屋根の高さ 4.00 m
        e.append((c["W"][-2:] - 1.69) / .0025)
        e.append([(c["zw"][-1] + c["Hu"][-1] - 4.0) / .004, (c["zw"][-1] - 1.35) / .1, (c["zf"][0] - 1.05) / .05, (c["kf"][0] - .32) / .03])
        q = h.params(np.arange(1.5, 7.6, .25))
        e.append(np.maximum(q["W"] - 1.692, 0) / .001)
        S = np.array(SECTION)
        e.append(h.inside(np.full(len(S), hull.END), S[:, 0], S[:, 1]) / .02)
        # 形式図の輪郭（弱い条件。窓の高さなどは実車と 10 cm ほど違う）
        D = self.D
        for v, o in ((D["top"][D["top"][:, 0] < 2.5], None), (D["nose"], None), (D["glass"], 0), (D["top"][D["top"][:, 0] > 3], 0)):
            e.append((hs[o or 0].inside(np.maximum(v[:, 0], 1e-4), 0 * v[:, 0], v[:, 1])) / (.05 if o is None else .08))
        v = D["plan"]
        w, w2 = h.params(v[:, 0])["W"], h.params(v[:, 0] + .01)["W"]
        e.append((w - v[:, 1]) / np.hypot(1, (w2 - w) / .01) / .05)
        e.append([(x[self.iH] - .36) / .02])
        # 先端から後ろへ、上下左右に太くなる一方で、鼻先は凸
        d = np.array([.004, .015, .03, .05, .08, .12, .18, .25, .35, .45, .6, .75, .95, 1.2, 1.5, 1.9, 2.3, 2.8])
        q = h.params(d)
        for v in (q["Hu"], q["Hl"], q["W"]):
            m = np.log(np.maximum(np.diff(np.r_[0, v]) / np.diff(np.r_[0, d]), .01))
            e.append(np.maximum(np.diff(m), 0) / .03)
        q = h.params(np.arange(2.2, 7.6, .3))
        e += [np.maximum(-np.diff(q["zw"] + q["Hu"]), 0) / .002, np.maximum(.01 - c["cr"], 0) / .01]
        e.append([(c["zw"][0] - 1.79) / .03])
        lam = dict(W=.012, zw=.03, Hu=.03, Hl=.04, fy=.08, fz=.08, cr=.03, ln=.015, gy=.15, gz=.15)
        for k in KN:
            u = np.sqrt(KN[k])
            e.append(np.diff(np.diff(c[k]) / np.diff(u) * (u[-1] - u[0]) / len(u)) / lam[k] * .5)
        for k, sg in dict(gy=.3, gz=.25, Hl=.12, fy=.35, fz=.35, cr=.06, ln=.05, zw=.15).items():
            e.append((c[k] - np.array(START[k])) / sg)
        for k in ("fy", "fz", "gy", "gz"):
            e.append(np.maximum(.10 - c[k], 0) / .01)
        for i, k in enumerate(KINDS):
            a = x[self.iA + i * hull.NC:self.iA + (i + 1) * hull.NC]
            e += [(a - START_CAB[k]) / SD_CAB[k], np.maximum(.006 - a[8:11], 0) / .002]
            z = a[len(CAB):len(CAB) + len(ZR)]
            e.append(np.diff(np.diff(z) / np.diff(ZR)) / .04)
        for a, b in ((self.iB, self.iB + len(BK)), (self.iB + len(BK), self.iG), (self.iG, self.iH)):
            k = GK if a == self.iG else BK
            e.append(np.diff(np.diff(x[a:b]) / np.diff(k)) / .12)
        t = x[self.iB:self.iB + len(BK)] - x[self.iB + len(BK):self.iG]
        e.append(np.diff(t) / .02)                                      # 帯の幅はなだらかに変わる
        k = self.cam(x)
        e += [k[:, 7] / .05, k[:, 8:10] / .012]
        e.append([(k[j, 6] - z) / w for j, q in enumerate(self.cams) for z, w in [self.P["photos"][q]["height"]]])                     # 撮影者の目の高さ
        return np.concatenate([np.ravel(v) for v in e])

    def soft(self, r):
        """条件の行（外れ値の重みをつけない）"""
        m = np.ones(len(r), bool)
        m[:len(self.uv) + 2 * len(self.pt)] = False
        return m

    def pose(self, x):
        """点の位置を仮定して、写真ごとのカメラの出発点を総当たりで求める"""
        Q = self.points(x)[self.pi].copy()
        Q[:, 1] *= self.ps
        for j, k in enumerate(self.cams):
            m, best = self.pj == j, None
            X, v, S = Q[m] * [-1, 1, 1], self.pv[m], self.size[j]

            def fn(p):
                q = (X - p[4:7]) @ Rotation.from_rotvec(p[1:4]).as_matrix().T
                return np.r_[((q[:, :2] / np.maximum(q[:, 2:], .2)) * np.exp(p[0]) + S / 2 - v).ravel() / self.unit[j], (p[0] - np.log(1.5 * S[0])) / .25, (p[6] - self.P["photos"][k]["height"][0]) / self.P["photos"][k]["height"][1]]
            sides = self.ps[m]
            side = -1 if (sides < 0).sum() > (sides > 0).sum() else 1
            for az in (5, 30, 55, 80):
                for D in (6, 12, 30, 80):
                    c, a = X.mean(0), np.radians(az)
                    C = c + D * np.array([np.cos(a), side * np.sin(a), 0]) * [1, 1, 1]
                    C[2] = self.P["photos"][k]["height"][0]
                    fw = (c - C) / np.linalg.norm(c - C)
                    rt = np.cross(fw, [0, 0, 1.])
                    rt /= np.linalg.norm(rt)
                    R = np.array([rt, np.cross(fw, rt), fw])
                    p0 = np.r_[np.log(1.5 * S[0]), Rotation.from_matrix(R).as_rotvec(), C]
                    try:
                        s = least_squares(fn, p0, loss="soft_l1", f_scale=5, max_nfev=60)
                    except ValueError:
                        continue
                    if best is None or s.cost < best.cost:
                        best = s
            x[self.iC + NC * j:self.iC + NC * j + 7] = best.x
            e = fn(best.x)[:-2]
            print(f"  {k}: {np.sqrt(np.mean(e ** 2)):6.1f} 画素  f/W {np.exp(best.x[0]) / S[0]:.2f}  位置 {np.round(best.x[4:7], 1)}", flush=True)
        return x

    def jacobian(self, x, st, r, free, hs):
        global _JOB
        _JOB = (self, x, st, r, hs)
        if len(free) < 60:
            return np.stack([_column(j) for j in free], 1)
        with mp.Pool(min(4, os.cpu_count() or 1), _share, (_JOB,)) as pool:
            return np.stack(pool.map(_column, free, 8), 1)

    def solve(self, x, it=25, mu=1e-3, scale=2., tol=1e-3, free=None, log=True):
        hs = np.full(self.n, 1e-4)
        for i in range(self.iC, self.iP, NC):
            hs[i + 1:i + 4], hs[i + 4:i + 7], hs[i + 7:i + NC] = 1e-5, 1e-3, 1e-3
        free = np.arange(self.n) if free is None else free
        cost = lambda r, s: np.sum(np.where(s, r * r, 2 * scale ** 2 * (np.sqrt(1 + (r / scale) ** 2) - 1)))
        st = self.march(x)
        r = self.residual(x, st)
        s = self.soft(r)
        c0 = cost(r, s)
        for q in range(it):
            J = self.jacobian(x, st, r, free, hs)
            w = np.where(s, 1., (1 + (r / scale) ** 2) ** -.25)
            A, g = (J * w[:, None]).T @ (J * w[:, None]), (J * w[:, None]).T @ (r * w)
            D, good = np.diag(A) + 1e-9, False
            for _ in range(9):
                y = x.copy()
                y[free] -= np.linalg.solve(A + np.diag(D * mu), g)
                try:
                    sy = self.march(y)
                    ry = self.residual(y, sy)
                    cy = cost(ry, s)
                except (ValueError, FloatingPointError):
                    cy = np.inf
                if np.isfinite(cy) and cy < c0:
                    good = True
                    break
                mu = max(mu, 1e-7) * 8
            if not good:
                break
            gain, x, st, r, c0, mu = (c0 - cy) / c0, y, sy, ry, cy, mu * .15
            if log:
                print(f"  {q}: {c0:.1f}  mu {mu:.1g}", flush=True)
            if gain < tol:
                break
        return x

    def report(self, x):
        r = self.residual(x, self.march(x))
        rms = lambda v: float(np.sqrt(np.mean(v ** 2))) if len(v) else float("nan")
        n, c = len(self.uv), self.cam(x)
        p = r[n:n + 2 * len(self.pt)].reshape(-1, 2)
        print("  写真   輪郭  帯   裾  継ぎ目 レール 点   [画素（幅 1024 換算）、二乗平均]   焦点距離/幅  カメラ (d, y, z) [m]   倍率 [画素/m]")
        for j, k in enumerate(self.cams):
            w = self.P["photos"][k].get("weight", 1.)
            v = [rms(r[:n][(self.cid == j) & np.isin(self.typ, t)]) / w for t in ((0,), (1, 2), (4,), (3,), (5, 6))] + [rms(p[self.pj == j]) / w]
            ppm = np.exp(c[j, 0]) / np.linalg.norm(c[j, 4:7] - [-3, 0, 2]) / self.unit[j]
            print(f"  {k:4s}" + "".join(f"{a:7.2f}" for a in v) + f"{np.exp(c[j, 0]) / self.size[j, 0]:12.2f}   ({-c[j, 4]:6.1f},{c[j, 5]:6.1f},{c[j, 6]:5.1f}){ppm:10.0f}")
        return r


def _share(job):
    """子のプロセスに計算の中身を渡す（Windows では親の変数が引き継がれない）"""
    global _JOB
    _JOB = job


def _column(j):
    p, x, st, r, hs = _JOB
    y = x.copy()
    y[j] += hs[j]
    return (p.residual(y, st) - r) / hs[j]


def write(p, x):
    hs, r = p.hulls(x), lambda a: [round(float(v), 4) for v in np.ravel(a)]
    n = len(BK)
    json.dump(dict(_comment="photo.py が写真と形式図の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in hs[0].c.items()}, cab_o=r(hs[0].cab), cab_n=r(hs[1].cab),
                   band_top_d=r(BK), band_top=r(x[p.iB:p.iB + n]), band_bottom_d=r(BK), band_bottom=r(x[p.iB + n:p.iG]), hem_d=r(GK), hem=r(x[p.iG:p.iH]),
                   seam=round(float(x[p.iH]), 4), points={n: r(q) for n, q in zip(p.names, p.points(x))}),
              open(os.path.join(HERE, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p.P["solution"] = [float("%.9g" % v) for v in x]
    json.dump(p.P, open(FILE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def main():
    P = json.load(open(FILE, encoding="utf-8"))
    p = Problem(P)
    if "--start" in sys.argv:
        x = p.pose(p.start())
        x = p.solve(x, it=12, free=np.r_[np.arange(p.iC, p.n)], tol=.02)           # まずカメラと点だけ
        x = p.solve(x, it=12, tol=.01)
        write(p, x)
        p.report(x)
        return
    x = np.array(P["solution"])
    if "--holdout" in sys.argv:
        print("外した写真  輪郭  帯  裾  継ぎ目  レール  点 [画素]（その写真を使わずに解いた曲面に、その写真のカメラだけを合わせたときのずれ）")
        for k in [k for k in p.cams if k in sys.argv] or p.cams:
            q = Problem(P, (k,))
            j = p.cams.index(k)
            y = np.delete(x, np.s_[p.iC + NC * j:p.iC + NC * j + NC])
            y = q.solve(y, it=6, mu=1e-4, log=False)
            z = np.insert(y, p.iC + NC * j, x[p.iC + NC * j:p.iC + NC * j + NC])
            z = p.solve(z, it=12, free=np.arange(p.iC + NC * j, p.iC + NC * j + NC), log=False)
            r, n = p.residual(z, p.march(z)), len(p.uv)
            rms = lambda v: float(np.sqrt(np.mean(v ** 2))) if len(v) else float("nan")
            print(f"  {k:4s}" + "".join(f"{rms(r[:n][(p.cid == j) & np.isin(p.typ, t)]):7.2f}" for t in ((0,), (1, 2), (4,), (3,), (5, 6))) + f"{rms(r[n:n + 2 * len(p.pt)].reshape(-1, 2)[p.pj == j]):7.2f}", flush=True)
        return
    if "--solve" in sys.argv:
        x = p.solve(x)
        write(p, x)
    p.report(x)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main()
