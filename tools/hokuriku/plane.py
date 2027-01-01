#!/usr/bin/env python3
"""下り本線（高崎の南 → 敦賀の先）の平面線形を、OpenStreetMap の線路中心に合わせて求める。結果は alignment.json。

  python3 tools/hokuriku/plane.py

作り方は上越新幹線（tools/joetsu/fit.py）と同じ: 曲率の続く所を曲線の候補にし、接線と曲線（緩和曲線つき）を最小二乗で合わせ、半径を切りのよい値に丸めてもう一度合わせる。
距離 s は、高崎駅の中心を 0 とする下り線に沿った長さ（敦賀の向きが正）。
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import align        # noqa: E402
import fit          # noqa: E402
import geo          # noqa: E402
import trace        # noqa: E402

OUT = os.path.join(conf.HERE, "alignment.json")
SOUTH, END = (138900.0, 61100.0), (-126884.0, 136226.0)      # 高崎の南 1.6 km、敦賀のホームの先
BAN = {594124700}                                            # 高崎の南の上り線（始点を下り線にする）
# 曲線の候補の直し: (消す範囲, 入れる候補 [(始め, 終わり, 曲率)])。距離は OSM の点列の始点から
EDIT = [((19300, 23700), [(19750, 20500, .25e-3), (20900, 23200, .34e-3)]),                                          # 安中榛名駅の前後
        ((35700, 38900), [(36700, 38500, -.34e-3)]),                                                                  # 碓氷峠トンネル（点列に小さな折れが続く）
        ((41400, 44700), [(41750, 43050, 1e-3), (43700, 43950, .35e-3), (44100, 44400, -.33e-3)]),                   # 軽井沢駅の西
        ((79900, 82900), [(80050, 80450, .22e-3), (80700, 82000, .3e-3), (82500, 82800, .27e-3)]),                  # 上田駅の東
        ((107000, 108800), [(107200, 107600, .2e-3), (107950, 108500, .3e-3)]),
        ((114100, 122600), [(114300, 114550, .15e-3), (115050, 116150, .68e-3), (116650, 117000, -.14e-3), (117550, 117950, .9e-3), (118250, 118550, -1e-3),
                            (119100, 119450, -.5e-3), (119600, 119850, .5e-3), (120000, 120150, -.3e-3), (120300, 120550, .33e-3)]),       # 長野駅の前後
        ((258000, 260000), [(258250, 258650, -.4e-3), (259200, 259550, -.2e-3)]),
        ((286000, 290900), [(286350, 287250, 1.15e-3), (287750, 288050, 1.3e-3), (290150, 290450, .9e-3)]),          # 富山駅の前後
        ((319000, 323400), [(319150, 319600, .38e-3), (319950, 322900, .25e-3)]),                                    # 新倶利伽羅トンネル
        ((344200, 352500), [(344600, 345000, 1e-3), (346100, 346250, .12e-3), (346500, 346850, -1.15e-3), (347650, 347900, .13e-3), (348150, 348350, -.22e-3),
                            (348600, 348800, .2e-3), (348950, 349200, .8e-3), (350800, 351100, .42e-3)]),             # 金沢駅の前後
        ((355400, 358300), [(355800, 356350, .2e-3), (357250, 357850, -.4e-3)]),
        ((365000, 373900), [(365400, 365850, -.4e-3), (366150, 366450, .17e-3), (367850, 369050, .27e-3), (369500, 370050, .14e-3),
                            (370400, 371150, -.33e-3), (371600, 373600, -.26e-3)]),
        ((379600, 382700), [(379800, 380150, .27e-3), (380450, 381900, .28e-3), (382250, 382500, .12e-3)]),
        ((392600, 395900), [(392800, 393900, .09e-3), (394150, 395250, .21e-3)]),                                    # 加賀トンネル
        ((399200, 401700), [(399550, 399850, -.35e-3), (400250, 401200, -.28e-3)]),
        ((402600, 406700), [(402800, 403400, -.15e-3), (403850, 404150, -.42e-3), (404350, 404750, -.23e-3), (405600, 406500, -.28e-3)]),     # 芦原温泉駅
        ((418200, 425000), [(418450, 419850, .41e-3), (420750, 421550, -.65e-3), (421900, 422250, 1.5e-3), (422750, 423000, -1.1e-3),
                            (423250, 423500, .4e-3), (424000, 424350, -1.25e-3)]),                                    # 福井駅の前後
        ((469600, 471900), [(470000, 470750, .58e-3), (471100, 471400, -.65e-3)])]                                   # 敦賀駅の入口
RADII = [600, 700, 800, 900] + fit.RADII


def rail():
    """新幹線の線路。中央新幹線（工事中）は除く。"""
    R = trace.rail()
    for w in [w for w, e in R.ways.items() if any(k in e["tags"].get("name", "") for k in ("中央新幹線", "リニア"))]:
        del R.ways[w]
    return R


def down():
    """下り本線の点列・距離・way ごとの区間とタグ。"""
    rail()
    return trace.polyline(trace.path(SOUTH, END, ban=BAN, name="新幹線"))


def dense(xy, s, step=60.0):
    """節点の少ない所（長い直線とトンネル）に点を足す。"""
    t = np.unique(np.concatenate([np.linspace(a, b, max(2, int(np.ceil((b - a) / step)) + 1)) for a, b in zip(s, s[1:])]))
    return np.c_[np.interp(t, s, xy[:, 0]), np.interp(t, s, xy[:, 1])], t


_A = None


def table():
    global _A
    _A = _A or json.load(open(OUT))
    return _A


def mainline():
    """(始点の姿勢, [(L, k0, k1)], S0, S1)。whole.mainline() と同じ形。"""
    A = table()
    segs = [tuple(q) for q in A["segs"] if q[0] > 0]
    return tuple(A["start"]), segs, A["S0"], A["S0"] + sum(q[0] for q in segs)


def takasaki():
    """上越新幹線の路線データ（tools/joetsu）での、高崎駅の中心の下り線の点。駅のモデルを使い回すので、同じ点を s = 0 にする。"""
    here = os.path.join(conf.ROOT, "tools", "joetsu", "alignment.json")
    A = json.load(open(here))["south"]
    W = align.walk(A["pose"], [q for q in A["segs"] if q[0] > 1e-6], 5)
    q = [float(np.interp(73997 - 900, W[0], v)) for v in W[1:3]]                # 南の区間は s = -900 m から南へ延びる
    with conf.joetsu():
        lat, lon = geo.latlon(*q)
    return geo.world(lat, lon)


def joetsu(a=-1700.0, b=7200.0):
    """高崎のまわりの上越新幹線の下り線。tools/joetsu の線形と縦断を、こちらの座標へ移した点列 (x, z, レール面の標高)。北向き。範囲は高崎駅の中心から。"""
    A = json.load(open(os.path.join(conf.ROOT, "tools", "joetsu", "alignment.json")))
    W = align.walk(A["south"]["pose"], [q for q in A["south"]["segs"] if q[0] > 1e-6], 10)
    s = -900 - W[0]
    m = (s > a - 73997) & (s < b - 73997)
    with conf.joetsu():
        ll = geo.latlon(W[1][m], W[2][m])
    x, z = geo.world(*ll)
    y = np.interp(s[m], *np.array(A["pvi"]["south"]).T)
    o = np.argsort(s[m])
    return np.c_[x, z, y][o]


if __name__ == "__main__":
    xy, s, tags = down()
    P, t = dense(xy, s)
    tun = np.zeros(len(t), bool)
    for a, b, _, g in tags:
        if g.get("tunnel") == "yes":
            tun |= (t >= a + 30) & (t <= b - 30)
    w = np.where(tun, .06, .6)
    C = fit.candidates(P)
    for (a, b), new in EDIT:
        C = sorted([c for c in C if not a < (c[0] + c[1]) / 2 < b] + [(u, v, k * (v - u), k) for u, v, k in new])
    print(f"下り線 OSM の長さ {s[-1]:.0f}  点 {len(P)}  曲線の候補 {len(C)}", flush=True)
    d0 = xy[3] - xy[0]
    start = (*map(float, xy[0]), float(np.arctan2(d0[1], d0[0])))
    segs, tab, d, L, gap = fit.solve(P, w, start, C)
    snap = [np.sign(c[3]) / RADII[int(np.argmin([abs(np.log(1e3 / abs(c[3]) / r)) for r in RADII]))] for c in tab]
    print("丸める前", f"rms {np.sqrt((d[~tun] ** 2).mean()):.2f}", flush=True)
    segs, tab, d, L, gap = fit.solve(P, w, start, C, fixed=snap)
    o = ~tun
    print(f"曲線 {len(tab)}  明かり rms {np.sqrt((d[o] ** 2).mean()):.2f} 最大 {abs(d[o]).max():.1f} / トンネル rms {np.sqrt((d[tun] ** 2).mean()):.2f} 最大 {abs(d[tun]).max():.1f} / 重なり {gap.min():.1f}")
    for (m, l, e, k), c in zip(tab, C):
        r = (L > m - l / 2 - 200) & (L < m + l / 2 + 200)
        print(f"  {m:9.0f} 長さ {l:5.0f} 緩和 {abs(e):4.0f} R {1e3 / k:7.0f}  角 {k * (l - e) * .0573:6.1f}°  ずれ 最大 {abs(d[r]).max() if r.any() else 0:.1f}")
    big = np.where(abs(d) > np.where(tun, 15, 3))[0]
    if len(big):
        g = np.split(big, np.where(np.diff(big) > 8)[0] + 1)
        print("  ずれの大きい所:", " ".join(f"{L[q[0]]:.0f}〜{L[q[-1]]:.0f}({d[q][np.argmax(abs(d[q]))]:.0f}{'T' if tun[q[0]] else ''})" for q in g))
    np.savez(os.path.join(geo.CACHE, "plane.npz"), d=d, L=L, P=P, tun=tun)
    W = align.walk(start, segs, 10)
    off, at = align.dist(*[[float(v)] for v in takasaki()], *W)
    print(f"高崎駅の中心: 始点から {at[0]:.1f} m、上越新幹線の線形とのずれ {off[0]:.2f} m")
    json.dump(dict(start=start, S0=round(-float(at[0]), 3), segs=segs), open(OUT, "w"), indent=0)
