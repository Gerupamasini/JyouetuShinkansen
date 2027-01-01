"""E1 系の先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e1/photo.py             今の解で、写真ごとの誤差を表示する
  python3 blender/e1/photo.py --solve     解き直して photos.json と shape.json を書き直す（約 2 分）
  python3 blender/e1/photo.py --holdout   一つ抜き検証。写真を 1 枚ずつ外して解き直し、外した写真とのずれを表示する

photos.json の点と線（写真から読み取った画素）に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数、帯の上端・下端の高さ、連結器カバーの継ぎ目
  - 写真ごとのカメラ（焦点距離、向き、位置、樽形の歪み、画像の中心）と、灯火・前面窓・扉・客室窓の角の位置

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類（名前の頭文字）: S = 輪郭（視線が曲面に接する）、BU / BL = 帯の上端 / 下端、H = 連結器カバーの継ぎ目
点の名前の末尾: .R = 右側（y < 0）、.L = 左側、.C = 中心線の上
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
from scipy.interpolate import CubicSpline
from scipy.spatial.transform import Rotation

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import hull                              # noqa: E402
from hull import KN, Hull                # noqa: E402

FILE = os.path.join(HERE, "photos.json")
BK = np.array([0, .15, .5, 1.0, 1.7, 2.5, 3.3, 4.1, 4.8, 5.4, 6.0, 6.8, 8.0, 10.5])        # 帯の高さの節
HK = np.radians([0, 12, 24, 34, 42, 50, 58, 68, 80, 95, 110, 130])                            # 継ぎ目の節（断面のまわりの角度。0 = 真上）
HC = 1.0                                                                                  # その角度を測る中心の高さ
NG = {k: (a[2], b[2]) for k, (a, b) in hull.RELIEF.items()}
FIX = {("W", 0), ("Hu", 0), ("Hl", 0)}
COEF = [(k, i) for k in [*KN, *NG] for i in range(NG[k][0] * NG[k][1] if k in NG else len(KN[k])) if (k, i) not in FIX]
_JOB = None
NC = 10                                                                                   # カメラの未知数: 焦点距離の対数、回転 3、位置 3、歪み、画像の中心のずれ 2（幅との比）
SIDE = (("W1tf", 2, 3.674), ("W1tr", 2, 3.706), ("W1bf", 2, 3.107), ("W1br", 2, 3.116), ("PDtf", 2, 3.209), ("PDtr", 2, 3.194), ("PDtf", 0, 8.444), ("PDtr", 0, 9.483), ("W1tf", 0, 11.425))
ROOF_FALL = ((.3, .001), (.6, .006), (.9, .016), (1.2, .030))                             # 屋根の (|y|, 中央からの下がり) の下限
OFFSKIN = {"AX1", "AX2", "WB2"}                                                           # 曲面の上にない点（軸箱の中心、車輪の下端）


class Problem:
    def __init__(self, P, drop=()):
        self.P, self.cams = P, [k for k in P["photos"] if k not in drop]
        self.names = P["names"]
        self.nS, self.nB = len(COEF), len(BK)
        self.iB = self.nS
        self.iH = self.iB + 2 * self.nB
        self.iC = self.iH + len(HK)
        self.iP = self.iC + NC * len(self.cams)
        self.n = self.iP + 3 * len(self.names)
        self.uv, self.cid, self.typ, self.w, self.tag = [], [], [], [], []
        for j, k in enumerate(self.cams):
            for n, c in P["photos"][k]["curves"].items():
                self.uv += c
                self.cid += [j] * len(c)
                self.typ += [{"S": 0, "BU": 1, "BL": 2, "H": 3}[n[:2] if n[0] == "B" else n[0]]] * len(c)
                self.w += [P["photos"][k].get("weight", 1.) * (24 / max(24, len(c))) ** .5] * len(c)
        self.uv, self.cid, self.typ, self.w = np.array(self.uv, float), np.array(self.cid), np.array(self.typ), np.array(self.w)
        self.pt = [(j, self.names.index(n.split(".")[0]), n.split(".")[1], v) for j, k in enumerate(self.cams) for n, v in P["photos"][k]["pts"].items()]
        self.pj, self.pi = np.array([p[0] for p in self.pt]), np.array([p[1] for p in self.pt])
        self.ps, self.pv = [p[2] for p in self.pt], np.array([p[3] for p in self.pt], float)
        self.pw = np.array([P["photos"][self.cams[j]].get("weight", 1.) for j in self.pj])
        self.size = np.array([P["photos"][k]["size"] for k in self.cams], float)
        self.unit = self.size[:, 0] / 1024                                   # 読み取りの粗さは画像の大きさに比例するとみなす
        self.relief = 1.0                                                    # 起伏の条件の強さ（大きいほど起伏を使わない）

    # ---- 未知数 ----
    def hull(self, x):
        c = {k: np.zeros(len(KN[k])) for k in KN}
        c.update({k: np.zeros(a * b) for k, (a, b) in NG.items()})
        for v, (k, i) in zip(x[:self.nS], COEF):
            c[k][i] = v
        return Hull(c)

    def cam(self, x):
        return x[self.iC:self.iP].reshape(-1, NC)

    def points(self, x):
        return x[self.iP:].reshape(-1, 3)

    def lines(self, x):
        bc = ("natural", (1, 0.))
        a = [CubicSpline(BK, x[self.iB + i * self.nB:self.iB + (i + 1) * self.nB], bc_type=bc) for i in (0, 1)]
        return (*a, CubicSpline(HK, x[self.iH:self.iC], bc_type=((1, 0.), "natural")))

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

    def march(self, x, n=200):
        """視線ごとに、曲面にいちばん近い点（輪郭）か、最初に当たる点までの距離"""
        h = self.hull(x)
        o, r, _ = self.rays(x, self.uv, self.cid)
        q = np.where(abs(r) < 1e-9, 1e-9, r)
        a, b = (np.array([-.3, -1.9, .2]) - o) / q, (np.array([24, 1.9, 4.7]) - o) / q
        t0, t1 = np.maximum(np.minimum(a, b).max(1), .3), np.maximum(a, b).min(1)
        t1 = np.maximum(t1, t0 + .05)
        T = t0[:, None] + (t1 - t0)[:, None] * np.linspace(0, 1, n)[None]
        V = F(h, o[:, None] + r[:, None] * T[..., None])
        i, S = np.arange(len(o)), self.typ == 0
        w, t = (t1 - t0) / (n - 1), T[i, V.argmax(1)]
        for _ in range(4):
            TT = t[:, None] + w[:, None] * np.linspace(-1, 1, 11)[None]
            t = np.where(S, TT[i, F(h, o[:, None] + r[:, None] * TT[..., None]).argmax(1)], t)
            w = w / 5
        pos = V > 0
        j = pos.argmax(1)
        ok = pos.any(1) & (j > 0)
        lo, hi = T[i, np.maximum(j - 1, 0)], T[i, j]
        for _ in range(26):
            m = .5 * (lo + hi)
            s = F(h, o + r * m[:, None]) > 0
            lo, hi = np.where(s, lo, m), np.where(s, m, hi)
        return np.where(S, t, np.where(ok, hi, t)), S | ok

    # ---- 誤差 ----
    def residual(self, x, st):
        """[写真の線, 点, 条件]。線と点は画素（幅 1024 の画像に換算）、条件は許容値で割った値"""
        h, (t, ok) = self.hull(x), st
        o, r, f = self.rays(x, self.uv, self.cid)
        S = self.typ == 0
        X = o + r * t[:, None]
        e = F(h, X)
        L = np.linalg.norm(r, axis=1)
        eps = (2e-4 / L)[:, None]
        g = (F(h, X + r * eps) - F(h, X - r * eps)) / (2 * eps[:, 0])
        g = np.where(abs(g) < .03 * L, .03 * L * np.sign(g + 1e-12), g)
        t2 = t - e / g
        X, ppm = o + r * t2[:, None], f / t2
        bu, bl, hs = self.lines(x)
        out = e * f / t
        for q, fn in ((1, bu), (2, bl)):
            m = self.typ == q
            d = np.clip(X[m, 0], 0, 10.5)
            out[m] = (X[m, 2] - fn(d)) / np.hypot(1, fn(d, 1)) * ppm[m]
        m = self.typ == 3
        a = np.arctan2(abs(X[m, 1]), X[m, 2] - HC)
        out[m] = (X[m, 0] - hs(np.clip(a, 0, HK[-1]))) * ppm[m] * .6
        out = np.where(ok, out, 0) * self.w / self.unit[self.cid]
        Q = self.points(x)[self.pi].copy()
        s = np.array([{"R": -1, "L": 1, "C": 0}[c] for c in self.ps])
        Q[:, 1] *= s
        p = (self.project(x, Q, self.pj) - self.pv) * (self.pw / self.unit[self.pj])[:, None]
        return np.r_[out, p.ravel(), self.prior(x, h)]

    def prior(self, x, h):
        """公表寸法と、滑らかさの条件"""
        c, e = h.c, []
        Q, ix = self.points(x), {n: i for i, n in enumerate(self.names)}
        skin = np.array([0. if n in OFFSKIN else 150. for n in self.names])
        e.append(F(h, Q) * skin)
        e.append([Q[ix["FTc"], 1] / .001, Q[ix["FBc"], 1] / .001])
        # 台車: 軸距 2.50 m、車輪径 0.91 m、前の軸は先端から 3.55 m（全長 26.05 - 台車中心間 17.5 - 後ろの張り出し 3.75 - 1.25）
        a, b, g = Q[ix["AX1"]], Q[ix["AX2"]], Q[ix["WB2"]]
        e.append([(b[0] - a[0] - 2.5) / .006, (a[0] - 3.55) / .015, (a[1] - 1.05) / .03, (b[1] - 1.05) / .03, (a[2] - .455) / .008, (b[2] - .455) / .008,
                  (g[0] - b[0]) / .02, (g[1] - .72) / .02, g[2] / .008])
        # 扉や窓の縦の辺は垂直
        for q in ("CD", "PD", "W1"):
            for s, t in (("tf", "bf"), ("tr", "br")):
                e.append([(Q[ix[q + s], 0] - Q[ix[q + t], 0]) / .01])
        # 全幅 3.38 m、全高 4.485 m
        e.append((c["W"][-3:] - 1.69) / .0025)
        e.append([(c["zw"][-1] - 1.4) / .1, (c["Hu"][-1] + c["zw"][-1] - 4.47) / .003, (c["ln"][-1] - .05) / .03, (c["cr"][-1] - .10) / .02, (h.top({k: v[-1] for k, v in h.params(np.array([10.5])).items()}, 0.) - 4.485) / .002])
        e.append(np.maximum(h.params(np.arange(1.5, 9, .25))["W"] - 1.690, 0) / .001)
        q = h.params(np.arange(2., 10.5, .25))                                   # 先頭部も公表の全高を超えず、後ろへ向かって高くなる一方
        z = h.top(q, 0.)
        e += [np.maximum(z - 4.487, 0) / .001, np.maximum(-np.diff(z), 0) / .002]
        # 屋根は中央がいちばん高い、ごく緩い凸面（正面の写真 T の屋根の線: |y| = 1.2 m で約 3 cm 下がる）
        d = np.arange(6.5, 10.75, .5)
        q = h.params(d)
        for y, low in ROOF_FALL:
            e.append(np.maximum(h.inside(d, np.full(len(d), y), h.top(q, 0.) - low, q), 0) / .002)
        e.append(np.maximum(.01 - c["ac"], 0) / .01)
        # 縮尺: 側面の窓と扉の位置は、各車の側面の写真と模型から決めた寸法表 (spec.py) と同じ
        e.append([(Q[ix[n], k] - v) / .004 for n, k, v in SIDE])
        e.append([(Q[ix["PD" + n], 2] - 1.33) / .02 for n in ("bf", "br")])       # 出入台の床。ホームの高さ 1.25 m に合わせてある
        d = np.array([.01, .03, .06, .1, .15, .2, .3, .4, .5, .6, .8, 1., 1.3, 1.6, 2., 2.5, 3., 4., 5., 6.])         # 先端から後ろへ、上下左右に太くなる一方で、上面は縁へ向かって下がる
        q = h.params(d)
        for k in ("W", "Hu", "Hl"):
            e.append(np.maximum(-np.diff(np.r_[0, q[k]]) + .02 * np.diff(np.r_[0, np.sqrt(d)]), 0) / .004)
        e.append(np.maximum(.01 - q["cr"], 0) / .01)
        e.append([(c["zw"][0] - .95) / .04, (c["zw"][1] - c["zw"][0] - .06) / .04])      # 先端の点の高さ（真横の写真 H でいちばん前へ出ているところ）
        # 鼻先は凸: 中心線の上面・下面と平面形の傾きは、後ろへ行くほど緩くなる
        d = np.array([.004, .015, .03, .05, .08, .12, .18, .25, .35, .45, .6, .75, .95, 1.2, 1.5, 1.9, 2.3])
        q = h.params(d)
        for v in (h.top(q, 0.) - q["zw"], q["Hu"], q["Hl"], q["W"]):
            m = np.log(np.maximum(np.diff(np.r_[0, v]) / np.diff(np.r_[0, d]), .01))
            e.append(np.maximum(np.diff(m), 0) / .03)
        for a, b in ((self.iB, self.iB + self.nB),):                              # 帯の幅は先端で約 0.17 m、後ろで 0.29 m
            t = x[a:b] - x[a + self.nB:b + self.nB]
            e += [np.diff(t) / .03, np.maximum(.15 - t, 0) / .004]
        lam = dict(W=.012, zw=.03, Hu=.03, Hl=.03, fy=.08, fz=.08, cr=.03, ln=.012, gy=.15, gz=.15, Zc=.035, ac=.08, pc=.1, kv=.05)
        for k in KN:
            u = np.sqrt(KN[k]) if k in hull.SQ else np.array(KN[k], float)
            e.append(np.diff(np.diff(c[k]) / np.diff(u) * (u[-1] - u[0]) / len(u)) / lam[k] * .5)
        for k, sg in dict(ac=.4, kv=.12, pc=.25, gy=.3, gz=.25, Hl=.15, fy=.35, fz=.35, cr=.08, ln=.05, zw=.15).items():
            e.append((c[k] - np.array(START[k])) / sg)
        for k in ("fy", "fz", "gy", "gz"):
            e.append(np.maximum(.10 - c[k], 0) / .01)
        for i in (0, 1):
            v = x[self.iB + i * self.nB:self.iB + (i + 1) * self.nB]
            e.append(np.diff(np.diff(v) / np.diff(BK)) / .12)
        e.append(np.diff(np.diff(x[self.iH:self.iC]) / np.diff(HK)) / 1.2)
        # 床と裾: 後ろの断面の下端は 0.20 m
        q = h.params(np.array([4., 6, 8, 10.5]))
        e.append((q["zw"] - q["Hl"] - .20) / .02)
        for k, (a, b) in NG.items():
            g = np.pad(c[k].reshape(a, b), ((2, 2), (0, 0)))
            m = self.relief
            e += [c[k] / .03 * m, np.diff(g, 2, axis=0).ravel() / .010 * m, np.diff(np.c_[g[:, 1], g], 2, axis=1).ravel() / .010 * m]
        k = self.cam(x)
        e.append(k[:, 7] / .05)
        e.append(k[:, 8:10] / np.array([[self.P["photos"][q].get("crop", .01)] for q in self.cams]))                    # 切り抜かれた写真は、中心が光軸からずれている
        e.append([(k[j, 6] - z) / w for j, q in enumerate(self.cams) for z, w in [self.P["photos"][q]["height"]]])       # 撮影者の目の高さ（地面かホームから約 1.5 m）
        e.append([(k[j, 0] - np.log(f * self.size[j, 0])) / w for j, q in enumerate(self.cams) for f, w in [self.P["photos"][q].get("lens", (1.5, 3.))]])      # 焦点距離 / 幅
        return np.concatenate([np.ravel(v) for v in e])

    def soft(self, r):
        """条件の行（外れ値の重みをつけない）"""
        m = np.ones(len(r), bool)
        m[:len(self.uv) + 2 * len(self.pt)] = False
        return m

    def jacobian(self, x, st, r, free, hs):
        global _JOB
        _JOB = (self, x, st, r, hs)
        if len(free) < 60:
            return np.stack([_column(j) for j in free], 1)
        with mp.Pool(min(4, os.cpu_count() or 1), _share, (_JOB,)) as pool:
            return np.stack(pool.map(_column, free, 8), 1)

    def solve(self, x, it=20, mu=1e-3, scale=2., tol=2e-3, free=None, log=True):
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
        print("  写真   輪郭  帯  継ぎ目  点   [画素（幅 1024 換算）、二乗平均]   焦点距離/幅  カメラ (d, y, z) [m]   倍率 [画素/m]")
        for j, k in enumerate(self.cams):
            w = self.P["photos"][k].get("weight", 1.)
            v = [rms((r[:n] / self.w * w)[(self.cid == j) & np.isin(self.typ, t)]) / w for t in ((0,), (1, 2), (3,))] + [rms(p[self.pj == j]) / w]
            ppm = np.exp(c[j, 0]) / np.linalg.norm(c[j, 4:7] - [-3, 0, 1.5]) / self.unit[j]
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


def F(h, p):
    return h.inside(p[..., 0], p[..., 1], p[..., 2])


START = dict(
    W=[0, .25, .50, .77, 1.03, 1.24, 1.43, 1.55, 1.62, 1.66, 1.68, 1.69, 1.69, 1.69],
    zw=[.85, .95, 1.05, 1.1, 1.15, 1.25, 1.35, 1.4],
    Hu=[0, .13, .26, .42, .62, .82, 1.10, 1.42, 1.78, 2.05, 2.30, 2.50, 2.62, 2.75, 2.85, 2.92, 2.98, 3.03, 3.07],
    Hl=[0, .11, .22, .34, .46, .58, .72, .84, .94, 1.2],
    fy=[3, 2.2, 1.7, 1.4, 1.2, 1.1, 1.0, .8, .6, .45], fz=[1.4, 1.2, 1.15, 1.15, 1.15, 1.15, 1.1, .8, .6, .45],
    cr=[0, .05, .09, .10, .10, .10, .10, .10, .10, .10], ln=[.03, .08, .08, .07, .06, .05, .05, .05, .05],
    gy=[2.0, 1.1, .8, .8, .6, .5, .4, .35, .32], gz=[.7, .5, .65, .9, .9, 1.0, 1.0, 1.0, 1.0],
    Zc=[2.35, 2.72, 3.08, 3.37, 3.62, 3.82, 3.97, 4.10, 4.21, 4.30, 4.38, 4.44, 4.485],
    ac=[.45, .45, .5, .6, .7, .7, .7, .7], pc=[2.2] * 4, kv=[.45] * 4)


def write(p, x):
    h, r = p.hull(x), lambda a: [round(float(v), 4) for v in a]
    Q = p.points(x)
    json.dump(dict(_comment="photo.py が写真の読み取り点から最小二乗で求めた値。座標は hull.py と同じ（d=先端からの距離, y=左, z=レール上面から, m）",
                   coef={k: r(v) for k, v in h.c.items()}, band_d=r(BK), band_top=r(x[p.iB:p.iB + p.nB]), band_bottom=r(x[p.iB + p.nB:p.iH]),
                   seam_angle=r(HK), seam_d=r(x[p.iH:p.iC]), seam_centre=HC, points={n: r(q) for n, q in zip(p.names, Q)}),
              open(os.path.join(HERE, "shape.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p.P["solution"] = [float("%.9g" % v) for v in x]
    json.dump(p.P, open(FILE, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


def main():
    P = json.load(open(FILE, encoding="utf-8"))
    p, x = Problem(P), np.array(P["solution"])
    if "--holdout" in sys.argv:
        print("外した写真  輪郭  帯  継ぎ目  点 [画素]（その写真を使わずに解いた曲面に、その写真のカメラだけを合わせたときのずれ）")
        for k in p.cams:
            q = Problem(P, (k,))
            j = p.cams.index(k)
            y = np.delete(x, np.s_[p.iC + NC * j:p.iC + NC * j + NC])
            y = q.solve(y, it=6, mu=1e-4, tol=1e-3, log=False)
            z = np.insert(y, p.iC + NC * j, x[p.iC + NC * j:p.iC + NC * j + NC])
            z = p.solve(z, it=12, free=np.arange(p.iC + NC * j, p.iC + NC * j + NC), log=False)
            r, n = p.residual(z, p.march(z)), len(p.uv)
            rms = lambda v: float(np.sqrt(np.mean(v ** 2))) if len(v) else float("nan")
            print(f"  {k:4s}" + "".join(f"{rms(r[:n][(p.cid == j) & np.isin(p.typ, t)]):7.2f}" for t in ((0,), (1, 2), (3,))) + f"{rms(r[n:n + 2 * len(p.pt)].reshape(-1, 2)[p.pj == j]):7.2f}", flush=True)
        return
    if "--solve" in sys.argv:
        x = p.solve(x)
        write(p, x)
    p.report(x)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    main()
