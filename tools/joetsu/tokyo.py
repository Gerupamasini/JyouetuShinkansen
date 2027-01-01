#!/usr/bin/env python3
"""東京駅の、新幹線 20〜23 番線のとなりにある線路・ホーム・建物の輪郭を、OpenStreetMap から取り出す。

  python3 tools/joetsu/tokyo.py        先に route.py と fetch.py を動かしておく

出力: blender/joetsu/data/tokyo.json（世界座標、10 cm 単位の整数 [x, z, x, z, ...]）
  platform {番線の組: [片側の縁, もう片側の縁]}   在来線 1〜10 番線・東海道新幹線 14〜19 番線
  track [[種類 (0 在来線, 1 東海道新幹線, 2 高架の上の中央線), 点の並び], ...]
  deck [外周, ...]   在来線と東海道新幹線の高架の床。city.py は、この中に建物を作らない
  granroof 外周   八重洲口の大屋根（グランルーフ）
"""
import json
import os
import sys

import numpy as np
from shapely.geometry import LineString, Polygon, box
from shapely.ops import unary_union

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402
import land         # noqa: E402

RANGE = (-430, 640)                               # 駅の中心から、線路に沿って何 m までを作るか（南が負）
PLATFORMS = ("1-2", "3-4", "5-6", "7-8", "9-10", "14-15", "16-17", "18-19")
OURS = ("D", "Ut", "T20", "T21")


def main():
    E = json.load(open(os.path.join(geo.CACHE, "osm", "st_tokyo.json"), encoding="utf-8"))["elements"]
    node = {e["id"]: (e["lat"], e["lon"]) for e in E if e["type"] == "node"}
    way = {e["id"]: e for e in E if e["type"] == "way"}
    T = land.TRACKS
    D = np.array(T["lines"]["D"])
    c = T["center"]["東京"] - T["base"]["D"]
    o = np.array([np.interp(c, D[:, 0], D[:, k]) for k in (1, 2, 4)])
    R = np.array([[np.cos(o[2]), np.sin(o[2])], [-np.sin(o[2]), np.cos(o[2])]])   # 世界 → (前, 右)

    def pts(e):
        g = np.array([node[i] for i in e["nodes"] if i in node])
        return (np.c_[geo.world(g[:, 0], g[:, 1])] - o[:2]) @ R.T
    out = lambda p: np.round((np.asarray(p) @ R + o[:2]) * 10).astype(int).ravel().tolist()
    ours = unary_union([LineString((np.array(T["lines"][k])[:, 1:3] - o[:2]) @ R.T) for k in OURS]).intersection(box(-900, -900, 900, 900)).buffer(2.2)
    zone = box(RANGE[0], -140, RANGE[1], 100)
    tracks = []
    for e in way.values():
        t = e.get("tags", {})
        if t.get("railway") == "rail" and not t.get("tunnel") and int(t.get("layer", 0)) >= 0:
            q = LineString(pts(e))
            if q.intersection(ours).length > .3 * q.length:
                continue
            up = t.get("name") == "中央本線" or (t.get("service") == "crossover" and q.bounds[0] > 150 and q.bounds[2] < 215 and q.bounds[1] < -85)
            q = q.intersection(zone)
            for g in getattr(q, "geoms", [q]):
                if g.length > 8:
                    tracks.append([2 if up else 1 if t.get("gauge") == "1435" else 0, g])
    # ホームの縁: 番線の番号が付いた線をそのまま使う
    edge = {}
    for e in json.load(open(os.path.join(geo.CACHE, "osm", "edge_tokyo.json"), encoding="utf-8"))["elements"]:
        g = np.array([(q["lat"], q["lon"]) for q in e["geometry"]])
        p = (np.c_[geo.world(g[:, 0], g[:, 1])] - o[:2]) @ R.T
        n = e["tags"].get("ref", "")
        if n.isdigit() and (n not in edge or np.ptp(p[:, 0]) > np.ptp(edge[n][:, 0])):
            edge[n] = p[np.argsort(p[:, 0])]
    pair = {n: [edge[k] for k in n.split("-")] for n in PLATFORMS}
    print("ホーム", {n: [(round(p[0, 0]), round(p[-1, 0]), round(float(np.interp(0, *p.T)), 1)) for p in q] for n, q in pair.items()})
    plat = {n: [out(LineString(p).simplify(.05).coords) for p in q] for n, q in pair.items()}
    area = {n: Polygon(np.r_[q[0], q[1][::-1]]).buffer(0) for n, q in pair.items()}
    # 床: 線路の両側 3 m とホームを合わせ、間の細いすき間を埋める。新幹線の高架橋にはかからないようにする
    low = unary_union([g.buffer(3.0, cap_style="flat") for k, g in tracks if k < 2] + [g for n, g in area.items() if n != "1-2"]).buffer(3.5).buffer(-3.5)
    wide = unary_union([LineString((np.array(T["lines"][k])[:, 1:3] - o[:2]) @ R.T) for k in OURS]).intersection(box(-900, -900, 900, 900)).buffer(3.45)
    deck = [g for g in getattr(low.difference(wide), "geoms", [low]) if g.area > 60]
    G = [Polygon(pts(e)) for e in way.values() if e.get("tags", {}).get("name") == "グランルーフ"][0]
    d = dict(platform=plat, track=[[k, out(g.simplify(.05).coords)] for k, g in tracks], deck=[out(g.simplify(.15).exterior.coords[:-1]) for g in deck], granroof=out(G.exterior.coords[:-1]))
    p = os.path.join(land.ROOT, "blender", "joetsu", "data", "tokyo.json")
    json.dump(d, open(p, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    print(p, os.path.getsize(p) // 1000, "kB  線路", len(tracks), f"{sum(g.length for _, g in tracks) / 1000:.1f} km", "床", [round(g.area) for g in deck])


if __name__ == "__main__":
    main()
