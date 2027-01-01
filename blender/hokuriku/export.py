"""書き出し。

  python3 blender/hokuriku/export.py               全部（4 つ並べて処理する）
  python3 blender/hokuriku/export.py nagano fukui  指定した駅だけ

出力: models/hokuriku/game/hokuriku_<駅>.glb と _lod1.glb、置く位置は site/sim/routes/hokuriku/scenery.json（高崎は models/joetsu の joetsu_takasaki を置く）
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ROOT = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(ROOT, "models", "hokuriku", "game")
SCENERY = os.path.join(ROOT, "site", "sim", "routes", "hokuriku", "scenery.json")
PX = {0: 512, 1: 128}                                      # 画像の大きさの上限


def one(key):
    import bpy                                             # noqa: F401
    import numpy as np
    import build as B
    from lib import pbr
    size, r = [], 0
    for lod in (0, 1):
        root, item, model = B.build(key, lod)
        for im in bpy.data.images:                         # 看板の文字は大きいまま
            if im.source == "FILE" and "signs" not in im.name and im.size[0] > PX[lod]:
                im.scale(PX[lod], PX[lod])
            elif im.source == "FILE" and lod and im.size[0] > 1024:
                im.scale(im.size[0] // 2, im.size[1] // 2)
        path = os.path.join(OUT, f"hokuriku_{key}{'_lod1' if lod else ''}.glb")
        size.append(f"{pbr.export_glb(path, [root, *root.children], jpeg=82) / 1e6:.2f} MB {model.count()}")
        if lod == 0:
            P = np.concatenate([p.reshape(-1, 3) for l in model.tri.values() for p, _, _ in l])
            r = round(float(np.linalg.norm(P[:, :2], axis=1).max()), 1)
    print("[hokuriku]", key, *size, flush=True)
    return dict(model="hokuriku", key=key, **item, r=r, near=350, far=9000)


def takasaki():
    """上越の高崎駅のモデルを、北陸の座標に置く。"""
    import build                                           # noqa: F401  （RAIL_ROUTE を決めてから data を読む）
    from data import Frame
    q = next(v for v in json.load(open(os.path.join(ROOT, "site", "sim", "routes", "joetsu", "scenery.json"))) if v["key"] == "takasaki")
    return {**q, **Frame("D", 0.0).item()}


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "--part":
        print("ITEMS " + json.dumps([one(k) for k in a[1:]]))
        sys.exit()
    import bpy                                             # noqa: F401
    import build as B
    os.makedirs(OUT, exist_ok=True)
    todo = a or B.keys()
    n = min(4, len(todo))
    jobs = [subprocess.Popen([sys.executable, __file__, "--part", *todo[i::n]], stdout=subprocess.PIPE, text=True) for i in range(n)]
    got = {q["key"]: q for q in json.load(open(SCENERY))} if a and os.path.exists(SCENERY) else {}
    for j in jobs:
        for line in j.stdout:
            if line.startswith("ITEMS "):
                got |= {q["key"]: q for q in json.loads(line[6:])}
            elif line.startswith(("[hokuriku]", "Traceback")):
                print(line, end="", flush=True)
        if j.wait():
            sys.exit("書き出しに失敗しました")
    got["takasaki"] = takasaki()
    json.dump([got[k] for k in ["takasaki", *B.keys()] if k in got], open(SCENERY, "w"), separators=(",", ":"), ensure_ascii=False)
