#!/usr/bin/env python3
"""路線データ（線形・縦断・配線・構造物・駅・信号）を作り、site/sim/routes/hokuriku/route.json に書く。

  python3 tools/hokuriku/route.py

平面は plane.py、縦断と構造物の区間は vertical.py（どちらも alignment.json）、駅の配線は yards.py、信号と列車は running.py。線を作る道具は tools/joetsu のもの。
根拠は models/hokuriku/REFERENCES.md。
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf                                             # noqa: E402
import geo                                              # noqa: E402
from yards import CENTER, JOIN, PLATFORM, S0, S1, SPACING, ZONE, build, builder   # noqa: E402
import running                                          # noqa: E402
from line import Net, lay, profile_xy                   # noqa: E402

NAME = "北陸新幹線 高崎〜敦賀"
KIND = dict(T="tunnel", B="viaduct", E="earth")


def structure(B):
    """本線の構造物 [(始め, 終わり, 種類, 架線柱なし)]（下り線の距離）。駅のまわりの架線柱は、線路の並びから別に描く。"""
    cut = sorted({p for q in ZONE for p in q})
    res = []
    for a, b, k, _ in B.runs:
        ps = [a] + [p for p in cut if a + .5 < p < b - .5] + [b]
        for u, v in zip(ps[:-1], ps[1:]):
            bare = k != "T" and any(p <= (u + v) / 2 <= q for p, q in ZONE)
            res.append((u, v, KIND[k], 1) if bare else (u, v, KIND[k]))
    res[0], res[-1] = (S0, *res[0][1:]), (res[-1][0], S1, *res[-1][2:])
    return res


def spans(B, st):
    """川と深い谷を渡る桁の区間 [(始め, 終わり, [橋脚の位置])]（tools/joetsu/route.py の spans と同じ決め方）。名前のある橋は viaducts.mjs が置き換える。"""
    out = []
    for a, b, k, *_ in st:
        if k != "viaduct" or b - a < 60:
            continue
        s = np.arange(a + 5, b - 4, 10.0)
        x, z, th = (np.interp(s - S0, B.D.S, v) for v in (B.D.X, B.D.Z, B.D.T))
        y = np.interp(s, *np.array(B.PV).T)
        h = np.concatenate([geo.elevation(x[i:i + 300], z[i:i + 300], 1) for i in range(0, len(s), 300)])
        water = np.any([geo.worldcover(x + np.cos(th) * u - np.sin(th) * v, z + np.sin(th) * u + np.cos(th) * v) == 80 for u in (-5, 0, 5) for v in (-8, 0, 8)], axis=0)
        big = np.convolve(water, np.ones(5), "same") >= 2
        hit = big | (np.convolve(y - h > 17, np.ones(5), "same") >= 4)
        hit &= ~np.any([(s > c - 420) & (s < c + 420) for c in CENTER.values()], axis=0)      # 駅の高架橋は、駅のモデルに合わせる
        i = np.where(hit)[0]
        if not len(i):
            continue
        for g in np.split(i, np.where(np.diff(i) > 14)[0] + 1):
            u, v = max(a, s[g[0]] - 28), min(b, s[g[-1]] + 28)
            if v - u < 50:
                continue
            n = max(1, round((v - u) / 40))
            out.append((u, v, [u + (v - u) * i / n for i in range(n + 1) if a + 8 < u + (v - u) * i / n < b - 8]))
    print("長い径間の橋", len(out), "か所", round(sum(v - u for u, v, _ in out)), "m")
    return out


def main():
    B = build()
    D, U = B.D, B.U
    st = structure(B)
    D.opt["structure"] = [(a - S0, b - S0, *k) for a, b, *k in st]
    conv = lambda s: 0.0 if s <= JOIN else U.L if s == S1 else B.us(s)          # 上り線の境目は、下り線の真横の位置
    U.opt["structure"] = [(conv(a), conv(b), *k) for a, b, *k in st if b > JOIN + 1]
    sp = spans(B, st)
    D.opt["spans"] = [(a - S0, b - S0, [v - S0 for v in l]) for a, b, l in sp]
    U.opt["spans"] = [(conv(a), conv(b), [conv(v) for v in l if v > JOIN]) for a, b, l in sp if b > JOIN + 1]
    builder.widths(B)
    gantry = builder.wires(B)

    net = Net()
    left = dict(B.lines)
    while left:
        for k, l in list(left.items()):
            e = B.ends[k]
            if all(hasattr(q[0], "ids") for q in e.values()):
                lay(net, l, {s: (q[0].ids[q[1]], q[2]) for s, q in e.items()})
                del left[k]
    trains = running.operate(B, net)
    data = dict(v=1, id="hokuriku", name=NAME, origin=dict(lat=geo.ORIGIN[0], lon=geo.ORIGIN[1], crs=geo.CRS), net=net.json(), gantries=gantry, trains=trains)
    os.makedirs(conf.OUT, exist_ok=True), os.makedirs(conf.DATA, exist_ok=True)
    path = os.path.join(conf.OUT, "route.json")
    json.dump(data, open(path, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(path, f"{os.path.getsize(path) / 1e3:.0f} kB  節点 {len(net.nodes)} 線路 {len(net.edges)} 駅 {len(net.stations)} 信号 {len(net.signals)} 門形 {len(gantry)}")

    # Blender のスクリプトと、地形・建物のデータのために、線路の中心の点列（駅のまわりは 5〜10 m おき、ほかは 100 m おき）を書いておく
    tr, base = {}, dict(D=S0, U=B.ubase)
    for k, l in B.lines.items():
        s = np.unique(np.r_[np.arange(0, l.L, 5 if l.L < 4000 else 10), l.L])
        if k in base:
            q = s + base[k]
            near = np.min([np.abs(q - c) for c in CENTER.values()], axis=0)
            s = s[(near < 1500) | (np.arange(len(s)) % 10 == 0) | (np.arange(len(s)) == len(s) - 1)]
        x, z, th = (np.interp(s, l.S, v) for v in (l.X, l.Z, l.T))
        ys = np.interp(s, *profile_xy(l.gr, l.y0))
        tr[k] = [[round(float(v), 3) for v in q] for q in zip(s, x, z, ys, th)]
    path = os.path.join(conf.DATA, "tracks.json")
    json.dump(dict(base=base, spacing=SPACING, center=CENTER, platform=PLATFORM, beams=builder.beams(), lines=tr, structure={k: l.opt.get("structure") for k, l in B.lines.items()}), open(path, "w"), separators=(",", ":"), ensure_ascii=False)
    print(path, f"{os.path.getsize(path) / 1e3:.0f} kB")


if __name__ == "__main__":
    main()
