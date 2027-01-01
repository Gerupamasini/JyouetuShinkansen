#!/usr/bin/env python3
"""沿線の建物（越後湯沢〜浦佐の街並みを除く）: 輪郭を、向きのある長方形に分けて書く。形は blender/building の部品を並べて作る。

  python3 tools/joetsu/city.py [tokyo]    先に land.py の photo を作っておく。tokyo: 大宮の南〜東京だけを作り、北のタイルはそのまま残す

輪郭と種類は国土地理院のベクトルタイル（experimental_bvmap、2500 レベル）、階数は OpenStreetMap（駅のまわり）、屋根の色は空中写真から拾う。
階数の分からない建物の高さは、種類と広さから決めた推定。
出力: site/sim/routes/joetsu/city/<i>_<j>.bin.gz（1024 m 四方。読む側は site/sim/js/city.js）と、一覧 city.json
"""
import functools
import gzip
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree
from shapely import STRtree, contains_xy, prepare
from shapely.geometry import LineString, Polygon, box
from shapely.ops import polygonize, unary_union

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import geo          # noqa: E402
import land         # noqa: E402
import town         # noqa: E402

OUT = os.path.join(land.OUT, "city")
DECK = os.path.join(HERE, "../../blender/joetsu/data/tokyo.json")
CELL = 1024
REACH = 520                                       # 線路から何 m までを作るか
CLEAR = 9.5                                       # 線路の中心からこれより近い建物は作らない（高架の下・ホーム）
# 専用のモデルを作る駅の範囲: (下り線の距離の始め, 終わり, 右への距離の始め, 終わり)
SKIP = [(-182812, -182380, -172, 84), (-182812, -182576, 84, 112), (-151485, -151055, -6, 58), (-114885, -114465, -16, 60), (-93780, -93318, -16, 62), (-74130, -73718, -19, 24), (-32405, -31965, -16, 22),
        (62417, 62873, -28, 19), (85840, 86290, -15, 30), (118005, 118442, -42, 22)]
DOWNTOWN = 132500                                 # これより南（日暮里〜東京）は、階数の分からない建物も中層とみなす
# 種類
HOUSE, HIP, RC, OFFICE, SHED, CANOPY = range(6)
WALLS = {HOUSE: 6, HIP: 6, RC: 6, OFFICE: 4, SHED: 4, CANOPY: 1}    # 外壁の色の数（blender/building/spec.py の PALETTE）


@functools.cache
def levels():
    """OpenStreetMap の階数・高さ: (輪郭, 階数)"""
    out = []
    for f in ("lv_tokyo", "tokyo", "omiya", "kumagaya", "honjo", "takasaki", "jomo", "nagaoka", "tsubame", "niigata"):
        d = json.load(open(os.path.join(geo.CACHE, "osm", f if f[:3] == "lv_" else f"st_{f}") + ".json", encoding="utf-8"))["elements"]
        node = {e["id"]: (e["lat"], e["lon"]) for e in d if e["type"] == "node" and "lat" in e}
        way = {e["id"]: e for e in d if e["type"] == "way"}
        pts = lambda e: [(g["lat"], g["lon"]) for g in e["geometry"] if g] if e.get("geometry") else [node[i] for i in e.get("nodes", []) if i in node]
        for e in d:
            t = e.get("tags", {})
            if "building" not in t:
                continue
            try:
                n = float(t["building:levels"]) if t.get("building:levels") else float(t["height"].split()[0]) / 3.3 if t.get("height") else 0
            except ValueError:
                continue
            if "tokyo" in f and t.get("height"):           # 都心の高い建物は、階の高さがまちまちなので、高さが分かればそれを使う
                try:
                    n = float(t["height"].split()[0]) / 3.2
                except ValueError:
                    pass
            if e["type"] == "relation":                    # 外周が何本かの線に分かれているものは、つないで輪にする
                w = [pts(m if m.get("geometry") else way.get(m["ref"], {})) for m in e.get("members", []) if m.get("role") == "outer"]
                L = [np.array(g.exterior.coords) for g in polygonize(unary_union([LineString(q) for q in w if len(q) > 1]))]
            else:
                L = [pts(e)]
            for q in L:
                if n and len(q) > 3:
                    q = np.array(q)
                    g = Polygon(np.c_[geo.world(q[:, 0], q[:, 1])]).buffer(0)
                    if g.area > 10:
                        out.append((g, n))
    return out


def rects(g):
    """輪郭を、同じ向きの長方形 [(cx, cz, 長さ, 幅, 向き)] に分ける。長さ ≥ 幅。"""
    r = np.array(g.minimum_rotated_rectangle.exterior.coords)[:4]
    a, b = r[1] - r[0], r[2] - r[1]
    d = a if np.hypot(*a) >= np.hypot(*b) else b
    th = np.arctan2(d[1], d[0])
    c, s = np.cos(th), np.sin(th)
    p = np.array(g.exterior.coords)
    q = Polygon(np.c_[p[:, 0] * c + p[:, 1] * s, -p[:, 0] * s + p[:, 1] * c]).buffer(0)
    out = []

    def cut(q, depth):
        q = unary_union([k for k in getattr(q, "geoms", [q]) if k.geom_type == "Polygon" and k.area > 1])
        if q.is_empty:
            return
        x0, y0, x1, y1 = q.bounds
        full = (x1 - x0) * (y1 - y0)
        if depth and full > 70 and q.area < .84 * full:
            best = None
            for axis, lo, hi in ((0, x0, x1), (1, y0, y1)):
                v = np.unique(np.concatenate([np.array(k.exterior.coords)[:, axis] for k in getattr(q, "geoms", [q])]))
                for t in v[(v > lo + 2) & (v < hi - 2)][:24]:
                    A = q.intersection(box(x0, y0, t, y1) if axis == 0 else box(x0, y0, x1, t))
                    B = q.intersection(box(t, y0, x1, y1) if axis == 0 else box(x0, t, x1, y1))
                    w = sum((k.bounds[2] - k.bounds[0]) * (k.bounds[3] - k.bounds[1]) for k in (A, B) if not k.is_empty)
                    if best is None or w < best[0]:
                        best = (w, A, B)
            if best and best[0] < .93 * full:
                for k in best[1:]:
                    if not k.is_empty and k.area > 6:
                        cut(k, depth - 1)
                return
        k = (max(.55, q.area / full) ** .5) if full else 1    # 欠けた所の多いものは、面積に合わせて縮める
        k = 1 if k > .93 else k
        u, v, L, W = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) * k, (y1 - y0) * k
        t = th
        if W > L:
            L, W, t = W, L, th + np.pi / 2
        out.append((u * c - v * s, u * s + v * c, L, W, t % np.pi))
    cut(q, 3)
    return out


def segment(q):
    a, b = q
    D = land.down([(a, b)], 20.0)
    A = LineString(D).buffer(REACH, cap_style="flat")
    B = town.footprints(A)
    T = [np.array(land.TRACKS["lines"][k])[:, 1:3] for k in land.TRACKS["lines"]]
    zone = box(*A.bounds)
    wide = CLEAR
    if b <= land.SOUTH + 1:                                # 東京〜大宮の複線は、地上に出ている区間だけ
        T, wide = [land.down([(max(a, u) - 5, min(b, v) + 5)], 10.0) for u, v, k in land.structure() if k not in land.UNDER and v > a and u < b], CLEAR + 4.3
    near = [LineString(t).intersection(zone).buffer(wide, cap_style="flat") for t in T if len(t) > 1]
    skip = []
    for s0, s1, o0, o1 in SKIP:
        if s1 < a - 500 or s0 > b + 500:
            continue
        l = land.line("D", 10.0)
        s = l[:, 0] + land.TRACKS["base"]["D"]
        l = l[(s > s0 - 10) & (s < s1 + 10), 1:]
        if len(l) < 2:
            continue
        t = np.gradient(l, axis=0)
        t /= np.linalg.norm(t, axis=1)[:, None]
        n = np.c_[-t[:, 1], t[:, 0]]                       # 世界座標（z は南）で、進む向きの右
        skip.append(Polygon(np.r_[l + n * o0, (l + n * o1)[::-1]]).buffer(0))
    if a < SKIP[0][1] + 1500:                              # 東京駅のまわりの、在来線の高架の床（blender/joetsu/data/tokyo.json）
        skip += [Polygon(np.reshape(q, (-1, 2)) / 10).buffer(0) for q in json.load(open(DECK, encoding="utf-8"))["deck"]]
    ban = unary_union([g for g in near + skip if not g.is_empty])
    prepare(ban)
    L = levels()
    tree = STRtree([g for g, _ in L]) if L else None
    if b <= land.SOUTH + 1:                                # 再開発で地図の輪郭が古い所: 高い建物は OpenStreetMap の輪郭 1 つに置きかえる
        G = [g for _, g in B]
        old, new, t = set(), [], STRtree(G)
        for g, n in L:
            if n >= 14 and g.intersects(A):
                q = [i for i in t.query(g) if G[i].intersection(g).area > .5 * G[i].area]
                if not q or max(G[i].area for i in q) < .5 * g.area:
                    if q or not any(G[i].intersection(g).area > .3 * g.area for i in t.query(g)):
                        old.update(q)
                        new.append((3103, g))
        new.sort(key=lambda v: -v[1].area)
        new = [v for i, v in enumerate(new) if not any(w[1].intersection(v[1]).area > .5 * v[1].area for w in new[:i])]
        B = [v for i, v in enumerate(B) if i not in old] + new
    out = []
    im = {}
    south = b <= land.SOUTH + 1
    core = unary_union([LineString(t).intersection(zone).buffer(3.0, cap_style="flat") for t in T if len(t) > 1])    # 線路そのもの
    if south:                                              # 線路にかかる大きな建物は、線路の分を切り取る
        B = [(code, k) for code, g in B if not ban.intersects(g) or ban.intersection(g).area <= .15 * g.area
             for k in (getattr(g.difference(ban), "geoms", [g.difference(ban)]) if core.intersects(g) else [g]) if k.geom_type == "Polygon" and k.area > 14]
    for code, g in B:
        if ban.intersects(g) and ban.intersection(g).area > .15 * g.area:
            continue
        n = 0
        for j in tree.query(g):
            if L[j][0].intersection(g).area > .4 * g.area:
                n = max(n, L[j][1])
        x, z, area = g.centroid.x, g.centroid.y, g.area
        rnd = np.random.default_rng(abs(int(x * 10)) * 7919 + abs(int(z * 10)))
        if not n and z > DOWNTOWN and code != 3111 and code != 3112 and area > 45:    # 階数の分からない都心の建物
            n = 2 + int(2 * rnd.random()) if code == 3101 and area < 200 else 4 + int(5 * rnd.random())
        # 屋根の色
        i, j = int(np.floor(x / 1024)), int(np.floor(z / 1024))
        if (i, j) not in im:
            f = os.path.join(land.OUT, "photo", "1024", f"{i}_{j}.webp")
            im[i, j] = np.asarray(Image.open(f).convert("RGB")) if os.path.exists(f) else None
        col = (128, 130, 132)
        if im[i, j] is not None:
            x0, z0, x1, z1 = g.bounds
            p = np.c_[rnd.uniform(x0, x1, 30), rnd.uniform(z0, z1, 30)]
            p = p[contains_xy(g, p[:, 0], p[:, 1])]
            p = p if len(p) else np.array([[x, z]])
            u, v = ((p[:, 0] - i * 1024) / 2).astype(int).clip(0, 511), ((p[:, 1] - j * 1024) / 2).astype(int).clip(0, 511)
            col = np.median(im[i, j][v, u], 0)
        r = rnd.random()
        if code in (3111, 3112):
            kind, h = CANOPY, 3.4 if area < 300 else 5.5
        elif code == 3103:
            kind, h = OFFICE if r < .4 else RC, max(60, n * 3.2) if n else 62 + 30 * rnd.random()
        elif code == 3102:
            if area > 1600 and not n:
                kind, h = SHED, 8.5 + 4 * r
            else:
                kind, h = OFFICE if r < .28 else RC, n * 3.2 + .8 if n else 9.8 if area < 160 else 10 + 3.1 * int(5 * r * r + .5) if area < 900 else 13.2
        elif n > 3:
            kind, h = RC, n * 3.1 + .8
        elif area > 420:
            kind, h = SHED, 6.0 + 3 * r
        else:
            kind, h = HIP if r < .3 and area > 60 else HOUSE, n * 2.9 if n else 2.7 if area < 38 else 5.6 if r < .82 else 3.1
        wall = int(rnd.random() * WALLS[kind])
        for u, v, l, w, t in rects(g.simplify(.3)):
            if l > .8 and w > .8:
                if south and core.intersects(box(u - 250, v - 250, u + 250, v + 250)):     # 長方形に直したときに、線路へはみ出すものは置かない
                    q, r, c, s = l / 2, w / 2, np.cos(t), np.sin(t)
                    if core.intersection(Polygon([(u + i * c - j * s, v + i * s + j * c) for i, j in ((-q, -r), (q, -r), (q, r), (-q, r))])).area > 1:
                        continue
                k = kind
                if k in (HOUSE, HIP) and w > 14:
                    k = SHED
                out.append((u, v, min(l, 2000), min(w, 2000), t, h, k, min(wall, WALLS[k] - 1), *col))
    print(f"   {a:.0f}..{b:.0f} 建物 {len(out)}", flush=True)
    return np.array(out, np.float32).reshape(-1, 11).astype(np.float64)


def blob(q, k):
    """タイル k の建物の表を、ファイルの形にする。"""
    c = [((q[:, 0] - k[0] * CELL) * 32).astype("<u2"), ((q[:, 1] - k[1] * CELL) * 32).astype("<u2"), np.round(q[:, 2] * 20).astype("<u2"), np.round(q[:, 3] * 20).astype("<u2"),
         np.round(q[:, 4] / np.pi * 65535).astype("<u2"), np.round(q[:, 5] * 10).astype("<u2")]
    return b"".join(v.tobytes() for v in c) + (q[:, 6].astype(np.uint8) * 16 + q[:, 7].astype(np.uint8)).tobytes() + b"".join(q[:, 8 + n].clip(0, 255).astype(np.uint8).tobytes() for n in range(3))


def read(f, k):
    """blob の逆。"""
    b = gzip.decompress(open(f, "rb").read())
    n = len(b) // 16
    c = np.frombuffer(b[:12 * n], "<u2").reshape(6, n).astype(float)
    d = np.frombuffer(b[12 * n:], np.uint8).reshape(4, n)
    return np.c_[(c[0] + .5) / 32 + k[0] * CELL, (c[1] + .5) / 32 + k[1] * CELL, c[2] / 20, c[3] / 20, c[4] / 65535 * np.pi, c[5] / 10, d[0] // 16, d[0] % 16, d[1:].T]


def main(south=False):
    todo = []
    open_, _, _ = land.ranges()
    for a, b in open_:
        if (b <= land.SOUTH + 1) != south and south:
            continue
        for u, v in ([(a, min(b, land.OLD[0])), (max(a, land.OLD[1]), b)] if a < land.OLD[1] and b > land.OLD[0] else [(a, b)]):
            if v - u < 80:
                continue
            n = max(1, round((v - u) / 4000))
            todo += [(u + (v - u) * i / n, u + (v - u) * (i + 1) / n) for i in range(n)]
    with ProcessPoolExecutor(4) as ex:
        R = np.concatenate(list(ex.map(segment, todo)))
    # 曲線で区切りが重なる所の、同じ建物を 1 つにする
    _, i = np.unique(np.round(R[:, :4] * 5).astype(np.int64), axis=0, return_index=True)
    R = R[np.sort(i)]
    os.makedirs(OUT, exist_ok=True)
    keep, size = [], 0
    I, J = np.floor(R[:, 0] / CELL).astype(int), np.floor(R[:, 1] / CELL).astype(int)
    index = os.path.join(land.OUT, "city.json")
    old = {tuple(q[:2]): q[2] for q in json.load(open(index, encoding="utf-8"))["tiles"]} if south else {}
    for k in sorted(set(zip(I.tolist(), J.tolist()))):
        q = R[(I == k[0]) & (J == k[1])]
        f = os.path.join(OUT, f"{k[0]}_{k[1]}.bin.gz")
        if k in old and np.hypot(*((np.array(k) + .5) * CELL - land.down([(land.SOUTH - 30, land.SOUTH + 30)])[0])) < 1500:    # 大宮の駅の南のタイルには、もとの建物を残して、新しい範囲の分だけを足す
            p = read(f, k)
            q = np.r_[p[cKDTree(q[:, :4]).query(p[:, :4])[0] > .3], q]
        open(f, "wb").write(gzip.compress(blob(q, k), 9, mtime=0))
        size += os.path.getsize(f)
        keep.append([*k, len(q)])
    if south:
        got = {tuple(q[:2]) for q in keep}
        keep = sorted(keep + [[*k, n] for k, n in old.items() if k not in got])
    else:
        for f in os.listdir(OUT):                          # 範囲を変えたときに残る、前の出力を消す
            if f.endswith(".bin.gz") and [int(v) for v in f[:-7].split("_")] not in [q[:2] for q in keep]:
                os.remove(os.path.join(OUT, f))
    json.dump(dict(size=CELL, tiles=keep), open(index, "w", encoding="utf-8"), separators=(",", ":"))
    print("建物", len(R), "タイル", len(keep), f"{size / 1e6:.2f} MB", np.bincount(R[:, 6].astype(int)))


if __name__ == "__main__":
    main("tokyo" in sys.argv[1:])
