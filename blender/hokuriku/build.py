"""北陸新幹線の駅を、駅（key）ごとに組み立てる。部品・材質・線路の読み込みは blender/joetsu のものを使う。"""
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
UP = os.path.dirname(HERE)
os.environ["RAIL_ROUTE"] = "hokuriku"                        # blender/joetsu/data.py が読む線路と地形
for p in (os.path.join(UP, "joetsu"), UP, HERE):             # 同じ名前（stations_spec）は、ここのものが先に見つかる
    if p in sys.path:
        sys.path.remove(p)
    sys.path.insert(0, p)

from lib import bl          # noqa: E402
import materials as M       # noqa: E402
import stations_spec as S   # noqa: E402

M.PAINT.update(S.PAINT)
M.TILE.update({k: 6.0 for k in S.PAINT})
TEX = os.path.join(os.path.dirname(UP), "models", "hokuriku", "textures")
import hall                 # noqa: E402


def keys():
    return list(S.STATIONS)


def build(key, lod=0):
    """(空の親オブジェクト, シミュレーターに置く位置, Model)"""
    bl.reset_scene()
    M.SIGNS2, M._uv2 = (os.path.join(TEX, f"signs2_{key}.png"), [key]), None
    M.LED = S.LED_WEST if S.STATIONS[key]["west"] else S.LED_EAST
    model, item = hall.build(key, lod)
    root = model.finish(f"Hokuriku_{key}{'_LOD1' if lod else ''}", bl.collection("Hokuriku"), M.build())
    bpy.context.view_layer.update()
    return root, item, model
