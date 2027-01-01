#!/usr/bin/env python3
"""地形・土地利用・空中写真のデータを作り、site/sim/routes/hokuriku/ に書く。中身は tools/joetsu/land.py と同じで、範囲と色の直し方だけを変える。

  python3 tools/hokuriku/scene.py            枚数だけ数える
  python3 tools/hokuriku/scene.py tone / photo [段] [new] / far / near / index     land.py の説明を参照（この順に動かす）
"""
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import conf         # noqa: E402
import geo          # noqa: E402
import land         # noqa: E402

TRACKS = json.load(open(os.path.join(conf.DATA, "tracks.json")))
SIDE = [k for k in TRACKS["lines"] if k not in "DU"]        # 高崎の上越線と、駅の副本線
land.OUT, land.TRACKS, land.STATIONS, land.PATCH = conf.OUT, TRACKS, TRACKS["center"], []


def balance(im, x, z):
    """撮影日の違う写真の色かぶりを直す。まわりの町の灰色が、決まった明るさの灰色になる倍率をかける。"""
    if land._tone is None:
        land._tone = np.array(json.load(open(os.path.join(geo.CACHE, "tone.json"))), float)
    t, n = land._tone, land.PHOTOS[0]["size"]
    d2 = ((t[:, 0] + .5) * n - float(np.mean(x))) ** 2 + ((t[:, 1] + .5) * n - float(np.mean(z))) ** 2
    w = t[:, 2] * np.exp(-d2 / 2 / 1700 ** 2) + 1e-9
    c = (t[:, 3:] * w[:, None]).sum(0) / w.sum()
    return im * np.clip(np.array([121, 120, 115]) / np.maximum(c, 1), .72, 1.45)


def sets():
    """{h: 標高の 3 段, photo: 写真の 3 段} のタイル。トンネルの上は、遠くの山の形（粗い標高）だけを持つ。"""
    if land._sets:
        return land._sets
    c, d = land.cover_tiles, land.down
    open_, earth, mouth = land.ranges()
    far, side = d(open_), land.ways(SIDE)
    st = d([(q - 330, q + 330) for q in TRACKS["center"].values()])
    u = lambda *q: sorted(set().union(*map(set, q)))
    h = [c(land.FAR, np.concatenate([d([(-1e6, 1e6)], 400.0), side]), land.FAR_REACH),
         u(c(1024, far, 1000), c(1024, side, 700)),
         c(256, d(earth + mouth), 110)]
    photo = [u(c(1024, far, 900), c(1024, side, 600)), c(512, np.concatenate([far, side]), 150), c(256, st, 130)]
    land._sets = dict(h=h, photo=photo)
    return land._sets


land.balance, land.sets = balance, sets

if __name__ == "__main__":
    a = sys.argv[1:]
    if not a:
        s = sets()
        print("標高", [len(q) for q in s["h"]], "写真", [len(q) for q in s["photo"]], "シート", len(land.near_sheets()))
    if "tone" in a:
        land.tone()
    if "photo" in a:
        for n in [int(v) for v in a if v.isdigit()] or range(len(land.PHOTOS)):
            p = os.path.join(conf.OUT, "photo", str(land.PHOTOS[n]["size"]))
            land.run(f"写真 {land.PHOTOS[n]['size']}", land.photo_one, [(n, k) for k in sets()["photo"][n] if "new" not in a or not os.path.exists(os.path.join(p, f"{k[0]}_{k[1]}.webp"))])
    if "far" in a:
        land.run("粗いシート", land.far_sheet, sets()["h"][0])
    if "near" in a:
        land.run("細かいシート", land.near_sheet, sorted(land.near_sheets().items()))
    if "index" in a:
        land.index()
