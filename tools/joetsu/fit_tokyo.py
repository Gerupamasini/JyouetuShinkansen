#!/usr/bin/env python3
"""大宮の南〜東京の下り本線（東京駅 22番線まで）の平面線形を、OpenStreetMap の線路中心に合わせて求め、alignment.json の "south" の先につなぐ。

  python3 tools/joetsu/fit_tokyo.py

fit.py の線形は大宮駅の南の端（s = -152709）で終わる。その最後の円曲線を外し、そこから南を fit.py と同じやり方（接線と曲線の最小二乗）で延ばす。
曲線の候補 C は、点列をならした曲率の図から読んだもの。半径は、切りのよい値（600 m 以上）に丸める。
実行の順は fit.py → profile.py → fit_tokyo.py → profile_tokyo.py（fit.py は alignment.json を作り直す）。
神田から南は、短い曲線が続くので、曲率の折れ線（align.knots_fit）で合わせる。
"""
import json
import os

import numpy as np

import align
import fit
import trace

JOINT = -152497.76                                         # つなぎ目（下り線の距離）
KANDA = 28065.0                                            # つなぎ目からここまでを接線と曲線で、ここから先を折れ線で合わせる
START, END = (74398.8, 115000.0), (87089.9, 138773.9)      # 大宮の南 → 東京駅 22番線の車止め
UP = (74402.9, 115000.0), (87095.0, 138775.4)              # 上り線（→ 23番線）
BAN = {1215817089, 1215817090, 1215817091, 1215817092, 360140945, 360140946, 1215817087, 1215817088}    # 上野の 19・22番線と、上野・東京の渡り線
# つなぎ目からの距離、向きの変わる量（度、右が正）、曲率
C = [(150, 860, 41, 1.42e-3), (960, 1800, -46.5, -1.66e-3), (4275, 5400, -27.4, -.57e-3), (5900, 6720, 21.4, .68e-3), (7200, 7700, -10.5, -.85e-3), (8020, 8610, -21, -1.2e-3),
     (8900, 9620, 28.3, 1.33e-3), (10360, 10940, -19.4, -1.25e-3), (11900, 12640, 31.6, 1.25e-3), (12870, 13960, -71, -1.68e-3), (14250, 14910, 36.4, 1.43e-3), (14970, 15540, -29.5, -1.4e-3),
     (15620, 16570, 49.3, 1.5e-3), (16630, 16850, -4, -.33e-3), (16900, 17370, 26.5, 1.65e-3), (17400, 17900, -21.5, -1.5e-3), (18150, 18560, -4.5, -.18e-3), (18600, 19110, -20, -.97e-3),
     (19130, 19680, 20.1, 1.08e-3), (19740, 20480, -20.5, -.54e-3), (20620, 20930, -7.5, -.73e-3), (21520, 21760, -2, -.2e-3), (21880, 22290, 6.7, .43e-3), (22530, 23060, 12, .47e-3),
     (23110, 23620, 13, .93e-3), (23660, 24190, -16, -.68e-3), (24230, 24500, 6, .72e-3), (24540, 24990, -34.4, -1.9e-3), (25020, 25900, 97.5, 2.45e-3), (26000, 26230, 2.4, .3e-3),
     (26310, 26690, -10.5, -.83e-3), (26850, 27270, -10.3, -.75e-3), (27730, 28010, -2.4, -.22e-3), (28070, 28500, 14, .79e-3), (28540, 28720, -1.6, -.3e-3), (29440, 29830, -7.3, -.68e-3),
     (29920, 30345, 12.5, .55e-3)]
RADII = [600, 650, 700, 750, 800, 850, 900, 1000, 1100, 1200, 1300, 1400, 1500, 1750] + [r for r in fit.RADII if r >= 2000]
KNOWN = {14: 450, 15: 500, 28: 418}                        # 赤羽駅の北の S 字（短い区間に収まる値）と、第2上野トンネルの曲線 [資]。ほかは、最高速度 130 km/h に見合う 600 m 以上 [推]


def way(up=False):
    """東北新幹線の線路中心の点列（大宮の南 → 東京駅）と、way ごとの区間・タグ。"""
    a, b = UP if up else (START, END)
    xy, t, seg = trace.polyline(trace.path(a, b, ban=BAN, name="東北新幹線"))
    return xy, seg


def points():
    """下り線の点列。新潟の先から東京駅まで（北 → 南）。"""
    a, b = fit.down()[0][::-1], way()[0]
    return np.r_[a[:int(np.argmin(np.hypot(*(a - b[0]).T)))], b]


if __name__ == "__main__":
    A = json.load(open(fit.OUT, encoding="utf-8"))
    segs, s = [], fit.MID[0]
    for q in A["south"]["segs"]:                           # つなぎ目までの区間を残す（なんど実行しても同じになる）
        if s - q[0] < JOINT - .1:
            break
        segs.append(q)
        s -= q[0]
    pose = tuple(float(q[-1]) for q in align.walk(A["south"]["pose"], [q for q in segs if q[0] > 1e-6], 25)[1:])
    P = points()
    xy = align.resample(P[int(np.argmin(np.hypot(*(P - pose[:2]).T))) - 20:], 20)[0]
    Q = xy[int(np.argmin(np.hypot(*(xy - pose[:2]).T))):]
    f = np.r_[0, np.cumsum(np.hypot(*np.diff(Q, axis=0).T))]
    Q = Q + (np.array(pose[:2]) - Q[0]) * (np.clip(1 - f / 600, 0, 1) ** 2)[:, None]    # つなぎ目のずれは 600 m かけて消す
    w, c = np.full(len(Q), .6), [(a, b, np.radians(d), k) for a, b, d, k in C]
    _, tab, *_ = fit.solve(Q, w, pose, c)
    snap = [np.sign(q[3]) / KNOWN.get(i, min(RADII, key=lambda r: abs(np.log(1e3 / abs(q[3]) / r)))) for i, q in enumerate(tab)]
    new, tab, d, L, gap = fit.solve(Q, w, pose, c, fixed=snap, tight=2)
    o = L < KANDA
    print(f"曲線 {len(tab)}  つなぎ目 s {s:.1f}  ずれ rms {np.sqrt((d[o] ** 2).mean()):.2f} 最大 {abs(d[o]).max():.1f}  重なり {gap.min():.1f}")
    for m, l, e, k in tab:
        print(f"  {m - l / 2:7.0f}〜{m + l / 2:7.0f} 緩和 {abs(e):4.0f} R {1e3 / k:7.0f} 角 {np.degrees(k * 1e-3 * (l - e)):6.1f}°")
    import whole
    head = whole.cut(new, 0, KANDA)
    st = tuple(float(q[-1]) for q in align.walk(pose, head, 5)[1:])
    r = P[int(np.argmin(np.hypot(*(P - st[:2]).T))) - 3:]
    r = np.r_[[st[:2]], r[int(np.argmin(np.hypot(*(r - st[:2]).T))) + 2:]]
    tail, d, e = align.knots_fit(st, (*r[-1], None), r, pitch=40, lam=3e3, iters=12)
    print(f"神田〜東京: ずれ rms {np.sqrt((d ** 2).mean()):.2f} 最大 {abs(d).max():.1f}  最小半径 {1 / max(abs(q[1]) for q in tail):.0f}")
    A["south"]["segs"] = segs + [[float(v) for v in q] for q in head + tail]
    print(f"南の端 s {s - sum(q[0] for q in head + tail):.2f}  ({e[0]:.1f}, {e[1]:.1f})")
    json.dump(A, open(fit.OUT, "w", encoding="utf-8"), indent=0, ensure_ascii=False)
