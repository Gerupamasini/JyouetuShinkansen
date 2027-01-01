#!/usr/bin/env python3
"""駅ごとに、OpenStreetMap の新幹線の線路とホームを下り線に沿って展開し、横の位置（右へ m）を表と図にする。yards.py の数字はここから読む。

  python3 tools/hokuriku/survey.py [駅 ...]      # 図は $HOKURIKU_CACHE/survey/<駅>.png

横の位置は OSM の下り線（plane.py の通った way）からのずれ。線形を当てはめたときの誤差を含まない。
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import align        # noqa: E402
import geo          # noqa: E402
import plane        # noqa: E402


class Strip:
    """OSM の下り線に沿った座標 (s, 右へ d)。s は当てはめた下り線の距離。"""

    def __init__(self):
        self.R = plane.rail()
        xy, _, self.tags = plane.down()
        p, segs, self.S0, self.S1 = plane.mainline()
        self.W = align.walk(p, segs, 10)
        self.P, t = plane.dense(xy, np.r_[0, np.cumsum(np.hypot(*np.diff(xy, axis=0).T))], 10)
        _, at = align.dist(self.P[:, 0], self.P[:, 1], *self.W)
        self.s = np.maximum.accumulate(at) + self.S0
        self.t = t
        d = np.gradient(self.P, axis=0)
        k = np.ones(5) / 5
        self.th = np.arctan2(np.convolve(np.pad(d[:, 1], 2, "edge"), k, "valid"), np.convolve(np.pad(d[:, 0], 2, "edge"), k, "valid"))

    def __call__(self, xy, a=-1e9, b=1e9):
        m = np.where((self.s >= a) & (self.s <= b))[0]
        P, s, th = self.P[m], self.s[m], self.th[m]
        out = []
        for q in np.atleast_2d(xy):
            i = int(np.argmin(np.hypot(*(P - q).T)))
            e = q - P[i]
            out.append((s[i] + e[0] * np.cos(th[i]) + e[1] * np.sin(th[i]), -e[0] * np.sin(th[i]) + e[1] * np.cos(th[i]), np.hypot(*e)))
        return np.array(out)


def centers(S):
    """駅の中心（新幹線のホームの輪郭の中央）の s。"""
    E = json.load(open(os.path.join(geo.CACHE, "osm", "around.json")))["elements"]
    out = {}
    for k, ll in conf.STATION.items():
        c = np.array(geo.world(*ll))
        q = S(c)[0]
        pl = []
        for e in E:
            if e["type"] != "way" or not e.get("geometry"):
                continue
            t = e.get("tags", {})
            if t.get("railway") != "platform" and t.get("public_transport") != "platform" and t.get("railway") != "platform_edge":
                continue
            p = np.c_[geo.world(np.array([g["lat"] for g in e["geometry"]]), np.array([g["lon"] for g in e["geometry"]]))]
            if np.hypot(*(p.mean(0) - c)) > 700:
                continue
            v = S(p, q[0] - 900, q[0] + 900)
            if np.ptp(v[:, 0]) > 180 and np.ptp(v[:, 1]) < 40:
                pl.append((v[:, 0].min(), v[:, 0].max(), v[:, 1].min(), v[:, 1].max(), t.get("ref") or t.get("name") or "", e["id"], v))
        out[k] = (q[0], sorted(pl, key=lambda v: v[2]))
    return out


def main(names):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    S = Strip()
    C = centers(S)
    os.makedirs(os.path.join(geo.CACHE, "survey"), exist_ok=True)
    for k in names or conf.STATION:
        s0, pl = C[k]
        print(f"== {k}  駅 s {s0:.0f}")
        for a, b, u, v, n, i, _ in pl:
            print(f"   ホーム {n:6s} {a:9.0f}〜{b:9.0f}（{b - a:.0f} m、中央 {(a + b) / 2:.0f}） 横 {u:6.1f}〜{v:6.1f}")
        f, ax = plt.subplots(figsize=(26, 9))
        for *_, v in pl:
            ax.fill(v[:, 0] - s0, v[:, 1], alpha=.25, color="gray")
        for w, e in S.R.ways.items():
            p = S.R.xy(w)
            if not len(p) or np.hypot(*(p - np.array(geo.world(*conf.STATION[k]))).T).min() > 2500:
                continue
            q, _ = align.resample(p, 10)
            v = S(q, s0 - 1600, s0 + 1600)
            v = v[(v[:, 2] < 90) & (abs(v[:, 0] - s0) < 1500)]
            if len(v) < 2:
                continue
            g = e["tags"]
            ax.plot(v[:, 0] - s0, v[:, 1], lw=1, color={"crossover": "r", "siding": "g", "yard": "m", "spur": "c"}.get(g.get("service"), "k"))
            j = len(v) // 2
            ax.annotate(f"{w}", (v[j, 0] - s0, v[j, 1]), fontsize=6)
        ax.set_xlim(-1200, 1200), ax.set_ylim(60, -45), ax.grid(), ax.xaxis.set_major_locator(plt.MultipleLocator(100)), ax.yaxis.set_major_locator(plt.MultipleLocator(5)), ax.set_title(k)
        f.tight_layout(), f.savefig(os.path.join(geo.CACHE, "survey", k + ".png"), dpi=70), plt.close(f)


if __name__ == "__main__":
    main(sys.argv[1:])
