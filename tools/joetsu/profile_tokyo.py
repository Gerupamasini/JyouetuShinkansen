#!/usr/bin/env python3
"""大宮の南〜東京の縦断と構造物の区間。alignment.json の "pvi" と "runs" の、南の端につなぐ。

  python3 tools/joetsu/fit_tokyo.py && python3 tools/joetsu/profile_tokyo.py

上野の地下区間は、工事誌にもとづく数字 [資]（第1上野トンネル・第2上野トンネルの距離程と勾配）で決める:
  第1上野トンネル 2k370〜3k503、-25‰ が 3k228.42 まで、そこから上野駅（3k503〜4k337）の先まで水平
  第2上野トンネル 4k337〜5k832、+1‰ が 4k898.565 まで、そこから坑口と、その先の U 形擁壁 364 m まで +25‰
深さの基準になる上野駅のレール面 T.P. -24.5 m は推定 [推]。2k370 の坑口で箱形トンネルの上面が地面（T.P. +3.5 m）に、
日暮里の擁壁の先でレール面が標高データに写った路盤の高さに、ちょうど合う値で、ホームは地面から約 27 m 下になる（資料では「約 30 m」）。
ほかの高架橋の区間は、profile.py と同じ条件（地面・交差する線路と道路の上）を満たす、折れ点の少ない線。
"""
import json

import numpy as np

import align
import fit
import fit_tokyo
import geo
import line
import profile
import whole

ZERO = 242.0                                               # 0k000 の、南の端からの距離（日暮里の坑口が OSM と合う値）
END = -152709.18466550286                                  # profile.py の線の南の端
TOKYO, UENO = 10.9, -24.5                                  # レール面 [推]
KM = lambda s: ZERO + s * 1000.0                           # 距離程 → 南の端からの距離
P1, P2 = (2.370, 3.454), (4.288, 5.832)                    # 第1・第2上野トンネル [資]。間の上野駅は 834 m [資]。その位置は、OSM の線路に合わせて資料より 49 m 南へずらした
WALL_S, WALL_N = (2.005, P1[0]), (P2[1], 6.196)            # 掘割と低い擁壁。北は [資]、南は [推]
AKABANE = "赤羽台トンネル"
SKIP = ("埼京線", "赤羽線", "首都高速都心環状線", "総武緩行線")    # 並んで走る線と、新幹線の上を通るもの


def fixed():
    """東京〜日暮里の折れ点 [(南の端からの距離, 高さ)]。"""
    a, b, c = KM(3.22842), KM(4.3486), KM(4.898565)
    top = TOKYO + .5
    return [(0.0, TOKYO), (KM(.45), TOKYO), (KM(1.2), top), (a - (top - UENO) / .025, top), (a, UENO), (b, UENO), (c, UENO + (c - b) * .001)]


if __name__ == "__main__":
    p, segs, S0, _ = whole.mainline()
    n = END - S0
    W = align.walk(p, whole.cut(segs, 0, n + 200), 10)
    s = np.arange(0, n + .1, 10.0)
    O = np.array([-11, -8, -5, -2, 0, 2, 5, 8, 11.0]) + 2.15
    x, z, th = (np.interp(s, W[0], q) for q in W[1:])
    H = geo.elevation(x[:, None] - np.sin(th)[:, None] * O, z[:, None] + np.cos(th)[:, None] * O)
    mid = np.median(H, 1)
    # 構造物。赤羽台トンネルは OSM のタグの区間
    way, tags = fit_tokyo.way()
    L = np.r_[0, np.cumsum(np.hypot(*np.diff(way, axis=0).T))]
    at = align.dist(way[:, 0], way[:, 1], *W)[1]
    t = [np.interp((v, u), L, at) for u, v, _, g in tags if g.get("tunnel") == "yes"]
    t = [q for q in t if q[0] > KM(10)]
    assert len(t) == 1
    aka = tuple(float(v) for v in t[0])
    R = [(0.0, KM(WALL_S[0]), "B", ""), (KM(WALL_S[0]), KM(WALL_S[1]), "W", ""), (KM(P1[0]), KM(P1[1]), "T", "第1上野トンネル"), (KM(P1[1]), KM(P2[0]), "X", "上野地下駅"),
         (KM(P2[0]), KM(P2[1]), "T", "第2上野トンネル"), (KM(WALL_N[0]), KM(WALL_N[1]), "W", ""), (KM(WALL_N[1]), aka[0], "B", ""), (*aka, "T", AKABANE), (aka[1], n, "B", "")]
    # 高架橋: 日暮里から北
    F0 = fixed()
    a = KM(WALL_N[1])
    ya = F0[-1][1] + (a - F0[-1][0]) * .025
    smooth = np.array([np.median(mid[max(0, i - 30):i + 31]) for i in range(len(mid))])
    port = np.minimum(abs(s - aka[0]), abs(s - aka[1]))
    T = (s > aka[0]) & (s < aka[1])
    out = [v for v in range(len(s)) if not T[v]]
    smooth[out] = np.array([np.median([mid[j] for j in range(max(0, i - 30), min(len(mid), i + 31)) if not T[j]]) for i in out])    # 台地の高さを高架橋にまぜない
    lo, hi = np.maximum(smooth + 6.2, mid + 4.5), np.full(len(s), 1e4)
    q = ~T & (port < 220)
    lo[q] = np.minimum(lo[q], mid[q] + np.interp(port[q], [0, 80, 220], [0.0, 3.0, 6.2]))
    q = (s < KM(6.75))                                     # 25‰ で登る間は、低くてよい
    lo[q] = -1e4
    lo[T], hi[T] = 9.0, np.median(H[T], 1) - np.interp(port[T], [0, 40, 80], [-3.0, 0.0, 7.6])    # 坑口は切土の中にあるので、端の 40 m は見ない
    for d, k, br, name, layer, tn in profile.crossings(W, 0.0):
        if d < KM(6.75) or d > n - 1500 or tn or any(v in name for v in SKIP) or T[int(d / 10)]:
            continue
        i = int(d / 10)
        need = mid[i] + (8.6 if k == "rail" else 7.6) + (6.5 if br else 0)
        lo[abs(s - d) < 12] = np.maximum(lo[abs(s - d) < 12], need)
        print(f"   {(d - ZERO) / 1000:7.3f}k {k} {'橋' if br else ''} {name} 地面 {mid[i]:.1f} → RL ≥ {need:.1f}")
    sk = np.r_[np.arange(a, n - 1, 25.0), n]
    J = np.clip((sk / 10).astype(int), 1, len(s) - 2)
    pool = lambda v, f: np.array([f(v[j - 1:j + 3]) for j in J])
    y1 = dict((round(u, 1), v) for u, v in whole.table()["pvi"]["south"])[round(END, 1)]
    profile.G = .025
    y = profile.solve(sk, pool(lo, np.max), pool(hi, np.min), pool(smooth, np.median) + 10.5, np.where(pool(T, np.max), 0, .012), {0: ya, 1: ya + 25 * .025, len(sk) - 1: y1, len(sk) - 2: y1}, np.zeros(len(sk) - 1, bool), lam=.9)
    pv = F0 + profile.pvis(sk, y)[1:]
    for (u, v), (u2, v2) in zip(pv, pv[1:]):
        print(f"   {(u - ZERO) / 1000:7.3f}k {v:6.1f}  {(v2 - v) / (u2 - u) * 1000:6.1f}‰  {u2 - u:6.0f} m")
    A = whole.table()
    A["pvi"]["south"] = [(u + S0, v) for u, v in pv[:-1]] + [q for q in A["pvi"]["south"] if q[0] > END - .01]
    old = [q for q in A["runs"] if q[1] > END + 1]
    A["runs"] = [[u + S0, v + S0, k, m] for u, v, k, m in R[:-1]] + [[R[-1][0] + S0, *old[0][1:]]] + old[1:]
    json.dump(A, open(fit.OUT, "w", encoding="utf-8"), indent=0, ensure_ascii=False)
    g, y0 = line.grades(A["pvi"]["south"], S0, END)
    rl = np.interp(s, *line.profile_xy(g, y0))
    for a_, b_, k, m in R:
        q = (s >= a_) & (s <= b_)
        print(f"{(a_ - ZERO) / 1000:7.3f}k〜{(b_ - ZERO) / 1000:7.3f}k {k} {m} レール面 {rl[q].min():.1f}〜{rl[q].max():.1f}  地面から {(rl - mid)[q].min():.1f}〜{(rl - mid)[q].max():.1f}")
