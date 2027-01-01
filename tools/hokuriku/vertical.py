#!/usr/bin/env python3
"""縦断（レール面の標高）と構造物の区間。結果は alignment.json の "pvi" と "runs"。

  python3 tools/hokuriku/vertical.py

公開されている縦断面図は見つからなかったので、上越新幹線（tools/joetsu/profile.py）と同じ条件（トンネルの土かぶり、高架橋の下の空き、交差する道路・鉄道、地平の路盤の高さ、駅は水平）で、折れ点ができるだけ少ない線を線形計画で求める。
わかっている値: 高崎駅のレール面 106.83 m（上越新幹線のデータと同じ）、軽井沢駅 940.5 m、碓氷峠トンネルの軽井沢側の口 947.5 m、最急勾配 30‰（安中榛名〜軽井沢）。根拠は models/hokuriku/REFERENCES.md。
"""
import contextlib
import io
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import plane        # noqa: E402
import profile      # noqa: E402
import survey       # noqa: E402

F, STEP = profile.F, profile.STEP
# 駅: (名前, 中心の s, 地面からレール面まで。None は標高データに写った路盤の高さ)。中心は OSM のホームの輪郭の中央。高さは、駅の階の数と造りから見積もった値 [推]
STATIONS = [("高崎", 0, None), ("安中榛名", 18538, None), ("軽井沢", 41881, None), ("佐久平", 59437, None), ("上田", 84279, 12.5), ("長野", 117461, None), ("飯山", 147386, 12.5), ("上越妙高", 176924, 12.0),
            ("糸魚川", 213955, 12.5), ("黒部宇奈月温泉", 253175, 12.5), ("富山", 286956, 11.5), ("新高岡", 305850, 12.5), ("金沢", 345539, 12.0), ("小松", 372626, 12.5), ("加賀温泉", 387150, 12.5), ("芦原温泉", 403488, 12.5),
            ("福井", 421432, 12.5), ("越前たけふ", 440477, 12.0), ("敦賀", 470719, 21.5)]
KNOWN = {"高崎": 106.83, "軽井沢": 940.5}
HALF = 200.0                                         # 駅の水平な範囲の半分
SPLIT = ("高崎", "軽井沢", "上田", "飯山", "糸魚川", "富山", "金沢", "福井", "敦賀")     # この駅の間ごとに解く（駅の高さを先に決める）
STEEP = [(8000, 82500, .0300), (-1e9, 1e9, .0150)]    # 最急勾配: 高崎〜上田は 30‰、ほかは 15‰
# トンネル [資]: (名前, 長さ, 高崎からのキロ程)。金沢から先はキロ程がわからないので、順に並べる
TUNNELS = [("高浜", 172, 10.642), ("第1諏訪", 346, 10.972), ("第2諏訪", 271, 11.404), ("神戸", 226, 12.135), ("里見", 2488, 14.311), ("第1長岩", 426, 18.719), ("第2長岩", 177, 19.170), ("第3長岩", 75, 19.533),
           ("秋間", 8295, 19.765), ("一ノ瀬", 6165, 28.204), ("碓氷峠", 6092, 34.500), ("借宿", 2005, 46.675), ("第1追分", 118, 48.722), ("第2追分", 280, 48.975), ("第3追分", 125, 49.570), ("草越", 955, 50.350),
           ("向原", 940, 51.660), ("児玉", 340, 53.660), ("小田井", 2690, 56.310), ("浅科", 1072, 63.868), ("御牧原", 6984, 65.136), ("八重原", 5718, 72.394), ("丸子", 2318, 78.842), ("五里ヶ峯", 15175, 87.990),
           ("高丘", 6944, 131.568), ("高社山", 4278, 140.817), ("月岡", 210, 145.190), ("長峯", 154, 147.560), ("飯山", 22251, 147.940), ("高田", 2752, 179.443), ("松ノ木", 6777, 182.273), ("桑取", 1806, 189.264), ("峰山", 7035, 191.180),
           ("新木浦", 2614, 200.295), ("高峰", 3951, 203.049), ("中浜", 1472, 207.060), ("金山", 657, 209.250), ("名引", 583, 219.260), ("上野", 75, 220.134), ("青海", 4300, 220.882), ("歌", 1747, 225.278),
           ("新親不知", 7336, 227.281), ("朝日", 7570, 234.901), ("第1黒部", 920, 253.845), ("枕野", 84, 255.006), ("第2黒部", 1293, 255.280), ("第3黒部", 888, 256.677), ("第1魚津", 1055, 258.430), ("第2魚津", 3097, 260.897),
           ("上中島", 599, 265.071), ("新呉羽山", 440, 289.190), ("新倶利伽羅", 6978, 321.769), ("岩崎", 260, 329.235), ("宮谷", 450, 330.225), ("杉瀬", 378, 331.232), ("明神", 2880, 332.985), ("花園八幡", 720, 336.095),
           ("第1月影", 280, 336.960), ("第2月影", 249, 337.381)]
GAPS = [(147745.0, 147985.0)]                        # OSM では 1 本のトンネルになっている、長峯〜飯山の明かり区間
SOUTH = ["加賀", "樋山", "柿原", "第2福井", "第2鯖江", "武生", "脇本", "新北陸", "深山"]
KM = [(0, 0), (18.51, 18538), (41.81, 41881), (59.40, 59437), (84.20, 84279), (117.40, 117461), (147.33, 147386), (176.89, 176924), (213.88, 213955), (253.14, 253175), (286.92, 286956), (305.81, 305850), (345.43, 345539)]


def runs(S):
    """OSM のタグから、構造の区間 [(始め, 終わり, 種類, 名前)]。種類: T トンネル、B 橋・高架橋、E 地平・切土・盛土"""
    f = lambda u: float(np.interp(u, S.t, S.s))
    out = []
    for u, v, _, g in S.tags:
        k = "T" if g.get("tunnel") == "yes" else "B" if g.get("bridge") else "E"
        if out and out[-1][2] == k:
            out[-1][1] = f(v)
        else:
            out.append([f(u), f(v), k, ""])
    res = []
    for q in out:                                    # ごく短い「地平」は、OSM の橋とトンネルの境目のずれ。短い「トンネル」（50 m 未満）は線路をまたぐ道路や建物
        if res and (q[1] - q[0] < 35 and q[2] == "E" or q[1] - q[0] < 50 and q[2] == "T"):
            res[-1][1] = q[1]
        elif res and res[-1][2] == q[2]:
            res[-1][1] = q[1]
        else:
            res.append(q)
    res[0][0], res[-1][1] = S.S0, S.S1
    for a, b in GAPS:
        j = next(j for j, v in enumerate(res) if v[0] < a and b < v[1])
        u, v, c, _ = res[j]
        res[j:j + 1] = [[u, a, c, ""], [a, b, "B", ""], [b, v, c, ""]]
    km = np.array(KM)
    for n, L, k in TUNNELS:
        a = float(np.interp(k, km[:, 0], km[:, 1]))
        o = [(min(q[1], a + L) - max(q[0], a), q) for q in res if q[2] == "T"]
        w, q = max(o, key=lambda v: v[0])
        if w > .4 * L:
            q[3] = (q[3] + "・" if q[3] and L > .3 * (q[1] - q[0]) else "") + n + "トンネル" if not q[3] or L > .3 * (q[1] - q[0]) else q[3]
        elif w < 20:                                 # OSM では橋・切土になっているトンネル
            print(f"   表から足したトンネル {n} {L} m  s {a:.0f}")
            j = next(j for j, v in enumerate(res) if v[0] <= a and a + L <= v[1])
            u, v, c, m = res[j]
            res[j:j + 1] = [[u, a, c, m], [a, a + L, "T", n + "トンネル"], [a + L, v, c, m]]
    i = 0
    for q in res:
        if q[2] == "T" and q[0] > 390000:
            q[3] = SOUTH[i] + "トンネル"
            i += 1
    assert i == len(SOUTH)
    return res


def limits(s, H, R, X):
    """各点の下限・上限・目標・重み（tools/joetsu/profile.py と同じ決め方）。"""
    kind = np.array(["B"] * len(s))
    port = np.full(len(s), 1e9)
    for a, b, k, _ in R:
        kind[(s >= a) & (s <= b)] = k
        if k == "T":
            for q in (a, b):
                port = np.minimum(port, np.abs(s - q))
    mid = np.median(H[:, 5:12], 1)
    smooth = mid.copy()
    for a, b, k, _ in R:
        i = np.where((s >= a) & (s <= b))[0]
        for j in i:
            smooth[j] = np.median(mid[max(i[0], j - 30):min(i[-1], j + 30) + 1])
    lo, hi = np.full(len(s), -1e4), np.full(len(s), 1e4)
    B, T, E = kind == "B", kind == "T", kind == "E"
    lo[B] = np.where(port[B] > 70, np.maximum(np.maximum(smooth[B] + 6.2, mid[B] + 4.5), H[B][:, 5:12].max(1) + 4.0), mid[B])
    n_ = B & (port < 220)
    lo[n_] = np.minimum(lo[n_], mid[n_] + np.interp(port[n_], [0, 80, 220], [-5.0, .5, 6.0]))
    edge = np.full(len(s), 1e9)                      # 地平の区間までの距離。高架橋は、そこへ向けて低くなってよい
    for a, b, k, _ in R:
        if k == "E":
            edge = np.minimum(edge, np.maximum(np.maximum(a - s, s - b), 0))
    e_ = B & (edge < 260)
    lo[e_] = np.minimum(lo[e_], mid[e_] + np.interp(edge[e_], [0, 260], [.5, 6.0]))
    hi[T] = np.where(port[T] > 60, H[T][:, 6:11].min(1) - np.interp(port[T], [60, 400], [6.5, 7.6]), H[T][:, 8] - np.interp(port[T], [0, 60], [-1.0, 6.5]))
    tg, w = smooth + 9.5, np.where(B, .012, 0.0)
    lo[E], hi[E] = mid[E] + F - .5, mid[E] + F + .5
    tg[E], w[E] = mid[E] + F, .02
    t_ = E & (port < 330)                            # 坑口の前の切土などは、ゆるい条件にする
    lo[t_], hi[t_] = mid[t_] - np.interp(port[t_], [0, 150, 330], [14, 3, .5]), mid[t_] + np.interp(port[t_], [0, 150, 330], [9, 5, 1.5])
    for a, b, k, _ in R:                             # 沢を渡る短い明かり区間は、低くてよい。短い地平も、造成で形が変わるのでゆるくする
        q = (s >= a) & (s <= b)
        if k == "B" and b - a < 260:
            lo[q] = np.minimum(lo[q], np.min(mid[q]) + 3.0)
        if k == "E" and b - a < 700:
            lo[q], hi[q] = np.minimum(lo[q], mid[q] - 2.5), np.maximum(hi[q], mid[q] + 4.0)
    for q, k, br, name, layer, tn in X:
        i = int(np.argmin(np.abs(s - q)))
        if kind[i] != "B" or tn == "yes" or edge[i] < 120 or port[i] < 120:
            continue
        a = np.abs(s - q) < 12
        lo[a] = np.maximum(lo[a], mid[i] + (8.6 if k == "rail" else 7.6) + (0 if not br or name in OVER else 6.5))
    return lo, hi, tg, w, mid


OVER = set()                                         # 新幹線の上を越える橋（新幹線のほうが先にできた道路など）


def part(job):
    """駅と駅の間を 1 つ解く。"""
    name, k, LO, HI, TG, WT, fixed, flat, g, drain = job
    profile.G = g
    log = io.StringIO()
    with contextlib.redirect_stdout(log):
        y = profile.solve(k, LO, HI, TG, WT, fixed, flat, lam=.9, drain=drain)
    return name + "\n" + log.getvalue(), k, y


def main():
    S = survey.Strip()
    s, H, O, W, S0 = profile.corridor(plane.mainline())
    S1 = S.S1
    R = runs(S)
    X = profile.crossings(W, S0, (("jr", "rail"), ("motor", "road")))
    lo, hi, tg, w, mid = limits(s, H, R, X)
    high = {}
    for n, c, up in STATIONS:
        g = np.median(mid[np.abs(s - c) < 150])
        high[n] = round(float(KNOWN.get(n, g + (up if up else F))), 2)
        print(f"{n}: 地面 {g:.1f} レール面 {high[n]:.2f}")
    sk = np.r_[np.arange(S0, S1, STEP), S1]
    J = plane.joetsu()                               # 高崎から、上越新幹線と分かれる所（3.6 km）までは、上越新幹線のデータと同じ高さ
    _, at = plane.align.dist(J[:, 0], J[:, 1], *W)
    a = s < 3600
    lo[a] = hi[a] = tg[a] = np.interp(s[a], at + S0, J[:, 2])
    for n, c, _ in STATIONS:                         # 駅の範囲は、決めた高さ
        a = np.abs(s - c) < HALF + 30
        lo[a], hi[a], tg[a] = high[n] - .01, high[n] + .01, high[n]
    idx = np.clip(np.searchsorted(s, sk), 0, len(s) - 1)
    pool = lambda v, f: np.array([f(v[max(0, i - 1):i + 2]) for i in idx])
    LO, HI, TG, WT = pool(lo, np.max), pool(hi, np.min), pool(tg, np.median), pool(w, np.median)
    C = {n: c for n, c, _ in STATIONS}
    jobs = []
    ends = [S0] + [C[n] for n in SPLIT[1:-1]] + [S1]
    for i, (a, b) in enumerate(zip(ends, ends[1:])):
        k = np.r_[a, sk[(sk > a + 1) & (sk < b - 1)], b]
        J = np.interp(k, sk, np.arange(len(sk))).round().astype(int)
        m = (k[:-1] + k[1:]) / 2
        flat = np.zeros(len(m), bool)
        fixed = {}
        for n, c, _ in STATIONS:
            flat |= np.abs(m - c) < HALF
            if a - 1 <= c <= b + 1:
                fixed[int(np.argmin(np.abs(k - c)))] = high[n]
        if a == S0:
            fixed[0] = float(TG[0])
        if b == S1:
            flat |= m > C["敦賀"] - HALF              # 敦賀の構内は、端まで水平
        tun = np.any([(k[1:-1] > p + 40) & (k[1:-1] < q - 40) for p, q, c, _ in R if c == "T" and q - p > 300], axis=0)
        drain = np.where(tun & ~flat[1:] & ~flat[:-1])[0]
        jobs.append((f"{SPLIT[i]}〜{SPLIT[i + 1]}", k, LO[J], HI[J], TG[J], WT[J], fixed, flat, next_grade(m), drain))
    pv = []
    with ProcessPoolExecutor(4) as ex:
        for log, k, y in ex.map(part, jobs):
            print(log, end="")
            q = profile.pvis(k, y)
            pv = pv[:-1] + q if pv else q            # 継ぎ目は駅の中（水平）なので、折れ点はいらない
    for (a, u), (b, v) in zip(pv, pv[1:]):
        print(f"   {a:9.0f} {u:7.1f}  {(v - u) / (b - a) * 1000:6.1f}‰  {b - a:6.0f} m")
    print(len(pv), "点")
    R = settle(R, s, mid, np.interp(s, *np.array(pv).T))
    A = plane.table()
    A["pvi"], A["runs"], A["station"] = [[round(float(a), 1), round(float(b), 3)] for a, b in pv], [[round(float(a), 1), round(float(b), 1), k, n] for a, b, k, n in R], high
    out = json.dumps(A, indent=0, ensure_ascii=False)
    open(plane.OUT, "w", encoding="utf-8").write(out)
    np.savez(os.path.join(plane.geo.CACHE, "vertical.npz"), s=s, mid=mid, lo=lo, hi=hi)


def settle(R, s, mid, y):
    """決まった高さに合わせて、構造の区間を直す。坑口は、レール面が地面に近づく所まで奥へずらす（急な山腹では、OSM の坑口の位置の誤差が高さの差になる）。
    明かり区間は、地面からの高さで高架橋と地平・切土に分ける。"""
    at = lambda q: int(np.clip(np.searchsorted(s, q), 0, len(s) - 1))
    R = [list(q) for q in R]
    for i, q in enumerate(R):
        if q[2] != "T":
            continue
        for end, step in ((0, 1), (1, -1)):
            j = at(q[end])
            n = 0
            while n < 14 and y[j] - mid[j] > 1.5 and q[1] - q[0] > 60:
                j, n = j + step, n + 1
            if n and 0 < i < len(R) - 1:
                print(f"   坑口をずらす {q[3]} {q[end]:.0f} → {s[j]:.0f}（レール面は地面から {y[at(q[end])] - mid[at(q[end])]:.0f} m）")
                q[end] = float(s[j])
                if end == 0:
                    R[i - 1][1] = float(s[j])
                else:
                    R[i + 1][0] = float(s[j])
    out = []
    for a, b, k, n in R:
        if k == "T":
            out.append([a, b, k, n])
            continue
        i = np.where((s > a) & (s < b))[0]
        h = y[i] - mid[i]
        c = np.where(h > (2.5 if k == "B" else 4.0), "B", "E")
        cut = [0] + [j for j in range(1, len(i)) if c[j] != c[j - 1]] + [len(i)]
        p = [[max(a, s[i[u]] - 5) if u else a, s[i[v - 1]] + 5 if v < len(i) else b, c[u], ""] for u, v in zip(cut, cut[1:])] if len(i) else [[a, b, k, ""]]
        while len(p) > 1:                            # 短いものから、前後に合わせる
            j = min(range(len(p)), key=lambda j: p[j][1] - p[j][0])
            if p[j][1] - p[j][0] >= 60:
                break
            p[j][2] = p[j - 1][2] if j else p[1][2]
            m = []
            for v in p:
                if m and m[-1][2] == v[2]:
                    m[-1][1] = v[1]
                else:
                    m.append(v)
            p = m
        for u, v in zip(p, p[1:]):
            v[0] = u[1]
        out += p
    res = []
    for q in out:
        if res and res[-1][2] == q[2] != "T":
            res[-1][1] = q[1]
        else:
            res.append(q)
    return res


def next_grade(m):
    g = np.full(len(m), .015)
    for a, b, v in STEEP[:-1]:
        g[(m > a) & (m < b)] = v
    return g


if __name__ == "__main__":
    main()
