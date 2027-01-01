"""E1 系のレンダー（Cycles）。

  python3 blender/e1/render.py [toki|green] [視点 ...] [--draft] [--saved]

視点は scene.VIEWS にある。省くと GALLERY の視点を描く。--saved は、組み立て直さずに書き出し済みの e1.blend（朱鷺色）を使う。
出力先は models/e1/renders/（環境変数 E1_RENDER_OUT で変えられる。git には入れない）。
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import common       # noqa: E402
import bpy          # noqa: E402

import build as B   # noqa: E402
import scene        # noqa: E402
import spec as S    # noqa: E402

EXPOSURE = {"saloon": 1.0, "saloon_low": .5, "saloon_up": .4, "saloon_up3": .4, "saloon_flat": .7, "cab": 2.0, "bogie": .4, "bogie_m": .4, "vents": 1.0, "vents1": 1.0, "tail34": .6, "tail": .3, "nose_low": .4}     # 段数。ほかは -0.4
SIZE = {"side": (1600, 460), "front": (900, 900), **{v: (1600, 330) for v in scene.VIEWS if v[:3] == "car"}}
GALLERY = ("train", "front34", "nose", "front", "side", "tail34", *(f"car{n}b" for n in range(11, 0, -1)), "joint", "shoulder", "vents", "vents1", "panta", "roof", "roof_head",
           "doors", "logo", "window", "lamp", "tail", "nose_low", "nose_top", "bogie", "bogie_m", "saloon", "saloon_up", "saloon_up3", "saloon_low", "saloon_flat", "cab")


def main(argv):
    draft = "--draft" in argv
    out = os.environ.get("E1_RENDER_OUT", os.path.join(common.OUT, "renders"))
    v = next((a for a in argv if a in S.VARIANTS), "toki")
    os.makedirs(out, exist_ok=True)
    if "--saved" in argv and v == "toki":
        bpy.ops.wm.open_mainfile(filepath=os.path.join(common.OUT, "e1.blend"))
    else:
        B.build(v, reuse=os.path.exists(os.path.join(common.TEX, f"e1_{v}_mark.png")))
        scene.setup()
    bpy.context.scene.render.use_persistent_data = True          # 視点ごとの準備を使い回す
    for name in [a for a in argv if a in scene.VIEWS] or GALLERY:
        w, h = SIZE.get(name, (1280, 720))
        k = .5 if draft else 1.0
        path = os.path.join(out, f"e1_{v}_{name}.png")
        scene.render(name, path, 14 if draft else 28, int(w * k), int(h * k), EXPOSURE.get(name, -.4))
        print("[e1] rendered", path, flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
