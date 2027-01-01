#!/usr/bin/env python3
"""沿線の建物（city/<i>_<j>.bin.gz と city.json）を作る。中身は tools/joetsu/city.py と同じで、駅の範囲と階数の元だけを変える。

  python3 tools/hokuriku/homes.py        先に scene.py の photo を作っておく
"""
import functools
import importlib.util
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf                     # noqa: E402
import geo                      # noqa: E402
import scene                    # noqa: E402
import land                     # noqa: E402
import city                     # noqa: E402

land.OLD = (-1e9, -1e9)                                  # 上越で、街並みを別に作っている範囲。北陸にはない
city.OUT = os.path.join(conf.OUT, "city")


def skip():
    """専用のモデルがある所: 駅の屋根・1 階・駅舎の範囲（blender/hokuriku/stations_spec.py）と、高崎駅。"""
    s = importlib.util.spec_from_file_location("hokuriku_stations", os.path.join(conf.ROOT, "blender", "hokuriku", "stations_spec.py"))
    m = importlib.util.module_from_spec(s)
    s.loader.exec_module(m)
    out = [(-133, 279, -22, 27)]
    for q in m.STATIONS.values():
        c = scene.TRACKS["center"][q["name"]]
        box = [(*r["x"], *(r["o"] if "o" in r else (r["prof"][0][0], r["prof"][-1][0]))) for r in q["roofs"]]
        box += [(*q["base"]["x"], q["base"]["left"], q["base"]["right"])] + [(*b["x"], *b["o"]) for b in (*q.get("blocks", ()), *([q["shed"]] if "shed" in q else []), *(e for e in q.get("extra", ()) if "o" in e))]
        box += [(e["c"][0] - 14, e["c"][0] + 14, e["c"][1] - 14, e["c"][1] + 14) for e in q.get("extra", ()) if "c" in e]
        out += [(c + a, c + b, u - 1, v + 1) for a, b, u, v in box]
    return out


@functools.lru_cache(1)
def levels():
    """駅のまわりの、OpenStreetMap の階数・高さ: (輪郭, 階数)"""
    import numpy as np
    from shapely.geometry import Polygon
    out = []
    for e in json.load(open(os.path.join(geo.CACHE, "osm", "around.json")))["elements"]:
        t = e.get("tags", {})
        if e["type"] != "way" or "building" not in t or len(e["geometry"]) < 4:
            continue
        try:
            n = float(t["building:levels"]) if t.get("building:levels") else float(t["height"].split()[0]) / 3.3 if t.get("height") else 0
        except ValueError:
            continue
        if n:
            g = Polygon(np.c_[geo.world(*np.array([(p["lat"], p["lon"]) for p in e["geometry"]]).T)]).buffer(0)
            if g.area > 10:
                out.append((g, n))
    return out


city.SKIP, city.levels = skip(), levels

if __name__ == "__main__":
    city.main()
