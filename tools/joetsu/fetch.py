#!/usr/bin/env python3
"""OpenStreetMap（線路・建物）と ESA WorldCover（土地利用）を CACHE に取る。国土地理院のタイルは geo.py が使うときに取る。

  python3 tools/joetsu/fetch.py

必要なもの: pip install numpy scipy pillow pyproj shapely rasterio
"""
import json
import os
import sys
import urllib.parse
import urllib.request

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import geo          # noqa: E402

API = os.environ.get("OVERPASS") or "https://maps.mail.ru/osm/tools/overpass/api/interpreter"
WHOLE, MAP = "35.66,138.70,37.98,139.80", ("35.60,138.60,36.60,139.90", "36.60,138.60,37.30,139.80", "37.30,138.60,38.02,139.80")   # 南, 西, 北, 東
STATION = dict(tokyo="35.6812,139.7671", omiya="35.9064,139.6240", kumagaya="36.1393,139.3895", honjo="36.2193,139.1795", takasaki="36.3222,139.0125",
               jomo="36.6935,138.9777", nagaoka="37.4479,138.8538", tsubame="37.6490,138.9391", niigata="37.9121,139.0612")
# 東京〜大宮の線路の折れ線（緯度, 経度）
TOKYO = ("35.6789,139.7666,35.6884,139.7698,35.6979,139.7733,35.7077,139.7750,35.7168,139.7797,35.7240,139.7753,35.7315,139.7674,35.7392,139.7601,35.7450,139.7502,"
         "35.7508,139.7404,35.7588,139.7332,35.7663,139.7255,35.7756,139.7219,35.7839,139.7153,35.7878,139.7043,35.7908,139.6931,35.7976,139.6859,35.8061,139.6801,35.8134,139.6719,35.8224,139.6667,35.8290,139.6578,35.8373,139.6513,35.8462,139.6459,35.8534,139.6376,35.8624,139.6328,35.8719,139.6293,35.8814,139.6258,35.8906,139.6284,35.8980,139.6260")
QUERY = {
    # 越後湯沢〜浦佐の線路（ホーム・駅も）と建物。節点の座標つき
    "rail": "[out:json][timeout:180][bbox:36.72,138.70,37.32,139.05];(way[railway];node[railway~\"station|halt|stop\"];);out body;>;out skel qt;",
    "bld": "[out:json][timeout:180][bbox:36.90,138.76,37.19,138.96];(way[building];relation[building];);out geom;",
    # 全線の新幹線
    "shinkansen": f"[out:json][timeout:160][bbox:{WHOLE}];(way[railway=rail][gauge=1435];way[railway=rail][highspeed=yes];way[railway=rail][name~\"新幹線\"];"
                  "way[railway~\"construction|disused\"][name~\"新幹線\"];);out body;>;out skel qt;",
    "stations": f"[out:json][timeout:160][bbox:{WHOLE}];(node[railway~\"station|halt\"];);out body;",
    # 交差する道路と在来線（桁下の高さと地図に使う）
    "motor": "[out:json][timeout:160][bbox:35.60,138.60,38.02,139.90];way[highway~\"^(motorway|trunk)$\"];out tags geom;",
    **{f"jr{i}": f"[out:json][timeout:160][bbox:{b}];way[railway=rail][usage=main][gauge=1067];out tags geom;" for i, b in enumerate(MAP)},
    # 東京〜大宮の沿線の、階数か高さの分かる建物
    "lv_tokyo": "[out:json][timeout:170];(" + "".join(f"way[building][{k}](around:620,{TOKYO});" for k in ('"building:levels"', "height")) + ");out tags geom;",
    # 東京駅のホームの縁（番線の番号つき）
    "edge_tokyo": f"[out:json][timeout:60];way(around:500,{STATION['tokyo']})[railway=platform_edge];out tags geom;",
    # 9 駅のホーム・建物・線路・道路（上野は地下なので使わない）
    **{f"st_{k}": f"[out:json][timeout:90];(way(around:600,{c})[railway=platform];relation(around:600,{c})[railway=platform];way(around:600,{c})[building];relation(around:600,{c})[building];"
                  f"way(around:600,{c})[railway=rail];way(around:450,{c})[highway];);out body;>;out skel qt;" for k, c in STATION.items()},
}
COVER = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif"
WEST, EAST, BANDS = 138.35, 139.95, [("N33E138", 35.55, 36.0)] + [("N36E138", 36 + i / 4, min(36.25 + i / 4, 38.05)) for i in range(9)]   # 沿線の範囲


def osm(name):
    p = os.path.join(geo.CACHE, "osm", name + ".json")
    if os.path.exists(p):
        return
    os.makedirs(os.path.dirname(p), exist_ok=True)
    q = urllib.request.Request(API, urllib.parse.urlencode({"data": QUERY[name]}).encode(), {"User-Agent": geo.UA})
    b = urllib.request.urlopen(q, timeout=240).read()
    json.loads(b)
    open(p, "wb").write(b)
    print(p, len(b))


def worldcover():
    p = os.path.join(geo.CACHE, "worldcover")
    if os.path.exists(p + ".json"):
        return
    import rasterio
    from rasterio.windows import from_bounds

    def part(q):
        with rasterio.open(COVER % q[0]) as f:
            w = from_bounds(WEST, q[1], EAST, q[2], f.transform).round_offsets().round_lengths()
            return f.read(1, window=w), [float(v) for v in f.window_transform(w)[:6]]
    with geo.ThreadPoolExecutor(4) as ex:
        r = list(ex.map(part, BANDS))[::-1]                # 北から順に並べる
    np.save(p + ".npy", np.concatenate([a for a, _ in r]))
    json.dump(r[0][1], open(p + ".json", "w", encoding="utf-8"))
    print(p)


if __name__ == "__main__":
    for name in QUERY:
        osm(name)
    worldcover()
