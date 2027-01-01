"""先頭形状の写真計測（numpy / scipy だけで動く。bpy は使わない）。

  python3 blender/e7/photo.py            photos.json の解で、写真ごとの誤差を表示する
  python3 blender/e7/photo.py --solve    もう一度解き直して photos.json と shape.json を書き直す（数分）
  python3 blender/e7/photo.py --holdout  計測に使わなかった写真 3 枚に、カメラだけを合わせて、線のずれを表示する

8 枚の写真（photos.json）で読み取った点と線に合うように、次の未知数を同時に最小二乗で決める。
  - hull.py の曲面の係数
  - 塗り分けの線、前面のガラスの外周、前頭カバーの継ぎ目（lines.py）。曲面のパラメータ (t, q) の線とする
  - 前照灯の角などの点と、客室窓の前後・上下の位置
  - 写真ごとのカメラ（向き、距離、焦点距離、樽形の歪み、画像中心のずれ）
決め手になる既知の長さは、全幅 3.38 m、全高 3.65 m、先頭車の長さ 26.0 m、窓の間隔 1.04 m（座席の間隔）。

座標: d = 先端からの距離（後ろが正）、y = 左、z = レール上面から [m]。カメラの x は -d。
線の種類:
  S / SD / SK = 車体、運転台のドーム、スカートの下端の輪郭（投影した曲面のいちばん外側の点を、縁の法線の向きに比べる）
  CH = 折れ線、U1〜H = lines.py の線
解いたあと、曲面を数 mm の範囲でなめらかにして (fair)、線とカメラだけをもう一度合わせる。写真の読み取り誤差（1〜2 画素 = 5〜10 mm）の
範囲で曲面が波打つと、つやのある塗装では反射が乱れて目立つため。
"""
import json
import multiprocessing as mp
import os
import sys

import numpy as np
from scipy.optimize import least_squares

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import lines                                       # noqa: E402
from hull import END, KN, NQ, QA, QB, Hull         # noqa: E402
from lines import K1, K2, WU                       # noqa: E402

FILE = os.environ.get("E7_PHOTOS", os.path.join(HERE, "photos.json"))
PH = json.load(open(FILE, encoding="utf-8"))
CAMS = list(PH["photos"])
NC = 10
HALF, TOP, PITCH = 1.69, 3.65, 1.04
TX = np.linspace(0, np.sqrt(END), 91)                 # 曲面の表の行（sqrt(d)）
TG = TX ** 2
PN = PH["names"]
LAY, _n = {}, 0
for _k, _m in [*((k, len(v)) for k, v in KN.items()), *lines.COUNT.items(), ("win", 3), ("pt", 2 * len(PN)), ("cam", NC * len(CAMS))]:
    LAY[_k] = slice(_n, _n + _m)
    _n += _m
NX = _n
NS = LAY["U1"].start                                  # ここまでが曲面
FIX = {LAY["Ht"].start, LAY["yb"].start}


def shape(x):
    return Hull({k: x[LAY[k]] for k in KN})


def pos(G, t, q):
    """表 G からの補間 → (d, y, z)"""
    x = np.sqrt(np.clip(t, 0, END)) / TX[1]
    i = np.minimum(x.astype(int), len(TX) - 2)
    a = (x - i)[..., None]
    f = np.clip(q, 0, 1) * NQ
    j = np.minimum(f.astype(int), NQ - 1)
    b = (f - j)[..., None]
    P = (G[i, j] * (1 - a) + G[i + 1, j] * a) * (1 - b) + (G[i, j + 1] * (1 - a) + G[i + 1, j + 1] * a) * b
    P[..., 0] += np.maximum(t - END, 0)
    return P


def curve(x, typ, s):
    """線の上の点の (t, q)。s は 0〜1"""
    return lines.curve({k: x[LAY[k]] for k in lines.COUNT}, typ, s)


def cam(x, k):
    i = LAY["cam"].start + NC * k
    return x[i:i + NC]


TARGET = np.array([-3.0, 0, 1.5])


def project(c, k, X):
    """点 (d, y, z) → 画素"""
    az, el, roll, ls, lD, u0, v0, px, py, k1 = c
    W, H = PH["photos"][CAMS[k]]["size"]
    D = np.exp(lD)
    f = np.exp(ls) * D
    e = np.array([np.cos(el) * np.cos(az), np.cos(el) * np.sin(az), np.sin(el)])        # 目標からカメラへの向き。前方 = +x
    fw = -e
    rt = np.cross(fw, [0, 0, 1.])
    rt /= np.linalg.norm(rt)
    up = np.cross(rt, fw)
    cr, sr = np.cos(roll), np.sin(roll)
    rt, up = cr * rt + sr * up, cr * up - sr * rt
    cx, cy = W / 2 + px * W, H / 2 + py * W
    a, b = np.arctan2(u0 - cx, f), np.arctan2(v0 - cy, f)
    P = np.asarray(X, float) * [-1, 1, 1] - (TARGET + D * e)
    q = np.stack([P @ rt, -(P @ up), P @ fw], -1)
    ca, sa, cb, sb = np.cos(a), np.sin(a), np.cos(b), np.sin(b)                          # 目標が (u0, v0) に写るように首を振る
    q = np.stack([q[..., 0], q[..., 1] * cb + q[..., 2] * sb, -q[..., 1] * sb + q[..., 2] * cb], -1)
    q = np.stack([q[..., 0] * ca + q[..., 2] * sa, q[..., 1], -q[..., 0] * sa + q[..., 2] * ca], -1)
    p = q[..., :2] / q[..., 2:]
    r2 = (p * p).sum(-1, keepdims=True) * (f / W) ** 2
    return f * p * (1 + k1 * r2) + [cx, cy]


CUR = []
for c in PH["curves"]:
    CUR.append(dict(k=CAMS.index(c["photo"]), typ=c["type"], side=c["side"], p=np.array(c["pts"], float), n=np.array(c["nrm"], float), w=c.get("weight", 1.)))
CUR = [c for c in CUR if c["typ"] != "SN"]
SS = np.linspace(0, 1, 241)
for c in CUR:                                         # 輪郭の法線は外向きにそろえる
    if c["typ"][0] == "S" and c["typ"] != "SK":
        r = np.array(PH["photos"][CAMS[c["k"]]]["ref"], float)
        c["n"] = c["n"] * np.sign(((c["p"] - r) * c["n"]).sum(1))[:, None]
WGT = dict(S=1., SD=.8, SK=1., CH=.4, U1=1., U1b=1., U2=1., L1=1., L2=1., GL=.8, H=1.)


def outer(uv, T, Q, m, p, nr):
    """網 uv の辺が、点 p を通る法線 nr と交わる所のうち、いちばん外側の (法線方向の位置, t, q)"""
    e = uv[None] - p[:, None, None]
    n = e[..., 0] * nr[:, None, None, 0] + e[..., 1] * nr[:, None, None, 1]
    s = -e[..., 0] * nr[:, None, None, 1] + e[..., 1] * nr[:, None, None, 0]
    best, bt, bq = np.full(len(p), -1e9), np.full(len(p), 3.), np.full(len(p), .3)
    X = np.sqrt(T)
    for a, b in (((slice(None), slice(None, -1)), (slice(None), slice(1, None))), ((slice(None), slice(None), slice(None, -1)), (slice(None), slice(None), slice(1, None)))):
        sa, sb, na, nb = s[a], s[b], n[a], n[b]
        ok = (sa * sb <= 0) & (m[a[1:]] & m[b[1:]])[None]
        f = np.clip(sa / np.where(np.abs(sa - sb) < 1e-12, 1e-12, sa - sb), 0, 1)
        v = np.where(ok, na + (nb - na) * f, -1e9).reshape(len(p), -1)
        j = v.argmax(1)
        i = np.arange(len(p))
        g = f.reshape(len(p), -1)[i, j]
        xa, xb, qa, qb = (np.broadcast_to(A[o[1:]], m[o[1:]].shape).ravel()[j] for A, o in ((X, a), (X, b), (Q, a), (Q, b)))
        w = v[i, j] > best
        best, bt, bq = np.where(w, v[i, j], best), np.where(w, (xa + (xb - xa) * g) ** 2, bt), np.where(w, qa + (qb - qa) * g, bq)
    return best, bt, bq


HF = .125                                             # 曲率の変化を測る間隔 [m]
TF, QF = np.arange(.25, END + .01, HF), np.arange(0, NQ + 1, 4)
TN = np.r_[.01, .03, .06, .1, .15, .2, TF]


def fair(x, stay=.003, it=6):
    """曲面の係数だけを動かして、前後の向きのうねりを取る。もとの曲面から離れる量（許容幅 stay [m]）と、面に垂直な
    3 階微分 [1/m²] の両方を小さくする。ドームの付け根と稜線は実際に急に曲がるので、ほとんど効かせない"""
    t, q = np.meshgrid(TF[1:-2] + HF / 2, QF / NQ, indexing="ij")
    s = .05 + .9 * np.exp(-np.maximum(t - .4, 0) / .45) + .10 * np.exp(-((q - QA) / .03) ** 2)
    s = np.where((q < QA - .005) & (t > 1.9) & (t < 9.6), 5., s)
    H0 = shape(x).surface(TN)
    G0 = H0[len(TN) - len(TF):]
    n = np.cross(np.gradient(G0, axis=1), np.gradient(G0, axis=0))
    n = (n / (np.linalg.norm(n, axis=2, keepdims=True) + 1e-12))[:, QF]

    def err(y):
        H = shape(y).surface(TN)
        G = H[len(TN) - len(TF):, QF]
        D = (G[3:] - 3 * G[2:-1] + 3 * G[1:-2] - G[:-3]) / HF ** 3
        return np.concatenate([((D * n[1:-2])[..., 1:].sum(2) / s).ravel(), ((H - H0)[:, QS] * hold).ravel(), .3 * (prior(y) - p0)])
    QS = np.r_[QF, round(QA * NQ), round(QB * NQ), NQ, NQ]                 # 面に沿ったずれも、線の足場になる稜線・折れ線・下端では動かさない
    hold = np.where(TN > 9.8, 4, .5)[:, None, None] / stay                # 客室の断面（全高・全幅が決まっている）は動かさない
    p0, js = prior(x), np.array([j for j in range(NS) if j not in FIX])
    x = x.copy()
    r = err(x)
    for _ in range(it):
        J = np.zeros((len(r), len(js)))
        for i, j in enumerate(js):
            y = x.copy()
            y[j] += 1e-4
            J[:, i] = (err(y) - r) / 1e-4
        x[js] -= np.linalg.solve(J.T @ J + 1e-6 * np.diag((J * J).sum(0) + 1e-9), J.T @ r)
        r, r0 = err(x), r
        if (r0 ** 2).sum() - (r ** 2).sum() < 1e-3 * (r ** 2).sum():
            break
    m = np.abs(((shape(x).surface(TF)[:, QF] - G0[:, QF]) * n).sum(2)) * 1000
    print(f"うねりを取る: 曲面の動き 中央値 {np.median(m):.1f} mm、95 % {np.percentile(m, 95):.1f} mm、最大 {m.max():.1f} mm")
    return x


def march(x):
    """線・輪郭ごとの足（曲面のパラメータ）を求める"""
    G, st = shape(x).surface(TG), []
    V = {}
    T, Q = np.repeat(TG[:, None], NQ + 1, 1), np.repeat(np.linspace(0, 1, NQ + 1)[None], len(TG), 0)
    far = 0
    for c in CUR:
        cm = cam(x, c["k"])
        if c["typ"] in ("S", "SD"):
            if c["k"] not in V:
                R = G.copy()
                Gb = np.concatenate([R, np.array([[12.5, 0, 0]]) + R[-1:] - [END, 0, 0], np.array([[25.5, 0, 0]]) + R[-1:] - [END, 0, 0]])
                Tb = np.concatenate([T, np.full((1, NQ + 1), 12.5), np.full((1, NQ + 1), 25.5)])
                Qb = np.concatenate([Q, Q[:2]])
                V[c["k"]] = [(sg, project(cm, c["k"], Gb * [1, sg, 1]), Gb) for sg in (1, -1)], Tb, Qb
            (sides, Tb, Qb) = V[c["k"]]
            out = []
            for sg, uv, Gb in sides:
                if c["typ"] == "SD":
                    m = (Tb > 4.0) & (Tb < 8.3) & (Qb < QA)
                else:
                    m = ~((Qb > QB + .6 * (1 - QB)) & (Gb[..., 1] < .36) & (Gb[..., 0] < 1.2))          # 連結器の切り欠き
                out.append((*outer(uv, Tb, Qb, m, c["p"], c["n"]), np.full(len(c["p"]), float(sg))))
            pick = out[0][0] >= out[1][0]
            t, q, sg = (np.where(pick, out[0][i], out[1][i]) for i in (1, 2, 3))
            # 近くを細かく探し直す
            for w in (1., .35, .12):
                a, b = np.meshgrid(np.linspace(-w, w, 7), np.linspace(-w, w, 7), indexing="ij")
                tt = np.maximum(np.sqrt(t)[:, None] + a.ravel()[None] * TX[1], 0) ** 2
                qq = np.clip(q[:, None] + b.ravel()[None] / NQ * 1.5, 0, QA if c["typ"] == "SD" else 1)
                X = pos(G, tt, qq) * np.stack([np.ones_like(sg), sg, np.ones_like(sg)], -1)[:, None]
                e = project(cm, c["k"], X.reshape(-1, 3)).reshape(len(t), -1, 2) - c["p"][:, None]
                n = (e * c["n"][:, None]).sum(2)
                s = np.abs(e[..., 0] * -c["n"][:, 1:2] + e[..., 1] * c["n"][:, :1])
                j = (n - .02 * np.maximum(s - 1, 0) ** 2).argmax(1)
                t, q = tt[np.arange(len(t)), j], qq[np.arange(len(t)), j]
            st.append((t, q, sg))
        else:
            best = None
            t, q = curve(x, c["typ"], SS)
            X = pos(G, t, q)
            for sg in ([1] if c["side"] == "L" else [-1] if c["side"] == "R" else [1, -1]):
                uv = project(cm, c["k"], X * [1, sg, 1])
                a, b = uv[:-1], uv[1:]
                e = c["p"][:, None] - a[None]
                L = ((b - a) ** 2).sum(1) + 1e-12
                f = np.clip((e * (b - a)[None]).sum(2) / L, 0, 1)
                r = np.linalg.norm(e - f[..., None] * (b - a)[None], axis=2)
                j = r.argmin(1)
                i = np.arange(len(j))
                s = SS[j] + f[i, j] * SS[1]
                v = (r[i, j], s, np.full(len(j), float(sg)))
                best = v if best is None else tuple(np.where(v[0] < best[0], a, b) for a, b in zip(v, best))
            st.append((best[1], best[2]))
    return st


def stack(x, st, G, ks=None, kinds=None):
    """輪郭・線の誤差 [画素 × 重み]。[(番号, 誤差)]"""
    out = []
    for k in range(len(CAMS)) if ks is None else ks:
        idx = [i for i, c in enumerate(CUR) if c["k"] == k and (kinds is None or c["typ"] in kinds)]
        if not idx:
            continue
        T, Q, SG = [], [], []
        for i in idx:
            if CUR[i]["typ"] in ("S", "SD"):
                t, q, sg = st[i]
            else:
                (t, q), sg = curve(x, CUR[i]["typ"], st[i][0]), st[i][1]
            T.append(t), Q.append(q), SG.append(sg)
        X = pos(G, np.concatenate(T), np.concatenate(Q))
        X[:, 1] *= np.concatenate(SG)
        uv, j = project(cam(x, k), k, X), 0
        w = PH["photos"][CAMS[k]].get("weight", 1.)
        for i in idx:
            c = CUR[i]
            e = ((uv[j:j + len(c["p"])] - c["p"]) * c["n"]).sum(1)
            j += len(c["p"])
            out.append((f"c{i}", e * w * c["w"] * WGT[c["typ"]]))
    return out


def points(x, G, ks=None):
    P = x[LAY["pt"]].reshape(-1, 2)
    X = pos(G, P[:, 0], P[:, 1])
    dw, qt, qb = x[LAY["win"]]
    out = []
    for k in range(len(CAMS)) if ks is None else ks:
        obs = PH["points"].get(CAMS[k], {})
        w = PH["photos"][CAMS[k]].get("weight", 1.) * .7
        if obs:
            Y = np.array([X[PN.index(n.split(".")[0])] * [1, {"L": 1, "R": -1, "C": 0}[n.split(".")[1]], 1] for n in obs])
            out.append((f"p{k}", ((project(cam(x, k), k, Y) - np.array(list(obs.values()), float)) * w).ravel()))
        for i, (side, top, bot) in enumerate(PH["windows"].get(CAMS[k], [])):
            n = np.arange(len(top))
            for nm, q, uv in (("t", qt, top), ("b", qb, bot)):
                Y = pos(G, dw + PITCH * n, np.full(len(n), q)) * [1, {"L": 1, "R": -1}[side], 1]
                out.append((f"w{k}{i}{nm}", ((project(cam(x, k), k, Y) - np.array(uv, float)) * w).ravel()))
    return out


def known(x, ks=None):
    """位置が分かっている、線路に平行な直線（ホームの縁 = 高さ 1.25 m・軌道中心から 1.76 m、レール）の誤差"""
    out = []
    for k in range(len(CAMS)) if ks is None else ks:
        for i, (y, z, uv) in enumerate(PH.get("known", {}).get(CAMS[k], [])):
            c, uv = cam(x, k), np.array(uv, float)
            d0 = 3 - np.exp(c[4]) * np.cos(c[1]) * np.cos(c[0])                        # カメラの位置
            d = d0 + np.geomspace(1.0, 60, 90)
            p = project(c, k, np.stack([d, np.full(90, y), np.full(90, z)], -1))
            j = np.clip(((p[None] - uv[:, None]) ** 2).sum(2).argmin(1), 1, 88)
            t = p[j + 1] - p[j - 1]
            e = ((uv - p[j]) * np.stack([-t[:, 1], t[:, 0]], -1)).sum(1) / np.linalg.norm(t, axis=1)
            out.append((f"k{k}{i}", e * .15))
    return out


LAM = dict(Ht=.05, yb=.04, zb=.04, ra=.03, ha=.03, a0=.15, a1=.15, rm=.05, am=.12, b1=.15, hA=.06, hM=.06, hN=.06, hB=.06, zc=.04, s0=.06, e1=.04, s1=.08, zD=.05, yD=.05, pD=.3, kv=.05)
CEN = {k: (np.array(v[0], float) if np.ndim(v[0]) else v[0], v[1]) for k, v in PH["centre"].items()}      # 写真から読んだ、おおよその値と許容幅


TW = np.array([4.5, 5.5, 6.5, 7.5, 8.5, 9.3, 9.8, 10.5])
STOP, SCE, SK1 = .003, .02, .35        # 屋根の高さ・車端の許容幅、歪みの許容幅の倍率
PW = 1.          # 中心値への引き寄せの強さ


def prior(x):
    e = []
    for k in KN:
        v, r = x[LAY[k]], np.sqrt(KN[k])
        s = np.diff(v) / np.diff(r)
        e.append(np.diff(s) * (r[-1] - r[0]) / len(r) / LAM[k])
        if k in CEN:
            e.append((v - CEN[k][0]) / CEN[k][1] * PW)
    g = lambda k: x[LAY[k]]
    G = shape(x).surface(TW)
    Y, Z = G[..., 1].max(1), G[:, :30, 2]             # 断面の最大の半幅、上面の高さ
    e.append(np.maximum(Z.max(1) - TOP - .002, 0) / .002)
    e.append(np.maximum(np.diff(Z[-3:]), 0) / .001)    # ドームより後ろの屋根は、中心から外へ下がるだけ
    e.append((Y[-3:] - HALF) / .002)
    e.append(np.maximum(Y[:-3] - HALF, 0) / .002)
    e.append(np.diff(g("yb")[-4:]) / .01)
    e.append([(g("zb")[-1] + g("Ht")[-1] - TOP) / STOP, (g("zc")[-1] - g("zc")[-2]) / .02, (g("zb")[-1] - 1.2) / .15])
    e.append(np.maximum(-np.diff(g("yb")), 0) / .004)
    d = np.array(KN["ra"])
    q = np.interp(np.sqrt(np.maximum(d - g("U1")[0], 0)) / np.sqrt(END - g("U1")[0]), WU, np.r_[QB, g("U1")[1:]])
    e.append((q - QA - .006) / (.006 + .12 * np.exp(-d / .5) + .03 * np.clip((d - 7.5) / 2, 0, 1)) * .5 * (d > .9))   # 稜線は青と銅色の境のすぐ上
    for k, kn in (("U1", WU), ("U2", WU)):
        v = g(k)[1:] if k == "U2" else np.r_[QB, g(k)[1:]]
        e.append(np.diff(v, 2)[1:] / .03)
    for k, kn in (("L1", K1), ("L2", K2)):
        s = np.diff(np.r_[g("U2")[1], g(k)] if k == "L1" else g(k)) / np.diff(np.sqrt(kn))
        e.append(np.diff(s) / .5 * np.where((kn[1:-1] > 7) | ((k == "L1") & (kn[1:-1] < 1.5)), .15, 1))
    e.append([(g("U2")[0] - .72) / .05, (g("U1")[0] - .42) / .08])
    e.append(np.diff(g("GL"), 2) / .06)
    v = g("H")
    e.append(np.r_[np.diff(v[:7], 2), np.diff(v[6:], 2)] / .04)
    P = dict(zip(PN, g("pt").reshape(-1, 2)))
    e.append([(P["CE"][0] - 26.0) / SCE])             # 先頭車の長さ 26.0 m（すきまの中心まで）
    for a, b in (("CFt", "CFb"), ("CRt", "CRb"), ("PRt", "PRb")):
        e.append([(P[a][0] - P[b][0]) / .006])
    return np.concatenate([np.asarray(v, float).ravel() for v in e])


def lens(x, k):
    c, ph = cam(x, k), PH["photos"][CAMS[k]]
    return np.array([c[2] / .03, (c[4] - ph["lnD"][0]) / ph["lnD"][1], c[7] / ph.get("pp", .02) / SK1, c[8] / ph.get("pp", .02) / SK1, c[9] / ph.get("k1", .008) / SK1])


SOFT = ("prior", "lens")


def residual(x, st):
    G = shape(x).surface(TG)
    return stack(x, st, G) + points(x, G) + known(x) + [("prior", prior(x))] + [(f"lens{k}", lens(x, k)) for k in range(len(CAMS))]


def part(x, j, st, G0):
    """未知数 j を動かしたときに変わる誤差だけ"""
    if j < NS:
        G = shape(x).surface(TG)
        return stack(x, st, G) + points(x, G) + [("prior", prior(x))]
    if j >= LAY["cam"].start:
        k = (j - LAY["cam"].start) // NC
        return stack(x, st, G0, [k]) + points(x, G0, [k]) + known(x, [k]) + [(f"lens{k}", lens(x, k))]
    if j >= LAY["win"].start:
        return points(x, G0) + [("prior", prior(x))]
    typ = next(k for k in ("U1", "U1b", "U2", "L1", "L2", "GL", "H") if LAY[k].start <= j < LAY[k].stop)
    return stack(x, st, G0, kinds=("U1", "U1b") if typ == "U1" else (typ,)) + [("prior", prior(x))]


def _columns(a):
    x, st, js, r0, off = a
    G0, res = shape(x).surface(TG), []
    for j in js:
        h = 1e-5 if j >= LAY["cam"].start and (j - LAY["cam"].start) % NC in (0, 1, 2, 3, 4) else 1e-2 if j >= LAY["cam"].start and (j - LAY["cam"].start) % NC in (5, 6) else 1e-4
        y = x.copy()
        y[j] += h
        res.append((j, [(off[n], (e - r0[off[n]:off[n] + len(e)]) / h) for n, e in part(y, j, st, G0)]))
    return res


def _trial(x):
    try:
        st = march(x)
        return st, residual(x, st)
    except (ValueError, FloatingPointError, IndexError):
        return None


def solve(x, pool, it=30, mu=1e-2, tol=1e-3, free=None, scale=2.):
    vec = lambda L: np.concatenate([e for _, e in L])
    js = np.array([j for j in (range(NX) if free is None else free) if j not in FIX])
    st, L = _trial(x)
    off, o = {}, 0
    for n, e in L:
        off[n] = o
        o += len(e)
    soft = np.concatenate([np.full(len(e), n.startswith(SOFT)) for n, e in L])
    cost = lambda r: np.sum(np.where(soft, r * r, 2 * scale ** 2 * (np.sqrt(1 + (r / scale) ** 2) - 1)))
    r = vec(L)
    c0 = cost(r)
    print(f"  始め {c0:.0f}", flush=True)
    slow = 0
    for q in range(it):
        J = np.zeros((len(r), NX))
        for block in pool.imap_unordered(_columns, [(x, st, js[i::16], r, off) for i in range(16)]):
            for j, cj in block:
                for o, e in cj:
                    J[o:o + len(e), j] = e
        J = J[:, js]
        w = np.where(soft, 1., (1 + (r / scale) ** 2) ** -.25)
        Jw = J * w[:, None]
        A, g = Jw.T @ Jw, Jw.T @ (r * w)
        D = np.diag(np.diag(A) + 1e-6)
        cand = [mu * f for f in (.1, 1, 10, 100)]
        while True:
            xs = []
            for m in cand:
                y = x.copy()
                y[js] -= np.linalg.solve(A + D * m, g)
                xs.append(y)
            Tn = pool.map(_trial, xs)
            cs = [cost(vec(t[1])) if t and np.isfinite(vec(t[1])).all() else np.inf for t in Tn]
            b = int(np.argmin(cs))
            if cs[b] < c0 or cand[0] > 1e8:
                break
            cand = [c * 1e4 for c in cand]
        if cs[b] >= c0:
            break
        gain = (c0 - cs[b]) / c0
        x, (st, L), c0, mu = xs[b], Tn[b], cs[b], max(cand[b], 1e-9)
        r = vec(L)
        if q % 5 == 4 or gain < tol:
            print(f"  {q}: {c0:.1f}", flush=True)
        slow = slow + 1 if gain < tol else 0
        if slow == 3:
            break
    return x


def report(x):
    st = march(x)
    R = dict(residual(x, st))
    print("写真 " + "".join(f"{t:>7s}" for t in WGT) + "     点     窓   距離 m  画素/m")
    for k, n in enumerate(CAMS):
        w = PH["photos"][n].get("weight", 1.)
        row = ""
        for t in WGT:
            v = [R[f"c{i}"] / w / c["w"] / WGT[t] for i, c in enumerate(CUR) if c["k"] == k and c["typ"] == t]
            v = np.concatenate(v) if v else np.array([np.nan])
            row += f"{np.sqrt(np.mean(v ** 2)):7.2f}"
        p = R.get(f"p{k}", np.array([np.nan])) / w / .7
        v = np.concatenate([e for m, e in R.items() if m.startswith(f"w{k}")] or [np.array([np.nan])]) / w / .7
        c = cam(x, k)
        print(f"{n:5s}{row}{np.sqrt(np.mean(p ** 2)):7.2f}{np.sqrt(np.mean(v ** 2)):7.2f}{np.exp(c[4]):8.1f}{np.exp(c[3]):8.1f}   方位 {np.degrees(c[0]):.1f} 仰角 {np.degrees(c[1]):.1f} 横傾き {np.degrees(c[2]):.2f} k1 {c[9]:.3f}")
    p = R["prior"]
    print(f"条件 {(p ** 2).sum():.0f}（最大 {np.abs(p).max():.1f}）")


def holdout(name):
    """計測に使わなかった写真に、カメラだけを合わせる。戻り値: {線の種類: 二乗平均 [画素]}、倍率"""
    x, h = np.array(PH["solution"]), PH["holdout"][name]
    PH["photos"][name] = dict(size=h["size"])
    CAMS.append(name)
    k, G = len(CAMS) - 1, shape(x).surface(TG)

    def err(c):
        out = []
        for q in h["curves"]:
            t, u = curve(x, q["type"], SS)
            uv = project(c, k, pos(G, t, u) * [1, {"L": 1, "R": -1}[q["side"]], 1])
            p, n, a, b = np.array(q["pts"]), np.array(q["nrm"]), uv[:-1], uv[1:]
            f = np.clip(((p[:, None] - a) * (b - a)).sum(2) / (((b - a) ** 2).sum(1) + 1e-12), 0, 1)
            foot = a + f[..., None] * (b - a)
            i = np.arange(len(p))
            out.append(((foot[i, np.linalg.norm(p[:, None] - foot, axis=2).argmin(1)] - p) * n).sum(1))
        return out
    f = lambda c: np.r_[np.concatenate(err(c)), c[2] / .03, c[7] / .007, c[8] / .007, c[9] / .003]
    c = least_squares(f, h["camera"], x_scale=[.01, .01, .01, .01, .05, 5, 5, .01, .01, .01], loss="soft_l1", f_scale=2.5).x
    E = {}
    for q, e in zip(h["curves"], err(c)):
        E.setdefault(q["type"], []).append(e)
    E["全体"] = [e for v in list(E.values()) for e in v]
    CAMS.pop()
    return {t: float(np.sqrt(np.mean(np.concatenate(e) ** 2))) for t, e in E.items()}, float(np.exp(c[3]))


def write(x, out=None):
    """photos.json の解と shape.json を書き直す"""
    out = out or os.environ.get("E7_SHAPE_OUT", HERE)
    r = lambda v: [float("%.6g" % a) for a in np.ravel(v)]
    PH["solution"] = [float("%.7g" % v) for v in x]
    json.dump(PH, open(os.path.join(out, "photos.json"), "w", encoding="utf-8"), ensure_ascii=False)
    json.dump(dict(coef={k: r(x[LAY[k]]) for k in KN}, lines={k: r(x[LAY[k]]) for k in lines.COUNT}, windows=r(x[LAY["win"]]),
                   points={n: r(v) for n, v in zip(PN, x[LAY["pt"]].reshape(-1, 2))}), open(os.path.join(out, "shape.json"), "w"), indent=1)


if __name__ == "__main__":
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    X = np.array(PH["solution"])
    if "--holdout" in sys.argv:
        for n_ in PH["holdout"]:
            e_, m_ = holdout(n_)
            print(f"  {n_}  {m_:.0f} 画素/m  " + "  ".join(f"{t} {v:.2f}" for t, v in e_.items()) + f" [画素]  全体 {e_['全体'] / m_ * 1000:.1f} mm")
        sys.exit()
    if "--solve" in sys.argv:
        with mp.Pool(min(4, os.cpu_count() or 1)) as pool_:
            X = solve(X, pool_, it=int(os.environ.get("E7_ITER", "30")))
            X = fair(X)
            X = solve(X, pool_, free=range(NS, NX))
        write(X)
    report(X)
