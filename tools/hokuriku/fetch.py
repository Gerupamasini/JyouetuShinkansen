#!/usr/bin/env python3
"""OpenStreetMap（線路・駅・道路・階数のわかる建物）と ESA WorldCover（土地利用）を CACHE に取る。国土地理院のタイルは geo.py が使うときに取る。

  python3 tools/hokuriku/fetch.py            全部
  python3 tools/hokuriku/fetch.py osm        OpenStreetMap だけ（cover: 土地利用だけ）

範囲が広く Overpass API では取りきれないので、地域ごとのデータ（中部・関東、合わせて約 1.2 GB）を取って、要るものを抜き出す。
出力は Overpass の JSON と同じ形（CACHE/osm/*.json）。読む側は tools/joetsu/osm.py。
必要なもの: pip install numpy scipy pillow pyproj shapely rasterio osmium mapbox-vector-tile
"""
import json
import os
import subprocess
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import geo          # noqa: E402

PBF = "https://download.openstreetmap.fr/extracts/asia/japan/%s-latest.osm.pbf"
S, W, N, E = 35.45, 135.85, 37.30, 139.15                # 南, 西, 北, 東
NEAR = 900                                               # 駅から何 m までの建物・ホームを取るか
OSM = os.path.join(geo.CACHE, "osm")


def extract(region):
    """1 つの地域から、線路・道路・駅・駅のまわりの建物を抜き出す。"""
    import osmium
    from osmium.filter import TagFilter, KeyFilter       # noqa: F401
    pbf = os.path.join(geo.CACHE, "pbf", region + ".osm.pbf")
    if not os.path.exists(pbf):
        os.makedirs(os.path.dirname(pbf), exist_ok=True)
        subprocess.run(["curl", "-sSfL", "--retry", "5", "-C", "-", "-o", pbf + ".part", PBF % region], check=True)
        os.replace(pbf + ".part", pbf)
    out = {k: {} for k in ("shinkansen", "stations", "motor", "jr", "around")}
    sta = np.array([geo.world(*q) for q in conf.STATION.values()])
    inside = lambda a, o: S < a < N and W < o < E
    keep = TagFilter(*[("railway", v) for v in ("rail", "station", "halt", "platform", "construction", "disused")], ("highway", "motorway"), ("highway", "trunk"))
    for src in (osmium.FileProcessor(pbf).with_locations().with_filter(keep), osmium.FileProcessor(pbf).with_locations().with_filter(KeyFilter("building:levels", "height"))):
        for o in src:
            t = dict(o.tags)
            if o.is_node():
                if t.get("railway") in ("station", "halt") and inside(o.lat, o.lon):
                    out["stations"][o.id] = dict(type="node", id=o.id, lat=o.lat, lon=o.lon, tags=t)
                continue
            if not o.is_way():
                continue
            q = [(n.ref, n.lat, n.lon) for n in o.nodes if n.location.valid()]
            if len(q) < 2 or not (inside(*q[0][1:]) or inside(*q[-1][1:])):
                continue
            e = dict(type="way", id=o.id, tags=t, nodes=[n for n, _, _ in q], geometry=[dict(lat=a, lon=b) for _, a, b in q])
            r = t.get("railway")
            if r in ("rail", "construction", "disused") and (t.get("gauge") == "1435" or t.get("highspeed") == "yes" or "新幹線" in t.get("name", "")):
                out["shinkansen"][o.id] = e
            elif r == "rail" and t.get("usage") == "main" and not t.get("service"):
                out["jr"][o.id] = e
            elif t.get("highway") in ("motorway", "trunk"):
                out["motor"][o.id] = e
            if r in ("rail", "platform") or "building" in t:
                x, z = geo.world(q[0][1], q[0][2])
                if np.hypot(sta[:, 0] - x, sta[:, 1] - z).min() < NEAR:
                    out["around"][o.id] = e
    return out


def osm():
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(2) as ex:
        got = list(ex.map(extract, ("chubu", "kanto")))
    os.makedirs(OSM, exist_ok=True)
    for k in got[0]:
        d = {i: e for g in got for i, e in g[k].items()}
        node = {n: dict(type="node", id=n, **p) for e in d.values() if e["type"] == "way" for n, p in zip(e["nodes"], e["geometry"])}
        json.dump(dict(elements=[*node.values(), *d.values()]), open(os.path.join(OSM, k + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
        print(k, len(d), flush=True)


COVER = "/vsicurl/https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_%s_Map.tif"


def worldcover():
    """沿線の土地利用（10 m）を 1 枚の配列にする。元のファイルは 3° ごと。"""
    import rasterio
    from rasterio.windows import from_bounds
    west, east, south, north = 135.75, 139.25, 35.40, 37.35
    n = 12000                                              # 1° あたりの画素
    a = np.lib.format.open_memmap(os.path.join(geo.CACHE, "worldcover.part.npy"), "w+", np.uint8, (round((north - south) * n), round((east - west) * n)))
    jobs = []
    for la in (33, 36):
        for lo in (135, 138):
            y = np.arange(max(la, south), min(la + 3, north) - 1e-9, .25)
            jobs += [(f"N{la}E{lo}", max(lo, west), v, min(lo + 3, east), min(v + .25, la + 3, north)) for v in y]

    def part(q):
        with rasterio.open(COVER % q[0]) as f:
            w = from_bounds(*q[1:], f.transform).round_offsets().round_lengths()
            b = f.read(1, window=w)
            t = f.window_transform(w)
        i, j = round((north - t.f) * n), round((t.c - west) * n)
        a[i:i + b.shape[0], j:j + b.shape[1]] = b[:a.shape[0] - i, :a.shape[1] - j]
    with geo.ThreadPoolExecutor(8) as ex:
        list(ex.map(part, jobs))
    a.flush()
    os.replace(os.path.join(geo.CACHE, "worldcover.part.npy"), os.path.join(geo.CACHE, "worldcover.npy"))
    json.dump([1 / n, 0, west, 0, -1 / n, north], open(os.path.join(geo.CACHE, "worldcover.json"), "w"))
    print("土地利用", a.shape)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or "osm" in a:
        osm()
    if not a or "cover" in a:
        worldcover()
